"""Claim input and adjudication output.

The adjudication carries a full deduction trail. This is the thing an LLM
cannot give you: not just a number, but an ordered list of which rule fired,
which clause authorised it, and what it cost the claimant in rupees.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field


class ChargeHead(str, Enum):
    """Billing heads. Proportionate deduction applies per head, so this
    classification directly determines the settled amount."""

    ROOM = "room"
    ICU = "icu"
    NURSING = "nursing"
    DOCTOR = "doctor"              # consultant / visiting / surgeon fees
    OT = "ot"                      # operation theatre
    INVESTIGATION = "investigation"
    PHARMACY = "pharmacy"
    CONSUMABLES = "consumables"
    IMPLANT = "implant"
    PROCEDURE = "procedure"
    AMBULANCE = "ambulance"
    OTHER = "other"

    @classmethod
    def default_proportionate_exempt(cls) -> set[ChargeHead]:
        """Heads most wordings exempt from proportionate scaling.

        This is only a default. The actual list is a per-policy field
        (``RoomRentRule.proportionate_deduction_excluded_heads``) because
        wordings differ, and the difference is worth real money.
        """
        return {cls.PHARMACY, cls.CONSUMABLES, cls.IMPLANT, cls.AMBULANCE}


class ClaimLine(BaseModel):
    """One billed charge, classified for adjudication."""

    description: str
    head: ChargeHead
    amount: Decimal = Field(..., ge=0)
    qty: Decimal | None = Field(None, ge=0)
    rate: Decimal | None = Field(None, ge=0)
    service_date: date | None = None
    is_non_payable: bool = Field(
        False, description="On the IRDAI 145-item list, or excluded by the wording"
    )
    non_payable_reason: str | None = None
    source_line_item_id: int | None = Field(
        None, description="Links back to the annotated bill line for error attribution"
    )


class ClaimInput(BaseModel):
    """Everything needed to adjudicate, other than the policy itself."""

    claim_id: str
    policy_inception: date = Field(..., description="First-ever inception, not this renewal")
    admission_date: date
    discharge_date: date
    lines: list[ClaimLine]

    # room actually occupied, needed for the proportionate-deduction test
    room_rate_charged: Decimal | None = Field(None, ge=0)
    room_category_occupied: str | None = None
    icu_days: int = Field(0, ge=0)
    room_days: int | None = Field(
        None, ge=0,
        description=(
            "Days billed at room_rate_charged, when that is not the whole "
            "stay: a bill with both ward and ICU days charges the ward rate "
            "for the ward days only. None means the whole length of stay."
        ),
    )

    # claimant and clinical context
    insured_age: int | None = Field(None, ge=0, le=120)
    diagnosis: str | None = None
    is_pre_existing: bool | None = Field(
        None, description="Whether the diagnosis is a declared or established PED"
    )
    is_accident: bool = False
    zone: str | None = None

    # exclusions that turn on a fact of the case rather than on the diagnosis
    asserted_exclusions: list[str] = Field(
        default_factory=list,
        description=(
            "Standard codes (Excl04, Excl09, ...) or product-specific exclusion "
            "titles whose factual trigger is established for this claim. Stated "
            "by the user or taken from the insurer's letter; never inferred."
        ),
    )
    exclusion_exceptions: list[str] = Field(
        default_factory=list,
        description=(
            "Codes or titles of conditional exclusions whose carve-out is met "
            "(Excl06 BMI criteria, Excl08 reconstruction, Excl15 7.5 dioptres "
            "or more, Excl18 where the schedule carries a maternity benefit)."
        ),
    )

    # prior utilisation in the policy year
    sum_insured_already_used: Decimal = Field(Decimal(0), ge=0)
    #: Super top-up only: admissible amounts of earlier claims this policy year
    #: that already count against the aggregate deductible.
    deductible_already_met: Decimal = Field(Decimal(0), ge=0)

    # ---- the hospital's billing (review finding D3, 28 Nov 2026) ----------
    #: Whether the hospital charges more for associated services in a higher
    #: room category. None means unknown: the proportionate deduction is kept
    #: (the cautious figure) and the amount at stake is stated. False: no
    #: proportionate deduction, as wordings carrying IRDAI's June 2020 norm say
    #: of "hospitals which do not follow differential billing".
    hospital_differential_billing: bool | None = None
    #: Heads the hospital bills at one rate whatever the room ("expenses in
    #: respect of which differential billing is not adopted"): never scaled.
    heads_not_differentially_billed: list[ChargeHead] = Field(default_factory=list)

    @property
    def length_of_stay_days(self) -> int:
        """Nights charged. Same-day discharge still counts as one day."""
        return max((self.discharge_date - self.admission_date).days, 1)

    @property
    def room_days_charged(self) -> int:
        """Days the room excess runs over: ``room_days`` when given, else the
        whole stay."""
        if self.room_days is not None:
            return self.room_days
        return self.length_of_stay_days

    @property
    def months_since_inception(self) -> int:
        d = self.admission_date
        i = self.policy_inception
        return (d.year - i.year) * 12 + (d.month - i.month) - (1 if d.day < i.day else 0)

    @property
    def gross_amount(self) -> Decimal:
        return sum((line.amount for line in self.lines), Decimal(0))


class Outcome(str, Enum):
    PAYABLE = "payable"
    PARTIALLY_PAYABLE = "partially_payable"
    REPUDIATED = "repudiated"


class DeductionStep(BaseModel):
    """One rule application, with the clause that authorised it."""

    order: int
    rule_id: str = Field(..., description="Stable id, e.g. 'room_rent_proportionate'")
    label: str
    amount: Decimal = Field(..., description="Rupees removed; negative means added back")
    running_total: Decimal
    clause_id: str | None = None
    page: int | None = None
    explanation: str


class Adjudication(BaseModel):
    """The result, with a complete audit trail."""

    claim_id: str
    outcome: Outcome
    gross_amount: Decimal
    admissible_amount: Decimal
    payable_amount: Decimal
    steps: list[DeductionStep]
    repudiation_grounds: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @property
    def total_deducted(self) -> Decimal:
        return self.gross_amount - self.payable_amount

    def explain(self) -> str:
        """Human-readable trail, in the order the rules fired."""
        out = [f"Claim {self.claim_id}: {self.outcome.value}",
               f"  Gross billed            {self.gross_amount:>14,.2f}"]
        for step in self.steps:
            clause = f" [{step.clause_id}]" if step.clause_id else ""
            out.append(f"  {step.label:<22}  {-step.amount:>14,.2f}   "
                       f"-> {step.running_total:>12,.2f}{clause}")
        out.append(f"  Payable                 {self.payable_amount:>14,.2f}")
        if self.repudiation_grounds:
            out.append("  Repudiated on: " + "; ".join(self.repudiation_grounds))
        return "\n".join(out)
