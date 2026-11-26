"""B6 / C4: the clause classifier scored on the human labels, and the display threshold.

Human labels: ``data/benchmarks/b6/gold.json`` (300 clauses, 102 dev / 198 test, one
labeller; written by ``scripts/import_term_review.py``). Classifier: the mean
probability of B6's five ModernBERT-large seeds, already computed for every distinct
clause text in ``results/a3_clause_probs.json`` (``scripts/predict_b6_clauses.py``).

Rule (docs/TERM_FLAGS.md §2, fixed before these labels existed): for each flag, the
display threshold is the lowest value from 0.50 in steps of 0.01 at which precision on
the **dev** split is at least 0.80 with at least 10 predictions above it; a flag with no
such value has no threshold. The **test** split is scored once: precision, recall and F1
at 0.50 and at the dev threshold (Wilson intervals), beside the two pre-label families
(Claude Haiku 5.5, Gemini Flash-Lite) as baselines.

    python scripts/score_b6_on_gold.py      # no GPU, no API
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

GOLD = ROOT / "data" / "benchmarks" / "b6" / "gold.json"
PROBS = ROOT / "results" / "a3_clause_probs.json"
OUT = ROOT / "results" / "b6_gold_scores.json"
TARGET, MIN_PRED = 0.80, 10


def ci(k: int, n: int):
    if not n:
        return None
    iv = wilson(k, n)
    return [round(iv.lo, 4), round(iv.hi, 4)]


def prf(pairs: list[tuple[int, int]]) -> dict:
    """pairs of (gold, predicted)."""
    tp = sum(g and p for g, p in pairs)
    fp = sum((not g) and p for g, p in pairs)
    fn = sum(g and (not p) for g, p in pairs)
    pr = tp / (tp + fp) if tp + fp else None
    rc = tp / (tp + fn) if tp + fn else None
    f1 = 2 * pr * rc / (pr + rc) if pr and rc else (0.0 if (pr == 0 or rc == 0) else None)
    return {"tp": tp, "fp": fp, "fn": fn, "positives": tp + fn,
            "precision": round(pr, 4) if pr is not None else None, "precision_ci": ci(tp, tp + fp),
            "recall": round(rc, 4) if rc is not None else None, "recall_ci": ci(tp, tp + fn),
            "f1": round(f1, 4) if f1 is not None else None}


def main() -> None:
    gold = json.loads(GOLD.read_text(encoding="utf-8"))
    probs = json.loads(PROBS.read_text(encoding="utf-8"))
    flags = probs["flags"]
    P = probs["clauses"]
    pre = {fam: {r["text_id"]: r for r in map(json.loads, (ROOT / "runs" / "b6" / "full" / f"{fam}.jsonl")
                                             .read_text(encoding="utf-8").splitlines())}
           for fam in ("claude", "gemini")}
    split = {s: [g for g in gold if g["split"] == s and not g["open"]] for s in ("dev", "test")}
    res: dict = {"labels": "one labeller (owner)", "n": {s: len(v) for s, v in split.items()},
                 "rule": f"lowest t >= 0.50 (step 0.01) with dev precision >= {TARGET} and >= {MIN_PRED} predictions",
                 "flags": {}}
    for i, f in enumerate(flags):
        dev = [(g["labels"][f], P[g["text_id"]][i]) for g in split["dev"] if f in g["labels"]]
        thr = None
        for step in range(50, 100):
            t = step / 100
            above = [y for y, p in dev if p >= t]
            if len(above) >= MIN_PRED and sum(above) / len(above) >= TARGET:
                thr = t
                break
        test = [(g["labels"][f], P[g["text_id"]][i]) for g in split["test"] if f in g["labels"]]
        row = {"dev_positives": sum(y for y, _ in dev), "test_positives": sum(y for y, _ in test),
               "threshold_dev": thr,
               "test_at_0.50": prf([(y, int(p >= 0.5)) for y, p in test]),
               "test_at_threshold": prf([(y, int(p >= thr)) for y, p in test]) if thr is not None else None}
        for fam, rows in pre.items():
            row[f"test_prelabel_{fam}"] = prf([(g["labels"][f], int(f in rows[g["text_id"]]["flags"]))
                                               for g in split["test"] if f in g["labels"] and g["text_id"] in rows])
        res["flags"][f] = row
    # macro-F1 over the same flags for every arm: those with at least one positive test clause
    scored = [f for f, r in res["flags"].items() if r["test_positives"]]
    res["macro_f1_flags"] = scored

    def macro(key: str):
        fs = [res["flags"][f][key]["f1"] or 0.0 for f in scored]
        return round(sum(fs) / len(fs), 4) if fs else None

    res["macro_f1_test_at_0.50"] = macro("test_at_0.50")
    for fam in pre:
        res[f"macro_f1_test_prelabel_{fam}"] = macro(f"test_prelabel_{fam}")
    write_json(OUT, res, script=__file__, inputs=[GOLD, PROBS])
    for f, r in res["flags"].items():
        t = r["test_at_0.50"]
        print(f"{f:18s} dev+ {r['dev_positives']:3d} test+ {r['test_positives']:3d} thr {r['threshold_dev']} | "
              f"@0.50 P {t['precision']} {t['precision_ci']} R {t['recall']} F1 {t['f1']} | "
              f"claude F1 {r['test_prelabel_claude']['f1']} gemini F1 {r['test_prelabel_gemini']['f1']}")
    print("macro-F1 test @0.50:", res["macro_f1_test_at_0.50"], "| claude", res["macro_f1_test_prelabel_claude"],
          "| gemini", res["macro_f1_test_prelabel_gemini"])


if __name__ == "__main__":
    main()
