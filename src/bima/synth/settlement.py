"""B7: a synthetic insurer settlement letter, with known wrongful deductions injected.

The correct letter lists the engine's own deduction trail and pays the
engine's amount. An injection adds one wrongful deduction of a kind seen in
Ombudsman awards, computed exactly, so every letter carries its ground truth:
which deductions are wrongful, by how much, and the amount still owed.

Kinds:
* ``consumables_excluded``: consumables lines deducted although the policy pays them;
* ``payable_marked_non_payable``: one payable line (an investigation or doctor's
  fee) deducted as "non-payable";
* ``proportionate_scope``: proportionate deduction also applied to the heads the
  policy exempts (only where the engine applied it);
* ``copay_on_gross``: co-pay taken on the billed total net of non-payables,
  instead of on the amount after the other deductions (only where co-pay applies);
* ``arithmetic``: the amount paid is lower than the listed deductions imply
  (a summing error), with no extra line.

Everything here is synthetic.
"""
from __future__ import annotations

import random
from decimal import ROUND_HALF_UP, Decimal

from ..engine.claims import adjudicate
from ..schemas.claim import ChargeHead, ClaimInput
from ..schemas.policy_spec import PolicySpec

INJECTIONS = ("consumables_excluded", "payable_marked_non_payable", "proportionate_scope",
              "copay_on_gross", "arithmetic")


def r2(x: Decimal) -> Decimal:
    return Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _extra(kind: str, spec: PolicySpec, claim: ClaimInput, result, rng: random.Random):
    """(reason, amount) of the wrongful deduction, or None if it cannot apply."""
    lines = [ln for ln in claim.lines if not ln.is_non_payable]
    steps = {s.rule_id.split(":")[0]: s for s in result.steps}
    if kind == "consumables_excluded":
        amt = sum((ln.amount for ln in lines if ln.head is ChargeHead.CONSUMABLES), Decimal(0))
        return ("Consumables not payable", amt) if amt else None
    if kind == "payable_marked_non_payable":
        pool = [ln for ln in lines if ln.head in (ChargeHead.INVESTIGATION, ChargeHead.DOCTOR)]
        if not pool:
            return None
        ln = rng.choice(pool)
        return (f"Non-payable item: {ln.description}", ln.amount)
    if kind == "proportionate_scope":
        prop = steps.get("room_rent_proportionate")
        exempt = spec.room_rent.proportionate_deduction_excluded_heads
        if prop is None or exempt is None or exempt.is_missing or not exempt.value:
            return None
        rate = claim.room_rate_charged
        limit = spec.room_rent.icu if claim.icu_days else spec.room_rent.normal_room
        eligible = limit.value.resolve(spec.sum_insured.value.amount)
        ratio = (eligible / rate).quantize(Decimal("0.000001"))
        base = sum((ln.amount for ln in lines if ln.head.value in exempt.value), Decimal(0))
        amt = r2(base * (1 - ratio))
        return ("Proportionate deduction on pharmacy, consumables and implants", amt) if amt else None
    if kind == "copay_on_gross":
        cop = steps.get("co_pay")
        if cop is None:
            return None
        pct = spec.co_pay.value.percent
        base = claim.gross_amount - sum((ln.amount for ln in claim.lines if ln.is_non_payable),
                                        Decimal(0))
        amt = r2(base * pct / 100) - cop.amount
        return ("Co-payment (recomputed)", amt) if amt > 0 else None
    if kind == "arithmetic":
        amt = r2(result.payable_amount * Decimal(rng.randint(1, 5)) / 100)
        return ("(summing error)", amt) if amt > 0 else None
    raise ValueError(kind)


def letter_for(spec: PolicySpec, claim: ClaimInput, rng: random.Random,
               inject: list[str]) -> dict:
    result = adjudicate(spec, claim)
    deductions = [{"reason": s.label, "amount": str(s.amount), "rule": s.rule_id, "wrongful": False}
                  for s in result.steps]
    injected = []
    paid = result.payable_amount
    for kind in inject:
        extra = _extra(kind, spec, claim, result, rng)
        if extra is None:
            continue
        reason, amt = extra
        amt = min(r2(amt), paid)
        if amt <= 0:
            continue
        paid -= amt
        injected.append({"type": kind, "reason": reason, "amount": str(amt)})
        if kind != "arithmetic":
            deductions.append({"reason": reason, "amount": str(amt), "rule": kind, "wrongful": True})
    return {"claim_id": claim.claim_id, "gross": str(claim.gross_amount),
            "deductions": deductions, "paid": r2(paid), "correct_payable": result.payable_amount,
            "owed": r2(result.payable_amount - paid), "injected": injected,
            "repudiated": bool(result.repudiation_grounds)}
