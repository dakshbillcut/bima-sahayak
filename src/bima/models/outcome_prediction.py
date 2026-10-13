"""B2: appeal outcome prediction, with calibration.

The ladder is deliberately cheap: majority baseline -> logistic regression on
metadata -> LightGBM on metadata -> LightGBM plus text features. The
contribution is not the accuracy, it is the **calibration**.

A model that tells someone "you will probably win this appeal" is giving
advice they will act on at real cost. Accuracy alone cannot tell you whether
its 0.9 means 0.9. So every arm reports ECE, Brier score and a reliability
table, and every arm is also reported after isotonic recalibration, so the gap
between a raw score and a trustworthy probability is visible.

**Leakage is the whole difficulty, again.** An award contains its own verdict.
Features are computed from the same truncated premise the A3 builder uses —
cut before the ombudsman reasons — the denial grounds are re-extracted from
that premise rather than taken from the database column (which was derived
from the full text), and the ~2.5% of premises where a verdict phrase still
survives truncation are dropped outright.

**Why cross-validation rather than a single split.** The health corpus comes
from only 20 source bundles, and outcome clusters hard within a bundle: of the
four documents a single held-out split selected, base rates were 64%, 80%, 95%
and 100% allowed, against 42% in train. Every headline number from such a
split describes the split, not the model. With 20 groups the honest procedure
is grouped k-fold over documents, reporting mean and spread across folds.

**Calibration must be held out too.** Each fold carves a further slice of
*documents* out of its own training data, fits the model on the remainder,
fits isotonic on that slice, and applies it to the test fold. Fitting isotonic
on the predictions it is then scored against drives ECE to exactly 0.0000 for
every arm — including the majority baseline, which cannot possibly be
calibrated — and that impossible result is what exposed the mistake.
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from ..eval.entailment import MAX_AWARD_CHARS, MIN_PREMISE_CHARS, truncate_premise
from ..eval.metrics import bootstrap_ci, calibration_report, classification_report
from ..parsing.award_parser import classify_grounds
from ..schemas.award import DenialGround

ROOT = Path(__file__).resolve().parents[3]
AWARDS = ROOT / "data" / "processed" / "awards.jsonl"
RUNS_DIR = ROOT / "runs" / "b2"

#: Binary target. Partially-allowed and settled awards are excluded: they are
#: neither a win nor a loss, and collapsing them into one would teach the
#: model a distinction the data does not contain.
TARGET = {"allowed": 1, "dismissed": 0}

GROUNDS = [g for g in DenialGround if g is not DenialGround.OTHER]


@dataclass
class Example:
    award_id: str
    source_doc: str
    y: int
    premise: str
    grounds: list[str]
    insurer: str | None
    centre: str | None
    year: int | None
    line: str
    sum_insured: float | None
    premise_chars: int
    split: str = "train"


#: Phrases that state the holding. A premise containing one has not been
#: truncated early enough and is dropped rather than used.
VERDICT_RE = re.compile(
    r"complaint\s+is\s+(?:hereby\s+)?(?:dismissed|allowed)"
    r"|complaint\s+stands?\s+dismissed"
    r"|repudiation\s+(?:is|was)\s+(?:upheld|set\s+aside)"
    r"|award\s*/\s*order"
    r"|complain(?:t|ant)\s+fails?\s+to\s+succeed"
    r"|complaint\s+succeeds"
    r"|directed\s+to\s+(?:pay|settle)"
    r"|in\s+the\s+result"
    r"|no\s+relief"
    r"|decision\s+of\s+the\s+respondent\s+.{0,40}(?:upheld|set\s+aside)",
    re.I,
)


@dataclass
class ArmResult:
    name: str
    accuracy: float
    accuracy_std: float
    macro_f1: float
    macro_f1_std: float
    ece: float
    brier: float
    ece_calibrated: float
    brier_calibrated: float
    accuracy_ci: tuple[float, float, float]
    n_test: int
    n_folds: int
    fold_accuracies: list[float] = field(default_factory=list)
    reliability: list[dict] = field(default_factory=list)
    reliability_calibrated: list[dict] = field(default_factory=list)


def build_examples(
    awards: list[dict], *, line: str = "health", drop_leaked: bool = True
) -> list[Example]:
    """Build the B2 examples.

    ``drop_leaked=False`` keeps premises whose holding survived truncation.
    Only the leakage audit should use it: training on them is cheating, but
    the audit cannot measure a leak it has already filtered away.
    """
    out: list[Example] = []
    for award in awards:
        y = TARGET.get(award["outcome"])
        if y is None or award["line"] != line:
            continue
        text = award["full_text"]
        if len(text) > MAX_AWARD_CHARS:
            continue
        premise, _ = truncate_premise(text)
        if len(premise) < MIN_PREMISE_CHARS:
            continue
        # Drop premises where the holding survived truncation. Small (~2.5%)
        # but they are exactly the examples a model would learn to cheat on.
        if drop_leaked and VERDICT_RE.search(premise):
            continue
        out.append(Example(
            award_id=award["award_id"],
            source_doc=award["source_doc"],
            y=y,
            premise=premise,
            # From the premise, never the stored column: that was derived from
            # the full text and carries the ombudsman's own reasoning.
            grounds=[g.value for g in classify_grounds(premise)],
            insurer=award.get("insurer_normalised"),
            centre=award.get("centre"),
            year=award.get("award_year"),
            line=award["line"],
            sum_insured=award.get("sum_insured"),
            premise_chars=len(premise),
        ))
    return out


def assign_splits(examples: list[Example], *, test_frac: float = 0.2) -> None:
    """Split by source document, for the same reason as A3: bundles share a
    centre, a decade and a house style."""
    import hashlib

    docs = sorted({e.source_doc for e in examples},
                  key=lambda d: hashlib.sha1(d.encode()).hexdigest())
    n_test = max(int(len(docs) * test_frac), 1)
    test_docs = set(docs[:n_test])
    for e in examples:
        e.split = "test" if e.source_doc in test_docs else "train"


def grouped_document_folds(
    y: np.ndarray, groups: np.ndarray, n_splits: int
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Grouped k-fold over source documents, never collapsing to one fold.

    The health corpus arrives as a handful of large PDF bundles, so a single
    held-out split is a split of *documents*, not of claims. Across the four
    documents one such split selected, the base rate ran 64%, 80%, 95% and
    43%: an accuracy measured that way describes the draw rather than the
    model. Every fold here holds out whole documents, so no award is scored by
    a model that saw its siblings.

    ``n_splits`` is clamped to the number of documents, because GroupKFold
    cannot make more folds than there are groups.
    """
    from sklearn.model_selection import GroupKFold

    n_docs = len(set(groups.tolist()))
    return list(GroupKFold(n_splits=max(min(n_splits, n_docs), 2))
                .split(np.zeros(len(y)), y, groups))


