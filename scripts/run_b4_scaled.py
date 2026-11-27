"""Phase 5: B4 at 100 claims, with the rebuilt gate and line-item checking.

Three changes from `run_b4.py`, which stays as the record of the 26-claim run:

**100 claims.** At 26 the minimum detectable difference was 23 points, and the
effect B4 reported was 11.5. Nothing it claimed survived correction. At 100 the
MDE falls to about 12 points.

**The rebuilt two-sided gate** from `bima.eval.gate`, which catches
under-payment. The old gate could not, at any magnitude.

**A line-item generator.** Phase 3 built reconciliation and could not exercise
it, because no arm emitted per-head working. This adds one that does, so the
reconciliation checks run against real model output instead of constructed
decompositions.

Calls are issued concurrently and the cost is estimated before anything is sent.
"""
from __future__ import annotations

import argparse
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.eval.gate import LineItem, gate  # noqa: E402
from bima.eval.stats import (  # noqa: E402
    mcnemar_correctness,
    mde_mcnemar,
    paired_bootstrap_diff,
    wilson,
)
from bima.models.deduction_a1 import (  # noqa: E402
    EXACT_TOLERANCE,
    describe_claim,
    describe_policy,
    ground_truth,
    parse_cot,
)
from bima.models.llm import (  # noqa: E402
    LlmClient,
    Usage,
    remaining_credit,
    resolve_provider_models,
)
from bima.models.verification_b4 import (  # noqa: E402
    COT_FOR_SAMPLING,
    COVE,
    COVE_SYSTEM,
    JUDGE,
    JUDGE_SYSTEM,
    SELF_CONSISTENCY_K,
    SELF_CONSISTENCY_TEMPERATURE,
    _parse_final,
    _parse_judge,
)
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from demo_synthetic_bills import spec_for  # noqa: E402

OUT = ROOT / "runs" / "b4_scaled"
SEED = 11
COST_PER_CALL = {"anthropic": 0.00431, "google": 0.00040}

LINEITEM_SYSTEM = (
    "You are an Indian health insurance claims adjudicator. You settle claims "
    "head by head and you always show the arithmetic."
)

#: The generator whose output the reconciliation checks can actually read.
LINEITEM = """{policy}

{claim}

Settle this claim head by head. Return JSON only, in exactly this shape:

{{"heads": [{{"head": "<charge head>", "billed": <number>,
              "allowed": <number>, "deduction": <number>,
              "reason": "<short reason>"}}],
  "final_payable": <number>}}

Include every charge head that appears on the bill, once each. For every head
`allowed + deduction` must equal `billed`, and `final_payable` must equal the
sum of the allowed amounts.

Keep each `reason` to at most twelve words. Do not show arithmetic inside it:
a long reason field spends the output budget and truncates the JSON, which
loses the whole answer rather than shortening it."""


def _dec(value) -> Decimal | None:
    try:
        return Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError, AttributeError):
        return None


def parse_lineitems(payload: dict | None) -> tuple[Decimal | None, list[LineItem]]:
    if not isinstance(payload, dict):
        return None, []
    total = _dec(payload.get("final_payable"))
    lines = []
    for row in payload.get("heads") or []:
        if not isinstance(row, dict):
            continue
        billed = _dec(row.get("billed"))
        allowed = _dec(row.get("allowed"))
        deduction = _dec(row.get("deduction"))
        if billed is None or allowed is None:
            continue
        if deduction is None:
            deduction = billed - allowed
        lines.append(LineItem(head=str(row.get("head", "?")), billed=billed,
                              allowed=allowed, deduction=deduction,
                              reason=str(row.get("reason", ""))[:120]))
    return total, lines


def wrong(value: Decimal | None, truth: Decimal) -> bool:
    return value is None or abs(value - truth) > EXACT_TOLERANCE


def record(arms: dict, cases, drafts, gen_name: str, rung: str,
           checker: str, finals, flags, reasons,
           checker_answers=None, reconciled=None) -> None:
    """Store one rung's per-claim rows.

    Everything it needs is a parameter. Defined inside the generator loop it
    closed over `drafts` and `gen_name`, so a later call would have silently
    attributed one generator's drafts to another generator's rungs -- a wrong
    number with no error, which is this project's recurring failure mode.
    """
    rows = []
    for i, (_, claim, truth) in enumerate(cases):
        rows.append({
            "claim_id": claim.claim_id, "truth": float(truth),
            "draft": None if drafts[i] is None else float(drafts[i]),
            "final": None if finals[i] is None else float(finals[i]),
            "flagged": bool(flags[i]),
            "reasons": reasons[i][:3],
            "checker_answer": (None if not checker_answers
                               or checker_answers[i] is None
                               else float(checker_answers[i])),
            "reconciled": None if reconciled is None else reconciled[i],
        })
    arms[f"{gen_name}/{rung}" + (f"@{checker}" if checker else "")] = rows



