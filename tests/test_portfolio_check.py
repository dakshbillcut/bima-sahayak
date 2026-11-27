"""A6 "My policies": known answers (computed by hand), metamorphic relations.

The hand-computed bill. The advisor's hernia claim (CGHS 2020 serial 428,
NABH rate Rs 18,975) at price level 1 with the assumed Rs 5,000 room for 3
days: room 15,000, plus the package split by V0's BILL_SHAPE, each share
rounded to the rupee (half to even, Decimal's default):

    doctor 26% 4,933.5 -> 4,934   ot 17% 3,225.75 -> 3,226
    investigation 11% 2,087.25 -> 2,087   nursing 7% 1,328.25 -> 1,328
    pharmacy 19% 3,605.25 -> 3,605   implant 14% 2,656.5 -> 2,656
    consumables 6% 1,138.5 -> 1,138          package 18,974

so the bill is 33,974. A typed-in policy with only a sum insured pays the bill
up to the sum insured; every figure below follows by hand from that.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from bima.api.adjudication import BadRequest
from bima.api.portfolio import build_household
from bima.household.basket import admission_rates
from bima.household.profile import from_payload
from bima.portfolio import check as pf

TODAY = date(2026, 11, 28)
HERNIA_BILL = 33974.0
MAN = {"age": 30, "sex": "male", "relation": "self"}
WOMAN = {"age": 28, "sex": "female", "relation": "spouse"}


def typed(si, **kw):
    return {"typed": {"sum_insured": si, **kw}}


def run(members, health=(), life=(), **hh):
    payload = {"household": {"members": list(members), **hh},
               "health": list(health), "life": list(life)}
    return pf.portfolio(build_household(payload), TODAY)


def claim(body, member=0, key="hernia"):
    return next(c for c in body["underinsurance"]["claims"]
                if c["member_index"] == member and c["key"] == key)


# --------------------------------------------------------- known answers

def test_one_policy_pays_up_to_its_sum_insured():
    body = run([MAN], [{"id": "P", "policy": typed(20000), "covers": [0]}])
    c = claim(body)
    assert c["bill"] == HERNIA_BILL
    assert c["policies"][0]["pays"] == 20000
    assert (c["pays_low"], c["pays_high"]) == (20000, 20000)
    assert (c["you_pay_low"], c["you_pay_high"]) == (13974, 13974) and c["exact"]
    assert c["basis"] == "one policy"
    assert any(s["rule"] for s in c["policies"][0]["steps"])     # the clause that caps it


def test_two_policies_on_one_member_give_a_range_per_para_18():
    body = run([MAN], [{"id": "P", "policy": typed(20000), "covers": [0]},
                       {"id": "Q", "policy": typed(10000), "covers": [0]}])
    c = claim(body)
    # at least the larger alone (20,000); at most min(bill, 20,000 + 10,000)
    assert (c["pays_low"], c["pays_high"]) == (20000, 30000)
    assert (c["you_pay_low"], c["you_pay_high"]) == (3974, 13974) and not c["exact"]
    ov = body["overlaps"]
    assert len(ov) == 1 and ov[0]["policies"] == ["P", "Q"]
    assert ov[0]["rule"]["clause"] == "Chapter I, para 18(a)" and ov[0]["rule"]["page"] == 10


def test_never_more_than_the_bill():
    body = run([MAN], [{"id": "P", "policy": typed(30000), "covers": [0]},
                       {"id": "Q", "policy": typed(30000), "covers": [0]}])
    c = claim(body)
    assert (c["pays_low"], c["pays_high"]) == (30000, HERNIA_BILL)
    assert c["you_pay_low"] == 0


def test_room_limit_without_proportionate_deduction_costs_the_excess_only():
    # (5,000 - 3,000) x 3 days = 6,000
    body = run([MAN], [{"id": "P", "covers": [0], "policy": typed(
        500000, room_limit_per_day=3000, proportionate=False)}])
    c = claim(body)
    assert c["you_pay_high"] == 6000
    assert [s["rule"] for s in c["policies"][0]["steps"]] == ["room_rent_cap"]


def test_floater_drawn_down_in_one_year():
    # Two hernias, 33,974 each, on a 40,000 floater: separately each is paid in
    # full; in one year the second gets 40,000 - 33,974 = 6,026.
    body = run([MAN, WOMAN], [{"id": "F", "policy": typed(40000), "covers": [0, 1],
                               "floater": True}])
    f = body["underinsurance"]["floaters"]
    assert len(f) == 1
    f = f[0]
    assert [c["pays"] for c in f["claims"]] == [33974, 6026]
    assert f["claims"][1]["sum_insured_used_before"] == 33974
    assert f["you_pay_separate_years"] == 0
    assert f["you_pay_same_year"] == 27948 and f["extra_from_sharing"] == 27948


def test_individual_cover_is_not_drawn_down_together():
    body = run([MAN, WOMAN], [{"id": "F", "policy": typed(40000), "covers": [0, 1],
                               "floater": False}])
    assert body["underinsurance"]["floaters"] == []


def test_member_with_no_cover_pays_the_whole_bill_and_is_a_gap():
    body = run([MAN, WOMAN], [{"id": "P", "policy": typed(500000), "covers": [0]}])
    c = claim(body, member=1)
    assert c["covered_by"] == [] and c["you_pay_low"] == c["you_pay_high"] == HERNIA_BILL
    assert [g["kind"] for g in body["gaps"]] == ["no_health_cover"]
    assert body["gaps"][0]["member_index"] == 1


def test_expected_shortfall_a_year_is_the_nss_rate_times_the_mean():
    body = run([MAN], [{"id": "P", "policy": typed(20000), "covers": [0]}])
    rate = admission_rates(from_payload({"members": [MAN]}))[0]["per_year"]
    want = float((rate * Decimal(13974)).quantize(Decimal("1")))
    m = body["underinsurance"]["members"][0]
    assert m["expected_you_pay_per_year_low"] == m["expected_you_pay_per_year_high"] == want


def test_life_cover_in_years_of_income_and_against_the_users_multiple():
    member = {**MAN, "annual_income": 1000000}
    pol = {"id": "L", "life_assured": 0, "sum_assured": 5000000, "plan_type": "term"}
    body = run([member], life=[pol])
    m = body["life_cover"]["members"][0]
    assert m["cover"] == 5000000 and m["cover_years_of_income"] == 5.0
    assert m["multiple"] is None and m["target"] is None and m["shortfall"] is None
    body = run([member], life=[pol], life_multiple=8)
    m = body["life_cover"]["members"][0]
    assert (m["target"], m["shortfall"]) == (8000000, 3000000)
    assert body["life_cover"]["multiple_source"] == "you told us"
    assert "No regulation on file sets one" in body["life_cover"]["multiple_note"]


def test_life_gaps():
    earner = {**MAN, "annual_income": 1200000}
    child = {"age": 6, "relation": "son"}
    body = run([earner, child])
    kinds = [g["kind"] for g in body["gaps"]]
    assert "no_life_cover" in kinds and "dependants_without_life_cover" in kinds
    body = run([earner, child], life=[{"id": "L", "life_assured": 0, "sum_assured": 100000}])
    kinds = [g["kind"] for g in body["gaps"]]
    assert "no_life_cover" not in kinds and "dependants_without_life_cover" not in kinds


def test_renewal_window_is_thirty_days_and_cites_the_grace_period():
    def h(pid, days, freq="annual"):
        return {"id": pid, "policy": typed(100000), "covers": [0], "premium": 1000,
                "premium_frequency": freq,
                "personal": {"policy_end": (TODAY + timedelta(days=days)).isoformat()}}
    body = run([MAN], [h("A", 31), h("B", 30), h("C", -3, "monthly")])
    r = {x["policy"]: x for x in body["renewals"]}
    assert [x["policy"] for x in body["renewals"]] == ["C", "B", "A"]   # by date
    assert r["B"]["within_window"] and not r["A"]["within_window"]
    assert r["C"]["past"] and r["C"]["grace_days"] == 15 and r["B"]["grace_days"] == 30
    assert r["B"]["rule"]["clause"] == "Chapter I, para 8(a)"


def test_premiums_are_only_what_was_given():
    body = run([MAN], [
        {"id": "A", "policy": typed(100000), "covers": [0], "premium": 2000,
         "premium_frequency": "monthly"},
        {"id": "B", "policy": typed(100000), "covers": [0]},
        {"id": "C", "policy": typed(100000), "covers": [0], "premium": 5000}],
        life=[{"id": "L", "life_assured": 0, "premium": 90000, "premium_frequency": "single"}])
    p = body["premiums"]
    assert p["per_year_known"] == 24000
    assert p["not_stated"] == ["B"] and p["frequency_not_stated"] == ["C"]
    assert p["single_premium"] == ["L"]


def test_waiting_period_still_running_is_a_dated_gap():
    """Star Health Assure (library): Excl02 24 months on hernia. Cover since
    six months ago (29 May 2026): hernia pays nothing today, in full once
    served; the wait ends 24 months on, 29 May 2028."""
    since = (TODAY - timedelta(days=183)).isoformat()
    body = run([MAN], [{"id": "S", "policy": {"doc_id": "9b577e1226bbfde5"}, "covers": [0],
                        "personal": {"sum_insured": 500000, "continuous_since": since}}])
    w = body["underinsurance"]["waiting_claims"]
    assert [x["key"] for x in w] == ["hernia"] and w[0]["pays_today"] == 0
    assert w[0]["pays_once_served"] > 0 and "Excl02" in w[0]["grounds"][0]
    spec = next(x for x in body["underinsurance"]["waiting_periods"]
                if x.get("kind") == "specific_disease")
    assert spec["ends"] == "2028-05-29" and spec["clause_id"] == "Excl02"
    assert "waiting_period" in [g["kind"] for g in body["gaps"]]


def test_unreadable_and_benefit_policies_are_listed_not_run():
    body = run([MAN], [{"id": "B", "kind": "benefit", "policy": typed(100000), "covers": [0]},
                       {"id": "U", "covers": [0]}])
    rows = {r["policy"]: r for r in body["policies"]}
    assert not rows["B"]["run"] and "benefit" in rows["B"]["not_run_because"]
    assert not rows["U"]["run"] and "could not read" in rows["U"]["not_run_because"]
    assert claim(body)["covered_by"] == []


def test_notice_and_synthetic_note_on_every_response():
    body = run([MAN])
    assert "not a recommendation by a licensed adviser" in body["notice"]
    assert "does not rank" in body["notice"]
    assert "synthetic" in body["synthetic_note"]


def test_bad_input_is_a_bad_request():
    with pytest.raises(BadRequest, match="covers"):
        build_household({"household": {"members": [MAN, WOMAN]},
                         "health": [{"policy": typed(1000)}]})
    with pytest.raises(BadRequest, match="not members"):
        build_household({"household": {"members": [MAN]},
                         "health": [{"policy": typed(1000), "covers": [3]}]})
    with pytest.raises(BadRequest, match="sum_insured"):
        build_household({"household": {"members": [MAN]},
                         "health": [{"policy": {"typed": {"insurer": "x"}}}]})
    with pytest.raises(BadRequest, match="premium_frequency"):
        build_household({"household": {"members": [MAN]},
                         "life": [{"premium_frequency": "weekly"}]})


# ------------------------------------------------------------ metamorphic

FAMILY = [{"age": 52, "sex": "male", "relation": "self"},
          {"age": 47, "sex": "female", "relation": "spouse"},
          {"age": 9, "sex": "female", "relation": "daughter"}]


def _pays(body):
    return {(c["member_index"], c["key"]): c for c in body["underinsurance"]["claims"]}


@pytest.mark.parametrize("level", [1, 3])
def test_invariants_hold_on_every_claim(level):
    body = run(FAMILY, [{"id": "S", "policy": {"doc_id": "9b577e1226bbfde5"}, "covers": [0, 1],
                         "personal": {"sum_insured": 300000}},
                        {"id": "T", "policy": typed(200000, room_cap_pct=1, proportionate=True),
                         "covers": [0, 1, 2]}], price_level=level)
    for c in body["underinsurance"]["claims"]:
        assert 0 <= c["you_pay_low"] <= c["you_pay_high"] <= c["bill"]
        assert all(c["pays_low"] >= p["pays"] for p in c["policies"])
        assert c["pays_high"] <= c["bill"]
        assert c["you_pay_low"] == pytest.approx(c["bill"] - c["pays_high"])


def test_metamorphic_raising_a_sum_insured_never_raises_a_shortfall():
    def at(si):
        return _pays(run(FAMILY, [{"id": "S", "policy": {"doc_id": "9b577e1226bbfde5"},
                                   "covers": [0, 1, 2], "personal": {"sum_insured": si}}],
                         price_level=3))
    low, high = at(100000), at(1000000)
    for k in low:
        assert high[k]["you_pay_high"] <= low[k]["you_pay_high"] + 0.01, k
        assert high[k]["you_pay_low"] <= low[k]["you_pay_low"] + 0.01, k


def test_metamorphic_adding_a_policy_never_raises_a_shortfall_or_changes_the_others():
    one = [{"id": "S", "policy": {"doc_id": "9b577e1226bbfde5"}, "covers": [0, 1, 2],
            "personal": {"sum_insured": 200000}}]
    two = one + [{"id": "T", "policy": typed(150000, room_cap_pct=1), "covers": [0, 2]}]
    a, b = _pays(run(FAMILY, one, price_level=2)), _pays(run(FAMILY, two, price_level=2))
    for k in a:
        assert b[k]["you_pay_high"] <= a[k]["you_pay_high"] + 0.01, k
        assert b[k]["you_pay_low"] <= a[k]["you_pay_low"] + 0.01, k
        sa = {p["id"]: p["pays"] for p in a[k]["policies"]}
        sb = {p["id"]: p["pays"] for p in b[k]["policies"]}
        assert sb["S"] == sa["S"], k           # S alone does not depend on T


def test_metamorphic_policy_order_does_not_change_any_figure():
    hs = [{"id": "S", "policy": {"doc_id": "9b577e1226bbfde5"}, "covers": [0, 1],
           "personal": {"sum_insured": 200000}},
          {"id": "T", "policy": typed(150000), "covers": [1, 2]}]
    a = run(FAMILY, hs)["underinsurance"]["totals"]
    b = run(FAMILY, hs[::-1])["underinsurance"]["totals"]
    assert a == b


def test_metamorphic_a_higher_price_level_never_lowers_the_bill_or_the_shortfall():
    hs = [{"id": "S", "policy": typed(200000), "covers": [0, 1, 2]}]
    t = [run(FAMILY, hs, price_level=pl)["underinsurance"]["totals"] for pl in (1, 2, 3)]
    for lo, hi in zip(t, t[1:], strict=False):
        assert hi["basket_bill"] >= lo["basket_bill"]
        assert hi["basket_you_pay_high"] >= lo["basket_you_pay_high"]


def test_metamorphic_life_shortfall_moves_the_right_way():
    m = [{**MAN, "annual_income": 1000000}]
    def short(sa, mult):
        return run(m, life=[{"id": "L", "life_assured": 0, "sum_assured": sa}],
                   life_multiple=mult)["life_cover"]["members"][0]["shortfall"]
    assert short(2000000, 10) >= short(4000000, 10)
    assert short(2000000, 12) >= short(2000000, 10)


def test_sensitivity_only_when_the_price_level_is_not_given():
    hs = [{"id": "S", "policy": typed(200000), "covers": [0]}]
    assert [s["price_level"] for s in run([MAN], hs)["sensitivity"]] == [1, 2, 3]
    assert run([MAN], hs, price_level=2)["sensitivity"] == []
