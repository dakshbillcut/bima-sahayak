"""R6 scoring rule (docs/R6_SCORING.md): canonical values, agreement, anchoring v2, parser values."""
from __future__ import annotations

from bima.eval.r6 import agree, anchor2, canon, outcome, parser_value


def test_unknowns_and_placeholders_are_unknown():
    for v in (None, "", "unknown", "Unknown", "N% of sum insured"):
        assert canon("room_rent_limit", v) is None
    assert canon("co_pay_percent", "unknown") is None


def test_room_limits_percent_rupees_no_limit():
    assert canon("room_rent_limit", "1% of sum insured") == "pct_si:1"
    assert canon("room_rent_limit", "1% of Sum Insured") == "pct_si:1"
    assert canon("room_rent_limit", "Rs 2,000 per day") == "rs:2000"
    assert canon("room_rent_limit", "Rs 2000") == "rs:2000"
    assert canon("room_rent_limit", "no limit") == "no_limit"
    assert canon("icu_limit", "Covered up to Sum Insured") == "no_limit"


def test_percent_of_deductible_is_its_own_basis():
    a = canon("room_rent_limit", "1% of deductible amount")
    b = canon("room_rent_limit", "1 % of the Deductible Amount per day")
    assert a == b == "pct_ded:1"
    assert not agree("room_rent_limit", a, "pct_si:1")


def test_room_categories_reduce_and_never_match_a_cap():
    assert canon("room_rent_limit", "Single Private AC room") == "cat:single_private"
    assert canon("room_rent_limit", "single private room") == "cat:single_private"
    assert canon("room_rent_limit", "Shared Room") == "cat:shared"
    assert canon("room_rent_limit", "Twin Sharing") == "cat:shared"
    assert canon("room_rent_limit", "General Ward") == "cat:general_ward"
    assert not agree("room_rent_limit", "cat:single_private", "pct_si:1")


def test_two_alternatives_only_match_the_same_pair():
    v = canon("room_rent_limit", "Rs 3,000 per day or Shared Room")
    assert v == "alt:cat:shared|rs:3000"
    assert not agree("room_rent_limit", v, "rs:3000")


def test_co_pay_condition_age_without_number_matches_any_age():
    assert canon("co_pay_condition", "age above N") == "age"
    assert canon("co_pay_condition", "age above 61") == "age:61"
    assert agree("co_pay_condition", "age", "age:61")
    assert not agree("co_pay_condition", "age:60", "age:61")
    assert canon("co_pay_condition", "voluntary") == "voluntary"
    assert canon("co_pay_condition", "none") == "none"


def test_exempt_heads_as_sets_with_synonyms():
    a = canon("proportionate_exempt_heads",
              "Cost of pharmacy and consumables, Cost of implants and medical devices, Cost of diagnostics")
    b = canon("proportionate_exempt_heads", "pharmacy, consumables, implants, medical devices, diagnostics")
    assert a == b
    assert canon("proportionate_exempt_heads", "medicines, pharmaceuticals, body implants") == "set:implants,pharmacy"
    assert canon("proportionate_exempt_heads", "none") == "none"


def test_numbers_bools_maternity_cataract():
    assert canon("ped_waiting_months", 36) == "n:36"
    assert canon("co_pay_percent", 0) == "n:0"
    assert canon("day_care_covered", True) == "true"
    assert canon("ayush_covered", False) == "false"
    assert canon("maternity_waiting_months", "not covered") == "not_covered"
    assert canon("cataract_sub_limit", "Rs 40,000 per eye") == "rs:40000"
    assert canon("cataract_sub_limit", "none") == "none"


PAGE = ("Co-payment: A co-payment of 20% applies to every claim if the insured is 61 years or above. "
        "Room Rent up to 1% of Sum Insured per day. Day Care Treatment is covered.")


