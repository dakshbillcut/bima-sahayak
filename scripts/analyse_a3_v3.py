"""B2 analysis: A3 health v3 (reports/B2_design.md).

Encoder arms: ``runs/a3_v3/test/<arm>-lr<lr>-s<seed>.json`` (5 seeds, chosen
lr). Prompted arms: ``runs/a3_v3_prompted/rows.jsonl`` (each run is one
"seed"; unparsed answers count as wrong). Per arm: seed-mean macro-F1 with an
award-clustered percentile bootstrap (10,000 resamples, seeds averaged in each
resample), per-class F1, seed sd (across seeds) and item sd (bootstrap sd),
per-book macro-F1. Paired differences (each fine-tuned arm minus the best
prompted arm; InLegalBERT+CNLI minus InLegalBERT) with bootstrap intervals and
two-sided bootstrap p-values, Benjamini-Hochberg over that family. Old v. new:
v2's macro-F1 per arm from results/a3_v2.json.

L10 (amendment 2 of reports/B2_design.md, 27 Nov): pass^k for prompted arms
with k >= 2 runs; a secondary BH family, each Sonnet 5.5 / Opus 5.5 arm minus
3-shot Haiku 5.5; and, when the best prompted arm is no longer 3-shot Haiku
5.5, the earlier primary family against it, kept for continuity.

    BIMA_DATA_ROOT=<data checkout> python scripts/analyse_a3_v3.py
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.stats import benjamini_hochberg  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "a3_entailment_v3"
LABELS = ["ENTAILED", "CONTRADICTED", "NOT_MENTIONED"]
N_BOOT, SEED = 10_000, 20261111
V2_NAME = {"bert-base": "bert-base-uncased", "legal-bert": "legal-bert-base-uncased",
           "InLegalBERT": "InLegalBERT", "ModernBERT-large": "ModernBERT-large",
           "InLegalBERT+CNLI": "InLegalBERT +CNLI",
           "zero_shot@claude-haiku-4-5": "zero_shot@anthropic", "3_shot@claude-haiku-4-5": "3_shot@anthropic",
           "zero_shot@google/gemini-2.5-flash-lite": "zero_shot@google",
           "3_shot@google/gemini-2.5-flash-lite": "3_shot@google"}


HAIKU55_REF = "3_shot@claude-haiku-5-5"
FRONTIER = ("claude-sonnet-5-5", "claude-opus-5-5")


def pass_k(gold, runs):
    """Share of items right on every run (unparsed = wrong); None for one run."""
    if len(runs) < 2:
        return None
    return float(np.mean(np.all([r == gold for r in runs], axis=0)))


def per_class(gold, pred):
    out = []
    for k in range(len(LABELS)):
        tp = np.sum((pred == k) & (gold == k))
        fp = np.sum((pred == k) & (gold != k))
        fn = np.sum((pred != k) & (gold == k))
        out.append(0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return out


def macro(gold, pred):
    return float(np.mean(per_class(gold, pred)))


def main() -> None:
    test = [json.loads(x) for x in (DATA / "test.jsonl").open(encoding="utf-8")]
    idx = {r["example_id"]: i for i, r in enumerate(test)}
    gold = np.array([LABELS.index(r["label"]) for r in test])
    award = np.array([r["award_id"] for r in test])
    book = np.array([r["source_doc"].casefold() for r in test])
    arms: dict[str, list[np.ndarray]] = defaultdict(list)
    kinds = {}
    for f in sorted((ROOT / "runs" / "a3_v3" / "test").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        pred = np.full(len(test), -9)
        for e, p in zip(d["example_ids"], d["predictions"], strict=True):
            pred[idx[e]] = LABELS.index(p)
        arms[d["arm"]].append(pred)
        kinds[d["arm"]] = "fine-tuned"
    rows_f = ROOT / "runs" / "a3_v3_prompted" / "rows.jsonl"
    if rows_f.exists():
        runs = defaultdict(lambda: np.full(len(test), -9))
        for r in map(json.loads, rows_f.read_text(encoding="utf-8").splitlines()):
            key = (f"{r['arm']}@{r['model']}", r["run"])
            if r["pred"] in LABELS:
                runs[key][idx[r["example_id"]]] = LABELS.index(r["pred"])
            else:
                _ = runs[key]                     # unparsed: stays -9, counted wrong
        for (arm, _), pred in sorted(runs.items()):
            arms[arm].append(pred)
            kinds[arm] = "prompted"
    clusters = np.unique(award)
    members = [np.flatnonzero(award == c) for c in clusters]
    rng = np.random.default_rng(SEED)
    boot = {a: np.empty(N_BOOT) for a in arms}
    for b in range(N_BOOT):
        pick = np.concatenate([members[i] for i in rng.integers(0, len(clusters), len(clusters))])
        for a, rs in arms.items():
            boot[a][b] = np.mean([macro(gold[pick], r[pick]) for r in rs])

    def ci(x):
        return [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]

    v2 = {}
    v2f = ROOT / "results" / "a3_v2.json"
    if v2f.exists():
        v2 = json.loads(v2f.read_text(encoding="utf-8"))["arms"]
    v2c = ROOT / "results" / "a3_v2_claude_models.json"   # the 5.5-generation arms on v2 (351 ex.)
    if v2c.exists():
        for r in json.loads(v2c.read_text(encoding="utf-8"))["arms"]:
            v2.setdefault(r["arm"], {"macro_f1": round(r["macro_f1"], 4)})
    out = {"test": {"examples": len(test), "awards": len(clusters), "books": sorted(set(book))},
           "arms": {}, "comparisons": []}
    for a, rs in arms.items():
        point = float(np.mean([macro(gold, r) for r in rs]))
        pcs = np.mean([per_class(gold, r) for r in rs], axis=0)
        prior = next((v for k, v in v2.items() if k == a or k == V2_NAME.get(a, "")), None)
        out["arms"][a] = {
            "kind": kinds[a], "runs": len(rs), "macro_f1": round(point, 4), "ci": ci(boot[a]),
            "per_class_f1": {LABELS[k]: round(float(pcs[k]), 4) for k in range(3)},
            "per_run": [round(macro(gold, r), 4) for r in rs],
            "seed_sd": round(float(np.std([macro(gold, r) for r in rs], ddof=1)), 4) if len(rs) > 1 else None,
            "item_sd": round(float(np.std(boot[a])), 4),
            "by_book": {bk: round(float(np.mean([macro(gold[book == bk], r[book == bk]) for r in rs])), 4)
                        for bk in sorted(set(book))},
            "v2_macro_f1": prior["macro_f1"] if prior else None}
    prompted = [a for a in arms if kinds[a] == "prompted"]
    best = max(prompted, key=lambda a: out["arms"][a]["macro_f1"]) if prompted else None

    def family(pairs):
        labels, ps, rows = [], [], []
        for a, b in pairs:
            d = boot[a] - boot[b]
            point = out["arms"][a]["macro_f1"] - out["arms"][b]["macro_f1"]
            p = float(min(1.0, 2 * min(np.mean(d <= 0), np.mean(d >= 0))))
            labels.append(f"{a} - {b}")
            ps.append(p)
            rows.append({"a": a, "b": b, "diff": round(point, 4), "ci": ci(d), "p_boot": round(p, 5)})
        return [{**r, "p_bh": round(c.p_adj, 5), "significant_bh": c.significant, "family_size": len(ps)}
                for r, c in zip(rows, benjamini_hochberg(ps, labels), strict=True)] if ps else []

    def primary(ref):
        pairs = [(a, ref) for a in arms if kinds[a] == "fine-tuned"] if ref else []
        if "InLegalBERT+CNLI" in arms and "InLegalBERT" in arms:
            pairs.append(("InLegalBERT+CNLI", "InLegalBERT"))
        return family(pairs)

    out["comparisons"] = primary(best)
    if HAIKU55_REF in arms:
        if best != HAIKU55_REF:
            out["comparisons_vs_haiku55_3shot"] = primary(HAIKU55_REF)
        frontier = [a for a in prompted if a.split("@", 1)[1] in FRONTIER]
        if frontier:
            out["comparisons_frontier_vs_haiku55"] = family([(a, HAIKU55_REF) for a in sorted(frontier)])
    for a in prompted:
        out["arms"][a]["pass_k"] = (None if (pk := pass_k(gold, arms[a])) is None else round(pk, 4))
    out["best_prompted"] = best
    out["method"] = ("seed-mean macro-F1; award-clustered percentile bootstrap, 10,000 resamples, "
                     f"seed {SEED}; seeds averaged within each resample; unparsed answers wrong")
    write_json(ROOT / "results" / "a3_v3.json", out, script=__file__, inputs=[DATA / "test.jsonl"])
    for a, v in sorted(out["arms"].items(), key=lambda kv: -kv[1]["macro_f1"]):
        print(f"{a:34} {v['macro_f1']:.4f} {v['ci']} runs={v['runs']} seed_sd={v['seed_sd']} v2={v['v2_macro_f1']}")
    for key in ("comparisons", "comparisons_vs_haiku55_3shot", "comparisons_frontier_vs_haiku55"):
        for c in out.get(key, []):
            print(key, c)


if __name__ == "__main__":
    main()
