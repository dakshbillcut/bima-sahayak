"""Typed scenario questions: is it one, and which engine inputs does it give?

A scenario question asks what the user (or the policy) would pay on a bill:
"what would I pay for a 4-day stay at ₹8,000 a day?", "₹80,000 के बिल पर मुझे
कितना देना होगा?", "mujhe kitna dena padega?". The engine
(``tools.run_scenario``, the same as ``/api/assistant/scenario``) needs the
expected bill, the days and the user's sum insured (the wording does not state
it); the room rent per day is optional (without it the engine uses an assumed
rate and says so).

``read_inputs`` reads those four from the question, deterministically. An
amount is the room rent when it is "a day" / "प्रति दिन", follows "room" or comes
right before it ("₹5000 room"), the
sum insured when it is next to "sum insured" / "बीमा राशि" / "cover", and the
bill when it is next to "bill", "cost", "kharcha", "खर्च" or is the only amount
left. Two amounts for one input, or two unlabelled amounts, are not guessed
between: that input is read as missing, and the reply asks for it.

28 Nov 2026, after the A1 v2 test's P7 (reports/A1_advisor.md section 6.5).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from ..appeal.factlock import extract
from .numwords import normalise

#: "How much would I pay", in English, Hindi and Hinglish. Read on the text
#: with number words as digits.
SCENARIO = re.compile(
    r"how much (?:will|would|do|does|shall|should|must) (?:i|we|the policy|it|the insurer|"
    r"they|my policy) (?:have to |need to |end up |be asked to )?pay|"
    r"what (?:will|would|do|shall) (?:i|we) (?:have to |need to |end up )?pay|"
    r"how much (?:is|will be|would be) (?:my|our) (?:share|out[- ]of[- ]pocket)|"
    r"out[- ]of[- ]pocket|from (?:my|our) (?:own )?pocket|"
    # 29 Nov (chatbot diagnosis): "what's my share", "what will my share be",
    # "how much comes out of my pocket".
    r"what(?:'s|’s| is| will be| would be) (?:my|our) share|"
    r"what (?:will|would) (?:my|our) share be|out of (?:my|our) (?:own )?pocket|"
    r"कितना (?:देना|भुगतान|देगी|देगा|दे\s+गी|पैसा\s+(?:देना|मिलेगा))|जेब से|"
    r"kitna (?:dena|bharna|degi|dega|pay|paisa)|jeb se", re.IGNORECASE)

#: The engine's inputs, in the order a reply names them.
INPUTS = ("procedure_cost", "days", "room_rate", "sum_insured")
REQUIRED = ("procedure_cost", "days", "sum_insured")

NAMES = {
    "en": {"procedure_cost": "the expected bill", "days": "the number of days in hospital",
           "room_rate": "the room rent per day", "sum_insured": "your sum insured"},
    "hi": {"procedure_cost": "अनुमानित बिल", "days": "अस्पताल में दिनों की संख्या",
           "room_rate": "प्रति दिन कमरे का किराया", "sum_insured": "आपकी बीमा राशि"},
}
#: The screen's form (web/src/features/assistant/AskScreen.tsx).
FORM = "What would I pay?"

_RS = r"(?:rupees?|rupaye|rupaiye|rs\.?|inr|रुपये|रुपए|रूपये)"
_PER_DAY = (rf"\s*{_RS}?\s*(?:(?:a|per|/|each|every|प्रति|har)\s*(?:day|night|din|दिन|रात)|"
            r"daily|roz|rozana|रोज़|रोज|रोजाना|din\s+ka|दिन\s+का)")
_PER_DAY_AFTER = re.compile("^" + _PER_DAY, re.I)
_ROOM_BEFORE = re.compile(
    r"(?:room(?:\s+rent)?|room\s+charges?|कमरे(?:\s+का)?(?:\s+किराया)?|कमरा|किराया|kamra|"
    r"kamre(?:\s+ka)?(?:\s+kiraya)?|kiraya|रूम(?:\s+रेंट)?)\s*(?:is|of|at|costs?|charges?|"
    r"=|:|hai|है|का|ka|will\s+be)?\s*(?:about|around|roughly|लगभग)?\s*$", re.I)
_SI_BEFORE = re.compile(
    r"(?:sum\s+insured|insured\s+(?:for|amount)|\bcover(?:age)?|\bsi\b|बीमा\s+राशि|"
    r"सम\s+इंश्योर्ड|कवर)\s*(?:amount)?\s*(?:is|of|:|=|hai|है|का|ka|will\s+be)?\s*"
    r"(?:about|around|लगभग)?\s*$", re.I)
_SI_AFTER = re.compile(
    rf"^\s*{_RS}?\s*(?:ka|का|ki|की|ke|के|of)?\s*(?:sum\s+insured|\bsi\b|cover|कवर|बीमा\s+राशि|policy|"
    r"पॉलिसी|plan)", re.I)
_BILL_BEFORE = re.compile(
    r"(?:bill|cost|costs|costing|charges?|charged|kharcha|kharch|खर्च|खर्चा|बिल|expenses?|"
    r"estimate[ds]?|comes?\s+to|came\s+to|quoted)[^₹\d]{0,25}$", re.I)
_BILL_AFTER = re.compile(
    rf"^\s*{_RS}?\s*(?:ka|का|के|ke|ki|की|of)?\s*(?:hospital\s+|हॉस्पिटल\s+|अस्पताल\s+(?:का\s+)?)?"
    r"(?:bill|बिल)", re.I)
#: An amount right before "room" is the room rent: "₹5000 room", "₹4,000 का कमरा"
#: (29 Nov, chatbot diagnosis; "a day" was needed before).
_ROOM_AFTER = re.compile(
    rf"^\s*{_RS}?\s*(?:ka|का|ki|की|ke|के|wala|वाला|a)?\s*(?:room|कमरा|कमरे|kamra|kamre|रूम)"
    r"(?!\s*(?:bill|बिल))", re.I)
#: Digits (no ₹) before "a day": "a 6000 a day room".
_BARE_PER_DAY = re.compile(r"(?<![\d,.₹])(\d[\d,]*)(?=" + _PER_DAY + ")", re.I)
_DAYS = re.compile(
    r"(?<![\d,.₹])(\d{1,3})\s*-?\s*(?:days?\b|nights?\b|din\b|दिन|रात)", re.I)


@dataclass(frozen=True)
class Inputs:
    procedure_cost: Decimal | None = None
    days: int | None = None
    room_rate: Decimal | None = None
    sum_insured: Decimal | None = None

    def missing(self) -> list[str]:
        return [k for k in INPUTS if getattr(self, k) is None]

    def ready(self) -> bool:
        """The engine can run: bill, days and sum insured were all read."""
        return all(getattr(self, k) is not None for k in REQUIRED)

    def any(self) -> bool:
        return any(getattr(self, k) is not None for k in INPUTS)

    def as_dict(self) -> dict:
        return {k: (None if (v := getattr(self, k)) is None else
                    v if isinstance(v, int) else str(v)) for k in INPUTS}


def is_scenario(question: str) -> bool:
    return bool(SCENARIO.search(normalise(question)))


def _amounts(text: str) -> list[tuple[int, int, Decimal]]:
    """(start, end, rupees) for each amount in ``text`` (number words as
    digits, "2 lakh" marked as rupees)."""
    out: list[tuple[int, int, Decimal]] = []
    for m in extract(text):
        if m.kind == "amount":
            out.append((m.start, m.start + len(m.raw), Decimal(m.normalised)))
    for m in _BARE_PER_DAY.finditer(text):
        if not any(s <= m.start() < e for s, e, _ in out):
            v = Decimal(m.group(1).replace(",", ""))
            if v >= 100:
                out.append((m.start(), m.end(), v))
    return sorted(out)


def _role(text: str, start: int, end: int) -> str | None:
    before, after = text[max(0, start - 40):start], text[end:end + 30]
    if (_PER_DAY_AFTER.search(after) or _ROOM_BEFORE.search(before)
            or _ROOM_AFTER.search(after)):
        return "room_rate"
    if _SI_BEFORE.search(before) or _SI_AFTER.search(after):
        return "sum_insured"
    if _BILL_BEFORE.search(before) or _BILL_AFTER.search(after):
        return "procedure_cost"
    return None


def read_inputs(question: str) -> Inputs:
    text = normalise(question, mark_amounts=True)
    roles: dict[str, set[Decimal]] = {k: set() for k in ("procedure_cost", "room_rate",
                                                          "sum_insured")}
    unlabelled: set[Decimal] = set()
    for start, end, value in _amounts(text):
        role = _role(text, start, end)
        (roles[role] if role else unlabelled).add(value)
    got = {k: (next(iter(v)) if len(v) == 1 else None) for k, v in roles.items()}
    if got["procedure_cost"] is None and not roles["procedure_cost"] and len(unlabelled) == 1:
        got["procedure_cost"] = next(iter(unlabelled))
    days = {int(m.group(1)) for m in _DAYS.finditer(text)}
    day = next(iter(days)) if len(days) == 1 else None
    if day is not None and not 1 <= day <= 60:
        day = None
    return Inputs(procedure_cost=got["procedure_cost"], days=day, room_rate=got["room_rate"],
                  sum_insured=got["sum_insured"])


def names(keys: list[str], lang: str) -> list[str]:
    return [NAMES[lang][k] for k in keys]


def join(items: list[str], lang: str) -> str:
    if len(items) <= 1:
        return "".join(items)
    last = " और " if lang == "hi" else " and "
    return ", ".join(items[:-1]) + last + items[-1]
