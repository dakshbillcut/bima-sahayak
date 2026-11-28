"""scripts/review_b3_stats.py: the McNemar family and the arm table, on hand-made rows."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("review_b3_stats",
                                                  ROOT / "scripts" / "review_b3_stats.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_mcnemar_family_exact_binomial_and_bh():
    m = _mod()
    # A right / B wrong on 5 claims, never the reverse: exact two-sided p = 2 * 0.5**5.
    a = {f"c{i}": True for i in range(10)}
    b = {f"c{i}": i >= 5 for i in range(10)}
    same = {f"c{i}": True for i in range(10)}
    rows = m.mcnemar_family([("a v b", a, b), ("a v a", a, same)])
    first, second = rows
    assert (first["a_right_b_wrong"], first["a_wrong_b_right"]) == (5, 0)
    assert first["p_raw"] == pytest.approx(0.0625)
    assert first["diff"] == pytest.approx(0.5)
    assert second["p_raw"] == 1.0
    # BH over two tests: the smaller p is multiplied by 2.
    assert first["p_bh"] == pytest.approx(0.125)
    assert first["family_size"] == 2
    assert not first["significant_bh"]


def test_arm_table_cost_per_claim_and_wilson():
    m = _mod()
    rows = [{"model": "x", "method": "pal", "exact": i < 3, "abs_err": 0.0 if i < 3 else 10.0,
             "catastrophic": i == 3, "cost": 0.01} for i in range(4)]
    t = m.arm_table(rows)["x|pal"]
    assert (t["n"], t["exact"], t["catastrophic"]) == (4, 3, 1)
    assert t["rate"] == 0.75
    assert t["mae_rupees"] == 2.5
    assert t["cost_per_claim_usd"] == pytest.approx(0.01)
    assert t["ci"][0] < 0.75 < t["ci"][1]
