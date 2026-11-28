"""Metamorphic relations for claim adjudication.

A metamorphic relation says how the answer must change when the input changes
in a known way. It needs no ground truth, which is what makes it the right tool
here: a real hospital bill has no verified settlement attached, so an oracle is
unavailable, but "double every rupee and the payable must double" holds whether
or not anyone knows the right answer.

The first nine relations below are ordered by how much they catch per line of code.
Scaling (MR6) and dominance (MR12) are the strongest, because a system can pass
every bound check in the gate while still being wrong in a way they expose.
MR4, MR5, MR9 and MR13 were added in November 2026 (the plan named thirteen and
the code had nine). They are appended, so the first nine keep their order and
their draws from the shared random stream, and their earlier pass counts stand.

**A violation by the deterministic engine is an engine bug**, not a tolerance
to be loosened. The engine is the control arm for A1 and B4 and the repair
target for the gate; if it breaks a relation, every number that depends on it
is suspect.

Tolerances are stated per relation and are local to the quantity being
compared — never a single global epsilon against the gross bill, which would
make a ₹50 error invisible on a ₹500,000 claim.
"""
from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal

from ..engine.claims import CAP_FIRST, adjudicate, check_admissibility, current_stage_order
from ..schemas.claim import ChargeHead, ClaimInput
from ..schemas.policy_spec import CoPay, LimitBasis, Money, PolicySpec

#: Absolute rupee tolerance for quantities that should match exactly. The
#: engine quantises to paise, so exact comparisons need this much slack and no
#: more.
EXACT = Decimal("0.02")

#: Relative tolerance for scaled comparisons, where quantisation error is
#: itself scaled. Applied to the scaled quantity, not to the bill.
REL = Decimal("0.0001")


@dataclass
class Outcome:
    relation: str
    claim_id: str
    ok: bool
    detail: str
    base: float | None = None
    transformed: float | None = None
    skipped: bool = False


@dataclass
class Relation:
    id: str
    name: str
    statement: str
    check: Callable
    #: Relations that need a particular kind of claim report how often they
    #: could not be applied, so a suite that silently skipped everything is
    #: distinguishable from one that passed.
    may_skip: bool = False


def payable(spec: PolicySpec, claim: ClaimInput) -> Decimal:
    return adjudicate(spec, claim).payable_amount


def _copy_spec(spec: PolicySpec) -> PolicySpec:
    return spec.model_copy(deep=True)


def _copy_claim(claim: ClaimInput) -> ClaimInput:
    return claim.model_copy(deep=True)


def _scale_spec(spec: PolicySpec, k: Decimal) -> PolicySpec:
    """Multiply every *rupee* quantity in a policy by k, leaving percents alone.

    Percentages are dimensionless: scaling them would change the policy rather
    than restate it in a different currency unit, and the relation would no
    longer hold for a reason that has nothing to do with a bug.
    """
    s = _copy_spec(spec)
    if s.sum_insured is not None and not s.sum_insured.is_missing:
        s.sum_insured.value = Money(amount=s.sum_insured.value.amount * k,
                                    currency=s.sum_insured.value.currency)
    if s.deductible is not None and not s.deductible.is_missing:
        s.deductible.value = Money(amount=s.deductible.value.amount * k,
                                   currency=s.deductible.value.currency)
    for field_name in ("normal_room", "icu"):
        f = getattr(s.room_rent, field_name)
        if f is not None and not f.is_missing and f.value.basis is LimitBasis.ABSOLUTE:
            f.value.amount = (f.value.amount or Decimal(0)) * k
    amb = s.ambulance_benefit
    if (amb is not None and not amb.is_missing and amb.value is not None
            and amb.value.basis is LimitBasis.ABSOLUTE and amb.value.amount is not None):
        amb.value.amount = amb.value.amount * k
    if s.sub_limits is not None and not s.sub_limits.is_missing:
        for sub in s.sub_limits.value:
            if sub.limit.basis is LimitBasis.ABSOLUTE and sub.limit.amount is not None:
                sub.limit.amount = sub.limit.amount * k
    return s


