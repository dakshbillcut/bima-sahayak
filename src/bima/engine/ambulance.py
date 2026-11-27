"""Road ambulance on a hospital bill (lead prompt L8(b), owner's decision).

**The rule.** An ambulance charge is not payable as a bill line: it is item 67,
"AMBULANCE", of List I of the IRDAI list of non-payable items. A policy that
states its own ambulance benefit (``PolicySpec.ambulance_benefit``, a capped
``Limit`` read from the wording) still pays the charge up to that cap.

**Primary source.** Master Circular on Standardization of Health Insurance
Products, IRDAI/HLT/REG/CIR/193/07/2020 (22 July 2020), Section 1, Annexure I,
"List I - Optional Items": "Items specified in the list are the Optional Items
to which Insurers may offer coverage"; item 67 "AMBULANCE", page 28 of 155.
The standard product in the same circular shows the two halves together: its
Annexure-A List I carries the same item 67 (page 137), and its own wording
pays "Expenses incurred on road Ambulance subject to a maximum of Rs.2000/-
per hospitalisation" (clause 4.1.1 v, page 121). The circular is listed as
superseded in Annexure-6 (item 1) of the 2024 Master Circular on Health
Insurance Business, which carries no list of its own; see
``docs/REGULATORY_FINDINGS.md``.

**What counts as an ambulance line.** A line billed under
``ChargeHead.AMBULANCE`` that is not already non-payable for another reason.
"Ambulance collar" (List I item 49) and "Ambulance equipment" (item 50) are
separate items, flagged by the list matcher, and are cut once, as non-payable
items, not again here.

**How the cap is applied.** The cap is per claim. ``per`` says what the
wording measured it against:

* ``hospitalisation`` / ``event``: exactly one claim.
* ``policy_year``: earlier ambulance claims in the same year are not known,
  so the figure is an upper bound, and a warning says so.
* ``unstated``: applied per hospitalisation, with a warning.

A percent-of-sum-insured cap with no sum insured cannot be resolved; nothing
is cut and a warning says the figure is an upper bound. A ``no_limit`` benefit
pays the charge in full. Where several ambulance lines share one cap, the
allowance is used up in bill order; the total cut does not depend on the order.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from ..schemas.claim import ChargeHead, ClaimInput
from ..schemas.policy_spec import LimitBasis, PolicySpec

TWO_DP = Decimal("0.01")

#: The list item, cited where the policy states no ambulance benefit.
LIST_I_ITEM = ("IRDAI/HLT/REG/CIR/193/07/2020 Annexure I List I item 67 "
               "(2020; superseded 2024, no list in the 2024 circular)")


def _r2(x: Decimal) -> Decimal:
    return Decimal(x).quantize(TWO_DP, rounding=ROUND_HALF_UP)


@dataclass
class AmbulanceRuling:
    """What the rule does to one claim's ambulance lines."""

    #: index into ``claim.lines`` -> rupees allowed on that line
    allowed: dict[int, Decimal] = field(default_factory=dict)
    #: index into ``claim.lines`` -> rupees cut from that line
    cut_by_line: dict[int, Decimal] = field(default_factory=dict)
    rule_id: str = ""
    label: str = ""
    explanation: str = ""
    clause_id: str | None = None
    page: int | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def cut(self) -> Decimal:
        return _r2(sum(self.cut_by_line.values(), Decimal(0)))


def ambulance_lines(claim: ClaimInput) -> list[int]:
    """Indices of the lines the rule applies to."""
    return [i for i, ln in enumerate(claim.lines)
            if ln.head is ChargeHead.AMBULANCE and not ln.is_non_payable]


def _sum_insured(spec: PolicySpec) -> Decimal | None:
    if spec.sum_insured is None or spec.sum_insured.is_missing:
        return None
    return spec.sum_insured.value.amount


def ruling(spec: PolicySpec, claim: ClaimInput) -> AmbulanceRuling:
    """Apply List I item 67 and the policy's ambulance cap to the bill."""
    out = AmbulanceRuling()
    idx = ambulance_lines(claim)
    if not idx:
        return out
    billed = sum((claim.lines[i].amount for i in idx), Decimal(0))
    listing = "; ".join(f"{claim.lines[i].description}: {claim.lines[i].amount:,.2f}"
                        for i in idx)
    benefit = spec.ambulance_benefit
    stated = benefit is not None and not benefit.is_missing and benefit.value is not None

    if not stated:
        out.cut_by_line = {i: claim.lines[i].amount for i in idx}
        out.allowed = {i: Decimal(0) for i in idx}
        out.rule_id, out.label = "ambulance_list_i", "Ambulance (not covered)"
        out.clause_id = LIST_I_ITEM
        out.explanation = (
            f"Road ambulance ({listing}) is item 67, 'AMBULANCE', of List I of the "
            f"IRDAI list of non-payable items, an item an insurer may cover only "
            f"as an optional benefit, and the policy as parsed states no "
            f"ambulance benefit. If your policy covers road ambulance, it pays "
            f"up to the limit the wording states.")
        return out

    lim = benefit.value
    cap = lim.resolve(_sum_insured(spec))
    if cap is None:
        if lim.basis is not LimitBasis.NO_LIMIT:
            out.warnings.append(
                "the policy's ambulance benefit could not be resolved to a rupee "
                "cap (a percent of a sum insured that was not available, or no "
                "amount read); the ambulance charge was paid in full, so the "
                "payable figure is an upper bound.")
        out.allowed = {i: claim.lines[i].amount for i in idx}
        return out

    if lim.per == "policy_year":
        out.warnings.append(
            f"the ambulance benefit is capped at {cap:,.2f} per policy year; "
            f"ambulance already claimed earlier in the policy year is not known "
            f"here, so the ambulance amount paid is an upper bound.")
    elif lim.per not in ("hospitalisation", "event"):
        out.warnings.append(
            f"the wording caps the ambulance benefit at {cap:,.2f} without saying "
            f"per what; it was applied per hospitalisation.")

    left = max(cap, Decimal(0))
    for i in idx:
        amount = claim.lines[i].amount
        take = min(amount, left)
        left -= take
        out.allowed[i] = take
        if amount - take > 0:
            out.cut_by_line[i] = amount - take
    if out.cut_by_line:
        e = benefit.evidence[0] if benefit.evidence else None
        out.clause_id = e.clause_id if e else None
        out.page = e.page if e else None
        out.rule_id, out.label = "ambulance_benefit_cap", "Ambulance above the policy's limit"
        out.explanation = (
            f"Ambulance billed {billed:,.2f} ({listing}) against the policy's "
            f"ambulance benefit of {cap:,.2f} per {lim.per}; the rest is not "
            f"payable (IRDAI List I item 67 makes ambulance payable only as the "
            f"policy's own benefit).")
    return out
