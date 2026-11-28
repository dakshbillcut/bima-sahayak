"""The deterministic gate, rebuilt with a two-sided bound.

The first gate enforced upper bounds only. It could therefore catch a payable
that was too high and was blind to one that was too low, at any magnitude —
measured at 14 of 28 claims caught at +1% and **0 of 28 at every negative
perturbation**. The paper claimed no cheap lower bound existed. That claim was
wrong and is withdrawn.

Two standard constructions give one:

**Line-item reconciliation.** Require the generator to show its working as
``(head, billed, allowed, deduction, reason)`` per charge head. Then
``allowed + deduction == billed`` for every head, ``sum(billed) == B``, and
``P == sum(allowed)`` are all checkable by arithmetic. This is the highest-value
single check in the file: a wrong total that reconciles is a much smaller class
of error than a wrong total, and an answer that cannot reconcile is caught
without knowing the right answer at all.

**An interval on the total deduction.** ``D_lo`` adds up the deductions that
*must* occur — mandatory non-payables, per-head excesses over caps, the
deductible, the co-payment floor. ``D_hi`` adds up every deduction that *could*
occur, each at its maximum. Then ``B - D_hi <= P <= B - D_lo``. The left-hand
side is the missing lower bound, and it is cheap because both ends are sums
over heads rather than a settlement.

Every tolerance here is local to the quantity being bounded. A single global
epsilon against the gross bill makes a ₹50 error invisible on a ₹500,000 claim,
which is the same mistake as reporting MAE without a scale.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from ..engine.ambulance import ruling as ambulance_ruling
from ..engine.claims import WORDING, check_admissibility, current_stage_order
from ..engine.disease_synonyms import condition_match
from ..schemas.claim import ChargeHead, ClaimInput
from ..schemas.policy_spec import LimitBasis, PolicySpec

#: Rupee slack on quantities that must match exactly. The engine quantises to
#: paise; anything looser would hide a real reconciliation error.
PAISE = Decimal("0.02")

#: Relative slack on a bound, applied to the bound itself and never to the
#: gross bill. Deliberately tiny: the interval already carries an explicit
#: allowance for the engine's rounding, so this only has to absorb Decimal
#: noise. At 0.001 it was 338 rupees of slack on a 338,000-rupee bound, which
#: would have hidden a real error of that size.
REL = Decimal("0.000001")

#: The engine quantises to paise at each deduction step, so an eight-step
#: settlement can differ from the same arithmetic done exactly by a few paise.
#: Without this the proven interval is very slightly too narrow and the truth
#: can fall outside it — measured at 10 paise below ``p_lo`` on one claim of
#: 80. Half a rupee absorbs every case seen and is six orders of magnitude
#: below the smallest perturbation the study measures.
QUANTISATION_SLACK = Decimal("0.50")


@dataclass
class LineItem:
    """One charge head as the generator reported it."""

    head: str
    billed: Decimal
    allowed: Decimal
    deduction: Decimal
    reason: str = ""


@dataclass
class GateResult:
    violations: list[str] = field(default_factory=list)
    #: The interval the gate can prove the payable must lie in. ``None`` when
    #: too little of the policy resolved to bound it.
    p_lo: Decimal | None = None
    p_hi: Decimal | None = None
    #: Width as a share of the bill. A gate that proves 0 <= P <= B has proved
    #: nothing, and this number is how that shows up in the report rather than
    #: hiding behind a passing check.
    relative_width: float | None = None
    reconciled: bool | None = None

    @property
    def flagged(self) -> bool:
        return bool(self.violations)


def _tol(x: Decimal) -> Decimal:
    return max(PAISE, abs(x) * REL)


def _room_excess(spec: PolicySpec, claim: ClaimInput) -> tuple[Decimal, Decimal]:
    """(excess rupees, eligible/charged ratio). Ratio 1 means no excess."""
    limit_field = (spec.room_rent.icu if claim.icu_days > 0
                   else spec.room_rent.normal_room)
    if (limit_field is None or limit_field.is_missing
            or claim.room_rate_charged is None or claim.room_rate_charged <= 0):
        return Decimal(0), Decimal(1)

    si = None
    if spec.sum_insured is not None and not spec.sum_insured.is_missing:
        si = spec.sum_insured.value.amount
    if limit_field.value.basis is LimitBasis.PCT_SUM_INSURED and si is None:
        return Decimal(0), Decimal(1)

    eligible = limit_field.value.resolve(si)
    if eligible is None or claim.room_rate_charged <= eligible:
        return Decimal(0), Decimal(1)

    # The excess sits on the stay's charge: room for a ward stay, ICU for an
    # ICU stay (the engine's step 3). Counting the room head only missed the
    # ICU excess (LIMITATIONS P2b, fixed 28 Nov 2026). The engine deducts the
    # excess whichever of the two heads the stay is billed under, so both
    # count: an ICU stay billed as a "room" line was otherwise given no excess
    # (demo icu_high_value; exposed when the wording order became the default,
    # 28 Nov 2026).
    charged_room = sum((ln.amount for ln in claim.lines
                        if not ln.is_non_payable
                        and ln.head in (ChargeHead.ROOM, ChargeHead.ICU)),
                       Decimal(0))
    excess = (claim.room_rate_charged - eligible) * claim.room_days_charged
    excess = min(max(excess, Decimal(0)), charged_room)
    return excess, eligible / claim.room_rate_charged


def _copay_pct(spec: PolicySpec, claim: ClaimInput) -> Decimal:
    if spec.co_pay is None or spec.co_pay.is_missing:
        return Decimal(0)
    rule = spec.co_pay.value
    if rule.percent <= 0:
        return Decimal(0)
    if rule.applies_when.startswith("age_above") and rule.age_threshold is not None:
        if claim.insured_age is None or claim.insured_age <= rule.age_threshold:
            return Decimal(0)
    elif rule.applies_when == "zone_mismatch":
        zone = (spec.zone.value if spec.zone is not None and not spec.zone.is_missing
                else None)
        if not (zone and claim.zone and zone != claim.zone):
            return Decimal(0)
    return rule.percent


def _copay_possible(spec: PolicySpec, claim: ClaimInput) -> Decimal:
    """The co-pay that *might* apply, for the upper bound on deduction.

    A conditional co-pay that does not fire is zero in ``_copay_pct`` and its
    full percentage here, because D_hi has to cover the case where the
    condition is met in a way the gate cannot see.
    """
    if spec.co_pay is None or spec.co_pay.is_missing:
        return Decimal(0)
    return max(spec.co_pay.value.percent, Decimal(0))


def _deductible(spec: PolicySpec) -> Decimal:
    if spec.deductible is None or spec.deductible.is_missing:
        return Decimal(0)
    return spec.deductible.value.amount


def _wording_first(spec: PolicySpec) -> bool:
    """Does the engine take the deductible and co-pay before the sum-insured cap?

    Yes in the wording order (the default since 28 Nov 2026) and for a typed
    top-up in either order; no under ``stage_order("cap_first")``. The gate
    follows the engine's order, so its bounds hold for the answer the engine
    gives in the same context.
    """
    field = getattr(spec, "cover_type", None)
    topup = (field is not None and not field.is_missing
             and field.value in ("top_up", "super_top_up"))
    return topup or current_stage_order() == WORDING


def _deductible_left(spec: PolicySpec, claim: ClaimInput) -> Decimal:
    """The deductible the engine takes: a super top-up's aggregate deductible
    net of what earlier claims this policy year already met."""
    ded = _deductible(spec)
    field = getattr(spec, "cover_type", None)
    if field is not None and not field.is_missing and field.value == "super_top_up":
        ded = max(ded - claim.deductible_already_met, Decimal(0))
    return ded


def _late(balance: Decimal, available: Decimal | None, deductible: Decimal,
          copay: Decimal, wording_first: bool) -> Decimal:
    """Sum-insured cap, deductible and co-payment on ``balance``, in the
    engine's order. Monotone in ``balance`` in both orders."""
    if wording_first:
        balance = max(balance - deductible, Decimal(0))
        balance = balance * (Decimal(100) - copay) / Decimal(100)
        if available is not None:
            balance = min(balance, available)
        return max(balance, Decimal(0))
    if available is not None:
        balance = min(balance, available)
    balance = max(balance - deductible, Decimal(0))
    return max(balance * (Decimal(100) - copay) / Decimal(100), Decimal(0))


