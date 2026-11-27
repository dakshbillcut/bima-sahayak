"""Slot filling from free text, deterministic (A1 step 3, the offline path).

Reads what a message says about the household into ``NeedsProfile`` slots, in
English, Hindi or Hinglish, after number words are written as digits
(``numwords.normalise``). Every value read here is marked ``chat`` and shown
in the profile, where the user can correct it; nothing here is a guess the
user does not see. What the parser does not recognise it leaves alone.

    extract("I am 34, my wife is 32 and my father is sixty four. 10 lakh cover")
    -> members [34 self, 32 spouse (female), 64 father (male)], sum_insured 1000000
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .numwords import normalise

#: Relation words -> (relation, sex or None, is a child). Longest first when matched.
RELATIONS: dict[str, tuple[str, str | None, bool]] = {
    "wife": ("spouse", "female", False), "husband": ("spouse", "male", False),
    "spouse": ("spouse", None, False), "father": ("father", "male", False),
    "dad": ("father", "male", False), "papa": ("father", "male", False),
    "mother": ("mother", "female", False), "mom": ("mother", "female", False),
    "mum": ("mother", "female", False), "mummy": ("mother", "female", False),
    "maa": ("mother", "female", False), "son": ("son", "male", True),
    "daughter": ("daughter", "female", True), "beta": ("son", "male", True),
    "beti": ("daughter", "female", True), "father-in-law": ("father-in-law", "male", False),
    "mother-in-law": ("mother-in-law", "female", False),
    "पत्नी": ("spouse", "female", False), "पति": ("spouse", "male", False),
    "पिता": ("father", "male", False), "पापा": ("father", "male", False),
    "पिताजी": ("father", "male", False), "माँ": ("mother", "female", False),
    "मां": ("mother", "female", False), "माता": ("mother", "female", False),
    "मम्मी": ("mother", "female", False), "बेटा": ("son", "male", True),
    "बेटे": ("son", "male", True), "बेटी": ("daughter", "female", True),
    "बीवी": ("spouse", "female", False),
}
_REL = "|".join(sorted((re.escape(r) for r in RELATIONS), key=len, reverse=True))
#: "father is 64", "papa ki umar 64", "पापा की उम्र 64 साल", "wife 32"
REL_THEN_AGE = re.compile(
    rf"(?<![\wऀ-ॿ])(?P<rel>{_REL})(?![\wऀ-ॿ])"
    r"[^\d.;?!।]{0,30}?(?P<age>\d{1,3})(?!\d|\s*(?:lakh|thousand|%|,\d))", re.IGNORECASE)
#: "a 64-year-old father", "64 saal ke papa"
AGE_THEN_REL = re.compile(
    rf"(?P<age>\d{{1,3}})\s*[- ]?\s*(?:year|yr|years|साल|saal|sal|वर्ष)[- ]?(?:old|के|की|ke|ki)?"
    rf"\s+(?:(?:my|meri|mere|मेरी|मेरे)\s+)?(?P<rel>{_REL})(?![\wऀ-ॿ])",
    re.IGNORECASE)
SELF_AGE = re.compile(
    r"(?:\bi\s*am\b|\bi'm\b|\bim\b|\bmy\s+age\s+is\b|\bmeri\s+(?:umar|umr|age)\b|"
    r"\bmain\b|मेरी\s+उम्र|मैं)[^\d.;?!।]{0,20}?(?P<age>\d{1,3})(?!\d)", re.IGNORECASE)
SELF_SEX = re.compile(r"\bi\s*am\s+a\s+(?P<sex>woman|man|female|male)\b", re.IGNORECASE)
#: "two kids aged 5 and 8", "children 5, 8"
KIDS = re.compile(r"\b(?:kids|children|bachche|बच्चे)\b[^\d]{0,15}?(?P<ages>\d{1,2}(?:\s*(?:,|and|&|और|aur)\s*\d{1,2})*)",
                  re.IGNORECASE)

SI_WORDS = r"(?:sum\s+insured|sum\s+assured|\bsi\b|cover(?:age)?|policy\s+of|बीमा\s+राशि|कवर|सम\s+इंश्योर्ड)"
SI_AFTER = re.compile(rf"{SI_WORDS}[^\d]{{0,25}}?(?:₹|rs\.?|inr|rupees)?\s*(?P<n>\d{{5,9}})",
                      re.IGNORECASE)
SI_BEFORE = re.compile(rf"(?:₹|rs\.?|inr)?\s*(?P<n>\d{{5,9}})\s*(?:rupees|रुपये)?\s*(?:ka|की|का|of)?\s*{SI_WORDS}",
                       re.IGNORECASE)
ROOM = re.compile(r"(?:room|कमरा|कमरे|kamra|kamre)[^\d]{0,30}?(?:₹|rs\.?)?\s*(?P<n>\d{3,6})"
                  r"(?:\s*(?:a|per|/|प्रति)\s*(?:day|night|दिन|din))?", re.IGNORECASE)
PRICE_LEVEL = re.compile(r"(?P<n>\d(?:\.\d+)?)\s*(?:x\b|times\b|गुना|guna)", re.IGNORECASE)
PRICE_WORDS = {"double": Decimal(2), "twice": Decimal(2), "triple": Decimal(3),
               "दोगुना": Decimal(2), "तीन गुना": Decimal(3)}
CHILD_YES = re.compile(r"plan\w*\s+(?:for\s+)?(?:a\s+|to\s+have\s+a\s+)?(?:baby|child|kid|family)|"
                       r"pregnan|expecting\s+a\s+baby|baby\s+plan|बच्चा\s+प्लान|बच्चे\s+की\s+योजना|"
                       r"गर्भ|maternity\s+(?:is\s+)?(?:needed|important|chahiye)", re.IGNORECASE)
CHILD_NO = re.compile(r"(?:no|not|don't|dont|do\s+not)\s+(?:\w+\s+){0,3}(?:baby|child|kid|maternity)|"
                      r"बच्चा\s+(?:नहीं|nahi)|no\s+plans?\s+for", re.IGNORECASE)
RESTORE = re.compile(r"restor|recharge|refill|reinstat|बहाली", re.IGNORECASE)
CRITERIA_WORDS = (
    (re.compile(r"(?:cheap|low|lowest|least|kam)\w*\s+(?:\w+\s+)?premium|premium\s+(?:sabse\s+)?kam|"
                r"सबसे\s+कम\s+प्रीमियम", re.I), "lowest_premium"),
    (re.compile(r"expected|per\s+year|a\s+year|सालाना|हर\s+साल", re.I),
     "lowest_expected_out_of_pocket"),
    (re.compile(r"out[\s-]of[\s-]pocket|pay\s+(?:the\s+)?least|least\s+(?:i|we)\s+pay|जेब", re.I),
     "lowest_out_of_pocket"),
)
RURAL = re.compile(r"\b(?:village|rural|gaon|gaanv)\b|गांव|गाँव|ग्रामीण", re.IGNORECASE)
URBAN = re.compile(r"\b(?:urban)\b|शहर", re.IGNORECASE)
#: The eight X-class cities (Ministry of Finance HRA classification). Recorded
#: only: the city does not change any price (ADVISOR.md 7.1).
CITIES = ("delhi", "mumbai", "kolkata", "chennai", "bengaluru", "bangalore", "hyderabad",
          "pune", "ahmedabad", "दिल्ली", "मुंबई", "कोलकाता", "चेन्नई")
CONDITIONS = {"diabetes": "diabetes", "sugar": "diabetes", "डायबिटीज": "diabetes",
              "शुगर": "diabetes", "blood pressure": "high blood pressure",
              "hypertension": "high blood pressure", " bp": "high blood pressure",
              "बीपी": "high blood pressure", "ब्लड प्रेशर": "high blood pressure",
              "thyroid": "thyroid", "थायराइड": "thyroid", "asthma": "asthma",
              "दमा": "asthma", "heart": "heart condition", "दिल": "heart condition"}
SKIP = re.compile(r"^\s*(?:skip|don'?t\s+know|not\s+sure|no\s+idea|pata\s+nahi|पता\s+नहीं|"
                  r"छोड़ो|skip\s+it|pass)\s*[.!।]?\s*$", re.IGNORECASE)
_END = r"(?![\wऀ-ॿ])"     # \b fails after a Devanagari vowel sign
YES = re.compile(rf"^\s*(?:yes|yeah|yep|haan|han|हाँ|हां|ji|जी){_END}", re.IGNORECASE)
NO = re.compile(rf"^\s*(?:no|nope|nahi|नहीं|na){_END}", re.IGNORECASE)
_MONTHS = {m: i for i, m in enumerate(
    ("january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"), start=1)}
DUE = re.compile(r"(?:due|delivery|expected)[^\d]{0,30}?(?P<m>january|february|march|april|may|"
                 r"june|july|august|september|october|november|december)\s+(?P<y>20\d\d)", re.I)
ISO = re.compile(r"\b(?P<y>20\d\d)-(?P<m>\d\d)-(?P<d>\d\d)\b")


@dataclass
class Extracted:
    """Slot values read from one message, with what was understood, in words."""

    slots: dict = field(default_factory=dict)
    understood: list[str] = field(default_factory=list)
    skipped: bool = False


def _members(text: str) -> list[dict]:
    found: list[tuple[int, dict]] = []
    taken: list[tuple[int, int]] = []

    def add(pos: int, span: tuple[int, int], age: int, rel: str, sex: str | None):
        if any(not (span[1] <= s or span[0] >= e) for s, e in taken) or not 0 <= age <= 110:
            return
        taken.append(span)
        found.append((pos, {"age": age, "sex": sex, "relation": rel}))

    for m in AGE_THEN_REL.finditer(text):
        rel, sex, _ = RELATIONS[m["rel"].lower()] if m["rel"].lower() in RELATIONS else RELATIONS[m["rel"]]
        add(m.start(), m.span(), int(m["age"]), rel, sex)
    for m in REL_THEN_AGE.finditer(text):
        key = m["rel"].lower() if m["rel"].lower() in RELATIONS else m["rel"]
        rel, sex, _ = RELATIONS[key]
        add(m.start(), m.span(), int(m["age"]), rel, sex)
    for m in KIDS.finditer(text):
        for a in re.findall(r"\d{1,2}", m["ages"]):
            add(m.start(), (m.start("ages"), m.end("ages")), int(a), "child", None)
            taken.pop()             # several ages share one span
        taken.append(m.span())
    s = SELF_AGE.search(text)
    if s:
        sex = None
        sm = SELF_SEX.search(text)
        if sm:
            sex = "female" if sm["sex"].lower() in ("woman", "female") else "male"
        add(s.start(), s.span(), int(s["age"]), "self", sex)
    found.sort(key=lambda x: x[0])
    return [m for _, m in found]


def extract(message: str, *, asking: str | None = None, today: date | None = None
            ) -> Extracted:
    """Slots stated in ``message``. ``asking`` is the slot the last reply asked
    for, so a bare "yes", "2" or "skip" can be read against it."""
    text = normalise(message)
    out = Extracted()

    if SKIP.match(text) and asking:
        out.skipped = True
        out.understood.append(f"skipped: {asking}")
        return out

    members = _members(text)
    if members:
        out.slots["members"] = members
        out.understood.append("members: " + ", ".join(
            f"{m['relation']} {m['age']}" for m in members))

    si = SI_AFTER.search(text) or SI_BEFORE.search(text)
    if si is None and asking == "sum_insured":
        bare = re.search(r"(?<![\d.])(\d{5,9})(?![\d.])", text)
        si = bare
        si_n = bare.group(1) if bare else None
    else:
        si_n = si["n"] if si else None
    if si_n:
        out.slots["sum_insured"] = Decimal(si_n)
        out.understood.append(f"sum insured: {si_n}")

    room = ROOM.search(text)
    if room:
        out.slots["room_rate"] = Decimal(room["n"])
        out.understood.append(f"room rate per day: {room['n']}")
    elif asking == "room_rate":
        bare = re.search(r"(?<![\d.])(\d{3,6})(?![\d.])", text)
        if bare:
            out.slots["room_rate"] = Decimal(bare.group(1))
            out.understood.append(f"room rate per day: {bare.group(1)}")

    pl = PRICE_LEVEL.search(text)
    level = Decimal(pl["n"]) if pl else next(
        (v for w, v in PRICE_WORDS.items() if w in text.lower()), None)
    if level is None and asking == "price_level":
        bare = re.fullmatch(r"\s*(\d(?:\.\d+)?)\s*[.!]?\s*", text)
        level = Decimal(bare.group(1)) if bare else None
    if level is not None and Decimal("0.5") <= level <= Decimal(10):
        out.slots["price_level"] = level
        out.understood.append(f"price level: {level} x the CGHS rate")

    if CHILD_NO.search(text):
        out.slots["plans_child"] = False
    elif CHILD_YES.search(text) or asking == "plans_child" and YES.match(text):
        out.slots["plans_child"] = True
    elif asking == "plans_child" and NO.match(text):
        out.slots["plans_child"] = False
    if "plans_child" in out.slots:
        out.understood.append(f"planning a child: {'yes' if out.slots['plans_child'] else 'no'}")

    due = DUE.search(text)
    iso = ISO.search(text)
    if due:
        out.slots["planned_delivery"] = date(int(due["y"]), _MONTHS[due["m"].lower()], 1)
    elif iso and re.search(r"due|delivery|baby|प्रसव", text, re.I):
        out.slots["planned_delivery"] = date(int(iso["y"]), int(iso["m"]), int(iso["d"]))
    if "planned_delivery" in out.slots:
        out.slots.setdefault("plans_child", True)
        out.understood.append(f"planned delivery: {out.slots['planned_delivery'].isoformat()}")

    if RESTORE.search(text):
        out.slots["requires_restoration"] = True
        out.understood.append("needs restoration of the sum insured")

    for pattern, crit in CRITERIA_WORDS:
        if pattern.search(text):
            out.slots["criterion"] = crit
            out.understood.append(f"order by: {crit.replace('_', ' ')}")
            break

    if RURAL.search(text):
        out.slots["sector"] = "rural"
    elif URBAN.search(text):
        out.slots["sector"] = "urban"
    city = next((c for c in CITIES if c in text.lower()), None)
    if city:
        out.slots["city"] = city.title() if city.isascii() else city
        out.slots.setdefault("sector", "urban")

    low = f" {text.lower()}"
    conds = sorted({v for k, v in CONDITIONS.items() if k in low})
    if conds:
        out.slots["pre_existing"] = conds
        out.understood.append("health conditions: " + ", ".join(conds))
    return out


def merge_members(old: list[dict], new: list[dict]) -> list[dict]:
    """New members into the old list: a spouse, parent or self replaces the one
    with the same relation; children are added unless the same age is there."""
    merged = [dict(m) for m in old]
    for m in new:
        same = [o for o in merged if o.get("relation") == m["relation"]]
        if m["relation"] in ("son", "daughter", "child"):
            if any(o.get("age") == m["age"] and o.get("relation") in
                   ("son", "daughter", "child") for o in merged):
                continue
            merged.append(m)
        elif same:
            same[0].update(m)
        else:
            merged.append(m)
    return merged
