"""Known answers, worked by hand, for the independent A1 shortlist script.

These test the independent script's own logic (scripts/a1_independent_shortlist.py),
not the advisor's.
"""
from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import a1_independent_shortlist as ind  # noqa: E402


def _spec(doc_id: str):
    return next(c["spec"] for c in ind.candidates() if c["doc_id"] == doc_id)


def test_cghs_nabh_rates_are_the_largest_figure_on_the_row():
    rates = ind.cghs_rates()
    assert rates["hernia"]["rate"] == Decimal("18975")       # 16500 / 18975
    assert rates["appendix"]["rate"] == Decimal("9324")
    assert rates["cataract"]["rate"] == Decimal("12398")     # "... IOL 10781", 12398
    assert rates["angioplasty"]["rate"] == Decimal("92000")
    assert rates["caesarean"]["rate"] == Decimal("16158")


def test_hernia_bill_split_at_1x_and_default_room():
    # 18975 x 1 = 18975, split by BILL_SHAPE and rounded half-even to rupees:
    # doctor 4933.5->4934, ot 3225.75->3226, investigation 2087.25->2087,
    # nursing 1328.25->1328, pharmacy 3605.25->3605, implant 2656.5->2656,
    # consumables 1138.5->1138 (sum 18974), plus room 3 x 5000 = 15000.
    lines = ind.bill_lines("hernia", Decimal("1"), Decimal("5000"))
    got = {ln.head.value: ln.amount for ln in lines}
    assert got == {"room": Decimal("15000"), "doctor": Decimal("4934"), "ot": Decimal("3226"),
                   "investigation": Decimal("2087"), "nursing": Decimal("1328"),
                   "pharmacy": Decimal("3605"), "implant": Decimal("2656"),
                   "consumables": Decimal("1138")}
    assert sum(got.values()) == Decimal("33974")


def test_basket_membership_and_age_at_claim():
    assert ind.basket_keys({"age": 50, "sex": "female"}, False) == ["hernia", "cataract",
                                                                    "angioplasty"]
    assert ind.basket_keys({"age": 30, "sex": "female"}, True) == ["hernia", "normal_delivery",
                                                                   "caesarean"]
    assert ind.basket_keys({"age": 30, "sex": None}, True) == ["hernia"]
    assert ind.basket_keys({"age": 17, "sex": "male"}, False) == ["appendix"]
    fifth = ind.add_months(ind.TODAY, 48)
    assert fifth == date(2030, 11, 27)
    claim = ind.claim_input("hernia", ind.TODAY, fifth, 50, Decimal("1"), Decimal("5000"))
    assert claim.insured_age == 54 and claim.months_since_inception == 48
    assert ind.whole_years(ind.TODAY, date(2028, 11, 26)) == 1


def test_one_claim_out_of_pocket_is_the_co_pay():
    # Senior First (cb42f5537482f39d): 50% co-pay always (its wording, p. 9:
    # "The default co-payment in the product is 50%"), no room cap, no
    # deductible, no sub-limit. Hernia at 1x, Rs 5,000 room, SI 5,00,000,
    # fifth year: gross 33,974, the policy pays 50%, the user pays 16,987.00.
    # (Until 28 Nov this used Care Supreme, whose "10% always" was the parser
    # misread that lead/product fixed; its spec now has no unconditional co-pay.)
    spec = ind.user_spec(_spec("cb42f5537482f39d"), Decimal("500000"))
    claim = ind.claim_input("hernia", ind.TODAY, ind.add_months(ind.TODAY, 48), 40,
                            Decimal("1"), Decimal("5000"))
    assert ind.out_of_pocket(spec, claim) == Decimal("16987.00")


def test_three_state_eligibility():
    start = ind.TODAY
    fifth = ind.add_months(start, 48)
    # Corona Kavach (8c129bfc7b0c2613) states entry ages 18-65: a father of 70 fails.
    prof = {"members": [{"age": 40, "relation": "self"}, {"age": 70, "relation": "father"}],
            "sum_insured": 500000}
    conds = ind.conditions(_spec("8c129bfc7b0c2613"), prof, start, fifth)
    assert conds["entry_age_min"] == "met" and conds["entry_age_max"] == "not_met"
    assert conds["sum_insured_offered"] == "not_stated"
    assert ind.status_of(conds) == "not_eligible"
    # Arogya Sanjeevani (a284044647d63264): 50k to 10L in steps of 50k.
    arogya = _spec("a284044647d63264")
    assert ind.conditions(arogya, {**prof, "sum_insured": 700000}, start, fifth)[
        "sum_insured_offered"] == "met"
    assert ind.conditions(arogya, {**prof, "sum_insured": 725000}, start, fifth)[
        "sum_insured_offered"] == "not_met"
    # Care Classic (e694b13914542855): optional maternity, 24-month wait ending
    # 2028-11-27. A delivery on 26 Nov 2028 is inside it; on 27 Nov it is served.
    mom = {"members": [{"age": 30, "sex": "female", "relation": "self"}],
           "sum_insured": 500000, "plans_child": True}
    classic = _spec("e694b13914542855")
    early = ind.conditions(classic, mom, start, date(2028, 11, 26))
    assert early["maternity_cover"] == "met" and early["maternity_waiting"] == "not_met"
    on_time = ind.conditions(classic, mom, start, date(2028, 11, 27))
    assert on_time["maternity_waiting"] == "met"
    assert ind.status_of(on_time) == "unconfirmed"     # entry age, SI options not stated
