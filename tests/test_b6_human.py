"""B6 / C4 evaluation helpers (reports/B6_dicey_terms.md §1.1 and §2): known answers."""
from __future__ import annotations

import math

import pytest

from bima.eval.b6_human import (
    choose_threshold,
    cohen_kappa,
    f1_of,
    grouped_folds,
    interim_gold,
    macro_flag_set,
    oof_predictions,
    prf,
    weighted_precision,
)

FL = ["ambiguous", "discretionary", "conflicting"]


def _lab(**kw):
    base = dict.fromkeys(FL + ["not_a_clause"], 0)
    base.update(kw)
    return base


# ------------------------------------------------------------------ kappa

def test_kappa_known_value():
    # 2x2 table: both 1 = 20, a only = 5, b only = 10, both 0 = 15 (n 50)
    a = [1] * 20 + [1] * 5 + [0] * 10 + [0] * 15
    b = [1] * 20 + [0] * 5 + [1] * 10 + [0] * 15
    po = 35 / 50
    pe = (25 / 50) * (30 / 50) + (25 / 50) * (20 / 50)
    assert cohen_kappa(a, b) == pytest.approx((po - pe) / (1 - pe))


def test_kappa_undefined_when_both_constant():
    assert cohen_kappa([0, 0, 0], [0, 0, 0]) is None
    assert cohen_kappa([], []) is None


def test_kappa_perfect_and_chance():
    assert cohen_kappa([1, 0, 1, 0], [1, 0, 1, 0]) == pytest.approx(1.0)
    assert cohen_kappa([1, 1, 0, 0], [1, 0, 1, 0]) == pytest.approx(0.0)


# ------------------------------------------------------------- interim gold

def test_interim_gold_excludes_only_the_disputed_flag():
    a = {"x": _lab(ambiguous=1, discretionary=1)}
    b = {"x": _lab(ambiguous=0, discretionary=1)}
    g = interim_gold(a, b, FL)["x"]
    assert g["labels"] == {"discretionary": 1, "conflicting": 0}
    assert g["excluded"] == ["ambiguous"]
    assert g["not_a_clause"] is False


def test_interim_gold_drops_a_clause_either_person_called_not_a_clause():
    a = {"x": _lab(not_a_clause=1)}
    b = {"x": _lab(discretionary=1)}
    g = interim_gold(a, b, FL)["x"]
    assert g["not_a_clause"] is True and g["labels"] == {}


def test_adjudicated_values_settle_disagreements_and_blank_stays_open():
    a = {"x": _lab(ambiguous=1, discretionary=1), "y": _lab(ambiguous=1)}
    b = {"x": _lab(ambiguous=0, discretionary=0), "y": _lab()}
    adj = {"x": {"ambiguous": 1, "discretionary": None}}
    g = interim_gold(a, b, FL, adjudicated=adj)
    assert g["x"]["labels"]["ambiguous"] == 1 and g["x"]["excluded"] == ["discretionary"]
    assert g["y"]["excluded"] == ["ambiguous"]


def test_adjudication_can_settle_not_a_clause():
    a = {"x": _lab(not_a_clause=1)}
    b = {"x": _lab(discretionary=1)}
    adj = {"x": {"not_a_clause": 0, "discretionary": 1, "ambiguous": 0, "conflicting": 0}}
    g = interim_gold(a, b, FL, adjudicated=adj)["x"]
    assert g["not_a_clause"] is False and g["labels"]["discretionary"] == 1


def test_single_annotator_gold_is_their_labels_without_not_a_clause():
    a = {"x": _lab(ambiguous=1), "z": _lab(not_a_clause=1)}
    g = interim_gold(a, a, FL)
    assert g["x"]["labels"]["ambiguous"] == 1 and g["z"]["not_a_clause"] is True


# ------------------------------------------------------------------ metrics

def test_f1_rules():
    assert f1_of(2, 1, 1) == pytest.approx(4 / 6)
    assert f1_of(0, 3, 0) == 0.0
    assert f1_of(0, 0, 0) is None


def test_prf_counts_and_wilson():
    pairs = [(1, 1)] * 8 + [(0, 1)] * 2 + [(1, 0)] * 2 + [(0, 0)] * 10
    r = prf(pairs)
    assert (r["tp"], r["fp"], r["fn"], r["positives"], r["predicted"]) == (8, 2, 2, 10, 10)
    assert r["precision"] == 0.8 and r["recall"] == 0.8 and r["f1"] == 0.8
    lo, hi = r["precision_ci"]
    assert lo < 0.8 < hi


