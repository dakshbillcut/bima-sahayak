"""The review grid's arm cell, paired test and family correction on hand-made rows."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("b3_review_grid", ROOT / "scripts" / "b3_review_grid.py")
g = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g)


def row(cid, pred, truth, cost=0.01):
    return {"claim_id": cid, "pred": pred, "truth": truth, "stratum": "easy", "run": 0,
            "effort": "default", "model": "m", "method": "pal", "cost": cost, "error": None,
            "visible_out": 1, "thinking": 0}


def test_arm_cell_counts_exact_catastrophic_mae_and_cost_per_claim():
    keys = {k: {"v1": v} for k, v in {"a": "100.00", "b": "100.00", "c": "0.00",
                                       "d": "200.00"}.items()}
    rows = [row("a", 100.5, 100), row("b", 80.0, 100), row("c", 0.0, 0), row("d", None, 200)]
    c = g.arm_cell(rows, keys, "v1")
    assert (c["n"], c["exact"], c["catastrophic"], c["unparsed"]) == (4, 2, 2, 1)
    assert c["mae_rupees"] == pytest.approx((0.5 + 20 + 0) / 3, abs=0.01)
    assert c["cost_per_claim_usd"] == pytest.approx(0.01)
    assert c["ci"][0] < 0.5 < c["ci"][1]


def test_rescoring_uses_the_reading_not_the_stored_truth():
    keys = {"a": {"v1": "100.00", "v2_wait": "0.00"}}
    rows = [row("a", 0.0, 100)]
    assert g.arm_cell(rows, keys, "v1")["exact"] == 0
    assert g.arm_cell(rows, keys, "v2_wait")["exact"] == 1


def test_paired_counts_discordant_pairs_by_claim():
    a = [row("a", 1, 1), row("b", 1, 1), row("c", 9, 1)]
    b = [row("c", 1, 1), row("a", 9, 1), row("b", 1, 1)]
    keys = {k: {"v1": "1.00"} for k in "abc"}
    p = g.paired(a, b, keys, "v1")
    assert (p["n"], p["a_right_b_wrong"], p["a_wrong_b_right"], p["diff"]) == (3, 1, 1, 0.0)
    assert p["p_raw"] == pytest.approx(1.0)


def test_family_applies_bh_across_the_given_tests():
    tests = [{"p_raw": 0.01}, {"p_raw": 0.04}, {"p_raw": 0.03}]
    out = g.family(tests)
    assert [t["p_bh"] for t in out] == pytest.approx([0.03, 0.04, 0.04])
    assert all(t["family_size"] == 3 for t in out)
