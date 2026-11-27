"""Eligibility (``filter_eligible``, ADVISOR.md sections 3 and 7.9).

Each condition the profile asks about comes out **met**, **not met** or **not
stated**. "Not stated" means the parsed policy does not state the fact either
way, and it is never read as met or as not met. A policy is *eligible* only
when every condition is met; with no "not met" it is *listed, unconfirmed*;
with one "not met" it is *not eligible*, with the reason and the clause.

**One adapter for the policy facts.** Every read of an eligibility fact goes
through ``read_fact``; ``FIELD_NAMES`` maps each fact to the ``PolicySpec``
field it comes from (wired on 28 Nov to the library stream's fields:
``entry_age_min``/``entry_age_max`` (``AgeBound``: ``.years``, ``.no_limit``),
``child_entry_age_min``/``child_entry_age_max``, ``sum_insured_options``
(``SumInsuredOptions``), ``maternity_cover`` ("base" | "optional" |
"excluded") and ``maternity_waiting_months``). A ``Sourced`` with
``value=None`` is "not stated". Bare values (years, "91 days", a list or a
``{"min", "max"}`` range) are still read, for specs built by hand.

On the 110 the parse states entry ages for 13, sum-insured options for 11 and
maternity for 90 (lead, 28 Nov), so "not stated" is the usual outcome.

Children: the child limits when stated; otherwise the general limits when the
general minimum is under 18 years (then they cover every insured person);
otherwise "not stated".

Ages are whole years, so a member of age *n* is *n* to *n* + 1 years old. A
limit in days or months ("91 days") is decided only when that whole range is
on one side of it, or when the member's ``age_days`` is given; a child of 0
against 91 days is "not stated: confirm on the insurer's page" (fixed 28 Nov
after A1 step 5, which found it read as "not met").
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from ..household.profile import NeedsProfile
from ..schemas.policy_spec import PolicySpec

#: Fact -> PolicySpec attribute names tried in order. THE ONLY PLACE the final
#: field names need wiring (lead, at merge).
FIELD_NAMES: dict[str, tuple[str, ...]] = {
    "entry_age_min_adult": ("entry_age_min",),
    "entry_age_max_adult": ("entry_age_max",),
    "entry_age_min_child": ("child_entry_age_min",),
    "entry_age_max_child": ("child_entry_age_max",),
    "sum_insured_options": ("sum_insured_options",),
    "maternity_covered": ("maternity_cover",),
    "maternity_waiting_months": ("maternity_waiting_months",),
    "restoration_available": ("restoration_available",),
}
#: ``maternity_cover`` values read as "maternity is available".
MATERNITY_AVAILABLE = ("base", "optional")
NO_LIMIT = object()     # an AgeBound that states there is no such limit

MET, NOT_MET, NOT_STATED = "met", "not_met", "not_stated"
CONFIRM = "not stated in the policy as we parsed it: confirm on the insurer's page"
NEVER_CHECKED = ("OPD cover", "network hospitals near you")


@dataclass(frozen=True)
class Fact:
    """One eligibility fact as the policy states it, or not."""

    key: str
    value: object = None
    stated: bool = False
    page: int | None = None
    quote: str | None = None
    clause_id: str | None = None
    field: str | None = None        # the attribute it was read from


def read_fact(spec: PolicySpec, key: str) -> Fact:
    """The adapter: the only function that reads eligibility facts off a spec."""
    for name in FIELD_NAMES[key]:
        raw = getattr(spec, name, None)
        if raw is None and spec.model_extra:
            raw = spec.model_extra.get(name)
        if raw is None:
            continue
        page = quote = clause = None
        if hasattr(raw, "is_missing") or (isinstance(raw, dict) and "evidence" in raw):
            missing = raw.is_missing if hasattr(raw, "is_missing") else raw.get("value") is None
            ev = list(raw.evidence if hasattr(raw, "evidence") else raw.get("evidence") or [])
            if ev:
                e = ev[0]
                page = getattr(e, "page", None) if not isinstance(e, dict) else e.get("page")
                quote = getattr(e, "quote", None) if not isinstance(e, dict) else e.get("quote")
                clause = (getattr(e, "clause_id", None) if not isinstance(e, dict)
                          else e.get("clause_id"))
            value = raw.value if hasattr(raw, "value") else raw.get("value")
            if missing or value is None:
                return Fact(key, None, False, page, quote, clause, name)
            return Fact(key, value, True, page, quote, clause, name)
        return Fact(key, raw, True, field=name)
    return Fact(key)


_AGE = re.compile(r"(\d+(?:\.\d+)?)\s*(day|days|month|months|year|years|yr|yrs)?", re.I)


def age_years(value) -> Decimal | None:
    """An entry age in years: 18, "18 years", "91 days", {"value": 91, "unit": "days"}."""
    if value is None or isinstance(value, bool):
        return None
    if hasattr(value, "no_limit") and hasattr(value, "years"):      # AgeBound
        return None if value.no_limit else value.years
    if isinstance(value, dict):
        n, unit = value.get("value", value.get("amount")), str(value.get("unit") or "years")
    elif isinstance(value, int | float | Decimal):
        n, unit = value, "years"
    else:
        m = _AGE.search(str(value))
        if not m:
            return None
        n, unit = m.group(1), m.group(2) or "years"
    try:
        n = Decimal(str(n))
    except InvalidOperation:
        return None
    unit = unit.lower()
    if unit.startswith("day"):
        return n / Decimal(365)
    if unit.startswith("month"):
        return n / Decimal(12)
    return n


def _rupees(x) -> Decimal | None:
    if x is None:
        return None
    if hasattr(x, "amount"):
        x = x.amount
    if isinstance(x, dict):
        x = x.get("amount", x.get("value"))
    try:
        return Decimal(str(x).replace(",", ""))
    except InvalidOperation:
        return None


@dataclass
class Condition:
    name: str
    status: str                     # met | not_met | not_stated
    detail: str
    fact: Fact | None = None
    date: str | None = None

    def as_dict(self) -> dict:
        f = self.fact
        cite = None
        if f is not None and f.stated and (f.page or f.quote):
            cite = {"page": f.page, "quote": f.quote, "clause_id": f.clause_id}
        return {"condition": self.name, "status": self.status, "detail": self.detail,
                "citation": cite, "date": self.date,
                "note": CONFIRM if self.status == NOT_STATED else None}


@dataclass
class Eligibility:
    status: str                     # eligible | unconfirmed | not_eligible
    conditions: list[Condition] = field(default_factory=list)
    never_checked: tuple[str, ...] = NEVER_CHECKED

    def as_dict(self) -> dict:
        return {"status": self.status, "conditions": [c.as_dict() for c in self.conditions],
                "never_checked": list(self.never_checked)}


def _bound(f: Fact):
    """(stated, years or NO_LIMIT) of an entry-age fact."""
    if not f.stated:
        return False, None
    v = f.value
    if hasattr(v, "no_limit") and v.no_limit:
        return True, NO_LIMIT
    y = age_years(v)
    return (y is not None), y


def _age_limits(spec: PolicySpec, age: int) -> tuple[str, Fact, Fact]:
    """(whose limits, min fact, max fact) for a member of this age."""
    if age >= 18:
        return ("adult", read_fact(spec, "entry_age_min_adult"),
                read_fact(spec, "entry_age_max_adult"))
    lo, hi = read_fact(spec, "entry_age_min_child"), read_fact(spec, "entry_age_max_child")
    if lo.stated or hi.stated:
        return "child", lo, hi
    glo, ghi = read_fact(spec, "entry_age_min_adult"), read_fact(spec, "entry_age_max_adult")
    stated, y = _bound(glo)
    if stated and y is not NO_LIMIT and y < 18:
        return "entry", glo, ghi          # one range for every insured person
    return "child", lo, hi


def _whole(y: Decimal) -> bool:
    return y == y.to_integral_value()


def _below_min(m, lo_y: Decimal) -> bool | None:
    """Is the member younger than the minimum? None when it cannot be decided.

    The age is in whole years, so the member is ``age`` to ``age + 1`` years
    old. A whole-year minimum is compared as before (17 < 18). A minimum in
    days or months ("91 days") is compared with the age in days when it is
    given; otherwise it is decided only when the whole range is on one side
    (a child of 0 against 91 days is undecidable)."""
    if m.age_days is not None and not _whole(lo_y):
        return Decimal(m.age_days) / Decimal(365) < lo_y
    if m.age >= lo_y:
        return False
    if _whole(lo_y) or m.age + 1 <= lo_y:
        return True
    return None


def _above_max(m, hi_y: Decimal) -> bool | None:
    """Is the member older than the maximum (in completed years)? None when it
    cannot be decided (a maximum in days or months, no age in days)."""
    if _whole(hi_y):
        return m.age > hi_y
    if m.age_days is not None:
        return Decimal(m.age_days) / Decimal(365) > hi_y
    if m.age > hi_y:
        return True
    if m.age + 1 <= hi_y:
        return False
    return None


def _entry_age(spec: PolicySpec, profile: NeedsProfile) -> list[Condition]:
    out = []
    for i, m in enumerate(profile.members.value or []):
        who = f"member {i + 1} ({m.relation or 'age'} {m.age})"
        kind, lo, hi = _age_limits(spec, m.age)
        lo_ok, lo_y = _bound(lo)
        hi_ok, hi_y = _bound(hi)
        name = f"entry age, {who}"
        below = _below_min(m, lo_y) if lo_ok and lo_y is not NO_LIMIT else False
        above = _above_max(m, hi_y) if hi_ok and hi_y is not NO_LIMIT else False
        if below:
            out.append(Condition(name, NOT_MET,
                                 f"{m.age} is below the {kind} entry age the policy states", lo))
        elif above:
            out.append(Condition(name, NOT_MET,
                                 f"{m.age} is above the {kind} entry age the policy states", hi))
        elif below is None or above is None:
            f = lo if below is None else hi
            out.append(Condition(name, NOT_STATED, (
                f"the {kind} entry age is given in days or months and the age in days is "
                f"not given ({m.age} whole years), so it cannot be checked"), f))
        elif lo_ok and hi_ok:
            out.append(Condition(name, MET, (
                f"within the {kind} entry ages the policy states"
                + (" (no upper limit)" if hi_y is NO_LIMIT else "")), hi))
        else:
            out.append(Condition(name, NOT_STATED,
                                 f"the {kind} entry age is not stated in full",
                                 lo if lo.stated else hi if hi.stated else None))
    return out


def _sum_insured(spec: PolicySpec, profile: NeedsProfile) -> Condition | None:
    si = profile.sum_insured.value if profile.sum_insured.given else None
    if si is None:
        return None
    name = "sum insured offered"
    f = read_fact(spec, "sum_insured_options")
    if not f.stated:
        return Condition(name, NOT_STATED, "the sum-insured options are not stated", None)
    v = f.value
    if hasattr(v, "amounts") and hasattr(v, "is_range"):           # SumInsuredOptions
        if v.is_range:
            if not v.min_amount <= si <= v.max_amount:
                return Condition(name, NOT_MET, "your sum insured is outside the range the "
                                 "policy states", f)
            if v.step and (si - v.min_amount) % v.step:
                return Condition(name, NOT_MET, "your sum insured is inside the range but not "
                                 "one of its steps", f)
            return Condition(name, MET, "within the sum-insured range the policy states", f)
        options = [Decimal(x) for x in v.amounts]
    elif isinstance(v, dict) and ("min" in v or "max" in v):
        lo, hi = _rupees(v.get("min")), _rupees(v.get("max"))
        if (lo is not None and si < lo) or (hi is not None and si > hi):
            return Condition(name, NOT_MET,
                             "your sum insured is outside the range the policy states", f)
        if lo is None or hi is None:
            return Condition(name, NOT_STATED,
                             "the policy states only one end of its sum-insured range", f)
        return Condition(name, MET, "within the sum-insured range the policy states", f)
    else:
        options = [x for x in (_rupees(o) for o in (v if isinstance(v, list | tuple) else [v]))
                   if x is not None]
    if not options:
        return Condition(name, NOT_STATED, "the sum-insured options could not be read", f)
    if any(abs(o - si) < 1 for o in options):
        return Condition(name, MET, "your sum insured is one of its options", f)
    return Condition(name, NOT_MET,
                     "your sum insured is not one of the options the policy states", f)


def _maternity_available(f: Fact) -> bool | None:
    if not f.stated:
        return None
    if isinstance(f.value, bool):
        return f.value
    if f.value in MATERNITY_AVAILABLE:
        return True
    if f.value == "excluded":
        return False
    return None


def _maternity(spec: PolicySpec, profile: NeedsProfile, start: date) -> Condition | None:
    if not (profile.plans_child.given and profile.plans_child.value):
        return None
    from ..personal.estimate import add_months
    name = "maternity cover"
    covered = read_fact(spec, "maternity_covered")
    available = _maternity_available(covered)
    planned = profile.planned_delivery.value if profile.planned_delivery.given else None
    if available is False:
        return Condition(name, NOT_MET, "the policy states it does not cover maternity",
                         covered)
    waits = [w for w in (spec.waiting_periods.value or []) if w.kind == "maternity"]
    months, fact = None, None
    if waits:
        months = waits[0].months
        ev = next((e for e in spec.waiting_periods.evidence
                   if e.clause_id == (waits[0].exclusion_code or "Excl18")), None)
        fact = Fact("maternity_wait", months, True, ev.page if ev else None,
                    ev.quote if ev else None, ev.clause_id if ev else waits[0].exclusion_code)
    else:
        mw = read_fact(spec, "maternity_waiting_months")
        if mw.stated and mw.value is not None:
            months, fact = int(mw.value), mw
    optional = covered.stated and covered.value == "optional"
    extra = " (as an optional cover you choose)" if optional else ""
    if months is not None and (available or not covered.stated):
        end = add_months(start, months)
        if planned is not None and planned < end:
            return Condition(name, NOT_MET,
                             f"the {months}-month maternity waiting period ends on "
                             f"{end.isoformat()}, after your planned date {planned.isoformat()}",
                             fact, end.isoformat())
        return Condition(name, MET, f"covered{extra} after a {months}-month waiting period, "
                         f"which ends on {end.isoformat()}", fact, end.isoformat())
    if available:
        return Condition(name, MET if planned is None else NOT_STATED,
                         f"the policy states it covers maternity{extra}"
                         + ("" if planned is None else "; its waiting period is not stated"),
                         covered)
    if "Excl18" in spec.standard_exclusion_codes():
        ev = _excl_evidence(spec, "Excl18")
        return Condition(name, NOT_MET,
                         "the policy lists the standard maternity exclusion (Excl18) and no "
                         "maternity waiting period (unless your schedule adds a maternity "
                         "benefit)", ev)
    return Condition(name, NOT_STATED, "maternity cover is not stated", None)


def _excl_evidence(spec: PolicySpec, code: str) -> Fact:
    for e in spec.exclusions.evidence:
        if e.clause_id == code:
            return Fact("exclusion", code, True, e.page, e.quote, code)
    return Fact("exclusion", code, True, clause_id=code)


def _restoration(spec: PolicySpec, profile: NeedsProfile) -> Condition | None:
    if not (profile.requires_restoration.given and profile.requires_restoration.value):
        return None
    f = read_fact(spec, "restoration_available")
    if not f.stated:
        return Condition("restoration of the sum insured", NOT_STATED,
                         "restoration is not stated", None)
    if f.value is True:
        return Condition("restoration of the sum insured", MET,
                         "the policy restores the sum insured", f)
    return Condition("restoration of the sum insured", NOT_MET,
                     "the policy does not restore the sum insured", f)


def filter_eligible(spec: PolicySpec, profile: NeedsProfile, start: date) -> Eligibility:
    conds = _entry_age(spec, profile)
    for c in (_sum_insured(spec, profile), _maternity(spec, profile, start),
              _restoration(spec, profile)):
        if c is not None:
            conds.append(c)
    statuses = {c.status for c in conds}
    status = ("not_eligible" if NOT_MET in statuses
              else "unconfirmed" if NOT_STATED in statuses else "eligible")
    return Eligibility(status, conds)
