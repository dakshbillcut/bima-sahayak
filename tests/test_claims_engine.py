"""Unit tests for the deterministic claims engine.

These encode real Indian health-claim arithmetic. The engine is the control
arm of experiment A1, so a bug here does not just break a feature, it
invalidates the headline result. Worked examples are stated in the docstrings
so a reviewer can check the arithmetic without running anything.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from bima.engine.claims import adjudicate, r2
from bima.engine.disease_synonyms import matching
from bima.schemas.build import absent, sourced
from bima.schemas.claim import ChargeHead, ClaimInput, ClaimLine, Outcome
from bima.schemas.policy_spec import (
    ClaimsProcedure,
    CoPay,
    Limit,
    LimitBasis,
    Money,
    PolicySpec,
    RoomRentRule,
    SubLimit,
    WaitingPeriod,
)

# ---------------------------------------------------------------- fixtures


def make_spec(
    *,
    sum_insured: Decimal | None = Decimal("500000"),
    room_limit: Limit | None = None,
    icu_limit: Limit | None = None,
    proportionate: bool | None = True,
    exempt_heads: list[str] | None = None,
    co_pay: CoPay | None = None,
    deductible: Decimal | None = None,
    waiting_periods: list[WaitingPeriod] | None = None,
    sub_limits: list[SubLimit] | None = None,
    cumulative_bonus: Decimal | None = None,
) -> PolicySpec:
    return PolicySpec(
        insurer="Test General Insurance",
        product_name="Test Health Plan",
        uin="TESTHLIP00000V000000",
        doc_id="test0000",
        sum_insured=(
            sourced(Money(amount=sum_insured), page=2, clause_id="CIS.1")
            if sum_insured is not None else absent()
        ),
        cumulative_bonus_pct=(
            sourced(cumulative_bonus, page=3, clause_id="3.2")
            if cumulative_bonus is not None else absent()
        ),
        restoration_available=absent(),
        deductible=(
            sourced(Money(amount=deductible), page=2, clause_id="CIS.4")
            if deductible is not None else absent()
        ),
        co_pay=sourced(co_pay, page=2, clause_id="CIS.5") if co_pay else absent(),
        room_rent=RoomRentRule(
            normal_room=(
                sourced(room_limit, page=4, clause_id="4.1")
                if room_limit else absent()
            ),
            icu=sourced(icu_limit, page=4, clause_id="4.2") if icu_limit else absent(),
            room_category=absent(),
            proportionate_deduction_applies=(
                sourced(proportionate, page=4, clause_id="4.3")
                if proportionate is not None else absent()
            ),
            proportionate_deduction_excluded_heads=(
                sourced(exempt_heads, page=4, clause_id="4.3")
                if exempt_heads is not None else absent()
            ),
        ),
        sub_limits=sourced(sub_limits or [], page=5, clause_id="5"),
        pre_hospitalisation_days=sourced(30, page=2),
        post_hospitalisation_days=sourced(60, page=2),
        day_care_covered=sourced(True, page=2),
        ayush_covered=absent(),
        domiciliary_covered=absent(),
        waiting_periods=sourced(waiting_periods or [], page=6, clause_id="6"),
        exclusions=sourced([], page=7),
        claims_procedure=ClaimsProcedure(
            cashless_preauth_hours=sourced(48, page=8),
            emergency_intimation_hours=sourced(24, page=8),
            planned_intimation_hours=sourced(48, page=8),
            document_submission_days=sourced(15, page=8),
        ),
    )


def make_claim(lines: list[ClaimLine], **kwargs) -> ClaimInput:
    defaults = dict(
        claim_id="C1",
        policy_inception=date(2020, 1, 1),
        admission_date=date(2024, 6, 1),
        discharge_date=date(2024, 6, 5),
        lines=lines,
    )
    defaults.update(kwargs)
    return ClaimInput(**defaults)


def line(desc: str, head: ChargeHead, amount: str, **kw) -> ClaimLine:
    return ClaimLine(description=desc, head=head, amount=Decimal(amount), **kw)


# ------------------------------------------------------------- basic cases


def test_fully_payable_claim_deducts_nothing():
    spec = make_spec(room_limit=None, proportionate=None)
    claim = make_claim([
        line("Room", ChargeHead.ROOM, "20000"),
        line("Surgeon", ChargeHead.DOCTOR, "30000"),
    ])
    result = adjudicate(spec, claim)

    assert result.outcome is Outcome.PAYABLE
    assert result.payable_amount == Decimal("50000.00")
    assert result.steps == []


def test_non_payable_items_are_removed_first():
    """Gloves and administrative charges are on the IRDAI non-payable list."""
    spec = make_spec(proportionate=None)
    claim = make_claim([
        line("Room", ChargeHead.ROOM, "20000"),
        line("Gloves", ChargeHead.CONSUMABLES, "1500",
             is_non_payable=True, non_payable_reason="IRDAI non-payable list"),
        line("Admission charges", ChargeHead.OTHER, "500",
             is_non_payable=True, non_payable_reason="IRDAI non-payable list"),
    ])
    result = adjudicate(spec, claim)

    assert result.payable_amount == Decimal("20000.00")
    assert result.steps[0].rule_id == "non_payable_items"
    assert result.steps[0].amount == Decimal("2000.00")


def test_non_payable_step_cites_the_regulator_not_a_policy_clause():
    """These items are disallowed on IRDAI's authority, not the wording's.

    Without this the non-payable line is the one step in an otherwise fully
    traceable trail that cites nothing, and a claimant asking "why?" gets no
    answer for it.
    """
    spec = make_spec(proportionate=None)
    claim = make_claim([
        line("Room", ChargeHead.ROOM, "20000"),
        line("Gloves", ChargeHead.CONSUMABLES, "1500",
             is_non_payable=True, non_payable_reason="IRDAI Annexure I List I: not payable"),
    ])
    step = adjudicate(spec, claim).steps[0]

    # The 2020 list, marked as superseded (owner decision L8(d), 26 Nov 2026;
    # docs/REGULATORY_FINDINGS.md): the 2024 Master Circular on Health
    # Insurance Business carries no list of its own.
    assert step.clause_id == "IRDAI/HLT/REG/CIR/193/07/2020 Annexure I (2020; superseded 2024, no list in the 2024 circular)"
    # The itemisation matters: a lump-sum deduction is not auditable.
    assert "Gloves" in step.explanation and "1,500" in step.explanation


# --------------------------------------------- room rent and proportionate


def test_room_rent_excess_alone_when_proportionate_not_applicable():
    """Charged 8,000/day against a 5,000/day cap for 4 days = 12,000 excess.

    With proportionate deduction switched off, associated charges survive
    intact.
    """
    spec = make_spec(
        room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("5000"), per="day"),
        proportionate=False,
    )
    claim = make_claim(
        [line("Room 4 days", ChargeHead.ROOM, "32000"),
         line("Surgeon", ChargeHead.DOCTOR, "50000")],
        room_rate_charged=Decimal("8000"),
    )
    result = adjudicate(spec, claim)

    assert result.steps[0].rule_id == "room_rent_cap"
    assert result.steps[0].amount == Decimal("12000.00")
    assert result.payable_amount == Decimal("70000.00")
    assert all(s.rule_id != "room_rent_proportionate" for s in result.steps)


def test_proportionate_deduction_scales_associated_heads():
    """The worked example.

    Room cap 5,000/day, charged 8,000/day, 4 days.
      room excess          = (8000-5000) * 4            = 12,000
      ratio                = 5000/8000                  = 0.625
      scalable heads       = doctor 50,000 + investigation 20,000 = 70,000
      proportionate cut    = 70,000 * (1 - 0.625)       = 26,250
      pharmacy 10,000 exempt, so untouched
      gross 112,000 - 12,000 - 26,250                   = 73,750
    """
    spec = make_spec(
        room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("5000"), per="day"),
        proportionate=True,
        exempt_heads=["pharmacy", "consumables", "implant"],
    )
    claim = make_claim(
        [
            line("Room 4 days", ChargeHead.ROOM, "32000"),
            line("Surgeon", ChargeHead.DOCTOR, "50000"),
            line("Scans", ChargeHead.INVESTIGATION, "20000"),
            line("Medicines", ChargeHead.PHARMACY, "10000"),
        ],
        room_rate_charged=Decimal("8000"),
    )
    result = adjudicate(spec, claim)

    by_rule = {s.rule_id: s.amount for s in result.steps}
    assert by_rule["room_rent_cap"] == Decimal("12000.00")
    assert by_rule["room_rent_proportionate"] == Decimal("26250.00")
    assert result.payable_amount == Decimal("73750.00")


def test_proportionate_deduction_never_double_counts_the_room():
    """Room and ICU are capped at step 3; scaling them again would double-count."""
    spec = make_spec(
        room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("5000"), per="day"),
        proportionate=True,
        exempt_heads=[],
    )
    claim = make_claim(
        [line("Room 4 days", ChargeHead.ROOM, "32000")],
        room_rate_charged=Decimal("8000"),
    )
    result = adjudicate(spec, claim)

    assert result.payable_amount == Decimal("20000.00")  # 4 days at the 5,000 cap
    assert all(s.rule_id != "room_rent_proportionate" for s in result.steps)


def test_missing_exempt_head_list_warns_and_uses_the_common_default():
    """When the wording is silent, the engine must say so rather than guess quietly.

    This is exactly the disputed point in many ombudsman awards, so a silent
    default would hide the uncertainty the project exists to surface.
    """
    spec = make_spec(
        room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("5000"), per="day"),
        proportionate=True,
        exempt_heads=None,
    )
    claim = make_claim(
        [line("Room 4 days", ChargeHead.ROOM, "32000"),
         line("Surgeon", ChargeHead.DOCTOR, "50000"),
         line("Medicines", ChargeHead.PHARMACY, "10000")],
        room_rate_charged=Decimal("8000"),
    )
    result = adjudicate(spec, claim)

    assert any("exempt from proportionate" in w for w in result.warnings)
    # pharmacy exempt by default, so only the 50,000 doctor line scales
    assert r2(Decimal("50000") * Decimal("0.375")) == Decimal("18750.00")
    by_rule = {s.rule_id: s.amount for s in result.steps}
    assert by_rule["room_rent_proportionate"] == Decimal("18750.00")


def test_room_limit_as_percent_of_sum_insured():
    """1% of a 500,000 sum insured = 5,000/day."""
    spec = make_spec(
        sum_insured=Decimal("500000"),
        room_limit=Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal("1"), per="day"),
        proportionate=False,
    )
    claim = make_claim(
        [line("Room 4 days", ChargeHead.ROOM, "32000")],
        room_rate_charged=Decimal("8000"),
    )
    result = adjudicate(spec, claim)
    assert result.payable_amount == Decimal("20000.00")


def test_icu_limit_is_used_when_the_stay_includes_icu():
    spec = make_spec(
        room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("5000"), per="day"),
        icu_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("10000"), per="day"),
        proportionate=False,
    )
    claim = make_claim(
        [line("ICU 4 days", ChargeHead.ICU, "48000")],
        room_rate_charged=Decimal("12000"),
        icu_days=4,
    )
    result = adjudicate(spec, claim)
    # 12,000 charged against a 10,000 ICU cap, 4 days = 8,000 excess
    assert result.steps[0].amount == Decimal("8000.00")


# ------------------------------------------------------- caps and loadings


def test_sum_insured_cap_accounts_for_prior_utilisation():
    spec = make_spec(sum_insured=Decimal("300000"), proportionate=None)
    claim = make_claim(
        [line("Surgery", ChargeHead.PROCEDURE, "250000")],
        sum_insured_already_used=Decimal("100000"),
    )
    result = adjudicate(spec, claim)
    assert result.payable_amount == Decimal("200000.00")
    assert any(s.rule_id == "sum_insured_cap" for s in result.steps)


def test_cumulative_bonus_raises_the_available_cap():
    spec = make_spec(
        sum_insured=Decimal("300000"),
        cumulative_bonus=Decimal("50"),
        proportionate=None,
    )
    claim = make_claim([line("Surgery", ChargeHead.PROCEDURE, "500000")])
    result = adjudicate(spec, claim)
    assert result.payable_amount == Decimal("450000.00")  # 300,000 x 1.5


def test_deductible_then_copay_in_that_order():
    """Order matters: 100,000 - 10,000 deductible = 90,000, then 20% co-pay
    leaves 72,000. Applying co-pay first would give 71,000, a 1,000 difference
    on a single claim."""
    spec = make_spec(
        deductible=Decimal("10000"),
        co_pay=CoPay(percent=Decimal("20")),
        proportionate=None,
    )
    claim = make_claim([line("Surgery", ChargeHead.PROCEDURE, "100000")])
    result = adjudicate(spec, claim)

    order = [s.rule_id for s in result.steps]
    assert order.index("deductible") < order.index("co_pay")
    assert result.payable_amount == Decimal("72000.00")


def test_age_conditional_copay_does_not_fire_below_threshold():
    spec = make_spec(
        co_pay=CoPay(percent=Decimal("20"), applies_when="age_above_60", age_threshold=60),
        proportionate=None,
    )
    claim = make_claim([line("Surgery", ChargeHead.PROCEDURE, "100000")], insured_age=45)
    assert adjudicate(spec, claim).payable_amount == Decimal("100000.00")

    older = make_claim([line("Surgery", ChargeHead.PROCEDURE, "100000")], insured_age=70)
    assert adjudicate(spec, older).payable_amount == Decimal("80000.00")


def test_sub_limit_caps_a_named_procedure():
    spec = make_spec(
        proportionate=None,
        sub_limits=[SubLimit(
            name="Cataract",
            limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("40000"), per="event"),
        )],
    )
    claim = make_claim(
        [line("Cataract surgery", ChargeHead.PROCEDURE, "75000")],
        diagnosis="Cataract right eye",
    )
    result = adjudicate(spec, claim)
    assert result.payable_amount == Decimal("40000.00")


# ------------------------------------------------------------ admissibility


def test_initial_waiting_period_repudiates_but_accident_survives_it():
    spec = make_spec(
        waiting_periods=[WaitingPeriod(kind="initial", months=1, exclusion_code="Excl03")],
        proportionate=None,
    )
    lines = [line("Treatment", ChargeHead.PROCEDURE, "50000")]

    early = make_claim(lines, policy_inception=date(2024, 6, 1),
                       admission_date=date(2024, 6, 15), discharge_date=date(2024, 6, 18))
    result = adjudicate(spec, early)
    assert result.outcome is Outcome.REPUDIATED
    assert result.payable_amount == Decimal("0")
    assert "Excl03" in result.repudiation_grounds[0]

    accident = make_claim(lines, policy_inception=date(2024, 6, 1),
                          admission_date=date(2024, 6, 15), discharge_date=date(2024, 6, 18),
                          is_accident=True)
    assert adjudicate(spec, accident).outcome is not Outcome.REPUDIATED


def test_ped_waiting_period_only_bites_for_pre_existing_conditions():
    spec = make_spec(
        waiting_periods=[WaitingPeriod(kind="ped", months=36, exclusion_code="Excl01")],
        proportionate=None,
    )
    lines = [line("Treatment", ChargeHead.PROCEDURE, "50000")]
    kw = dict(policy_inception=date(2023, 1, 1), admission_date=date(2024, 6, 1),
              discharge_date=date(2024, 6, 4))

    assert adjudicate(spec, make_claim(lines, is_pre_existing=True, **kw)).outcome is Outcome.REPUDIATED
    assert adjudicate(spec, make_claim(lines, is_pre_existing=False, **kw)).outcome is Outcome.PAYABLE


def test_specific_disease_waiting_period_matches_on_diagnosis():
    spec = make_spec(
        waiting_periods=[WaitingPeriod(
            kind="specific_disease", months=24,
            applies_to=["Cataract", "Hernia"], exclusion_code="Excl02")],
        proportionate=None,
    )
    lines = [line("Treatment", ChargeHead.PROCEDURE, "50000")]
    kw = dict(policy_inception=date(2023, 6, 1), admission_date=date(2024, 6, 1),
              discharge_date=date(2024, 6, 4))

    barred = make_claim(lines, diagnosis="Cataract left eye", **kw)
    assert adjudicate(spec, barred).outcome is Outcome.REPUDIATED

    unbarred = make_claim(lines, diagnosis="Appendicitis", **kw)
    assert adjudicate(spec, unbarred).outcome is Outcome.PAYABLE


def test_specific_disease_list_matches_by_cited_disease_group():
    """Owner decision 28 Nov 2026: gallstones fall under a listed 'calculus'
    (ICD-10 K80 Cholelithiasis), as the C3 adjudicators read B3-...-00093."""
    spec = make_spec(
        waiting_periods=[WaitingPeriod(
            kind="specific_disease", months=24,
            applies_to=["cataract", "hernia", "calculus"], exclusion_code="Excl02")],
        proportionate=None,
    )
    lines = [line("Laparoscopic cholecystectomy", ChargeHead.PROCEDURE, "90000")]
    kw = dict(policy_inception=date(2024, 1, 1), admission_date=date(2024, 9, 1),
              discharge_date=date(2024, 9, 3))
    claim = make_claim(lines, diagnosis="Cholelithiasis", **kw)
    result = adjudicate(spec, claim)
    assert result.outcome is Outcome.REPUDIATED
    assert "Excl02" in result.repudiation_grounds[0]
    assert "K80 Cholelithiasis (ICD-10 WHO 2019)" in result.repudiation_grounds[0]
    # The literal keyword still matches, and its ground text is unchanged.
    literal = adjudicate(spec, make_claim(lines, diagnosis="Renal calculus", **kw))
    assert literal.repudiation_grounds[0] == ("Excl02: 'Renal calculus' is within the "
                                              "24-month specified-disease waiting period")
    # The superseded reading, kept only to reproduce earlier results.
    with matching(waiting_period=False, sub_limit=False):
        assert adjudicate(spec, claim).outcome is Outcome.PAYABLE


def test_sub_limit_matches_by_cited_disease_group():
    spec = make_spec(
        proportionate=None,
        sub_limits=[SubLimit(
            name="calculus",
            limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("50000"), per="hospitalisation"),
        )],
    )
    claim = make_claim([line("Laparoscopic cholecystectomy", ChargeHead.PROCEDURE, "90000")],
                       diagnosis="Cholelithiasis")
    result = adjudicate(spec, claim)
    assert result.payable_amount == Decimal("50000.00")
    step = next(s for s in result.steps if s.rule_id.startswith("sub_limit:"))
    assert "K80 Cholelithiasis" in step.explanation
    with matching(waiting_period=True, sub_limit=False):
        assert adjudicate(spec, claim).payable_amount == Decimal("90000.00")


@pytest.mark.parametrize(
    "inception,admission,expected",
    [
        (date(2020, 1, 1), date(2023, 1, 1), 36),
        (date(2020, 1, 15), date(2023, 1, 14), 35),   # a day short of the anniversary
        (date(2020, 1, 15), date(2023, 1, 15), 36),
        (date(2020, 12, 31), date(2021, 1, 1), 0),
    ],
)
def test_months_since_inception_is_exact_at_the_boundary(inception, admission, expected):
    """Off-by-one here silently repudiates a valid claim, or pays a barred one."""
    claim = make_claim(
        [line("x", ChargeHead.OTHER, "1")],
        policy_inception=inception, admission_date=admission,
        discharge_date=admission,
    )
    assert claim.months_since_inception == expected


def test_length_of_stay_counts_same_day_discharge_as_one_day():
    claim = make_claim([line("x", ChargeHead.OTHER, "1")],
                       admission_date=date(2024, 6, 1), discharge_date=date(2024, 6, 1))
    assert claim.length_of_stay_days == 1


# ----------------------------------------------------------- the audit trail


def test_every_deduction_is_traceable_to_a_clause_and_page():
    """The whole point of the deterministic arm: not a number, but a reason."""
    spec = make_spec(
        room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("5000"), per="day"),
        proportionate=True,
        exempt_heads=["pharmacy"],
        co_pay=CoPay(percent=Decimal("10")),
    )
    claim = make_claim(
        [line("Room", ChargeHead.ROOM, "32000"),
         line("Surgeon", ChargeHead.DOCTOR, "50000")],
        room_rate_charged=Decimal("8000"),
    )
    result = adjudicate(spec, claim)

    traced = [s for s in result.steps if s.clause_id and s.page]
    assert len(traced) == len(result.steps), "every step must cite a clause"
    assert result.steps[-1].running_total == result.payable_amount
    assert "Room rent excess" in result.explain()


def test_running_totals_are_internally_consistent():
    spec = make_spec(
        room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("4000"), per="day"),
        proportionate=True,
        exempt_heads=["pharmacy"],
        deductible=Decimal("5000"),
        co_pay=CoPay(percent=Decimal("15")),
    )
    claim = make_claim(
        [line("Room", ChargeHead.ROOM, "40000"),
         line("Surgeon", ChargeHead.DOCTOR, "60000"),
         line("Meds", ChargeHead.PHARMACY, "15000"),
         line("Gloves", ChargeHead.CONSUMABLES, "2000",
              is_non_payable=True, non_payable_reason="IRDAI list")],
        room_rate_charged=Decimal("10000"),
    )
    result = adjudicate(spec, claim)

    total = result.gross_amount
    for step in result.steps:
        total = r2(total - step.amount)
        assert step.running_total == total
    assert total == result.payable_amount
    assert result.total_deducted == result.gross_amount - result.payable_amount


# ------------------------------- an unknown sum insured must not act as zero


def test_pct_of_si_room_limit_is_skipped_when_sum_insured_is_unknown():
    """A missing sum insured must leave a percent-of-SI cap unresolved.

    The bug this pins: ``_eligible_room_rate`` used to substitute Decimal(0)
    for an absent sum insured, so a "1% of SI per day" room limit resolved to
    an entitlement of INR 0. The engine then deducted the entire room charge
    *and*, because the room ratio was 0/charged = 0, scaled every associated
    head to nothing — turning a INR 50,000 claim into INR 0 with no error
    raised. CIS-derived specs have no sum insured 87% of the time, so this hit
    almost every real spec.

    Worked example: room 20,000 + surgeon 30,000 = 50,000 gross. With the cap
    unresolvable nothing is deducted, and the result carries a warning saying
    the figure is an upper bound.
    """
    spec = make_spec(
        sum_insured=None,
        room_limit=Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal("1"), per="day"),
        proportionate=True,
    )
    claim = make_claim(
        [line("Room", ChargeHead.ROOM, "20000"),
         line("Surgeon", ChargeHead.DOCTOR, "30000")],
        room_rate_charged=Decimal("5000"),
    )
    result = adjudicate(spec, claim)

    assert result.payable_amount == Decimal("50000.00")
    assert not any(s.rule_id == "room_rent_cap" for s in result.steps)
    assert not any(s.rule_id == "room_rent_proportionate" for s in result.steps)
    assert any("upper bound" in w for w in result.warnings)


def test_pct_of_si_room_limit_still_applies_once_the_schedule_supplies_si():
    """The same spec, bound to a sum insured, must cap normally.

    5,00,000 x 1% = 5,000/day entitlement against 8,000/day charged over
    4 days: room excess (8,000 - 5,000) x 4 = 12,000. The room ratio is
    5,000/8,000 = 0.625, so the 30,000 surgeon charge is scaled by
    (1 - 0.625) = 11,250. Payable = 62,000 - 12,000 - 11,250 = 38,750.
    """
    spec = make_spec(
        sum_insured=Decimal("500000"),
        room_limit=Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal("1"), per="day"),
        proportionate=True,
        exempt_heads=[],
    )
    claim = make_claim(
        [line("Room", ChargeHead.ROOM, "32000"),
         line("Surgeon", ChargeHead.DOCTOR, "30000")],
        room_rate_charged=Decimal("8000"),
    )
    result = adjudicate(spec, claim)

    assert result.payable_amount == Decimal("38750.00")
    assert not any("upper bound" in w for w in result.warnings)


def test_absolute_room_limit_is_unaffected_by_a_missing_sum_insured():
    """A flat rupee cap needs no sum insured and must still apply.

    4,000/day entitlement, 6,000/day charged, 4 days: excess 8,000.
    Proportionate off, so payable = 24,000 + 30,000 - 8,000 = 46,000.
    """
    spec = make_spec(
        sum_insured=None,
        room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("4000"), per="day"),
        proportionate=False,
    )
    claim = make_claim(
        [line("Room", ChargeHead.ROOM, "24000"),
         line("Surgeon", ChargeHead.DOCTOR, "30000")],
        room_rate_charged=Decimal("6000"),
    )
    result = adjudicate(spec, claim)

    assert result.payable_amount == Decimal("46000.00")
    assert any(s.rule_id == "room_rent_cap" for s in result.steps)
