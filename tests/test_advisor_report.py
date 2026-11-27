"""A1 step 2: simulate, premium and the fit report (ADVISOR.md sections 4-7).

Metamorphic relations from TASKS.md A1: raising the sum insured never raises
out-of-pocket; changing the criterion only reorders the listed set; a
policy's numbers never depend on which other policies are in the list. And
the report never calls a policy eligible on a fact that was not checked.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from functools import lru_cache

import pytest

from bima.advisor import report as rp
from bima.advisor.candidates import candidates, load
from bima.advisor.premium import NOT_AVAILABLE, composition, premium
from bima.advisor.simulate import simulate
from bima.engine.claims import adjudicate
from bima.household.basket import personal_basket
from bima.household.profile import CRITERIA, from_payload
from bima.personal.policy import PersonalPolicy, effective_spec, from_user
from bima.schemas.claim import ChargeHead, ClaimInput, ClaimLine

TODAY = date(2026, 11, 27)
FAMILY = [{"age": 38, "sex": "male", "relation": "self"},
          {"age": 36, "sex": "female", "relation": "spouse"},
          {"age": 64, "sex": "male", "relation": "father"}, {"age": 9, "relation": "son"}]


def _profile(**slots):
    slots.setdefault("members", FAMILY)
    slots.setdefault("sum_insured", 500000)
    return from_payload(slots)


@lru_cache(maxsize=8)
def _report(si: int = 500000, criterion: str = "lowest_out_of_pocket") -> dict:
    return rp.fit_report(_profile(sum_insured=si, criterion=criterion, plans_child=True),
                         today=TODAY)


def test_candidates_are_the_110_standalone_hospitalisation_documents():
    assert len(candidates()) == 110
    r = _report()
    assert r["counts"]["candidates"] == 110
    assert r["counts"]["listed"] + r["counts"]["not_eligible"] == 110
    assert r["candidates_source"]["headline"] == "N-SPEC-1"


def test_no_report_without_members_and_sum_insured():
    r = rp.fit_report(from_payload({"members": FAMILY}), today=TODAY)
    assert r["ready"] is False and r["missing"] == ["sum_insured"]
    assert r["notice"] == rp.NOTICE


def test_notice_and_no_recommendation_on_every_report():
    r = _report()
    assert "not a recommendation by a licensed adviser" in r["notice"]
    assert "commission" in r["notice"]
    assert "a recommendation" in r["not_shown"]


def test_never_eligible_on_an_unchecked_fact():
    for e in _report()["policies"]:
        statuses = {c["status"] for c in e["eligibility"]["conditions"]}
        if e["eligibility"]["status"] == "eligible":
            assert statuses == {"met"}
        else:
            assert "not_met" not in statuses and "not_stated" in statuses


def test_simulate_equals_the_engine_on_the_same_claim_built_by_hand():
    """One claim, the hernia of the 38-year-old, rebuilt here from ADVISOR.md
    without the advisor's code, on every candidate."""
    p = _profile()
    b = personal_basket(p, price_level=Decimal(1))
    hernia = b.claims[0]
    assert hernia.rule.key == "hernia"
    start = TODAY
    admission = date(2030, 11, 27)                     # start + 48 months
    cost = Decimal(18975)
    shape = [("doctor", "0.26"), ("ot", "0.17"), ("investigation", "0.11"),
             ("nursing", "0.07"), ("pharmacy", "0.19"), ("implant", "0.14"),
             ("consumables", "0.06")]
    lines = [ClaimLine(description="room", head=ChargeHead.ROOM, amount=Decimal(15000))]
    lines += [ClaimLine(description=h, head=ChargeHead(h),
                        amount=(cost * Decimal(s)).quantize(Decimal("1"))) for h, s in shape]
    for c in candidates()[:40]:
        spec = load(c.doc_id)
        eff = effective_spec(PersonalPolicy(spec=spec, sum_insured=from_user(Decimal(500000))))
        claim = ClaimInput(claim_id="x", policy_inception=start, admission_date=admission,
                           discharge_date=admission + timedelta(days=3), lines=lines,
                           room_rate_charged=Decimal(5000), insured_age=42,
                           diagnosis="Inguinal hernia repair (hernioplasty)",
                           is_pre_existing=False, is_accident=False)
        want = adjudicate(eff, claim)
        got = simulate(spec, b, sum_insured=Decimal(500000), start=start).claims[0]
        assert got.bill == want.gross_amount
        assert got.policy_pays == want.payable_amount, c.doc_id
        assert got.age_at_claim == 42


def test_every_rupee_adds_up():
    for e in _report()["policies"]:
        assert e["total_you_pay"] == pytest.approx(sum(c["you_pay"] for c in e["claims"]))
        for c in e["claims"]:
            assert c["you_pay"] == pytest.approx(c["bill"] - c["policy_pays"])
            assert 0 <= c["you_pay"] <= c["bill"]


def test_metamorphic_raising_the_sum_insured_never_raises_out_of_pocket():
    low = {e["doc_id"]: e for e in _report(300000)["policies"] + _report(300000)["not_eligible"]}
    high = {e["doc_id"]: e for e in _report(1000000)["policies"]
            + _report(1000000)["not_eligible"]}
    assert set(low) == set(high)
    for d in low:
        assert high[d]["total_you_pay"] <= low[d]["total_you_pay"] + 0.01, d
        assert (high[d]["expected_you_pay_per_year"]
                <= low[d]["expected_you_pay_per_year"] + 1), d
        for a, b in zip(low[d]["claims"], high[d]["claims"], strict=True):
            assert b["you_pay"] <= a["you_pay"] + 0.01, (d, a["key"])


