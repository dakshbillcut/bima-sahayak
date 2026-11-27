"""A6: read an uploaded health or life schedule into fields the user confirms.

This replaces fetching from an account aggregator or ABHA (FEATURES row 14):
the user uploads, or pastes, their own documents. Nothing is fetched from any
account and nothing is stored; a PDF is read in memory as A2 reads it
(``bima.personal.schedule.pages_from_pdf``), and the API says ``stored: false``.

**Health.** A2's schedule reader (``parse_schedule``) does the work: sum
insured, bonus, deductible, co-pay, room limit, dates, members, declared
conditions. Three things A6 needs are read here on top, with the same helpers
and the same rule that a field read twice with two different values is a
conflict for the user to settle, never a pick:

* the **premium** as the schedule prints it (a total or gross premium is the
  ``premium``; a net or basic premium before tax is ``premium_before_tax``);
* the **premium frequency** (mode of payment);
* whether the cover is a **family floater** or individual;
* any **UIN** on the page, which is matched against the parsed library.

**Life.** A schedule or policy bond: sum assured, premium and its frequency,
the dates (commencement, maturity, next due), the policy and premium-paying
terms, the life assured, the plan name and the UIN. The UIN's fourth character
says linked or non-linked (Master Circular on Life Insurance Products, clause
84, C2; ``bima.ulip.products.decode``), and IRDAI's list of life products says
which insurer and product it is. The plan type is read from those two only,
labelled with where it came from, and left empty when neither says.

**Not validated on real schedules.** The project holds none (A2's report says
why); the measured figures in ``reports/A6_my_policies.md`` are on synthetic
schedules and say so.
"""
from __future__ import annotations

import re
from decimal import Decimal

from ..personal.policy import search_library
from ..personal.schedule import (
    AMOUNT,
    DATE,
    RUPEES,
    SEP,
    Reading,
    ScheduleResult,
    _collect,
    parse_amount,
    parse_date,
    parse_schedule,
)
from ..ulip import products as life_products

FREQUENCIES = {"yearly": "annual", "annual": "annual", "annually": "annual",
               "half yearly": "half_yearly", "halfyearly": "half_yearly",
               "semi annual": "half_yearly", "quarterly": "quarterly", "monthly": "monthly",
               "single": "single", "one time": "single"}
#: Instalments a year, for the annual total of premiums the user has given.
PER_YEAR = {"annual": 1, "half_yearly": 2, "quarterly": 4, "monthly": 12}

HEALTH_UIN = re.compile(r"(?<![A-Z0-9])([A-Z]{3,6}(?:HL|HI|HP|PA|GP|IP)[A-Z]{0,4}\d{5}V\d{6})"
                        r"(?![A-Z0-9])")
LIFE_UIN = re.compile(r"(?<![A-Z0-9])(\d{3}[LNABGY]\d{3}V\d{2})(?![A-Z0-9])")

_FREQ = (r"(yearly|annual(?:ly)?|half[\s\-]?yearly|semi-annual|quarterly|monthly|single|"
         r"one\s+time)")


def _put(res: ScheduleResult, name: str, readings: list[Reading]) -> None:
    """A2's rule: distinct values for one field are a conflict, not a pick."""
    if not readings:
        return
    distinct: list[Reading] = []
    for r in readings:
        if r.value not in [d.value for d in distinct]:
            distinct.append(r)
    res.readings[name] = distinct
    if len(distinct) > 1:
        res.conflicts[name] = [d.value for d in distinct]
        res.notes.append(f"{name}: read {len(distinct)} different values "
                         f"({', '.join(str(d.value) for d in distinct)}); not used until "
                         f"you confirm which is right")


def _floor(value: Decimal | None, floor: int) -> Decimal | None:
    return value if value is not None and value >= floor else None


def _frequency(raw: str) -> str | None:
    return FREQUENCIES.get(re.sub(r"[\s\-]+", " ", raw.lower()).strip())