def _si_available(spec: PolicySpec, claim: ClaimInput) -> Decimal | None:
    if spec.sum_insured is None or spec.sum_insured.is_missing:
        return None
    base = spec.sum_insured.value.amount
    bonus = Decimal(0)
    if (spec.cumulative_bonus_pct is not None
            and not spec.cumulative_bonus_pct.is_missing):
        bonus = spec.cumulative_bonus_pct.value
    return max(base * (Decimal(1) + bonus / Decimal(100))
               - claim.sum_insured_already_used, Decimal(0))


def deduction_interval(spec: PolicySpec, claim: ClaimInput
                       ) -> tuple[Decimal, Decimal]:
    """(D_lo, D_hi): the least and greatest total deduction possible.

    Both walk the engine's order of operations. ``D_lo`` takes the minimum at
    every step and ``D_hi`` the maximum, so ``B - D_hi <= P <= B - D_lo`` holds
    for any settlement the engine could produce.
    """
    gross = claim.gross_amount
    non_payable = sum((ln.amount for ln in claim.lines if ln.is_non_payable),
                      Decimal(0))
    # Ambulance beyond the policy's own benefit (List I item 67) is fixed by
    # the contract, like a non-payable item, so it belongs in both bounds.
    amb = ambulance_ruling(spec, claim)
    non_payable += amb.cut
    allowed = {id(claim.lines[i]): a for i, a in amb.allowed.items()}
    excess, ratio = _room_excess(spec, claim)
    deductible = _deductible_left(spec, claim)
    available = _si_available(spec, claim)
    wording_first = _wording_first(spec)

    # ---- the floor: deductions that must happen -------------------------
    lo_balance = _late(gross - non_payable - excess, available, deductible,
                       _copay_pct(spec, claim), wording_first)
    d_lo = max(gross - lo_balance, Decimal(0))

    # ---- the ceiling: every deduction at its maximum ---------------------
    # Proportionate deduction is the big one. When the room breaches its cap
    # and the policy applies proportionate deduction, every non-exempt
    # associated head is scaled by the room ratio. Taking the worst case means
    # assuming it applies and that nothing is exempt.
    proportionate_max = Decimal(0)
    if ratio < 1:
        applies_field = spec.room_rent.proportionate_deduction_applies
        applies = True          # unknown means assume it applies: worst case
        if applies_field is not None and not applies_field.is_missing:
            applies = bool(applies_field.value)
        if applies:
            # Use the policy's own exempt-head list where it states one. That
            # is not an assumption, it is a term of the contract, and it
            # tightens D_hi enough to matter: on the synthetic corpus the
            # widest interval is a room-breach claim, and the exempt list
            # removes pharmacy, consumables and implants from the scaled base.
            exempt: set[str] = set()
            ex_field = spec.room_rent.proportionate_deduction_excluded_heads
            if ex_field is not None and not ex_field.is_missing:
                exempt = {str(h).lower() for h in ex_field.value}
            associated = sum(
                (allowed.get(id(ln), ln.amount) for ln in claim.lines
                 if not ln.is_non_payable
                 and ln.head not in (ChargeHead.ROOM, ChargeHead.ICU)  # excess above
                 and ln.head.value.lower() not in exempt),
                Decimal(0))
            proportionate_max = (Decimal(1) - ratio) * associated

    hi_balance = gross - non_payable - excess - proportionate_max
    # Sub-limits: worst case is the tightest one that could match.
    if spec.sub_limits is not None and not spec.sub_limits.is_missing:
        si = (spec.sum_insured.value.amount
              if spec.sum_insured is not None and not spec.sum_insured.is_missing
              else None)
        caps = [sub.limit.resolve(si, gross) for sub in spec.sub_limits.value]
        caps = [c for c in caps if c is not None]
        if caps:
            hi_balance = min(hi_balance, min(caps))
    hi_balance = _late(hi_balance, available, deductible,
                       _copay_possible(spec, claim), wording_first)
    d_hi = max(gross - max(hi_balance, Decimal(0)), Decimal(0))

    if d_hi < d_lo:              # can only happen through rounding
        d_hi = d_lo
    # Widen both ends by the rounding allowance, so the interval is a bound on
    # what the engine can actually produce rather than on exact arithmetic.
    d_lo = max(d_lo - QUANTISATION_SLACK, Decimal(0))
    d_hi = min(d_hi + QUANTISATION_SLACK, gross)
    return d_lo, d_hi


