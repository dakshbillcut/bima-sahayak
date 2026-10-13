"""V0 — the pre-admission estimate.

The feature's whole value is one number: what a room upgrade will actually cost
you, *before* you take the room. So the tests are about that number being right
and being honest about where it came from.

Metamorphic relations do most of the work here, because there is no gold answer
to compare against — the estimate is a projection, not a measurement. What can
be checked is that it behaves the way the policy's clauses say it must.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.adjudication import BadRequest  # noqa: E402
from bima.api.estimate import (  # noqa: E402
    BILL_SHAPE,
    TIER_MULTIPLIER,
    build_expected_bill,
    estimate,
    procedures,
    search,
)
from bima.api.router import dispatch  # noqa: E402

POLICY = {"sum_insured": 500000, "room_cap_pct": 1, "copay_pct": 10,
          "deductible": 0, "proportionate": True,
          "exclude_pharmacy": True, "exclude_consumables": True,
          "exclude_implant": True}


def est(**over) -> dict:
    body = {"policy": dict(POLICY), "procedure_cost": 150000,
            "procedure_name": "Appendicectomy", "city_tier": "tier1",
            "days": 4}
    body.update(over)
    return estimate(body)


# ------------------------------------------------------- published rates

def test_the_schedules_load_and_are_substantial():
    ps = procedures()
    assert len(ps) > 1000, "the CGHS and PMJAY schedules should give thousands"
    assert all(p.cost > 0 for p in ps)
    assert all(p.source for p in ps), "every rate must name its schedule"


def test_every_rate_carries_its_source_and_year():
    """Rule 5: never fabricate a number. A cost with no provenance is one
    nobody can check."""
    for hit in search("cataract", 5):
        assert hit["source"] and hit["year"]


def test_search_does_not_repeat_the_same_procedure_at_the_same_price():
    """The schedules repeat rows across pages; five identical lines is a worse
    answer than one."""
    hits = search("cataract", 20)
    keys = [(h["name"].lower(), h["cost"]) for h in hits]
    assert len(keys) == len(set(keys))


def test_a_one_character_query_is_refused():
    with pytest.raises(BadRequest, match="two characters"):
        search("c")


# --------------------------------------------------------- the estimate

def test_the_expected_bill_reconciles_to_the_procedure_cost():
    from decimal import Decimal
    lines = build_expected_bill(Decimal("100000"), Decimal("5000"), 4)
    room = sum(x["amount"] for x in lines if x["head"] == "room")
    rest = sum(x["amount"] for x in lines if x["head"] != "room")
    assert room == pytest.approx(20000)
    assert rest == pytest.approx(100000 * float(sum(s for _, s, _ in BILL_SHAPE)),
                                 rel=0.01)


def test_every_room_option_is_priced():
    r = est()
    assert len(r["options"]) == 5
    for o in r["options"]:
        assert o["bill"] > 0
        assert o["you_pay"] >= 0
        assert o["policy_pays"] >= 0
        assert o["bill"] == pytest.approx(o["policy_pays"] + o["you_pay"], abs=1)


def test_the_room_upgrade_cost_is_reported_and_is_the_headline():
    """The number the feature exists for."""
    r = est()
    assert r["upgrade_cost"] is not None
    at = next(o for o in r["options"] if o["multiple_of_entitlement"] == 1.0)
    up = next(o for o in r["options"] if o["multiple_of_entitlement"] == 2.0)
    assert r["upgrade_cost"] == pytest.approx(up["you_pay"] - at["you_pay"], abs=1)


def test_the_upgrade_costs_far_more_than_the_extra_room_rent():
    """The insight: the room charge is not the problem, the proportionate
    deduction it triggers is."""
    r = est()
    at = next(o for o in r["options"] if o["multiple_of_entitlement"] == 1.0)
    up = next(o for o in r["options"] if o["multiple_of_entitlement"] == 2.0)
    extra_rent = (up["room_rate_per_day"] - at["room_rate_per_day"]) * 4
    assert up["you_pay"] - at["you_pay"] > 2 * extra_rent
    assert up["proportionate_deduction"] > 0
    assert at["proportionate_deduction"] == 0


# ------------------------------------------------- metamorphic relations

def test_a_cheaper_room_never_increases_what_the_patient_pays():
    """The acceptance criterion from the plan. If this inverts, the advice the
    screen gives is backwards."""
    r = est()
    within = [o for o in r["options"] if o["within_entitlement"]]
    for a, b in zip(within, within[1:], strict=False):
        assert a["you_pay"] <= b["you_pay"] + 1, (
            f"{a['room']} costs more than {b['room']}")


def test_staying_at_or_below_entitlement_triggers_no_proportionate_deduction():
    r = est()
    for o in r["options"]:
        if o["within_entitlement"]:
            assert o["proportionate_deduction"] == 0, o["room"]


def test_a_higher_sum_insured_never_leaves_the_patient_worse_off_for_one_room():
    """Compared at the *same room rate*, not at 'your entitlement'.

    The first version of this test compared the entitlement option across two
    sum insureds and failed — correctly. The room cap is 1% of the sum insured,
    so a bigger policy entitles you to a dearer room; taking it means a bigger
    bill and a bigger co-pay. That is the policy working as written, not a
    regression. The relation that must hold is about more cover for the same
    treatment, so the room is held fixed.
    """
    low = est(policy={**POLICY, "sum_insured": 300000, "room_cap_pct": 2})
    high = est(policy={**POLICY, "sum_insured": 1000000, "room_cap_pct": 0.6})
    # 2% of 3L and 0.6% of 10L are both Rs 6,000/day.
    a = next(o for o in low["options"] if o["multiple_of_entitlement"] == 1.0)
    b = next(o for o in high["options"] if o["multiple_of_entitlement"] == 1.0)
    assert a["room_rate_per_day"] == b["room_rate_per_day"] == 6000
    assert b["you_pay"] <= a["you_pay"] + 1


def test_a_negative_procedure_cost_is_refused_not_silently_made_positive():
    """`-5` must not parse as 5. Stripping non-digits did exactly that, and a
    negative cost became a positive one that passed validation."""
    from bima.api.estimate import _money
    assert _money("-5") == -5
    assert _money("−5000") == -5000
    assert _money("Rs. 1,23,456") == 123456
    with pytest.raises(BadRequest, match="procedure_cost"):
        est(procedure_cost=-5)


def test_adding_a_co_pay_never_lowers_what_the_patient_pays():
    none = est(policy={**POLICY, "copay_pct": 0})
    some = est(policy={**POLICY, "copay_pct": 20})
    for a, b in zip(none["options"], some["options"], strict=True):
        assert b["you_pay"] >= a["you_pay"] - 1, a["room"]


def test_a_longer_stay_costs_at_least_as_much():
    short, long = est(days=2), est(days=8)
    assert long["options"][0]["bill"] > short["options"][0]["bill"]


def test_a_metro_estimate_is_at_least_a_tier2_estimate():
    metro, tier2 = est(city_tier="metro"), est(city_tier="tier2")
    assert (metro["procedure"]["adjusted_cost"]
            > tier2["procedure"]["adjusted_cost"])


# ------------------------------------------------------------- honesty

def test_the_assumptions_are_stated_including_the_one_we_invented():
    """The tier multiplier is ours, not a published figure, and the response
    must say so rather than implying CGHS publishes it."""
    r = est(city_tier="metro")
    text = " ".join(r["assumptions"]).lower()
    assert "our assumption" in text or "not a published" in text
    assert "multiplier" in text
    assert r["disclaimer"]
    assert "estimate, not a quotation" in r["disclaimer"].lower()


def test_the_tier_multipliers_are_ordered_as_a_reader_would_expect():
    assert (TIER_MULTIPLIER["metro"] > TIER_MULTIPLIER["tier1"]
            > TIER_MULTIPLIER["tier2"] > TIER_MULTIPLIER["tier3"])


def test_every_option_keeps_the_engine_s_clause_citations():
    r = est()
    for o in r["options"]:
        for step in o["steps"]:
            assert step["clause_id"], f"{o['room']}: {step['label']} has no clause"


# ---------------------------------------------------------- validation

@pytest.mark.parametrize("body,field", [
    ({"policy": {}}, "sum_insured"),
    ({"procedure_cost": 0}, "procedure_cost"),
    ({"procedure_cost": -5}, "procedure_cost"),
    ({"days": 0}, "days"),
    ({"days": 999}, "days"),
    ({"city_tier": "moon"}, "city_tier"),
])
def test_bad_input_is_refused_with_the_field_named(body, field):
    payload = {"policy": dict(POLICY), "procedure_cost": 150000, "days": 4}
    payload.update(body)
    if "policy" in body and not body["policy"]:
        payload["policy"] = {}
    with pytest.raises(BadRequest) as exc:
        estimate(payload)
    assert field in str(exc.value)


# ------------------------------------------------------------ endpoints

def test_the_estimate_endpoint_works():
    status, body = dispatch("POST", "/api/estimate", {
        "policy": POLICY, "procedure_cost": 150000, "days": 4,
        "procedure_name": "Appendicectomy", "city_tier": "metro"})
    assert status == 200
    assert body["best_for_you"]
    assert len(body["options"]) == 5


def test_the_procedures_endpoint_works():
    status, body = dispatch("POST", "/api/procedures",
                            {"query": "cataract", "limit": 5})
    assert status == 200
    assert 1 <= len(body["results"]) <= 5


def test_a_bad_estimate_request_is_a_400_not_a_500():
    status, body = dispatch("POST", "/api/estimate", {"policy": {}})
    assert status == 400
    assert body["kind"] == "bad_request"
