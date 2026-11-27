"""F1 from counts, with a unit-level bootstrap (owner's "F1 everywhere", 27 Nov 2026).

Every detection or extraction result in this project reports precision and
recall; this module adds F1 beside them under four rules that are easy to get
wrong:

* **From counts, never from rounded P and R.** ``F1 = 2·TP / (2·TP + FP + FN)``.
  Rounding P and R first moves the third decimal, and P or R can be undefined
  (no predictions, no positives) where F1 still is.
* **The interval resamples units, not rows.** A unit is whatever the items
  cluster in: the policy (R6 fields), the letter (A4 deductions), the bill (B7
  lines), the clause. Every resample draws whole units with replacement and
  recomputes F1 from the pooled counts of the units drawn. 1,000 resamples,
  percentile 95% interval.
* **Micro or macro, said out loud.** Micro pools TP, FP and FN over every class
  and computes one F1. Macro is the unweighted mean of per-class F1 over the
  classes that have positives; weighted is the same mean weighted by each
  class's positives (TP + FN).
* **Small classes stay out of the macro.** A class with fewer than
  ``min_positives`` (default 5) positives is too noisy to average in. It is
  listed separately with its own counts, never silently dropped.

``records`` is an iterable of ``(unit, class, tp, fp, fn)``; several records
may share a unit and a class (their counts add). A single-class result passes
one class name for every record.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

#: Resamples for every F1 interval (owner's rule, 27 Nov 2026).
N_BOOT_F1 = 1_000
#: Classes with fewer positives than this are left out of macro and weighted F1.
MIN_POSITIVES = 5


@dataclass(frozen=True)
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def __add__(self, other: Counts) -> Counts:
        return Counts(self.tp + other.tp, self.fp + other.fp, self.fn + other.fn)

    @property
    def positives(self) -> int:
        return self.tp + self.fn

    @property
    def predicted(self) -> int:
        return self.tp + self.fp

    @property
    def precision(self) -> float | None:
        return self.tp / self.predicted if self.predicted else None

    @property
    def recall(self) -> float | None:
        return self.tp / self.positives if self.positives else None

    @property
    def f1(self) -> float | None:
        return f1_from_counts(self.tp, self.fp, self.fn)


def f1_from_counts(tp: int, fp: int, fn: int) -> float | None:
    """``2·TP / (2·TP + FP + FN)``; None when there is nothing to score."""
    if min(tp, fp, fn) < 0:
        raise ValueError(f"counts must be non-negative: tp={tp} fp={fp} fn={fn}")
    denom = 2 * tp + fp + fn
    return 2 * tp / denom if denom else None


def _ratio(num: np.ndarray, den: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(den > 0, num / np.where(den > 0, den, 1), np.nan)


def _f1(c: np.ndarray) -> np.ndarray:
    """F1 over the last axis (tp, fp, fn); NaN where undefined."""
    return _ratio(2 * c[..., 0], 2 * c[..., 0] + c[..., 1] + c[..., 2])


def _ci(draws: np.ndarray, alpha: float) -> list[float] | None:
    d = draws[np.isfinite(draws)]
    if d.size == 0:
        return None
    lo, hi = np.percentile(d, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return [round(float(lo), 4), round(float(hi), 4)]


def _r(x: float | None) -> float | None:
    return None if x is None or not np.isfinite(x) else round(float(x), 4)


def f1_report(records: Iterable[tuple], *, n_boot: int = N_BOOT_F1, seed: int = 0,
              min_positives: int = MIN_POSITIVES, alpha: float = 0.05,
              unit_name: str = "unit") -> dict:
    """Micro, macro and weighted F1, per-class counts, each with a unit bootstrap.

    Returns a JSON-ready dict. Per-class and micro entries carry ``tp``, ``fp``,
    ``fn``, ``precision``, ``recall``, ``f1`` and ``f1_ci``; ``macro`` and
    ``weighted`` name the classes they average and the ones left out.
    """
    units: dict = {}
    classes: dict = {}
    rows = []
    for unit, cls, tp, fp, fn in records:
        units.setdefault(unit, len(units))
        classes.setdefault(cls, len(classes))
        rows.append((units[unit], classes[cls], int(tp), int(fp), int(fn)))
    n_u, n_k = len(units), len(classes)
    if not rows:
        return {"n_units": 0, "unit": unit_name, "micro": None, "macro": None,
                "weighted": None, "per_class": {}, "excluded_from_macro": {}}
    cube = np.zeros((n_u, n_k, 3), dtype=np.int64)
    for u, k, tp, fp, fn in rows:
        if min(tp, fp, fn) < 0:
            raise ValueError("counts must be non-negative")
        cube[u, k] += (tp, fp, fn)

    names = list(classes)
    total = cube.sum(axis=0)                                 # (K, 3)
    pos = total[:, 0] + total[:, 2]
    keep = pos >= min_positives

    rng = np.random.default_rng(seed)
    # Each resample is a vector of how often each unit was drawn.
    draws_idx = rng.integers(0, n_u, size=(n_boot, n_u))
    weights = np.zeros((n_boot, n_u), dtype=np.int64)
    for b in range(n_boot):
        weights[b] = np.bincount(draws_idx[b], minlength=n_u)
    boot = np.einsum("bu,ukc->bkc", weights, cube)          # (B, K, 3)
    boot_f1 = _f1(boot)                                      # (B, K)
    micro_boot = boot.sum(axis=1)                            # (B, 3)

    def entry(c: np.ndarray, f1_draws: np.ndarray, p_draws=None, r_draws=None) -> dict:
        cnt = Counts(int(c[0]), int(c[1]), int(c[2]))
        e = {"tp": cnt.tp, "fp": cnt.fp, "fn": cnt.fn, "positives": cnt.positives,
             "precision": _r(cnt.precision), "recall": _r(cnt.recall), "f1": _r(cnt.f1),
             "f1_ci": _ci(f1_draws, alpha)}
        if p_draws is not None:
            e["precision_ci"] = _ci(p_draws, alpha)
            e["recall_ci"] = _ci(r_draws, alpha)
        return e

    per_class = {names[k]: entry(total[k], boot_f1[:, k]) for k in range(n_k)}
    micro = entry(total.sum(axis=0), _f1(micro_boot),
                  _ratio(micro_boot[:, 0], micro_boot[:, 0] + micro_boot[:, 1]),
                  _ratio(micro_boot[:, 0], micro_boot[:, 0] + micro_boot[:, 2]))

    macro = weighted = None
    if keep.any():
        f_obs = _f1(total)[keep]
        w_obs = pos[keep]
        kb = boot_f1[:, keep]
        with np.errstate(invalid="ignore"):
            macro_draws = np.nanmean(np.where(np.isfinite(kb), kb, np.nan), axis=1) \
                if kb.size else np.array([])
            bpos = (boot[:, keep, 0] + boot[:, keep, 2]).astype(float)
            wsum = np.where(np.isfinite(kb), bpos, 0).sum(axis=1)
            weighted_draws = _ratio(np.where(np.isfinite(kb), kb * bpos, 0).sum(axis=1), wsum)
        incl = [names[k] for k in range(n_k) if keep[k]]
        macro = {"f1": _r(float(np.nanmean(f_obs))), "f1_ci": _ci(macro_draws, alpha),
                 "classes": incl, "n_classes": len(incl)}
        weighted = {"f1": _r(float(np.nansum(f_obs * w_obs) / w_obs[np.isfinite(f_obs)].sum())),
                    "f1_ci": _ci(weighted_draws, alpha), "classes": incl}
    excluded = {names[k]: int(pos[k]) for k in range(n_k) if not keep[k]}
    return {
        "unit": unit_name, "n_units": n_u, "n_boot": n_boot, "seed": seed,
        "min_positives": min_positives,
        "method": (f"F1 = 2TP/(2TP+FP+FN) from counts; 95% percentile bootstrap over "
                   f"{n_u} {unit_name}s, {n_boot:,} resamples; micro pools counts over "
                   f"classes; macro is the mean of per-class F1 over classes with >= "
                   f"{min_positives} positives; weighted weights that mean by positives"),
        "micro": micro, "macro": macro, "weighted": weighted,
        "per_class": per_class, "excluded_from_macro": excluded,
    }


def fmt_f1(e: dict | None) -> str:
    """``0.889 [0.861, 0.915] (TP 207, FP 14, FN 38)`` for a report table."""
    if not e or e.get("f1") is None:
        return "n/a"
    ci = e.get("f1_ci")
    iv = f" [{ci[0]:.3f}, {ci[1]:.3f}]" if ci else ""
    if "tp" in e:
        return f"{e['f1']:.3f}{iv} (TP {e['tp']}, FP {e['fp']}, FN {e['fn']})"
    return f"{e['f1']:.3f}{iv}"