# ---------------------------------------------------------------- gate v2
# Tighter bounds (design: reports/review/RB_gate_v2_design.md). v1 above is
# unchanged and stays the product gate; v2 is selected with ``version=2``.
# Every step that the policy and the claim fix is taken exactly as the engine
# takes it, in the engine's order, in *both* bounds; only the readings the
# policy leaves open (proportionate deduction not stated or its exempt heads
# not stated, a co-payment condition the claim cannot decide) differ between
# them. v2 therefore shares the engine's disease matcher and stage order.

_RATIO_PLACES = Decimal("0.000001")        # the engine's room ratio precision


def _room_v2(spec: PolicySpec, claim: ClaimInput) -> tuple[Decimal, Decimal | None]:
    """(room or ICU excess, room ratio) exactly as the engine computes them."""
    limit_field = (spec.room_rent.icu if claim.icu_days > 0
                   else spec.room_rent.normal_room)
    if limit_field is None or limit_field.is_missing:
        return Decimal(0), None
    si = (spec.sum_insured.value.amount
          if spec.sum_insured is not None and not spec.sum_insured.is_missing else None)
    eligible = limit_field.value.resolve(si)
    charged = claim.room_rate_charged
    if eligible is None or not charged or charged <= eligible:
        return Decimal(0), None
    excess = (charged - eligible) * claim.room_days_charged
    return excess, (eligible / charged).quantize(_RATIO_PLACES)


