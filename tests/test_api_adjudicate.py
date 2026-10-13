"""The adjudication endpoint: validation, engine agreement, and the gate.

Two things are being protected here.

**The API must not become a second engine.** Every figure it returns has to be
the engine's, unrounded and untransformed. A frontend that computes money is a
frontend that disagrees with the audit trail, and the audit trail is the point.

**Bad input must be refused, not absorbed.** The engine's correctness rests on
`absent()` meaning unknown; a request that omits a field must produce `absent()`
and never 0, because treating an unknown sum insured as 0 over-deducted on 87%
of real specs (silent bug 10).
"""
from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.adjudication import BadRequest, build_policy, run  # noqa: E402
from bima.api.router import dispatch  # noqa: E402

SCENARIOS = json.loads(
    (ROOT / "prototype" / "scenarios.json").read_text(encoding="utf-8"))
BY_ID = {s["id"]: s for s in SCENARIOS}


def payload(scenario_id: str, **over) -> dict:
    """A deep copy, always.

    A shallow `dict(s["claim"])` shares the `lines` list with the module-level
    SCENARIOS, so one test editing a line's head leaked into every later test
    and made an unrelated assertion fail. Tests that contaminate each other
    through a shared fixture pass for the wrong reason.
    """
    s = BY_ID[scenario_id]
    body = {"policy": deepcopy(s["policy"]), "claim": deepcopy(s["claim"])}
    body.update(over)
    return body


# ---------------------------------------------------------------- known answers

@pytest.mark.parametrize(
    "scenario_id,gross,payable",
    [("room_upgrade", 261000, 148275),
     ("within_entitlement", 241000, 212850),
     ("ped_repudiation", 71500, 0)])
def test_known_settlements(scenario_id, gross, payable):
    """Hand-checked figures from the demo script. If these move, the engine
    changed and DEMO_SCRIPT.md is now wrong."""
    r = run(payload(scenario_id))
    assert r["gross"] == pytest.approx(gross)
    assert r["payable"] == pytest.approx(payable)


def test_the_room_upgrade_largest_deduction_is_proportionate():
    """The demo's whole argument: the biggest number is not the room charge."""
    r = run(payload("room_upgrade"))
    biggest = max(r["steps"], key=lambda s: s["amount"])
    assert "proportionate" in biggest["label"].lower()
    assert biggest["amount"] == pytest.approx(71750)
    room = next(s for s in r["steps"] if "room rent" in s["label"].lower())
    assert biggest["amount"] > 3 * room["amount"]


def test_every_step_carries_a_clause():
    """Rule 2: every claim about a policy cites a clause or is labelled as not
    found. A deduction with no citation is not defensible to a claimant."""
    for s in SCENARIOS:
        r = run({"policy": s["policy"], "claim": s["claim"]})
        for step in r["steps"]:
            assert step["clause_id"], f"{s['id']}: {step['label']} has no clause"
            assert step["because"], f"{s['id']}: {step['label']} has no reason"


def test_steps_reconcile_to_the_payable():
    """gross - sum(deductions) == payable, exactly. If the running totals and
    the headline disagree, one of them is decoration."""
    for s in SCENARIOS:
        r = run({"policy": s["policy"], "claim": s["claim"]})
        if r["repudiation_grounds"]:
            continue
        assert r["gross"] - sum(x["amount"] for x in r["steps"]) == \
            pytest.approx(r["payable"], abs=0.01)
        assert r["steps"][-1]["running_total"] == pytest.approx(r["payable"], abs=0.01)


# ---------------------------------------------------------------------- the gate

def test_the_gate_never_flags_the_engines_own_answer():
    """Zero false alarms is the claim; a demo that flags its own engine on
    screen would refute it live."""
    for s in SCENARIOS:
        r = run({"policy": s["policy"], "claim": s["claim"]})
        assert not r["gate"]["flagged"], f"{s['id']}: {r['gate']['violations']}"
        assert not r["gate"]["engine_answer_flagged"]


@pytest.mark.parametrize("multiplier", [0.5, 0.9, 0.99])
def test_the_gate_catches_under_payment(multiplier):
    """The headline result: the old gate caught 0 of 704 of these."""
    base = run(payload("room_upgrade"))
    r = run(payload("room_upgrade", candidate=base["payable"] * multiplier))
    assert r["gate"]["flagged"]
    assert r["gate"]["violations"]