def _scale_claim(claim: ClaimInput, k: Decimal) -> ClaimInput:
    c = _copy_claim(claim)
    for line in c.lines:
        line.amount = line.amount * k
        if line.rate is not None:
            line.rate = line.rate * k
    if c.room_rate_charged is not None:
        c.room_rate_charged = c.room_rate_charged * k
    c.sum_insured_already_used = c.sum_insured_already_used * k
    return c


def _payable_lines(claim: ClaimInput) -> list:
    return [ln for ln in claim.lines if not ln.is_non_payable]


def _close(a: Decimal, b: Decimal, tol: Decimal = EXACT) -> bool:
    return abs(a - b) <= tol


# ------------------------------------------------------------------ MR7
def mr7_order_invariance(spec, claim, rng) -> Outcome:
    """Shuffling the line items, and calling twice, must not move the answer.

    Catches two distinct defects at once: an order-dependent computation, and a
    function that mutates its inputs so the second call sees different data.
    The engine is called twice on the *same* object before the shuffle for
    exactly that reason.
    """
    first = payable(spec, claim)
    again = payable(spec, claim)
    if not _close(first, again):
        return Outcome("MR7", claim.claim_id, False,
                       f"calling twice changed the answer: {first} then {again}",
                       float(first), float(again))

    shuffled = _copy_claim(claim)
    order = list(range(len(shuffled.lines)))
    rng.shuffle(order)
    shuffled.lines = [shuffled.lines[i] for i in order]
    after = payable(spec, shuffled)
    return Outcome("MR7", claim.claim_id, _close(first, after),
                   f"{first} vs {after} after shuffling {len(order)} lines",
                   float(first), float(after))


# ------------------------------------------------------------------ MR6
def mr6_scale_invariance(spec, claim, rng) -> Outcome:
    """Multiply every rupee in bill and policy by k; the payable scales by k.

    The strongest single relation in the suite. It is violated by any hard-coded
    rupee threshold, any absolute epsilon used as a business rule, and any
    rounding applied at the wrong step.
    """
    k = Decimal(rng.choice(["2", "10", "0.5", "3.7"]))
    base = payable(spec, claim)
    scaled = payable(_scale_spec(spec, k), _scale_claim(claim, k))
    expect = base * k
    tol = max(EXACT, abs(expect) * REL)
    return Outcome("MR6", claim.claim_id, _close(scaled, expect, tol),
                   f"k={k}: expected {expect}, got {scaled}",
                   float(base), float(scaled))


# ----------------------------------------------------------------- MR12
def mr12_policy_dominance(spec, claim, rng) -> Outcome:
    """A strictly more generous policy cannot pay less.

    Higher sum insured, lower co-pay, higher room caps, shorter waiting
    periods, no deductible. Every one of those changes is in the claimant's
    favour, so the payable must not fall.
    """
    better = _copy_spec(spec)
    if better.sum_insured is not None and not better.sum_insured.is_missing:
        better.sum_insured.value = Money(
            amount=better.sum_insured.value.amount * Decimal(2),
            currency=better.sum_insured.value.currency)
    if better.co_pay is not None and not better.co_pay.is_missing:
        better.co_pay.value = CoPay(
            percent=better.co_pay.value.percent / Decimal(2),
            applies_when=better.co_pay.value.applies_when,
            age_threshold=better.co_pay.value.age_threshold)
    if better.deductible is not None and not better.deductible.is_missing:
        better.deductible.value = Money(amount=Decimal(0),
                                        currency=better.deductible.value.currency)
    for field_name in ("normal_room", "icu"):
        f = getattr(better.room_rent, field_name)
        if f is None or f.is_missing:
            continue
        if f.value.basis is LimitBasis.ABSOLUTE and f.value.amount is not None:
            f.value.amount = f.value.amount * Decimal(2)
        elif f.value.percent is not None:
            f.value.percent = min(f.value.percent * Decimal(2), Decimal(100))
    if better.sub_limits is not None and not better.sub_limits.is_missing:
        for sub in better.sub_limits.value:
            if sub.limit.amount is not None:
                sub.limit.amount = sub.limit.amount * Decimal(2)
            if sub.limit.percent is not None:
                sub.limit.percent = min(sub.limit.percent * Decimal(2), Decimal(100))
    if better.waiting_periods is not None and not better.waiting_periods.is_missing:
        for wp in better.waiting_periods.value:
            wp.months = 0

    base = payable(spec, claim)
    generous = payable(better, claim)
    return Outcome("MR12", claim.claim_id, generous >= base - EXACT,
                   f"dominating policy paid {generous} against {base}",
                   float(base), float(generous))


