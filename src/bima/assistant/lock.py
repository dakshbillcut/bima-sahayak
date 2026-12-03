"""The assistant's fact lock: every figure in a reply came from a tool this turn.

Plan, Part 1 rule 1 and A1 step 4: any number, date, clause or UIN in a
reply that no tool produced in this turn fails. The reply is regenerated once,
then replaced by the template answer.

**What it reuses and what it adds.** Amounts and dates are extracted by the
appeal writer's lock (``bima.appeal.factlock.extract``), which is measured:
0/214 false positives on correct letters, recall 97 to 100% per fault type.
That lock deliberately skips percentages and periods, because in a letter they
are mostly statute. In a policy explainer they *are* the facts ("a 20%
co-payment", "covered after 36 months"), so this module adds:

* **percentages**, with "%", "percent", "per cent" or "प्रतिशत";
* **periods**: a number (digits or words, "thirty", "forty-eight") before
  day, week, month, year or hour, in English or Hindi. Years and weeks are
  normalised to months and days, so "three years" matches a tool's 36 months;
* **section references**: "section 4.1", "clause 4.1", the Hindi "धारा 4.1",
  "खंड 4.1" or "खण्ड 4.1", and IRDAI exclusion codes ("Excl02"), matched against the sections of the clauses the tools
  cited;
* **UINs** in IRDAI's product-code shapes.

Devanagari digits are read as digits, and "रुपये" as a currency mark.

A bare count ("2 waiting periods") is not checked. Like the appeal lock, a
small unmarked integer is too often a count or an ordinal to be called a fact,
and calling it one would fail correct replies.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from ..appeal.factlock import Violation, extract

_DEVANAGARI = str.maketrans("०१२३४५६७८९", "0123456789")

_UNITS = {
    "day": ("day", 1), "days": ("day", 1), "दिन": ("day", 1), "दिनों": ("day", 1),
    "week": ("day", 7), "weeks": ("day", 7), "सप्ताह": ("day", 7),
    "month": ("month", 1), "months": ("month", 1), "महीने": ("month", 1),
    "महीना": ("month", 1), "महीनों": ("month", 1), "माह": ("month", 1),
    "year": ("month", 12), "years": ("month", 12), "साल": ("month", 12),
    "वर्ष": ("month", 12), "वर्षों": ("month", 12),
    "hour": ("hour", 1), "hours": ("hour", 1), "hrs": ("hour", 1), "hr": ("hour", 1),
    "घंटे": ("hour", 1), "घंटों": ("hour", 1),
}

_ONES = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
         "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
         "nineteen": 19}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
         "seventy": 70, "eighty": 80, "ninety": 90}
_WORD = (r"(?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
         r"(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?"
         r"|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen"
         r"|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|hundred)")
_UNIT = "|".join(sorted((re.escape(u) for u in _UNITS), key=len, reverse=True))

PERIOD = re.compile(
    rf"(?<![\w.,])(?P<n>\d+(?:\.\d+)?|{_WORD})(?:\s*-\s*|\s+)(?P<u>{_UNIT})(?![a-z])",
    re.IGNORECASE)
PERCENT = re.compile(
    r"(?<![\w.,])(?P<n>\d+(?:\.\d+)?)\s*(?:%|per\s*cent\b|percent\b|प्रतिशत)",
    re.IGNORECASE)
_SECTION_ID = r"(?=[0-9A-Za-z.]*\d)[0-9A-Za-z]+(?:\.[0-9A-Za-z]+)*"
#: "section 4.1", "clause 4.1", "Excl02", and the Hindi section words धारा,
#: खंड and खण्ड (added 28 Nov after A1 step 5, where "धारा 4" and "खंड 6.1"
#: went unchecked). ``section_ref`` reads whichever matched.
SECTION = re.compile(
    rf"\b(?:section|clause|sec\.)\s+(?P<id>{_SECTION_ID})"
    rf"|(?<![\wऀ-ॿ])(?:धारा|खंड|खण्ड)\s+(?P<hid>{_SECTION_ID})"
    r"|\b(?P<excl>Excl\s?\d{2})\b", re.IGNORECASE)
#: New-style IRDAI health UINs (ADIHLIP27048V022627) and life UINs (512N123V01).
UIN = re.compile(r"\b(?:[A-Z]{5,8}\d{5}V\d{6}|\d{3}[A-Z]\d{3}V\d{2})\b")
_RUPEE_WORD = re.compile(r"(?:रुपये|रुपए|रु\.?)")


def _word_number(w: str) -> Decimal | None:
    w = w.lower().replace(" ", "-")
    if w == "hundred":
        return Decimal(100)
    if w in _ONES:
        return Decimal(_ONES[w])
    tens, _, ones = w.partition("-")
    if tens in _TENS:
        return Decimal(_TENS[tens] + (_ONES.get(ones, 0) if ones else 0))
    return None


def _num(raw: str) -> Decimal | None:
    try:
        return Decimal(raw)
    except InvalidOperation:
        return _word_number(raw)


def period(n: Decimal | int, unit: str) -> tuple[Decimal, str]:
    """(36, "month") and (3, "year") both become (36, "month")."""
    base, mult = _UNITS[unit.lower()] if unit.lower() in _UNITS else _UNITS[unit]
    return (Decimal(n) * mult).normalize(), base


def _section(s: str) -> str:
    return re.sub(r"\s+", "", s).lower().rstrip(".")


def section_ref(m: re.Match) -> str:
    """The normalised section number of a ``SECTION`` match."""
    return _section(m["id"] or m["hid"] or m["excl"])


@dataclass
class Facts:
    """What the tools produced in this turn: the only figures a reply may state."""

    amounts: set[Decimal] = field(default_factory=set)
    percents: set[Decimal] = field(default_factory=set)
    #: (n, unit) as given; normalised on use, so (3, "year") allows 36 months.
    periods: set[tuple[Decimal, str]] = field(default_factory=set)
    dates: set[str] = field(default_factory=set)          # ISO
    sections: set[str] = field(default_factory=set)
    uins: set[str] = field(default_factory=set)

    def __or__(self, other: Facts) -> Facts:
        return Facts(self.amounts | other.amounts, self.percents | other.percents,
                     self.periods | other.periods, self.dates | other.dates,
                     self.sections | other.sections, self.uins | other.uins)

    def as_dict(self) -> dict:
        return {"amounts": sorted(str(a) for a in self.amounts),
                "percents": sorted(str(p) for p in self.percents),
                "periods": sorted(f"{n} {u}" for n, u in self.periods),
                "dates": sorted(self.dates), "sections": sorted(self.sections),
                "uins": sorted(self.uins)}


def _same(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) < Decimal("0.01")


def verify(text: str, facts: Facts) -> list[Violation]:
    """Every figure in ``text`` that no tool produced this turn."""
    text = _RUPEE_WORD.sub(" rupees ", text.translate(_DEVANAGARI))
    out: list[Violation] = []
    taken: list[tuple[int, int]] = []

    def free(span: tuple[int, int]) -> bool:
        return not any(not (span[1] <= s or span[0] >= e) for s, e in taken)

    allowed_periods = {period(n, u) for n, u in facts.periods}
    for m in PERIOD.finditer(text):
        taken.append(m.span())
        n = _num(m["n"])
        if n is None:
            continue
        p = period(n, m["u"])
        if p not in allowed_periods:
            out.append(Violation("period", m.group(0), f"{p[0]} {p[1]}",
                                 "no tool stated this period"))
    for m in PERCENT.finditer(text):
        if not free(m.span()):
            continue
        taken.append(m.span())
        value = Decimal(m["n"])
        if not any(_same(value, ok) for ok in facts.percents):
            out.append(Violation("percent", m.group(0), str(value),
                                 "no tool stated this percentage"))
    allowed_sections = {_section(s) for s in facts.sections}
    for m in SECTION.finditer(text):
        taken.append(m.span())
        ref = section_ref(m)
        if ref not in allowed_sections:
            out.append(Violation("clause", m.group(0), ref,
                                 "no clause cited by a tool has this number"))
    for m in UIN.finditer(text):
        taken.append(m.span())
        if m.group(0) not in facts.uins:
            out.append(Violation("uin", m.group(0), m.group(0),
                                 "not the UIN of a policy a tool returned"))
    for mention in extract(text):
        span = (mention.start, mention.start + len(mention.raw))
        if mention.kind not in ("amount", "date") or not free(span):
            continue
        if mention.kind == "amount":
            value = Decimal(mention.normalised)
            if not any(_same(value, ok) for ok in facts.amounts):
                out.append(Violation("amount", mention.raw, mention.normalised,
                                     "no tool produced this amount"))
        elif mention.normalised not in facts.dates:
            out.append(Violation("date", mention.raw, mention.normalised,
                                 "no tool produced this date"))
    return out


def passes(text: str, facts: Facts) -> bool:
    return not verify(text, facts)
