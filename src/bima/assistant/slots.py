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
    # Added 28 Nov after the A1 v2 test (its failures were these words; the v2
    # set is now a development set). Each word names the person's sex.
    "brother": ("brother", "male", False), "sister": ("sister", "female", False),
    "grandmother": ("grandmother", "female", False),
    "grandfather": ("grandfather", "male", False),
    "grandma": ("grandmother", "female", False), "grandpa": ("grandfather", "male", False),
    "granny": ("grandmother", "female", False),
    "grandson": ("grandson", "male", True), "granddaughter": ("granddaughter", "female", True),
    "uncle": ("uncle", "male", False), "aunt": ("aunt", "female", False),
    "aunty": ("aunt", "female", False), "auntie": ("aunt", "female", False),
    "nephew": ("nephew", "male", False), "niece": ("niece", "female", False),
    "son-in-law": ("son-in-law", "male", False),
    "daughter-in-law": ("daughter-in-law", "female", False),
    "brother-in-law": ("brother-in-law", "male", False),
    "sister-in-law": ("sister-in-law", "female", False),
    "bhai": ("brother", "male", False), "bhaiya": ("brother", "male", False),
    "behen": ("sister", "female", False), "behan": ("sister", "female", False),
    "bahan": ("sister", "female", False), "didi": ("sister", "female", False),
    "dadi": ("grandmother", "female", False), "dada": ("grandfather", "male", False),
    "nani": ("grandmother", "female", False), "nana": ("grandfather", "male", False),
    "chacha": ("uncle", "male", False), "chachi": ("aunt", "female", False),
    "mausi": ("aunt", "female", False), "bua": ("aunt", "female", False),
    "bhabhi": ("sister-in-law", "female", False),
    "भाई": ("brother", "male", False), "भैया": ("brother", "male", False),
    "बहन": ("sister", "female", False), "दीदी": ("sister", "female", False),
    "दादी": ("grandmother", "female", False), "दादा": ("grandfather", "male", False),
    "नानी": ("grandmother", "female", False), "नाना": ("grandfather", "male", False),
    "चाचा": ("uncle", "male", False), "चाची": ("aunt", "female", False),
    "मामा": ("uncle", "male", False), "मामी": ("aunt", "female", False),
    "ताऊ": ("uncle", "male", False), "ताई": ("aunt", "female", False),
    "मौसी": ("aunt", "female", False), "बुआ": ("aunt", "female", False),
    "भाभी": ("sister-in-law", "female", False),
    "सास": ("mother-in-law", "female", False), "ससुर": ("father-in-law", "male", False),
}
#: Relation words that say nothing about the person's sex: they fill nothing.
NO_SEX = ("spouse", "partner", "parent", "parents", "child", "children", "kid", "kids",
          "sibling", "siblings", "cousin", "माता-पिता", "बच्चा", "बच्चे", "bachcha",
          "bachche", "in-laws")
#: Word -> sex (None: the word gives none), for the relation a model writes.
SEX_OF: dict[str, str | None] = {**{w: None for w in NO_SEX},
                                 **{w: v[1] for w, v in RELATIONS.items()}}
#: Relations that name the speaker, as a model may write them.
SELF_WORDS = ("self", "me", "myself", "i", "user", "you", "main", "मैं", "khud", "स्वयं",
              "applicant", "proposer")
#: Relations that name a spouse without a sex; the user's own word may give it.
SPOUSE_WORDS = ("spouse", "partner", "जीवनसाथी")
#: Relations a household has one of; the others may repeat (two brothers).
SINGLE = ("self", "spouse", "father", "mother", "father-in-law", "mother-in-law")
#: The note on the members slot says which words gave a sex.
SEX_NOTE = "sex from your words: "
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
SELF_SEX = re.compile(r"\b(?:i\s*am|i'm)\s+a\s+(?:\d{1,3}[- ]?(?:year|yr)s?[- ]old\s+)?"
                      r"(?P<sex>woman|man|female|male|lady|girl|guy|boy)\b", re.IGNORECASE)
