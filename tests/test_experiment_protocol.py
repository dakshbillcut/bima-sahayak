"""Regression tests for the protocol bugs — the ones that produced a number.

Four of the nine silent bugs this project has hit were not in the acquisition
or the engine but in the *experimental protocol*: a split, a baseline, a
calibration fit, a relevance proxy, a seed. Every one of them raised nothing
and returned a figure good enough to publish.

They were fixed inside the bodies of ``run()`` and ``main()``, where no test
could reach them. This file exists because a fix that nothing can re-break on
purpose is not a fixed bug, it is a lucky one. Each fix is now a named
function and each function is pinned here.

    B2 accuracy 0.917      a single held-out split of four documents
    B2 majority baseline   inverted, scoring 0.812 by being wrong on purpose
    B2 ECE 0.0000          isotonic fitted on the set it was scored on
    B1 nDCG 0.72           a proxy marking 52.7% of the corpus relevant
    A3 ladder ordering     seed noise larger than the gap it was ranking
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.metrics import calibration_report, ladder_separation  # noqa: E402
from bima.models.outcome_prediction import (  # noqa: E402
    calibration_slice,
    grouped_document_folds,
    majority_probability,
)
from bima.models.retrieval import Doc, relevance  # noqa: E402

# --------------------------------------------------------------- B2: the split
#
# The health corpus is a handful of large PDF bundles. A single held-out split
# is therefore a split of documents, and the four documents one such split
# selected had base rates of 64%, 80%, 95% and 43%. An accuracy measured on
# one of those describes the draw.


def _grouped(n_docs: int, per_doc: int = 10):
    groups = np.array([f"doc{d}" for d in range(n_docs) for _ in range(per_doc)])
    y = np.array([(d + i) % 2 for d in range(n_docs) for i in range(per_doc)])
    return y, groups


def test_no_document_is_ever_in_both_halves_of_a_fold():
    """Leakage across a fold boundary is the whole reason for grouping.

    Awards from one bundle share a centre, a decade and a house style, so a
    model that has seen a document's siblings is not making a prediction, it
    is recalling one.
    """
    y, groups = _grouped(8)
    for tr_idx, te_idx in grouped_document_folds(y, groups, 5):
        assert set(groups[tr_idx]).isdisjoint(set(groups[te_idx]))


def test_every_example_is_scored_exactly_once_across_the_folds():
    """Out-of-fold prediction only means anything if the folds tile the data."""
    y, groups = _grouped(8)
    seen = np.zeros(len(y), dtype=int)
    for _, te_idx in grouped_document_folds(y, groups, 5):
        seen[te_idx] += 1
    assert (seen == 1).all()


def test_more_than_one_fold_even_when_documents_are_scarce():
    """The bug was a *single* split. Clamping to the document count must not
    quietly clamp all the way back down to one."""
    y, groups = _grouped(3)
    folds = grouped_document_folds(y, groups, 5)
    assert len(folds) >= 2, "one fold is the single held-out split all over again"
    assert len(folds) <= 3, "cannot make more folds than there are documents"


# ------------------------------------------------------------ B2: the baseline
#
# The majority baseline scored 0.812 — respectable, and higher than it had any
# right to be — because it predicted the opposite of the class it had learned.


def test_majority_baseline_predicts_the_class_it_actually_saw_most():
    assert majority_probability(np.array([1] * 8 + [0] * 2)) == 1.0
    assert majority_probability(np.array([0] * 8 + [1] * 2)) == 0.0, (
        "inverted: the baseline is predicting the minority class"
    )


def test_the_baseline_is_never_worse_than_the_coin_on_its_own_distribution():
    """The property that catches every inversion, not just the one form of it.

    ``max(p, 1 - p)`` and ``p if p else 1 - p`` both look like they normalise
    the baseline and both flip it in one direction only, which is why the bug
    survived a reading. A constant predictor of the majority class scores at
    least the base rate, in both directions, always.
    """
    for positive_rate in (0.05, 0.2, 0.5, 0.8, 0.95):
        y = (np.arange(100) < positive_rate * 100).astype(int)
        prediction = int(majority_probability(y) >= 0.5)
        accuracy = float((np.full(len(y), prediction) == y).mean())
        assert accuracy >= 0.5, f"baseline below chance at base rate {positive_rate}"


def test_the_baseline_stays_a_hard_classifier():
    """Its confidence is 1.0 by design, which is what makes its ECE readable.

    If this ever starts returning the base rate instead, the baseline becomes
    well-calibrated for free and stops being the control it is there to be.
    """
    assert majority_probability(np.array([1] * 7 + [0] * 3)) in (0.0, 1.0)


# ---------------------------------------------------------- B2: the calibrator


def test_the_calibrator_never_sees_the_rows_it_will_be_scored_on():
    y, groups = _grouped(8)
    tr_idx = np.array([i for i in range(len(y)) if groups[i] != "doc7"])

    fit_idx, cal_idx = calibration_slice(tr_idx, groups)

    assert len(cal_idx) > 0
    assert set(fit_idx.tolist()).isdisjoint(set(cal_idx.tolist()))
    assert set(groups[fit_idx]).isdisjoint(set(groups[cal_idx])), (
        "the calibration slice shares a document with the fitting slice"
    )
    assert set(fit_idx.tolist()) | set(cal_idx.tolist()) == set(tr_idx.tolist())
    assert "doc7" not in set(groups[cal_idx]), "the calibrator reached the test fold"


def test_a_single_document_fold_calibrates_on_nothing_rather_than_on_itself():
    """There is no honest slice to take, and taking a dishonest one is the bug."""
    groups = np.array(["only"] * 10)
    fit_idx, cal_idx = calibration_slice(np.arange(10), groups)
    assert len(cal_idx) == 0
    assert len(fit_idx) == 10


def test_fitting_the_calibrator_on_the_scored_rows_manufactures_perfect_calibration():
    """Why the slice exists, written as the impossible number it produced.

    This is the shape of the original bug rather than a call into the fixed
    code: isotonic regression fitted on the predictions it is then scored on
    is a lookup table. It maps a constant predictor onto the test fold's own
    base rate, so stated confidence equals observed accuracy by construction
    and ECE comes out at 0.0000 — for every arm, the majority baseline
    included. A constant predictor cannot be perfectly calibrated. That
    impossibility is what the held-out slice buys, and the contrast below is
    what would be lost if someone ever "simplified" it away.
    """
    from sklearn.isotonic import IsotonicRegression

    rng = np.random.default_rng(7)
    calibration_y = (rng.random(300) < 0.60).astype(int)   # one document, 60% allowed
    evaluation_y = (rng.random(300) < 0.95).astype(int)    # another, 95% allowed
    stated = 0.80                                          # a constant predictor

    leaked = IsotonicRegression(out_of_bounds="clip").fit(
        np.full(len(evaluation_y), stated), evaluation_y,
    ).predict(np.full(len(evaluation_y), stated))

    honest = IsotonicRegression(out_of_bounds="clip").fit(
        np.full(len(calibration_y), stated), calibration_y,
    ).predict(np.full(len(evaluation_y), stated))

    def ece(probabilities: np.ndarray) -> float:
        predicted = (probabilities >= 0.5).astype(int)
        confidence = np.where(predicted == 1, probabilities, 1 - probabilities)
        return calibration_report(
            confidence.tolist(), (predicted == evaluation_y).tolist()
        ).ece

    assert ece(leaked) < 0.01, "the leak is supposed to look perfect"
    assert ece(honest) > 0.05, "the honest fit is supposed to show the gap"


# ------------------------------------------------------------ B1: the relevance
#
# nDCG@10 of 0.72 looked like a working retriever. It was a proxy under which
# 52.7% of the corpus was relevant to the average query, and at that density
# nDCG stops discriminating: shuffling the corpus scores well.


def _doc(award_id: str, *grounds: str) -> Doc:
    return Doc(award_id=award_id, text=" ".join(grounds),
               grounds=frozenset(grounds), outcome="allowed",
               source_doc="bundle.pdf")


def test_one_shared_ground_out_of_several_is_not_a_precedent():
    query = _doc("q", "pre_existing_disease", "non_disclosure")
    other = _doc("d", "pre_existing_disease", "delay_in_intimation", "policy_lapse")
    assert relevance(query, other) == 0, (
        "any-shared-ground is the proxy that marked half the corpus relevant"
    )


def test_identical_ground_sets_score_the_top_grade():
    query = _doc("q", "pre_existing_disease", "non_disclosure")
    assert relevance(query, _doc("d", "non_disclosure", "pre_existing_disease")) == 2


def test_substantial_overlap_earns_partial_credit():
    """Set identity was the other wrong answer: it makes a {PED} award
    irrelevant to a {PED, non-disclosure} one, which no lawyer would accept."""
    query = _doc("q", "pre_existing_disease", "non_disclosure")
    assert relevance(query, _doc("d", "pre_existing_disease")) == 1


def test_an_award_pleading_nothing_is_relevant_to_nothing():
    query = _doc("q", "pre_existing_disease")
    assert relevance(query, _doc("d")) == 0
    assert relevance(_doc("q2"), query) == 0


def test_the_graded_proxy_is_an_order_of_magnitude_sparser_than_any_shared_ground():
    """The density itself, on a corpus constructed so the arithmetic is exact.

    Every two-element subset of an eight-ground vocabulary, once each: 28
    documents. Under any-shared-ground a query matches every document touching
    either of its grounds — 13 of 28. Under the graded proxy a two-element set
    can only reach Jaccard 0.5 by being identical, so it matches 1 of 28.
    """
    from itertools import combinations

    vocabulary = [f"ground_{i}" for i in range(8)]
    corpus = [_doc(f"d{i}", *pair)
              for i, pair in enumerate(combinations(vocabulary, 2))]
    assert len(corpus) == 28

    query = corpus[0]
    graded = sum(1 for d in corpus if relevance(query, d) > 0) / len(corpus)
    any_shared = sum(1 for d in corpus if query.grounds & d.grounds) / len(corpus)

    assert any_shared == pytest.approx(13 / 28)
    assert graded == pytest.approx(1 / 28)
    assert graded < 0.10, "back to a density at which nDCG cannot discriminate"


# ------------------------------------------------------- A3: the ladder ordering
#
# The ladder was reported in rung order — BERT, LegalBERT, InLegalBERT,
# +ContractNLI — from a single seed. On three seeds the within-model spread
# was as large as the gap it was ranking.


def test_a_gap_smaller_than_the_seed_noise_does_not_separate():
    scores = {
        "bert": [0.770, 0.810, 0.740],      # sd ~0.029
        "legalbert": [0.780, 0.800, 0.755],
        "inlegalbert": [0.790, 0.775, 0.800],
    }
    result = ladder_separation(scores)
    assert result.max_within_sd >= result.between_gap
    assert result.separates is False


def test_a_gap_well_clear_of_the_seed_noise_does_separate():
    scores = {
        "bert": [0.600, 0.604, 0.602],
        "inlegalbert": [0.800, 0.803, 0.799],
    }
    result = ladder_separation(scores)
    assert result.separates is True
    assert result.between_gap > result.max_within_sd


def test_a_single_seed_model_does_not_get_counted_as_noiseless():
    """Its standard deviation is 0 only because it was never re-run.

    Averaging that in, or letting it set the maximum, is how a ladder claims
    to have separated on the strength of an experiment nobody repeated.
    """
    scores = {"noisy": [0.70, 0.80], "ran_once": [0.75]}
    result = ladder_separation(scores)
    assert result.n_models_with_repeats == 1
    assert result.max_within_sd == pytest.approx(0.05)


def test_with_no_repeated_run_separation_is_unproven_not_established():
    result = ladder_separation({"a": [0.60], "b": [0.90]})
    assert result.n_models_with_repeats == 0
    assert result.separates is False, (
        "a large gap and no noise estimate is exactly the single-seed ladder"
    )