# ------------------------------------------------------------------ MR8
def mr8_waiting_period_boundary(spec, claim, rng) -> Outcome:
    """One day inside the binding waiting period pays zero; one day outside pays.

    The *binding* period, not the initial one. A claim for a pre-existing
    condition sits behind a 36-month PED period as well as the 30-day initial
    one, so stepping over the initial boundary alone leaves it repudiated and
    the relation appears to fail. It does not: the engine is right and the
    naive statement of the relation is wrong.

    The boundary is therefore found from the engine's own admissibility check
    rather than assumed, and the case is skipped when something other than a
    waiting period repudiates it.
    """
    if spec.waiting_periods is None or spec.waiting_periods.is_missing:
        return Outcome("MR8", claim.claim_id, True, "no waiting periods",
                       skipped=True)
    months = max((w.months for w in spec.waiting_periods.value), default=0)
    if months <= 0:
        return Outcome("MR8", claim.claim_id, True, "no waiting period to cross",
                       skipped=True)

    stay = max((claim.discharge_date - claim.admission_date).days, 1)

    def at(offset_days: int) -> ClaimInput:
        c = _copy_claim(claim)
        c.admission_date = (_add_months(claim.policy_inception, months)
                            + timedelta(days=offset_days))
        c.discharge_date = c.admission_date + timedelta(days=stay)
        return c

    inside, outside = at(-1), at(+1)

    # The boundary must be a waiting-period boundary. If the claim is
    # repudiated on the far side too, it is repudiated for some other reason
    # and this relation has nothing to say about it.
    if check_admissibility(spec, outside):
        return Outcome("MR8", claim.claim_id, True,
                       f"still repudiated after the boundary: {check_admissibility(spec, outside)}",
                       skipped=True)
    if not check_admissibility(spec, inside):
        return Outcome("MR8", claim.claim_id, True,
                       "not repudiated before the boundary either", skipped=True)
    if not _payable_lines(outside):
        return Outcome("MR8", claim.claim_id, True, "every line non-payable",
                       skipped=True)

    p_in, p_out = payable(spec, inside), payable(spec, outside)
    if p_in != 0:
        return Outcome("MR8", claim.claim_id, False,
                       f"inside the {months}-month waiting period paid {p_in}",
                       float(p_in), float(p_out))
    return Outcome("MR8", claim.claim_id, p_out > 0,
                   f"one day either side of {months} months: {p_in} then {p_out}",
                   float(p_in), float(p_out))


def _add_months(d, months: int):
    y, m = divmod(d.month - 1 + months, 12)
    try:
        return d.replace(year=d.year + y, month=m + 1)
    except ValueError:            # 31st of a short month
        return d.replace(year=d.year + y, month=m + 1, day=28)


# ------------------------------------------------------------------ MR1
def mr1_bounded_response(spec, claim, rng) -> Outcome:
    """Raise one payable head by d: the payable rises by between 0 and d.

    It cannot fall — more cover was claimed — and it cannot rise by more than
    was added. A deduction that over-reacts to a larger bill breaks the upper
    half; one that pays out more than was billed breaks it too.
    """
    lines = _payable_lines(claim)
    if not lines:
        return Outcome("MR1", claim.claim_id, True, "no payable lines",
                       skipped=True)
    target = rng.choice(lines)
    d = Decimal(rng.choice(["1000", "5000", "25000"]))

    raised = _copy_claim(claim)
    idx = claim.lines.index(target)
    raised.lines[idx].amount = raised.lines[idx].amount + d

    base = payable(spec, claim)
    after = payable(spec, raised)
    delta = after - base
    ok = (delta >= -EXACT) and (delta <= d + EXACT)
    return Outcome("MR1", claim.claim_id, ok,
                   f"+{d} on {target.head.value} moved payable by {delta}",
                   float(base), float(after))