#: The word before हूँ / hoon: the speaker's verb or adjective agrees with their
#: sex ("28 साल की हूँ", "रहता हूँ", "52 saal ka hoon", "rehti hoon"). Only the
#: first person singular is read, so "बहन 26 की है" says nothing of the speaker.
_DV = "ऀ-ॣ०-ॿ"      # Devanagari letters and signs, not the danda
SPEAKER_HI = re.compile(rf"(?<![{_DV}])(?P<w>[{_DV}]+)\s*(?:हूँ|हूं|हुँ|हुं)(?![{_DV}])")
SPEAKER_LA = re.compile(r"\b(?P<w>[a-z]+)\s+(?:hoon|hun|hoo|hu)\b", re.IGNORECASE)
#: Habitual verbs are listed by stem (रह+ता, kar+ti), not by any -ता/-ti
#: ending, which would read names (सुनीता, Kavita) and nouns (माता, नेता).
_STEMS_HI = ("रह", "कर", "चाह", "जा", "सोच", "ले", "दे", "सक", "मान", "जान", "बोल", "पढ़",
             "लिख", "खा", "पी", "आ", "ढूंढ", "ढूँढ", "देख", "सुन", "समझ", "चल", "बेच",
             "खरीद", "ख़रीद", "रख", "कमा")
_STEMS_LA = ("reh", "rah", "kar", "chah", "ja", "soch", "le", "de", "sak", "maan", "man",
             "jaan", "jan", "bol", "padh", "likh", "kha", "pee", "aa", "dhundh", "dhoondh",
             "dekh", "sun", "samajh", "samjh", "chal", "bech", "kharid", "khareed", "rakh",
             "kama")
_FEM = frozenset(("की", "गई", "गयी", "हुई", "रही", "चुकी", "अकेली", "लगी", "बूढ़ी",
                  "ki", "gayi", "gai", "hui", "rahi", "chuki", "akeli", "lagi", "budhi",
                  *(s + "ती" for s in _STEMS_HI), *(s + "ti" for s in _STEMS_LA)))
_MALE = frozenset(("का", "गया", "हुआ", "रहा", "चुका", "अकेला", "लगा", "बूढ़ा",
                   "ka", "gaya", "hua", "raha", "chuka", "akela", "laga", "budha",
                   *(s + "ता" for s in _STEMS_HI), *(s + "ta" for s in _STEMS_LA)))
#: A self marker in the gap of "bhai, main 30": the age is the speaker's.
SELF_MARK = re.compile(r"\bi\s*am\b|\bi'm\b|\bmain\b|मैं|मेरी\s+उम्र|\bmeri\s+(?:umar|umr|age)\b",
                       re.IGNORECASE)
#: "two kids aged 5 and 8", "children 5, 8"
KIDS = re.compile(r"\b(?:kids|children|bachche|बच्चे)\b[^\d]{0,15}?(?P<ages>\d{1,2}(?:\s*(?:,|and|&|और|aur)\s*\d{1,2})*)",
                  re.IGNORECASE)
#: "my parents 58 and 62", "माता-पिता 55 और 60": each age is a parent, sex not
#: given (29 Nov, the chatbot diagnosis: these were read as nobody).
PARENTS = re.compile(
    r"(?<![\wऀ-ॿ])(?:parents|माता-पिता|माता\s+पिता|mata[- ]pita|maa[- ]baap|मां-बाप|माँ-बाप)"
    r"(?![\wऀ-ॿ])[^\d]{0,15}?(?P<ages>\d{1,3}(?:\s*(?:,|and|&|और|aur)\s*\d{1,3})*)"
    r"(?!\d|\s*(?:lakh|thousand|%))", re.IGNORECASE)
#: "me 29", "me (29)", "myself 29": the speaker, with the age right after.
SELF_SHORT = re.compile(r"\b(?:me|myself|self)\b\s*[(:,=-]?\s*(?P<age>\d{1,3})(?!\d)",
                        re.IGNORECASE)
