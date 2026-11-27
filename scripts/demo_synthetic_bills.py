"""Generate synthetic bills and run them through the claims engine.

Two things this validates at once: that the generator produces bills the
engine can consume, and that the engine behaves sensibly across a population
rather than on the single hand-built case in demo_adjudicate.py.
"""
from __future__ import annotations

import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.schemas.build import absent, sourced  # noqa: E402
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
from bima.synth.bills import generate_corpus  # noqa: E402


def spec_for(sum_insured: Decimal, *, exempt: list[str] | None = None) -> PolicySpec:
    doc = "synth"
    return PolicySpec(
        insurer="Synthetic General", product_name="Synthetic Health Plan",
        uin="SYNHLIP24001V012425", doc_id=doc, source_kind="merged",
        sum_insured=sourced(Money(amount=sum_insured), doc_id=doc, page=1,
                            clause_id="SCH.1", quote="Sum Insured"),
        cumulative_bonus_pct=absent(), restoration_available=absent(),
        deductible=absent(),
        co_pay=sourced(CoPay(percent=Decimal("10")), doc_id=doc, page=2,
                       clause_id="CIS.6", quote="10% co-payment"),
        room_rent=RoomRentRule(
            normal_room=sourced(
                Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal("1"), per="day"),
                doc_id=doc, page=3, clause_id="4.1", quote="1% of Sum Insured per day"),
            icu=sourced(
                Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal("2"), per="day"),
                doc_id=doc, page=3, clause_id="4.2", quote="2% of Sum Insured per day"),
            room_category=absent(),
            proportionate_deduction_applies=sourced(
                True, doc_id=doc, page=3, clause_id="4.3",
                quote="associated medical expenses payable proportionately"),
            proportionate_deduction_excluded_heads=(
                sourced(exempt, doc_id=doc, page=3, clause_id="4.3",
                        quote="pharmacy, consumables and implants excluded")
                if exempt is not None else absent()),
        ),
        sub_limits=sourced([], doc_id=doc, page=4, quote="none"),
        pre_hospitalisation_days=sourced(30, doc_id=doc, page=2, quote="30 days"),
        post_hospitalisation_days=sourced(60, doc_id=doc, page=2, quote="60 days"),
        day_care_covered=sourced(True, doc_id=doc, page=2, quote="covered"),
        ayush_covered=absent(), domiciliary_covered=absent(),
        waiting_periods=sourced(
            [WaitingPeriod(kind="initial", months=1, exclusion_code="Excl03"),
             WaitingPeriod(kind="ped", months=36, exclusion_code="Excl01")],
            doc_id=doc, page=5, clause_id="6", quote="waiting periods"),
        exclusions=sourced([], doc_id=doc, page=6, quote="standard"),
        claims_procedure=ClaimsProcedure(
            cashless_preauth_hours=sourced(48, doc_id=doc, page=7, quote="48h"),
            emergency_intimation_hours=sourced(24, doc_id=doc, page=7, quote="24h"),
            planned_intimation_hours=sourced(48, doc_id=doc, page=7, quote="48h"),
            document_submission_days=sourced(15, doc_id=doc, page=7, quote="15d")),
    )


def main() -> None:
    bills = generate_corpus(300, seed=7, version=1)
    print(f"{len(bills)} synthetic bills generated\n")

    outcomes = Counter()
    ratios, breached, matched_np = [], 0, 0
    prop_hits = 0

    for bill in bills:
        spec = spec_for(bill.sum_insured,
                        exempt=["pharmacy", "consumables", "implant"])
        result = adjudicate(spec, bill.claim)
        outcomes[result.outcome.value] += 1
        if bill.gross:
            ratios.append(float(result.payable_amount / bill.gross))
        if bill.breaches_typical_room_cap:
            breached += 1
        if any(s.rule_id == "room_rent_proportionate" for s in result.steps):
            prop_hits += 1
        if any(s.rule_id == "non_payable_items" for s in result.steps):
            matched_np += 1

        # The generator makes the totals reconcile, so a mismatch is a bug.
        assert result.gross_amount == bill.gross, bill.claim.claim_id

    print("outcome distribution")
    for k, n in outcomes.most_common():
        print(f"   {k:<22} {n:4d}  {n / len(bills):5.1%}")

    ratios.sort()
    print("\npayable / gross ratio")
    print(f"   median {ratios[len(ratios) // 2]:.1%}   "
          f"p10 {ratios[len(ratios) // 10]:.1%}   "
          f"p90 {ratios[int(len(ratios) * 0.9)]:.1%}")

    print(f"\n  bills breaching the 1%-of-SI room cap : {breached:4d} "
          f"({breached / len(bills):.0%})")
    print(f"  proportionate deduction actually fired: {prop_hits:4d}")
    print(f"  non-payable items matched from IRDAI  : {matched_np:4d}")

    print("\n" + "=" * 74)
    print("ONE SAMPLE BILL")
    print("=" * 74)
    sample = next(b for b in bills if b.breaches_typical_room_cap)
    print(sample.as_printed_bill())
    result = adjudicate(spec_for(sample.sum_insured,
                                 exempt=["pharmacy", "consumables", "implant"]),
                        sample.claim)
    print(f"\nSum insured: {sample.sum_insured:,.0f}   "
          f"room entitlement {sample.sum_insured / 100:,.0f}/day   "
          f"charged {sample.room_rate:,}/day")
    print()
    print(result.explain())


if __name__ == "__main__":
    main()