# ------------------------------------------------------------------ MR2
def mr2_sum_insured_monotone(spec, claim, rng) -> Outcome:
    """More remaining sum insured never pays less, and eventually saturates.

    "Eventually" is doing real work. A room cap written as a percent of the sum
    insured makes the sum insured do double duty: raising it raises the room
    entitlement as well as the overall ceiling, so the payable legitimately
    keeps climbing after the bill is covered. On one synthetic claim the
    entitlement only overtook the charged room rate at twenty times the bill.

    Saturation is therefore tested between two points that are *both* past the
    binding range, and the case is skipped if a percent-of-SI cap is still
    binding at the lower of them.
    """
    if spec.sum_insured is None or spec.sum_insured.is_missing:
        return Outcome("MR2", claim.claim_id, True, "no sum insured",
                       skipped=True)
    base_si = spec.sum_insured.value.amount
    gross = claim.gross_amount

    def with_si(amount: Decimal) -> PolicySpec:
        s2 = _copy_spec(spec)
        s2.sum_insured.value = Money(amount=amount)
        return s2

    lower = with_si(base_si / Decimal(2))
    higher = with_si(max(base_si * Decimal(2), gross * 2))
    p_lo, p_hi = payable(lower, claim), payable(higher, claim)
    if p_hi < p_lo - EXACT:
        return Outcome("MR2", claim.claim_id, False,
                       f"doubling the sum insured cut the payable: {p_lo} -> {p_hi}",
                       float(p_lo), float(p_hi))

    # Saturation: pick a floor high enough that every percent-of-SI cap has
    # stopped binding, then check that going far higher still changes nothing.
    floor = gross * 50
    for field_name in ("normal_room", "icu"):
        f = getattr(spec.room_rent, field_name)
        if (f is not None and not f.is_missing
                and f.value.basis is LimitBasis.PCT_SUM_INSURED
                and f.value.percent and claim.room_rate_charged):
            # SI at which the per-day entitlement reaches the charged rate.
            need = claim.room_rate_charged * Decimal(100) / f.value.percent
            floor = max(floor, need * 2)

    a, b = payable(with_si(floor), claim), payable(with_si(floor * 10), claim)
    return Outcome("MR2", claim.claim_id, _close(a, b),
                   f"past every SI-derived cap the payable must be constant: "
                   f"{a} vs {b}", float(a), float(b))


# ------------------------------------------------------------------ MR3
def mr3_non_payable_removal(spec, claim, rng) -> Outcome:
    """Deleting a mandatory non-payable line changes the payable by exactly zero.

    Those items are disallowed outright, so removing one removes nothing the
    insurer would have paid. If the payable moves, the line was influencing a
    downstream proportion it should have been excluded from.
    """
    np_lines = [ln for ln in claim.lines if ln.is_non_payable]
    if not np_lines:
        return Outcome("MR3", claim.claim_id, True, "no non-payable lines",
                       skipped=True)
    drop = rng.choice(np_lines)
    trimmed = _copy_claim(claim)
    trimmed.lines = [ln for i, ln in enumerate(trimmed.lines)
                     if i != claim.lines.index(drop)]

    base = payable(spec, claim)
    after = payable(spec, trimmed)
    return Outcome("MR3", claim.claim_id, _close(base, after),
                   f"removing {drop.description!r} ({drop.amount}) moved the "
                   f"payable {base} -> {after}", float(base), float(after))


