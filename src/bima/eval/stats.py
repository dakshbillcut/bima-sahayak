"""Interval estimation for experiments whose items are clustered and paired.

Three properties of this project's data decide every choice in here, and all
three are easy to get wrong in the direction that makes results look stronger.

**The items are clustered.** A3's 353 test examples come from 99 awards, about
3.6 per award, and examples from one award share its text, its insurer and its
outcome. A standard error computed as if all 353 were independent understates
the true one by roughly the square root of the design effect. The unit that
gets resampled here is always the cluster, never the row.

**The arms are paired.** Every A1 method answers the same twelve claims; every
B4 rung checks the same twenty-six drafts. Two independent intervals that
overlap do *not* imply the difference is uncertain — paired differences are
routinely far tighter than the marginals, and sometimes the reverse. The only
honest comparison is an interval on the difference itself.

**The samples are small.** With n = 12 claims, a Wald interval on a proportion
is not merely imprecise, it is wrong: it can extend past 0 or 1 and it collapses
to zero width at 0% and 100%. Wilson is used throughout for proportions, which
stays inside the unit interval and keeps sensible width at the extremes.

A note on what this module deliberately does **not** do. It never reports a
p-value without the family it was corrected within, and it never reports a
comparison without a minimum detectable effect beside it. A non-significant
result at n = 12 usually means the experiment could not have detected the
effect it was looking for, and saying so is different from saying there is no
effect.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

import numpy as np
from scipy import stats as sps

#: Resamples for every bootstrap in this module. The brief asks for 10,000 and
#: that is also where the Monte Carlo error on a 95% interval endpoint becomes
#: small relative to the sampling error it is estimating.
N_BOOT = 10_000


@dataclass
class Interval:
    """A point estimate with an interval and the sample it came from."""

    point: float
    lo: float
    hi: float
    n: int
    #: Number of independent clusters resampled. Equals ``n`` when every item
    #: is its own cluster. When it is much smaller than ``n``, the interval is
    #: wider than a naive one and that is the correct behaviour.
    n_clusters: int | None = None
    method: str = ""
    #: True when the interval is too fragile to quote — fewer clusters than a
    #: bootstrap can resample meaningfully. Reported, not silently dropped.
    fragile: bool = False

    @property
    def width(self) -> float:
        return self.hi - self.lo

    def fmt(self, pct: bool = False, places: int = 3) -> str:
        if pct:
            return f"{self.point:.1%} [{self.lo:.1%}, {self.hi:.1%}]"
        return (f"{self.point:.{places}f} "
                f"[{self.lo:.{places}f}, {self.hi:.{places}f}]")


# ----------------------------------------------------------------- proportions


def wilson(successes: int, n: int, alpha: float = 0.05) -> Interval:
    """Wilson score interval for a binomial proportion.

    Preferred over Wald everywhere in this project because the samples are
    small and the proportions are often at the extremes. Wald's interval at
    12/12 has zero width, which would report an 83%-versus-100% comparison at
    n = 12 as certain.
    """
    if n == 0:
        return Interval(float("nan"), float("nan"), float("nan"), 0,
                        method="wilson", fragile=True)
    z = sps.norm.ppf(1 - alpha / 2)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    lo, hi = centre - half, centre + half
    # The boundaries are exact in the algebra and only approximate in floating
    # point: k=0 lands on 3e-17 rather than 0. Snap them, so "0 of 12" reports
    # a lower bound of 0 and not of 0.0000000000000000278.
    if successes == 0:
        lo = 0.0
    if successes == n:
        hi = 1.0
    return Interval(p, max(0.0, float(lo)), min(1.0, float(hi)), n,
                    n_clusters=n, method="wilson")


# ------------------------------------------------------------------ bootstrap


def _cluster_indices(clusters: Sequence) -> tuple[list, dict]:
    keys: list = []
    members: dict = {}
    for i, c in enumerate(clusters):
        if c not in members:
            members[c] = []
            keys.append(c)
        members[c].append(i)
    return keys, members


def cluster_bootstrap(
    values: Sequence[float],
    clusters: Sequence | None = None,
    stat: Callable[[np.ndarray], float] = np.mean,
    *,
    n_boot: int = N_BOOT,
    alpha: float = 0.05,
    seed: int = 0,
    method: str = "",
) -> Interval:
    """Percentile bootstrap that resamples clusters, not rows.

    With ``clusters=None`` every row is its own cluster and this is the
    ordinary bootstrap. Otherwise whole clusters are drawn with replacement and
    all their rows come along, which is what propagates within-cluster
    correlation into the interval.

    Fewer than eight clusters is flagged ``fragile``: the bootstrap can only
    draw from the clusters it has, so with four documents the interval is built
    from at most a handful of distinct resamples and its endpoints are an
    artefact of which documents happen to exist.
    """
    v = np.asarray(values, dtype=float)
    if v.size == 0:
        return Interval(float("nan"), float("nan"), float("nan"), 0,
                        method=method or "bootstrap", fragile=True)

    point = float(stat(v))
    rng = np.random.default_rng(seed)

    if clusters is None:
        idx = rng.integers(0, v.size, size=(n_boot, v.size))
        draws = np.array([stat(v[row]) for row in idx])
        n_clusters = v.size
    else:
        keys, members = _cluster_indices(clusters)
        n_clusters = len(keys)
        pools = [np.asarray(members[k], dtype=int) for k in keys]
        draws = np.empty(n_boot)
        for b in range(n_boot):
            pick = rng.integers(0, n_clusters, size=n_clusters)
            rows = np.concatenate([pools[j] for j in pick])
            draws[b] = stat(v[rows])

    draws = draws[np.isfinite(draws)]
    if draws.size == 0:
        return Interval(point, float("nan"), float("nan"), v.size,
                        n_clusters=n_clusters, method=method or "bootstrap",
                        fragile=True)
    lo, hi = np.percentile(draws, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return Interval(point, float(lo), float(hi), v.size,
                    n_clusters=n_clusters,
                    method=method or f"cluster bootstrap, {n_boot:,} resamples",
                    fragile=n_clusters < 8)


def paired_bootstrap_diff(
    a: Sequence[float],
    b: Sequence[float],
    clusters: Sequence | None = None,
    stat: Callable[[np.ndarray], float] = np.mean,
    *,
    n_boot: int = N_BOOT,
    alpha: float = 0.05,
    seed: int = 0,
) -> Interval:
    """Interval on ``stat(a) - stat(b)`` with a and b measured on the same items.

    Both arms are recomputed on the *same* resampled clusters, so the shared
    item difficulty cancels exactly as it does in the observed data. Taking two
    independent intervals and eyeballing the overlap answers a different and
    less useful question.
    """
    av, bv = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if av.shape != bv.shape:
        raise ValueError(f"paired arms must align: {av.shape} vs {bv.shape}")
    if av.size == 0:
        return Interval(float("nan"), float("nan"), float("nan"), 0,
                        method="paired bootstrap", fragile=True)

    point = float(stat(av) - stat(bv))
    rng = np.random.default_rng(seed)

    if clusters is None:
        keys = list(range(av.size))
        pools = [np.array([i]) for i in keys]
    else:
        keys, members = _cluster_indices(clusters)
        pools = [np.asarray(members[k], dtype=int) for k in keys]
    n_clusters = len(keys)

    draws = np.empty(n_boot)
    for i in range(n_boot):
        pick = rng.integers(0, n_clusters, size=n_clusters)
        rows = np.concatenate([pools[j] for j in pick])
        draws[i] = stat(av[rows]) - stat(bv[rows])

    draws = draws[np.isfinite(draws)]
    lo, hi = np.percentile(draws, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return Interval(point, float(lo), float(hi), av.size,
                    n_clusters=n_clusters,
                    method=f"paired cluster bootstrap, {n_boot:,} resamples",
                    fragile=n_clusters < 8)


def mcnemar_correctness(correct_a: Sequence[bool],
                        correct_b: Sequence[bool]):
    """McNemar on two arms' per-item correctness.

    ``metrics.mcnemar`` takes three label sequences, which is the right shape
    when comparing predicted classes. Most comparisons in this project are
    already reduced to "was this arm right on this item", and re-deriving
    labels to feed the other signature is where an accidental inversion gets
    in. Discordant counts here are: b = A right and B wrong, c = the reverse.
    """
    from .metrics import mcnemar as _mcnemar

    a = ["hit" if x else "miss" for x in correct_a]
    b = ["hit" if x else "miss" for x in correct_b]
    truth = ["hit"] * len(a)
    return _mcnemar(truth, a, b)


# --------------------------------------------------------- multiple comparison


@dataclass
class Corrected:
    label: str
    p_raw: float
    p_adj: float
    significant: bool


def benjamini_hochberg(
    pvalues: Sequence[float], labels: Sequence[str] | None = None,
    alpha: float = 0.05,
) -> list[Corrected]:
    """Benjamini-Hochberg step-up, returning adjusted p-values.

    The family is whatever is passed in, and the family size is part of the
    result: an adjusted p-value means nothing without it. Correcting each
    experiment's comparisons as its own family — rather than pooling every
    comparison in the paper — is the choice made here, because the experiments
    answer separate questions.
    """
    p = np.asarray(pvalues, dtype=float)
    m = p.size
    if m == 0:
        return []
    names = list(labels) if labels is not None else [f"#{i}" for i in range(m)]

    order = np.argsort(p)
    adjusted = np.empty(m)
    running = 1.0
    # Step up from the largest p-value, enforcing monotonicity.
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        running = min(running, p[i] * m / (rank + 1))
        adjusted[i] = min(running, 1.0)

    return [Corrected(names[i], float(p[i]), float(adjusted[i]),
                      bool(adjusted[i] <= alpha)) for i in range(m)]


# ------------------------------------------------- minimum detectable effect


def mde_paired_mean(sd_diff: float, n: int, *, alpha: float = 0.05,
                    power: float = 0.80) -> float:
    """Smallest mean paired difference detectable, in the units of the data."""
    if n <= 1 or not math.isfinite(sd_diff):
        return float("nan")
    z_a = sps.norm.ppf(1 - alpha / 2)
    z_b = sps.norm.ppf(power)
    return (z_a + z_b) * sd_diff / math.sqrt(n)


def mde_mcnemar(psi: float, n: int, *, alpha: float = 0.05,
                power: float = 0.80) -> float:
    """Smallest difference in paired proportions detectable by McNemar.

    ``psi`` is the discordant rate — the share of items on which the two arms
    disagree — which is what actually carries the information in a paired
    binary comparison. Two arms that agree on every item carry none, whatever
    n is, and this returns NaN there rather than a number.

    Solves the standard requirement
    ``n = [z_{a/2}·sqrt(psi) + z_b·sqrt(psi - d^2)]^2 / d^2`` for ``d`` by
    bisection, since it does not rearrange in closed form.
    """
    if n <= 0 or psi <= 0 or not math.isfinite(psi):
        return float("nan")
    z_a = sps.norm.ppf(1 - alpha / 2)
    z_b = sps.norm.ppf(power)

    def needed(d: float) -> float:
        inner = psi - d * d
        if inner <= 0:
            return 0.0
        return (z_a * math.sqrt(psi) + z_b * math.sqrt(inner)) ** 2 / (d * d)

    lo, hi = 1e-9, math.sqrt(psi)
    if needed(hi) > n:          # even the largest possible effect is undetectable
        return float("nan")
    for _ in range(200):
        mid = (lo + hi) / 2
        if needed(mid) > n:
            lo = mid
        else:
            hi = mid
    return hi


def mde_two_proportions(p_baseline: float, n: int, *, alpha: float = 0.05,
                        power: float = 0.80) -> float:
    """Smallest detectable difference between two *independent* proportions.

    Only for arms that do not share items. Everything paired should use
    ``mde_mcnemar``, which needs far fewer items for the same effect.
    """
    if n <= 0:
        return float("nan")
    z_a = sps.norm.ppf(1 - alpha / 2)
    z_b = sps.norm.ppf(power)

    def power_at(d: float) -> float:
        p2 = min(max(p_baseline + d, 1e-9), 1 - 1e-9)
        pbar = (p_baseline + p2) / 2
        se0 = math.sqrt(2 * pbar * (1 - pbar) / n)
        se1 = math.sqrt((p_baseline * (1 - p_baseline) + p2 * (1 - p2)) / n)
        return 1 - sps.norm.cdf((z_a * se0 - d) / se1)

    lo, hi = 1e-6, 1 - p_baseline - 1e-6
    if hi <= lo or power_at(hi) < power:
        return float("nan")
    for _ in range(200):
        mid = (lo + hi) / 2
        if power_at(mid) < power:
            lo = mid
        else:
            hi = mid
    _ = z_b
    return hi


# ----------------------------------------------------------------- calibration


@dataclass
class EceResult:
    n_bins: int
    ece: float
    lo: float
    hi: float
    bins: list[dict] = field(default_factory=list)
    scheme: str = "equal-mass"


def ece_equal_mass(confidences: Sequence[float], correct: Sequence[bool],
                   n_bins: int = 10) -> tuple[float, list[dict]]:
    """Expected calibration error with equal-*mass* bins.

    Equal-width bins are the usual default and they are badly behaved here:
    a confident model puts nearly every prediction in the top bin, so ECE
    becomes one bin's gap and the bin count stops mattering. Equal-mass bins
    put the same number of predictions in each, which is why the brief asks for
    a sweep — if ECE moves a lot with the bin count, the number is an artefact
    of binning rather than a property of the model.
    """
    conf = np.asarray(confidences, dtype=float)
    hit = np.asarray(correct, dtype=bool)
    n = conf.size
    if n == 0:
        return float("nan"), []

    order = np.argsort(conf, kind="stable")
    n_bins = max(1, min(n_bins, n))
    chunks = np.array_split(order, n_bins)

    ece = 0.0
    bins = []
    for ch in chunks:
        if ch.size == 0:
            continue
        c = float(conf[ch].mean())
        a = float(hit[ch].mean())
        ece += (ch.size / n) * abs(c - a)
        bins.append({"count": int(ch.size), "confidence": c, "accuracy": a,
                     "gap": c - a, "lo": float(conf[ch].min()),
                     "hi": float(conf[ch].max())})
    return ece, bins


def ece_sweep(confidences: Sequence[float], correct: Sequence[bool],
              clusters: Sequence | None = None,
              bin_counts: Sequence[int] = (5, 10, 15, 20, 30),
              *, n_boot: int = N_BOOT, seed: int = 0) -> list[EceResult]:
    """ECE at several equal-mass bin counts, each with a cluster bootstrap CI."""
    conf = np.asarray(confidences, dtype=float)
    hit = np.asarray(correct, dtype=bool)
    out = []
    for k in bin_counts:
        point, bins = ece_equal_mass(conf, hit, k)

        def stat(rows, _k=k):
            r = np.asarray(rows, dtype=int)
            return ece_equal_mass(conf[r], hit[r], _k)[0]

        iv = cluster_bootstrap(np.arange(conf.size), clusters, stat,
                               n_boot=n_boot, seed=seed,
                               method=f"equal-mass, {k} bins")
        out.append(EceResult(n_bins=k, ece=point, lo=iv.lo, hi=iv.hi, bins=bins))
    return out


def design_effect(values: Sequence[float], clusters: Sequence) -> float:
    """How much the clustering inflates the variance, as a ratio.

    ``1 + (m - 1) * rho`` with m the mean cluster size and rho the intraclass
    correlation. A design effect of 2 means the effective sample size is half
    the row count — the single most useful number for deciding whether an n is
    as large as it looks.
    """
    v = np.asarray(values, dtype=float)
    keys, members = _cluster_indices(clusters)
    if len(keys) < 2 or v.size < 2:
        return float("nan")
    sizes = np.array([len(members[k]) for k in keys], dtype=float)
    m = sizes.mean()
    grand = v.mean()
    between = sum(len(members[k]) * (v[members[k]].mean() - grand) ** 2
                  for k in keys) / (len(keys) - 1)
    within = sum(((v[members[k]] - v[members[k]].mean()) ** 2).sum()
                 for k in keys) / max(v.size - len(keys), 1)
    if between + within <= 0:
        return float("nan")
    rho = (between - within) / (between + (m - 1) * within) if within > 0 else 1.0
    rho = float(np.clip(rho, 0.0, 1.0))
    return 1 + (m - 1) * rho


def effective_n(values: Sequence[float], clusters: Sequence) -> float:
    deff = design_effect(values, clusters)
    return len(values) / deff if math.isfinite(deff) and deff > 0 else float("nan")
