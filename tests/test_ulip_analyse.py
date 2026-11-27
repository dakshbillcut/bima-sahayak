"""A7: the true-cost check end to end, and the red flags.

Known answers use small hand-built illustrations whose IRR has a closed form;
the synthetic ULIP checks relations (charges, scenarios) and that every flag
carries its support.
"""
from __future__ import annotations

import pytest

from bima.ulip import analyse, products, synthetic
from bima.ulip.analyse import Assumptions
from bima.ulip.illustration import Illustration, Row, Scenario, Source


def tiny_linked(fund_4: float, fund_8: float, net_8: float | None = None) -> Illustration:
    """1,000 a year for 2 years, 2-year term: IRR solves 1000 x^2 + 1000 x = fund."""
    def rows(fund):
        return [Row(year=1, premium=1000, mortality=10, other_charges=40, gst=9, fund_end=960,
                    surrender=900, death_benefit=10000),
                Row(year=2, premium=1000, mortality=10, other_charges=30, gst=7, fund_end=fund,
                    surrender=fund, death_benefit=10000)]
    return Illustration(kind="linked", annexure=1, age=40, policy_term=2, premium_term=2,
                        sum_assured=10000, annual_premium=1000,
                        scenarios=[Scenario(label="4%", gross_pct=4, rows=rows(fund_4)),
                                   Scenario(label="8%", gross_pct=8, rows=rows(fund_8),
                                            printed_net_yield_pct=net_8)],
                        source=Source(kind="manual"))


@pytest.fixture(scope="module")
def ulip():
    return synthetic.ulip(premium=100000, premium_term=10, policy_term=15, age=35,
                          sum_assured=1000000)


def test_irr_known_answer_from_an_illustration():
    res = analyse.analyse(tiny_linked(2000, 2100))
    by = {s["label"]: s for s in res["scenarios"]}
    assert by["4%"]["irr_pct"] == pytest.approx(0.0, abs=1e-6)       # paid 2,000, got 2,000
    assert by["8%"]["irr_pct"] == pytest.approx(3.30, abs=0.005)    # the quadratic, 3.2971%
    assert by["8%"]["maturity_from"] == "fund at end of year 2"
    assert by["8%"]["reduction_in_yield_pp"] == pytest.approx(8 - 3.30, abs=0.01)


def test_charges_are_summed_from_part_a():
    c = {s["label"]: s for s in analyse.analyse(tiny_linked(2000, 2100))["scenarios"]}["8%"]["charges"]
    assert c["available"] and c["totals"]["mortality"] == 20
    assert c["totals"]["other_charges"] == 70 and c["totals"]["gst"] == 16
    assert c["total"] == 106 and c["total_pct_of_premiums"] == 5.3
    assert c["part_b"] is False and "Part A only" in c["reason"]
    # 1000 * 1.08^2 + 1000 * 1.08 = 2246.4, less the 2,100 shown
    assert c["no_charge_value"] == 2246 and c["cost_at_maturity"] == 146


def test_net_yield_gap_is_printed_minus_computed():
    s = {s["label"]: s for s in analyse.analyse(tiny_linked(2000, 2100, 4.0))["scenarios"]}["8%"]
    assert s["net_yield_gap_pp"] == pytest.approx(4.0 - 3.30, abs=0.01)
    assert s["printed_reduction_in_yield_pp"] == 4.0


def test_synthetic_relations(ulip):
    res = analyse.analyse(ulip)
    four, eight = res["scenarios"]
    assert four["irr_pct"] < eight["irr_pct"] < 8
    # Annexure 1's net yield leaves mortality out, so it sits above the real IRR.
    assert eight["printed_net_yield_pct"] > eight["irr_pct"]
    assert res["synthetic"] is True and "not a real" in res["synthetic_note"]


def test_higher_charges_lower_the_maturity_value_and_the_irr():
    kw = dict(premium=100000, premium_term=10, policy_term=15, age=35, sum_assured=1000000)
    base = synthetic.ulip(**kw)
    dear = synthetic.ulip(**kw, charges=synthetic.UlipCharges().scaled(1.5))
    for label in ("4%", "8%"):
        assert dear.scenario(label).rows[-1].fund_end < base.scenario(label).rows[-1].fund_end
    irr = lambda ill: analyse.analyse(ill)["scenarios"][1]["irr_pct"]  # noqa: E731
    assert irr(dear) < irr(base)


def test_linked_surrender_irr_starts_after_the_lock_in(ulip):
    s = analyse.analyse(ulip)["scenarios"][1]["surrender"]
    assert s[0]["year"] == 5 and s[0]["paid_in"] == 500000


def test_without_a_term_quote_only_the_break_even_is_shown(ulip):
    alt = analyse.analyse(ulip)["scenarios"][1]["alternatives"][0]
    assert alt["term_premium"] is None and alt["final_value"] is None
    assert alt["break_even_term_premium"] > 0 and "would have to cost more" in alt["break_even_note"]


def test_with_a_term_quote_the_difference_and_death_benefits_are_shown(ulip):
    res = analyse.analyse(ulip, Assumptions(term_premium=10000))
    alt = res["scenarios"][1]["alternatives"][0]
    assert alt["difference"] == alt["final_value"] - alt["policy_value"]
    assert len(alt["death_benefits"]) == 15
    assert alt["death_benefits"][0]["alternative"] >= 1000000      # cover plus the fund
    cheaper = analyse.analyse(ulip, Assumptions(term_premium=5000))["scenarios"][1]["alternatives"][0]
    assert cheaper["final_value"] > alt["final_value"]


