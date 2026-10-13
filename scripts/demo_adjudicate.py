"""End-to-end demonstration of the deterministic claims engine.

A realistic Indian health claim: a four-day admission where the family took a
room one category above entitlement. The bill is ₹2,47,500 and the family
expects roughly that back. What they actually receive is far less, and almost
none of the shortfall is the room charge itself — it is the proportionate
deduction that the room upgrade triggers across every other head.

This is the case the project exists to make legible. Run it with:

    python scripts/demo_adjudicate.py
"""
from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.reference.non_payable import match as match_non_payable  # noqa: E402
from bima.schemas.build import absent, sourced  # noqa: E402
from bima.schemas.claim import ChargeHead, ClaimInput, ClaimLine  # noqa: E402
from bima.schemas.policy_spec import (  # noqa: E402
    ClaimsProcedure,
    CoPay,
    Limit,
    LimitBasis,
    Money,
    PolicySpec,
    RoomRentRule,
    WaitingPeriod,
)

DOC = "demo_cis_0001"


def build_policy() -> PolicySpec:
    """A typical ₹5,00,000 floater with a 1%-of-SI room cap and 10% co-pay."""
    return PolicySpec(
        insurer="Demo General Insurance",
        product_name="Demo Health Optima",
        uin="DEMOHLIP24001V012425",
        doc_id=DOC,
        source_kind="cis",
        sum_insured=sourced(Money(amount=Decimal("500000")), doc_id=DOC, page=2,
                            clause_id="CIS.3", quote="Sum Insured: Rs. 5,00,000"),
        cumulative_bonus_pct=absent(),
        restoration_available=sourced(True, doc_id=DOC, page=2, clause_id="CIS.9",
                                      quote="Restoration of Sum Insured: Yes"),
        deductible=absent(),
        co_pay=sourced(CoPay(percent=Decimal("10")), doc_id=DOC, page=2,
                       clause_id="CIS.6", quote="Co-payment: 10% on every claim"),
        room_rent=RoomRentRule(
            normal_room=sourced(
                Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal("1"), per="day"),
                doc_id=DOC, page=3, clause_id="CIS.5",
                quote="Room Rent: 1% of Sum Insured per day",
            ),
            icu=sourced(
                Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal("2"), per="day"),
                doc_id=DOC, page=3, clause_id="CIS.5",
                quote="ICU: 2% of Sum Insured per day",
            ),
            room_category=sourced("Single Private AC Room", doc_id=DOC, page=3,
                                  clause_id="CIS.5", quote="Single Private AC Room"),
            proportionate_deduction_applies=sourced(
                True, doc_id=DOC, page=3, clause_id="4.3",
                quote=("If the Insured occupies a room with rent higher than the "
                       "eligible limit, all associated medical expenses shall be "
                       "payable in the proportion of the eligible room rent to the "
                       "room rent actually charged."),
            ),
            proportionate_deduction_excluded_heads=sourced(
                ["pharmacy", "consumables", "implant"], doc_id=DOC, page=3,
                clause_id="4.3",
                quote="Cost of pharmacy, consumables and implants shall be excluded "
                      "from proportionate deduction.",
            ),
        ),
        sub_limits=sourced([], doc_id=DOC, page=4, quote="No disease-wise sub-limits"),
        pre_hospitalisation_days=sourced(30, doc_id=DOC, page=2, quote="30 days"),
        post_hospitalisation_days=sourced(60, doc_id=DOC, page=2, quote="60 days"),
        day_care_covered=sourced(True, doc_id=DOC, page=2, quote="Covered"),
        ayush_covered=absent(),
        domiciliary_covered=absent(),
        waiting_periods=sourced(
            [
                WaitingPeriod(kind="initial", months=1, exclusion_code="Excl03"),
                WaitingPeriod(kind="ped", months=36, exclusion_code="Excl01"),
                WaitingPeriod(kind="specific_disease", months=24,
                              applies_to=["Cataract", "Hernia", "Hysterectomy"],
                              exclusion_code="Excl02"),
            ],
            doc_id=DOC, page=5, clause_id="CIS.7", quote="Waiting periods as stated",
        ),
        exclusions=sourced([], doc_id=DOC, page=6, quote="Standard exclusions Excl01-Excl18"),
        claims_procedure=ClaimsProcedure(
            cashless_preauth_hours=sourced(48, doc_id=DOC, page=7, quote="48 hours"),
            emergency_intimation_hours=sourced(24, doc_id=DOC, page=7, quote="24 hours"),
            planned_intimation_hours=sourced(48, doc_id=DOC, page=7, quote="48 hours"),
            document_submission_days=sourced(15, doc_id=DOC, page=7, quote="15 days"),
        ),
    )