# ----------------------------------------------------------------- MR10
def mr10_copay_ratio(spec, claim, rng) -> Outcome:
    """Changing co-pay c to c' scales the payable by (1-c')/(1-c) exactly.

    Only when no other cap binds, which is enforced by lifting the sum insured
    and the room cap out of the way first — otherwise a binding cap absorbs the
    change and the relation is not expected to hold.
    """
    if spec.co_pay is None or spec.co_pay.is_missing:
        return Outcome("MR10", claim.claim_id, True, "no co-pay", skipped=True)
    rule = spec.co_pay.value
    if rule.applies_when.startswith("age_above") or rule.applies_when == "zone_mismatch":
        return Outcome("MR10", claim.claim_id, True,
                       "conditional co-pay; not unconditionally applied",
                       skipped=True)

    # Lift every other cap so the co-pay is the only thing that binds.
    free = _copy_spec(spec)
    gross = claim.gross_amount
    if free.sum_insured is not None and not free.sum_insured.is_missing:
        free.sum_insured.value = Money(amount=gross * 100)
    for field_name in ("normal_room", "icu"):
        f = getattr(free.room_rent, field_name)
        if f is not None and not f.is_missing:
            f.value.basis = LimitBasis.NO_LIMIT
            f.value.amount = None
            f.value.percent = None
    if free.deductible is not None and not free.deductible.is_missing:
        free.deductible.value = Money(amount=Decimal(0))
    if free.sub_limits is not None and not free.sub_limits.is_missing:
        free.sub_limits.value = []

    c = rule.percent
    c2 = Decimal("30") if c != Decimal("30") else Decimal("15")
    other = _copy_spec(free)
    other.co_pay.value = CoPay(percent=c2, applies_when=rule.applies_when,
                               age_threshold=rule.age_threshold)

    p1 = payable(free, claim)
    p2 = payable(other, claim)
    if p1 == 0:
        return Outcome("MR10", claim.claim_id, True, "nothing payable",
                       skipped=True)
    expect = p1 * (Decimal(100) - c2) / (Decimal(100) - c)
    tol = max(EXACT, abs(expect) * REL)
    return Outcome("MR10", claim.claim_id, _close(p2, expect, tol),
                   f"co-pay {c}%->{c2}%: expected {expect}, got {p2}",
                   float(p1), float(p2))


# ----------------------------------------------------------------- MR11
def mr11_room_at_the_cap(spec, claim, rng) -> Outcome:
    """Charging the room exactly at the eligible rate cannot lower the payable.

    Bringing an over-limit room down to the entitlement removes the room excess
    and any proportionate deduction that followed from it, so the payable must
    rise or stay the same.
    """
    limit_field = (spec.room_rent.icu if claim.icu_days > 0
                   else spec.room_rent.normal_room)
    if limit_field is None or limit_field.is_missing or claim.room_rate_charged is None:
        return Outcome("MR11", claim.claim_id, True, "no room cap to compare",
                       skipped=True)
    si = (spec.sum_insured.value.amount
          if spec.sum_insured is not None and not spec.sum_insured.is_missing
          else None)
    eligible = limit_field.value.resolve(si)
    if eligible is None or claim.room_rate_charged <= eligible:
        return Outcome("MR11", claim.claim_id, True, "room already within cap",
                       skipped=True)

    capped = _copy_claim(claim)
    days = max(capped.length_of_stay_days, 1)
    capped.room_rate_charged = eligible
    for line in capped.lines:
        if line.head is ChargeHead.ROOM and not line.is_non_payable:
            line.amount = eligible * days
            if line.rate is not None:
                line.rate = eligible

    base = payable(spec, claim)
    after = payable(spec, capped)
    return Outcome("MR11", claim.claim_id, after >= base - EXACT,
                   f"room {claim.room_rate_charged} -> {eligible}/day moved the "
                   f"payable {base} -> {after}", float(base), float(after))


def _lift_caps(spec: PolicySpec, gross: Decimal) -> PolicySpec:
    """A copy of the policy with every cap out of the way.

    Sum insured far above the bill, no room cap, no deductible, no sub-limits,
    no cap on a stated ambulance benefit (it is per hospitalisation, so per
    claim). What is left is linear: non-payable items (ambulance included,
    where the policy states no ambulance benefit) and the co-pay. MR5 and MR13 are
    statements about that linear core; with a cap binding they are false for a
    correct engine, for reasons given in each.
    """
    free = _copy_spec(spec)
    if free.sum_insured is not None and not free.sum_insured.is_missing:
        free.sum_insured.value = Money(amount=gross * 100)
    for field_name in ("normal_room", "icu"):
        f = getattr(free.room_rent, field_name)
        if f is not None and not f.is_missing:
            f.value.basis = LimitBasis.NO_LIMIT
            f.value.amount = None
            f.value.percent = None
    if free.deductible is not None and not free.deductible.is_missing:
        free.deductible.value = Money(amount=Decimal(0))
    if free.sub_limits is not None and not free.sub_limits.is_missing:
        free.sub_limits.value = []
    amb = free.ambulance_benefit
    if amb is not None and not amb.is_missing and amb.value is not None:
        amb.value.basis = LimitBasis.NO_LIMIT
        amb.value.amount = None
        amb.value.percent = None
    return free