def test_non_linked_has_no_charge_breakdown_and_two_alternatives():
    e = synthetic.endowment(premium=50000, premium_term=10, policy_term=15, age=35,
                            sum_assured=500000, maturity=850000)
    res = analyse.analyse(e)
    (g,) = res["scenarios"]
    assert g["label"] == "guaranteed" and g["charges"]["available"] is False
    assert [a["gross_pct"] for a in g["alternatives"]] == [4.0, 8.0]
    assert res["illustrative_only"] is None


def test_every_assumption_is_listed_with_its_kind_and_basis(ulip):
    rows = {r["key"]: r for r in analyse.analyse(ulip)["assumptions"]}
    assert rows["expense_ratio_pct"]["value"] == 1.0 and rows["expense_ratio_pct"]["kind"] == "assumption"
    assert rows["term_cover"]["value"] == 1000000                    # the sum assured
    assert rows["premium_income_max_pct"]["kind"] == "judgement"
    assert all(r["basis"] for r in rows.values())


# --- red flags --------------------------------------------------------------

def flags(ill, **kw):
    return {f["id"]: f for f in analyse.analyse(ill, Assumptions(**kw))["flags"]}


def test_every_flag_has_support_and_judgement_thresholds_are_labelled(ulip):
    for f in flags(ulip, income=600000, told_guaranteed=True, told_deposit=True,
                   sold_at_bank=True, term_premium=10000).values():
        assert f["basis"], f["id"]
        assert f["rules"] or f["w5"] or f["threshold"], f["id"]
        if f["threshold"]:
            assert f["threshold"]["kind"] == "judgement"
        for r in f["rules"]:
            assert r["page"] and r["quote"] and r["ref"]


def test_flags_not_checked_without_the_inputs(ulip):
    f = flags(ulip)
    for fid in ("premium_vs_income", "guaranteed_wording", "deposit_framing",
                "irr_below_alternative", "cover_multiple"):
        assert f[fid]["status"] == "not_checked", fid
    assert "sold_at_bank" not in f


def test_premium_share_of_income_threshold():
    ill = synthetic.ulip(premium=100000, premium_term=10, policy_term=15, age=35,
                         sum_assured=1000000)
    assert flags(ill, income=800000)["premium_vs_income"]["status"] == "raised"   # 12.5%
    assert flags(ill, income=2000000)["premium_vs_income"]["status"] == "clear"   # 5%
    assert flags(ill, income=800000, premium_income_max_pct=15)["premium_vs_income"]["status"] == "clear"


def test_age_flags_move_with_their_thresholds():
    ill = synthetic.ulip(premium=50000, premium_term=10, policy_term=20, age=50,
                         sum_assured=500000)
    f = flags(ill)
    assert f["term_past_age"]["status"] == "raised"            # ends at 70
    assert f["lock_in_near_retirement"]["status"] == "clear"   # 55 < 60
    assert flags(ill, max_age_at_maturity=75)["term_past_age"]["status"] == "clear"
    assert flags(ill, retirement_age=55)["lock_in_near_retirement"]["status"] == "raised"


def test_guaranteed_and_deposit_flags(ulip):
    f = flags(ulip, told_guaranteed=True, told_deposit=True)
    assert f["guaranteed_wording"]["status"] == "raised"
    assert f["guaranteed_wording"]["w5"]["ratio"] == 2.48
    assert f["deposit_framing"]["status"] == "raised"
    assert f["deposit_framing"]["w5"]["ratio"] == 2.79
    e = synthetic.endowment(premium=50000, premium_term=10, policy_term=15, age=35,
                            sum_assured=500000, maturity=850000)
    assert flags(e, told_guaranteed=True)["guaranteed_wording"]["status"] == "clear"


def test_cover_multiple_is_never_judged_without_the_regulation(ulip):
    f = flags(ulip)["cover_multiple"]
    assert f["status"] == "not_checked" and "10.0 times" in f["detail"]
    assert f["rules"][0]["clause"] == "36"


def test_irr_gap_flag_uses_the_alternatives_irr(ulip):
    f = flags(ulip, term_premium=0, expense_ratio_pct=0)["irr_below_alternative"]
    assert f["status"] == "raised"        # free cover and no fee: the fund alone wins
    f = flags(ulip, term_premium=0, expense_ratio_pct=0, irr_gap_pp=20)["irr_below_alternative"]
    assert f["status"] == "clear"


def test_uin_checks_against_irdai_list_and_lifespec():
    ill = synthetic.ulip(premium=50000, premium_term=5, policy_term=10, age=30,
                         sum_assured=500000).model_copy(update={"uin": "104L084V08"})
    res = analyse.analyse(ill)
    p = res["product"]
    assert p["decoded"]["linked"] is True and p["decoded"]["insurer_registration"] == "104"
    if products.listed("104L084V08") is None:
        pytest.skip("census not in this checkout")
    f = {x["id"]: x for x in res["flags"]}
    assert f["uin"]["status"] == "clear" and "IRDAI's list" in f["uin"]["detail"]
    if p["lifespec"]:
        assert "free_look" in f


def test_a_uin_that_contradicts_the_illustration_is_raised():
    ill = synthetic.ulip(premium=50000, premium_term=5, policy_term=10, age=30,
                         sum_assured=500000).model_copy(update={"uin": "104N001V01"})
    f = {x["id"]: x for x in analyse.analyse(ill)["flags"]}
    assert f["uin"]["status"] == "raised" and "non-linked product" in f["uin"]["detail"]


def test_decode_follows_clause_84():
    assert products.decode("110L111V05")["nature"] == "linked product"
    assert products.decode("101N001V02")["linked"] is False
    assert products.decode("not a uin") is None