#: A message that is only an amount ("7 lakh", "₹5,00,000 ka cover"): the sum
#: insured, whatever the last reply asked, unless it asked for the room rate or
#: the price level (29 Nov).
BARE_SI = re.compile(r"^\s*(?:₹|rs\.?|inr)?\s*(?P<n>\d{5,9})\s*(?:rupees|रुपये)?\s*"
                     r"(?:ka|का|ki|की)?\s*(?:cover|कवर|chahiye|चाहिए)?\s*[.!।]?\s*$",
                     re.IGNORECASE)
#: "4000 a day" with no "room": the room rent per day (29 Nov).
PER_DAY = re.compile(r"(?<![\d.])(?P<n>\d{3,6})\s*(?:₹|rs\.?|rupees)?\s*"
                     r"(?:(?:a|per|/|each)\s*(?:day|night)\b|प्रति\s*दिन)", re.IGNORECASE)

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
    #: Which words gave a member's sex ("grandmother: 'दादी' = female").
    sex_from: list[str] = field(default_factory=list)
    #: The speaker's sex from their own words, for a "self" already in the
    #: profile: (sex, the words) or None.
    self_sex: tuple[str, str] | None = None


# ------------------------------------------------- a member's sex from words

def _has_word(word: str, text: str) -> bool:
    return re.search(rf"(?<![\w{_DV}]){re.escape(word)}(?![\w{_DV}])", text,
                     re.IGNORECASE) is not None


def _who(relation: str | None) -> str:
    return "you" if _is_self(relation) else str(relation)


def _is_self(relation: str | None) -> bool:
    return (relation or "").strip().lower() in SELF_WORDS


def sex_fragment(relation: str | None, word: str, sex: str) -> str:
    return f"{_who(relation)}: '{word}' = {sex}"


def relation_sex(relation: str | None) -> tuple[str | None, str | None]:
    """(sex, the word that gives it) for a relation as written ("grandmother",
    "दादी", "grandfather (नाना)"), or (None, None) when the words give no sex
    or give both."""
    s = (relation or "").strip().lower()
    if not s:
        return None, None
    if s in SEX_OF:
        return (SEX_OF[s], s) if SEX_OF[s] else (None, None)
    found: dict[str, str] = {}
    for tok in re.findall(rf"[\w{_DV}]+(?:-[\w{_DV}]+)*", s):
        if SEX_OF.get(tok):
            found.setdefault(SEX_OF[tok], tok)
    if len(found) == 1:
        sex, tok = next(iter(found.items()))
        return sex, tok
    return None, None


def speaker_sex(texts: list[str]) -> tuple[str | None, str | None]:
    """(sex, the words) for the speaker: an explicit "I am a woman" first, else
    the Hindi or Hinglish agreement before हूँ / hoon. Nothing when the words
    disagree."""
    for t in texts:
        sm = SELF_SEX.search(t or "")
        if sm:
            return ("female" if sm["sex"].lower() in ("woman", "female", "lady", "girl")
                    else "male"), sm.group(0)
    found: dict[str, str] = {}
    for t in texts:
        for rx in (SPEAKER_HI, SPEAKER_LA):
            for m in rx.finditer(t or ""):
                w = m["w"].lower()
                sex = "female" if w in _FEM else "male" if w in _MALE else None
                if sex:
                    found.setdefault(sex, m.group(0))
    if len(found) == 1:
        sex, words = next(iter(found.items()))
        return sex, words
    return None, None


def _spouse_sex(texts: list[str]) -> tuple[str | None, str | None]:
    """A spouse's sex from the user's word for them (wife, पति), if one sex."""
    found: dict[str, str] = {}
    for w, (rel, sex, _) in sorted(RELATIONS.items(), key=lambda x: -len(x[0])):
        if rel == "spouse" and sex and any(_has_word(w, t or "") for t in texts):
            found.setdefault(sex, w)
    if len(found) == 1:
        sex, w = next(iter(found.items()))
        return sex, w
    return None, None


