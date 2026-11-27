"""The F1 computation in scripts/eval_claim_number.py, on a hand-made example."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from bima.claims.settlement import ClaimNumber

SPEC = importlib.util.spec_from_file_location(
    "eval_claim_number", Path(__file__).resolve().parents[1] / "scripts" / "eval_claim_number.py")
ev = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ev)


def test_prf_from_counts_by_hand():
    # 8 right, 1 read where there was none, 2 wrong values, 3 missed:
    # tp 8, fp 1 + 2 = 3, fn 2 + 3 = 5. P 8/11, R 8/13, F1 16/24.
    m = ev.prf(8, 3, 5)
    assert m["precision"] == 8 / 11
    assert m["recall"] == 8 / 13
    assert m["f1"] == 16 / 24


def test_empty_denominators_are_none_not_zero():
    assert ev.prf(0, 0, 0) == {"tp": 0, "fp": 0, "fn": 0, "precision": None,
                               "recall": None, "f1": None}


def test_scoring_one_letter():
    found = ClaimNumber("found", "CL/1")
    assert ev.score("CL/1", found) == (1, 0, 0)
    assert ev.score("cl/1", found) == (1, 0, 0)
    assert ev.score("CL/2", found) == (0, 1, 1)           # wrong value: FP and FN
    assert ev.score(None, found) == (0, 1, 0)
    assert ev.score("CL/1", ClaimNumber("not_found")) == (0, 0, 1)
    assert ev.score("CL/1", ClaimNumber("ambiguous", candidates=("CL/1", "X/2"))) == (0, 0, 1)
    assert ev.score(None, ClaimNumber("not_found")) == (0, 0, 0)


def test_bootstrap_interval_contains_the_point_and_is_reproducible():
    rows = [(1, 0, 0)] * 8 + [(0, 1, 1)] * 2 + [(0, 0, 1)] * 3 + [(0, 1, 0)]
    a = ev.bootstrap(rows, seed=1, n=200)
    assert a == ev.bootstrap(rows, seed=1, n=200)
    point = ev.prf(*(sum(c) for c in zip(*rows, strict=True)))["f1"]
    lo, hi = a["f1"]
    assert lo <= point <= hi