def _policy_exempt(field_) -> set[ChargeHead]:
    out: set[ChargeHead] = set()
    for name in field_.value or []:
        try:
            out.add(ChargeHead(name))
        except ValueError:
            continue
    return out


def _proportionate_v2(spec: PolicySpec, claim: ClaimInput, allowed: dict,
                      ratio: Decimal | None) -> tuple[Decimal, Decimal]:
    """(least, greatest) proportionate deduction over the open readings."""
    if ratio is None:
        return Decimal(0), Decimal(0)
    rr = spec.room_rent
    applies = rr.proportionate_deduction_applies
    exempt_f = rr.proportionate_deduction_excluded_heads
    applies_known = applies is not None and not applies.is_missing
    exempt_known = exempt_f is not None and not exempt_f.is_missing
    if applies_known and not applies.value:
        return Decimal(0), Decimal(0)
    # A wording that carries IRDAI 151/06/2020 clause 7 ("not applicable for
    # ICU charges"): an ICU stay is not scaled, as in the engine. A silent
    # record keeps the engine's deduction in both bounds, as before.
    icu_f = getattr(rr, "proportionate_deduction_on_icu_stay", None)
    if (claim.icu_days > 0 and icu_f is not None and not icu_f.is_missing
            and icu_f.value is False):
        return Decimal(0), Decimal(0)

    def cut(exempt: set[ChargeHead]) -> Decimal:
        base = sum((allowed.get(id(ln), ln.amount) for ln in claim.lines
                    if not ln.is_non_payable and ln.head not in exempt
                    and ln.head not in (ChargeHead.ROOM, ChargeHead.ICU)  # excess above
                    and allowed.get(id(ln), ln.amount) > 0), Decimal(0))
        return base * (Decimal(1) - ratio)

    exempt = _policy_exempt(exempt_f) if exempt_known else set()
    if applies_known and exempt_known:          # the policy fixes it
        r = cut(exempt)
        return r, r
    return Decimal(0), cut(exempt)