def _premiums(res: ScheduleResult, pages: list[str]) -> None:
    # "Net Premium", "GST on premium" and "Basic premium" are not the premium
    # paid: the look-behinds keep them out of ``premium``.
    total = (r"(?<![A-Za-z])(?<!net )(?<!basic )(?<!base )(?<!on )(?<!of )"
             r"(?:total\s+|gross\s+|annual\s+|installment\s+|instalment\s+|"
             r"modal\s+|renewal\s+|final\s+)?premium(?:\s+amount)?(?:\s+payable)?"
             r"(?:\s+(?:incl\.?|including|inclusive\s+of)\s+(?:gst|taxes?|service\s+tax))?")
    net = (r"(?<![A-Za-z])(?:net|basic|base)\s+premium(?:\s+amount)?"
           r"(?:\s+(?:excl\.?|excluding|before)\s+(?:gst|taxes?))?")
    _put(res, "premium", _collect(pages, total + SEP + RUPEES + AMOUNT,
                                  lambda m: _floor(parse_amount(m.group(1)), 100)))
    _put(res, "premium_before_tax", _collect(
        pages, net + SEP + RUPEES + AMOUNT, lambda m: _floor(parse_amount(m.group(1)), 100)))
    _put(res, "premium_frequency", _collect(
        pages, r"(?:mode\s+of\s+(?:premium\s+)?payment|premium\s+(?:payment\s+)?"
        r"(?:mode|frequency)|payment\s+(?:mode|frequency)|premium\s+paying\s+mode|"
        r"frequency\s+of\s+(?:premium\s+)?payment)" + SEP + _FREQ,
        lambda m: _frequency(m.group(1))))


def _uins(pages: list[str], rx: re.Pattern) -> list[Reading]:
    out: list[Reading] = []
    for n, text in enumerate(pages, start=1):
        for m in rx.finditer(text.upper()):
            line_start = text.rfind("\n", 0, m.start()) + 1
            line_end = text.find("\n", m.start())
            quote = " ".join(text[line_start: line_end if line_end != -1 else None].split())
            out.append(Reading(m.group(1), n, quote[:200]))
    return out


def detect_kind(pages: list[str]) -> str:
    """``health``, ``life`` or ``unknown``: from what the document states."""
    text = "\n".join(pages)
    life = bool(LIFE_UIN.search(text.upper())) or bool(
        re.search(r"sum\s+assured|life\s+assured|maturity\s+date", text, re.I))
    health = bool(re.search(r"sum\s+insured|insured\s+persons?|hospitali[sz]ation", text,
                            re.I)) or bool(HEALTH_UIN.search(text.upper()))
    if life and not health:
        return "life"
    if health and not life:
        return "health"
    return "unknown"


def read_health(pages: list[str]) -> ScheduleResult:
    res = parse_schedule(pages)
    _premiums(res, pages)
    _put(res, "floater", _collect(
        pages, r"(?:policy\s+type|plan\s+type|cover\s+type|type\s+of\s+(?:cover|policy)|"
        r"sum\s+insured\s+(?:type|basis))" + SEP + r"(family\s+floater|floater|individual)",
        lambda m: "floater" in m.group(1).lower()))
    _put(res, "uin", _uins(pages, HEALTH_UIN))
    return res


def library_matches(res: ScheduleResult, limit: int = 5) -> list[dict]:
    """Parsed library policies whose UIN is on the schedule (exact, then any
    version of the same product)."""
    out: list[dict] = []
    for r in res.readings.get("uin", []):
        uin = str(r.value)
        hits = search_library(uin, limit) or search_library(uin.split("V")[0], limit)
        for h in hits:
            if h["doc_id"] not in [o["doc_id"] for o in out]:
                out.append({**h, "matched_on": f"UIN {uin} on page {r.page}"})
    return out[:limit]


