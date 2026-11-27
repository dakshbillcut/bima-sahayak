"""A1: run the deduction-computation ladder.

Every method on every claim, repeated, so the variance study has something to
measure. Budget-capped, because the full grid would exceed the credit.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.models.deduction_a1 import (  # noqa: E402
    A1Summary,
    ground_truth,
    run_llm_method,
    score,
    summarise,
)
from bima.models.llm import (  # noqa: E402
    MODELS,
    LlmClient,
    Usage,
    remaining_credit,
    resolve_provider_models,
)
from bima.synth.bills import generate_corpus  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from demo_synthetic_bills import spec_for  # noqa: E402

OUT = ROOT / "runs" / "a1"
LLM_METHODS = ["llm_direct", "llm_cot", "llm_structured", "pal"]


def main() -> None:
    import time
    import warnings
    warnings.filterwarnings("ignore")

    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=MODELS["cheap"])
    ap.add_argument("--claims", type=int, default=25)
    ap.add_argument("--repeats", type=int, default=3,
                    help="repeats per claim, for the variance study")
    ap.add_argument("--budget", type=float, default=3.0)
    ap.add_argument("--methods", default=",".join(LLM_METHODS))
    ap.add_argument("--providers", action="store_true",
                    help="run every method against Anthropic, OpenAI and Google")
    args = ap.parse_args()

    credit = remaining_credit()
    print(f"OpenRouter: ${credit.get('usage', 0):.4f} used of "
          f"${credit.get('limit')}   run budget ${args.budget}")
    print(f"model: {args.model}\n")

    bills = generate_corpus(args.claims, seed=11, version=1)
    cases = []
    for bill in bills:
        spec = spec_for(bill.sum_insured, exempt=["pharmacy", "consumables", "implant"])
        cases.append((spec, bill.claim, ground_truth(spec, bill.claim)))

    payable = [c for c in cases if c[2] > 0]
    print(f"{len(cases)} claims ({len(payable)} payable, "
          f"{len(cases) - len(payable)} repudiated)")
    print(f"methods: {args.methods}   repeats: {args.repeats}\n")

    summaries: list[A1Summary] = []

    # --- the control arm: deterministic, free, and correct by construction ---
    det = []
    start = time.perf_counter()
    for spec, claim, truth in cases:
        result = adjudicate(spec, claim)
        det.append(score("deterministic", claim.claim_id,
                         result.payable_amount, truth))
    det_latency = (time.perf_counter() - start) * 1000 / max(len(cases), 1)
    summary = summarise("deterministic", det)
    summary.mean_latency_ms = det_latency
    summaries.append(summary)
    print(f"  deterministic: {summary.exact_rate:.0%} exact, "
          f"{summary.mean_latency_ms:.2f} ms/claim, $0")

    # --- the LLM arms ---
    methods = [m.strip() for m in args.methods.split(",") if m.strip()]

    # One client per provider. OpenRouter fronts all three, so the prompts,
    # parsing and scoring are byte-identical across vendors — which is what
    # makes a cross-provider comparison mean anything.
    if args.providers:
        targets = resolve_provider_models()
        print(f"cross-provider: {targets}\n")
    else:
        targets = {"default": args.model}

    total_cost = 0.0
    stopped = False
    # One client per provider, so one Usage per provider. These have to be
    # added up: keeping only the last one reports the cheapest provider's
    # share as the whole run.
    run_usage = Usage()
    for provider, model_id in targets.items():
        if stopped:
            break
        with LlmClient(model=model_id) as client:
            for method in methods:
                results = []
                for _ in range(args.repeats):
                    for spec, claim, truth in cases:
                        results.append(
                            run_llm_method(client, method, spec, claim, truth))
                        if total_cost + client.usage.cost_usd >= args.budget:
                            stopped = True
                            break
                    if stopped:
                        break
                label = method if provider == "default" else f"{method}@{provider}"
                s = summarise(label, results)
                summaries.append(s)
                mae_txt = "   no data" if s.mae is None else f"{s.mae:>10,.0f}"
                print(f"  {label:<26} {s.exact_rate:>5.0%} exact  "
                      f"MAE {mae_txt}  catastrophic {s.catastrophic_rate:>4.0%}  "
                      f"${total_cost + client.usage.cost_usd:.4f}"
                      + ("  [budget]" if stopped else ""))
                if s.parse_failure_rate == 1.0 and results:
                    print(f"      ^ nothing parsed. first error: "
                          f"{(results[0].error or '')[:100]}")
                if stopped:
                    break
            total_cost += client.usage.cost_usd
            run_usage.merge(client.usage)

    # An arm that never parsed has no error to report. Printing 0 there put a
    # 100%-failed arm at the top of the MAE column, so "no data" gets its own
    # glyph and never borrows the best possible value.
    def num(value, width: int, spec: str = ",.0f") -> str:
        return f"{'no data':>{width}}" if value is None else f"{value:>{width}{spec}}"

    print(f"\n{'=' * 96}")
    print(f"  {'method':<26} {'exact':>7} {'MAE Rs':>11} {'median':>10} "
          f"{'catastr':>8} {'unparsed':>9} {'ms':>8} {'$/claim':>9}")
    print("-" * 96)
    for s in summaries:
        print(f"  {s.method:<26} {s.exact_rate:>6.0%} {num(s.mae, 11)} "
              f"{num(s.median_abs_error, 10)} {s.catastrophic_rate:>7.0%} "
              f"{s.parse_failure_rate:>8.0%} {s.mean_latency_ms:>8.0f} "
              f"{s.mean_cost_usd:>9.5f}")

    print(f"\n  THE VARIANCE STUDY — same claim, temperature 0, "
          f"{args.repeats} repeats")
    print(f"  {'method':<26} {'mean sd Rs':>12} {'max spread Rs':>15} "
          f"{'distinct answers':>18}")
    print("-" * 96)
    for s in summaries:
        d = s.distinct_answers_max
        flag = "  <-- not deterministic" if d and d > 1 else ""
        print(f"  {s.method:<26} {num(s.answer_std_mean, 12)} "
              f"{num(s.max_answer_spread, 15)} "
              f"{'no data' if d is None else d:>18}{flag}")

    print(f"\n  usage: {run_usage.format()}")

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "results.json"
    path.write_text(json.dumps(
        [{k: v for k, v in s.__dict__.items()} for s in summaries],
        indent=2, default=str), encoding="utf-8")
    print(f"  -> {path}")


if __name__ == "__main__":
    main()
