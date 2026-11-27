"""The fact lock's detection F1 (scripts/eval_factlock.py), on a hand-made example."""
from __future__ import annotations

import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "eval_factlock", Path(__file__).resolve().parents[1] / "scripts" / "eval_factlock.py")
ev = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ev)


def test_detection_f1_by_hand():
    # Type a: 9 of 10 caught; type b: 5 of 5; type c: 3 of 4 (fewer than 5
    # positives: out of the macro). 2 of 20 clean letters flagged: FP 2.
    out = ev.detection_f1({"a": (9, 10), "b": (5, 5), "c": (3, 4)}, 2, 20,
                          resamples=200)
    a, b, c = (out["per_type"][k] for k in "abc")
    assert (a["tp"], a["fp"], a["fn"]) == (9, 2, 1)
    assert a["f1"] == 18 / 21
    assert b["f1"] == 10 / 12
    assert c["f1"] == 6 / 9
    # Micro pools TP and FN, and counts the shared FP once: 17, 2, 2.
    assert (out["micro"]["tp"], out["micro"]["fp"], out["micro"]["fn"]) == (17, 2, 2)
    assert out["micro"]["f1"] == 34 / 38
    assert out["macro_f1"] == (18 / 21 + 10 / 12) / 2
    assert out["excluded_from_macro"] == ["c"]
    lo, hi = out["micro"]["f1_ci95"]
    assert lo <= out["micro"]["f1"] <= hi


def test_detection_f1_is_reproducible():
    args = ({"a": (9, 10)}, 1, 10)
    assert ev.detection_f1(*args, resamples=100) == ev.detection_f1(*args, resamples=100)