# ------------------------------------------------------------------ MR4
def mr4_remove_a_payable_line(spec, claim, rng) -> Outcome:
    """Delete a payable line of amount a: the payable falls by between 0 and a.

    The mirror of MR1, and not implied by it. MR1 changes an amount and keeps
    the number of lines; this changes the number of lines. Anything computed
    per line (a count, an average, a per-item fee) passes MR1 and fails here.

    Room and ICU lines are left alone: the room excess is computed from the
    claim's stated room rate, so deleting the room line while keeping the rate
    describes a bill no hospital issues.
    """
    candidates = [ln for ln in _payable_lines(claim)
                  if ln.head not in (ChargeHead.ROOM, ChargeHead.ICU)]
    if not candidates or len(_payable_lines(claim)) < 2:
        return Outcome("MR4", claim.claim_id, True, "no removable payable line",
                       skipped=True)
    drop = rng.choice(candidates)
    idx = claim.lines.index(drop)
    trimmed = _copy_claim(claim)
    trimmed.lines = [ln for i, ln in enumerate(trimmed.lines) if i != idx]

    base = payable(spec, claim)
    after = payable(spec, trimmed)
    fall = base - after
    ok = (fall >= -EXACT) and (fall <= drop.amount + EXACT)
    return Outcome("MR4", claim.claim_id, ok,
                   f"removing {drop.head.value} line of {drop.amount} moved the "
                   f"payable by {-fall}", float(base), float(after))


# ------------------------------------------------------------------ MR5
def mr5_head_separability(spec, claim, rng) -> Outcome:
    """With no cap binding, the payable is the sum of each head's own payable.

    The room cap is the only rule that couples heads (proportionate deduction
    scales other heads by the room ratio), and the sum insured, deductible and
    sub-limits act on the total. With all of those lifted, a claim split into
    one claim per billing head must add back to the whole. A cross-head
    interaction that survives that lifting is a bug: nothing in a policy makes
    pharmacy cheaper to cover because a surgeon's fee is on the same bill.

    Tolerance is one paisa-rounding per head, because the co-pay is rounded
    once per claim.
    """
    free = _lift_caps(spec, claim.gross_amount)
    heads = sorted({ln.head for ln in claim.lines}, key=lambda h: h.value)
    if len(heads) < 2:
        return Outcome("MR5", claim.claim_id, True, "fewer than two heads",
                       skipped=True)

    whole = payable(free, claim)
    parts = Decimal(0)
    for head in heads:
        part = _copy_claim(claim)
        part.lines = [ln for ln in part.lines if ln.head is head]
        parts += payable(free, part)
    tol = EXACT * len(heads)
    return Outcome("MR5", claim.claim_id, _close(whole, parts, tol),
                   f"whole {whole} against {parts} summed over {len(heads)} heads",
                   float(whole), float(parts))