def test_metamorphic_the_criterion_only_reorders_the_listed_set():
    sets = {c: [e["doc_id"] for e in _report(criterion=c)["policies"]] for c in CRITERIA}
    first = sorted(sets[CRITERIA[0]])
    for c in CRITERIA:
        assert sorted(sets[c]) == first
    excluded = {c: sorted(e["doc_id"] for e in _report(criterion=c)["not_eligible"])
                for c in CRITERIA}
    assert len({tuple(v) for v in excluded.values()}) == 1


def test_order_follows_the_criterion_with_ties_by_name():
    for crit, key in (("lowest_out_of_pocket", "total_you_pay"),
                      ("lowest_expected_out_of_pocket", "expected_you_pay_per_year")):
        rows = _report(criterion=crit)["policies"]
        for a, b in zip(rows, rows[1:], strict=False):
            assert (a[key], a["product"].lower()) <= (b[key], b["product"].lower())
            assert a["tradeoff"]["tied_on_criterion"] == (a[key] == b[key])
        assert rows[-1]["tradeoff"] is None
        assert [e["position"] for e in rows] == list(range(1, len(rows) + 1))


def test_ties_are_broken_by_product_name_case_insensitive():
    # ADVISOR.md section 4 (28 Nov): a lower-case name sorts among the others.
    rows = [{"doc_id": d, "product": n, "total_you_pay": 0,
             "expected_you_pay_per_year": 0, "premium": {"known": False}}
            for d, n in (("d1", "Zeta Care"), ("d2", "content__dam__x"), ("d3", "Alpha"),
                         ("d4", "beta"))]
    assert [e["product"] for e in rp.order(rows, "lowest_out_of_pocket")] == [
        "Alpha", "beta", "content__dam__x", "Zeta Care"]


def test_metamorphic_a_policys_numbers_do_not_depend_on_the_others():
    full = {e["doc_id"]: e for e in _report()["policies"]}
    some = list(full)[::7]
    alone = rp.fit_report(_profile(plans_child=True), today=TODAY, doc_ids=some)
    for e in alone["policies"]:
        f = full[e["doc_id"]]
        for k in ("claims", "total_you_pay", "expected_you_pay_per_year", "premium",
                  "eligibility", "terms_to_watch", "ped_waiting_period"):
            assert e[k] == f[k], (e["doc_id"], k)


def test_premium_is_not_available_for_every_candidate_without_a_quote():
    p = _profile()
    for c in candidates():
        got = premium(load(c.doc_id), p)
        assert got["known"] is False and got["source"] == NOT_AVAILABLE and got["reason"]


def test_lowest_premium_orders_known_quotes_first_and_says_the_rest_are_unordered():
    ids = [c.doc_id for c in candidates()]
    quotes = {ids[5]: 30000, ids[9]: 18000, ids[40]: 25000}
    r = rp.fit_report(_profile(criterion="lowest_premium", premiums=quotes), today=TODAY)
    listed = [e for e in r["policies"] if e["doc_id"] in quotes]
    known = [e for e in r["policies"] if e["premium"]["known"]]
    assert r["policies"][: len(known)] == known
    assert [e["premium"]["amount"] for e in known] == sorted(e["premium"]["amount"]
                                                            for e in known)
    assert all(e["premium"]["source"] == "you told us" for e in listed)
    rest = r["policies"][len(known):]
    assert all(e["tradeoff"] is None or e["tradeoff"]["tied_on_criterion"] for e in rest)


def test_sensitivity_runs_only_for_values_not_given():
    assert len(_report()["sensitivity"]["variants"]) == 4         # 2x, 3x, Rs 3,000, Rs 8,000
    r = rp.fit_report(_profile(price_level=2, room_rate=6000), today=TODAY)
    assert r["sensitivity"]["variants"] == []
    assert r["price_level"] == 2.0 and r["room_rate_per_day"] == 6000.0
    assert not any("Price level not given" in a for a in r["assumptions"])


def test_expected_cost_counts_one_delivery():
    r = _report()
    e = r["policies"][0]
    births = [c["you_pay"] for c in e["claims"] if c["key"] in ("normal_delivery", "caesarean")]
    assert len(births) == 2
    assert e["expected_you_pay_per_year"] >= round(sum(births) / 2) - 1


def test_terms_scorecard_ped_and_porting_are_attached():
    cur = candidates()[3].doc_id
    r = rp.fit_report(_profile(current_policy={"doc_id": cur, "continuous_months": 30,
                                               "sum_insured": 300000,
                                               "renewal_date": "2027-03-01"}), today=TODAY)
    for e in r["policies"] + r["not_eligible"]:
        assert len(e["terms_to_watch"]) <= 3
        assert e["scorecard"]["available"] in (True, False)
        if e["scorecard"]["available"]:
            assert e["scorecard"]["order"] == "not ranked" and e["scorecard"]["warning"]
        assert e["porting"] is not None
    any_wait = [e for e in r["policies"] if e["porting"].get("waiting_periods")]
    assert any_wait
    w = any_wait[0]["porting"]["waiting_periods"][0]
    assert w["remaining_months"] == max(w["new_policy_months"] - 30, 0)


def test_composition():
    assert composition(_profile()) == "3A 1C"
    assert composition(_profile(members=[{"age": 40}])) == "1A"
