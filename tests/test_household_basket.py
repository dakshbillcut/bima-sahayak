"""A1 step 2: the needs profile and the household basket (ADVISOR.md sections 2 and 7)."""
from __future__ import annotations

from decimal import Decimal

import pytest

from bima.household import basket as hb
from bima.household.profile import NeedsProfile, ProfileError, from_payload


def test_schedule_rows_are_the_cghs_nabh_rates_with_pages():
    rows = hb.schedule()
    # (serial, NABH rate, page), read from the CGHS 2020 Delhi/NCR list by hand.
    for serial, rate, page in ((428, 18975, 11), (449, 9324, 11), (156, 12398, 4),
                               (545, 92000, 13), (611, 9200, 15), (614, 16158, 15)):
        assert rows[serial].nabh_rate == Decimal(rate)
        assert rows[serial].page == page
    for r in hb.RULES:
        assert rows[r.serial].procedure.startswith(r.expect), r.key


def test_phaco_row_takes_the_nabh_figure_from_the_misparsed_name():
    row = hb.schedule()[156]
    assert row.nabh_rate == Decimal(12398)              # not the 10781 left in the name
    assert not row.procedure.endswith("10781")


def _profile(**slots) -> NeedsProfile:
    return from_payload(slots)


def test_who_gets_which_claim():
    p = _profile(members=[{"age": 38, "sex": "male"}, {"age": 36, "sex": "female"},
                          {"age": 64, "sex": "male"}, {"age": 9}], sum_insured=500000,
                 plans_child=True)
    b = hb.personal_basket(p, price_level=Decimal(1))
    by_member = {}
    for c in b.claims:
        by_member.setdefault(c.member_index, []).append(c.rule.key)
    assert by_member[0] == ["hernia"]
    assert by_member[1] == ["hernia", "normal_delivery", "caesarean"]
    assert by_member[2] == ["hernia", "cataract", "angioplasty"]
    assert by_member[3] == ["appendix"]


def test_no_delivery_without_a_planned_child_or_a_woman_of_that_age():
    p = _profile(members=[{"age": 30, "sex": "female"}], sum_insured=500000)
    assert [c.rule.key for c in hb.personal_basket(p, price_level=Decimal(1)).claims] == [
        "hernia"]
    p = _profile(members=[{"age": 30}], sum_insured=500000, plans_child=True)
    b = hb.personal_basket(p, price_level=Decimal(1))
    assert [c.rule.key for c in b.claims] == ["hernia"]
    assert b.notes and "no member is a woman" in b.notes[0]


def test_bill_is_package_times_price_level_split_by_bill_shape_plus_room():
    p = _profile(members=[{"age": 30}], sum_insured=500000, room_rate=4000)
    c = hb.personal_basket(p, price_level=Decimal(2)).claims[0]
    # Hernioplasty NABH 18,975 x 2 = 37,950, split 26/17/11/7/19/14/6 %, each
    # rounded to the rupee; plus 3 days x Rs 4,000.
    cost = Decimal(37950)
    shares = ("0.26", "0.17", "0.11", "0.07", "0.19", "0.14", "0.06")
    expected = sum((cost * Decimal(s)).quantize(Decimal("1")) for s in shares) + 3 * 4000
    assert c.bill == expected
    assert c.lines[0] == ("room", "Room rent (3 day(s))", Decimal(12000))
    assert c.citation["page"] == 11 and c.citation["serial"] == 428


def test_room_defaults_to_the_stated_assumption():
    p = _profile(members=[{"age": 30}], sum_insured=500000)
    assert hb.personal_basket(p, price_level=Decimal(1)).room_rate == Decimal(5000)


@pytest.mark.parametrize("extra", [{"age": 70, "sex": "female"}, {"age": 5},
                                   {"age": 40, "sex": "female"}, {"age": 18}])
def test_metamorphic_adding_a_member_never_lowers_the_basket_cost(extra):
    base = [{"age": 45, "sex": "male"}, {"age": 12}]
    before = hb.personal_basket(_profile(members=base, sum_insured=500000, plans_child=True),
                                price_level=Decimal(1)).total
    after = hb.personal_basket(_profile(members=[*base, extra], sum_insured=500000,
                                        plans_child=True), price_level=Decimal(1)).total
    assert after >= before


def test_admission_rates_are_nss_a10_per_member():
    p = _profile(members=[{"age": 52, "sex": "female"}, {"age": 8}], sum_insured=500000)
    rates = hb.admission_rates(p)
    assert len(rates) == 2
    assert rates[0]["citation"]["table"].startswith("A10") or "A10" in rates[0]["citation"][
        "table"]
    assert 0 < rates[0]["per_year"] < 1


# ---------------------------------------------------------------- profile

def test_bare_values_count_as_typed_by_the_user_and_slots_keep_their_source():
    p = from_payload({"sum_insured": 500000,
                      "members": {"value": [{"age": 40}], "source": "chat"}})
    assert p.sum_insured.source == "user" and p.sum_insured.given
    assert p.members.source == "chat" and p.members.label.startswith("from what you said")
    assert p.room_rate.label == "not provided"


def test_missing_and_next_question():
    p = from_payload({})
    assert p.missing() == ["members", "sum_insured"]
    assert p.next_question() == "members"
    p = from_payload({"members": [{"age": 40}], "sum_insured": 500000})
    assert p.missing() == []
    assert p.next_question() == "plans_child"


def test_bad_slots_name_the_field():
    with pytest.raises(ProfileError, match="profile.wealth"):
        from_payload({"wealth": 1})
    with pytest.raises(ProfileError, match="members"):
        from_payload({"members": [{"age": 400}]})


def test_table_lists_every_slot_with_its_source():
    rows = from_payload({"sum_insured": 500000}).table()
    assert {r["slot"] for r in rows} == set(NeedsProfile.model_fields)
    si = next(r for r in rows if r["slot"] == "sum_insured")
    assert si["value"] == 500000.0 and si["source_label"] == "you told us" and si["required"]