def test_macro_flag_set_drops_conflicting_under_five_positives_only():
    pos = {"ambiguous": 3, "discretionary": 0, "conflicting": 4, "undefined_term": 1}
    assert macro_flag_set(pos) == ["ambiguous", "undefined_term"]
    pos["conflicting"] = 5
    assert macro_flag_set(pos) == ["ambiguous", "conflicting", "undefined_term"]


# --------------------------------------------------------------- thresholds

def test_threshold_is_the_lowest_meeting_target_with_enough_predictions():
    # 10 clauses at 0.9 (8 positive), 5 at 0.6 (all negative), 5 at 0.3
    pairs = [(0.9, 1)] * 8 + [(0.9, 0)] * 2 + [(0.6, 0)] * 5 + [(0.3, 1)] * 5
    assert choose_threshold(pairs, 0.8, 10) == pytest.approx(0.61)
    assert choose_threshold(pairs, 0.8, 11) is None       # only 10 clauses reach 0.8 precision


def test_threshold_none_when_never_precise():
    assert choose_threshold([(0.9, 0)] * 20, 0.8, 10) is None


def test_grouped_folds_keep_documents_together_and_are_deterministic():
    docs = [f"d{i % 7}" for i in range(40)]
    f1 = grouped_folds(docs, 5, seed=1)
    assert f1 == grouped_folds(docs, 5, seed=1)
    for d in set(docs):
        assert len({f1[i] for i, x in enumerate(docs) if x == d}) == 1
    assert set(f1) == set(range(5))


def test_oof_uses_only_the_other_folds():
    # fold 0 alone would choose a threshold; folds 1-4 have no precise threshold -> fold 0 gets none
    probs = [0.9] * 10 + [0.9] * 40
    gold = [1] * 10 + [0] * 40
    folds = [0] * 10 + [1, 2, 3, 4] * 10
    pred, chosen = oof_predictions(probs, gold, folds, 0.8, 10)
    assert chosen[0] is None and pred[:10] == [0] * 10


def test_weighted_precision():
    # stratum A weight 1: 1 TP of 2 predicted; stratum B weight 9: 1 TP of 1 predicted
    pred = [1, 1, 1]
    gold = [1, 0, 1]
    w = [1, 1, 9]
    assert weighted_precision(pred, gold, w) == pytest.approx(10 / 11)
    assert math.isnan(weighted_precision([0, 0], [1, 1], [1, 1]))


# ------------------------------------------------- F1 everywhere (owner, 27 Nov)

def test_positive_agreement_is_f1_of_one_person_against_the_other():
    from bima.eval.b6_human import positive_agreement
    a = [1, 1, 1, 0, 0, 1]          # reference
    b = [1, 1, 0, 1, 0, 0]
    r = positive_agreement(a, b)
    assert (r["tp"], r["fp"], r["fn"]) == (2, 1, 2)
    assert r["f1"] == pytest.approx(2 * 2 / (2 * 2 + 1 + 2), abs=1e-4)
    assert positive_agreement(b, a)["f1"] == r["f1"]          # symmetric


def test_averages_hand_made():
    from bima.eval.b6_human import averages
    counts = {"x": (8, 2, 2), "y": (1, 1, 4), "z": (1, 0, 1)}     # positives 10, 5, 2
    r = averages(counts, min_positives=5)
    assert r["flags"] == ["x", "y"] and r["listed_separately"] == ["z"]
    fx, fy = 16 / 20, 2 / 7
    assert r["macro_f1"] == pytest.approx((fx + fy) / 2, abs=1e-4)
    assert r["weighted_f1"] == pytest.approx((10 * fx + 5 * fy) / 15, abs=1e-4)
    assert r["micro_f1"] == pytest.approx(2 * 9 / (2 * 9 + 3 + 6), abs=1e-4)
    assert r["micro_counts"] == {"tp": 9, "fp": 3, "fn": 6}


def test_clause_bootstrap_interval_contains_the_point_and_is_reproducible():
    from bima.eval.b6_human import bootstrap_f1
    gold = [1] * 10 + [0] * 30
    pred = [1] * 8 + [0] * 2 + [1] * 2 + [0] * 28
    ci = bootstrap_f1(gold, pred, n_boot=1000, seed=1)
    assert ci == bootstrap_f1(gold, pred, n_boot=1000, seed=1)
    assert ci[0] < 0.8 < ci[1]
