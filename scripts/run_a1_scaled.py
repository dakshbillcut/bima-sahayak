"""Phase 5: A1 at a size that can actually detect something.

At twelve claims the minimum detectable difference between two arms was 70
percentage points, so every between-method comparison A1 reported was
uninterpretable. The paired formula puts the requirement at roughly 60 claims
for a 20-point gap, 157 for 10 points and 471 for 5.

Two changes from `run_a1.py`, which is kept as the reproducible record of the
original run:

**Concurrency.** The calls are independent and the endpoint is the bottleneck.
Eight workers turns ten hours of waiting into a little over one.

**Prompt paraphrases.** One prompt is one measurement of a method. With
``--variants 5`` each method is run under five paraphrases and reported as a
median and a range, so prompt sensitivity is visible instead of being silently
folded into the method's score.

Cost is estimated before anything is sent, and the run refuses to start if the
estimate exceeds what is left.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.eval.stats import mde_mcnemar, paired_bootstrap_diff, wilson  # noqa: E402
from bima.models.deduction_a1 import (  # noqa: E402
    N_VARIANTS,
    SYSTEM,
    ground_truth,
    max_tokens_for,
    parse_for,
    prompt_for,
    score,
    summarise,
)
from bima.models.llm import (  # noqa: E402
    LlmClient,
    Usage,
    remaining_credit,
    resolve_provider_models,
)
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from demo_synthetic_bills import spec_for  # noqa: E402

OUT = ROOT / "runs" / "a1_scaled"
METHODS = ["llm_direct", "llm_cot", "llm_structured", "pal"]
SEED = 11

#: Measured cost per call from the 432-call cross-provider run. Used only to
#: estimate before spending; the reported spend always comes from the usage
#: counters afterwards.
COST_PER_CALL = {"anthropic": 0.00431, "google": 0.00040, "openai": 0.00013}


def append_rows(path: Path, label: str, rows) -> None:
    """Append one cell's scored rows the moment the cell finishes.

    Silent bug 22: runners wrote results only at the end, and A1 never wrote
    per-claim rows at all, so an interruption lost every finished cell.
    """
    with path.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps({"arm": label, **r.__dict__}, default=str) + "\n")


def unsent_warning(label: str, rows, budget) -> str | None:
    """A warning when calls in this cell were stopped by ``--budget``, else None.

    Silent bug 23: a call stopped by the budget was never sent, but
    summarise() counts it as unparsed, which reads as a model failure.
    """
    unsent = sum(1 for r in rows if (r.error or "").startswith("stopped: budget"))
    if not unsent:
        return None
    return (f"  WARNING {label}: {unsent} of {len(rows)} calls NOT SENT "
            f"(--budget {budget} reached); its rates are not results")


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(line_buffering=True)

    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", type=int, default=150)
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--variants", type=int, default=1,
                    help=f"prompt paraphrases per method, max {N_VARIANTS}")
    ap.add_argument("--variant-offset", type=int, default=0,
                    help="first paraphrase to run (R5 runs v1-v4: v0 ran already)")
    ap.add_argument("--methods", default=",".join(METHODS))
    ap.add_argument("--providers", default="anthropic,google")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--budget", type=float, default=7.0)
    ap.add_argument("--yes", action="store_true",
                    help="skip the cost confirmation")
    ap.add_argument("--overwrite", action="store_true",
                    help="allow replacing an existing results file")
    args = ap.parse_args()

    methods = [m.strip() for m in args.methods.split(",") if m.strip()]
    offset = max(0, min(args.variant_offset, N_VARIANTS - 1))
    variants = max(1, min(args.variants, N_VARIANTS - offset))
    wanted = {p.strip() for p in args.providers.split(",") if p.strip()}
    targets = {k: v for k, v in resolve_provider_models().items() if k in wanted}

    credit = remaining_credit()
    used, limit = credit.get("usage", 0.0), credit.get("limit") or 0.0
    remaining = max(limit - used, 0.0)

    calls_per_provider = args.claims * len(methods) * args.repeats * variants
    estimate = sum(calls_per_provider * COST_PER_CALL.get(p, 0.002)
                   for p in targets)
    total_calls = calls_per_provider * len(targets)

    print(f"A1 scaled: {args.claims} claims x {len(methods)} methods x "
          f"{variants} variant(s) x {args.repeats} repeats x "
          f"{len(targets)} providers")
    print(f"  {total_calls:,} calls   estimated ${estimate:.2f}   "
          f"budget cap ${args.budget:.2f}")
    print(f"  OpenRouter: ${used:.2f} used of ${limit:.2f}, "
          f"${remaining:.2f} remaining")
    for p in targets:
        print(f"    {p:<10} {calls_per_provider:>6,} calls  "
              f"~${calls_per_provider * COST_PER_CALL.get(p, 0.002):.2f}")

    if estimate > remaining:
        print(f"\nREFUSING TO START: ${estimate:.2f} estimated exceeds "
              f"${remaining:.2f} remaining.")
        sys.exit(1)
    if estimate > args.budget:
        print(f"\nREFUSING TO START: ${estimate:.2f} estimated exceeds the "
              f"${args.budget:.2f} budget cap. Raise --budget deliberately.")
        sys.exit(1)

    bills = generate_corpus(args.claims, seed=SEED, version=1)
    cases = []
    for bill in bills:
        spec = spec_for(bill.sum_insured,
                        exempt=["pharmacy", "consumables", "implant"])
        cases.append((spec, bill.claim, ground_truth(spec, bill.claim)))
    payable = sum(1 for c in cases if c[2] > 0)
    print(f"\n{len(cases)} claims ({payable} payable, "
          f"{len(cases) - payable} repudiated)\n")

    det = [score("deterministic", claim.claim_id,
                 adjudicate(spec, claim).payable_amount, truth)
           for spec, claim, truth in cases]

    # The filename carries the configuration. Two runs that differ in claims,
    # repeats, variants or providers are different experiments and must not
    # share a path: the first version of this wrote every run to
    # results.json, and a follow-up variation study silently destroyed the
    # 150-claim two-provider run it was meant to complement.
    OUT.mkdir(parents=True, exist_ok=True)
    stem = (f"n{args.claims}_r{args.repeats}_v{variants}_"
            + "-".join(sorted(targets)))
    if offset:
        # Paraphrases v{offset}.. are a different experiment from v0..: own file.
        stem += f"_from-v{offset}"
    if methods != METHODS:
        # A subset of methods is a different experiment too.
        stem += "_" + "-".join(m.removeprefix("llm_") for m in methods)
    out_path = OUT / f"{stem}.json"
    if out_path.exists() and not args.overwrite:
        print(f"\nREFUSING TO OVERWRITE {out_path.name}. "
              f"Pass --overwrite if that is what you want.")
        sys.exit(1)
    # Per-claim rows are appended as each method x variant cell finishes, so
    # an interrupted run keeps every cell it paid for (a killed R5 run lost
    # $7.83 of calls that existed only as console summaries; bug 15).
    rows_path = OUT / f"{stem}.rows.jsonl"
    if rows_path.exists() and not args.overwrite:
        print(f"\nREFUSING TO OVERWRITE {rows_path.name}. "
              f"Pass --overwrite if that is what you want.")
        sys.exit(1)
    rows_path.write_text("", encoding="utf-8")

    run_usage = Usage()
    all_results: dict[str, list] = {"deterministic": det}
    started = time.perf_counter()

    for provider, model_id in targets.items():
        with LlmClient(model=model_id) as client:
            for method in methods:
                for variant in range(offset, offset + variants):
                    tasks = [(spec, claim, truth)
                             for _ in range(args.repeats)
                             for spec, claim, truth in cases]
                    prompts = [prompt_for(method, spec, claim, variant)
                               for spec, claim, _ in tasks]
                    t0 = time.perf_counter()
                    responses = client.complete_many(
                        prompts, system=SYSTEM,
                        max_tokens=max_tokens_for(method),
                        temperature=0.0,
                        json_mode=(method == "llm_structured"),
                        workers=args.workers,
                        budget_usd=args.budget)
                    elapsed = (time.perf_counter() - t0)

                    rows = []
                    for (_spec, claim, truth), response in zip(tasks, responses,
                                                               strict=True):
                        if not response.ok:
                            rows.append(score(method, claim.claim_id, None,
                                              truth, error=response.error))
                            continue
                        predicted, err = parse_for(method, response)
                        rows.append(score(
                            method, claim.claim_id, predicted, truth,
                            error=err, cost=response.cost_usd,
                            latency=elapsed * 1000 / max(len(prompts), 1),
                            raw=response.text))

                    label = (f"{method}@{provider}" if variants == 1 and offset == 0
                             else f"{method}@{provider}#v{variant}")
                    all_results[label] = rows
                    append_rows(rows_path, label, rows)
                    s = summarise(label, rows)
                    spent = sum(r.cost_usd for r in rows)
                    print(f"  {label:<32} {s.exact_rate:>5.0%} exact  "
                          f"unparsed {s.parse_failure_rate:>4.0%}  "
                          f"${spent:.3f}  {elapsed / 60:.1f} min  "
                          f"({len(prompts) / max(elapsed, 1e-9):.1f} calls/s)")
                    warning = unsent_warning(label, rows, args.budget)
                    if warning:
                        print(warning)
            run_usage.merge(client.usage)

    wall = (time.perf_counter() - started) / 60
    print(f"\nusage: {run_usage.format()}   wall clock {wall:.1f} min")

    # ---- summaries and paired comparisons -------------------------------
    summaries = [summarise(name, rows) for name, rows in all_results.items()]
    claims = sorted({r.claim_id for r in det})

    def per_claim(rows) -> dict:
        by: dict[str, list] = defaultdict(list)
        for r in rows:
            by[r.claim_id].append(bool(r.exact))
        return {c: (sum(v) / len(v) if v else 0.0) for c, v in by.items()}

    exact_by_arm = {name: per_claim(rows) for name, rows in all_results.items()}

    print(f"\n{'arm':<34} {'exact':>7} {'95% CI (Wilson over claims)':>30} "
          f"{'unparsed':>9}")
    print("-" * 86)
    for s in sorted(summaries, key=lambda x: -x.exact_rate):
        pc = exact_by_arm[s.method]
        k = int(round(sum(pc.get(c, 0.0) for c in claims)))
        iv = wilson(k, len(claims))
        print(f"  {s.method:<32} {s.exact_rate:>6.1%} "
              f"[{iv.lo:>6.1%}, {iv.hi:>6.1%}]{'':>10} "
              f"{s.parse_failure_rate:>8.0%}")

    # ---- the prompt-variation study --------------------------------------
    if variants > 1 or offset:
        print(f"\n{'method@provider':<28} {'median':>8} {'min':>8} {'max':>8} "
              f"{'range':>8}")
        print("-" * 64)
        groups: dict[str, list] = defaultdict(list)
        for s in summaries:
            if "#v" in s.method:
                groups[s.method.split("#v")[0]].append(s.exact_rate)
        variation = {}
        for base, rates in sorted(groups.items()):
            spread = max(rates) - min(rates)
            variation[base] = {"rates": rates, "median": statistics.median(rates),
                               "min": min(rates), "max": max(rates),
                               "range": spread}
            print(f"  {base:<26} {statistics.median(rates):>7.1%} "
                  f"{min(rates):>7.1%} {max(rates):>7.1%} {spread:>7.1%}")
        spreads = [v["range"] for v in variation.values()]
        medians = sorted(v["median"] for v in variation.values())
        between = medians[-1] - medians[0] if len(medians) > 1 else 0.0
        print(f"\n  largest spread across paraphrases of one method: "
              f"{max(spreads):.1%}")
        print(f"  spread between method medians                   : "
              f"{between:.1%}")
        if max(spreads) >= between:
            print("  -> paraphrasing one method moves it as much as changing")
            print("     method does. No ranking of methods survives that.")
    else:
        variation = {}

    # ---- paired comparisons ---------------------------------------------
    llm_arms = [s.method for s in summaries if s.method != "deterministic"]
    comparisons = []
    ordered = sorted(llm_arms, key=lambda n: -next(
        s.exact_rate for s in summaries if s.method == n))
    for i, x in enumerate(ordered[:6]):
        for y in ordered[i + 1: i + 3]:
            a = [exact_by_arm[x].get(c, 0.0) for c in claims]
            b = [exact_by_arm[y].get(c, 0.0) for c in claims]
            d = paired_bootstrap_diff(a, b, None, seed=SEED)
            comparisons.append({"comparison": f"{x} - {y}", "diff": d.point,
                                "lo": d.lo, "hi": d.hi,
                                "excludes_zero": d.lo > 0 or d.hi < 0})
    if comparisons:
        print(f"\n{'paired comparison':<54} {'diff':>8} {'95% CI':>20}")
        print("-" * 86)
        for c in comparisons:
            mark = "*" if c["excludes_zero"] else " "
            print(f"{mark} {c['comparison'][:52]:<52} {c['diff']:>+8.1%} "
                  f"[{c['lo']:>+6.1%}, {c['hi']:>+6.1%}]")

    mde = mde_mcnemar(0.5, len(claims))
    print(f"\n  MDE at n={len(claims)} claims (psi=0.5): {mde:.1%}   "
          f"(was 70.0% at n=12)")

    write_json(out_path, {
        "n_claims": len(cases), "repeats": args.repeats, "variants": variants,
        "providers": targets, "methods": methods,
        "wall_clock_minutes": wall,
        "usage": {"calls": run_usage.calls, "failures": run_usage.failures,
                  "cost_usd": run_usage.cost_usd,
                  "prompt_tokens": run_usage.prompt_tokens,
                  "completion_tokens": run_usage.completion_tokens},
        "summaries": [json.loads(json.dumps(s.__dict__, default=str))
                      for s in summaries],
        "prompt_variation": variation,
        "comparisons": comparisons,
        "mde_at_this_n": mde,
    }, script=__file__, seed=SEED, inputs=[])
    print(f"\n-> {out_path}")


if __name__ == "__main__":
    main()
