"""A2: reading a schedule, and wrapping a PolicySpec with personal values."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from bima.personal.policy import (
    PersonalPolicy,
    Provided,
    effective_spec,
    from_user,
    load_spec,
    search_library,
)
from bima.personal.schedule import parse_date, parse_schedule, to_personal
from bima.schemas.policy_spec import Limit, LimitBasis

from .test_claims_engine import make_spec

PAGE_1 = """
ACME GENERAL INSURANCE COMPANY LIMITED
POLICY SCHEDULE - HEALTH SHIELD

Policy Number: P/141100/01/2026/004521
Period of Insurance: From 15/03/2026 to 14/03/2027
Date of First Inception: 15/03/2024
Policy Type: Family Floater

Sum Insured (Rs.): 7,50,000
Cumulative Bonus: Rs. 75,000
Deductible: Nil
Co-payment: 10%
Room Rent Limit: Rs. 7,500 per day
Room Category: Single Private Room

Premium (Rs.): 24,310
"""

PAGE_2 = """
DETAILS OF INSURED PERSONS
Sr  Name               Relationship   Date of Birth   Pre-existing
1   Rohan Mehta        Self           02/08/1984      Hypertension
2   Anita Mehta        Spouse         19/11/1986      None
3   Kabir Mehta        Son            05/01/2015      None

