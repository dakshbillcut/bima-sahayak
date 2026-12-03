"""Read a policy schedule, renewal notice or e-card into personal fields.

Input is text, one string per page. The API takes pasted text, or a PDF when a
PDF reader is installed; nothing is written to disk either way (November plan,
section 1.2 rule 4).

**What this is and is not.** It is a set of patterns for the labels Indian
health schedules print ("Sum Insured", "Cumulative Bonus", "Period of
Insurance"). It is deterministic and reports the page and the line each value
was read from, so the user can check it. It is *not* validated on real
customer schedules: the project holds none, and the 353 published specimens
are almost all life-insurance (``data/reference/policy_schedule_layout.json``:
a room-rent entry in 1 of 116, a deductible entry in 6). The measured number in
``reports/A2_personal_estimate.md`` is on synthetic schedules and says so.

**A value read twice with two different answers is not a value.** If a
schedule prints two different sums insured (a base and a top-up, or last
year's and this year's), the field comes back as a conflict with both
readings, and the user is asked. Picking one would be a guess.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from ..schemas.policy_spec import PolicySpec
from .policy import Member, PersonalPolicy, Provided, from_schedule

RUPEES = r"(?:Rs\.?|INR|₹|Rupees)?\s*"
AMOUNT = r"(\d[\d,]*(?:\.\d{1,2})?)"
NIL = r"(nil|none|not\s+applicable|n\.?\s?a\.?|no)\b"
DATE = (r"(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{4}|\d{4}-\d{2}-\d{2}|"
        r"\d{1,2}(?:st|nd|rd|th)?[\s\-]+[A-Za-z]{3,9}[\s\-,]+\d{4})")
SEP = r"\s*(?:\([^)\n]{0,40}\))?\s*[:\-–]?\s*"

MONTHS = {m: i for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
     "nov", "dec"), start=1)}

RELATIONS = ("self", "spouse", "wife", "husband", "son", "daughter", "father",
             "mother", "father-in-law", "mother-in-law", "child", "dependent child")


@dataclass
class Reading:
    """One place a field was read."""

    value: object
    page: int
    quote: str


@dataclass
class ScheduleResult:
    readings: dict[str, list[Reading]] = field(default_factory=dict)
    #: Fields read more than once with different values: {field: [values]}.
    conflicts: dict[str, list] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def one(self, name: str) -> Reading | None:
        """The reading for a field, or None when absent or conflicting."""
        if name in self.conflicts:
            return None
        got = self.readings.get(name)
        return got[0] if got else None


def parse_amount(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.replace(",", ""))
    except (InvalidOperation, AttributeError):
        return None


def parse_date(raw: str) -> date | None:
    """Indian order: day first. ``03/04/2025`` is 3 April."""
    s = raw.strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
    else:
        m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", s)
        if m:
            d, mo, y = int(m[1]), int(m[2]), int(m[3])
        else:
            m = re.fullmatch(
                r"(\d{1,2})(?:st|nd|rd|th)?[\s\-]+([A-Za-z]{3,9})[\s\-,]+(\d{4})", s)
            if not m:
                return None
            mo = MONTHS.get(m[2][:3].lower())
            if mo is None:
                return None
            d, y = int(m[1]), int(m[3])
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def _line_of(text: str, pos: int) -> str:
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    return " ".join(text[start: end if end != -1 else len(text)].split())[:200]


def _collect(pages: list[str], pattern: str, convert) -> list[Reading]:
    out = []
    rx = re.compile(pattern, re.IGNORECASE)
    for n, text in enumerate(pages, start=1):
        for m in rx.finditer(text):
            value = convert(m)
            if value is not None:
                out.append(Reading(value, n, _line_of(text, m.start())))
    return out


def _money_or_nil(m: re.Match) -> Decimal | None:
    if m.group("nil"):
        return Decimal(0)
    return parse_amount(m.group("amt"))


def _money_field(label: str) -> str:
    return (rf"(?<![A-Za-z]){label}{SEP}(?:(?P<nil>{NIL})|{RUPEES}(?P<amt>\d[\d,]*(?:\.\d{{1,2}})?))")


def parse_schedule(pages: list[str]) -> ScheduleResult:
    """Read every field this module knows from the pages of one schedule."""
    res = ScheduleResult()

    def put(name: str, readings: list[Reading]) -> None:
        if not readings:
            return
        distinct = []
        for r in readings:
            if r.value not in [d.value for d in distinct]:
                distinct.append(r)
        res.readings[name] = distinct
        if len(distinct) > 1:
            res.conflicts[name] = [d.value for d in distinct]
            res.notes.append(
                f"{name}: read {len(distinct)} different values "
                f"({', '.join(str(d.value) for d in distinct)}); "
                f"not used until you confirm which is right")

    put("policy_number", _collect(
        pages, r"(?:policy|certificate)\s*(?:no\.?|number)" + SEP
        + r"([A-Z0-9][A-Z0-9/\-]{5,})",
        lambda m: m.group(1).strip().rstrip("-/") if re.search(r"\d", m.group(1)) else None))

    put("sum_insured", _collect(
        pages, r"(?<![A-Za-z])(?:base\s+|basic\s+|total\s+)?sum\s+insured"
        + SEP + RUPEES + AMOUNT,
        lambda m: _at_least(parse_amount(m.group(1)), 10000)))

    put("cumulative_bonus", _collect(
        pages, _money_field(r"(?:cumulative|no[\s\-]?claim)\s+bonus(?:\s+amount|\s+accrued)?"),
        _money_or_nil))

    put("deductible", _collect(
        pages, _money_field(r"(?:aggregate\s+|annual\s+|voluntary\s+)?deductible"),
        _money_or_nil))

    put("co_pay_pct", _collect(
        pages, r"(?<![A-Za-z])(?:voluntary\s+)?co-?\s?pay(?:ment)?" + SEP
        + rf"(?:(?P<nil>{NIL})|(?P<pct>\d{{1,2}}(?:\.\d)?)\s*%)",
        lambda m: Decimal(0) if m.group("nil") else Decimal(m.group("pct"))))

    put("room_limit_per_day", _collect(
        pages, r"room\s+(?:rent|charges?)(?:\s+limit)?" + SEP + RUPEES + AMOUNT
        + r"\s*(?:/-)?\s*(?:per\s+day|/\s*day|a\s+day)",
        lambda m: _at_least(parse_amount(m.group(1)), 100)))

    put("room_category", _collect(
        pages, r"room\s+(?:category|type|eligibility)" + SEP + r"([A-Za-z][A-Za-z /\-]{3,40})",
        lambda m: " ".join(m.group(1).split())))

    period = _collect(
        pages, r"(?:policy\s+period|period\s+of\s+insurance|policy\s+term)"
        + r"[^\n]{0,30}?" + DATE + r"\s*(?:to|till|until|-|–)\s*" + DATE,
        lambda m: (parse_date(m.group(1)), parse_date(m.group(2)))
        if parse_date(m.group(1)) and parse_date(m.group(2)) else None)
    put("policy_start", [Reading(r.value[0], r.page, r.quote) for r in period])
    put("policy_end", [Reading(r.value[1], r.page, r.quote) for r in period])
    if "policy_start" not in res.readings:
        put("policy_start", _collect(
            pages, r"(?:policy\s+start\s+date|risk\s+commencement\s+date|"
            r"date\s+of\s+commencement|valid\s+from)" + SEP + DATE,
            lambda m: parse_date(m.group(1))))
        put("policy_end", _collect(
            pages, r"(?:policy\s+(?:end|expiry)\s+date|valid\s+(?:till|upto|up\s+to))"
            + SEP + DATE, lambda m: parse_date(m.group(1))))

    put("continuous_since", _collect(
        pages, r"(?:date\s+of\s+first\s+(?:policy\s+)?inception|first\s+inception\s+date|"
        r"first\s+policy\s+(?:inception|start)\s+date|"
        r"continuous\s+cover(?:age)?\s+(?:since|from)|insured\s+since|"
        r"member\s+since|date\s+of\s+first\s+enrol+ment)" + SEP + DATE,
        lambda m: parse_date(m.group(1))))

    put("declared_conditions", _collect(
        pages, r"pre-?\s?existing\s+(?:diseases?|conditions?|illness(?:es)?)"
        r"(?:\s+declared)?" + r"\s*[:\-–]\s*([^\n]{2,120})",
        _conditions))

    members = _members(pages, res.readings.get("policy_start"))
    if members:
        res.readings["members"] = [members]

    return res


def _at_least(value: Decimal | None, floor: int) -> Decimal | None:
    return value if value is not None and value >= floor else None


def _conditions(m: re.Match) -> tuple[str, ...] | None:
    raw = m.group(1).strip().rstrip(".")
    if re.fullmatch(NIL.replace(r"\b", "") + r".*", raw, re.IGNORECASE) and len(raw) < 20:
        return ()
    parts = [p.strip() for p in re.split(r",|;|\band\b", raw) if p.strip()]
    return tuple(parts) if parts else None


def _members(pages: list[str], start: list[Reading] | None) -> Reading | None:
    """Rows of the insured-members table: a name, a relation, and an age or a
    date of birth, in any order on one line."""
    as_of = start[0].value if start and len(start) == 1 else None
    rel_rx = re.compile(r"(?<![A-Za-z])(" + "|".join(
        sorted((re.escape(r) for r in RELATIONS), key=len, reverse=True))
        + r")(?![A-Za-z])", re.IGNORECASE)
    found: list[Member] = []
    first_page, quotes = None, []
    for n, text in enumerate(pages, start=1):
        for line in text.splitlines():
            rel = rel_rx.search(line)
            if not rel:
                continue
            rest = line[:rel.start()] + " " + line[rel.end():]
            dob = re.search(DATE, rest)
            age = None
            if dob and parse_date(dob.group(1)):
                born = parse_date(dob.group(1))
                rest = rest.replace(dob.group(1), " ")
                if as_of:
                    age = as_of.year - born.year - (
                        (as_of.month, as_of.day) < (born.month, born.day))
            else:
                a = re.search(r"(?<!\d)(\d{1,3})\s*(?:years?|yrs?)?(?!\d)",
                              re.sub(r"^\s*\d+[.)]?\s+", " ", rest))
                if a and 0 <= int(a.group(1)) <= 120:
                    age = int(a.group(1))
                    rest = rest.replace(a.group(0), " ", 1)
            # Single spaces only: columns are separated by runs of spaces, and
            # the next column ("Hypertension") is not part of the name.
            name = re.search(r"[A-Z][A-Za-z.]+(?: [A-Z][A-Za-z.]+){0,3}", rest)
            if age is None or not name:
                continue
            found.append(Member(name=name.group(0).strip(), age=age,
                                relation=rel.group(1).lower()))
            first_page = first_page or n
            quotes.append(" ".join(line.split()))
    if not found:
        return None
    return Reading(found, first_page or 1, " | ".join(quotes)[:300])


def to_personal(spec: PolicySpec, res: ScheduleResult) -> PersonalPolicy:
    """A PersonalPolicy holding what the schedule stated, and nothing else."""
    def take(name: str) -> Provided:
        r = res.one(name)
        if r is None:
            return Provided()
        value = list(r.value) if isinstance(r.value, tuple) else r.value
        return from_schedule(value, r.page, r.quote)

    return PersonalPolicy(
        spec=spec,
        **{name: take(name) for name in (
            "policy_number", "sum_insured", "cumulative_bonus", "deductible",
            "co_pay_pct", "room_limit_per_day", "room_category", "policy_start",
            "policy_end", "continuous_since", "members", "declared_conditions")})


def pages_from_pdf(data: bytes) -> tuple[list[str] | None, str]:
    """Text of each page of an uploaded PDF, read in memory.

    Returns ``(None, reason)`` when no PDF reader is installed or the file has
    no text layer; the caller then asks for pasted text instead.
    """
    import io
    try:
        import pdfplumber
    except ImportError:
        return None, ("no PDF reader is installed on this machine "
                      "(pip install pdfplumber); paste the schedule's text instead")
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = [(p.extract_text() or "") for p in pdf.pages[:20]]
    except Exception as exc:                                      # noqa: BLE001
        return None, f"the file could not be read as a PDF ({type(exc).__name__})"
    if not any(p.strip() for p in pages):
        return None, ("the PDF has no text layer (it is a scan); "
                      "paste the text, or type the values in")
    return pages, ""