def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(line_buffering=True)

    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", type=int, default=100)
    ap.add_argument("--providers", default="anthropic,google")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--budget", type=float, default=5.0)
    args = ap.parse_args()

    wanted = {p.strip() for p in args.providers.split(",") if p.strip()}
    targets = {k: v for k, v in resolve_provider_models().items() if k in wanted}
    n_prov = len(targets)

    # drafts(1) + lineitem(1) + self-consistency(3) + CoVe(1) per generator,
    # plus one judge call per checker per generator.
    per_claim_per_gen = 1 + 1 + SELF_CONSISTENCY_K + 1 + n_prov
    total_calls = args.claims * per_claim_per_gen * n_prov
    estimate = total_calls / max(n_prov, 1) * sum(
        COST_PER_CALL.get(p, 0.002) for p in targets)

    credit = remaining_credit()
    used, limit = credit.get("usage", 0.0), credit.get("limit") or 0.0
    remaining = max(limit - used, 0.0)

    print(f"B4 scaled: {args.claims} claims x {n_prov} generators")
    print(f"  ~{total_calls:,} calls   estimated ${estimate:.2f}   "
          f"cap ${args.budget:.2f}")
    print(f"  OpenRouter: ${used:.2f} of ${limit:.2f}, ${remaining:.2f} left")
    if estimate > remaining or estimate > args.budget:
        print("\nREFUSING TO START: estimate exceeds the budget or the credit.")
        sys.exit(1)

    cases = []
    for bill in generate_corpus(args.claims, seed=SEED, version=1):
        spec = spec_for(bill.sum_insured,
                        exempt=["pharmacy", "consumables", "implant"])
        cases.append((spec, bill.claim, ground_truth(spec, bill.claim)))
    payable = sum(1 for c in cases if c[2] > 0)
    print(f"\n{len(cases)} claims ({payable} payable, "
          f"{len(cases) - payable} repudiated)\n")

    run_usage = Usage()
    arms: dict[str, list[dict]] = {}
    started = time.perf_counter()

    with_clients = {name: LlmClient(model=model) for name, model in targets.items()}
    try:
        for gen_name, gen_client in with_clients.items():
            print(f"--- generator {gen_name} " + "-" * 44)

            # ---- drafts, one per claim, reused by every rung -------------
            prompts = [COT_FOR_SAMPLING.format(policy=describe_policy(s),
                                               claim=describe_claim(c))
                       for s, c, _ in cases]
            responses = gen_client.complete_many(
                prompts, system=COVE_SYSTEM, max_tokens=4_000, temperature=0.0,
                workers=args.workers, budget_usd=args.budget)
            drafts = [parse_cot(r.text) if r.ok else None for r in responses]
            n_wrong = sum(1 for d, (_, _, t) in zip(drafts, cases, strict=True)
                          if wrong(d, t))
            print(f"  drafts: {len(cases) - n_wrong}/{len(cases)} exact")

            # ---- rung: none ---------------------------------------------
            record(arms, cases, drafts, gen_name, "none", "", drafts, [False] * len(cases),
                   [[] for _ in cases])

            # ---- rung: the rebuilt gate ----------------------------------
            finals, flags, reasons = [], [], []
            for i, (spec, claim, _truth) in enumerate(cases):
                res = gate(spec, claim, drafts[i])
                flags.append(res.flagged)
                reasons.append(res.violations)
                finals.append(adjudicate(spec, claim).payable_amount
                              if res.flagged else drafts[i])
            record(arms, cases, drafts, gen_name, "deterministic_gate", "", finals, flags, reasons)
            print(f"  gate: flagged {sum(flags)}/{len(cases)}")

            # ---- rung: line-item generator + reconciliation ---------------
            li_prompts = [LINEITEM.format(policy=describe_policy(s),
                                          claim=describe_claim(c))
                          for s, c, _ in cases]
            # 8,000 rather than 4,000: a per-head JSON object with a reason
            # string is long, and at 4,000 one probe truncated mid-object at
            # finish_reason "length" -- losing the entire answer rather than
            # the tail of it, because half a JSON object parses to nothing.
            li_responses = gen_client.complete_many(
                li_prompts, system=LINEITEM_SYSTEM, max_tokens=8_000,
                temperature=0.0, json_mode=True, workers=args.workers,
                budget_usd=args.budget)
            finals, flags, reasons, recon, own = [], [], [], [], []
            for i, (spec, claim, _truth) in enumerate(cases):
                total, lines = parse_lineitems(
                    li_responses[i].json() if li_responses[i].ok else None)
                own.append(total)
                res = gate(spec, claim, total, lines if lines else None)
                flags.append(res.flagged)
                reasons.append(res.violations)
                recon.append(res.reconciled)
                finals.append(adjudicate(spec, claim).payable_amount
                              if res.flagged else total)
            record(arms, cases, drafts, gen_name, "lineitem_gate", "", finals, flags, reasons, own, recon)
            ok_recon = sum(1 for r in recon if r is True)
            print(f"  line-item: {sum(1 for t in own if t is not None)}"
                  f"/{len(cases)} parsed, {ok_recon} reconciled, "
                  f"{sum(flags)} flagged")

            # ---- rung: self-consistency ----------------------------------
            sc_prompts = [p for p in prompts for _ in range(SELF_CONSISTENCY_K)]
            sc_responses = gen_client.complete_many(
                sc_prompts, system=COVE_SYSTEM, max_tokens=4_000,
                temperature=SELF_CONSISTENCY_TEMPERATURE,
                workers=args.workers, budget_usd=args.budget)
            finals, flags, reasons, own = [], [], [], []
            for i in range(len(cases)):
                block = sc_responses[i * SELF_CONSISTENCY_K:
                                     (i + 1) * SELF_CONSISTENCY_K]
                samples = [parse_cot(r.text) for r in block if r.ok]
                samples = [s for s in samples if s is not None]
                if samples:
                    import statistics as st
                    median = Decimal(str(st.median(samples)))
                    spread = max(samples) - min(samples)
                    flagged = bool(median) and spread / abs(median) > Decimal("0.01")
                    finals.append(median)
                    own.append(median)
                    flags.append(flagged)
                    reasons.append([f"{len(set(samples))} distinct answers"]
                                   if flagged else [])
                else:
                    finals.append(drafts[i])
                    own.append(None)
                    flags.append(True)
                    reasons.append(["no sample parsed"])
            record(arms, cases, drafts, gen_name, "self_consistency", "", finals, flags, reasons, own)
            print(f"  self-consistency: flagged {sum(flags)}/{len(cases)}")

            # ---- rung: chain-of-verification -----------------------------
            cove_prompts = [
                COVE.format(policy=describe_policy(s), claim=describe_claim(c),
                            candidate=("unknown" if drafts[i] is None
                                       else f"{drafts[i]:,.2f}"))
                for i, (s, c, _) in enumerate(cases)]
            cove_responses = gen_client.complete_many(
                cove_prompts, system=COVE_SYSTEM, max_tokens=4_000,
                temperature=0.0, workers=args.workers, budget_usd=args.budget)
            finals, flags, reasons, own = [], [], [], []
            for i, r in enumerate(cove_responses):
                revised = _parse_final(r.text) if r.ok else None
                own.append(revised)
                if revised is not None:
                    flagged = drafts[i] is None or abs(revised - drafts[i]) > EXACT_TOLERANCE
                    finals.append(revised)
                    flags.append(flagged)
                    reasons.append([f"revised to {revised}"] if flagged else [])
                else:
                    finals.append(drafts[i])
                    flags.append(False)
                    reasons.append(["no final figure"])
            record(arms, cases, drafts, gen_name, "chain_of_verification", "", finals, flags, reasons, own)
            print(f"  chain-of-verification: flagged {sum(flags)}/{len(cases)}")

            # ---- rung: LLM judge, one per checker ------------------------
            for checker_name, checker_client in with_clients.items():
                j_prompts = [
                    JUDGE.format(policy=describe_policy(s),
                                 claim=describe_claim(c),
                                 candidate=("unknown" if drafts[i] is None
                                            else f"{drafts[i]:,.2f}"))
                    for i, (s, c, _) in enumerate(cases)]
                j_responses = checker_client.complete_many(
                    j_prompts, system=JUDGE_SYSTEM, max_tokens=4_000,
                    temperature=0.0, json_mode=True, workers=args.workers,
                    budget_usd=args.budget)
                finals, flags, reasons, own = [], [], [], []
                for i, r in enumerate(j_responses):
                    verdict, amount, conf = _parse_judge(r.json() if r.ok else None)
                    own.append(amount)
                    if verdict is None:
                        finals.append(drafts[i])
                        flags.append(False)
                        reasons.append(["no usable verdict"])
                    else:
                        flags.append(verdict)
                        reasons.append([f"judge says INCORRECT ({conf:.2f})"]
                                       if verdict else [])
                        finals.append(amount if (verdict and amount is not None)
                                      else drafts[i])
                record(arms, cases, drafts, gen_name, "llm_judge", checker_name, finals, flags, reasons, own)
                print(f"  judge@{checker_name}: flagged {sum(flags)}/{len(cases)}")

            run_usage.merge(gen_client.usage)
    finally:
        for c in with_clients.values():
            c.close()

    wall = (time.perf_counter() - started) / 60
    print(f"\nusage: {run_usage.format()}   wall clock {wall:.1f} min")

    # ------------------------------------------------ summaries
    def wrongf(row, key) -> bool:
        v = row[key]
        return v is None or abs(Decimal(str(v))
                                - Decimal(str(row["truth"]))) > EXACT_TOLERANCE

    summaries = []
    for name, rows in arms.items():
        before = [not wrongf(r, "draft") for r in rows]
        after = [not wrongf(r, "final") for r in rows]
        n_wrong = sum(1 for r in rows if wrongf(r, "draft"))
        misses = sum(1 for r in rows if wrongf(r, "draft") and not r["flagged"])
        false_alarms = sum(1 for r in rows
                           if not wrongf(r, "draft") and r["flagged"])
        n_right = len(rows) - n_wrong
        d = paired_bootstrap_diff([float(x) for x in after],
                                  [float(x) for x in before], None, seed=SEED)
        base = arms.get(name.split("/")[0] + "/none")
        p_raw = None
        if base is not None and not name.endswith("/none"):
            mc = mcnemar_correctness(
                [not wrongf(r, "final") for r in rows],
                [not wrongf(r, "final") for r in base])
            p_raw = mc.p_value
        summaries.append({
            "arm": name, "n": len(rows), "n_draft_wrong": n_wrong,
            "exact_before": sum(before) / len(rows),
            "exact_after": sum(after) / len(rows),
            "delta": d.point, "delta_lo": d.lo, "delta_hi": d.hi,
            "flag_rate": sum(1 for r in rows if r["flagged"]) / len(rows),
            "miss_rate": (misses / n_wrong) if n_wrong else None,
            "miss_ci": [wilson(misses, n_wrong).lo,
                        wilson(misses, n_wrong).hi] if n_wrong else None,
            "false_alarm_rate": (false_alarms / n_right) if n_right else None,
            "reconciled_rate": (
                sum(1 for r in rows if r.get("reconciled") is True) / len(rows)
                if any(r.get("reconciled") is not None for r in rows) else None),
            "p_raw": p_raw,
        })

    print(f"\n{'arm':<42} {'before':>7} {'after':>7} {'delta':>8} "
          f"{'95% CI':>20} {'miss':>7}")
    print("-" * 100)
    for s in sorted(summaries, key=lambda x: -x["delta"]):
        miss = "—" if s["miss_rate"] is None else f"{s['miss_rate']:.0%}"
        print(f"  {s['arm'][:40]:<40} {s['exact_before']:>6.0%} "
              f"{s['exact_after']:>7.0%} {s['delta']:>+8.1%} "
              f"[{s['delta_lo']:>+6.1%}, {s['delta_hi']:>+6.1%}] {miss:>7}")

    mde = mde_mcnemar(0.15, len(cases))
    print(f"\n  MDE at n={len(cases)} (psi=0.15): {mde:.1%}   "
          f"(was 23.0% at n=26)")

    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "results.json", {
        "n_claims": len(cases), "providers": targets,
        "wall_clock_minutes": wall,
        "usage": {"calls": run_usage.calls, "failures": run_usage.failures,
                  "cost_usd": run_usage.cost_usd},
        "summaries": summaries,
        "checks": {k: v for k, v in arms.items()},
        "mde_at_this_n": mde,
    }, script=__file__, seed=SEED, inputs=[])
    print(f"\n-> {OUT / 'results.json'}")


if __name__ == "__main__":
    main()
