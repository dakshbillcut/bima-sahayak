"""Evaluation metrics shared by A3, B1, B2 and B4.

Two commitments the plan makes that most papers skip, both implemented here:

**Significance, not scoreboards.** A higher number is not a win. McNemar's
test on paired predictions is the right test when two models are evaluated on
the same items, because the items are not independent between models.

**Calibration, not just accuracy.** A model that is 90% accurate and claims
99% confidence is dangerous in a setting where the output tells someone
whether to appeal a claim denial. ECE, Brier score and reliability diagrams
say what accuracy cannot.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

# --------------------------------------------------------------- classification


@dataclass
class ClassificationReport:
    accuracy: float
    macro_f1: float
    per_class: dict[str, dict[str, float]]
    support: dict[str, int]
    confusion: dict[str, dict[str, int]]
    n: int

    def format(self, title: str = "") -> str:
        lines = []
        if title:
            lines.append(title)
        lines.append(f"  n={self.n}  accuracy={self.accuracy:.3f}  "
                     f"macro-F1={self.macro_f1:.3f}")
        lines.append(f"  {'class':<18} {'P':>6} {'R':>6} {'F1':>6} {'n':>6}")
        for label in sorted(self.per_class):
            m = self.per_class[label]
            lines.append(f"  {label:<18} {m['precision']:>6.3f} {m['recall']:>6.3f} "
                         f"{m['f1']:>6.3f} {self.support[label]:>6d}")
        return "\n".join(lines)


def classification_report(
    y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str] | None = None
) -> ClassificationReport:
    labels = list(labels or sorted(set(y_true) | set(y_pred)))
    per_class: dict[str, dict[str, float]] = {}
    support: dict[str, int] = {}
    confusion = {a: {b: 0 for b in labels} for a in labels}

    for t, p in zip(y_true, y_pred, strict=True):
        if t in confusion and p in confusion[t]:
            confusion[t][p] += 1

    f1s = []
    for label in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred, strict=True) if t == label and p == label)
        fp = sum(1 for t, p in zip(y_true, y_pred, strict=True) if t != label and p == label)
        fn = sum(1 for t, p in zip(y_true, y_pred, strict=True) if t == label and p != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1}
        support[label] = tp + fn
        f1s.append(f1)

    correct = sum(1 for t, p in zip(y_true, y_pred, strict=True) if t == p)
    return ClassificationReport(
        accuracy=correct / len(y_true) if y_true else 0.0,
        macro_f1=sum(f1s) / len(f1s) if f1s else 0.0,
        per_class=per_class,
        support=support,
        confusion=confusion,
        n=len(y_true),
    )


# ------------------------------------------------------------------- McNemar


@dataclass
class McNemarResult:
    b: int  # model A right, model B wrong
    c: int  # model A wrong, model B right
    statistic: float
    p_value: float
    n_discordant: int

    @property
    def significant(self) -> bool:
        return self.p_value < 0.05

    def format(self, name_a: str = "A", name_b: str = "B") -> str:
        direction = name_a if self.b > self.c else name_b
        verdict = (f"{direction} better, p={self.p_value:.4f}"
                   if self.significant else f"no significant difference, p={self.p_value:.4f}")
        return (f"  McNemar: {name_a} only right {self.b}, {name_b} only right {self.c} "
                f"({self.n_discordant} discordant) -> {verdict}")


def _binom_two_sided(k: int, n: int) -> float:
    """Exact two-sided binomial p-value at p=0.5."""
    if n == 0:
        return 1.0
    k = min(k, n - k)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(2 * tail, 1.0)


def mcnemar(
    y_true: Sequence[str], pred_a: Sequence[str], pred_b: Sequence[str]
) -> McNemarResult:
    """Paired significance test for two classifiers on the same items.

    Uses the exact binomial test when the discordant count is small, where the
    chi-square approximation is unreliable. Do not claim a win from a higher
    score alone; report this alongside it.
    """
    b = sum(1 for t, a, bb in zip(y_true, pred_a, pred_b, strict=True)
            if a == t and bb != t)
    c = sum(1 for t, a, bb in zip(y_true, pred_a, pred_b, strict=True)
            if a != t and bb == t)
    n = b + c

    if n == 0:
        return McNemarResult(b, c, 0.0, 1.0, 0)
    if n < 25:
        return McNemarResult(b, c, float(min(b, c)), _binom_two_sided(min(b, c), n), n)

    # Continuity-corrected chi-square, 1 dof.
    stat = (abs(b - c) - 1) ** 2 / n
    p = math.erfc(math.sqrt(stat / 2))
    return McNemarResult(b, c, stat, p, n)


# --------------------------------------------------------------- calibration


@dataclass
class CalibrationReport:
    ece: float
    mce: float
    brier: float
    bins: list[dict] = field(default_factory=list)
    n: int = 0

    def format(self, title: str = "") -> str:
        lines = []
        if title:
            lines.append(title)
        lines.append(f"  ECE={self.ece:.4f}  MCE={self.mce:.4f}  Brier={self.brier:.4f}")
        lines.append(f"  {'confidence bin':<18} {'n':>6} {'conf':>7} {'acc':>7} {'gap':>7}")
        for b in self.bins:
            if b["count"] == 0:
                continue
            lines.append(f"  {b['lo']:.2f}-{b['hi']:.2f}        {b['count']:>6} "
                         f"{b['confidence']:>7.3f} {b['accuracy']:>7.3f} "
                         f"{b['confidence'] - b['accuracy']:>+7.3f}")
        return "\n".join(lines)


def calibration_report(
    confidences: Sequence[float], correct: Sequence[bool], n_bins: int = 10
) -> CalibrationReport:
    """Expected and maximum calibration error, plus a reliability table.

    ECE is the average gap between stated confidence and observed accuracy,
    weighted by bin population. A well-calibrated model that says 0.8 is right
    80% of the time. LLMs are typically badly overconfident here, which is the
    cheap novel contribution B2 is after.
    """
    conf = np.asarray(confidences, dtype=float)
    hit = np.asarray(correct, dtype=bool)
    n = len(conf)
    if n == 0:
        return CalibrationReport(0.0, 0.0, 0.0, [], 0)

    edges = np.linspace(0.0, 1.0, n_bins + 1)
    bins: list[dict] = []
    ece = 0.0
    mce = 0.0
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        # Include the right edge in the last bin so confidence 1.0 is counted.
        mask = (conf > lo) & (conf <= hi) if i else (conf >= lo) & (conf <= hi)
        count = int(mask.sum())
        if count:
            bin_conf = float(conf[mask].mean())
            bin_acc = float(hit[mask].mean())
            gap = abs(bin_conf - bin_acc)
            ece += (count / n) * gap
            mce = max(mce, gap)
        else:
            bin_conf = bin_acc = 0.0
        bins.append({"lo": float(lo), "hi": float(hi), "count": count,
                     "confidence": bin_conf, "accuracy": bin_acc})

    brier = float(np.mean((conf - hit.astype(float)) ** 2))
    return CalibrationReport(ece=ece, mce=mce, brier=brier, bins=bins, n=n)


# ------------------------------------------------------------------ bootstrap


def bootstrap_ci(
    values: Sequence[float], *, n_boot: int = 2000, alpha: float = 0.05, seed: int = 0
) -> tuple[float, float, float]:
    """Percentile bootstrap CI. The plan requires one on every reported metric."""
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        return 0.0, 0.0, 0.0
    rng = np.random.default_rng(seed)
    means = np.array([
        rng.choice(arr, size=arr.size, replace=True).mean() for _ in range(n_boot)
    ])
    return (float(arr.mean()),
            float(np.percentile(means, 100 * alpha / 2)),
            float(np.percentile(means, 100 * (1 - alpha / 2))))


@dataclass
class LadderSeparation:
    """Whether a ladder's ordering survives its own seed noise."""

    #: Largest standard deviation across seeds of any model run more than once.
    max_within_sd: float
    #: Best model mean minus worst model mean.
    between_gap: float
    #: Number of models that were actually run on more than one seed.
    n_models_with_repeats: int
    separates: bool