def read_life(pages: list[str]) -> ScheduleResult:
    res = ScheduleResult()
    a2 = parse_schedule(pages)              # policy number and dates, A2's patterns
    for name in ("policy_number",):
        if name in a2.readings:
            res.readings[name] = a2.readings[name]
            if name in a2.conflicts:
                res.conflicts[name] = a2.conflicts[name]
    _put(res, "sum_assured", _collect(
        pages, r"(?<![A-Za-z])(?:basic\s+|base\s+|total\s+)?sum\s+assured"
        r"(?:\s+on\s+death)?(?:\s+amount)?" + SEP + RUPEES + AMOUNT,
        lambda m: _floor(parse_amount(m.group(1)), 10000)))
    _premiums(res, pages)
    _put(res, "start", _collect(
        pages, r"(?:date\s+of\s+commencement(?:\s+of\s+(?:risk|policy))?|"
        r"risk\s+commencement\s+date|commencement\s+date|policy\s+start\s+date|"
        r"date\s+of\s+risk\s+commencement)" + SEP + DATE,
        lambda m: parse_date(m.group(1))))
    _put(res, "end", _collect(
        pages, r"(?:maturity\s+date|date\s+of\s+maturity|policy\s+(?:end|expiry)\s+date|"
        r"date\s+of\s+expiry)" + SEP + DATE, lambda m: parse_date(m.group(1))))
    _put(res, "next_due", _collect(
        pages, r"(?:next\s+(?:premium\s+)?due\s+date|due\s+date\s+of\s+next\s+premium|"
        r"next\s+premium\s+date)" + SEP + DATE, lambda m: parse_date(m.group(1))))
    _put(res, "policy_term_years", _collect(
        pages, r"(?<![A-Za-z])policy\s+term" + SEP + r"(\d{1,3})\s*(?:years?|yrs?)",
        lambda m: int(m.group(1)) if 1 <= int(m.group(1)) <= 100 else None))
    _put(res, "premium_term_years", _collect(
        pages, r"premium\s+pay(?:ing|ment)\s+term" + SEP + r"(\d{1,3})\s*(?:years?|yrs?)",
        lambda m: int(m.group(1)) if 1 <= int(m.group(1)) <= 100 else None))
    _put(res, "life_assured", _collect(
        pages, r"(?:name\s+of\s+(?:the\s+)?life\s+(?:to\s+be\s+)?assured|"
        r"life\s+assured(?:'s)?\s+name|life\s+assured)" + SEP
        + r"((?:(?:Mr|Mrs|Ms|Dr)\.?\s+)?[A-Z][A-Za-z.]+(?: [A-Z][A-Za-z.]+){0,3})",
        lambda m: m.group(1).strip()))
    _put(res, "age_at_entry", _collect(
        pages, r"age\s+(?:at\s+entry|of\s+(?:the\s+)?life\s+assured)" + SEP + r"(\d{1,3})",
        lambda m: int(m.group(1)) if int(m.group(1)) <= 100 else None))
    _put(res, "product_name", _collect(
        pages, r"(?:plan\s+name|product\s+name|name\s+of\s+(?:the\s+)?(?:plan|product))"
        + SEP + r"([A-Za-z][A-Za-z0-9'&\-]+(?: [A-Za-z0-9'&\-]+){0,8})",
        lambda m: " ".join(m.group(1).split())))
    _put(res, "uin", _uins(pages, LIFE_UIN))
    return res


def life_plan_type(uin: str | None, product_name: str | None) -> dict:
    """The plan type and where it came from: the UIN letter, then the name."""
    decoded = life_products.decode(uin or "") if uin else None
    listed = life_products.listed(uin) if uin else None
    name = (listed or {}).get("product_name") or product_name or ""
    if decoded and decoded["linked"]:
        return {"value": "ulip", "from": "UIN character 4 (linked product), clause 84 C2",
                "listed": listed}
    low = name.lower()
    if re.search(r"\bterm\b", low):
        return {"value": "term", "from": f"the plan name ({name!r}) says term",
                "listed": listed}
    if re.search(r"\bendowment\b", low):
        return {"value": "endowment", "from": f"the plan name ({name!r}) says endowment",
                "listed": listed}
    return {"value": None, "from": "not stated: pick the plan type", "listed": listed}


def readings_json(res: ScheduleResult) -> list[dict]:
    from ..api.mypolicy import _plain
    out = []
    for name, readings in res.readings.items():
        for r in readings:
            out.append({"field": name, "value": _plain(r.value), "page": r.page,
                        "quote": r.quote, "conflict": name in res.conflicts})
    return out