# ------------------------------------------------------------------ MR9
def mr9_deductible(spec, claim, rng) -> Outcome:
    """A deductible D lowers the payable by D x (1 - co-pay), never by more.

    Two statements. The bound holds for every policy: adding a deductible
    cannot raise the payable and cannot cost the claimant more than D. The
    exact figure holds when the co-pay is unconditional and the balance before
    the deductible is at least D: the engine takes the deductible *before* the
    co-pay, so the claimant's loss is D less the co-pay share of it. Taking it
    after the co-pay costs exactly D, which is inside the bound and wrong. In
    the wording order the exact form is checked only where the sum-insured
    cap does not bind, since the cap comes last there.
    """
    d = Decimal(rng.choice(["5000", "10000", "25000"]))

    def with_deductible(amount: Decimal) -> PolicySpec:
        s2 = _copy_spec(spec)
        if s2.deductible is None or s2.deductible.is_missing:
            # Sourced refuses a present value with no evidence, so borrow the
            # evidence of a field that has some. The engine reads the amount.
            donor = (s2.sum_insured if not s2.sum_insured.is_missing
                     else s2.waiting_periods)
            s2.deductible = type(donor)(value=Money(amount=amount),
                                        evidence=list(donor.evidence))
        else:
            s2.deductible.value = Money(amount=amount)
        return s2

    p0 = payable(with_deductible(Decimal(0)), claim)
    pd = payable(with_deductible(d), claim)
    fall = p0 - pd
    if fall < -EXACT or fall > d + EXACT:
        return Outcome("MR9", claim.claim_id, False,
                       f"a deductible of {d} moved the payable by {-fall}",
                       float(p0), float(pd))

    cop = spec.co_pay
    if cop is None or cop.is_missing:
        c = Decimal(0)
    elif cop.value.applies_when in ("always", "voluntary"):
        c = cop.value.percent
    else:
        return Outcome("MR9", claim.claim_id, True,
                       f"bound holds ({-fall}); conditional co-pay, exact form "
                       f"not checked", float(p0), float(pd))
    if pd <= 0:
        return Outcome("MR9", claim.claim_id, True,
                       "deductible absorbs the whole balance; bound holds",
                       float(p0), float(pd))
    # In the wording order (the default since 28 Nov 2026, and a typed top-up
    # in either order) the sum-insured cap comes after the deductible and the
    # co-pay, so when it binds it absorbs some or all of the deductible's
    # effect and only the bound holds.
    ct = getattr(spec, "cover_type", None)
    topup = ct is not None and not ct.is_missing and ct.value in ("top_up", "super_top_up")
    if topup or current_stage_order() != CAP_FIRST:
        capped = any(st.rule_id == "sum_insured_cap"
                     for sp in (with_deductible(Decimal(0)), with_deductible(d))
                     for st in adjudicate(sp, claim).steps)
        if capped:
            return Outcome("MR9", claim.claim_id, True,
                           f"bound holds ({-fall}); the sum-insured cap binds after the "
                           f"deductible, exact form not checked", float(p0), float(pd))
    expect = d * (Decimal(100) - c) / Decimal(100)
    return Outcome("MR9", claim.claim_id, _close(fall, expect),
                   f"deductible {d} at co-pay {c}%: expected a fall of {expect}, "
                   f"got {fall}", float(p0), float(pd))