def _users_word(word: str, sex: str, texts: list[str]) -> str:
    """The user's own word for the relation the model wrote (दादी for
    grandmother), else the model's word."""
    norm = RELATIONS[word][0] if word in RELATIONS else word
    for w, (rel, s, _) in sorted(RELATIONS.items(), key=lambda x: -len(x[0])):
        if rel == norm and s == sex and any(_has_word(w, t or "") for t in texts):
            return w
    return word


def fill_sex(members: list[dict], texts: list[str], old: list[dict] | None = None
             ) -> tuple[list[dict], list[str]]:
    """Members with a missing sex filled from the user's own words, and a note
    fragment for each fill. A sex already given is never changed. In order:
    the sex the same member already has in the profile; the relation word;
    for a spouse or partner, the user's word for them; for the speaker, their
    explicit statement or Hindi agreement. Words with no sex fill nothing."""
    old = old or []
    out, notes = [], []
    for m in members:
        m = dict(m)
        if m.get("sex") is None:
            rel = m.get("relation")
            key = (rel or "").strip().lower()
            prev = next((o for o in old if o.get("sex") and (o.get("relation") or "").strip()
                         .lower() == key and key and (key in SINGLE or _is_self(key)
                                                      or o.get("age") == m.get("age"))), None)
            if prev is not None:
                m["sex"] = prev["sex"]
            else:
                sex, word = relation_sex(rel)
                if sex:
                    word = _users_word(word, sex, texts)
                elif key in SPOUSE_WORDS:
                    sex, word = _spouse_sex(texts)
                elif _is_self(key):
                    sex, word = speaker_sex(texts)
                if sex:
                    m["sex"] = sex
                    notes.append(sex_fragment(rel, word, sex))
        out.append(m)
    return out, notes


def sex_note(old_note: str | None, fragments: list[str], members: list[dict]) -> str | None:
    """The members slot's note: earlier fragments for members still listed,
    then the new ones."""
    who = {_who(m.get("relation")) for m in members}
    old = ([f for f in old_note[len(SEX_NOTE):].split("; ") if f.split(":")[0] in who]
           if old_note and old_note.startswith(SEX_NOTE) else [])
    frags = list(dict.fromkeys([*old, *fragments]))
    return SEX_NOTE + "; ".join(frags) if frags else None


_DUR_UNIT = r"(?:years?|yrs?|months?|saal|sal|varsh|mahine|mahina|साल|वर्ष|वर्षों|महीने|महीनों)"
#: How long a condition has lasted, which is never an age (3 Dec 2026: "Maa ko
#: diabetes hai, 6 saal se" made the mother 6): "6 saal se", "6 साल से",
#: "6 years ago", "for (the past/last) 6 years", "since (last) 6 years",
#: "pichhle 8 saal". The profile has no slot for a duration, so it is dropped.
DURATION = re.compile(
    rf"(?:(?<![\wऀ-ॿ])(?:for|since|past|last|pichhle|pichle|पिछले)\s+"
    rf"(?:(?:the|last|past)\s+)*(?P<a>\d{{1,3}})\s*-?\s*{_DUR_UNIT}(?![\wऀ-ॿ])"
    rf"|(?P<b>\d{{1,3}})\s*-?\s*{_DUR_UNIT}\s+(?:se|से|ago|back|pehle|पहले)(?![\wऀ-ॿ]))",
    re.IGNORECASE)


def hide_durations(text: str) -> str:
    """The text with each duration's digits replaced by ``#`` (same length, so
    spans still index the original): the age patterns then cannot read them."""
    return DURATION.sub(lambda m: re.sub(r"\d", "#", m.group(0)), text)


