"""B6 / C4: helpers for scoring the clause classifier on the two people's labels.

The rules are pre-registered in ``reports/B6_dicey_terms.md`` (§1.1 the interim gold
rule, §2 the per-flag metrics and the cross-validated thresholds). Pure functions, no
I/O, so the scripts that use them (``scripts/import_term_review.py``,
``scripts/score_b6_on_gold.py``) stay thin and these stay testable.
"""
from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence

import numpy as np

from .stats import wilson

NAC = "not_a_clause"


# ------------------------------------------------------------------ agreement

def cohen_kappa(a: Sequence[int], b: Sequence[int]) -> float | None:
    """Cohen's kappa for two binary raters; None when undefined (no data, or p_e = 1)."""
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    if pe >= 1:
        return None
    return (po - pe) / (1 - pe)


def kappa_interval(a: Sequence[int], b: Sequence[int], clusters: Sequence, *,
                   n_boot: int = 10_000, seed: int = 20261127) -> dict:
    """Percentile bootstrap of kappa resampling clusters (documents)."""
    a_ = np.asarray(a, dtype=int)
    b_ = np.asarray(b, dtype=int)
    keys: list = []
    members: dict = {}
    for i, c in enumerate(clusters):
        if c not in members:
            members[c] = []
            keys.append(c)
        members[c].append(i)
    pools = [np.asarray(members[k]) for k in keys]
    rng = np.random.default_rng(seed)
    draws, undefined = [], 0
    for _ in range(n_boot):
        rows = np.concatenate([pools[j] for j in rng.integers(0, len(pools), len(pools))])
        k = cohen_kappa(a_[rows].tolist(), b_[rows].tolist())
        if k is None:
            undefined += 1
        else:
            draws.append(k)
    if not draws:
        return {"ci95": None, "undefined_resamples": undefined}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"ci95": [round(float(lo), 4), round(float(hi), 4)], "undefined_resamples": undefined,
            "resamples": n_boot, "clusters": len(keys)}


# ------------------------------------------------------------------ gold labels

def interim_gold(a: dict[str, dict], b: dict[str, dict], flags: Sequence[str],
                 adjudicated: dict[str, dict] | None = None) -> dict[str, dict]:
    """The interim gold rule (report §1.1).

    Per flag, the value both people gave; a disagreement excludes the clause for that flag
    only, unless ``adjudicated`` holds a value (``None`` = still blank) for it. A clause
    either person marked ``not_a_clause`` (and adjudication did not settle as 0) is out
    of every flag's gold set. Passing the same labels twice gives one person's gold.
    """
    adjudicated = adjudicated or {}
    out = {}
    for tid in a:
        if tid not in b:
            continue
        adj = adjudicated.get(tid, {})

        def settle(f: str, tid=tid, adj=adj):
            if a[tid][f] == b[tid][f]:
                return a[tid][f]
            return adj.get(f)

        nac = settle(NAC)
        labels, excluded = {}, []
        drop = nac is None or nac == 1
        for f in flags:
            if drop:
                continue
            v = settle(f)
            if v is None:
                excluded.append(f)
            else:
                labels[f] = int(v)
        out[tid] = {"labels": labels, "excluded": excluded, "not_a_clause": drop,
                    "not_a_clause_open": nac is None}
    return out


# ------------------------------------------------------------------ metrics

def f1_of(tp: int, fp: int, fn: int) -> float | None:
    d = 2 * tp + fp + fn
    return None if d == 0 else 2 * tp / d


def _ci(k: int, n: int):
    if not n:
        return None
    iv = wilson(k, n)
    return [round(iv.lo, 4), round(iv.hi, 4)]


def prf(pairs: Sequence[tuple[int, int]]) -> dict:
    """pairs of (gold, predicted): counts, precision and recall with Wilson intervals, F1."""
    tp = sum(1 for g, p in pairs if g and p)
    fp = sum(1 for g, p in pairs if (not g) and p)
    fn = sum(1 for g, p in pairs if g and not p)
    pr = tp / (tp + fp) if tp + fp else None
    rc = tp / (tp + fn) if tp + fn else None
    f1 = f1_of(tp, fp, fn)
    return {"n": len(pairs), "positives": tp + fn, "predicted": tp + fp, "tp": tp, "fp": fp, "fn": fn,
            "precision": None if pr is None else round(pr, 4), "precision_ci": _ci(tp, tp + fp),
            "recall": None if rc is None else round(rc, 4), "recall_ci": _ci(tp, tp + fn),
            "f1": None if f1 is None else round(f1, 4)}


def macro_flag_set(positives: dict[str, int]) -> list[str]:
    """Flags with at least one positive; ``conflicting`` only with at least 5 (report §2.1)."""
    return sorted(f for f, n in positives.items()
                  if n >= 1 and not (f == "conflicting" and n < 5))


