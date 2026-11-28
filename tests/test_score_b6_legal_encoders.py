"""RENC scorer helpers: seed averaging, binarising and the paired macro/micro difference (hand-made)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("score_b6_legal_encoders",
                                               ROOT / "scripts" / "score_b6_legal_encoders.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def _rec(seed, preds):
    return {"seed": seed, "flags": ["a", "b"], "gold_predictions": preds}


def test_mean_probs_averages_seeds():
    m = mod.mean_probs([_rec(0, {"t1": [0.2, 0.9], "t2": [0.6, 0.0]}),
                        _rec(1, {"t1": [0.6, 0.5], "t2": [0.2, 0.4]})])
    assert m["t1"] == pytest.approx([0.4, 0.7])
    assert m["t2"] == pytest.approx([0.4, 0.2])


def test_mean_probs_rejects_duplicate_seed_and_text_mismatch():
    with pytest.raises(ValueError):
        mod.mean_probs([_rec(0, {"t1": [0, 0]}), _rec(0, {"t1": [0, 0]})])
    with pytest.raises(ValueError):
        mod.mean_probs([_rec(0, {"t1": [0, 0]}), _rec(1, {"t2": [0, 0]})])


def test_binarise_cut_is_inclusive():
    assert mod.binarise({"t": [0.5, 0.4999]}, ["a", "b"], 0.5) == {"t": {"a": 1, "b": 0}}


def test_paired_diff_by_hand():
    # Flag a: gold 1,1,0,0. Arm A predicts 1,1,0,0 (F1 1.0); arm B predicts 1,0,1,0 (TP1 FP1 FN1, F1 0.5).
    rows = [{"text_id": f"t{i}", "labels": {"a": g}} for i, g in enumerate([1, 1, 0, 0])]
    pa = {f"t{i}": {"a": p} for i, p in enumerate([1, 1, 0, 0])}
    pb = {f"t{i}": {"a": p} for i, p in enumerate([1, 0, 1, 0])}
    cboot = mod.sg.Boot([r["text_id"] for r in rows], n_boot=200)
    d = mod.paired_diff(pa, pb, rows, lambda r: r["labels"], ["a"], cboot)
    assert d["macro_f1_diff"] == 0.5 and d["micro_f1_diff"] == 0.5
    lo, hi = d["macro_f1_diff_ci"]
    assert 0.0 <= lo <= 0.5 <= hi <= 1.0
    same = mod.paired_diff(pa, pa, rows, lambda r: r["labels"], ["a"], cboot)
    assert same["macro_f1_diff"] == 0.0 and same["macro_f1_diff_ci"] == [0.0, 0.0]