def test_the_gate_catches_payment_above_the_bill():
    base = run(payload("room_upgrade"))
    r = run(payload("room_upgrade", candidate=base["gross"] * 2))
    assert r["gate"]["flagged"]


def test_a_repudiated_claim_requires_exactly_zero():
    r = run(payload("ped_repudiation", candidate=50000))
    assert r["gate"]["repudiated"]
    assert r["gate"]["flagged"]
    assert r["gate"]["grounds"]


def test_interval_width_is_reported_even_when_wide():
    """A gate that proves 0 <= P <= bill has proved nothing, and the width is
    how that shows up rather than hiding behind a passing check."""
    r = run(payload("room_upgrade"))
    g = r["gate"]
    assert g["p_lo"] is not None and g["p_hi"] is not None
    assert g["p_lo"] <= r["payable"] <= g["p_hi"]
    assert 0 <= g["relative_width"] <= 1


# ------------------------------------------------------------------- validation

@pytest.mark.parametrize("mutate,expected", [
    ({"policy": {"sum_insured": 0}}, "sum_insured"),
    ({"policy": {"sum_insured": "five lakh"}}, "sum_insured"),
    ({"policy": {"sum_insured": 500000, "copay_pct": 150}}, "copay_pct"),
    ({"claim": {"lines": []}}, "lines"),
])
def test_bad_input_is_refused_with_the_field_named(mutate, expected):
    body = payload("room_upgrade")
    for section, fields in mutate.items():
        body[section].update(fields) if fields else body[section].clear()
        if section == "claim" and fields == {"lines": []}:
            body["claim"]["lines"] = []
    with pytest.raises(BadRequest) as exc:
        run(body)
    assert expected in str(exc.value)


def test_discharge_before_admission_is_refused():
    body = payload("room_upgrade")
    body["claim"]["discharge_date"] = "2024-06-01"
    with pytest.raises(BadRequest, match="discharge_date"):
        run(body)


def test_an_unknown_charge_head_is_refused_not_silently_mapped_to_other():
    """Silently remapping would change the proportionate-deduction exemption
    and move the settlement without telling anyone."""
    body = payload("room_upgrade")
    body["claim"]["lines"][0]["head"] = "surgeon"
    with pytest.raises(BadRequest, match="head"):
        run(body)


def test_a_missing_deductible_is_absent_not_zero():
    spec = build_policy({"sum_insured": 500000, "room_cap_pct": 1})
    assert spec.deductible.is_missing
    assert spec.co_pay.is_missing


def test_the_caller_cannot_declare_a_non_payable_item_payable():
    """Non-payable status comes from the IRDAI table, never from the request."""
    body = payload("room_upgrade")
    for line in body["claim"]["lines"]:
        line["non_payable"] = False
    r = run(body)
    gloves = next(x for x in r["lines"] if "Gloves" in x["description"])
    assert gloves["non_payable"] is True
    assert gloves["reason"]


# ----------------------------------------------------------------- the router

def test_dispatch_returns_400_for_bad_input_not_500():
    status, body = dispatch("POST", "/api/adjudicate", {"policy": {}, "claim": {}})
    assert status == 400
    assert body["kind"] == "bad_request"


def test_dispatch_404_lists_the_routes_it_knows():
    status, body = dispatch("GET", "/api/nope")
    assert status == 404
    assert any("/api/health" in r for r in body["routes"])


def test_dispatch_never_raises():
    """The demo must not die on one bad request."""
    for bad in [None, {}, {"policy": None}, {"claim": {"lines": "x"}},
                {"policy": {"sum_insured": float("nan")}}]:
        status, body = dispatch("POST", "/api/adjudicate", bad)
        assert status in (400, 500)
        assert "error" in body


def test_health_reports_capabilities_and_why():
    status, body = dispatch("GET", "/api/health")
    assert status == 200
    caps = body["capabilities"]
    assert caps["mode"] in ("offline", "online")
    assert caps["explanations"] in ("model", "template")
    if caps["mode"] == "offline":
        assert caps["reason"], "an unavailable capability must say why"
    assert "entailment" in body["models"]["loaded"] + body["models"]["missing"]


def test_scenarios_endpoint_matches_the_file():
    status, body = dispatch("GET", "/api/scenarios")
    assert status == 200
    assert [s["id"] for s in body["scenarios"]] == [s["id"] for s in SCENARIOS]
