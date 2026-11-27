"""Eligibility facts from a health wording: entry ages, sum-insured options, maternity.

Asked for by Track A (TASKS.md, NEEDS-B "(A1) Eligibility facts are not
parsed") for the advisor's ``filter_eligible``. Same rules as the rest of the
wording parser (``wording_spec``): anchored patterns only, every value keeps
the page and the verbatim span it came from, and a fact the wording does not
state stays absent. No language model, no per-policy patches.

Most retail wordings leave entry ages and the sum-insured menu to the
prospectus or the schedule, so low fill rates here are the documents, not the
reader: ``results/eligibility_facts.json`` measures them.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING

from ..schemas.policy_spec import AgeBound, Limit, LimitBasis, SumInsuredOptions

if TYPE_CHECKING:  # pragma: no cover
    from .wording_spec import Document, Hit

_S = re.compile(r"\s+")


def _clean(text: str, limit: int = 300) -> str:
    return _S.sub(" ", text).strip()[:limit]


def _hit(doc: Document, value, start: int, end: int, *, pad: int = 40):
    """A Hit whose quote is the matched span plus a little context, on its page."""
    from .wording_spec import Hit
    lo, hi = doc.page_span(start)
    return Hit(value, doc.page_of(start),
               _clean(doc.full[max(start - pad, lo): min(end + pad, hi)], 360))


# ---------------------------------------------------------------- entry ages

_UNIT = r"(days?|months?|years?|yrs?)"
_NUM = r"(\d{1,3})"
_TO = r"\s*(?:to|-|–|till|up\s*to|upto|and)\s*"


def _unit(raw: str | None) -> str:
    raw = (raw or "years").lower()
    return "days" if raw.startswith("day") else "months" if raw.startswith("month") else "years"


def _bound(number: str | None, unit: str | None) -> AgeBound | None:
    if number is None:
        return None
    n = int(number)
    u = _unit(unit)
    if (u == "years" and n > 100) or (u == "days" and n > 1000) or (u == "months" and n > 300):
        return None
    return AgeBound(value=n, unit=u)


NO_LIMIT = AgeBound(value=None)

#: "Entry age for Adults is 18 years - 65 Years", "Entry Age: 18 years to 65
#: years", "age at entry: 91 days to 65 years".
ENTRY_RANGE = re.compile(
    rf"(?is)\b(?:entry\s+age|age\s+at\s+(?:the\s+time\s+of\s+)?entry|age\s+of\s+entry)"
    rf"(?:\s+(?:for|of)\s+(adults?|children|child|dependent\s+child(?:ren)?))?"
    rf"\s*(?:is|:|-|–|shall\s+be|would\s+be)?\s*(?:from\s+|between\s+)?{_NUM}\s*{_UNIT}?{_TO}{_NUM}\s*{_UNIT}")
#: Activ One's benefit table: "Minimum - 18 Years, Maximum - No capping".
MIN_MAX_ROW = re.compile(
    rf"(?is)\bminimum\s*[-–:]\s*{_NUM}\s*{_UNIT},?\s*maximum\s*[-–:]\s*"
    rf"(?:{_NUM}\s*{_UNIT}|(no\s+(?:capping|cap|limit|bar|upper\s+(?:age\s+)?limit)))")
#: "Minimum Entry Age Maximum Entry Age 1 day No Limit" (a two-cell table).
MIN_MAX_TABLE = re.compile(
    rf"(?is)\bminimum\s+entry\s+age\s+maximum\s+entry\s+age\s+{_NUM}\s*{_UNIT}\s+"
    rf"(?:{_NUM}\s*{_UNIT}|(no\s+(?:limit|capping|bar)))")
MAX_ENTRY = re.compile(
    rf"(?is)\bmaximum\s+(?:entry\s+age|age\s+(?:at|of)\s+entry)\b[^.\d]{{0,40}}?"
    rf"(?:{_NUM}\s*{_UNIT}|(no\s+(?:limit|capping|bar)))")
MIN_ENTRY = re.compile(
    rf"(?is)\bminimum\s+(?:entry\s+age|age\s+(?:at|of)\s+entry)\b[^.\d]{{0,40}}?{_NUM}\s*{_UNIT}")
#: "There is no Minimum or Maximum entry age", "no upper age limit for entry".
NO_ENTRY_LIMITS = re.compile(
    r"(?is)\bno\s+minimum\s+(?:or|and|/)\s+maximum\s+(?:entry\s+age|age\s+(?:at|of)\s+entry)")
NO_MAX_ENTRY = re.compile(
    r"(?is)\bno\s+(?:maximum|upper)\s+(?:entry\s+age|age\s+limit\s+(?:for|at|on)\s+entry"
    r"|age\s+(?:at|of)\s+entry)")
#: "Policy can be availed by persons between the age of 18 years up to 65 years
#: as Proposer" (Corona Kavach).
AVAILED_BY = re.compile(
    rf"(?is)\bavailed\s+by\s+persons\s+between\s+the\s+ages?\s+of\s+{_NUM}\s*{_UNIT}?{_TO}{_NUM}\s*{_UNIT}")
#: "Dependent Child (Floater / Multi Individual) - 91 Days to 25 Years",
#: "Dependent Children ... between the age 3 months to 25 years".
CHILD_RANGE = re.compile(
    rf"(?is)\bdependent\s+child(?:ren)?\b(?:[^.;]|(?<=\bi)\.|(?<=\be)\.){{0,100}}?(?:between\s+the\s+ages?\s+(?:of\s+)?|from\s+|[-–:]\s*)"
    rf"(?:{_NUM}|(day\s+one))\s*{_UNIT}?{_TO}{_NUM}\s*{_UNIT}")
#: "... and from 91 days to 21 years (last birthday) for children".
CHILD_TRAILING = re.compile(
    rf"(?is)\bfrom\s+{_NUM}\s*{_UNIT}{_TO}{_NUM}\s*{_UNIT}[^.;]{{0,40}}?\bfor\s+(?:dependent\s+)?children")
#: An age range for something other than entering the policy.
NOT_ENTRY = re.compile(
    r"(?i)female|maternity|woman|women|intending|surroga|oocyte|bariatric|health\s+check"
    r"|new[\s-]*born|fitness|steps|wellness|discount|personal\s+accident|accidental\s+death"
    r"|critical\s+illness|premium\s+will|renewal\s+premium")


def _context_ok(doc: Document, start: int, before: int = 120) -> bool:
    lo, _ = doc.page_span(start)
    return not NOT_ENTRY.search(doc.full[max(lo, start - before): start])


def entry_ages(doc: Document) -> dict[str, Hit]:
    """{"min", "max", "child_min", "child_max"} -> Hit, for whatever is stated.

    The first statement in document order wins for each slot; a slot is never
    filled from a sentence about maternity, wellness or a benefit's own age
    condition (``NOT_ENTRY``).
    """
    full = doc.full
    found: dict[str, Hit] = {}

    def put(slot: str, bound: AgeBound | None, m: re.Match[str]) -> None:
        if bound is not None and slot not in found:
            found[slot] = _hit(doc, bound, m.start(), m.end())

    for m in ENTRY_RANGE.finditer(full):
        if not _context_ok(doc, m.start()) or NOT_ENTRY.search(m.group(0)):
            continue
        who = (m.group(1) or "").lower()
        lo_b, hi_b = _bound(m.group(2), m.group(3) or m.group(5)), _bound(m.group(4), m.group(5))
        if who.startswith(("child", "dependent")):
            put("child_min", lo_b, m)
            put("child_max", hi_b, m)
        else:
            put("min", lo_b, m)
            put("max", hi_b, m)
    for m in MIN_MAX_ROW.finditer(full):
        if not _context_ok(doc, m.start(), 60):
            continue
        put("min", _bound(m.group(1), m.group(2)), m)
        put("max", NO_LIMIT if m.group(5) else _bound(m.group(3), m.group(4)), m)
    for m in MIN_MAX_TABLE.finditer(full):
        put("min", _bound(m.group(1), m.group(2)), m)
        put("max", NO_LIMIT if m.group(5) else _bound(m.group(3), m.group(4)), m)
    for m in NO_ENTRY_LIMITS.finditer(full):
        put("min", NO_LIMIT, m)
        put("max", NO_LIMIT, m)
    for m in NO_MAX_ENTRY.finditer(full):
        if _context_ok(doc, m.start()):
            put("max", NO_LIMIT, m)
    for m in MAX_ENTRY.finditer(full):
        if not _context_ok(doc, m.start()):
            continue
        # "Insured dependent child's maximum entry age should be up to 25 years"
        if re.search(r"(?i)child", full[max(0, m.start() - 40): m.start()]):
            put("child_max", _bound(m.group(1), m.group(2)), m)
            continue
        put("max", NO_LIMIT if m.group(3) else _bound(m.group(1), m.group(2)), m)
    for m in MIN_ENTRY.finditer(full):
        if _context_ok(doc, m.start()) and not re.search(
                r"(?i)child|individual", full[max(0, m.start() - 40): m.start()]):
            put("min", _bound(m.group(1), m.group(2)), m)
    for m in AVAILED_BY.finditer(full):
        put("min", _bound(m.group(1), m.group(2) or m.group(4)), m)
        put("max", _bound(m.group(3), m.group(4)), m)
    for pat in (CHILD_RANGE, CHILD_TRAILING):
        for anchor in re.finditer(r"(?i)\bdependent\s+child|\bfrom\s+\d", full):
            m = pat.match(full, anchor.start())
            if m is None or re.search(r"(?i)new[\s-]*born|waiting|period|cover|sum\s+insured",
                                      m.group(0)) or not _context_ok(doc, m.start(), 60):
                continue
            if pat is CHILD_RANGE:
                first = (AgeBound(value=1, unit="days") if m.group(2)
                         else _bound(m.group(1), m.group(3) or m.group(5)))
                last = _bound(m.group(4), m.group(5))
            else:
                first, last = _bound(m.group(1), m.group(2)), _bound(m.group(3), m.group(4))
            if first is None or last is None or last.years <= first.years:
                continue
            put("child_min", first, m)
            put("child_max", last, m)
    # A maximum below the minimum is a misread pair: keep neither.
    for lo_k, hi_k in (("min", "max"), ("child_min", "child_max")):
        lo_v = found.get(lo_k)
        hi_v = found.get(hi_k)
        if lo_v and hi_v and lo_v.value.years is not None and hi_v.value.years is not None \
                and hi_v.value.years < lo_v.value.years:
            found.pop(lo_k)
            found.pop(hi_k)
    return found


# ------------------------------------------------------- sum-insured options

_AMOUNT = re.compile(
    r"(?i)(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?|\d{1,3}(?:,\d{2,3})+)\s*"
    r"(lakhs?|lacs?|lac\b|l\b|crores?|cr\b|k\b)?(?:\s*/-)?")
_UNIT_VALUE = {"l": Decimal(100_000), "c": Decimal(10_000_000), "k": Decimal(1_000)}

#: "Sum Insured : 2L / 3L/ 4L/ 5L/ 7L/ 10L", "Base Sum Insured: 1Lacs, 2Lacs ...",
#: "Sum Insured : 50k to 10L (in multiple of 50k)", "Coverage options of ₹ 2, 3,
#: 4 ... and 10 lakhs". The label must be followed by a colon or dash (or be
#: "coverage options of"), which keeps out "sum insured available for each
#: individual is Rs 5,00,000" in the CIS premium illustrations.
SI_LABEL = re.compile(
    r"(?i)\b(?:(?:base\s+|floater\s+|individual\s+)?sum\s+insured\s*(?:options?)?\s*"
    r"(?:\((?:in\s+)?(?:rs\.?|inr|₹)[^)]{0,10}\))?\s*[:\-–]"
    r"|sum\s+insured\s+options?\s+(?:of|are|is|available)\s*:?"
    r"|coverage\s+options?\s+of)\s*")
_LIST_TAIL = re.compile(
    r"(?i)^((?:(?:rs\.?|inr|₹)?\s*\d[\d,.]*\s*(?:lakhs?|lacs?|lac\b|l\b|crores?|cr\b|k\b)?(?:\s*/-)?"
    r"\s*(?:,\s*and\b|/|,|&|\band\b|\bor\b|to|-|–)\s*){1,20}"
    r"(?:rs\.?|inr|₹)?\s*\d[\d,.]*\s*(?:lakhs?|lacs?|lac\b|l\b|crores?|cr\b|k\b)?(?:\s*/-)?)")
_MULTIPLES = re.compile(
    r"(?i)^\s*\(?\s*in\s+multiples?\s+of\s+(?:rs\.?|inr|₹)?\s*(\d[\d,.]*)\s*"
    r"(lakhs?|lacs?|lac\b|l\b|crores?|cr\b|k\b)?")
#: The list belongs to a benefit, not to the policy ("Available for Sum Insured -
#: 2/3/5 L only", "Sum Insured: 5 Lakhs- 10Lakhs" heading a health-check table,
#: Activ One's "10% Discount Applicable Base Sum Insured Options - INR 10 ...").
SI_NOT_OPTIONS = re.compile(
    r"(?i)premium|illustration|available\s+for\s*$|for\s+sum\s+insured\s*$|health\s+check"
    r"|applicable\s*(?:on|for|to)?\s*$|discount")


def _rupees(number: str, unit: str | None) -> Decimal | None:
    try:
        n = Decimal(number.replace(",", ""))
    except InvalidOperation:
        return None
    if unit:
        n *= _UNIT_VALUE[unit[0].lower()]
    return n


def _parse_list(text: str) -> tuple[list[Decimal], bool]:
    """Amounts in a list like "2, 3, 4 and 10 lakhs" or "50k to 10L"; and whether
    it was a range. A bare number takes the next stated unit ("2, 3 ... 10 lakhs")."""
    tokens = list(_AMOUNT.finditer(text))
    is_range = bool(re.search(r"(?i)\d\s*(?:lakhs?|lacs?|l|cr|k)?\s*(?:to|-|–)\s*(?:rs\.?|inr|₹)?\s*\d", text))
    out: list[Decimal] = []
    pending: list[str] = []
    for t in tokens:
        number, unit = t.group(1), t.group(2)
        if unit is None and "," not in number and Decimal(number) < 1000:
            pending.append(number)
            continue
        for p in pending:
            v = _rupees(p, unit)
            if v is not None:
                out.append(v)
        pending = []
        v = _rupees(number, unit)
        if v is not None:
            out.append(v)
    return out, is_range


def sum_insured_options(doc: Document) -> tuple[SumInsuredOptions, list[Hit]] | None:
    full = doc.full
    amounts: set[Decimal] = set()
    hits: list[Hit] = []
    is_range = False
    step: Decimal | None = None
    skipped_until = -1
    for m in SI_LABEL.finditer(full):
        lo, hi = doc.page_span(m.start())
        # A list straight after a skipped one is the next column of the same
        # table row (Activ One: two "Applicable ... Options" lists side by side).
        if (SI_NOT_OPTIONS.search(full[max(lo, m.start() - 60): m.start()])
                or m.start() <= skipped_until):
            skipped_until = m.end() + 250
            continue
        tail = full[m.end(): min(hi, m.end() + 200)]
        lm = _LIST_TAIL.match(tail)
        if not lm:
            continue
        values, ranged = _parse_list(lm.group(1))
        # A plausible menu: at least two amounts, each from Rs 10,000 to Rs 100 crore.
        values = [v for v in values if Decimal(10_000) <= v <= Decimal(1_000_000_000)]
        if len(values) < 2:
            continue
        after = tail[lm.end(): lm.end() + 80]
        if re.match(r"(?i)\s*(?:TEST|complete\s+blood|per\s+eye|up\s*to)", after):
            continue
        mult = _MULTIPLES.match(after)
        if ranged and mult:
            step = _rupees(mult.group(1), mult.group(2))
        is_range = is_range or (ranged and len(values) == 2)
        amounts.update(values)
        end = m.end() + lm.end() + (mult.end() if mult else 0)
        hits.append(_hit(doc, sorted(values), m.start(), end, pad=0))
        if len(hits) >= 6:
            break
    if not amounts:
        return None
    ordered = sorted(amounts)
    return (SumInsuredOptions(amounts=ordered, min_amount=ordered[0], max_amount=ordered[-1],
                              is_range=is_range and len(ordered) == 2, step=step), hits)


# ----------------------------------------------------------------- maternity

_BENEFIT_WORD = r"bene(?:fi|ﬁ)ts?"
#: A maternity benefit clause: the heading ("Maternity Benefit", "Maternity
#: Cover", Star's "Delivery Expenses"), then a cover verb or an amount within
#: about two lines. Definitions ("Maternity expenses shall include / means")
#: and the Excl18 text are not benefits.
MATERNITY_BENEFIT = re.compile(
    rf"(?is)\b(?:maternity(?:\s*(?:&|and)\s*new[\s-]*born)?\s+(?:{_BENEFIT_WORD}|expenses?|cover(?:age)?|treatment)"
    r"|delivery\s+expenses|delivery\s+and\s+new[\s-]*born)\b"
    r"(?!\s*(?:shall\s+(?:include|mean)|means|:\s*shall|\(\s*code|excl))"
    r"(?:[^.]|\.(?=\w)){0,220}?"
    r"(?:we\s+(?:will|shall)\s+(?:pay|indemnify|cover|reimburse)|the\s+company\s+(?:shall|will)\s+(?:pay|indemnify)"
    r"|\bindemnif(?:y|ies)\b|\bcovered\b|\bshall\s+pay\b|\bpayable\b|\bprovides?\b"
    r"|\b(?:minimum|maximum|up\s*to|upto)\s+(?:rs\.?|inr|₹)|\bup\s*to\s+\d{1,2}\s*%\s*of)")
#: The benefit is negated or listed as not payable.
MATERNITY_NEGATED = re.compile(
    r"(?i)\bnot\s+(?:be\s+)?(?:covered|payable)\b|\bwill\s+not\b|\bwhat\s+is\s+not\s+covered\b"
    r"|\bnot\s+payable\s+under\b|\bexclu|surroga|oocyte")
#: Where the benefit is something the buyer opts for, or only in some plans.
MATERNITY_OPTIONAL = re.compile(
    r"(?i)\boptional\b|\bopt(?:ed|s)?\b|\badd[\s-]*on\b|\bif\s+chosen\b|\bunder\s+(?:the\s+)?"
    r"[A-Z][A-Za-z]+\s+(?:and\s+[A-Z][A-Za-z]+\s+)?plans?\b|\bplans?\s+[A-Z0-9]|\bnot\s+available\b"
    r"|\bvariant\b|\bavailable\s+(?:only\s+)?(?:under|in|with)\b|\bonly\s+under\b")
#: The standard exclusion, tied to its code.
MATERNITY_EXCLUDED = re.compile(
    r"(?is)\bmaternity\b[^.]{0,60}?(?:code\s*[-–:]?\s*)?excl\s*18\b"
    r"|\bexcl\s*18\s*[-–:.)]?\s*maternity\b")
#: A mention of maternity inside the exclusion list or a definition.
MATERNITY_EXCL_OR_DEF = re.compile(
    r"(?i)excl\s*1[78]|traceable\s+to\s+childbirth|shall\s+include|\bmeans\b|shall\s+mean"
    r"|\bexclusions?\b|\bexcluded\b|except\s+to\s+the\s+extent|not\s+(?:be\s+)?covered|will\s+not"
    # and mentions that say nothing about cover: hospital names in the list of
    # excluded providers, network discounts.
    r"|maternity\s+(?:centre|center|&\s*nursing|and\s+nursing|home|hospital|clinic)"
    r"|discounts?\b|special\s+rates")
MATERNITY_WAIT = re.compile(
    r"(?is)maternity.{0,300}?waiting\s+period\s+(?:of\s+|:\s*|[-–]\s*)?(\d{1,2})\s*(months|years)"
    r"|maternity.{0,200}?(?:after|completion\s+of)\s+(\d{1,2})\s*(months|years)\s+of\s+"
    r"continuous\s+coverage"
    r"|maternity[^.]{0,60}?:\s*(\d{1,2})\s*(months|years)\b")
MATERNITY_LIMIT = re.compile(
    r"(?is)\b(?:maternity|delivery)\b[^.]{0,220}?(?:up\s*to|upto|maximum\s+of|limited\s+to|capped\s+at"
    r"|sub[\s-]*limit\s+of)"
    r"\s*(?:(?:rs\.?|inr|₹|`)\s*(\d[\d,]*)\s*(lakhs?|lacs?|l\b)?|(\d{1,2})\s*%\s*of\s+(?:the\s+)?"
    r"(?:base\s+|basic\s+)?sum\s+insured)")
#: A second amount right after the limit: the limit varies by plan or sum insured.
_ANOTHER_AMOUNT = re.compile(r"(?i)(?:rs\.?|inr|₹|`)\s*\d|\d{1,2}\s*%\s*of")
#: A percentage cap with a rupee maximum cannot be held in one Limit.
_RUPEE_MAX_AFTER = re.compile(r"(?i)^[^.]{0,30}?\bmax(?:imum)?\.?\s+(?:of\s+)?(?:rs\.?|inr|₹|`)?\s*\d")
#: What the limit is per, read right after it.
_PER = re.compile(r"(?i)^[\s/-]*(?:per|each|in\s+a)\s+(policy\s+(?:period|year)|delivery|event|claim"
                  r"|pregnancy|hospitali[sz]ation)")
#: Another benefit's own waiting period inside the window ("HIV / AIDS
#: (waiting period of 4 years)" in a benefit table).
_OTHER_BENEFIT = re.compile(
    r"(?i)\bHIV\b|\bAIDS\b|mental|psychiatric|organ\s+donor|bariatric|cancer|critical\s+illness"
    r"|cataract|pre[\s-]*existing|\bPED\b|infertility|assisted\s+reproduct")
#: A section heading for optional covers, and one for the base cover.
_OPTIONAL_HEADING = re.compile(r"(?i)\boptional\s+(?:benefits?|covers?|extensions?)\b")
_BASE_HEADING = re.compile(r"(?i)\b(?:base|basic|in[\s-]*built|core)\s+(?:benefits?|covers?)\b"
                           r"|\bpolicy\s+coverage\b|\bwhat\s+the\s+policy\s+covers\b")


def maternity(doc: Document, excl18_coded: bool) -> tuple[dict[str, Hit], str | None]:
    """({"cover", "waiting_months", "sub_limit"} -> Hit, note).

    ``cover`` is "base" when a benefit clause is found with no optional or
    plan cue near it, "optional" when such a cue is there, and "excluded" only
    when there is no benefit clause, the standard maternity exclusion (Excl18)
    is cited, and maternity is not mentioned anywhere else. A wording that
    mentions maternity outside its exclusion and definition but has no benefit
    clause this can read is left absent, with the note saying so.
    ``excl18_coded`` is whether the exclusion parser found Excl18.
    """
    full = doc.full
    out: dict[str, Hit] = {}
    benefit = None
    for m in MATERNITY_BENEFIT.finditer(full):
        lo, hi = doc.page_span(m.start())
        before = full[max(lo, m.start() - 120): m.start()]
        if MATERNITY_EXCL_OR_DEF.search(before[-60:]) or MATERNITY_NEGATED.search(before + m.group(0)):
            continue
        benefit = m
        break
    if benefit is not None:
        lo, hi = doc.page_span(benefit.start())
        near = full[max(lo, benefit.start() - 160): min(hi, benefit.end() + 160)]
        status = "optional" if MATERNITY_OPTIONAL.search(near) else "base"
        if status == "base":
            # Listed under an "Optional Benefits" heading that comes after the
            # last base-cover heading (Care's CIS and wordings number optional
            # benefits 3.2.x under one heading, pages before the item).
            back = full[max(0, benefit.start() - 6000): benefit.start()]
            opt_h = [h.start() for h in _OPTIONAL_HEADING.finditer(back)]
            base_h = [h.start() for h in _BASE_HEADING.finditer(back)]
            if opt_h and (not base_h or opt_h[-1] > base_h[-1]):
                status = "optional"
        out["cover"] = _hit(doc, status, benefit.start(), benefit.end(), pad=60)
    else:
        def page_window(m: re.Match[str]) -> str:
            lo, hi = doc.page_span(m.start())
            return full[max(lo, m.start() - 80): min(hi, m.end() + 120)]

        other = [m for m in re.finditer(r"(?i)\bmaternity\b", full)
                 if not MATERNITY_EXCL_OR_DEF.search(page_window(m))]
        ex = MATERNITY_EXCLUDED.search(full) or (
            re.search(r"(?i)excl\s*18", full) if excl18_coded else None)
        if ex and not other:
            out["cover"] = _hit(doc, "excluded", ex.start(), ex.end(), pad=80)
            return out, None
        if other:
            return out, ("maternity is mentioned outside its exclusion and definition "
                         f"(p. {doc.page_of(other[0].start())}) but no benefit clause was read; "
                         "cover not determined")
        return out, None
    w = MATERNITY_WAIT.search(full, max(0, benefit.start() - 400))
    if w and _OTHER_BENEFIT.search(w.group(0)):
        w = None
    if w:
        number, unit = next((w.group(i), w.group(i + 1)) for i in (1, 3, 5) if w.group(i))
        months = int(number) * (12 if unit.lower().startswith("year") else 1)
        if 9 <= months <= 72:
            out["waiting_months"] = _hit(doc, months, max(w.start(), w.end() - 80), w.end(), pad=20)
    lim = MATERNITY_LIMIT.search(full, max(0, benefit.start() - 40))
    after = full[lim.end(): lim.end() + 80] if lim else ""
    if lim and not _ANOTHER_AMOUNT.search(after) and not _RUPEE_MAX_AFTER.search(after):
        per_m = _PER.match(after)
        per = (per_m.group(1).lower() if per_m else "")
        per = ("policy_year" if per.startswith("policy") else
               "hospitalisation" if per.startswith("hospital") else "event")
        limit = None
        if lim.group(1):
            amount = _rupees(lim.group(1), lim.group(2))
            if amount is not None and Decimal(5_000) <= amount <= Decimal(1_000_000):
                limit = Limit(basis=LimitBasis.ABSOLUTE, amount=amount, per=per)
        else:
            pct = Decimal(lim.group(3))
            if 0 < pct <= 50:
                limit = Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=pct, per=per)
        if limit is not None:
            end = lim.end() + (per_m.end() if per_m else 0)
            out["sub_limit"] = _hit(doc, limit, max(lim.start(), lim.end() - 220), end, pad=20)
    return out, None
