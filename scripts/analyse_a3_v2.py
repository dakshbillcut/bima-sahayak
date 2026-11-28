"""A3 health v2 analysis, exactly as fixed in reports/A3_resplit_design.md.

1. Primary: per arm, seed-mean macro-F1 on the v2 test set, award-clustered
   percentile bootstrap (10,000 resamples; seeds averaged inside each resample).
2. Paired difference, each arm minus zero-shot Claude, same resamples.
3. Book-level: each arm's seed-mean macro-F1 on each test book.
4. Robustness: the clean-141 subset of the Phase 1 test set, from
   results/a3_leakage_audit.json (already scored), reported beside.

Inputs: runs/a3_v2/*.json (encoders), runs/a3_v2_llm/results.json (prompted),
the locked split in data/processed/a3_entailment_v2/.

    BIMA_DATA_ROOT=<checkout with data/processed> python scripts/analyse_a3_v2.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "a3_entailment_v2"
ENC = ROOT / "runs" / "a3_v2"
LLM = ROOT / "runs" / "a3_v2_llm" / "results.json"
LLM_RERUN = ROOT / "runs" / "a3_v2_llm_claude_3shot" / "results.json"
#: Current Claude models (22 Oct addition), if run; each arm must cover the test set.
LLM_MODELS = ROOT / "runs" / "a3_v2_claude_models" / "results.json"
LABELS = ["ENTAILED", "CONTRADICTED", "NOT_MENTIONED"]
ENCODER_ARMS = {
    "bert-base-uncased": "google-bert__bert-base-uncased-ombudsman-s{}.json",
    "legal-bert-base-uncased": "nlpaueb__legal-bert-base-uncased-ombudsman-s{}.json",
    "InLegalBERT": "law-ai__InLegalBERT-ombudsman-s{}.json",
    "InLegalBERT +CNLI": "law-ai__InLegalBERT-cnli-then-ombudsman-s{}.json",
    "ModernBERT-large": "answerdotai__ModernBERT-large-ombudsman-s{}.json",
}
SEEDS = (0, 1, 2)
N_BOOT, SEED = 10_000, 20261014
REFERENCE = "zero_shot@anthropic"


def macro_f1(gold: np.ndarray, pred: np.ndarray) -> float:
    f1s = []
    for k in range(len(LABELS)):
        tp = np.sum((pred == k) & (gold == k))
        fp = np.sum((pred == k) & (gold != k))
        fn = np.sum((pred != k) & (gold == k))
        f1s.append(0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return float(np.mean(f1s))


def complete_prompted_arms(paths: tuple[Path, ...], n_test: int) -> dict[str, dict]:
    """Prompted arms that cover the whole test set, by arm name.

    ``paths[0]`` is the main run; later files may replace an arm it cut short.
    An arm of the main run with no complete version anywhere stops the
    analysis. Silent bug 27: ``run_a3_llm.py`` stopped an arm when its budget
    share ran out and printed a macro-F1 on the examples it reached (A3 v2:
    3-shot Claude, 165 of 351, 0.704 in place of 0.828).
    """
    prompted = {}
    for path in paths:  # the rerun replaces an arm the first run cut short
        if not path.exists():
            continue
        for r in json.loads(path.read_text(encoding="utf-8")):
            if r["n"] == n_test:
                prompted[r["arm"]] = r
    for r in json.loads(paths[0].read_text(encoding="utf-8")):
        if r["arm"] not in prompted:
            sys.exit(f"{r['arm']} covers {r['n']} of {n_test} test examples; not a result")
    return prompted


def main() -> None:
    test = [json.loads(x) for x in (DATA / "test.jsonl").open(encoding="utf-8")]
    order = [r["example_id"] for r in test]
    idx = {e: i for i, e in enumerate(order)}
    gold = np.array([LABELS.index(r["label"]) for r in test])
    award = np.array([r["award_id"] for r in test])
    book = np.array([r["source_doc"].casefold() for r in test])

    arms: dict[str, list[np.ndarray]] = {}
    for name, pattern in ENCODER_ARMS.items():
        runs = []
        for s in SEEDS:
            path = ENC / pattern.format(s)
            if not path.exists():
                sys.exit(f"missing encoder run {path.name}")
            d = json.loads(path.read_text(encoding="utf-8"))
            pred = np.full(len(order), -1)
            for e, p in zip(d["example_ids"], d["predictions"], strict=True):
                pred[idx[e]] = LABELS.index(p)
            assert (pred >= 0).all(), name
            runs.append(pred)
        arms[name] = runs
    prompted = complete_prompted_arms((LLM, LLM_RERUN, LLM_MODELS), len(order))
    for r in prompted.values():
        pred = np.full(len(order), -1)
        for p in r["predictions"]:
            # an unparsed answer counts as wrong: map it to a label it cannot match
            pred[idx[p["example_id"]]] = LABELS.index(p["pred"]) if p["pred"] in LABELS else -9
        arms[r["arm"]] = [pred]

    clusters = np.unique(award)
    members = [np.flatnonzero(award == c) for c in clusters]
    rng = np.random.default_rng(SEED)
    boot = {a: np.empty(N_BOOT) for a in arms}
    for b in range(N_BOOT):
        pick = np.concatenate([members[i] for i in rng.integers(0, len(clusters), len(clusters))])
        for a, runs in arms.items():
            boot[a][b] = np.mean([macro_f1(gold[pick], run[pick]) for run in runs])

    def ci(x: np.ndarray) -> list[float]:
        return [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]

    out_arms = {}
    for a, runs in arms.items():
        point = float(np.mean([macro_f1(gold, r) for r in runs]))
        diff = boot[a] - boot[REFERENCE]
        out_arms[a] = {
            "n_seeds": len(runs),
            "macro_f1": round(point, 4), "macro_f1_ci": ci(boot[a]),
            "per_seed": [round(macro_f1(gold, r), 4) for r in runs],
            f"minus_{REFERENCE}": None if a == REFERENCE else {
                "diff": round(point - float(np.mean([macro_f1(gold, r) for r in arms[REFERENCE]])), 4),
                "ci": ci(diff), "excludes_zero": bool(ci(diff)[0] > 0 or ci(diff)[1] < 0)},
            "by_book": {bk: round(float(np.mean([macro_f1(gold[book == bk], r[book == bk])
                                                 for r in runs])), 4)
                        for bk in sorted(set(book))},
        }
        print(f"{a:<26} {point:.3f} {ci(boot[a])}  vs {REFERENCE}: "
              f"{out_arms[a][f'minus_{REFERENCE}']}")

    audit = ROOT / "results" / "a3_leakage_audit.json"
    robustness = json.loads(audit.read_text(encoding="utf-8")) if audit.exists() else None
    write_json(ROOT / "results" / "a3_v2.json", {
        "test": {"examples": len(order), "awards": len(clusters), "books": sorted(set(book))},
        "method": "seed-mean macro-F1; award-clustered percentile bootstrap, 10,000 resamples, "
                  f"seed {SEED}; unparsed prompted answers count as wrong",
        "arms": out_arms,
        "robustness_clean141": "see results/a3_leakage_audit.json" if robustness else "missing",
    }, script=__file__, inputs=[DATA / "test.jsonl", LLM, LLM_RERUN])


if __name__ == "__main__":
    main()