# ----------------------------------------------------------------- MR13
def mr13_claim_splitting(spec, claim, rng) -> Outcome:
    """Split one bill into two claims in the same policy year.

    The second claim carries the first one's payout as sum insured already
    used. With the caps that act *per claim* lifted (room cap, deductible,
    sub-limits), three things must hold:

    1. **Ample sum insured:** the two payouts add to the unsplit payable.
    2. **Scarce sum insured:** together they never exceed the sum insured,
    3. and are never less than the unsplit payable.

    Equality is not claimed under a scarce sum insured, and that is not a
    weakness of the test. Utilisation counts what the insurer *paid*, which is
    net of co-pay, so a split claim leaves the co-pay share of the first part
    available to the second. An unsplit claim that hits the ceiling gets
    ceiling x (1 - co-pay). The pair can lawfully get more, up to the ceiling.

    The per-claim caps are lifted because they make splitting change the
    answer for a correct engine: a deductible is charged once per claim, a
    per-event sub-limit resets, and the room excess is computed from the
    claim's stated room rate rather than from its lines.
    """
    lines = _payable_lines(claim)
    if len(lines) < 2 or spec.sum_insured is None or spec.sum_insured.is_missing:
        return Outcome("MR13", claim.claim_id, True,
                       "fewer than two payable lines, or no sum insured",
                       skipped=True)

    order = list(range(len(claim.lines)))
    rng.shuffle(order)
    cut = max(1, len(order) // 2)
    first_idx, second_idx = set(order[:cut]), set(order[cut:])

    def part(indices: set[int], used: Decimal, tag: str) -> ClaimInput:
        c = _copy_claim(claim)
        c.claim_id = f"{claim.claim_id}-{tag}"
        c.lines = [ln for i, ln in enumerate(c.lines) if i in indices]
        c.sum_insured_already_used = claim.sum_insured_already_used + used
        return c

    def pair(policy: PolicySpec) -> tuple[Decimal, Decimal]:
        p1 = payable(policy, part(first_idx, Decimal(0), "a"))
        p2 = payable(policy, part(second_idx, p1, "b"))
        return p1, p2

    gross = claim.gross_amount
    ample = _lift_caps(spec, gross)
    whole = payable(ample, claim)
    p1, p2 = pair(ample)
    if not _close(p1 + p2, whole, EXACT * 2):
        return Outcome("MR13", claim.claim_id, False,
                       f"ample sum insured: split paid {p1} + {p2} against "
                       f"{whole} unsplit", float(whole), float(p1 + p2))

    # Scarce: a ceiling at 60% of the bill, so it binds on the unsplit claim.
    scarce = _copy_spec(ample)
    ceiling = (gross * Decimal("0.6")).quantize(Decimal("1"))
    scarce.sum_insured.value = Money(amount=ceiling + claim.sum_insured_already_used)
    bonus = scarce.cumulative_bonus_pct
    if bonus is not None and not bonus.is_missing:
        bonus.value = Decimal(0)
    whole_s = payable(scarce, claim)
    s1, s2 = pair(scarce)
    ok = (s1 + s2 <= ceiling + EXACT) and (s1 + s2 >= whole_s - EXACT * 2)
    return Outcome("MR13", claim.claim_id, ok,
                   f"ceiling {ceiling}: split paid {s1} + {s2}, unsplit {whole_s}",
                   float(whole_s), float(s1 + s2))


RELATIONS: list[Relation] = [
    Relation("MR7", "order invariance",
             "shuffling line items, and calling twice, leaves the payable "
             "unchanged", mr7_order_invariance),
    Relation("MR6", "scale equivariance",
             "multiplying every rupee by k multiplies the payable by exactly k",
             mr6_scale_invariance),
    Relation("MR12", "policy dominance",
             "a strictly more generous policy never pays less",
             mr12_policy_dominance),
    Relation("MR8", "waiting-period boundary",
             "one day inside pays 0; one day outside pays more than 0",
             mr8_waiting_period_boundary, may_skip=True),
    Relation("MR1", "bounded response",
             "raising a payable head by d moves the payable by 0 to d",
             mr1_bounded_response, may_skip=True),
    Relation("MR2", "sum-insured monotonicity",
             "more sum insured never pays less, and saturates above the bill",
             mr2_sum_insured_monotone, may_skip=True),
    Relation("MR3", "non-payable irrelevance",
             "removing a mandatory non-payable line changes nothing",
             mr3_non_payable_removal, may_skip=True),
    Relation("MR10", "co-pay ratio",
             "changing co-pay c to c' scales the payable by (1-c')/(1-c)",
             mr10_copay_ratio, may_skip=True),
    Relation("MR11", "room at the cap",
             "charging the room at the eligible rate never pays less",
             mr11_room_at_the_cap, may_skip=True),
    Relation("MR4", "payable-line removal",
             "deleting a payable line of amount a lowers the payable by 0 to a",
             mr4_remove_a_payable_line, may_skip=True),
    Relation("MR5", "head separability",
             "with every cap lifted, the payable is the sum of each billing "
             "head's own payable", mr5_head_separability, may_skip=True),
    Relation("MR9", "deductible",
             "a deductible D lowers the payable by D x (1 - co-pay), never more",
             mr9_deductible),
    Relation("MR13", "claim splitting",
             "a bill split into two claims never draws more than the sum "
             "insured, never less than the unsplit claim, and the same when "
             "the sum insured is ample", mr13_claim_splitting, may_skip=True),
]


@dataclass
class SuiteResult:
    relation: str
    name: str
    statement: str
    checked: int
    passed: int
    skipped: int
    failures: list[Outcome] = field(default_factory=list)

    @property
    def pass_rate(self) -> float | None:
        return self.passed / self.checked if self.checked else None


def run_suite(cases, seed: int = 0) -> list[SuiteResult]:
    """Run every relation over every (spec, claim) case."""
    rng = random.Random(seed)
    out = []
    for rel in RELATIONS:
        checked = passed = skipped = 0
        failures: list[Outcome] = []
        for spec, claim in cases:
            res = rel.check(spec, claim, rng)
            if res.skipped:
                skipped += 1
                continue
            checked += 1
            if res.ok:
                passed += 1
            else:
                failures.append(res)
        out.append(SuiteResult(rel.id, rel.name, rel.statement, checked, passed,
                               skipped, failures))
    return out