def test_anchor2_quote_on_either_text_and_value_supported():
    q = "Room Rent up to 1% of Sum Insured per day"
    assert anchor2("room_rent_limit", "1% of sum insured", q, ["nothing here", PAGE])[0]
    assert not anchor2("room_rent_limit", "2% of sum insured", q, [PAGE])[0]
    assert not anchor2("room_rent_limit", "1% of sum insured", "Room rent is 1% of SI", [PAGE])[0]
    # category labels need only the quote on the page
    assert anchor2("co_pay_condition", "age above N", "if the insured is 61 years or above", [PAGE])[0]
    assert not anchor2("co_pay_condition", "age above 65", "if the insured is 61 years or above", [PAGE])[0]
    assert anchor2("day_care_covered", True, "Day Care Treatment is covered", [PAGE])[0]
    assert anchor2("co_pay_percent", 0, "co-payment of 20% applies", [PAGE])[0]
    assert not anchor2("co_pay_percent", 0, "", [PAGE])[0]


def test_outcomes():
    assert outcome("ped_waiting_months", "n:36", "n:36") == "agree-value"
    assert outcome("ped_waiting_months", None, None) == "agree-unknown"
    assert outcome("ped_waiting_months", "n:36", None) == "one-sided"
    assert outcome("ped_waiting_months", "n:36", "n:48") == "disagree"
    # amendment 2: a value given but not anchored is not "both unknown"
    assert outcome("room_rent_limit", None, None, x_filled=True) == "unanchored"


def test_placeholder_quote_is_an_empty_quote():
    assert anchor2("cataract_sub_limit", "none", "unknown", [PAGE]) == (False, "empty quote")


def _spec(**over):
    s = {"co_pay": {"value": None, "extractor": "not stated in document"},
         "room_rent": {"normal_room": {"value": None}, "icu": {"value": None},
                       "room_category": {"value": None},
                       "proportionate_deduction_applies": {"value": None},
                       "proportionate_deduction_excluded_heads": {"value": None}},
         "waiting_periods": {"value": []}, "exclusions": {"value": []},
         "sub_limits": {"value": []}, "pre_hospitalisation_days": {"value": None},
         "post_hospitalisation_days": {"value": None}, "day_care_covered": {"value": None},
         "ayush_covered": {"value": None}}
    s.update(over)
    return s


def test_parser_values_follow_the_rule():
    s = _spec()
    assert parser_value("co_pay_percent", s) == "n:0"
    assert parser_value("co_pay_condition", s) == "none"
    assert parser_value("cataract_sub_limit", s) == "none"
    assert parser_value("maternity_waiting_months", s) is None
    s = _spec(co_pay={"value": {"percent": "20", "applies_when": "age_above_60", "age_threshold": 60},
                      "extractor": "wording-regex"},
              waiting_periods={"value": [{"kind": "initial", "months": 1},
                                         {"kind": "specific_disease", "months": 24},
                                         {"kind": "specific_disease", "months": 24},
                                         {"kind": "specific_disease", "months": 48}]},
              exclusions={"value": [{"code": "Excl18"}]},
              sub_limits={"value": [{"name": "cataract", "limit": {"basis": "absolute", "amount": "40000"}}]})
    assert parser_value("co_pay_percent", s) == "n:0"
    assert parser_value("co_pay_condition", s) == "age:60"
    assert parser_value("initial_waiting_days", s) == "n:30"
    assert parser_value("specific_disease_waiting_months", s) == "n:24"
    assert parser_value("maternity_waiting_months", s) == "not_covered"
    assert parser_value("cataract_sub_limit", s) == "rs:40000"
    s = _spec(co_pay={"value": None, "extractor": "co-payment is optional (buyer's choice); not a product term"})
    assert parser_value("co_pay_condition", s) == "voluntary"
    s["room_rent"]["room_category"] = {"value": "Single Private AC Room"}
    assert parser_value("room_rent_limit", s) == "cat:single_private"
    s["room_rent"]["normal_room"] = {"value": {"basis": "pct_sum_insured", "percent": "1"}}
    assert parser_value("room_rent_limit", s) == "pct_si:1"