def _copay_v2(spec: PolicySpec, claim: ClaimInput) -> tuple[Decimal, Decimal]:
    """(least, greatest) co-payment rate over the open readings."""
    zero = Decimal(0)
    if spec.co_pay is None or spec.co_pay.is_missing or spec.co_pay.value.percent <= 0:
        return zero, zero
    rule = spec.co_pay.value
    pct = rule.percent
    if rule.applies_when.startswith("age_above") and rule.age_threshold is not None:
        if claim.insured_age is None:
            return zero, pct
        return (pct, pct) if claim.insured_age > rule.age_threshold else (zero, zero)
    if rule.applies_when == "zone_mismatch":
        zone = (spec.zone.value if spec.zone is not None and not spec.zone.is_missing
                else None)
        if not (zone and claim.zone):
            return zero, pct
        return (pct, pct) if zone != claim.zone else (zero, zero)
    return pct, pct


def _late_stages_v2(spec: PolicySpec, claim: ClaimInput, balance: Decimal,
                    copay: Decimal) -> Decimal:
    """Engine stages 5 to 8 on ``balance``: matched sub-limits, then the
    deductible, co-payment and sum-insured cap in the engine's order
    (``_late``). Monotone in ``balance``."""
    si = (spec.sum_insured.value.amount
          if spec.sum_insured is not None and not spec.sum_insured.is_missing else None)
    subs = (spec.sub_limits.value
            if spec.sub_limits is not None and not spec.sub_limits.is_missing else None) or []
    for sub in subs:
        if condition_match(sub.name, claim.diagnosis, "sub_limit") is None:
            continue
        cap = sub.limit.resolve(si, balance)
        if cap is not None and balance > cap:
            balance = cap
    available = None
    if si is not None and si > 0:
        bonus = Decimal(0)
        if (spec.cumulative_bonus_pct is not None
                and not spec.cumulative_bonus_pct.is_missing):
            bonus = spec.cumulative_bonus_pct.value
        available = max(si * (Decimal(1) + bonus / Decimal(100))
                        - claim.sum_insured_already_used, Decimal(0))
    return _late(balance, available, _deductible_left(spec, claim), copay,
                 _wording_first(spec))


def _payout_range_v2(spec: PolicySpec, claim: ClaimInput) -> tuple[Decimal, Decimal]:
    """(least, greatest) payout the policy allows, before the rounding allowance."""
    amb = ambulance_ruling(spec, claim)
    allowed = {id(claim.lines[i]): a for i, a in amb.allowed.items()}
    non_payable = sum((ln.amount for ln in claim.lines if ln.is_non_payable),
                      Decimal(0)) + amb.cut
    excess, ratio = _room_v2(spec, claim)
    r_lo, r_hi = _proportionate_v2(spec, claim, allowed, ratio)
    c_lo, c_hi = _copay_v2(spec, claim)
    base = claim.gross_amount - non_payable - excess
    least = _late_stages_v2(spec, claim, base - r_hi, c_hi)
    most = _late_stages_v2(spec, claim, base - r_lo, c_lo)
    return least, max(most, least)


