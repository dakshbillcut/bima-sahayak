"""Aggregate every saved A3 run into the ladder table.

Reads ``runs/a3/*.json`` so the table can be rebuilt without retraining, and
so partial multi-seed sweeps can be inspected while the rest is still running.

Reports mean ± sd across seeds and, crucially, compares the within-model
spread to the between-model gap. If seeds vary by more than models do, the
ladder has not separated and no ordering of it should be reported as a result.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from bima.eval.metrics import ladder_separation, mcnemar  # noqa: E402

RUNS = ROOT / "runs" / "a3"


def main() -> None:
    files = sorted(RUNS.glob("*.json"))
    if not files:
        print(f"no runs in {RUNS}")
        return

    runs = []
    for path in files:
        try:
            runs.append(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            print(f"  skipping unreadable {path.name}")

    all_ombudsman = [r for r in runs if r.get("stage", "").startswith("ombudsman")]

    # Runs saved before seeding was added carry no `seed` key. They are not
    # reproducible and, as it happens, all three landed high — bert-base
    # scored 0.838 against a seeded mean of 0.774. Averaging them in would
    # inflate every model by a different amount, so they are excluded and
    # reported separately.
    ombudsman = [r for r in all_ombudsman if "seed" in r]
    legacy = [r for r in all_ombudsman if "seed" not in r]

    print(f"{len(runs)} runs, {len(ombudsman)} seeded on the ombudsman corpus")
    if legacy:
        print(f"{len(legacy)} unseeded legacy run(s) excluded from the aggregate:")
        for r in sorted(legacy, key=lambda r: -r["macro_f1"]):
            print(f"    {r['model'].split('/')[-1]:<32} {r['macro_f1']:.3f}")
    print()

    if not ombudsman:
        print("no seeded runs yet; run with --seeds")
        return

    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in ombudsman:
        groups[(r["model"], r["stage"])].append(r)

    print(f"{'model':<34} {'params':>8} {'macro-F1':>17} {'accuracy':>10} "
          f"{'ms/ex':>7} {'seeds':>6}")
    print("-" * 88)
    rows = sorted(groups.items(),
                  key=lambda kv: -float(np.mean([r["macro_f1"] for r in kv[1]])))
    for (model, stage), rs in rows:
        f1 = [r["macro_f1"] for r in rs]
        acc = [r["accuracy"] for r in rs]
        label = model.split("/")[-1] + (" +CNLI" if "after" in stage else "")
        print(f"{label[:32]:<34} {rs[0]['n_params'] / 1e6:>7.0f}M "
              f"{np.mean(f1):>8.3f} ±{np.std(f1):<7.3f} {np.mean(acc):>10.3f} "
              f"{rs[0]['inference_ms_per_example']:>7.1f} {len(rs):>6}")

    sep = ladder_separation({f"{m}|{st}": [r["macro_f1"] for r in rs]
                             for (m, st), rs in groups.items()})
    if sep.n_models_with_repeats:
        print(f"\n  largest within-model sd across seeds : {sep.max_within_sd:.3f}")
        print(f"  spread between model means           : {sep.between_gap:.3f}")
        if not sep.separates:
            print("\n  The seed-to-seed spread is at least as large as the gap")
            print("  between models. On this data the ladder does not separate.")
            print("  Report that, rather than whichever rung won a given run.")

    # Per-class F1 tells a different story from the headline and is where the
    # task is actually hard.
    print(f"\n{'model':<34} {'ENTAILED':>10} {'CONTRA':>9} {'NOT_MENT':>10}")
    print("-" * 66)
    for (model, stage), rs in rows:
        per = {k: np.mean([r["per_class_f1"].get(k, 0.0) for r in rs])
               for k in ("ENTAILED", "CONTRADICTED", "NOT_MENTIONED")}
        label = model.split("/")[-1] + (" +CNLI" if "after" in stage else "")
        print(f"{label[:32]:<34} {per['ENTAILED']:>10.3f} "
              f"{per['CONTRADICTED']:>9.3f} {per['NOT_MENTIONED']:>10.3f}")
    print("\n  ENTAILED is consistently the weakest class: it is the one that")
    print("  requires deciding the insurer was RIGHT, which needs the clause")
    print("  reasoning the premise deliberately stops short of.")

    # Paired significance on a single common seed.
    seeds = sorted({r["seed"] for r in ombudsman})
    same_seed = [r for r in ombudsman if r["seed"] == seeds[0]]
    if len(same_seed) > 1:
        print(f"\n  Paired significance (McNemar) at seed {seeds[0]}:")
        best = max(same_seed, key=lambda r: r["macro_f1"])
        for other in same_seed:
            if other is best:
                continue
            if len(other["gold"]) != len(best["gold"]):
                continue
            res = mcnemar(best["gold"], best["predictions"], other["predictions"])
            print("  " + res.format(best["model"].split("/")[-1],
                                    other["model"].split("/")[-1]).strip())


if __name__ == "__main__":
    main()
