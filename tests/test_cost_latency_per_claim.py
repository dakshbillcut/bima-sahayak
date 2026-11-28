"""Cost and latency per claim (review C3, addendum 1b): the pure helpers."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _mod(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cl = _mod("cost_latency_per_claim")


def _row(cid, pred, cost, out=10, thinking=0):
    return {"claim_id": cid, "pred": pred, "cost": cost, "in": 100, "out": out,
            "thinking": thinking, "visible_out": out - thinking, "truth": 0.0,
            "exact": False, "abs_err": None, "catastrophic": False, "error": None}


KEYS = {"a": {"v1": "100.00", "v2_wait": "0.00"}, "b": {"v1": "200.00", "v2_wait": "200.00"},
        "c": {"v1": "50.00", "v2_wait": "50.00"}, "d": {"v1": "0.00", "v2_wait": "0.00"}}


def test_arm_scores_each_reading_and_costs_per_claim():
    rows = [_row("a", 100.0, 0.01), _row("b", 200.5, 0.02), _row("c", 40.0, 0.03),
            _row("d", None, 0.04)]
    v1 = cl.arm(rows, KEYS, "v1")
    assert (v1["n"], v1["exact"]) == (4, 2)            # a exact, b within Rs 1
    assert v1["catastrophic"] == 2                      # c off by 20%, d unparsed
    assert v1["mae_rupees"] == pytest.approx((0 + 0.5 + 10) / 3)
    assert v1["cost_usd"] == pytest.approx(0.10)
    assert v1["cost_per_claim_usd"] == pytest.approx(0.025)
    assert v1["gap_to_engine_points"] == pytest.approx(50.0)
    w = cl.arm(rows, KEYS, "v2_wait")
    assert w["exact"] == 1                              # a now keyed 0.00
    assert w["catastrophic"] == 3


def test_tokens_per_claim():
    rows = [_row("a", 0.0, 0.0, out=30, thinking=10), _row("b", 200.0, 0.0, out=10)]
    t = cl.arm(rows, KEYS, "v2_wait")
    assert t["output_tokens_per_claim"] == pytest.approx(20.0)
    assert t["thinking_tokens_per_claim"] == pytest.approx(5.0)
    assert t["input_tokens_per_claim"] == pytest.approx(100.0)


def test_pal_effect_points_and_cost_multiple():
    pal = {"rate": 0.70, "cost_per_claim_usd": 0.0036}
    direct = {"rate": 0.08, "cost_per_claim_usd": 0.0006}
    e = cl.pal_effect(pal, direct)
    assert e["points"] == pytest.approx(62.0)
    assert e["cost_multiple"] == pytest.approx(6.0)


def test_timing_summary_uses_the_median_of_repeats():
    s = cl.timing_summary([[0.001, 0.003], [0.002, 0.004], [0.010, 0.020]])
    # per-repeat mean per claim: 0.002, 0.003, 0.015 -> median 0.003
    assert s["mean_seconds_per_claim_median_of_repeats"] == pytest.approx(0.003)
    assert s["repeats"] == 3 and s["claims"] == 2
    # each claim's median over repeats: 0.002 and 0.004; their median 0.003, max 0.004
    assert s["per_claim_median_seconds"] == pytest.approx(0.003)
    assert s["per_claim_max_seconds"] == pytest.approx(0.004)