def deduction_interval_v2(spec: PolicySpec, claim: ClaimInput
                          ) -> tuple[Decimal, Decimal]:
    """(D_lo, D_hi) for gate v2, widened by the rounding allowance."""
    gross = claim.gross_amount
    least, most = _payout_range_v2(spec, claim)
    d_lo = max(gross - most - QUANTISATION_SLACK, Decimal(0))
    d_hi = min(gross - least + QUANTISATION_SLACK, gross)
    return d_lo, max(d_hi, d_lo)


def _has_live_covered_head(spec: PolicySpec, claim: ClaimInput) -> bool:
    """Is there a covered head with money on it that no sub-limit zeroes?"""
    allowed = {id(claim.lines[i]): a
               for i, a in ambulance_ruling(spec, claim).allowed.items()}
    payable_lines = [ln for ln in claim.lines
                     if not ln.is_non_payable and allowed.get(id(ln), ln.amount) > 0]
    if not payable_lines:
        return False
    if spec.sub_limits is not None and not spec.sub_limits.is_missing:
        si = (spec.sum_insured.value.amount
              if spec.sum_insured is not None and not spec.sum_insured.is_missing
              else None)
        for sub in spec.sub_limits.value:
            if condition_match(sub.name, claim.diagnosis, "sub_limit") is not None:
                cap = sub.limit.resolve(si, claim.gross_amount)
                if cap is not None and cap <= 0:
                    return False
    available = _si_available(spec, claim)
    if available is not None and available <= 0:
        return False
    # A deductible at least as large as the smallest balance any reading of
    # the policy allows leaves nothing either (LIMITATIONS P2: before this,
    # the engine's correct 0 was flagged on 24 of the 300 B3 test claims).
    if _deductible(spec) > 0 and _payout_range_v2(spec, claim)[0] <= PAISE:
        return False
    # A 100% co-payment leaves nothing, so zero is a legitimate answer there.
    return _copay_pct(spec, claim) < 100


