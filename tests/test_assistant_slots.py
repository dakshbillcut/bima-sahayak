"""A1 step 3: deterministic slot filling (English, Hindi, Hinglish)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from bima.assistant.slots import extract, merge_members


def _members(text, **kw):
    return [(m["relation"], m["age"], m["sex"]) for m in extract(text, **kw).slots.get(
        "members", [])]


@pytest.mark.parametrize("text, want", [
    ("I am 34, my wife is 32 and my father is sixty four.",
     [("self", 34, None), ("spouse", 32, "female"), ("father", 64, "male")]),
    ("My father is 64 and has high blood pressure.", [("father", 64, "male")]),
    ("me 40, husband 42, son 7, daughter 3",
     [("spouse", 42, "male"), ("son", 7, "male"), ("daughter", 3, "female")]),
    ("a 64-year-old father and a 60 year old mother",
     [("father", 64, "male"), ("mother", 60, "female")]),
    ("मेरे पापा की उम्र चौंसठ साल है", [("father", 64, "male")]),
    ("मेरी उम्र 30 है और पत्नी 28 की है", [("self", 30, None), ("spouse", 28, "female")]),
    ("papa ki umar 62 hai aur mummy 58", [("father", 62, "male"), ("mother", 58, "female")]),
    ("two kids aged 5 and 8", [("child", 5, None), ("child", 8, None)]),
])
def test_members(text, want):
    assert sorted(_members(text), key=str) == sorted(want, key=str)


def test_self_sex_when_stated():
    assert _members("I am a woman, I am 31") == [("self", 31, "female")]


@pytest.mark.parametrize("text, si", [
    ("We want a cover of 10 lakh", 1000000),
    ("sum insured 5 lakh please", 500000),
    ("₹15 lakh cover", 1500000),
    ("बीमा राशि दस लाख", 1000000),
    ("5 लाख का कवर चाहिए", 500000),
    ("sum insured of Rs 7,50,000", 750000),
])
def test_sum_insured(text, si):
    assert extract(text).slots["sum_insured"] == Decimal(si)


def test_bare_number_is_the_slot_being_asked_for():
    assert extract("10 lakh", asking="sum_insured").slots["sum_insured"] == Decimal(1000000)
    assert extract("4500", asking="room_rate").slots["room_rate"] == Decimal(4500)
    assert extract("2", asking="price_level").slots["price_level"] == Decimal(2)
    assert extract("yes", asking="plans_child").slots["plans_child"] is True
    assert extract("नहीं", asking="plans_child").slots["plans_child"] is False


def test_an_age_is_not_read_as_a_sum_insured():
    s = extract("I am 34 and want 10 lakh cover").slots
    assert s["sum_insured"] == Decimal(1000000)
    assert [m["age"] for m in s["members"]] == [34]


def test_room_price_level_child_restoration_criterion():
    s = extract("The room costs Rs 6,000 a day, prices about 2x, we plan a baby, "
                "restoration matters, order by lowest premium").slots
    assert s["room_rate"] == Decimal(6000)
    assert s["price_level"] == Decimal(2)
    assert s["plans_child"] is True
    assert s["requires_restoration"] is True
    assert s["criterion"] == "lowest_premium"


def test_no_child_is_read_as_no():
    assert extract("we are not planning a child").slots["plans_child"] is False


def test_due_date_sets_a_planned_child():
    s = extract("the baby is due in March 2028").slots
    assert s["planned_delivery"] == date(2028, 3, 1) and s["plans_child"] is True


def test_rural_city_and_conditions():
    s = extract("We live in a village. Father has diabetes and BP").slots
    assert s["sector"] == "rural"
    assert s["pre_existing"] == ["diabetes", "high blood pressure"]
    assert extract("we live in Pune").slots["city"] == "Pune"


def test_skip():
    e = extract("skip", asking="room_rate")
    assert e.skipped and not e.slots
    assert not extract("skip").skipped                # nothing was asked


def test_nothing_is_read_from_a_policy_question():
    assert extract("What is the room rent limit?").slots == {}
    assert extract("Does it cover space travel?").slots == {}


def test_merge_members():
    old = [{"age": 34, "relation": "self", "sex": None}, {"age": 5, "relation": "son"}]
    new = [{"age": 35, "relation": "self", "sex": None}, {"age": 5, "relation": "son"},
           {"age": 62, "relation": "father", "sex": "male"}]
    got = merge_members(old, new)
    assert [(m["relation"], m["age"]) for m in got] == [("self", 35), ("son", 5),
                                                         ("father", 62)]
