"""A2: the pre-hospitalisation estimate, on the user's own policy.

V0 priced five rooms for a policy the user typed in. This prices them for a
``PersonalPolicy``: the parsed wording's rules with the user's own sum insured,
bonus, deductible, co-pay, room entitlement, dates and claims already made.

The engine does every rupee. This module builds the expected bill, calls
``adjudicate`` and the gate once per room option, and reports.

**Ask, don't assume.** A personal value that was not given is never filled in
quietly. For each one that could change the answer, the estimate names the
value it used and one alternative, and is computed *both ways*, so the screen
can say "we assumed no claims this year; if you had already claimed half your
sum insured you would pay Rs X more". The alternatives are illustrations
chosen to show the size of the effect. They are not predictions of the user's
real value, and the output labels them as illustrations.

**Dates.** Waiting periods run from the start of continuous coverage. Every
flag about one carries the date it is served, computed the way the engine
counts months, so the flag and the engine cannot disagree.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal

from ..engine.claims import adjudicate
from ..engine.exclusions import find_exclusions
from ..eval.gate import gate
from ..reference.non_payable import match as match_non_payable
from ..schemas.claim import ChargeHead, ClaimInput, ClaimLine
from ..schemas.policy_spec import LimitBasis, PolicySpec
from .policy import PersonalPolicy, effective_spec, from_user

#: Used when a library policy has no sum insured of its own. The parsed specs
#: already carry this figure at confidence 0 (``wording_spec.ASSUMED_SI``).
ASSUMED_SUM_INSURED = Decimal("500000")

#: Room rate used when the policy states no room cap and the user gave no
#: rates. The V1 basket's fixed rate (``scoring.basket``), for the same reason:
#: one stated figure, the same for every policy.
ASSUMED_ROOM_RATE = Decimal("5000")

#: With no continuous-cover date, waiting periods are treated as served. Ten
#: years clears every waiting period IRDAI permits (the longest is 48 months).
SERVED_YEARS = 10

HEADS = {h.value: h for h in ChargeHead}


class NeedInput(ValueError):
    """The estimate cannot be made without this; the caller asks for it."""


@dataclass(frozen=True)
class Admission:
    """The planned admission. Everything here comes from the user."""

    admission_date: date
    procedure_name: str = "Planned procedure"
    #: A procedure cost from the published schedules, before the city tier.
    procedure_cost: Decimal | None = None
    #: The schedule row the procedure was picked from (``bima.api.estimate.
    #: Procedure``, looked up on the server), or None for a typed cost.
    procedure: object | None = None
    #: Or the hospital's written estimate, as lines the user has confirmed:
    #: ``[{"description", "head", "amount"}]``. Room lines are ignored; the
    #: room is priced per option.
    lines: tuple[dict, ...] | None = None
    city_tier: str = "tier1"
    days: int = 4
    #: ``[(label, rupees per day)]``. None: multiples of the entitlement.
    room_rates: tuple[tuple[str, Decimal], ...] | None = None
    network: bool | None = None
    member_age: int | None = None
    #: Is the admission for a condition declared as pre-existing? None when
    #: the user has not said.
    for_declared_condition: bool | None = None
    is_accident: bool = False
    exclusion_exceptions: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Resolved:
    """Engine inputs after every personal value has been applied or assumed."""

    spec: PolicySpec
    inception: date
    already_used: Decimal
    is_pre_existing: bool
    age: int | None
    #: Field names whose value here is an assumption, not something given.
    assumed: tuple[str, ...] = field(default_factory=tuple)


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    try:
        return d.replace(year=d.year + y, month=m + 1)
    except ValueError:                 # the 31st of a shorter month
        return (d.replace(year=d.year + y, month=m + 1, day=1)
                + timedelta(days=31)).replace(day=1)


def _shape():
    # Imported late: bima.api's package import pulls in the router, which
    # imports this module.
    from ..api.estimate import BILL_SHAPE, ROOM_OPTIONS, TIER_MULTIPLIER
    return BILL_SHAPE, ROOM_OPTIONS, TIER_MULTIPLIER


def _si_is_assumed(spec: PolicySpec) -> bool:
    return (not spec.sum_insured.is_missing
            and spec.sum_insured.confidence == 0.0)


def _has_room_cap(spec: PolicySpec) -> bool:
    f = spec.room_rent.normal_room
    return (f is not None and not f.is_missing
            and f.value.basis is not LimitBasis.NO_LIMIT)


def _resolve(pp: PersonalPolicy, adm: Admission) -> _Resolved:
    spec = effective_spec(pp)
    assumed: list[str] = []

    if spec.sum_insured.is_missing:
        raise NeedInput(
            "sum_insured: this policy's wording does not state a sum insured "
            "and none was given; it is on your policy schedule")
    if not pp.sum_insured.given and _si_is_assumed(spec):
        assumed.append("sum_insured")

    if not pp.cumulative_bonus.given:
        # How much bonus has accrued is on the schedule, so without it none is
        # credited. (The wording's accrual rate is cumulative_bonus_rate_pct
        # since Track B's parser split, 1e122f9; A2's workaround that blanked
        # a rate held in cumulative_bonus_pct was dropped on 16 Nov 2026.)
        assumed.append("cumulative_bonus")
    if not pp.deductible.given and spec.deductible.is_missing:
        assumed.append("deductible")
    if not pp.co_pay_pct.given and spec.co_pay.is_missing:
        assumed.append("co_pay_pct")
    if not pp.room_limit_per_day.given and not _has_room_cap(spec):
        assumed.append("room_limit_per_day")

    if pp.inception is not None:
        inception = pp.inception
        if inception > adm.admission_date:
            raise NeedInput(
                f"admission_date: {adm.admission_date.isoformat()} is before "
                f"the policy started ({inception.isoformat()})")
    else:
        inception = adm.admission_date.replace(
            year=adm.admission_date.year - SERVED_YEARS, day=1)
        assumed.append("continuous_since")

    if pp.claims_paid_this_year.given:
        used = pp.claims_paid_this_year.value
    else:
        used = Decimal(0)
        assumed.append("claims_paid_this_year")

    if adm.for_declared_condition is not None:
        ped = adm.for_declared_condition
    elif pp.declared_conditions.given and not pp.declared_conditions.value:
        ped = False                      # nothing declared: nothing to relate to
    else:
        ped = False
        assumed.append("for_declared_condition")

    age = adm.member_age
    if age is None and pp.members.given and len(pp.members.value) == 1:
        age = pp.members.value[0].age
    cop = spec.co_pay
    if (age is None and not cop.is_missing
            and cop.value.applies_when.startswith("age_above")):
        assumed.append("member_age")

    return _Resolved(spec, inception, used, ped, age, tuple(assumed))


def _bill_lines(adm: Admission, room_rate: Decimal) -> list[ClaimLine]:
    bill_shape, _, tiers = _shape()
    lines = [ClaimLine(description=f"Room rent ({adm.days} day(s))",
                       head=ChargeHead.ROOM, amount=room_rate * adm.days)]
    if adm.lines:
        for row in adm.lines:
            head = HEADS.get(str(row.get("head") or "other"), ChargeHead.OTHER)
            if head in (ChargeHead.ROOM, ChargeHead.ICU):
                continue
            amount = Decimal(str(row.get("amount") or 0))
            if amount <= 0:
                continue
            desc = str(row.get("description") or head.value)
            hit = match_non_payable(desc)
            lines.append(ClaimLine(description=desc, head=head, amount=amount,
                                   is_non_payable=bool(hit),
                                   non_payable_reason=hit.reason if hit else None))
        return lines
    if adm.procedure_cost is None or adm.procedure_cost <= 0:
        raise NeedInput("procedure_cost: a procedure from the schedule, or the "
                        "hospital's written estimate, is required")
    if adm.city_tier not in tiers:
        raise NeedInput(f"city_tier: one of {sorted(tiers)}")
    cost = (adm.procedure_cost * tiers[adm.city_tier]).quantize(Decimal("1"))
    for head, share, label in bill_shape:
        amount = (cost * share).quantize(Decimal("1"))
        if amount > 0:
            lines.append(ClaimLine(description=label, head=HEADS[head], amount=amount))
    return lines


def _claim(r: _Resolved, adm: Admission, room_rate: Decimal, label: str) -> ClaimInput:
    return ClaimInput(
        claim_id="estimate", policy_inception=r.inception,
        admission_date=adm.admission_date,
        discharge_date=adm.admission_date + timedelta(days=adm.days),
        lines=_bill_lines(adm, room_rate), room_rate_charged=room_rate,
        room_category_occupied=label, insured_age=r.age,
        diagnosis=adm.procedure_name, is_pre_existing=r.is_pre_existing,
        is_accident=adm.is_accident, sum_insured_already_used=r.already_used,
        exclusion_exceptions=list(adm.exclusion_exceptions))


def _eligible_rate(spec: PolicySpec) -> Decimal | None:
    f = spec.room_rent.normal_room
    if f is None or f.is_missing:
        return None
    si = None if spec.sum_insured.is_missing else spec.sum_insured.value.amount
    return f.value.resolve(si)


def room_options(r: _Resolved, adm: Admission
                 ) -> list[tuple[str, Decimal, Decimal | None]]:
    """``(label, rate per day, multiple of entitlement or None)``."""
    eligible = _eligible_rate(r.spec)
    if adm.room_rates:
        return [(label, Decimal(str(rate)),
                 (Decimal(str(rate)) / eligible) if eligible else None)
                for label, rate in adm.room_rates]
    if eligible:
        _, options, _ = _shape()
        return [(label, (eligible * mult).quantize(Decimal("1")), mult)
                for label, mult in options]
    return [("Room at an assumed rate", ASSUMED_ROOM_RATE, None)]


def _price(r: _Resolved, adm: Admission, label: str, rate: Decimal,
           multiple: Decimal | None) -> dict:
    claim = _claim(r, adm, rate, label)
    adj = adjudicate(r.spec, claim)
    g = gate(r.spec, claim, adj.payable_amount)
    return {
        "room": label,
        "room_rate_per_day": float(rate),
        "multiple_of_entitlement": float(multiple) if multiple is not None else None,
        "within_entitlement": (multiple <= 1) if multiple is not None else None,
        "bill": float(adj.gross_amount),
        "policy_pays": float(adj.payable_amount),
        "you_pay": float(adj.gross_amount - adj.payable_amount),
        "outcome": adj.outcome.value,
        "repudiated": bool(adj.repudiation_grounds),
        "grounds": list(adj.repudiation_grounds),
        "steps": [{"label": s.label, "amount": float(s.amount),
                   "running_total": float(s.running_total),
                   "clause_id": s.clause_id, "page": s.page, "rule": s.rule_id,
                   "because": s.explanation} for s in adj.steps],
        "warnings": list(adj.warnings),
        "gate": {"flagged": g.flagged, "violations": list(g.violations),
                 "p_lo": float(g.p_lo) if g.p_lo is not None else None,
                 "p_hi": float(g.p_hi) if g.p_hi is not None else None,
                 "relative_width": g.relative_width},
    }


def _reference(options: list[dict]) -> dict:
    """The option the assumptions are measured at: at the entitlement when
    there is one, otherwise the first."""
    for o in options:
        if o["multiple_of_entitlement"] == 1.0:
            return o
    return options[0]


def _reference_rate(r: _Resolved, adm: Admission) -> tuple[str, Decimal, Decimal | None]:
    opts = room_options(r, adm)
    for o in opts:
        if o[2] is not None and o[2] == 1:
            return o
    return opts[0]


def reference_room_rate(pp: PersonalPolicy, adm: Admission) -> tuple[Decimal, str]:
    """The room rate the estimate measures its assumptions at when the user
    gave no rate, and why: ``"entitlement"`` (the policy's room cap at this
    sum insured) or ``"assumed"`` (``ASSUMED_ROOM_RATE``: no cap was read).
    Used to split a typed total bill (``assistant.tools.run_scenario``)."""
    adm = replace(adm, room_rates=None)
    _, rate, mult = _reference_rate(_resolve(pp, adm), adm)
    return rate, ("entitlement" if mult is not None and mult == 1 else "assumed")


# ------------------------------------------------------------------- flags


def _flags(pp: PersonalPolicy, r: _Resolved, adm: Admission) -> list[dict]:
    flags: list[dict] = []
    name = adm.procedure_name.lower()
    known = "continuous_since" not in r.assumed

    def served_on(months: int) -> date:
        return add_months(r.inception, months)

    for wp in r.spec.waiting_periods.value:
        if wp.months <= 0:
            continue
        relevant, what = False, ""
        if wp.kind == "initial":
            relevant, what = not adm.is_accident, "any illness (accidents are exempt)"
        elif wp.kind == "ped":
            relevant, what = r.is_pre_existing, "a pre-existing condition"
        elif wp.kind == "specific_disease":
            if not wp.applies_to:
                # The wording has the clause; its list of conditions was not
                # read. The engine cannot apply it, so the estimate does not,
                # and the user is told which date to check against.
                end = served_on(wp.months)
                if known and adm.admission_date < end and not adm.is_accident:
                    flags.append({
                        "severity": "warn", "date": end.isoformat(),
                        "clause_id": wp.exclusion_code or "Excl02",
                        "title": (f"Check the specified-disease list: that "
                                  f"waiting period runs until {_long(end)}"),
                        "detail": (
                            f"This policy has a {wp.months}-month waiting "
                            f"period for a list of specified diseases and "
                            f"procedures, running from {_long(r.inception)}. "
                            f"The list could not be read from the wording, so "
                            f"this estimate does NOT apply it. If "
                            f"'{adm.procedure_name}' is on that list in your "
                            f"policy, an admission before {_long(end)} is not "
                            f"covered.")})
                continue
            hit = next((c for c in wp.applies_to if c.lower() in name), None)
            relevant, what = (hit is not None and not adm.is_accident), f"'{hit}'"
        elif wp.kind == "maternity":
            relevant = any(k in name for k in
                           ("maternity", "delivery", "caesarean", "childbirth"))
            what = "maternity"
        if not relevant:
            continue
        code = wp.exclusion_code or {"initial": "Excl03", "ped": "Excl01",
                                     "specific_disease": "Excl02",
                                     "maternity": "Excl18"}.get(wp.kind)
        if not known:
            flags.append({
                "severity": "warn", "date": None, "clause_id": code,
                "title": f"{wp.months}-month waiting period for {what}",
                "detail": (f"This policy has a {wp.months}-month waiting period "
                           f"for {what}. You have not told us when your "
                           f"continuous cover started, so the estimate treats "
                           f"it as served. See the assumptions below.")})
            continue
        end = served_on(wp.months)
        if adm.admission_date < end:
            flags.append({
                "severity": "stop", "date": end.isoformat(), "clause_id": code,
                "title": f"Waiting period for {what} ends on {_long(end)}",
                "detail": (f"The {wp.months}-month waiting period runs from "
                           f"{_long(r.inception)} and is served on {_long(end)}. "
                           f"Admission on {_long(adm.admission_date)} is before "
                           f"that, so this admission is not covered for {what}.")})
        else:
            flags.append({
                "severity": "info", "date": end.isoformat(), "clause_id": code,
                "title": f"Waiting period for {what} was served on {_long(end)}",
                "detail": (f"The {wp.months}-month waiting period ran from "
                           f"{_long(r.inception)}.")})

    own = pp.spec.co_pay
    if pp.co_pay_pct.given and pp.co_pay_pct.value > 0 and not own.is_missing:
        clause = own.evidence[0].clause_id if own.evidence else None
        flags.append({
            "severity": "warn", "date": None, "clause_id": clause,
            "title": "Two co-pays: your schedule's and the wording's",
            "detail": (
                f"Your schedule shows a {pp.co_pay_pct.value}% co-pay, and "
                f"the wording has a co-pay of its own ({own.value.percent}%, "
                f"{own.value.applies_when.replace('_', ' ')}). This estimate "
                f"applies your schedule's only. If both apply to you, you "
                f"would pay more than shown.")})

    kinds = {wp.kind for wp in r.spec.waiting_periods.value if wp.months > 0}
    listed = r.spec.standard_exclusion_codes()
    for code, kind, what, matters in (
            ("Excl01", "ped", "pre-existing diseases", r.is_pre_existing),
            ("Excl02", "specific_disease", "specified diseases and procedures", True),
            ("Excl03", "initial", "the first 30 days", True)):
        if code in listed and kind not in kinds and matters and not adm.is_accident:
            flags.append({
                "severity": "warn", "date": None, "clause_id": code,
                "title": f"A waiting period for {what} was not read",
                "detail": (
                    f"This policy's wording contains {code}, the standard "
                    f"waiting period for {what}, but its length could not be "
                    f"read from the document, so this estimate does NOT apply "
                    f"it. Check the waiting periods on your schedule or in "
                    f"the wording before relying on this figure.")})

    hits, notes = find_exclusions(
        r.spec, _claim(r, adm, ASSUMED_ROOM_RATE, "flag check"))
    for h in hits:
        flags.append({"severity": "stop", "date": None, "clause_id": h.clause_id,
                      "title": f"Excluded: {h.title}", "detail": h.ground})
    for n in notes:
        flags.append({"severity": "warn", "date": None, "clause_id": None,
                      "title": "An exclusion was not applied", "detail": n})

    if pp.policy_end.given and adm.admission_date > pp.policy_end.value:
        flags.append({
            "severity": "warn", "date": pp.policy_end.value.isoformat(),
            "clause_id": None,
            "title": f"The policy period ends on {_long(pp.policy_end.value)}",
            "detail": ("The planned admission is after the end of the period "
                       "on your schedule. The estimate assumes you renew on "
                       "the same terms without a break.")})
    if adm.network is False:
        flags.append({
            "severity": "info", "date": None, "clause_id": None,
            "title": "Non-network hospital: reimbursement, not cashless",
            "detail": ("You pay the hospital and claim afterwards. Some "
                       "policies add a co-pay outside the network; the parsed "
                       "policy cannot represent that condition, so check your "
                       "wording. No such co-pay is in this estimate.")})
    cat = pp.room_category.value if pp.room_category.given else (
        None if r.spec.room_rent.room_category.is_missing
        else r.spec.room_rent.room_category.value)
    if cat and not _has_room_cap(r.spec):
        flags.append({
            "severity": "warn", "date": None, "clause_id": None,
            "title": f"Room entitlement is a category: {cat}",
            "detail": ("The policy names a room category and no rupee limit. "
                       "Ask the hospital for its tariff for that category and "
                       "enter it as your room limit; until then no room cap "
                       "is applied.")})
    return flags


def _long(d: date) -> str:
    return f"{d.day} {d.strftime('%B %Y')}"


def _procedure_view(adm: Admission) -> dict | None:
    """The picked procedure, its published rate and what was used."""
    p = adm.procedure
    if p is None or adm.lines:
        return None
    _, _, tiers = _shape()
    mult = tiers.get(adm.city_tier)
    return {"name": p.name, "code": p.code, "source": p.source, "year": p.year,
            "schedule_cost": float(p.cost),
            "cost_used": float(adm.procedure_cost) if adm.procedure_cost is not None else None,
            "edited": adm.procedure_cost != p.cost,
            "city_tier": adm.city_tier,
            "tier_multiplier": float(mult) if mult is not None else None}


def _bill_source(adm: Admission) -> str:
    if adm.lines:
        return "the hospital's written estimate, as you confirmed it"
    _, _, tiers = _shape()
    mult = tiers.get(adm.city_tier)
    tier = (f"times {mult} for a {adm.city_tier} city (an assumption, not a "
            f"published schedule)" if mult is not None else "")
    shape = "split across heads by the synthetic bill shape"
    p = adm.procedure
    if p is None:
        return f"the cost you typed, Rs {inr(adm.procedure_cost or 0)}, {tier}, {shape}"
    rate = f"the {p.source} ({p.year}) rate for {p.name}, Rs {inr(p.cost)}"
    if adm.procedure_cost != p.cost:
        rate += f", which you changed to Rs {inr(adm.procedure_cost or 0)}"
    return f"{rate}, {tier}, {shape}"


def inr(x: Decimal) -> str:
    """Whole rupees with Indian grouping: 7,50,000."""
    digits = str(int(x))
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups) + "," + tail


# ------------------------------------------------------------- assumptions


def _alternatives(pp: PersonalPolicy, r: _Resolved, adm: Admission
                  ) -> list[tuple[str, str, str, PersonalPolicy, Admission]]:
    """For each assumed field: (field, assumed, alternative, pp', adm')."""
    si = r.spec.sum_insured.value.amount
    half = (si / 2).quantize(Decimal("1"))
    out = []
    for name in r.assumed:
        if name == "sum_insured":
            alt = pp.model_copy(update={"sum_insured": from_user(si * 2)})
            out.append((name, f"Rs {inr(si)} (no schedule was given; this is "
                              f"the figure the parsed library assumes)",
                        f"Rs {inr(si * 2)}", alt, adm))
        elif name == "cumulative_bonus":
            alt = pp.model_copy(update={"cumulative_bonus": from_user(half)})
            out.append((name, "no cumulative bonus",
                        f"a bonus of Rs {inr(half)} (half the sum insured)", alt, adm))
        elif name == "claims_paid_this_year":
            alt = pp.model_copy(update={"claims_paid_this_year": from_user(half)})
            out.append((name, "no claims paid yet this policy year",
                        f"Rs {inr(half)} already paid this year", alt, adm))
        elif name == "continuous_since":
            start = add_months(adm.admission_date, -12)
            alt = pp.model_copy(update={"continuous_since": from_user(start)})
            out.append((name, "every waiting period already served",
                        f"cover that started on {_long(start)}, 12 months "
                        f"before admission", alt, adm))
        elif name == "for_declared_condition":
            out.append((name, "the admission is not for a pre-existing condition",
                        "the admission is for a pre-existing condition",
                        pp, replace(adm, for_declared_condition=True)))
        elif name == "deductible":
            alt = pp.model_copy(update={"deductible": from_user(Decimal("25000"))})
            out.append((name, "no deductible (the wording states none)",
                        "a deductible of Rs 25,000", alt, adm))
        elif name == "co_pay_pct":
            alt = pp.model_copy(update={"co_pay_pct": from_user(Decimal("10"))})
            out.append((name, "no co-pay (the wording states none the engine "
                              "can apply)", "a 10% co-pay", alt, adm))
        elif name == "room_limit_per_day":
            cap = (si / 100).quantize(Decimal("1"))
            alt = pp.model_copy(update={"room_limit_per_day": from_user(cap)})
            out.append((name, "no room rent cap (the wording states none)",
                        f"a cap of Rs {inr(cap)} a day (1% of the sum insured)",
                        alt, adm))
        elif name == "member_age":
            threshold = r.spec.co_pay.value.age_threshold or 60
            out.append((name, f"the patient is {threshold} or younger",
                        f"the patient is older than {threshold}",
                        pp, replace(adm, member_age=threshold + 1)))
    return out


QUESTIONS = {
    "sum_insured": "What is the sum insured on your schedule?",
    "cumulative_bonus": "Does your schedule show a cumulative (no-claim) bonus? How much?",
    "claims_paid_this_year": "How much has the insurer already paid on this policy this year?",
    "continuous_since": "When did your continuous cover start (your first policy without a break)?",
    "for_declared_condition": "Is this admission for a condition you declared as pre-existing?",
    "deductible": "Does your schedule show a deductible?",
    "co_pay_pct": "Does your schedule show a co-pay percentage?",
    "room_limit_per_day": "What is your room rent limit per day, or the hospital's tariff for your room category?",
    "member_age": "How old is the person being admitted?",
}


def _assumptions(pp: PersonalPolicy, r: _Resolved, adm: Admission) -> list[dict]:
    label, rate, mult = _reference_rate(r, adm)
    base = _price(r, adm, label, rate, mult)
    rows = []
    for name, assumed, alternative, pp2, adm2 in _alternatives(pp, r, adm):
        # Same room, same rate: only the one field differs.
        other = _price(_resolve(pp2, adm2), adm2, label, rate, mult)
        rows.append({
            "field": name, "question": QUESTIONS[name],
            "assumed": assumed, "alternative": alternative,
            "alternative_is_illustration": True,
            "at_room": label,
            "you_pay_assumed": base["you_pay"],
            "you_pay_alternative": other["you_pay"],
            "moves_by": round(other["you_pay"] - base["you_pay"], 2),
            "policy_pays_assumed": base["policy_pays"],
            "policy_pays_alternative": other["policy_pays"],
        })
    return rows


# ---------------------------------------------------------------- the entry


def estimate(pp: PersonalPolicy, adm: Admission) -> dict:
    """Price every room option on this person's policy."""
    if not 1 <= adm.days <= 60:
        raise NeedInput("days: a whole number between 1 and 60")
    r = _resolve(pp, adm)
    options = [_price(r, adm, label, rate, mult)
               for label, rate, mult in room_options(r, adm)]
    ref = _reference(options)

    si = r.spec.sum_insured.value.amount
    bonus_pct = (Decimal(0) if r.spec.cumulative_bonus_pct.is_missing
                 else r.spec.cumulative_bonus_pct.value)
    bonus = (si * bonus_pct / 100).quantize(Decimal("0.01"))
    before = max(si + bonus - r.already_used, Decimal(0))

    eligible = _eligible_rate(r.spec)
    cheapest = min(options, key=lambda o: o["you_pay"])
    return {
        "policy": {"insurer": r.spec.insurer, "product_name": r.spec.product_name,
                   "uin": r.spec.uin, "doc_id": r.spec.doc_id},
        "admission": {"procedure_name": adm.procedure_name,
                      "admission_date": adm.admission_date.isoformat(),
                      "days": adm.days, "city_tier": adm.city_tier,
                      "network": adm.network,
                      "bill_source": _bill_source(adm),
                      "procedure": _procedure_view(adm)},
        "fields": pp.field_table(),
        "eligible_room_per_day": float(eligible) if eligible else None,
        "options": options,
        "best_for_you": cheapest["room"],
        "flags": _flags(pp, r, adm),
        "sum_insured": {
            "sum_insured": float(si), "bonus": float(bonus),
            "already_paid_this_year": float(r.already_used),
            "available_before": float(before),
            "available_after": float(before - Decimal(str(ref["policy_pays"]))),
            "at_room": ref["room"],
        },
        "assumptions": _assumptions(pp, r, adm),
        "still_to_ask": [{"field": n, "question": QUESTIONS[n]} for n in r.assumed],
        "disclaimer": (
            "An estimate, not a quotation. It applies your policy's clauses to "
            "an expected bill. The hospital's final bill and the insurer's "
            "assessment decide the real figure."),
    }