#: The bill, as printed. Non-payable status is resolved from the IRDAI table
#: rather than hand-declared, which is what the annotation pipeline will do.
RAW_BILL: list[tuple[str, ChargeHead, str]] = [
    ("Room Rent - Deluxe Room (day 1)", ChargeHead.ROOM, "10000"),
    ("Room Rent - Deluxe Room (day 2)", ChargeHead.ROOM, "10000"),
    ("Room Rent - Deluxe Room (day 3)", ChargeHead.ROOM, "10000"),
    ("Room Rent - Deluxe Room (day 4)", ChargeHead.ROOM, "10000"),
    ("Surgeon fees", ChargeHead.DOCTOR, "65000"),
    ("Anaesthetist charges", ChargeHead.DOCTOR, "18000"),
    ("Operation theatre charges", ChargeHead.OT, "28000"),
    ("MRI Brain with contrast", ChargeHead.INVESTIGATION, "14000"),
    ("Pathology - CBC, LFT, KFT", ChargeHead.INVESTIGATION, "6500"),
    ("Nursing charges", ChargeHead.NURSING, "12000"),
    ("Pharmacy - inpatient drugs", ChargeHead.PHARMACY, "31000"),
    ("Implant - titanium mesh", ChargeHead.IMPLANT, "42000"),
    ("Gloves (sterile)", ChargeHead.CONSUMABLES, "1800"),
    ("Admission charges", ChargeHead.OTHER, "500"),
    ("Telephone charges", ChargeHead.OTHER, "300"),
    ("Attendant charges", ChargeHead.OTHER, "1200"),
    ("Documentation charges", ChargeHead.OTHER, "700"),
]


def build_claim() -> ClaimInput:
    lines: list[ClaimLine] = []
    for i, (desc, head, amount) in enumerate(RAW_BILL):
        hit = match_non_payable(desc)
        lines.append(ClaimLine(
            description=desc,
            head=head,
            amount=Decimal(amount),
            is_non_payable=hit is not None,
            non_payable_reason=hit.reason if hit else None,
            source_line_item_id=i,
        ))
    return ClaimInput(
        claim_id="DEMO-2024-0001",
        policy_inception=date(2019, 4, 1),
        admission_date=date(2024, 6, 1),
        discharge_date=date(2024, 6, 5),
        lines=lines,
        room_rate_charged=Decimal("10000"),
        room_category_occupied="Deluxe Room",
        insured_age=52,
        diagnosis="Meningioma, craniotomy performed",
        is_pre_existing=False,
        is_accident=False,
    )


def main() -> None:
    spec, claim = build_policy(), build_claim()

    print("=" * 74)
    print(f"  {spec.product_name} ({spec.insurer})   UIN {spec.uin}")
    print(f"  Sum insured {spec.sum_insured.value}   "
          f"room cap 1% of SI = INR 5,000/day   co-pay 10%")
    print(f"  Spec completeness: {spec.completeness:.0%} of core fields extracted")
    print("=" * 74)

    print("\nBILL AS PRESENTED")
    print("-" * 74)
    for line in claim.lines:
        flag = "  NON-PAYABLE" if line.is_non_payable else ""
        print(f"  {line.description:<42} {line.amount:>12,.2f}{flag}")
    print(f"  {'GROSS':<42} {claim.gross_amount:>12,.2f}")

    result = adjudicate(spec, claim)

    print("\nADJUDICATION")
    print("-" * 74)
    print(result.explain())

    print("\nWHY, CLAUSE BY CLAUSE")
    print("-" * 74)
    for step in result.steps:
        print(f"  {step.order}. {step.label}  ({step.amount:,.2f})")
        print(f"     rule    {step.rule_id}")
        print(f"     clause  {step.clause_id or 'n/a'}, page {step.page or 'n/a'}")
        print(f"     because {step.explanation}")
        print()

    if result.warnings:
        print("WARNINGS")
        print("-" * 74)
        for warning in result.warnings:
            print(f"  - {warning}")
        print()

    room_excess = next(
        (s.amount for s in result.steps if s.rule_id == "room_rent_cap"), Decimal(0)
    )
    proportionate = next(
        (s.amount for s in result.steps if s.rule_id == "room_rent_proportionate"), Decimal(0)
    )
    print("THE POINT")
    print("-" * 74)
    print(f"  Room upgrade cost the family      {room_excess:>12,.2f}  in room charges")
    print(f"  ...and a further                  {proportionate:>12,.2f}  in proportionate deduction")
    print(f"  Total attributable to the upgrade {room_excess + proportionate:>12,.2f}")
    if room_excess:
        print(f"  The hidden penalty is {proportionate / room_excess:.1f}x the visible one.")
    print()
    print("  No language model computed any of these figures. Every one is a")
    print("  clause reference and an arithmetic operation that can be checked.")


if __name__ == "__main__":
    main()
