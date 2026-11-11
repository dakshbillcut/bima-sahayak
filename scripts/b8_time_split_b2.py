"""B8 item 6: B2 outcome prediction on a time split (earlier years -> later years).

Rule, fixed before running: dated health examples (B2's own example builder,
deduplicated main corpus), sorted by award year; the **test set is the latest
years that together hold at least 20%** of dated examples; the rest is train.
Isotonic calibration is fitted on the **latest training years holding at
least 20% of train** (a model fitted on the remaining earlier years), never on
test. Arms: majority baseline and B2's ladder (logreg metadata, LightGBM
metadata, LightGBM metadata + TF-IDF). Metrics on test: accuracy with a
bootstrap interval, Brier score, equal-mass ECE (10 bins), raw and calibrated.
Reported beside B2's grouped-document folds.

    BIMA_DATA_ROOT=<data checkout> python scripts/b8_time_split_b2.py
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.metrics import bootstrap_ci  # noqa: E402
from bima.eval.stats import ece_equal_mass  # noqa: E402
from bima.models import outcome_prediction as op  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"


def cut_latest(years: list[int], frac: float) -> int:
    """Smallest year Y such that examples with year >= Y are at least ``frac``."""
    counts = Counter(years)
    total, acc = len(years), 0
    for y in sorted(counts, reverse=True):
        acc += counts[y]
        if acc >= frac * total:
            return y
    return min(counts)


def metrics(y: np.ndarray, p: np.ndarray) -> dict:
    pred = (p >= 0.5).astype(int)
    correct = (pred == y)
    conf = np.where(pred == 1, p, 1 - p)
    ci = bootstrap_ci(correct.astype(float).tolist(), n_boot=10_000)
    ece, _ = ece_equal_mass(conf.tolist(), correct.tolist(), n_bins=10)
    return {"accuracy": round(float(correct.mean()), 4), "accuracy_ci": [round(ci[1], 4), round(ci[2], 4)],
            "brier": round(float(np.mean((p - y) ** 2)), 4),
            "ece_equal_mass": round(float(ece), 4)}


def main() -> None:
    from sklearn.isotonic import IsotonicRegression

    awards = [json.loads(x) for x in (DATA / "awards.jsonl").open(encoding="utf-8")]
    ex = [e for e in op.build_examples(awards) if e.year]
    years = [int(e.year) for e in ex]
    t_cut = cut_latest(years, 0.20)
    train = [e for e in ex if int(e.year) < t_cut]
    test = [e for e in ex if int(e.year) >= t_cut]
    c_cut = cut_latest([int(e.year) for e in train], 0.20)
    fit = [e for e in train if int(e.year) < c_cut]
    cal = [e for e in train if int(e.year) >= c_cut]
    y_fit = np.array([e.y for e in fit])
    y_cal = np.array([e.y for e in cal])
    y_te = np.array([e.y for e in test])
    out = {"rule": "test = latest years holding >= 20% of dated examples; calibration = latest "
                   "train years holding >= 20% of train",
           "test_years_from": t_cut, "calibration_years_from": c_cut,
           "n": {"fit": len(fit), "calibration": len(cal), "test": len(test),
                 "undated_dropped": len(op.build_examples(awards)) - len(ex)},
           "base_rate_allowed": {"fit": round(float(y_fit.mean()), 4),
                                 "test": round(float(y_te.mean()), 4)},
           "years": dict(sorted(Counter(years).items())), "arms": {}}
    maj = op.majority_probability(y_fit)
    out["arms"]["majority"] = {"raw": metrics(y_te, np.full(len(y_te), maj))}
    for name, uses_text, make in op._make_models():
        xf, xt, _ = op.featurise(fit, test)
        _, xc, _ = op.featurise(fit, cal)
        if uses_text:
            tf, tt = op.text_features(fit, test)
            _, tc = op.text_features(fit, cal)
            xf, xt, xc = np.hstack([xf, tf]), np.hstack([xt, tt]), np.hstack([xc, tc])
        model = make().fit(xf, y_fit)
        p_te = model.predict_proba(xt)[:, 1]
        p_cal = model.predict_proba(xc)[:, 1]
        iso = IsotonicRegression(out_of_bounds="clip").fit(p_cal, y_cal)
        out["arms"][name] = {"raw": metrics(y_te, p_te), "calibrated": metrics(y_te, iso.predict(p_te))}
    write_json(ROOT / "results" / "b8_b2_time_split.json", out, script=__file__,
               inputs=[DATA / "awards.jsonl"])
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