def gate(spec: PolicySpec, claim: ClaimInput, candidate: Decimal | None,
         lines: list[LineItem] | None = None, *, version: int = 1) -> GateResult:
    """Check a candidate settlement. Returns every violated condition.

    ``lines`` is the generator's own per-head working. When supplied, the
    reconciliation checks run and are by far the most informative; when it is
    absent the gate falls back to the interval and the per-head bounds, which
    is strictly weaker.

    ``version`` 1 (the default, the product gate) uses ``deduction_interval``;
    2 uses ``deduction_interval_v2``. Everything else is shared.
    """
    if version not in (1, 2):
        raise ValueError(f"unknown gate version {version!r}")
    res = GateResult()
    if candidate is None:
        res.violations.append("no answer to check")
        return res

    gross = claim.gross_amount

    # ---- 1. elementary bounds -------------------------------------------
    if candidate < -PAISE:
        res.violations.append(f"payable {candidate:,.2f} is negative")
    if candidate > gross + _tol(gross):
        res.violations.append(
            f"payable {candidate:,.2f} exceeds the bill of {gross:,.2f}")

    # ---- 2. repudiation is exact ----------------------------------------
    grounds = check_admissibility(spec, claim)
    if grounds and abs(candidate) > PAISE:
        res.violations.append(
            f"claim is repudiated ({'; '.join(grounds)}), so the payable must "
            f"be 0, not {candidate:,.2f}")
        return res

    # ---- 3. the two-sided interval --------------------------------------
    d_lo, d_hi = (deduction_interval(spec, claim) if version == 1
                  else deduction_interval_v2(spec, claim))
    p_hi, p_lo = gross - d_lo, gross - d_hi
    res.p_lo, res.p_hi = p_lo, p_hi
    res.relative_width = float((p_hi - p_lo) / gross) if gross else None

    if not grounds:
        if candidate > p_hi + _tol(p_hi):
            res.violations.append(
                f"payable {candidate:,.2f} exceeds {p_hi:,.2f}, the most the "
                f"policy can pay once mandatory deductions are taken")
        if candidate < p_lo - _tol(p_lo):
            res.violations.append(
                f"payable {candidate:,.2f} is below {p_lo:,.2f}, the least the "
                f"policy can pay even with every deduction at its maximum")

        # ---- 4. the non-zero floor --------------------------------------
        if abs(candidate) <= PAISE and _has_live_covered_head(spec, claim):
            res.violations.append(
                "payable is 0 on an admissible claim that still has a covered "
                "head with a non-zero billed amount and no sub-limit zeroing it")

    # ---- 5. line-item reconciliation -------------------------------------
    if lines is not None:
        res.reconciled = True
        billed_total = sum((ln.billed for ln in lines), Decimal(0))
        allowed_total = sum((ln.allowed for ln in lines), Decimal(0))

        for ln in lines:
            if abs(ln.allowed + ln.deduction - ln.billed) > _tol(ln.billed):
                res.reconciled = False
                res.violations.append(
                    f"{ln.head}: allowed {ln.allowed:,.2f} + deduction "
                    f"{ln.deduction:,.2f} != billed {ln.billed:,.2f}")
            if ln.allowed < -PAISE:
                res.reconciled = False
                res.violations.append(f"{ln.head}: allowed is negative")
            if ln.allowed > ln.billed + _tol(ln.billed):
                res.reconciled = False
                res.violations.append(
                    f"{ln.head}: allowed {ln.allowed:,.2f} exceeds billed "
                    f"{ln.billed:,.2f}")

        cap = _head_caps(spec, claim)
        for ln in lines:
            limit = cap.get(ln.head.lower())
            if limit is not None and ln.allowed > limit + _tol(limit):
                res.reconciled = False
                res.violations.append(
                    f"{ln.head}: allowed {ln.allowed:,.2f} exceeds its cap of "
                    f"{limit:,.2f}")

        if abs(billed_total - gross) > _tol(gross):
            res.reconciled = False
            res.violations.append(
                f"line items bill {billed_total:,.2f}, the claim bills "
                f"{gross:,.2f}")
        if abs(allowed_total - candidate) > _tol(candidate or Decimal(1)):
            res.reconciled = False
            res.violations.append(
                f"allowed heads sum to {allowed_total:,.2f} but the stated "
                f"payable is {candidate:,.2f}")

        # A mandatory non-payable head must be allowed nothing.
        np_heads = {ln.description.lower() for ln in claim.lines if ln.is_non_payable}
        for ln in lines:
            if ln.head.lower() in np_heads and ln.allowed > PAISE:
                res.reconciled = False
                res.violations.append(
                    f"{ln.head} is a non-payable item but {ln.allowed:,.2f} "
                    f"was allowed")

    return res


def _head_caps(spec: PolicySpec, claim: ClaimInput) -> dict[str, Decimal]:
    """Per-head rupee caps the gate can resolve. Missing means uncapped."""
    caps: dict[str, Decimal] = {}
    limit_field = (spec.room_rent.icu if claim.icu_days > 0
                   else spec.room_rent.normal_room)
    if limit_field is not None and not limit_field.is_missing:
        si = (spec.sum_insured.value.amount
              if spec.sum_insured is not None and not spec.sum_insured.is_missing
              else None)
        per_day = limit_field.value.resolve(si)
        if per_day is not None:
            caps[ChargeHead.ROOM.value] = per_day * max(claim.room_days_charged, 1)
    # What was billed for a head is itself a cap on what can be allowed for it.
    billed: dict[str, Decimal] = {}
    for ln in claim.lines:
        billed[ln.head.value] = billed.get(ln.head.value, Decimal(0)) + ln.amount
    for key, amount in billed.items():
        caps[key] = min(caps[key], amount) if key in caps else amount
    # Ambulance: no more than the policy's own benefit allows (List I item 67).
    amb = ambulance_ruling(spec, claim)
    if amb.allowed:
        key = ChargeHead.AMBULANCE.value
        caps[key] = min(caps.get(key, Decimal(0)), sum(amb.allowed.values(), Decimal(0)))
    return caps
