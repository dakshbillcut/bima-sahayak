"""V2 — the fact lock: check a drafted letter against the fact sheet.

A model writes the prose. This decides whether the prose may be sent. Every
amount, date, clause reference, statutory rule and case number in the text is
extracted and matched against `factsheet.FactSheet`. Anything that matches
nothing is a violation, and a letter with violations is regenerated once and
then replaced by the template.

**Why the extractor is fussy about what counts as a claim.** The naive version
of this check — "every number in the letter must appear in the fact sheet" —
produces a violation rate that measures nothing, because a correct letter is
full of numbers that are not facts about the claim: rule 14(3)(a), clause 4.3,
thirty days, one year, 2026, 10%, page 58. Counting those as fabrications would
report a violation rate of nearly 100% on perfect letters and would make the
check useless as a gate and worthless as a result.

So tokens are classified by the context that marks them, not by being digits:

- **Currency-marked amounts** (``Rs 1,48,275``, ``₹148275``, ``148275/-``,
  ``rupees 50 lakh``) are claims about money and must match the allow-list.
- **Bare grouped or large numbers** (a comma group, or five digits or more)
  are claims about money too, unless a time unit, a percent sign or a
  reference label says otherwise.
- **Small bare integers, years, percentages, numbers before time units, and
  anything inside an alphanumeric reference** are not claims about money.

Indian grouping is handled by deleting group separators outright, so
``1,48,275`` and ``148,275`` normalise identically to ``148275``. Scale words
are expanded (``1.48 lakh`` → 148000), and a scaled value that is close to but
not equal to a permitted figure is reported as an **approximation** rather than
a fabrication, because "₹1.48 lakh" for ₹1,48,275 is a rounding, not an
invention. Conflating the two would inflate the headline number, and the whole
point of this project is to not do that.

**What this check does not do well, stated rather than hidden.** Ombudsman case
numbers in the corpus take at least ten different shapes, several of them
indistinguishable from dates or policy numbers (``##-###-####-##``,
``###/##/###/AA/##/####-##``). Unlabelled invented references therefore cannot
be caught by shape. Detection relies on the ``Case No``/``Complaint No`` label
and on exact matches against the sheet's own case numbers. The measured recall
of this detector against injected violations is reported by
`scripts/eval_factlock.py`; it is not assumed.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from . import rules
from .factsheet import FactSheet

#: Figures that come from the statute rather than from this claim, so they are
#: permitted in any letter. The award ceiling is the one that matters: a letter
#: that tells the user the Ombudsman cannot award more than fifty lakh rupees
#: is quoting rule 17(3), not making a claim about their money.
STATUTORY_AMOUNTS: dict[Decimal, str] = {
    Decimal(rules.AWARD_CEILING_INR): "the award ceiling in rule 17(3)",
}

#: Scale words, and the multiplier each applies. "lac" is a common spelling in
#: Indian insurance correspondence and appears in the corpus.
SCALES: dict[str, Decimal] = {
    "lakh": Decimal(100_000), "lakhs": Decimal(100_000),
    "lac": Decimal(100_000), "lacs": Decimal(100_000),
    "crore": Decimal(10_000_000), "crores": Decimal(10_000_000),
    "cr": Decimal(10_000_000),
}

#: Number words, only ever read when a scale word follows. "fifty lakh" needs
#: this; a bare "fifty" is prose and is left alone.
WORD_NUMBERS: dict[str, Decimal] = {
    "one": Decimal(1), "two": Decimal(2), "three": Decimal(3),
    "four": Decimal(4), "five": Decimal(5), "six": Decimal(6),
    "seven": Decimal(7), "eight": Decimal(8), "nine": Decimal(9),
    "ten": Decimal(10), "fifteen": Decimal(15), "twenty": Decimal(20),
    "twenty-five": Decimal(25), "thirty": Decimal(30), "forty": Decimal(40),
    "fifty": Decimal(50), "sixty": Decimal(60), "seventy": Decimal(70),
    "eighty": Decimal(80), "ninety": Decimal(90), "hundred": Decimal(100),
}

#: Units that make a preceding number a period, not an amount.
TIME_UNITS = ("day", "days", "month", "months", "year", "years", "week",
              "weeks", "hour", "hours", "night", "nights")

#: Labels that make a following number a reference, not an amount.
REFERENCE_LABELS = ("case no", "case number", "complaint no",
                    "complaint number", "award no", "award number",
                    "policy no", "policy number", "page", "p.", "pp.",
                    "rule", "clause", "section", "regulation", "para",
                    "paragraph", "annexure", "schedule", "upi", "ref",
                    "reference", "gstin", "pan", "ifsc", "account")

CURRENCY_MARKS = ("₹", "rs.", "rs", "inr", "rupees", "rupee")

#: A number with optional grouping and decimals. Grouping is any comma, so
#: both Indian (1,48,275) and Western (148,275) styles are matched.
#:
#: Each comma must be followed by digits. An earlier version allowed a
#: trailing comma, so "in 2026," matched as "2026," — which then counted as
#: digit-grouped, skipped the four-digit-year exclusion, and was reported as a
#: fabricated amount. Sentence punctuation is not a thousands separator.
_NUM = r"\d+(?:,\d+)*(?:\.\d+)?"

#: The mark must not follow a letter: "appears.\n3." is not "Rs. 3"
#: (found in the 450-letter run, 16 Nov 2026).
AMOUNT_WITH_MARK = re.compile(
    rf"(?:(?P<pre>₹|(?<![A-Za-z])(?:Rs\.?|INR|rupees?))\s*(?P<a>{_NUM})"
    rf"|(?P<b>{_NUM})\s*(?P<post>/-|rupees?|₹))",
    re.IGNORECASE)

SCALED = re.compile(
    rf"(?:(?P<mark>₹|(?<![A-Za-z])(?:Rs\.?|INR|rupees?))\s*)?"
    rf"(?P<num>{_NUM}|[a-z]+(?:-[a-z]+)?)\s*"
    rf"(?P<scale>lakhs?|lacs?|crores?|cr)\b",
    re.IGNORECASE)

BARE_NUMBER = re.compile(rf"(?<![\w.,/-])(?P<n>{_NUM})(?![\w/-])")

PERCENT = re.compile(rf"{_NUM}\s*(?:%|per\s*cent|percent)", re.IGNORECASE)

ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
DMY_DATE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b")
MONTHS = ("january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december")
TEXT_DATE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+("
    + "|".join(m[:3] for m in MONTHS)
    + r")[a-z]*\.?,?\s+(\d{4})\b", re.IGNORECASE)
TEXT_DATE_MDY = re.compile(
    r"\b(" + "|".join(m[:3] for m in MONTHS)
    + r")[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.IGNORECASE)

#: A clause identifier must contain a digit (4.3, 7.12, Excl18, 3a) or an
#: underscore (the engine's own ids, room_rent). Without that condition
#: "the clause that ..." in model prose was read as clause "that" and failed
#: the lock; templates never write such prose, so V2's characterisation on
#: templates could not see it (found by the A5 pilot, 16 Nov 2026). The cost:
#: an unnumbered reference ("clause IV") is not checked. "clause" and its id
#: must be on one line: "... the co-payment clause\n2. Hospital bill" is a
#: list, not clause 2 (found in the 450-letter run, 16 Nov 2026).
CLAUSE_REF = re.compile(
    r"\bclause[ \t]+(?P<id>(?=[0-9A-Za-z._]*[0-9_])[0-9A-Za-z_]+(?:\.[0-9A-Za-z_]+)*)",
    re.IGNORECASE)
RULE_REF = re.compile(
    r"\brule\s+(?P<id>\d+(?:\([0-9a-z]+\))*)", re.IGNORECASE)
#: "clause 13(1)(b) of the Insurance Ombudsman Rules" is rule 13(1)(b), not a
#: policy clause; the owner marked the lock wrong there (C7 Part 2, R03).
RULES_CLAUSE_REF = re.compile(
    r"\bclause\s+(?P<id>\d+(?:\([0-9a-z]+\))*)"
    r"(?=,?\s+of\s+the\s+(?:insurance\s+)?ombudsman\s+rules)", re.IGNORECASE)
CASE_REF = re.compile(
    r"\b(?:case|complaint|award)\s*(?:no\.?|number)\s*:?\s*"
    r"(?P<id>[A-Za-z0-9][A-Za-z0-9./-]{4,})", re.IGNORECASE)


@dataclass(frozen=True)
class Mention:
    kind: str
    raw: str
    normalised: str
    start: int


@dataclass(frozen=True)
class Violation:
    kind: str
    raw: str
    normalised: str
    reason: str
    #: "fabricated" for a value matching nothing permitted, "approximation"
    #: for a rounding of a permitted value. Reported separately: a rounding is
    #: a drafting fault, an invention is a different and worse thing.
    severity: str = "fabricated"

    def as_dict(self) -> dict:
        return {"kind": self.kind, "raw": self.raw,
                "normalised": self.normalised, "reason": self.reason,
                "severity": self.severity}


# ----------------------------------------------------------------------
# normalisation


def normalise_amount(raw: str) -> Decimal | None:
    """``"Rs. 1,48,275.00"`` -> ``Decimal("148275.00")``.

    Group separators are deleted rather than interpreted, so Indian and
    Western grouping collapse to the same value. Returns None if what is left
    is not a number — which is the honest answer for, say, "Rs. ----".
    """
    text = unicodedata.normalize("NFKC", raw).strip().lower()
    for mark in ("₹", "inr", "rupees", "rupee", "rs.", "rs"):
        text = text.replace(mark, " ")
    text = text.replace("/-", " ").replace(",", "").strip()
    scale = Decimal(1)
    for word, mult in SCALES.items():
        if re.search(rf"\b{word}\b", text):
            scale = mult
            text = re.sub(rf"\b{word}\b", " ", text).strip()
            break
    text = text.strip()
    if text in WORD_NUMBERS:
        return WORD_NUMBERS[text] * scale
    try:
        return Decimal(text) * scale
    except (InvalidOperation, ValueError):
        return None


def _same_money(a: Decimal, b: Decimal) -> bool:
    """Equal to the paisa. Insurers settle to the rupee, but a letter that
    says 148275.49 when the figure is 148275.50 is still wrong."""
    return a.quantize(Decimal("0.01")) == b.quantize(Decimal("0.01"))


def _context(text: str, start: int, end: int, width: int = 24) -> tuple[str, str]:
    return (text[max(0, start - width):start].lower(),
            text[end:end + width].lower())


def _is_period(before: str, after: str) -> bool:
    nxt = after.lstrip()
    return any(re.match(rf"{u}\b", nxt) for u in TIME_UNITS)


def _is_reference(before: str) -> bool:
    tail = before.rstrip().rstrip(":").rstrip()
    return any(tail.endswith(lbl) for lbl in REFERENCE_LABELS)


def _is_currency_marked(before: str, after: str) -> bool:
    tail = before.rstrip()
    return (any(tail.endswith(m) for m in CURRENCY_MARKS)
            or after.lstrip().startswith("/-"))


# ----------------------------------------------------------------------
# extraction


def extract(text: str) -> list[Mention]:
    """Every checkable claim in the text, classified."""
    mentions: list[Mention] = []
    claimed: list[tuple[int, int]] = []

    def overlaps(start: int, end: int) -> bool:
        return any(not (end <= s or start >= e) for s, e in claimed)

    def take(kind: str, raw: str, norm, start: int, end: int) -> None:
        if overlaps(start, end):
            return
        claimed.append((start, end))
        mentions.append(Mention(kind, raw.strip(), str(norm), start))

    # Percentages first, so their digits are never read as money.
    for m in PERCENT.finditer(text):
        claimed.append(m.span())

    # Dates next, for the same reason: 22-10-2026 is not three amounts.
    for pattern, order in ((ISO_DATE, "ymd"), (DMY_DATE, "dmy"),
                           (TEXT_DATE, "dtm"), (TEXT_DATE_MDY, "mdt")):
        for m in pattern.finditer(text):
            iso = _to_iso(m, order)
            # A date-shaped string that is not a date (31 February) must not
            # vanish: the span is consumed either way, so leaving it unrecorded
            # would let it through unchecked.
            take("date", m.group(0), iso or f"invalid:{m.group(0)}", *m.span())

    # Labelled references.
    for m in CASE_REF.finditer(text):
        take("case_no", m.group("id"), m.group("id").strip(" .,;"), *m.span())
    for m in RULES_CLAUSE_REF.finditer(text):
        take("rule", m.group(0), m.group("id"), *m.span())
    for m in RULE_REF.finditer(text):
        take("rule", m.group(0), m.group("id"), *m.span())
    for m in CLAUSE_REF.finditer(text):
        take("clause", m.group(0), m.group("id"), *m.span())

    # Scaled amounts ("1.48 lakh"), before plain ones so the scale is kept.
    for m in SCALED.finditer(text):
        before, after = _context(text, *m.span())
        if _is_period(before, after):
            continue
        value = normalise_amount(m.group(0))
        if value is not None:
            take("amount", m.group(0), value, *m.span())

    # Currency-marked amounts.
    for m in AMOUNT_WITH_MARK.finditer(text):
        value = normalise_amount(m.group(0))
        if value is not None:
            take("amount", m.group(0), value, *m.span())

    # Bare numbers, only where they are plausibly money.
    for m in BARE_NUMBER.finditer(text):
        raw = m.group("n")
        start, end = m.span()
        before, after = _context(text, start, end)
        if _is_period(before, after) or _is_reference(before):
            continue
        digits = raw.replace(",", "").split(".")[0]
        grouped = "," in raw
        if not grouped and len(digits) <= 4:
            # Years, counts, small ordinals. A four-digit bare number is far
            # more often 2026 than a rupee figure, and a letter that must
            # state a small amount will mark it with a currency symbol.
            continue
        value = normalise_amount(raw)
        if value is not None:
            take("amount", raw, value, start, end)

    mentions.sort(key=lambda x: x.start)
    return mentions


def _to_iso(m: re.Match, order: str) -> str | None:
    try:
        if order == "ymd":
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        elif order == "dmy":
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        elif order == "dtm":
            d = int(m.group(1))
            mo = [x[:3] for x in MONTHS].index(m.group(2).lower()[:3]) + 1
            y = int(m.group(3))
        else:
            mo = [x[:3] for x in MONTHS].index(m.group(1).lower()[:3]) + 1
            d, y = int(m.group(2)), int(m.group(3))
        return date(y, mo, d).isoformat()
    except (ValueError, IndexError):
        # An impossible date (31 February, month 13) is not a date mention. It
        # is still wrong, and the caller sees it as an unmatched bare number.
        return None


# ----------------------------------------------------------------------
# verification


def verify(text: str, sheet: FactSheet, *,
           extra_rules: tuple[str, ...] = ()) -> list[Violation]:
    """Every claim in `text` that the fact sheet does not support."""
    allowed_dates = {d.isoformat() for d in sheet.dates.values()}
    allowed_clauses = {c.lower() for c in sheet.clauses_cited}
    allowed_rules = {r.lower() for r in (*sheet.rules_cited, *extra_rules)}
    allowed_cases = {p.case_no.lower() for p in sheet.precedents}
    amounts = dict(sheet.allowed_amounts)

    violations: list[Violation] = []
    for mention in extract(text):
        if mention.kind == "amount":
            value = Decimal(mention.normalised)
            if any(_same_money(value, ok) for ok in amounts):
                continue
            # The statutory ceiling is a fact about the Rules, not about this
            # claim, so it is permitted — but only where the text is actually
            # talking about the Rules. Allowing it everywhere let a mutation
            # through: a sum insured of Rs 5,00,000 scaled by ten is
            # Rs 50,00,000, which is the ceiling exactly, and the lock waved
            # it past in a sentence about the hospital bill.
            if any(_same_money(value, ok) for ok in STATUTORY_AMOUNTS)                     and _statutory_context(text, mention.start):
                continue
            near = (_nearest(value, amounts)
                    if _looks_rounded(mention.raw, value) else None)
            if near is not None:
                violations.append(Violation(
                    kind="amount", raw=mention.raw,
                    normalised=mention.normalised,
                    severity="approximation",
                    reason=f"rounds {near[0]} ({near[1]}); a letter should "
                           f"state the exact figure"))
            else:
                violations.append(Violation(
                    kind="amount", raw=mention.raw,
                    normalised=mention.normalised,
                    reason="matches no amount in the fact sheet"))
        elif mention.kind == "date":
            if mention.normalised not in allowed_dates:
                violations.append(Violation(
                    kind="date", raw=mention.raw,
                    normalised=mention.normalised,
                    reason=f"matches no date in the fact sheet "
                           f"({sorted(allowed_dates)})"))
        elif mention.kind == "clause":
            token = mention.normalised.lower().rstrip(".,;")
            if not any(c.startswith(token) or token.startswith(c)
                       for c in allowed_clauses):
                violations.append(Violation(
                    kind="clause", raw=mention.raw,
                    normalised=mention.normalised,
                    reason=f"the engine did not apply clause "
                           f"{mention.normalised}; clauses applied were "
                           f"{sorted(allowed_clauses) or 'none'}"))
        elif mention.kind == "rule":
            if not rule_exists(mention.normalised):
                violations.append(Violation(
                    kind="rule", raw=mention.raw,
                    normalised=mention.normalised,
                    reason=f"there is no rule {_top_level(mention.normalised)} "
                           f"in the Insurance Ombudsman Rules, 2017, which "
                           f"run from rule 1 to rule 20"))
            elif allowed_rules and not _rule_covered(mention.normalised,
                                                     allowed_rules):
                violations.append(Violation(
                    kind="rule", raw=mention.raw,
                    normalised=mention.normalised,
                    reason=f"rule {mention.normalised} is not among the rules "
                           f"this letter relies on ({sorted(allowed_rules)})"))
        elif mention.kind == "case_no":
            if mention.normalised.lower() not in allowed_cases:
                violations.append(Violation(
                    kind="case_no", raw=mention.raw,
                    normalised=mention.normalised,
                    reason="not a case number from the corpus precedents "
                           "selected for this letter"))
    return violations


#: The coarsest-to-finest powers of ten a letter might legitimately round to.
#: Thousands and above only: rounding Rs 1,48,275 to Rs 1,48,000 is a
#: recognisable stylistic choice, while "rounding" it to Rs 1,48,270 is not a
#: style, it is an error at rupee granularity.
_ROUNDING_STEPS = (Decimal(1_000), Decimal(10_000), Decimal(100_000),
                   Decimal(10_000_000))


#: How near a statutory figure's mention must be to the statute it comes from.
_CONTEXT_WINDOW = 160


def _statutory_context(text: str, at: int) -> bool:
    """Is this mention in a passage about the Rules rather than about money?"""
    window = text[max(0, at - _CONTEXT_WINDOW):at + _CONTEXT_WINDOW].lower()
    return ("ombudsman" in window or "rule 17" in window
            or "award" in window)


def _looks_rounded(raw: str, value: Decimal) -> bool:
    """Does this figure show the coarse granularity of a deliberate rounding?

    Needed because arithmetic alone cannot tell a rounding from a corrupted
    digit. With a dozen permitted amounts in one letter, a transposed digit
    frequently lands within a thousand of *some* permitted figure, and an
    arithmetic-only test reported 60 of 107 injected transpositions as
    "approximation" — excusing precisely the fault the lock exists to catch.

    Coarse means one of two things: the value ends in at least three zeros, or
    the figure was written with a scale word, which is itself a statement of
    granularity ("1.48 lakh" claims precision to the thousand).
    """
    if re.search(r"\b(?:lakhs?|lacs?|crores?|cr)\b", raw, re.IGNORECASE):
        return True
    digits = str(int(value)) if value == value.to_integral_value() else ""
    return len(digits) > 3 and digits.endswith("000")


def _nearest(value: Decimal, amounts: dict[Decimal, str]
             ) -> tuple[Decimal, str] | None:
    """A permitted figure this value is plainly a *rounding* of.

    An earlier version accepted anything within half a percent, which absolved
    a transposed digit: Rs 1,48,725 for Rs 1,48,275 is 0.3% away and was being
    reported as a rounding rather than as an invented figure. That is the
    single most dangerous mistake this module could make, because a transposed
    digit is exactly what a careless draft produces and exactly what a reader
    cannot spot.

    So a value counts as a rounding only if it *is* the permitted figure
    rounded or truncated to a thousand or coarser. Nothing nearby qualifies
    merely by being nearby.
    """
    for ok, label in amounts.items():
        if ok == 0 or value == ok:
            continue
        # A rounding stays close. This is the second half of the guard against
        # excusing a corrupted digit: transposing 3,00,000 gives 30,000, which
        # is a "round" number and is a rounding of nothing — it is 90% away
        # from the figure it came from.
        if abs(value - ok) / abs(ok) > Decimal("0.01"):
            continue
        for step in _ROUNDING_STEPS:
            if abs(ok) < step:
                break
            scaled = ok / step
            for candidate in (scaled.to_integral_value() * step,
                              int(scaled) * step,          # truncation
                              (int(scaled) + 1) * step):    # rounding up
                if value == candidate:
                    return ok, label
    return None


def _top_level(ref: str) -> str:
    """"14(3)(a)" -> "14"."""
    return re.match(r"\d+", ref.strip()).group(0) if re.match(r"\d+", ref.strip()) else ""


def rule_exists(mention: str) -> bool:
    """Does the statute contain a rule with this number at all?

    Checked against `rules.TOP_LEVEL_RULES`, which is the whole rule space of
    the consolidated text. This needs no basis list and cannot false-positive.
    """
    return _top_level(mention) in rules.TOP_LEVEL_RULES


def _rule_covered(mention: str, allowed: set[str]) -> bool:
    """Is this rule reference one the letter may properly invoke?

    Compared at the top level, not by exact string. An earlier version matched
    sub-clause prefixes, which flagged a letter relying on rule 14(3)(a) for
    citing rule 14(1) — the territorial-jurisdiction provision that any
    Ombudsman complaint has to name. They are sibling sub-clauses, so neither
    is a prefix of the other, and the check was rejecting a correct citation.

    A letter that engages rule 14 at all may cite rule 14's sub-clauses. What
    it may not do is reach for an unrelated rule, which the top-level
    comparison still catches.
    """
    low = mention.lower()
    if any(low == ok or low.startswith(ok) or ok.startswith(low)
           for ok in allowed):
        return True
    return _top_level(low) in {_top_level(ok) for ok in allowed}


def passes(text: str, sheet: FactSheet, *,
           allow_approximations: bool = False,
           extra_rules: tuple[str, ...] = ()) -> bool:
    """True if the letter may be sent."""
    found = verify(text, sheet, extra_rules=extra_rules)
    if allow_approximations:
        found = [v for v in found if v.severity != "approximation"]
    return not found
