"""Tests for the evaluation metrics.

These decide what gets reported in the paper, so an error here is worse than
a bug in a feature: it produces a wrong number that looks right.
"""
from __future__ import annotations

import pytest

from bima.eval.metrics import (
    bootstrap_ci,
    calibration_report,
    classification_report,
    mcnemar,
)


def test_perfect_predictions_score_one():
    y = ["A", "B", "C", "A"]
    r = classification_report(y, y, ["A", "B", "C"])
    assert r.accuracy == 1.0
    assert r.macro_f1 == 1.0


def test_macro_f1_punishes_ignoring_a_minority_class():
    """The reason macro-F1 is the headline metric and accuracy is not.

    A model that always answers the majority class scores well on accuracy
    and near zero on the classes anyone cares about.
    """
    y_true = ["MAJ"] * 8 + ["MIN"] * 2
    y_pred = ["MAJ"] * 10
    r = classification_report(y_true, y_pred, ["MAJ", "MIN"])
    assert r.accuracy == 0.8
    assert r.macro_f1 < 0.5
    assert r.per_class["MIN"]["f1"] == 0.0


def test_support_counts_are_gold_not_predicted():
    y_true = ["A", "A", "B"]
    y_pred = ["A", "B", "B"]
    r = classification_report(y_true, y_pred, ["A", "B"])
    assert r.support == {"A": 2, "B": 1}


def test_confusion_matrix_rows_are_gold():
    y_true = ["A", "A", "B"]
    y_pred = ["A", "B", "B"]
    r = classification_report(y_true, y_pred, ["A", "B"])
    assert r.confusion["A"] == {"A": 1, "B": 1}
    assert r.confusion["B"] == {"A": 0, "B": 1}


# ------------------------------------------------------------------ McNemar


def test_mcnemar_finds_no_difference_between_identical_models():
    y = ["A", "B"] * 20
    res = mcnemar(y, y, y)
    assert res.n_discordant == 0
    assert res.p_value == 1.0
    assert not res.significant


def test_mcnemar_detects_a_one_sided_difference():
    """A is right on every item B gets wrong, and never the reverse."""
    y_true = ["A"] * 30
    pred_a = ["A"] * 30
    pred_b = ["A"] * 10 + ["B"] * 20
    res = mcnemar(y_true, pred_a, pred_b)
    assert res.b == 20 and res.c == 0
    assert res.significant


def test_mcnemar_ignores_items_both_models_agree_on():
    """Concordant pairs carry no information about which model is better."""
    y_true = ["A"] * 100
    pred_a = ["A"] * 95 + ["B"] * 5
    pred_b = ["A"] * 95 + ["B"] * 5
    assert mcnemar(y_true, pred_a, pred_b).n_discordant == 0


def test_small_discordant_counts_use_the_exact_test():
    """Below 25 discordant pairs the chi-square approximation is unreliable,
    and a 5-vs-0 split must not be called significant on that basis alone."""
    y_true = ["A"] * 20
    pred_a = ["A"] * 20
    pred_b = ["A"] * 17 + ["B"] * 3
    res = mcnemar(y_true, pred_a, pred_b)
    assert res.n_discordant == 3
    assert res.p_value == pytest.approx(0.25, abs=1e-6)
    assert not res.significant


# --------------------------------------------------------------- calibration


def test_a_perfectly_calibrated_model_has_near_zero_ece():
    # 100 items at confidence 0.8, exactly 80 of them correct.
    conf = [0.8] * 100
    correct = [True] * 80 + [False] * 20
    r = calibration_report(conf, correct)
    assert r.ece < 0.01


def test_overconfidence_is_detected():
    """The headline B2 result: a model claiming 0.99 that is right half the time."""
    conf = [0.99] * 100
    correct = [True] * 50 + [False] * 50
    r = calibration_report(conf, correct)
    assert r.ece > 0.45
    assert r.brier > 0.4


def test_confidence_of_exactly_one_is_counted():
    """A bin boundary bug here silently drops every maximally-confident
    prediction, which is precisely the population that matters."""
    r = calibration_report([1.0] * 10, [False] * 10)
    assert r.n == 10
    assert sum(b["count"] for b in r.bins) == 10
    assert r.ece == pytest.approx(1.0)


def test_brier_score_rewards_hedging_when_uncertain():
    confident_wrong = calibration_report([0.95] * 10, [False] * 10).brier
    hedged_wrong = calibration_report([0.55] * 10, [False] * 10).brier
    assert hedged_wrong < confident_wrong


# ---------------------------------------------------------------- bootstrap


def test_bootstrap_ci_brackets_the_mean():
    values = [1.0] * 50 + [0.0] * 50
    mean, lo, hi = bootstrap_ci(values, n_boot=500)
    assert mean == pytest.approx(0.5, abs=1e-9)
    assert lo < mean < hi


def test_bootstrap_ci_is_tight_when_there_is_no_variance():
    mean, lo, hi = bootstrap_ci([0.7] * 40, n_boot=200)
    assert lo == pytest.approx(0.7) and hi == pytest.approx(0.7)


def test_bootstrap_is_deterministic_for_a_given_seed():
    values = [0.0, 1.0] * 25
    assert bootstrap_ci(values, seed=7) == bootstrap_ci(values, seed=7)