def ladder_separation(
    scores_by_model: dict[str, Sequence[float]]
) -> LadderSeparation:
    """Compare a ladder's between-model gap with its within-model seed noise.

    A3's ladder — BERT, LegalBERT, InLegalBERT, InLegalBERT+ContractNLI — was
    reported in rung order from a single seed. Re-run on three seeds the
    within-model spread was as large as the gap between the rungs, which means
    the ordering was a property of the seed and not of the models. Reporting
    "InLegalBERT beats BERT" from that data reports the draw.

    Only models run on more than one seed contribute to the noise estimate: a
    single-seed model has a standard deviation of exactly 0, and averaging that
    in would flatter the ladder by pretending it had been shown to be noiseless.

    With no repeated model there is no noise estimate at all, and the honest
    answer is that separation is unproven — not that it holds.
    """
    repeated = {k: list(v) for k, v in scores_by_model.items() if len(v) > 1}
    means = [float(np.mean(list(v))) for v in scores_by_model.values() if len(v)]
    gap = (max(means) - min(means)) if means else 0.0

    if not repeated:
        return LadderSeparation(max_within_sd=float("nan"), between_gap=gap,
                                n_models_with_repeats=0, separates=False)

    max_sd = max(float(np.std(v)) for v in repeated.values())
    return LadderSeparation(max_within_sd=max_sd, between_gap=gap,
                            n_models_with_repeats=len(repeated),
                            separates=max_sd < gap)