def _members(text: str) -> tuple[list[dict], list[str]]:
    text = hide_durations(text)
    found: list[tuple[int, dict]] = []
    taken: list[tuple[int, int]] = []
    notes: list[str] = []

    def add(pos: int, span: tuple[int, int], age: int, rel: str, sex: str | None,
            word: str | None = None) -> bool:
        if any(not (span[1] <= s or span[0] >= e) for s, e in taken) or not 0 <= age <= 110:
            return False
        taken.append(span)
        found.append((pos, {"age": age, "sex": sex, "relation": rel}))
        if sex and word:
            notes.append(sex_fragment(rel, word, sex))
        return True

    def rel_of(word: str):
        return RELATIONS[word.lower()] if word.lower() in RELATIONS else RELATIONS[word]

    # Parents first: "माता-पिता 55" would otherwise read as a mother of 55.
    for m in PARENTS.finditer(text):
        for i, a in enumerate(re.findall(r"\d{1,3}", m["ages"])):
            if add(m.start() + i, (m.start("ages"), m.end("ages")), int(a), "parent", None):
                taken.pop()         # several ages share one span
        taken.append(m.span())
    for m in AGE_THEN_REL.finditer(text):
        rel, sex, _ = rel_of(m["rel"])
        add(m.start(), m.span(), int(m["age"]), rel, sex, m["rel"])
    for m in REL_THEN_AGE.finditer(text):
        if SELF_MARK.search(text[m.end("rel"):m.start("age")]):
            continue                # "bhai, main 30": the speaker's age
        rel, sex, _ = rel_of(m["rel"])
        add(m.start(), m.span(), int(m["age"]), rel, sex, m["rel"])
    for m in KIDS.finditer(text):
        for a in re.findall(r"\d{1,2}", m["ages"]):
            if add(m.start(), (m.start("ages"), m.end("ages")), int(a), "child", None):
                taken.pop()         # several ages share one span
        taken.append(m.span())
    s = SELF_AGE.search(text) or SELF_SHORT.search(text)
    if s:
        sex, words = speaker_sex([text])
        add(s.start(), s.span(), int(s["age"]), "self", sex, words)
    found.sort(key=lambda x: x[0])
    return [m for _, m in found], notes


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

    members, out.sex_from = _members(text)
    if members:
        out.slots["members"] = members
        out.understood.append("members: " + ", ".join(
            f"{m['relation']} {m['age']}" for m in members))
    if not any(m["relation"] == "self" for m in members):
        sex, words = speaker_sex([text])
        out.self_sex = (sex, words) if sex else None

    si = SI_AFTER.search(text) or SI_BEFORE.search(text)
    if si is None and asking == "sum_insured":
        bare = re.search(r"(?<![\d.])(\d{5,9})(?![\d.])", text)
        si = bare
        si_n = bare.group(1) if bare else None
    else:
        si_n = si["n"] if si else None
    if si_n is None and asking not in ("room_rate", "price_level"):
        bare = BARE_SI.match(text)
        if bare and int(bare["n"]) >= 50_000:
            si_n = bare["n"]
    if si_n:
        out.slots["sum_insured"] = Decimal(si_n)
        out.understood.append(f"sum insured: {si_n}")

    room = ROOM.search(text) or (PER_DAY.search(text) if asking != "price_level" else None)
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
    with the same relation; children are added unless the same age is there;
    others (a brother, a grandmother) are added unless the same relation and
    age are there. A sex already recorded is kept when the new mention gives
    none."""
    merged = [dict(m) for m in old]
    for m in new:
        same = [o for o in merged if o.get("relation") == m["relation"]]
        if m["relation"] in ("son", "daughter", "child"):
            if any(o.get("age") == m["age"] and o.get("relation") in
                   ("son", "daughter", "child") for o in merged):
                continue
            merged.append(m)
        elif m["relation"] not in SINGLE:
            twin = next((o for o in same if o.get("age") == m["age"]), None)
            if twin is None:
                merged.append(m)
            elif m.get("sex"):
                twin["sex"] = m["sex"]
        elif same:
            same[0].update({k: v for k, v in m.items() if not (k == "sex" and v is None)})
        else:
            merged.append(m)
    return merged