def cluster_bootstrap_stat(n_rows: int, clusters: Sequence, stat: Callable[[np.ndarray], float | None],
                           *, n_boot: int = 10_000, seed: int = 20261127) -> list[float] | None:
    """Percentile 95% interval of ``stat(row_indices)`` over cluster resamples (None draws dropped)."""
    keys: list = []
    members: dict = {}
    for i in range(n_rows):
        c = clusters[i]
        if c not in members:
            members[c] = []
            keys.append(c)
        members[c].append(i)
    pools = [np.asarray(members[k]) for k in keys]
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_boot):
        rows = np.concatenate([pools[j] for j in rng.integers(0, len(pools), len(pools))])
        v = stat(rows)
        if v is not None and not (isinstance(v, float) and math.isnan(v)):
            draws.append(v)
    if not draws:
        return None
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def weighted_precision(pred: Sequence[int], gold: Sequence[int], weights: Sequence[float]) -> float:
    """Sum of weights of true positives over sum of weights of predictions; NaN if none predicted."""
    num = sum(w for p, g, w in zip(pred, gold, weights, strict=True) if p and g)
    den = sum(w for p, w in zip(pred, weights, strict=True) if p)
    return num / den if den else float("nan")


# ------------------------------------------------------------------ thresholds

def choose_threshold(pairs: Sequence[tuple[float, int]], target: float, min_pred: int,
                     floor: float = 0.50) -> float | None:
    """docs/TERM_FLAGS.md §2: the lowest t from ``floor`` in steps of 0.01 with precision
    >= target and at least ``min_pred`` clauses at or above t; None if there is none."""
    start = round(floor * 100)
    for step in range(start, 100):
        t = step / 100
        above = [y for p, y in pairs if p >= t]
        if len(above) < min_pred:
            return None
        if sum(above) / len(above) >= target:
            return round(t, 2)
    return None


def grouped_folds(groups: Sequence, k: int, seed: int) -> list[int]:
    """Fold index per row; whole groups (documents) dealt round-robin after a seeded shuffle."""
    uniq = sorted(set(groups))
    random.Random(seed).shuffle(uniq)
    fold_of = {g: i % k for i, g in enumerate(uniq)}
    return [fold_of[g] for g in groups]


def oof_predictions(probs: Sequence[float], gold: Sequence[int], folds: Sequence[int],
                    target: float, min_pred: int) -> tuple[list[int], dict[int, float | None]]:
    """Out-of-fold predictions: each fold gets the threshold chosen on the other folds."""
    chosen: dict[int, float | None] = {}
    pred = [0] * len(probs)
    for f in sorted(set(folds)):
        train = [(p, y) for p, y, ff in zip(probs, gold, folds, strict=True) if ff != f]
        t = choose_threshold(train, target, min_pred)
        chosen[f] = t
        for i, ff in enumerate(folds):
            if ff == f:
                pred[i] = int(t is not None and probs[i] >= t)
    return pred, chosen


# ------------------------------------------------- F1 everywhere (owner, 27 Nov)
# Lead prompt §5: F1 from counts (never from rounded P and R), with TP/FP/FN, a 95% bootstrap
# interval of 1,000 resamples with the clause as the unit, and macro / micro / weighted named;
# classes with fewer than 5 positives stay out of the macro and are listed separately.

def positive_agreement(reference: Sequence[int], other: Sequence[int]) -> dict:
    """F1 of ``other`` against ``reference`` (positive specific agreement; symmetric)."""
    tp = sum(1 for a, b in zip(reference, other, strict=True) if a and b)
    fp = sum(1 for a, b in zip(reference, other, strict=True) if (not a) and b)
    fn = sum(1 for a, b in zip(reference, other, strict=True) if a and not b)
    f1 = f1_of(tp, fp, fn)
    return {"tp": tp, "fp": fp, "fn": fn, "f1": None if f1 is None else round(f1, 4)}


def bootstrap_f1(gold: Sequence[int], pred: Sequence[int], *, n_boot: int = 1000,
                 seed: int = 20261127) -> list[float] | None:
    """95% percentile interval of F1, resampling clauses (rows) with replacement."""
    g = np.asarray(gold, dtype=int)
    p = np.asarray(pred, dtype=int)
    if not g.size:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g.size, size=(n_boot, g.size))
    gg, pp = g[idx], p[idx]
    tp = ((gg == 1) & (pp == 1)).sum(1)
    fp = ((gg == 0) & (pp == 1)).sum(1)
    fn = ((gg == 1) & (pp == 0)).sum(1)
    d = 2 * tp + fp + fn
    draws = (2 * tp / np.where(d > 0, d, 1))[d > 0]
    if not draws.size:
        return None
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def averages(counts: dict[str, tuple[int, int, int]], min_positives: int = 5) -> dict:
    """Macro (mean F1), weighted (F1 weighted by positives) and micro (pooled counts) over the
    flags with at least ``min_positives`` positives; the others are listed separately."""
    flags = sorted(f for f, (tp, _, fn) in counts.items() if tp + fn >= min_positives)
    rest = sorted(f for f in counts if f not in flags)
    out: dict = {"flags": flags, "listed_separately": rest, "min_positives": min_positives}
    if not flags:
        return {**out, "macro_f1": None, "weighted_f1": None, "micro_f1": None, "micro_counts": None}
    f1s = {f: f1_of(*counts[f]) or 0.0 for f in flags}
    pos = {f: counts[f][0] + counts[f][2] for f in flags}
    tp = sum(counts[f][0] for f in flags)
    fp = sum(counts[f][1] for f in flags)
    fn = sum(counts[f][2] for f in flags)
    out.update(macro_f1=round(sum(f1s.values()) / len(flags), 4),
               weighted_f1=round(sum(pos[f] * f1s[f] for f in flags) / sum(pos.values()), 4),
               micro_f1=round(f1_of(tp, fp, fn) or 0.0, 4), micro_counts={"tp": tp, "fp": fp, "fn": fn})
    return out
