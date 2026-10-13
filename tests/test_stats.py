"""The statistics module, pinned against textbook values and known failures.

Every number in Phase 2 flows through here, so an error in this file is an
error in every interval the paper reports. The tests fall into three groups:

  - agreement with published worked examples, where one exists;
  - the failure modes these estimators exist to avoid (Wald at the boundary,
    naive bootstrap under clustering, independent intervals on paired arms);
  - degenerate inputs, which must return NaN or a fragile flag rather than a
    confident number.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.stats import (  # noqa: E402
    benjamini_hochberg,
    cluster_bootstrap,
    design_effect,
    ece_equal_mass,
    ece_sweep,
    effective_n,
    mcnemar_correctness,
    mde_mcnemar,
    mde_paired_mean,
    mde_two_proportions,
    paired_bootstrap_diff,
    wilson,
)

# ------------------------------------------------------------------ Wilson


def test_wilson_matches_the_published_worked_example():
    """Wilson on 2 of 10 at 95% is [0.056682, 0.509838].

    Derived from the closed form rather than quoted from memory: my first
    expectation here was 0.5074, which is the continuity-corrected variant and
    not what this function computes. The test failed, which is what it is for.
    """
    iv = wilson(2, 10)
    assert iv.point == pytest.approx(0.2)
    assert iv.lo == pytest.approx(0.056682, abs=1e-6)
    assert iv.hi == pytest.approx(0.509838, abs=1e-6)


def test_wilson_keeps_width_at_the_boundary_where_wald_collapses():
    """The reason Wald is not used anywhere in this project.

    At 12 of 12 the Wald interval is [1.0, 1.0] — zero width — which would
    report A1's perfect deterministic arm as known with certainty from twelve
    claims. Wilson keeps a real lower bound.
    """
    iv = wilson(12, 12)
    assert iv.point == 1.0
    assert iv.hi == 1.0
    assert 0.70 < iv.lo < 0.78, "12/12 does not establish better than ~75%"
    assert iv.width > 0.2


def test_wilson_at_zero_successes_still_has_an_upper_bound():
    iv = wilson(0, 12)
    assert iv.lo == 0.0
    assert 0.20 < iv.hi < 0.30, "0/12 does not rule out a 25% true rate"


def test_wilson_never_leaves_the_unit_interval():
    for k in range(0, 13):
        iv = wilson(k, 12)
        assert 0.0 <= iv.lo <= iv.point <= iv.hi <= 1.0


def test_wilson_on_an_empty_sample_is_not_a_number():
    iv = wilson(0, 0)
    assert iv.fragile is True
    assert np.isnan(iv.point)


# --------------------------------------------------------------- bootstrap


def test_bootstrap_brackets_a_known_mean():
    rng = np.random.default_rng(0)
    x = rng.normal(5.0, 1.0, 400)
    iv = cluster_bootstrap(x, seed=1)
    assert iv.lo < 5.0 < iv.hi
    assert iv.point == pytest.approx(x.mean())


def test_clustering_widens_the_interval_it_should_widen():
    """The whole reason cluster bootstrap exists.

    Build data where every item in a cluster is identical, so the 300 rows
    carry only 10 clusters' worth of information. Treating the rows as
    independent produces an interval far too narrow to be honest.
    """
    rng = np.random.default_rng(3)
    cluster_means = rng.normal(0, 1, 10)
    values, clusters = [], []
    for c, mu in enumerate(cluster_means):
        values.extend([mu] * 30)
        clusters.extend([c] * 30)

    naive = cluster_bootstrap(values, None, seed=2)
    clustered = cluster_bootstrap(values, clusters, seed=2)

    assert clustered.width > naive.width * 3, (
        "ignoring clustering understates the interval by roughly sqrt(30)"
    )
    assert clustered.n_clusters == 10
    assert naive.n_clusters == 300


def test_too_few_clusters_is_flagged_fragile_not_silently_reported():
    """B1's 200 queries come from 4 documents. An interval built by resampling
    four things is an artefact of which four exist, and must say so."""
    values = list(range(200))
    clusters = [i % 4 for i in range(200)]
    iv = cluster_bootstrap(values, clusters, seed=0)
    assert iv.n_clusters == 4
    assert iv.fragile is True


def test_an_empty_sample_bootstraps_to_nan_rather_than_zero():
    iv = cluster_bootstrap([], None)
    assert np.isnan(iv.point) and iv.fragile


# ------------------------------------------------------------------ paired


def test_paired_difference_is_tighter_than_two_marginals_when_items_are_shared():
    """Why every comparison in Phase 2 is a paired difference.

    Two arms that both track a strongly varying item difficulty have wide
    marginal intervals, and a difference that is nearly constant. Comparing the
    marginals would call this uncertain; it is not.
    """
    rng = np.random.default_rng(7)
    difficulty = rng.normal(0, 10, 60)
    a = difficulty + rng.normal(0, 0.2, 60)
    b = difficulty + rng.normal(0, 0.2, 60) + 1.0

    diff = paired_bootstrap_diff(b, a, seed=1)
    marg_a = cluster_bootstrap(a, seed=1)
    marg_b = cluster_bootstrap(b, seed=1)

    assert marg_a.lo < marg_b.point < marg_a.hi, "marginals overlap heavily"
    assert diff.lo > 0, "yet the paired difference is unambiguously positive"
    assert diff.width < marg_a.width / 4


def test_paired_difference_of_an_arm_with_itself_is_exactly_zero():
    rng = np.random.default_rng(11)
    a = rng.normal(0, 1, 50)
    diff = paired_bootstrap_diff(a, a, seed=0)
    assert diff.point == 0.0
    assert diff.lo == 0.0 and diff.hi == 0.0


def test_paired_arms_must_align():
    with pytest.raises(ValueError):
        paired_bootstrap_diff([1, 2, 3], [1, 2])


# -------------------------------------------------- Benjamini-Hochberg


def test_bh_reproduces_the_original_papers_worked_example():
    """Benjamini & Hochberg 1995, Table 1 — the 15 p-values from Needleman.

    At alpha 0.05 the procedure rejects the four smallest. This is the
    canonical check that the step-up is implemented in the right direction.
    """
    p = [0.0001, 0.0004, 0.0019, 0.0095, 0.0201, 0.0278, 0.0298, 0.0344,
         0.0459, 0.3240, 0.4262, 0.5719, 0.6528, 0.7590, 1.000]
    out = benjamini_hochberg(p)
    assert sum(c.significant for c in out) == 4
    assert all(out[i].significant for i in range(4))
    assert not out[4].significant


def test_bh_adjusted_values_are_monotone_and_never_below_raw():
    p = [0.01, 0.04, 0.03, 0.20, 0.50]
    out = benjamini_hochberg(p)
    for c in out:
        assert c.p_adj >= c.p_raw - 1e-12
        assert c.p_adj <= 1.0
    by_raw = sorted(out, key=lambda c: c.p_raw)
    adj = [c.p_adj for c in by_raw]
    assert adj == sorted(adj), "step-up must leave adjusted values monotone"


def test_bh_on_a_family_of_one_changes_nothing():
    out = benjamini_hochberg([0.03], ["only"])
    assert out[0].p_adj == pytest.approx(0.03)
    assert out[0].significant


def test_bh_on_an_empty_family_returns_empty():
    assert benjamini_hochberg([]) == []


# ------------------------------------------------------------------- MDE


def test_paired_mean_mde_shrinks_with_the_square_root_of_n():
    small = mde_paired_mean(sd_diff=10.0, n=25)
    large = mde_paired_mean(sd_diff=10.0, n=100)
    assert small / large == pytest.approx(2.0, rel=1e-6)


def test_mcnemar_mde_at_a1s_actual_size_is_large_enough_to_matter():
    """The number that says what A1 at n = 12 could ever have shown.

    With twelve claims and arms disagreeing on half of them, nothing short of
    a very large gap is detectable. This is why Phase 5 scales the experiment
    rather than adding repeats.
    """
    d = mde_mcnemar(psi=0.5, n=12)
    assert 0.40 < d < 0.71, f"expected a large MDE at n=12, got {d}"
    assert mde_mcnemar(psi=0.5, n=150) < d / 2


def test_mcnemar_mde_is_undefined_when_the_arms_never_disagree():
    """Zero discordant pairs carry zero information, at any n."""
    assert np.isnan(mde_mcnemar(psi=0.0, n=1000))


def test_mcnemar_mde_is_undefined_when_n_is_too_small_for_any_effect():
    assert np.isnan(mde_mcnemar(psi=0.05, n=3))


def test_paired_beats_unpaired_for_the_same_item_count():
    """The reason the brief insists on the paired formula."""
    paired = mde_mcnemar(psi=0.30, n=100)
    unpaired = mde_two_proportions(p_baseline=0.5, n=100)
    assert paired < unpaired


# ------------------------------------------------------------ calibration


def test_equal_mass_bins_hold_equal_numbers():
    conf = np.linspace(0.5, 1.0, 100)
    correct = np.ones(100, dtype=bool)
    _, bins = ece_equal_mass(conf, correct, 10)
    assert len(bins) == 10
    assert {b["count"] for b in bins} == {10}


def test_a_perfectly_calibrated_predictor_has_near_zero_ece():
    rng = np.random.default_rng(5)
    conf = rng.uniform(0.5, 1.0, 4000)
    correct = rng.random(4000) < conf
    ece, _ = ece_equal_mass(conf, correct, 10)
    assert ece < 0.03


def test_equal_mass_separates_bins_that_equal_width_would_collapse():
    """Why the sweep is reported in equal-mass rather than equal-width bins.

    A confident model puts almost everything above 0.9, where equal-width
    binning lumps it into one bin and ECE stops depending on the bin count.
    Equal-mass keeps every bin populated, so the sweep is informative.
    """
    conf = np.concatenate([np.full(950, 0.97), np.linspace(0.5, 0.9, 50)])
    correct = np.concatenate([np.random.default_rng(0).random(950) < 0.70,
                              np.ones(50, dtype=bool)])
    _, bins = ece_equal_mass(conf, correct, 10)
    assert all(b["count"] > 0 for b in bins)
    assert len(bins) == 10


def test_uniform_overconfidence_makes_ece_independent_of_the_bin_count():
    """A real property, and the reason B2's ECE sweep is flat.

    ECE is a mass-weighted mean of |confidence - accuracy|. When a model is
    overconfident in *every* bin the absolute value never bites, the weighted
    sum telescopes, and ECE equals mean(confidence) - accuracy exactly -
    whatever the bin count.

    All four B2 arms are in that regime, so their sweep over 5 to 30 bins
    returns one number five times. That looked enough like a binning bug to be
    worth pinning as the property it actually is.
    """
    rng = np.random.default_rng(0)
    conf = rng.uniform(0.55, 0.99, 3000)
    correct = rng.random(3000) < (conf - 0.15)   # overconfident everywhere

    values = [ece_equal_mass(conf, correct, k)[0] for k in (5, 10, 20)]
    assert max(values) - min(values) < 1e-9, "flat, because no gap changes sign"
    assert values[0] == pytest.approx(conf.mean() - correct.mean(), abs=1e-9)


def test_ece_does_depend_on_the_bin_count_once_gaps_cancel_inside_a_bin():
    """The control for the test above. If this ever goes flat, binning is broken.

    Piecewise-constant miscalibration is *also* flat across bin counts, which
    is the trap: splitting a bin whose gap is constant changes nothing. What
    makes ECE bin-dependent is miscalibration that oscillates *within* a coarse
    bin, so that opposite errors cancel at low resolution and are exposed at
    high resolution.
    """
    rng = np.random.default_rng(7)
    conf = np.linspace(0.50, 1.00, 4000)
    target = np.clip(conf + 0.25 * np.sin(2 * np.pi * (conf - 0.5) / 0.25),
                     0.01, 0.99)
    correct = rng.random(4000) < target

    coarse = ece_equal_mass(conf, correct, 2)[0]
    fine = ece_equal_mass(conf, correct, 40)[0]
    signed = abs(conf.mean() - correct.mean())

    assert coarse < 0.05, "two bins average the oscillation away"
    assert fine > 0.15, "forty bins expose it"
    assert fine > coarse + 0.10
    assert fine > signed + 0.10, "ECE exceeds the signed gap once signs mix"


def test_ece_sweep_returns_one_interval_per_bin_count():
    rng = np.random.default_rng(2)
    conf = rng.uniform(0.5, 1.0, 300)
    correct = rng.random(300) < conf
    clusters = [i % 30 for i in range(300)]
    out = ece_sweep(conf, correct, clusters, bin_counts=(5, 10), n_boot=200)
    assert [r.n_bins for r in out] == [5, 10]
    for r in out:
        assert r.lo <= r.ece <= r.hi
        assert r.scheme == "equal-mass"


def test_ece_of_an_empty_sample_is_nan():
    ece, bins = ece_equal_mass([], [], 10)
    assert np.isnan(ece) and bins == []


# ---------------------------------------------------------- design effect


def test_design_effect_is_one_when_clusters_carry_no_correlation():
    rng = np.random.default_rng(4)
    v = rng.normal(0, 1, 600)
    clusters = [i % 200 for i in range(600)]
    assert design_effect(v, clusters) == pytest.approx(1.0, abs=0.35)


def test_design_effect_approaches_cluster_size_when_items_are_identical():
    """Perfectly correlated clusters of five carry one item's information each,
    so the effective n is the cluster count, not the row count."""
    v, clusters = [], []
    for c in range(40):
        v.extend([float(c)] * 5)
        clusters.extend([c] * 5)
    assert design_effect(v, clusters) == pytest.approx(5.0, rel=0.05)
    assert effective_n(v, clusters) == pytest.approx(40, rel=0.05)


# -------------------------------------------------- McNemar on correctness


def test_mcnemar_correctness_counts_discordance_in_the_stated_direction():
    """b is A-right-B-wrong. Getting this backwards silently inverts which arm
    a significant result favours, which is the kind of error that survives
    review because the p-value looks the same either way."""
    a = [True, True, True, False, False]
    b = [False, False, True, True, True]
    r = mcnemar_correctness(a, b)
    assert r.b == 2, "A right and B wrong on two items"
    assert r.c == 2, "B right and A wrong on two items"
    assert r.n_discordant == 4


def test_mcnemar_correctness_is_antisymmetric():
    a = [True, True, False, False, True, False]
    b = [False, True, True, False, True, True]
    ab, ba = mcnemar_correctness(a, b), mcnemar_correctness(b, a)
    assert (ab.b, ab.c) == (ba.c, ba.b)
    assert ab.p_value == pytest.approx(ba.p_value)


def test_two_identical_arms_have_no_discordance_and_no_significance():
    a = [True, False, True, True, False]
    r = mcnemar_correctness(a, a)
    assert r.n_discordant == 0
    assert not r.significant


def test_a_clean_sweep_is_significant_at_a_realistic_size():
    a = [True] * 30
    b = [False] * 12 + [True] * 18
    r = mcnemar_correctness(a, b)
    assert (r.b, r.c) == (12, 0)
    assert r.p_value < 0.001
