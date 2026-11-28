"""A2: the personalised pre-hospitalisation estimate.

The base policy in every hand-computed case: sum insured 5,00,000, room 1% of
sum insured a day (5,000), proportionate deduction with pharmacy, consumables
and implants exempt, no co-pay, no deductible. The procedure costs 1,50,000
at tier 1, split by ``api.estimate.BILL_SHAPE``:

    doctor 39,000  ot 25,500  investigation 16,500  nursing 10,500   (91,500 scalable)
    pharmacy 28,500  implant 21,000  consumables 9,000               (58,500 exempt)
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from bima.personal.estimate import Admission, NeedInput, add_months, estimate
from bima.personal.policy import PersonalPolicy, from_user
from bima.personal.schedule import parse_schedule, to_personal
from bima.schemas.policy_spec import CoPay, Limit, LimitBasis, WaitingPeriod

from .test_claims_engine import make_spec
from .test_personal_policy import PAGE_1, PAGE_2

ONE_PCT = Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal("1"), per="day")
EXEMPT = ["pharmacy", "consumables", "implant"]
WAITS = [WaitingPeriod(kind="initial", months=1, exclusion_code="Excl03"),
         WaitingPeriod(kind="ped", months=36, exclusion_code="Excl01"),
         WaitingPeriod(kind="specific_disease", months=24, applies_to=["cataract"],
                       exclusion_code="Excl02")]


def base_spec(**kw):
    defaults = dict(room_limit=ONE_PCT, exempt_heads=EXEMPT, waiting_periods=WAITS)
    defaults.update(kw)
    return make_spec(**defaults)


def adm(**kw):
    defaults = dict(admission_date=date(2026, 12, 1), procedure_name="Hernia repair",
                    procedure_cost=Decimal("150000"), days=4)
    defaults.update(kw)
    return Admission(**defaults)


def complete(spec=None, **kw) -> PersonalPolicy:
    """Every field that affects an estimate, given by the user."""
    values = dict(
        sum_insured=Decimal("500000"), cumulative_bonus=Decimal("0"),
        deductible=Decimal("0"), co_pay_pct=Decimal("0"),
        continuous_since=date(2020, 1, 1), declared_conditions=[],
        claims_paid_this_year=Decimal("0"))
    values.update(kw)
    return PersonalPolicy(spec=spec or base_spec(),
                          **{k: from_user(v) for k, v in values.items()})


def by_room(result: dict) -> dict:
    return {o["room"]: o for o in result["options"]}


# ------------------------------------------------------------- known answers


def test_at_the_entitlement_the_policy_pays_the_whole_bill():
    """Room 5,000 x 4 = 20,000, plus 1,50,000: bill 1,70,000, nothing cut."""
    o = by_room(estimate(complete(), adm()))["At your entitlement"]
    assert (o["bill"], o["policy_pays"], o["you_pay"]) == (170000.0, 170000.0, 0.0)
    assert o["steps"] == []


def test_one_category_up_costs_the_room_excess_and_the_proportionate_cut():
    """Room 10,000 x 4 = 40,000; bill 1,90,000.
    excess (10,000 - 5,000) x 4 = 20,000; ratio 0.5; 91,500 x 0.5 = 45,750.
    Policy pays 1,24,250; you pay 65,750."""
    o = by_room(estimate(complete(), adm()))["One category up"]
    assert (o["bill"], o["policy_pays"], o["you_pay"]) == (190000.0, 124250.0, 65750.0)
    assert [(s["rule"], s["amount"], s["clause_id"]) for s in o["steps"]] == [
        ("room_rent_cap", 20000.0, "4.1"),
        ("room_rent_proportionate", 45750.0, "4.3")]
    assert o["gate"]["flagged"] is False
    assert o["gate"]["p_lo"] <= 124250.0 <= o["gate"]["p_hi"]


def test_the_schedule_values_drive_the_estimate():
    """Schedule: sum insured 7,50,000, bonus 75,000, co-pay 10%, room 7,500 a
    day. The user says 7,00,000 has already been paid this year.

    Available: 7,50,000 + 75,000 - 7,00,000 = 1,25,000.
    At 7,500 a day: bill 30,000 + 1,50,000 = 1,80,000.
    Wording order (the engine's default since the owner's decision of 28 Nov
    2026): co-pay 10% removes 18,000 -> 1,62,000; the sum insured cap removes
    37,000 -> 1,25,000. Policy pays 1,25,000; you pay 55,000. Nothing is left
    afterwards. (Cap first, the order before 28 Nov, gave 1,12,500.)"""
    pp = to_personal(base_spec(), parse_schedule([PAGE_1, PAGE_2]))
    pp.claims_paid_this_year = from_user(Decimal("700000"))
    result = estimate(pp, adm(for_declared_condition=False, member_age=41))
    assert result["eligible_room_per_day"] == 7500.0
    o = by_room(result)["At your entitlement"]
    assert (o["bill"], o["policy_pays"], o["you_pay"]) == (180000.0, 125000.0, 55000.0)
    assert [(s["rule"], s["amount"]) for s in o["steps"]] == [
        ("co_pay", 18000.0), ("sum_insured_cap", 37000.0)]
    # the deductions cite the schedule, not the wording
    assert o["steps"][0]["clause_id"] == "Schedule"
    assert result["sum_insured"] == {
        "sum_insured": 750000.0, "bonus": 75000.0,
        "already_paid_this_year": 700000.0, "available_before": 125000.0,
        "available_after": 0.0, "at_room": "At your entitlement"}
    assert result["assumptions"] == []
    assert result["still_to_ask"] == []


def test_the_hospitals_written_estimate_replaces_the_schedule_rate():
    """Confirmed lines 80,000 + 30,000 + 400 of gloves (non-payable under the
    IRDAI list). Room at 5,000 x 2. Bill 1,20,400; policy pays 1,20,000."""
    lines = ({"description": "Surgeon fee", "head": "doctor", "amount": 80000},
             {"description": "Medicines", "head": "pharmacy", "amount": 30000},
             {"description": "Gloves", "head": "consumables", "amount": 400},
             {"description": "Room rent 2 days", "head": "room", "amount": 99999})
    result = estimate(complete(), adm(lines=lines, procedure_cost=None, days=2))
    o = by_room(result)["At your entitlement"]
    assert (o["bill"], o["policy_pays"], o["you_pay"]) == (120400.0, 120000.0, 400.0)
    assert "hospital's written estimate" in result["admission"]["bill_source"]


def test_the_users_own_room_rates_are_priced_as_given():
    result = estimate(complete(), adm(room_rates=(("Twin sharing", Decimal("4000")),
                                                  ("Single AC", Decimal("9000")))))
    rooms = by_room(result)
    assert set(rooms) == {"Twin sharing", "Single AC"}
    assert rooms["Twin sharing"]["within_entitlement"] is True
    assert rooms["Single AC"]["within_entitlement"] is False
    assert rooms["Single AC"]["multiple_of_entitlement"] == 1.8


# ------------------------------------------------------------ dated flags


def test_a_ped_admission_inside_the_waiting_period_is_flagged_with_the_date():
    """Cover from 14 March 2024, 36 months: served on 14 March 2027."""
    pp = complete(continuous_since=date(2024, 3, 14),
                  declared_conditions=["Hypertension"])
    result = estimate(pp, adm(admission_date=date(2026, 12, 1),
                              for_declared_condition=True))
    [flag] = [f for f in result["flags"] if f["severity"] == "stop"]
    assert flag["date"] == "2027-03-14"
    assert flag["title"] == ("Waiting period for a pre-existing condition "
                             "ends on 14 March 2027")
    assert flag["clause_id"] == "Excl01"
    assert all(o["repudiated"] and o["policy_pays"] == 0 for o in result["options"])


def test_the_flag_date_is_the_first_day_the_engine_pays():
    """The flag and the engine must not disagree by a day."""
    pp = complete(continuous_since=date(2024, 3, 14))
    day_before = estimate(pp, adm(admission_date=date(2027, 3, 13),
                                  for_declared_condition=True))
    on_the_day = estimate(pp, adm(admission_date=date(2027, 3, 14),
                                  for_declared_condition=True))
    assert all(o["repudiated"] for o in day_before["options"])
    assert not any(o["repudiated"] for o in on_the_day["options"])
    # Two waits apply to this admission (30-day and pre-existing); both served.
    assert [(f["severity"], f["clause_id"], f["date"]) for f in on_the_day["flags"]] == [
        ("info", "Excl03", "2024-04-14"), ("info", "Excl01", "2027-03-14")]


def test_add_months_matches_the_engines_month_count_at_month_ends():
    """31 January + 1 month: the engine first counts one full month on 1 March."""
    assert add_months(date(2025, 1, 31), 1) == date(2025, 3, 1)
    assert add_months(date(2024, 3, 14), 36) == date(2027, 3, 14)
    assert add_months(date(2026, 12, 1), -12) == date(2025, 12, 1)


def test_a_specific_disease_wait_is_flagged_by_the_procedure_name():
    pp = complete(continuous_since=date(2025, 6, 1))
    result = estimate(pp, adm(procedure_name="Cataract surgery, one eye",
                              admission_date=date(2026, 12, 1)))
    [flag] = [f for f in result["flags"] if f["severity"] == "stop"]
    assert flag["date"] == "2027-06-01" and flag["clause_id"] == "Excl02"


def test_admission_before_the_policy_started_is_refused():
    with pytest.raises(NeedInput, match="before the policy started"):
        estimate(complete(continuous_since=date(2027, 1, 1)), adm())


# --------------------------------------------- ask, do not assume: both ways


def test_a_skipped_field_shows_the_assumption_and_the_estimate_both_ways():
    """Claims paid this year was skipped. Assumed nil: you pay 0. If 2,50,000
    had been paid, 2,50,000 would remain against a 1,70,000 bill: still 0.
    The room limit, by contrast, is in the wording, so it is not asked."""
    pp = complete()
    pp.claims_paid_this_year = from_user(None)
    result = estimate(pp, adm())
    [row] = result["assumptions"]
    assert row["field"] == "claims_paid_this_year"
    assert row["assumed"] == "no claims paid yet this policy year"
    assert row["alternative_is_illustration"] is True
    assert (row["you_pay_assumed"], row["you_pay_alternative"], row["moves_by"]) == (
        0.0, 0.0, 0.0)
    assert result["still_to_ask"] == [
        {"field": "claims_paid_this_year",
         "question": "How much has the insurer already paid on this policy this year?"}]


def test_the_effect_of_a_skipped_field_is_computed_not_described():
    """Bill 3,70,000 (3,50,000 procedure + 20,000 room). With nothing paid the
    policy pays it all. With 2,50,000 paid, 2,50,000 remains: you pay 1,20,000."""
    pp = complete()
    pp.claims_paid_this_year = from_user(None)
    result = estimate(pp, adm(procedure_cost=Decimal("350000")))
    [row] = result["assumptions"]
    assert (row["you_pay_assumed"], row["you_pay_alternative"], row["moves_by"]) == (
        0.0, 120000.0, 120000.0)


def test_an_unknown_cover_start_is_shown_both_ways():
    """Assumed served: paid. If cover started 12 months ago, a pre-existing
    admission is inside the 36-month wait: the whole 1,70,000 is yours."""
    pp = complete(declared_conditions=["Diabetes"])
    pp.continuous_since = from_user(None)
    result = estimate(pp, adm(for_declared_condition=True))
    rows = {r["field"]: r for r in result["assumptions"]}
    assert set(rows) == {"continuous_since"}
    assert rows["continuous_since"]["moves_by"] == 170000.0
    assert any(f["severity"] == "warn" and "36-month" in f["title"]
               for f in result["flags"])


def test_whether_the_admission_is_for_a_declared_condition_is_asked():
    pp = complete(continuous_since=date(2025, 6, 1), declared_conditions=["Asthma"])
    result = estimate(pp, adm())                 # the user has not said
    [row] = result["assumptions"]
    assert row["field"] == "for_declared_condition"
    assert row["moves_by"] == 170000.0


def test_nothing_declared_means_the_question_is_not_asked():
    result = estimate(complete(declared_conditions=[]), adm())
    assert result["assumptions"] == []


def test_a_library_policy_with_an_assumed_sum_insured_says_so():
    """The parsed library carries Rs 5,00,000 at confidence 0."""
    from bima.personal.policy import load_spec
    spec = load_spec("73ff738922e11968")
    result = estimate(PersonalPolicy(spec=spec), adm())
    fields = [r["field"] for r in result["assumptions"]]
    assert fields[0] == "sum_insured"
    assert "room_limit_per_day" in fields, "this wording states no room cap"
    assert {q["field"] for q in result["still_to_ask"]} == set(fields)


def test_the_wordings_bonus_rate_is_not_credited_as_a_bonus_you_have():
    """A wording says "10% of sum insured per claim-free year". That is a
    rate. With 5,00,000 already paid on a 5,00,000 policy nothing is left,
    whatever the rate; only a bonus printed on the schedule adds cover.

    Since Track B's parser split (1e122f9) the wording's rate lives in
    ``cumulative_bonus_rate_pct`` and ``cumulative_bonus_pct`` means bonus
    earned, so the rate is set there; before, the test put it in
    ``cumulative_bonus_pct``, which is what parsed specs then held."""
    from bima.schemas.build import sourced
    spec = base_spec()
    spec.cumulative_bonus_rate_pct = sourced(Decimal("10"), doc_id="t", page=3,
                                             quote="10% per claim-free year")
    pp = complete(spec, claims_paid_this_year=Decimal("500000"))
    pp.cumulative_bonus = from_user(None)
    result = estimate(pp, adm())
    assert all(o["policy_pays"] == 0 for o in result["options"])
    assert result["sum_insured"]["bonus"] == 0.0
    assert [r["field"] for r in result["assumptions"]] == ["cumulative_bonus"]

    pp.cumulative_bonus = from_user(Decimal("50000"))
    earned = estimate(pp, adm())
    assert earned["sum_insured"]["available_before"] == 50000.0


def test_nil_on_the_schedule_does_not_cancel_the_wordings_own_co_pay():
    """The wording: 20% above age 60. The schedule: "Co-payment: Nil" (no
    voluntary co-pay chosen). A 67-year-old still pays 20% of 1,70,000."""
    spec = base_spec(co_pay=CoPay(percent=Decimal("20"), applies_when="age_above_60",
                                  age_threshold=60))
    result = estimate(complete(spec, co_pay_pct=Decimal("0")), adm(member_age=67))
    at = by_room(result)["At your entitlement"]
    assert at["you_pay"] == 34000.0
    assert result["assumptions"] == []


def test_a_schedule_co_pay_on_top_of_the_wordings_is_flagged():
    spec = base_spec(co_pay=CoPay(percent=Decimal("20"), applies_when="age_above_60",
                                  age_threshold=60))
    result = estimate(complete(spec, co_pay_pct=Decimal("10")), adm(member_age=67))
    assert by_room(result)["At your entitlement"]["you_pay"] == 17000.0
    [flag] = [f for f in result["flags"] if "Two co-pays" in f["title"]]
    assert "applies your schedule's only" in flag["detail"]


def test_a_specified_disease_wait_with_no_list_is_flagged_not_applied():
    """Most parsed wordings carry the 24-month clause without its list."""
    spec = base_spec(waiting_periods=[WaitingPeriod(
        kind="specific_disease", months=24, exclusion_code="Excl02")])
    result = estimate(complete(spec, continuous_since=date(2025, 3, 15)), adm())
    [flag] = result["flags"]
    assert flag["severity"] == "warn" and flag["date"] == "2027-03-15"
    assert "does NOT apply it" in flag["detail"]
    assert not any(o["repudiated"] for o in result["options"])
    served = estimate(complete(spec, continuous_since=date(2020, 1, 1)), adm())
    assert served["flags"] == []


def test_a_listed_waiting_exclusion_with_no_months_is_flagged():
    """The wording lists Excl01 but no pre-existing waiting period was read."""
    from .test_engine_exclusions import with_exclusions
    spec = with_exclusions(base_spec(waiting_periods=[]), ["Excl01", "Excl03"])
    result = estimate(complete(spec, declared_conditions=["Asthma"]),
                      adm(for_declared_condition=True))
    titles = [f["title"] for f in result["flags"]]
    assert titles == ["A waiting period for pre-existing diseases was not read",
                      "A waiting period for the first 30 days was not read"]


def test_amounts_in_sentences_use_indian_grouping():
    from bima.personal.estimate import inr
    assert inr(Decimal("750000")) == "7,50,000"
    assert inr(Decimal("12500000")) == "1,25,00,000"
    assert inr(Decimal("999")) == "999"


def test_an_age_based_co_pay_asks_for_the_age():
    spec = base_spec(co_pay=CoPay(percent=Decimal("20"), applies_when="age_above_60",
                                  age_threshold=60))
    pp = complete(spec)
    pp.co_pay_pct = from_user(None)          # the wording's own co-pay stands
    result = estimate(pp, adm())
    [row] = result["assumptions"]
    assert row["field"] == "member_age"
    # 20% of 1,70,000
    assert row["moves_by"] == 34000.0
    assert estimate(pp, adm(member_age=45))["assumptions"] == []


# ------------------------------ personal differs from generic iff a field does


def _money(result: dict) -> list[tuple]:
    return [(o["room"], o["bill"], o["policy_pays"], o["you_pay"])
            for o in result["options"]]


def test_with_no_personal_field_the_estimate_is_the_generic_one():
    """Giving the values the generic estimate already uses changes nothing."""
    spec = base_spec()
    generic = estimate(PersonalPolicy(spec=spec), adm())
    same = PersonalPolicy(
        spec=spec, sum_insured=from_user(Decimal("500000")),
        cumulative_bonus=from_user(Decimal("0")),
        claims_paid_this_year=from_user(Decimal("0")),
        declared_conditions=from_user([]))
    assert _money(estimate(same, adm())) == _money(generic)


PERSONAL_CHANGES = [
    ("sum_insured", Decimal("150000")),          # cap binds on a 1,70,000 bill
    ("cumulative_bonus", Decimal("250000")),     # with 4,00,000 already paid
    ("deductible", Decimal("25000")),
    ("co_pay_pct", Decimal("10")),
    ("room_limit_per_day", Decimal("3000")),
    ("claims_paid_this_year", Decimal("450000")),
    ("continuous_since", date(2026, 11, 20)),    # inside the 30-day wait
]


@pytest.mark.parametrize("name,value", PERSONAL_CHANGES, ids=[c[0] for c in PERSONAL_CHANGES])
def test_each_personal_field_changes_the_estimate_when_it_differs(name, value):
    spec = base_spec()
    base_kw = {"claims_paid_this_year": Decimal("400000")} if name == "cumulative_bonus" else {}
    before = estimate(complete(spec, **base_kw), adm())
    after = estimate(complete(spec, **{**base_kw, name: value}), adm())
    assert _money(after) != _money(before), name


def test_fields_that_cannot_affect_money_do_not():
    spec = base_spec()
    before = estimate(complete(spec), adm())
    pp = complete(spec)
    pp.policy_number = from_user("P/1/2/3")
    pp.room_category = from_user("Single Private Room")
    pp.policy_end = from_user(date(2027, 3, 14))
    pp.maternity_benefit = from_user(False)
    assert _money(estimate(pp, adm())) == _money(before)


# ---------------------------------------------------------------- metamorphic

SPECS = [
    base_spec(),
    base_spec(co_pay=CoPay(percent=Decimal("15"))),
    base_spec(deductible=Decimal("20000")),
    base_spec(sum_insured=Decimal("200000")),
    base_spec(proportionate=False),
    base_spec(exempt_heads=None),
]
COSTS = [Decimal("60000"), Decimal("150000"), Decimal("420000")]


@pytest.mark.parametrize("spec_i", range(len(SPECS)))
@pytest.mark.parametrize("cost", COSTS)
def test_a_cheaper_room_never_raises_your_share(spec_i, cost):
    result = estimate(complete(SPECS[spec_i], sum_insured=SPECS[spec_i].sum_insured.value.amount),
                      adm(procedure_cost=cost))
    shares = [o["you_pay"] for o in sorted(result["options"],
                                           key=lambda o: o["room_rate_per_day"])]
    assert shares == sorted(shares), shares


@pytest.mark.parametrize("spec_i", range(len(SPECS)))
@pytest.mark.parametrize("cost", COSTS)
def test_more_remaining_sum_insured_never_raises_your_share(spec_i, cost):
    si = SPECS[spec_i].sum_insured.value.amount
    shares = []
    for paid in (si, si * 3 / 4, si / 2, si / 4, Decimal(0)):   # remaining rises
        result = estimate(complete(SPECS[spec_i], sum_insured=si,
                                   claims_paid_this_year=paid),
                          adm(procedure_cost=cost))
        shares.append([o["you_pay"] for o in result["options"]])
    for less, more in zip(shares, shares[1:], strict=False):
        assert all(m <= lo for lo, m in zip(less, more, strict=True)), (less, more)


@pytest.mark.parametrize("spec_i", range(len(SPECS)))
@pytest.mark.parametrize("ped,name", [(True, "Hernia repair"),
                                      (False, "Cataract surgery")])
def test_admission_after_a_waiting_period_ends_never_lowers_the_payout(
        spec_i, ped, name):
    """Same admission, one day before and on the day the wait is served."""
    pp = complete(SPECS[spec_i], sum_insured=SPECS[spec_i].sum_insured.value.amount,
                  continuous_since=date(2024, 3, 14),
                  declared_conditions=["Hypertension"])
    months = 36 if ped else 24
    end = add_months(date(2024, 3, 14), months)
    pays = []
    for day in (end.replace(day=end.day - 1), end, add_months(end, 6)):
        result = estimate(pp, adm(admission_date=day, procedure_name=name,
                                  for_declared_condition=ped))
        pays.append([o["policy_pays"] for o in result["options"]])
    assert all(p == 0 for p in pays[0])
    assert all(b >= a for a, b in zip(pays[0], pays[1], strict=True))
    assert all(p > 0 for p in pays[1])
    assert pays[2] == pays[1]


def test_the_engine_answer_is_always_inside_the_gate_interval():
    for spec in SPECS:
        result = estimate(complete(spec, sum_insured=spec.sum_insured.value.amount),
                          adm())
        for o in result["options"]:
            assert o["gate"]["flagged"] is False, (o["room"], o["gate"])
