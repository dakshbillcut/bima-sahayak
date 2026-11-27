"""L10 additions to the A3 v3 prompted runner and analysis (reports/B2_design.md, amendment 2)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


runner = _load("run_a3_v3_prompted")
analysis = _load("analyse_a3_v3")


def test_pilot_sample_is_fixed_and_in_file_order():
    rows = [{"example_id": f"e{i}"} for i in range(500)]
    a = runner.pilot_sample(rows, 30)
    b = runner.pilot_sample(list(rows), 30)
    assert a == b
    assert len(a) == 30
    idx = [int(r["example_id"][1:]) for r in a]
    assert idx == sorted(idx)


def test_pilot_sample_changes_with_the_seed_and_keeps_small_sets_whole():
    rows = [{"example_id": f"e{i}"} for i in range(500)]
    assert runner.pilot_sample(rows, 30, seed=1) != runner.pilot_sample(rows, 30, seed=2)
    assert runner.pilot_sample(rows[:10], 30) == rows[:10]


def test_pass_k_counts_items_right_on_every_run():
    gold = np.array([0, 1, 2, 0])
    runs = [np.array([0, 1, 2, 1]), np.array([0, 1, 0, 1]), np.array([0, 1, 2, 0])]
    # item 0 and 1 right on all three; item 2 wrong once; item 3 wrong twice
    assert analysis.pass_k(gold, runs) == 0.5


def test_pass_k_counts_unparsed_as_wrong():
    gold = np.array([0, 1])
    runs = [np.array([0, -9]), np.array([0, 1])]
    assert analysis.pass_k(gold, runs) == 0.5


def test_pass_k_is_none_for_a_single_run():
    assert analysis.pass_k(np.array([0]), [np.array([0])]) is None


def test_choose_runs_takes_the_largest_count_that_fits_both_models():
    proj = _load_projection()
    assert proj.choose_runs({"s": 5.0, "o": 7.0}, 39.5) == 3
    assert proj.choose_runs({"s": 5.0, "o": 12.0}, 39.5) == 2
    assert proj.choose_runs({"s": 10.0, "o": 20.0}, 39.5) == 1
    assert proj.choose_runs({"s": 10.0, "o": 40.0}, 39.5) == 0


def _load_projection():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    return _load("project_a3_v3_frontier")
