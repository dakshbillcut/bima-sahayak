"""bima.eval.f1 on a hand-made example (owner's "F1 everywhere", 27 Nov 2026)."""
from __future__ import annotations

import pytest

from bima.eval.f1 import Counts, f1_from_counts, f1_report, fmt_f1

# Two units (say, two policies), three classes (fields).
#   class A: u1 tp2 fp1 fn0 + u2 tp1 fp0 fn1 -> tp3 fp1 fn1 -> F1 = 6/8  = 0.75
#   class B: u1 tp0 fp2 fn1 + u2 tp1 fp0 fn1 -> tp1 fp2 fn2 -> F1 = 2/6  = 0.3333
#   class C: u2 tp1 fp0 fn0                  -> 1 positive (left out of the macro)
#   micro:   tp5 fp3 fn3 -> F1 = 10/16 = 0.625
#   macro over A, B:     (0.75 + 1/3) / 2         = 0.541667
#   weighted (pos 4, 3): (0.75*4 + (1/3)*3) / 7   = 4/7 = 0.571429
RECORDS = [
    ("u1", "A", 2, 1, 0), ("u2", "A", 1, 0, 1),
    ("u1", "B", 0, 2, 1), ("u2", "B", 1, 0, 1),
    ("u2", "C", 1, 0, 0),
]


def test_f1_from_counts_known_answers():
    assert f1_from_counts(3, 1, 1) == pytest.approx(0.75)
    assert f1_from_counts(0, 0, 0) is None            # nothing to score
    assert f1_from_counts(0, 3, 0) == 0.0             # predictions, all wrong
    with pytest.raises(ValueError):
        f1_from_counts(1, -1, 0)


def test_counts_not_from_rounded_p_and_r():
    # A4 after Excl02: 116 found of 117, 116 of 116 flagged right.
    c = Counts(tp=116, fp=0, fn=1)
    assert c.f1 == pytest.approx(232 / 233)
    # Rounded P = 1.00 and R = 0.99 would give 0.99497..., not 0.99571.
    assert round(c.f1, 4) == 0.9957
    assert Counts(0, 0, 0).precision is None and Counts(0, 0, 0).recall is None


def test_report_micro_macro_weighted_and_exclusions():
    r = f1_report(RECORDS, min_positives=2, seed=1, unit_name="policy")
    assert r["n_units"] == 2 and r["unit"] == "policy"
    assert (r["micro"]["tp"], r["micro"]["fp"], r["micro"]["fn"]) == (5, 3, 3)
    assert r["micro"]["f1"] == pytest.approx(0.625)
    assert r["micro"]["precision"] == pytest.approx(0.625)
    assert r["per_class"]["A"]["f1"] == pytest.approx(0.75)
    assert r["per_class"]["B"]["f1"] == pytest.approx(0.3333, abs=1e-4)
    assert r["macro"]["classes"] == ["A", "B"]
    assert r["macro"]["f1"] == pytest.approx(0.541667, abs=1e-4)
    assert r["weighted"]["f1"] == pytest.approx(4 / 7, abs=1e-4)
    assert r["excluded_from_macro"] == {"C": 1}


def test_default_threshold_is_five_positives():
    r = f1_report(RECORDS)
    assert r["min_positives"] == 5
    assert r["macro"] is None                          # no class reaches 5 positives
    assert r["excluded_from_macro"] == {"A": 4, "B": 3, "C": 1}
    assert r["micro"]["f1"] == pytest.approx(0.625)    # micro still reported


def test_bootstrap_resamples_units_not_rows():
    # One unit: every resample is that unit, so the interval is the point.
    one = [("u1", "A", 2, 1, 0), ("u1", "A", 1, 0, 1)]
    r = f1_report(one, seed=3)
    assert r["micro"]["f1_ci"] == [0.75, 0.75]
    # Identical units: every resample has the same F1 as the data.
    same = [(f"u{i}", "A", 3, 1, 1) for i in range(10)]
    assert f1_report(same, seed=3)["micro"]["f1_ci"] == [0.75, 0.75]


def test_interval_brackets_point_and_is_seeded():
    recs = [(f"u{i}", "A", i % 4, (i * 7) % 3, (i * 5) % 2) for i in range(30)]
    a = f1_report(recs, seed=11)
    b = f1_report(recs, seed=11)
    lo, hi = a["micro"]["f1_ci"]
    assert lo <= a["micro"]["f1"] <= hi and lo < hi
    assert a["micro"]["f1_ci"] == b["micro"]["f1_ci"]
    assert a["n_boot"] == 1000


def test_fmt():
    r = f1_report(RECORDS, min_positives=2)
    assert fmt_f1(r["micro"]).startswith("0.625 [")
    assert fmt_f1(r["micro"]).endswith("(TP 5, FP 3, FN 3)")
    assert fmt_f1(None) == "n/a"


def _score_f1():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "score_f1.py"
    spec = importlib.util.spec_from_file_location("score_f1", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_b7_line_matching_head_and_one_rupee():
    m = _score_f1().match_lines
    true = [("room", 6500.0, False), ("pharmacy", 1840.0, False),
            ("pharmacy", 1840.0, False), ("other", 100.0, True)]
    read = [("room", 6500.6),                   # within Rs 1: match
            ("pharmacy", 1840.0),               # one of the two equal lines
            ("pharmacy", 1842.0),               # Rs 2 off: no match
            ("consumables", 100.0)]             # non-payable, head differs
    strict = {h: (tp, fp, fn) for h, tp, fp, fn in m(true, read)}
    assert strict == {"room": (1, 0, 0), "pharmacy": (1, 1, 1),
                      "other": (0, 0, 1), "consumables": (0, 1, 0)}
    # Heads compared on payable lines only: the non-payable line matches on amount.
    assert m(true, read, heads_on_non_payable=False) == [("line", 3, 1, 1)]
    # One to one and the largest matching: 1001.4 can pair only with 1000.5, so
    # 1000.0 must take 999.4 (greedy "closest first" takes 1000.5 and strands 1001.4).
    t2 = [("doctor", 1000.0, False), ("doctor", 1001.4, False)]
    r2 = [("doctor", 1000.5), ("doctor", 999.4)]
    assert m(t2, r2) == [("doctor", 2, 0, 0)]
