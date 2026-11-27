"""Eligibility (``filter_eligible``, ADVISOR.md sections 3 and 7.9).

Each condition the profile asks about comes out **met**, **not met** or **not
stated**. "Not stated" means the parsed policy does not state the fact either
way, and it is never read as met or as not met. A policy is *eligible* only
when every condition is met; with no "not met" it is *listed, unconfirmed*;
with one "not met" it is *not eligible*, with the reason and the clause.

**One adapter for the policy facts.** The eligibility facts (entry ages,
sum-insured options, maternity cover) are being added to ``PolicySpec`` by
another stream while this is written, and their final names are not known.
Every read of them goes through ``read_fact``, and ``FIELD_NAMES`` lists the
attribute names tried for each fact, in order. Wiring the final names at
merge is a change to that table only. A fact may arrive as a ``Sourced``
(``.value``, ``.is_missing``, ``.evidence``) or a bare value; years, or a
``{"value", "unit"}`` / "91 days" form for child entry ages; sum-insured
options as a list of rupees (or ``Money``) or a ``{"min", "max"}`` range.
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
    "entry_age_min_adult": ("entry_age_min_adult", "entry_age_min", "min_entry_age"),
    "entry_age_max_adult": ("entry_age_max_adult", "entry_age_max", "max_entry_age"),
    "entry_age_min_child": ("entry_age_min_child", "child_entry_age_min"),
    "entry_age_max_child": ("entry_age_max_child", "child_entry_age_max"),
    "sum_insured_options": ("sum_insured_options", "si_options"),
    "maternity_covered": ("maternity_covered", "maternity_cover"),
    "restoration_available": ("restoration_available",),
}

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


def _entry_age(spec: PolicySpec, profile: NeedsProfile) -> list[Condition]:
    out = []
    for i, m in enumerate(profile.members.value or []):
        who = f"member {i + 1} ({m.relation or 'age'} {m.age})"
        kind = "child" if m.age < 18 else "adult"
        lo = read_fact(spec, f"entry_age_min_{kind}")
        hi = read_fact(spec, f"entry_age_max_{kind}")
        lo_y, hi_y = age_years(lo.value), age_years(hi.value)
        if lo_y is not None and m.age < lo_y:
            out.append(Condition(f"entry age, {who}", NOT_MET,
                                 f"{m.age} is below the {kind} entry age the policy states",
                                 lo))
        elif hi_y is not None and m.age > hi_y:
            out.append(Condition(f"entry age, {who}", NOT_MET,
                                 f"{m.age} is above the {kind} entry age the policy states",
                                 hi))
        elif lo_y is not None and hi_y is not None:
            out.append(Condition(f"entry age, {who}", MET,
                                 f"within the {kind} entry ages the policy states", hi))
        else:
            out.append(Condition(f"entry age, {who}", NOT_STATED,
                                 f"the {kind} entry age is not stated in full",
                                 lo if lo.stated else hi if hi.stated else None))
    return out


def _sum_insured(spec: PolicySpec, profile: NeedsProfile) -> Condition | None:
    si = profile.sum_insured.value if profile.sum_insured.given else None
    if si is None:
        return None
    f = read_fact(spec, "sum_insured_options")
    if not f.stated:
        return Condition("sum insured offered", NOT_STATED,
                         "the sum-insured options are not stated", None)
    v = f.value
    if isinstance(v, dict) and ("min" in v or "max" in v):
        lo, hi = _rupees(v.get("min")), _rupees(v.get("max"))
        if (lo is not None and si < lo) or (hi is not None and si > hi):
            return Condition("sum insured offered", NOT_MET,
                             "your sum insured is outside the range the policy states", f)
        if lo is None or hi is None:
            return Condition("sum insured offered", NOT_STATED,
                             "the policy states only one end of its sum-insured range", f)
        return Condition("sum insured offered", MET,
                         "within the sum-insured range the policy states", f)
    options = [x for x in (_rupees(o) for o in (v if isinstance(v, list | tuple) else [v]))
               if x is not None]
    if not options:
        return Condition("sum insured offered", NOT_STATED,
                         "the sum-insured options could not be read", f)
    if any(abs(o - si) < 1 for o in options):
        return Condition("sum insured offered", MET, "your sum insured is one of its options", f)
    return Condition("sum insured offered", NOT_MET,
                     "your sum insured is not one of the options the policy states", f)


def _maternity(spec: PolicySpec, profile: NeedsProfile, start: date) -> Condition | None:
    if not (profile.plans_child.given and profile.plans_child.value):
        return None
    from ..personal.estimate import add_months
    waits = [w for w in (spec.waiting_periods.value or []) if w.kind == "maternity"]
    wait_ev = next((e for e in spec.waiting_periods.evidence
                    if waits and e.clause_id == (waits[0].exclusion_code or "Excl18")), None)
    covered = read_fact(spec, "maternity_covered")
    planned = profile.planned_delivery.value if profile.planned_delivery.given else None
    if covered.stated and covered.value is False:
        return Condition("maternity cover", NOT_MET, "the policy states it does not cover "
                         "maternity", covered)
    if waits:
        end = add_months(start, waits[0].months)
        fact = Fact("maternity_wait", waits[0].months, True,
                    wait_ev.page if wait_ev else None, wait_ev.quote if wait_ev else None,
                    wait_ev.clause_id if wait_ev else waits[0].exclusion_code)
        if planned is not None and planned < end:
            return Condition("maternity cover", NOT_MET,
                             f"the {waits[0].months}-month maternity waiting period ends on "
                             f"{end.isoformat()}, after your planned date "
                             f"{planned.isoformat()}", fact, end.isoformat())
        return Condition("maternity cover", MET,
                         f"covered after a {waits[0].months}-month waiting period, which ends "
                         f"on {end.isoformat()}", fact, end.isoformat())
    if covered.stated and covered.value is True:
        return Condition("maternity cover", MET, "the policy states it covers maternity",
                         covered)
    if "Excl18" in spec.standard_exclusion_codes():
        ev = _excl_evidence(spec, "Excl18")
        return Condition("maternity cover", NOT_MET,
                         "the policy lists the standard maternity exclusion (Excl18) and no "
                         "maternity waiting period (unless your schedule adds a maternity "
                         "benefit)", ev)
    return Condition("maternity cover", NOT_STATED, "maternity cover is not stated", None)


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
