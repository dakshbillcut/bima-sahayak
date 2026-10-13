"""R2 analysis, as fixed in reports/R2_R3_design.md before the runs.

For each test set (``test_old``: the unchanged Phase 7 test; ``test_recent``):

1. Per arm, seed-mean macro-F1 and accuracy with an award-clustered
   percentile bootstrap (10,000 resamples); every seed is scored on the same
   resample and the seeds averaged, so seeds are never pooled as items.
2. ContractNLI effect per encoder: (+CNLI − plain) seed-mean macro-F1 on the
   same resamples. Primary result: how many of the 4 encoders' intervals
   exclude zero on ``test_old``.
3. Before/after on ``test_old``: R2 against Phase 7 (``results/a3_life.json``).

    python scripts/analyse_r2_life.py   -> results/r2_life.json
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

from bima.runprov import write_json  # noqa: E402

DATA_ROOT = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
SPLIT = DATA_ROOT / "data" / "processed" / "a3_life_entailment_r2"
RUNS = ROOT / "runs" / "a3_life_r2"
LABELS = ("ENTAILED", "CONTRADICTED", "NOT_MENTIONED")
N_BOOT, SEED = 10_000, 20261014


def macro_f1(g: np.ndarray, p: np.ndarray) -> float:
    out = []
    for lab in LABELS:
        tp = np.sum((g == lab) & (p == lab))
        fp = np.sum((g != lab) & (p == lab))
        fn = np.sum((g == lab) & (p != lab))
        d = 2 * tp + fp + fn
        out.append(2 * tp / d if d else 0.0)
    return float(np.mean(out))


def load_runs() -> dict[str, dict[int, dict]]:
    arms: dict[str, dict[int, dict]] = defaultdict(dict)
    for f in sorted(RUNS.glob("*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        name = r["model"].split("/")[-1] + (" +CNLI" if r["cnli"] else "")
        arms[name][r["seed"]] = r
    return arms


def phase7() -> dict[str, float]:
    """Phase 7 seed-mean macro-F1 per arm, same test examples as test_old."""
    path = ROOT / "results" / "a3_life.json"
    if not path.exists():
        return {}
    arms = json.loads(path.read_text(encoding="utf-8")).get("arms", {})
    return {name: round(v["macro_f1_mean"], 4) for name, v in arms.items()}


def main() -> None:
    arms = load_runs()
    out: dict = {"n_runs": sum(len(v) for v in arms.values()), "tests": {}}
    for test in ("test_old", "test_recent"):
        rows = [json.loads(x) for x in (SPLIT / f"{test}.jsonl").read_text(
            encoding="utf-8").splitlines() if x.strip()]
        ids = [r["example_id"] for r in rows]
        gold = np.array([r["label"] for r in rows])
        awards = sorted({r["award_id"] for r in rows})
        members = defaultdict(list)
        for i, r in enumerate(rows):
            members[r["award_id"]].append(i)
        rng = np.random.default_rng(SEED)
        draws = [np.concatenate([members[awards[j]] for j in
                                 rng.integers(0, len(awards), len(awards))])
                 for _ in range(N_BOOT)]

        preds: dict[str, list[np.ndarray]] = {}
        for name, seeds in arms.items():
            per_seed = []
            for r in seeds.values():
                by_id = {e: p for e, p, t in zip(r["example_ids"], r["predictions"],
                                                 r["test_set"], strict=True) if t == test}
                per_seed.append(np.array([by_id[e] for e in ids]))
            preds[name] = per_seed

        def seed_mean(name, idx=None, gold=gold, preds=preds):
            sl = slice(None) if idx is None else idx
            f1 = np.mean([macro_f1(gold[sl], p[sl]) for p in preds[name]])
            acc = np.mean([np.mean(gold[sl] == p[sl]) for p in preds[name]])
            return f1, acc

        boot = {name: np.array([seed_mean(name, d)[0] for d in draws]) for name in preds}
        table = {}
        for name in sorted(preds, key=lambda n: -seed_mean(n)[0]):
            f1, acc = seed_mean(name)
            lo, hi = np.percentile(boot[name], [2.5, 97.5])
            table[name] = {"seeds": len(preds[name]), "macro_f1": round(f1, 4),
                           "macro_f1_ci": [round(lo, 4), round(hi, 4)],
                           "accuracy": round(acc, 4),
                           "per_seed_macro_f1": [round(macro_f1(gold, p), 4)
                                                 for p in preds[name]]}
        effects = {}
        for base in sorted({n.replace(" +CNLI", "") for n in preds}):
            plus = f"{base} +CNLI"
            if base in preds and plus in preds:
                diff = boot[plus] - boot[base]
                lo, hi = np.percentile(diff, [2.5, 97.5])
                effects[base] = {"diff": round(table[plus]["macro_f1"] - table[base]["macro_f1"], 4),
                                 "ci": [round(lo, 4), round(hi, 4)],
                                 "excludes_zero": bool(lo > 0 or hi < 0)}
        out["tests"][test] = {"n": len(rows), "awards": len(awards), "arms": table,
                              "cnli_effect": effects,
                              "cnli_effects_excluding_zero": sum(e["excludes_zero"] for e in effects.values())}
        print(f"\n== {test}: n={len(rows)}, {len(awards)} awards")
        for name, v in table.items():
            print(f"  {name:<34} {v['macro_f1']:.4f} {v['macro_f1_ci']}  acc {v['accuracy']:.4f}")
        for base, e in effects.items():
            print(f"  CNLI effect {base:<26} {e['diff']:+.4f} {e['ci']}")

    p7 = phase7()
    if p7:
        old = out["tests"].get("test_old", {}).get("arms", {})
        out["before_after_test_old"] = {
            name: {"phase7": p7[name], "r2": old[name]["macro_f1"],
                   "change": round(old[name]["macro_f1"] - p7[name], 4)}
            for name in old if name in p7}
    write_json(ROOT / "results" / "r2_life.json", out, script=__file__, seed=SEED,
               inputs=[SPLIT / "test_old.jsonl", SPLIT / "test_recent.jsonl"])


if __name__ == "__main__":
    main()