Pre-existing Diseases declared: Hypertension, Type 2 Diabetes
Nominee: Anita Mehta
"""


def test_every_field_is_read_with_its_page_and_line():
    res = parse_schedule([PAGE_1, PAGE_2])
    assert res.conflicts == {}
    got = {k: v[0].value for k, v in res.readings.items() if k != "members"}
    assert got == {
        "policy_number": "P/141100/01/2026/004521",
        "sum_insured": Decimal("750000"),
        "cumulative_bonus": Decimal("75000"),
        "deductible": Decimal("0"),
        "co_pay_pct": Decimal("10"),
        "room_limit_per_day": Decimal("7500"),
        "room_category": "Single Private Room",
        "policy_start": date(2026, 3, 15),
        "policy_end": date(2027, 3, 14),
        "continuous_since": date(2024, 3, 15),
        "declared_conditions": ("Hypertension", "Type 2 Diabetes"),
    }
    assert res.one("sum_insured").page == 1
    assert res.one("sum_insured").quote == "Sum Insured (Rs.): 7,50,000"
    assert res.one("declared_conditions").page == 2


def test_members_get_their_age_at_the_policy_start_date():
    """Age is computed, not read: 02/08/1984 on 15/03/2026 is 41, not 42."""
    res = parse_schedule([PAGE_1, PAGE_2])
    members = res.one("members").value
    assert [(m.name, m.relation, m.age) for m in members] == [
        ("Rohan Mehta", "self", 41), ("Anita Mehta", "spouse", 39),
        ("Kabir Mehta", "son", 11)]


def test_dates_are_read_day_first():
    assert parse_date("03/04/2025") == date(2025, 4, 3)
    assert parse_date("3rd April 2025") == date(2025, 4, 3)
    assert parse_date("14-Mar-2027") == date(2027, 3, 14)
    assert parse_date("2025-04-03") == date(2025, 4, 3)
    assert parse_date("31/02/2025") is None


def test_two_different_sums_insured_are_a_conflict_not_a_choice():
    text = PAGE_1 + "\nRenewal notice. Sum Insured: Rs. 10,00,000 from next year\n"
    res = parse_schedule([text])
    assert res.conflicts["sum_insured"] == [Decimal("750000"), Decimal("1000000")]
    assert res.one("sum_insured") is None
    pp = to_personal(make_spec(), res)
    assert not pp.sum_insured.given
    assert "sum_insured" in pp.missing_for_estimate()


def test_the_same_value_printed_twice_is_not_a_conflict():
    res = parse_schedule([PAGE_1, "E-card\nSum Insured: 750000\n"])
    assert "sum_insured" not in res.conflicts
    assert res.one("sum_insured").value == Decimal("750000")


def test_an_absent_field_stays_absent():
    res = parse_schedule(["Policy Number: AB123456\nSum Insured: Rs 5,00,000\n"])
    pp = to_personal(make_spec(), res)
    assert pp.sum_insured.given and pp.sum_insured.label == "from your schedule, page 1"
    for name in ("cumulative_bonus", "deductible", "co_pay_pct", "continuous_since",
                 "members", "declared_conditions", "claims_paid_this_year"):
        assert not getattr(pp, name).given, name
        assert getattr(pp, name).label == "not provided"


def test_no_declared_conditions_is_an_answer_not_a_gap():
    res = parse_schedule(["Pre-existing Diseases: None\n"])
    pp = to_personal(make_spec(), res)
    assert pp.declared_conditions.given and pp.declared_conditions.value == []


def test_a_premium_or_phone_number_is_not_mistaken_for_a_sum_insured():
    res = parse_schedule(["Premium: Rs. 24,310\nCustomer care 1800 123 4567\n"])
    assert "sum_insured" not in res.readings


# ------------------------------------------------------------ effective_spec


def test_with_nothing_provided_the_effective_spec_is_the_base_spec():
    spec = make_spec(room_limit=Limit(basis=LimitBasis.PCT_SUM_INSURED,
                                      percent=Decimal("1"), per="day"))
    assert effective_spec(PersonalPolicy(spec=spec)) == spec


def test_provided_values_overwrite_the_spec_and_carry_their_source():
    spec = make_spec(sum_insured=Decimal("500000"))
    pp = to_personal(spec, parse_schedule([PAGE_1, PAGE_2]))
    eff = effective_spec(pp)
    assert eff.sum_insured.value.amount == Decimal("750000")
    assert eff.sum_insured.evidence[0].doc_id == "your-schedule"
    assert eff.sum_insured.evidence[0].quote == "Sum Insured (Rs.): 7,50,000"
    # 75,000 on 7,50,000 is 10%.
    assert eff.cumulative_bonus_pct.value == Decimal("10")
    assert eff.deductible.value.amount == Decimal("0")
    assert eff.co_pay.value.percent == Decimal("10")
    assert eff.room_rent.normal_room.value.amount == Decimal("7500")
    assert eff.room_rent.normal_room.value.basis is LimitBasis.ABSOLUTE
    # and the base spec is untouched
    assert spec.sum_insured.value.amount == Decimal("500000")


def test_a_value_the_user_typed_says_so():
    pp = PersonalPolicy(spec=make_spec(), sum_insured=from_user(Decimal("300000")))
    assert pp.sum_insured.label == "you told us"
    assert effective_spec(pp).sum_insured.evidence[0].doc_id == "told-by-user"


def test_the_field_table_lists_every_field_and_its_source():
    pp = to_personal(make_spec(), parse_schedule([PAGE_1, PAGE_2]))
    pp.claims_paid_this_year = from_user(Decimal("120000"))
    rows = {r["field"]: r for r in pp.field_table()}
    assert rows["sum_insured"]["source_label"] == "from your schedule, page 1"
    assert rows["claims_paid_this_year"]["source_label"] == "you told us"
    assert rows["maternity_benefit"]["source_label"] == "not provided"
    assert rows["maternity_benefit"]["value"] is None
    assert rows["policy_start"]["value"] == "2026-03-15"


def test_inception_prefers_continuous_cover_over_this_years_start():
    pp = to_personal(make_spec(), parse_schedule([PAGE_1]))
    assert pp.inception == date(2024, 3, 15)
    pp.continuous_since = Provided()
    assert pp.inception == date(2026, 3, 15)
    pp.policy_start = Provided()
    assert pp.inception is None


# ---------------------------------------------------------------- the library


def test_the_library_is_searched_by_uin_and_by_name():
    hits = search_library("ADIHLIP27048V022627")
    assert hits and all(h["uin"] == "ADIHLIP27048V022627" for h in hits)
    by_name = search_library("active one max")
    assert any(h["uin"] == "ADIHLIP27048V022627" for h in by_name)
    assert search_library("x") == []
    assert search_library("no such policy anywhere") == []


def test_a_library_policy_loads_by_doc_id_or_uin():
    spec = load_spec("73ff738922e11968")
    assert spec is not None and spec.uin == "ADIHLIP27048V022627"
    assert load_spec("ADIHLIP27048V022627") is not None
    assert load_spec("nope") is None