def calibration_slice(
    tr_idx: np.ndarray, groups: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Carve the calibration slice out of the training fold, split by document.

    Isotonic regression fitted on the very predictions it is then scored on is
    a lookup table, not a calibrator. It drove ECE to exactly 0.0000 for every
    arm including the majority baseline — and a constant predictor cannot be
    perfectly calibrated, which is the impossibility that exposed the leak.

    Returns ``(fit_idx, cal_idx)``: disjoint, sharing no source document, and
    both drawn from the training fold, so the calibrator only ever sees
    out-of-sample predictions and never touches the test fold.
    """
    tr_groups = groups[tr_idx]
    docs = sorted(set(tr_groups.tolist()))
    cal_docs = set(docs[: max(len(docs) // 4, 1)])
    cal_mask = np.array([g in cal_docs for g in tr_groups], dtype=bool)
    if cal_mask.all():
        # A single-document fold has nothing to hold out. Calibrating on the
        # whole of it would be the leak again, so calibrate on nothing.
        cal_mask = np.zeros(len(tr_groups), dtype=bool)
    return tr_idx[~cal_mask], tr_idx[cal_mask]


def majority_probability(y_train: np.ndarray) -> float:
    """The majority baseline's constant answer: the class it actually saw most.

    Degenerate on purpose — 0.0 or 1.0, never the base rate — because the
    baseline is a hard classifier and its confidence of 1.0 is what makes its
    ECE worth reading.

    Any formulation that folds the two directions together, ``max(p, 1 - p)``
    being the tempting one, inverts the baseline whenever the majority class
    is 0: it then predicts the opposite of what it learned, and scored 0.812
    by being wrong on purpose.
    """
    return float(y_train.mean() >= 0.5)


def featurise(
    train: list[Example], test: list[Example]
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Metadata features only: grounds, insurer, centre, year, size."""
    top_insurers = sorted({e.insurer for e in train if e.insurer})
    top_centres = sorted({e.centre for e in train if e.centre})

    names = (
        [f"ground:{g.value}" for g in GROUNDS]
        + [f"insurer:{i}" for i in top_insurers]
        + [f"centre:{c}" for c in top_centres]
        + ["year", "n_grounds", "log_premise_chars", "has_sum_insured", "log_sum_insured"]
    )

    def row(e: Example) -> list[float]:
        vec = [1.0 if g.value in e.grounds else 0.0 for g in GROUNDS]
        vec += [1.0 if e.insurer == i else 0.0 for i in top_insurers]
        vec += [1.0 if e.centre == c else 0.0 for c in top_centres]
        vec += [
            float(e.year or 2010),
            float(len(e.grounds)),
            float(np.log1p(e.premise_chars)),
            1.0 if e.sum_insured else 0.0,
            float(np.log1p(e.sum_insured or 0.0)),
        ]
        return vec

    return (np.array([row(e) for e in train], dtype=np.float32),
            np.array([row(e) for e in test], dtype=np.float32),
            names)


def text_features(train: list[Example], test: list[Example], *, dims: int = 200):
    """TF-IDF reduced by SVD. Cheap, and a fair stand-in for 'plus text'."""
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer

    vec = TfidfVectorizer(max_features=40_000, ngram_range=(1, 2),
                          min_df=3, sublinear_tf=True, strip_accents="unicode")
    xtr = vec.fit_transform([e.premise for e in train])
    xte = vec.transform([e.premise for e in test])
    svd = TruncatedSVD(n_components=min(dims, xtr.shape[1] - 1), random_state=0)
    return svd.fit_transform(xtr).astype(np.float32), svd.transform(xte).astype(np.float32)


def score_arm(
    name: str,
    y_test: np.ndarray,
    proba: np.ndarray,
    *,
    calibrated: np.ndarray | None = None,
) -> ArmResult:
    """Score one arm, raw and recalibrated."""
    pred = (proba >= 0.5).astype(int)
    labels = ["dismissed", "allowed"]
    report = classification_report(
        [labels[i] for i in y_test], [labels[i] for i in pred], labels
    )
    # Confidence in the *predicted* class, which is what a user is shown.
    conf = np.where(pred == 1, proba, 1 - proba)
    cal = calibration_report(conf.tolist(), (pred == y_test).tolist())

    if calibrated is None:
        cal2 = cal
    else:
        pred2 = (calibrated >= 0.5).astype(int)
        conf2 = np.where(pred2 == 1, calibrated, 1 - calibrated)
        cal2 = calibration_report(conf2.tolist(), (pred2 == y_test).tolist())

    return ArmResult(
        name=name,
        accuracy=report.accuracy,
        accuracy_std=0.0,
        macro_f1=report.macro_f1,
        macro_f1_std=0.0,
        ece=cal.ece, brier=cal.brier,
        ece_calibrated=cal2.ece, brier_calibrated=cal2.brier,
        accuracy_ci=bootstrap_ci((pred == y_test).astype(float).tolist()),
        n_test=len(y_test),
        n_folds=1,
        reliability=cal.bins,
        reliability_calibrated=cal2.bins,
    )


def _make_models():
    """The ladder. Each arm adds one thing to the arm above it."""
    import lightgbm as lgb
    from sklearn.linear_model import LogisticRegression

    return [
        ("logreg (metadata)", False,
         lambda: LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced")),
        ("lightgbm (metadata)", False,
         lambda: lgb.LGBMClassifier(n_estimators=400, learning_rate=0.05, num_leaves=31,
                                    class_weight="balanced", verbose=-1, random_state=0)),
        ("lightgbm (metadata + tfidf)", True,
         lambda: lgb.LGBMClassifier(n_estimators=600, learning_rate=0.05, num_leaves=63,
                                    class_weight="balanced", verbose=-1, random_state=0)),
    ]


def run(n_splits: int = 5) -> list[ArmResult]:
    from sklearn.calibration import IsotonicRegression

    awards = [json.loads(line) for line in AWARDS.open(encoding="utf-8")]
    examples = build_examples(awards)
    y_all = np.array([e.y for e in examples])
    groups = np.array([e.source_doc for e in examples])
    n_docs = len(set(groups))

    print(f"B2: {len(examples)} leak-free examples from {n_docs} source documents")
    print(f"    overall base rate allowed = {y_all.mean():.1%}")
    print(f"    grouped {n_splits}-fold CV over documents "
          f"(a single split of {n_docs} documents is not representative)")

    folds = grouped_document_folds(y_all, groups, n_splits)

    # Out-of-fold predictions, so every example is predicted exactly once by a
    # model that never saw its document.
    oof: dict[str, np.ndarray] = {}
    fold_acc: dict[str, list[float]] = {}
    fold_f1: dict[str, list[float]] = {}
    labels = ["dismissed", "allowed"]

    arms = _make_models()
    for name, _, _ in arms:
        oof[name] = np.zeros(len(examples))
        fold_acc[name] = []
        fold_f1[name] = []
    oof["majority"] = np.zeros(len(examples))
    fold_acc["majority"] = []
    fold_f1["majority"] = []

    oof_cal: dict[str, np.ndarray] = {name: np.zeros(len(examples))
                                      for name in list(oof)}

    for fold_i, (tr_idx, te_idx) in enumerate(folds, 1):
        test = [examples[i] for i in te_idx]
        ytr, yte = y_all[tr_idx], y_all[te_idx]

        # Calibration slice carved out of THIS fold's training data, grouped
        # by document so the isotonic fit never sees a document the model
        # trained on. Fitting isotonic on the predictions it is then scored on
        # drives ECE to exactly 0.0000 for every arm, majority included, which
        # is how the first version of this looked "perfectly calibrated".
        fit_idx, cal_idx = calibration_slice(tr_idx, groups)
        fit_rows = [examples[i] for i in fit_idx]
        cal_rows = [examples[i] for i in cal_idx]

        # Majority baseline: the probability of the positive class under the
        # training distribution, applied to every test item. Writing this as
        # `p if p else 1 - p` silently inverts the baseline whenever the
        # majority class is 0, which made it score 0.812 by predicting the
        # opposite of what it had learned.
        p_majority = majority_probability(ytr)
        oof["majority"][te_idx] = p_majority
        oof_cal["majority"][te_idx] = p_majority
        pred = np.full(len(yte), int(p_majority >= 0.5))
        fold_acc["majority"].append(float((pred == yte).mean()))
        fold_f1["majority"].append(classification_report(
            [labels[i] for i in yte], [labels[i] for i in pred], labels).macro_f1)

        # Features are fitted on the fit slice only. Building the insurer and
        # centre vocabularies from the whole fold would let the calibration
        # documents shape the feature space they are meant to be held out of.
        xfit, xte, _ = featurise(fit_rows, test)
        _, xcal, _ = featurise(fit_rows, cal_rows)
        tfit = tte = tcal = None

        for name, needs_text, make in arms:
            if needs_text:
                if tfit is None:
                    tfit, tte = text_features(fit_rows, test)
                    _, tcal = text_features(fit_rows, cal_rows)
                xa = np.hstack([xfit, tfit])
                xb = np.hstack([xte, tte])
                xc = np.hstack([xcal, tcal])
            else:
                xa, xb, xc = xfit, xte, xcal

            model = make()
            model.fit(xa, y_all[fit_idx])
            proba = model.predict_proba(xb)[:, 1]
            oof[name][te_idx] = proba

            # Isotonic on the held-out calibration documents, then applied to
            # this fold's test predictions.
            try:
                iso = IsotonicRegression(out_of_bounds="clip").fit(
                    model.predict_proba(xc)[:, 1], y_all[cal_idx]
                )
                oof_cal[name][te_idx] = iso.predict(proba)
            except ValueError:
                oof_cal[name][te_idx] = proba

            pred = (proba >= 0.5).astype(int)
            fold_acc[name].append(float((pred == yte).mean()))
            fold_f1[name].append(classification_report(
                [labels[i] for i in yte], [labels[i] for i in pred], labels).macro_f1)

        print(f"    fold {fold_i}/{len(folds)}: {len(test)} test, "
              f"allowed={yte.mean():.0%}, cal={len(cal_rows)}  "
              + "  ".join(f"{n.split()[0]}={fold_acc[n][-1]:.3f}" for n, _, _ in arms))

    results: list[ArmResult] = []
    for name in ["majority"] + [n for n, _, _ in arms]:
        r = score_arm(name, y_all, oof[name], calibrated=oof_cal[name])
        r.accuracy_std = float(np.std(fold_acc[name]))
        r.macro_f1_std = float(np.std(fold_f1[name]))
        r.fold_accuracies = fold_acc[name]
        r.n_folds = len(folds)
        results.append(r)

    # The per-example material. Summary statistics cannot be re-analysed:
    # a clustered standard error, a paired comparison between two arms, and an
    # equal-mass ECE all need the individual predictions and the cluster each
    # belongs to. Returning only the summaries made the first version of this
    # experiment un-reanalysable without a full re-run.
    fold_of = np.full(len(examples), -1, dtype=int)
    for i, (_, te_idx) in enumerate(folds):
        fold_of[te_idx] = i
    predictions = {
        "example_ids": [e.award_id for e in examples],
        "source_docs": [e.source_doc for e in examples],
        "y_true": y_all.astype(int).tolist(),
        "fold": fold_of.tolist(),
        "p_allowed": {name: oof[name].tolist() for name in oof},
        "p_allowed_calibrated": {name: oof_cal[name].tolist() for name in oof_cal},
    }
    return results, predictions


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(RUNS_DIR / "results.json"))
    args = ap.parse_args()

    results, predictions = run()

    print(f"\n{'arm':<30} {'acc':>14} {'macro-F1':>15} {'ECE':>7} {'Brier':>7} "
          f"{'ECE(cal)':>9}")
    print("-" * 88)
    for r in results:
        print(f"{r.name:<30} {r.accuracy:>7.3f} ±{r.accuracy_std:<5.3f} "
              f"{r.macro_f1:>8.3f} ±{r.macro_f1_std:<5.3f} "
              f"{r.ece:>7.4f} {r.brier:>7.4f} {r.ece_calibrated:>9.4f}")
    print(f"\n  ± is the standard deviation across {results[0].n_folds} document-grouped folds.")
    print("  Accuracy is pooled over out-of-fold predictions, so every example")
    print("  was predicted by a model that never saw its source document.")

    best = max(results, key=lambda r: r.macro_f1)
    majority = next(r for r in results if r.name == "majority")
    mean, lo, hi = best.accuracy_ci
    print(f"\nbest by macro-F1: {best.name}")
    print(f"  accuracy {mean:.3f}  95% CI [{lo:.3f}, {hi:.3f}]  n={best.n_test}")
    print(f"  majority baseline: {majority.accuracy:.3f} acc, "
          f"{majority.macro_f1:.3f} macro-F1")
    print(f"  lift over majority: {best.accuracy - majority.accuracy:+.3f} acc, "
          f"{best.macro_f1 - majority.macro_f1:+.3f} macro-F1")
    print("  per-fold accuracy: "
          + ", ".join(f"{a:.3f}" for a in best.fold_accuracies))
    print(f"  isotonic recalibration moved ECE {best.ece:.4f} -> "
          f"{best.ece_calibrated:.4f}")

    print(f"\nreliability, {best.name} (raw):")
    print("  bin          n    conf     acc     gap")
    for b in best.reliability:
        if b["count"]:
            print(f"  {b['lo']:.1f}-{b['hi']:.1f} {b['count']:>6} "
                  f"{b['confidence']:>7.3f} {b['accuracy']:>7.3f} "
                  f"{b['confidence'] - b['accuracy']:>+7.3f}")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps([asdict(r) for r in results], indent=2), encoding="utf-8")
    print(f"\n-> {out}")

    from ..runprov import write_json
    preds_path = write_json(
        out.parent / "predictions.json", predictions,
        script=__file__, seed=0,
        inputs=[ROOT / "data" / "processed" / "awards.jsonl"],
        n_examples=len(predictions["y_true"]),
        n_documents=len(set(predictions["source_docs"])),
        arms=sorted(predictions["p_allowed"]),
    )
    print(f"-> {preds_path}  (per-example, for re-analysis without re-running)")


if __name__ == "__main__":
    main()
