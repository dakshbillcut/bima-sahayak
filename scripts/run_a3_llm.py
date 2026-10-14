"""A3's LLM arm, so the cost column has both sides.

Runs zero-shot and few-shot prompting over the same 353-example test split the
fine-tuned encoders were scored on, and prints them in one table with the saved
encoder results, because a macro-F1 without a price and a latency beside it is
not a comparison anybody can act on.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.models.entailment_llm import (  # noqa: E402
    LlmEntailmentResult,
    build_shots,
    run,
    to_json,
)
from bima.models.llm import LlmClient, remaining_credit, resolve_provider_models  # noqa: E402

DATA = ROOT / "data" / "processed" / "a3_entailment"
ENCODERS = ROOT / "runs" / "a3"
OUT = ROOT / "runs" / "a3_llm"


def encoder_rows() -> list[dict]:
    """The saved fine-tuned results, averaged across seeds."""
    from collections import defaultdict

    import numpy as np

    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for path in sorted(ENCODERS.glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        if "seed" not in row or "ombudsman" not in row.get("stage", ""):
            continue
        groups[(row["model"], row["stage"])].append(row)

    out = []
    for (model, stage), rows in groups.items():
        out.append({
            "name": model.split("/")[-1] + (" +CNLI" if "after" in stage else ""),
            "macro_f1": float(np.mean([r["macro_f1"] for r in rows])),
            "sd": float(np.std([r["macro_f1"] for r in rows])),
            "ms": rows[0]["inference_ms_per_example"],
            "params": rows[0]["n_params"] / 1e6,
            "seeds": len(rows),
        })
    return sorted(out, key=lambda r: -r["macro_f1"])


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(line_buffering=True)

    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", type=int, default=6,
                    help="few-shot examples, balanced across the three labels")
    ap.add_argument("--limit", type=int, default=None,
                    help="cap the test set (the full split is 353)")
    ap.add_argument("--budget", type=float, default=1.5)
    ap.add_argument("--providers", default="anthropic,google")
    ap.add_argument("--data-dir", type=Path, default=DATA,
                    help="split directory (default: the locked Phase 1 split)")
    ap.add_argument("--only", default=None,
                    help="run one arm kind only: 'zero_shot' or '<N>_shot'")
    ap.add_argument("--out-dir", type=Path, default=OUT,
                    help="results directory; refuses to overwrite an existing results.json")
    args = ap.parse_args()
    data, out_dir = args.data_dir, args.out_dir
    if (out_dir / "results.json").exists() and out_dir != OUT:
        sys.exit(f"{out_dir / 'results.json'} exists; refusing to overwrite")

    test_rows = [json.loads(line) for line in
                 (data / "test.jsonl").open(encoding="utf-8")]
    train_rows = [json.loads(line) for line in
                  (data / "train.jsonl").open(encoding="utf-8")]
    if args.limit:
        test_rows = test_rows[: args.limit]

    credit = remaining_credit()
    print(f"OpenRouter: ${credit.get('usage', 0):.4f} used of ${credit.get('limit')}")
    print(f"{len(test_rows)} test examples, {len(train_rows)} train (for shots only)")

    wanted = {p.strip() for p in args.providers.split(",") if p.strip()}
    targets = {k: v for k, v in resolve_provider_models().items() if k in wanted}
    print(f"providers: {targets}\n")

    shots = build_shots(train_rows, args.shots)
    print(f"few-shot block: {args.shots} examples, {len(shots):,} chars\n")

    results: list[LlmEntailmentResult] = []
    kinds = [("zero_shot", ""), (f"{args.shots}_shot", shots)]
    if args.only:
        kinds = [k for k in kinds if k[0] == args.only]
    per_arm_budget = args.budget / max(len(targets) * len(kinds), 1)
    incomplete = []

    for provider, model_id in targets.items():
        for arm, shot_block in kinds:
            with LlmClient(model=model_id) as client:
                result = run(client, test_rows, shots=shot_block,
                             arm=f"{arm}@{provider}", budget_usd=per_arm_budget)
            results.append(result)
            print(f"  {result.arm:<22} macro-F1 {result.macro_f1:.3f}  "
                  f"acc {result.accuracy:.3f}  unparsed {result.unparsed_rate:.0%}  "
                  f"${result.cost_usd:.4f}  n={result.n}")
            if result.n < len(test_rows):
                # The per-arm budget stopped it: a score on part of the test
                # set is not a result (A3 v2, 14 Oct: 3-shot Claude stopped at
                # 165 of 351 and printed a macro-F1).
                incomplete.append(result.arm)
                print(f"  WARNING {result.arm}: {result.n} of {len(test_rows)} examples; "
                      f"per-arm budget ${per_arm_budget:.2f} reached. NOT a result.")

    print(f"\n{'=' * 96}")
    print("  A3 — CLAUSE-DENIAL ENTAILMENT, fine-tuned against prompted")
    print(f"  {'arm':<30} {'macro-F1':>16} {'ms/ex':>9} {'$/1k examples':>15} "
          f"{'trained on':>12}")
    print("-" * 96)
    for row in encoder_rows():
        print(f"  {row['name'][:30]:<30} {row['macro_f1']:>8.3f} ±{row['sd']:<6.3f} "
              f"{row['ms']:>9.1f} {'free':>15} {'2,812 ex':>12}")
    for r in results:
        print(f"  {r.arm[:30]:<30} {r.macro_f1:>8.3f} {'':<7} "
              f"{r.ms_per_example:>9.0f} {r.cost_per_1k_usd:>14.2f} "
              f"{('0 ex' if 'zero' in r.arm else r.arm.split('_')[0] + ' ex'):>12}")

    best_encoder = encoder_rows()[0] if encoder_rows() else None
    best_llm = max(results, key=lambda r: r.macro_f1) if results else None
    if best_encoder and best_llm:
        gap = best_encoder["macro_f1"] - best_llm.macro_f1
        print(f"\n  best fine-tuned {best_encoder['name']} {best_encoder['macro_f1']:.3f}")
        print(f"  best prompted   {best_llm.arm} {best_llm.macro_f1:.3f}")
        print(f"  gap             {gap:+.3f} macro-F1 in favour of "
              f"{'fine-tuning' if gap > 0 else 'prompting'}")
        print(f"\n  At {best_llm.cost_per_1k_usd:.2f} per 1,000 examples the prompted arm "
              f"costs money forever;")
        print(f"  the encoder costs one training run and then "
              f"{best_encoder['ms']:.1f} ms an example.")

    print("\n  per-class F1 (ENTAILED is the class that requires deciding the "
          "insurer was right)")
    print(f"  {'arm':<30} {'ENTAILED':>10} {'CONTRA':>9} {'NOT_MENT':>10}")
    print("-" * 96)
    for r in results:
        pc = r.per_class_f1
        print(f"  {r.arm[:30]:<30} {pc.get('ENTAILED', 0):>10.3f} "
              f"{pc.get('CONTRADICTED', 0):>9.3f} {pc.get('NOT_MENTIONED', 0):>10.3f}")

    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "results.json"
    path.write_text(to_json(results), encoding="utf-8")
    print(f"\n  -> {path}")


if __name__ == "__main__":
    main()
