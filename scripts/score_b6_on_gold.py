"""B6 / C4: the classifier and its baselines scored on the two people's labels; the thresholds.

    python scripts/score_b6_on_gold.py      # no GPU, no API

Methods are pre-registered in reports/B6_dicey_terms.md §2 (27 Nov 2026):

* **Item 1** (§2.1): per flag precision, recall (Wilson) and F1 (document-cluster bootstrap)
  with positives, on the test set and on all 300; macro-F1 over the flags with positives
  (``conflicting`` only with >= 5) and micro-F1 on the same flags, with intervals; against the
  interim primary gold and against each annotator alone. Arms: the classifier (mean of five
  ModernBERT-large seeds at 0.50; the first training and, once it exists, the retrained one of
  item 3), both pre-label families, the LLM zero-shot of item 4 (if its run exists), and the four
  rule detectors of item 4 (each on its own flag).
* **Item 2** (§2.2): per shown flag, thresholds by 5-fold cross-validation grouped by document
  over all labelled clauses, OOF precision with unweighted and stratum-weighted bootstrap
  intervals, the supported / possible decision, and the threshold for the product.

Gold: ``data/benchmarks/b6/gold.json`` (``scripts/import_term_review.py``). Classifier
probabilities: ``results/a3_clause_probs_v1.json`` (first training) and
``results/a3_clause_probs.json`` (whatever the product uses; the retrained model after item 3).
Writes ``results/b6_gold_scores.json``.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.b6_human import (  # noqa: E402
    choose_threshold,
    f1_of,
    grouped_folds,
    macro_flag_set,
    oof_predictions,
    prf,
)
from bima.models.term_prelabel import FLAGS  # noqa: E402
from bima.runprov import write_json  # noqa: E402

GOLD = ROOT / "data" / "benchmarks" / "b6" / "gold.json"
SAMPLE = ROOT / "tools" / "term_review" / "gold_sample.json"
PROBS_V1 = ROOT / "results" / "a3_clause_probs_v1.json"
PROBS = ROOT / "results" / "a3_clause_probs.json"
PRE = ROOT / "runs" / "b6" / "full"
ZEROSHOT = ROOT / "results" / "b6_zeroshot_sonnet55.jsonl"
RULES = ROOT / "results" / "b6_rule_baselines.json"
OUT = ROOT / "results" / "b6_gold_scores.json"
SHOWN = ["ambiguous", "discretionary", "undefined_term", "hidden_limitation"]
TARGET, MIN_PRED, CUT = 0.80, 10, 0.50
SEED, N_BOOT, K, ROBUST_SEEDS = 20261127, 10_000, 5, range(1, 21)
OLD_MACRO = 0.368          # 387f786, hub set, one reader (superseded)


class Boot:
    """Document-cluster bootstrap as row weights: replicate b counts how often each document is drawn."""

    def __init__(self, docs: list[str], seed: int = SEED, n_boot: int = N_BOOT):
        uniq = sorted(set(docs))
        idx = np.array([uniq.index(d) for d in docs])
        rng = np.random.default_rng(seed)
        counts = rng.multinomial(len(uniq), [1 / len(uniq)] * len(uniq), size=n_boot)
        self.W = counts[:, idx].astype(float)          # (n_boot, rows)

    @staticmethod
    def pct(draws: np.ndarray) -> list[float] | None:
        draws = draws[np.isfinite(draws)]
        if not draws.size:
            return None
        lo, hi = np.percentile(draws, [2.5, 97.5])
        return [round(float(lo), 4), round(float(hi), 4)]

    def counts(self, gold: np.ndarray, pred: np.ndarray, weights: np.ndarray | None = None):
        """gold in {-1, 0, 1} (-1 = no gold for this flag), pred in {0, 1}; per-replicate TP, FP, FN."""
        w = self.W if weights is None else self.W * weights
        has = gold >= 0
        tp = w @ ((gold == 1) & (pred == 1) & has).astype(float)
        fp = w @ ((gold == 0) & (pred == 1) & has).astype(float)
        fn = w @ ((gold == 1) & (pred == 0) & has).astype(float)
        return tp, fp, fn


def f1_draws(tp, fp, fn):
    d = 2 * tp + fp + fn
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(d > 0, 2 * tp / d, np.nan)


def score_arm(pred: dict[str, dict[str, int]], rows: list[dict], gold_key, flags_for_arm, macro_flags,
              boot: Boot | None) -> dict:
    """pred: text_id -> flag -> 0/1. gold_key(row) -> labels dict. Returns per flag, macro, micro."""
    out: dict = {"flags": {}}
    G = {f: np.array([gold_key(r).get(f, -1) for r in rows]) for f in flags_for_arm}
    P = {f: np.array([pred.get(r["text_id"], {}).get(f, 0) for r in rows]) for f in flags_for_arm}
    for f in flags_for_arm:
        pairs = [(int(g), int(p)) for g, p in zip(G[f], P[f], strict=True) if g >= 0]
        row = prf(pairs)
        if boot is not None:
            row["f1_ci"] = boot.pct(f1_draws(*boot.counts(G[f], P[f])))
        out["flags"][f] = row
    mf = [f for f in macro_flags if f in flags_for_arm]
    if len(mf) == len(macro_flags) and mf:
        f1s = [out["flags"][f]["f1"] or 0.0 for f in mf]
        out["macro_f1"] = round(sum(f1s) / len(f1s), 4)
        tp = sum(out["flags"][f]["tp"] for f in mf)
        fp = sum(out["flags"][f]["fp"] for f in mf)
        fn = sum(out["flags"][f]["fn"] for f in mf)
        out["micro_f1"] = round(f1_of(tp, fp, fn) or 0.0, 4)
        out["micro_counts"] = {"tp": tp, "fp": fp, "fn": fn}
        if boot is not None:
            per = [boot.counts(G[f], P[f]) for f in mf]
            out["macro_f1_ci"] = boot.pct(np.nanmean(np.vstack([f1_draws(*c) for c in per]), axis=0))
            out["micro_f1_ci"] = boot.pct(f1_draws(*(sum(c[k] for c in per) for k in range(3))))
    return out


def load_jsonl(path: Path) -> dict[str, dict]:
    return {r["text_id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def thresholds_cv(probs: dict[str, list[float]], flags: list[str], rows: list[dict], weights: dict[str, float]):
    out = {}
    for f in SHOWN:
        j = flags.index(f)
        sub = [r for r in rows if f in r["labels"]]
        p = [probs[r["text_id"]][j] for r in sub]
        y = [r["labels"][f] for r in sub]
        docs = [r["doc"] for r in sub]
        folds = grouped_folds(docs, K, SEED)
        pred, chosen = oof_predictions(p, y, folds, TARGET, MIN_PRED)
        boot = Boot(docs)
        g, pr = np.array(y), np.array(pred)
        w = np.array([weights[r["stratum"]] for r in sub])
        tp, fp, _ = boot.counts(g, pr)
        tpw, fpw, _ = boot.counts(g, pr, w)
        with np.errstate(divide="ignore", invalid="ignore"):
            ci_u = boot.pct(tp / (tp + fp))
            ci_w = boot.pct(tpw / (tpw + fpw))
        n_pred = int(pr.sum())
        n_tp = int(((g == 1) & (pr == 1)).sum())
        wtp, wpred = float((w * ((g == 1) & (pr == 1))).sum()), float((w * pr).sum())
        full = choose_threshold(list(zip(p, y, strict=True)), TARGET, MIN_PRED)
        robust = []
        for s in ROBUST_SEEDS:
            pp, _ = oof_predictions(p, y, grouped_folds(docs, K, s), TARGET, MIN_PRED)
            k = sum(pp)
            robust.append(sum(a and b for a, b in zip(pp, y, strict=True)) / k if k else None)
        rob = [x for x in robust if x is not None]
        prec_u = n_tp / n_pred if n_pred else None
        prec_w = wtp / wpred if wpred else None
        supported = bool(full is not None and n_pred >= MIN_PRED and ci_u and ci_w
                         and ci_u[0] >= TARGET and ci_w[0] >= TARGET)
        in_sample = None
        if full is not None:
            above = [b for a, b in zip(p, y, strict=True) if a >= full]
            in_sample = {"predicted": len(above), "precision": round(sum(above) / len(above), 4)}
        best = None                     # descriptive: the best precision any t reaches with >= 10 above it
        for step in range(50, 100):
            above = [b for a, b in zip(p, y, strict=True) if a >= step / 100]
            if len(above) < MIN_PRED:
                break
            if best is None or sum(above) / len(above) > best["precision"]:
                best = {"t": step / 100, "predicted": len(above), "precision": round(sum(above) / len(above), 4)}
        out[f] = {"labelled": len(sub), "positives": int(sum(y)), "fold_thresholds": chosen,
                  "best_precision_with_10_predictions_all_300": best,
                  "oof_predicted": n_pred, "oof_tp": n_tp,
                  "oof_precision": None if prec_u is None else round(prec_u, 4), "oof_precision_ci": ci_u,
                  "oof_precision_weighted": None if prec_w is None else round(prec_w, 4),
                  "oof_precision_weighted_ci": ci_w,
                  "oof_recall": round(n_tp / sum(y), 4) if sum(y) else None,
                  "robustness_oof_precision_20_seeds": {"min": round(min(rob), 4) if rob else None,
                                                        "max": round(max(rob), 4) if rob else None,
                                                        "seeds_with_no_prediction": len(robust) - len(rob)},
                  "threshold_all_300": full, "in_sample_at_threshold": in_sample,
                  "supported": supported,
                  "status": "flag" if supported else "possible"}
    return out


def main() -> None:
    gold = json.loads(GOLD.read_text(encoding="utf-8"))
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    weights = {k: v / 100 for k, v in sample["strata"].items()}
    names = list(gold[0]["annotators"])
    golds = {"primary": lambda r: r["labels"]}
    for n in names:
        golds[n] = (lambda r, n=n: r["annotators"][n]["labels"])

    def rows_for(variant: str, split: str):
        keep = []
        for r in gold:
            if split != "all" and r["split"] != split:
                continue
            nac = r["not_a_clause"] if variant == "primary" else r["annotators"][variant]["not_a_clause"]
            if not nac:
                keep.append(r)
        return keep

    arms: dict[str, tuple[dict, list[str]]] = {}
    models = {}
    for key, path in (("classifier_v1", PROBS_V1), ("classifier", PROBS)):
        if not path.exists():
            continue
        p = json.loads(path.read_text(encoding="utf-8"))
        flags = p["flags"]
        models[key] = {"model": p["model"], "silver": p.get("silver", "v1"),
                       "probs": p["clauses"], "flags": flags, "file": str(path.relative_to(ROOT))}
        arms[key] = ({t: {f: int(v[j] >= CUT) for j, f in enumerate(flags)} for t, v in p["clauses"].items()},
                     FLAGS)
    if "classifier" in models and models["classifier"]["silver"] == "v1":
        arms.pop("classifier")           # same model twice until the retrained one exists
        models.pop("classifier")
    for fam in ("claude", "gemini"):
        rows = load_jsonl(PRE / f"{fam}.jsonl")
        arms[f"prelabel_{fam}"] = ({t: {f: int(f in r["flags"]) for f in FLAGS} for t, r in rows.items()}, FLAGS)
    zs_meta = None
    if ZEROSHOT.exists():
        rows = load_jsonl(ZEROSHOT)
        arms["zeroshot_sonnet55"] = ({t: {f: int(f in r["flags"]) for f in FLAGS} for t, r in rows.items()},
                                     FLAGS)
        zs_meta = {"rows": len(rows), "unparsed": sum(not r["ok"] for r in rows.values()),
                   "cost_usd": round(sum(r.get("cost", 0) for r in rows.values()), 4),
                   "covers": "test split only"}
    rule_meta = None
    if RULES.exists():
        rb = json.loads(RULES.read_text(encoding="utf-8"))
        for det, flag in rb["mapping"].items():
            arms[f"rule_{det}"] = ({t: {flag: v[det]} for t, v in rb["predictions"].items()}, [flag])
        rule_meta = {"mapping": rb["mapping"], "file": str(RULES.relative_to(ROOT))}

    res: dict = {"gold": "interim primary (reports/B6_dicey_terms.md §1.1) and each annotator alone",
                 "annotators": names, "cut": CUT, "old_macro_f1_superseded": OLD_MACRO,
                 "models": {k: {kk: vv for kk, vv in v.items() if kk != "probs"} for k, v in models.items()},
                 "zeroshot": zs_meta, "rule_baselines": rule_meta, "item1": {}, "item2": {}}
    for variant in golds:
        for split in ("test", "all"):
            rows = rows_for(variant, split)
            positives = {f: sum(1 for r in rows if golds[variant](r).get(f) == 1) for f in FLAGS}
            mflags = macro_flag_set(positives)
            boot = Boot([r["doc"] for r in rows]) if variant == "primary" else None
            block = {"clauses": len(rows), "positives": positives, "macro_flags": mflags, "arms": {}}
            for arm, (pred, fl) in arms.items():
                if any(r["text_id"] not in pred for r in rows):
                    continue                      # an arm is scored only where it covers every clause
                block["arms"][arm] = score_arm(pred, rows, golds[variant], fl, mflags, boot)
            res["item1"][f"{variant}/{split}"] = block

    primary_all = rows_for("primary", "all")
    for key, m in models.items():
        res["item2"][key] = thresholds_cv(m["probs"], m["flags"], primary_all, weights)
    res["item2_rule"] = (f"lowest t >= 0.50 (step 0.01), precision >= {TARGET}, >= {MIN_PRED} predictions; "
                         f"{K}-fold CV grouped by document (seed {SEED}); supported if the full-data rule "
                         "gives a threshold, >= 10 OOF predictions and both 95% lower bounds >= 0.80")
    res["stratum_weights"] = weights
    inputs = [GOLD, SAMPLE] + [p for p in (PROBS_V1, PROBS, ZEROSHOT, RULES) if p.exists()]
    write_json(OUT, res, script=__file__, seed=SEED, inputs=inputs)

    t = res["item1"]["primary/test"]
    print("test positives", t["positives"], "macro flags", t["macro_flags"])
    for arm, r in t["arms"].items():
        per = " ".join(f"{f[:5]} P{v['precision']} R{v['recall']} F{v['f1']}" for f, v in r["flags"].items())
        print(f"{arm:20s} macro {r.get('macro_f1')} {r.get('macro_f1_ci')} micro {r.get('micro_f1')} | {per}")
    for key, th in res["item2"].items():
        for f, v in th.items():
            print(key, f, v["threshold_all_300"], v["oof_predicted"], v["oof_precision"], v["oof_precision_ci"],
                  v["oof_precision_weighted"], v["oof_precision_weighted_ci"], v["status"])


if __name__ == "__main__":
    main()
