"""B4: run the verification ladder and the generator/checker correlation.

The draft answers are generated once per generator and then put through every
rung, so the comparison is between *checkers* and not between re-rolls of the
generator. Re-generating per rung would confound the two, and A1 showed these
models are not deterministic at temperature 0, so the confound would be real.

Every generator is checked by a judge from its own family and by one from
another, which is the comparison the mechanism result rests on.
"""
from __future__ import annotations

import argparse
import sys
from contextlib import ExitStack
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.models.deduction_a1 import ground_truth, run_llm_method  # noqa: E402
from bima.models.llm import (  # noqa: E402
    LlmClient,
    remaining_credit,
    resolve_provider_models,
)
from bima.models.verification_b4 import (  # noqa: E402
    MIN_ERRORS_FOR_CORRELATION,
    Check,
    RungSummary,
    run_rung,
    summarise_rung,
    to_json,
)
from bima.synth.bills import generate_corpus  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from demo_synthetic_bills import spec_for  # noqa: E402

OUT = ROOT / "runs" / "b4"


def pct(value: float | None) -> str:
    return "     -" if value is None else f"{value:>5.0%}"


def num(value: float | None, width: int = 9, spec: str = ",.0f") -> str:
    return f"{'-':>{width}}" if value is None else f"{value:>{width}{spec}}"


def phi(value: float | None) -> str:
    # "undefined" is not "uncorrelated". A checker that was never wrong has no
    # error pattern, and printing 0.00 there would credit it with a measurement
    # nobody made.
    return "  undef" if value is None else f"{value:>+7.2f}"


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(line_buffering=True)

    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", type=int, default=18)
    ap.add_argument("--budget", type=float, default=2.0)
    ap.add_argument("--generator", default="llm_cot",
                    help="the A1 arm that produces the draft answers")
    # A1 measured gpt-5-nano at 97% unparsed on this exact task and 50 seconds
    # a call: it cannot produce a draft to check, and a checker that returns
    # empty content is not a checker. Excluded by default rather than silently,
    # and re-includable, because "we left a provider out" has to be a stated
    # choice with a measurement behind it.
    ap.add_argument("--providers", default="anthropic,google",
                    help="comma-separated provider families to include")
    args = ap.parse_args()

    credit = remaining_credit()
    print(f"OpenRouter: ${credit.get('usage', 0):.4f} used of ${credit.get('limit')}"
          f"   run budget ${args.budget}")

    wanted = {p.strip() for p in args.providers.split(",") if p.strip()}
    targets = {k: v for k, v in resolve_provider_models().items() if k in wanted}
    dropped = sorted(set(resolve_provider_models()) - wanted)
    print(f"providers: {targets}")
    if dropped:
        print(f"excluded:  {', '.join(dropped)} "
              f"(A1: 97% unparsed on this task, 50s/call)")

    bills = generate_corpus(args.claims, seed=11, version=1)
    cases = []
    for bill in bills:
        spec = spec_for(bill.sum_insured, exempt=["pharmacy", "consumables", "implant"])
        cases.append((spec, bill.claim, ground_truth(spec, bill.claim)))
    payable = sum(1 for c in cases if c[2] > 0)
    print(f"{len(cases)} claims ({payable} payable, {len(cases) - payable} repudiated)")
    print(f"generator arm: {args.generator}\n")

    all_checks: list[Check] = []
    summaries: list[RungSummary] = []
    spend = 0.0

    with ExitStack() as stack:
        clients = {name: stack.enter_context(LlmClient(model=model))
                   for name, model in targets.items()}

        for gen_name, gen_client in clients.items():
            label = f"{gen_name}/{targets[gen_name].split('/')[-1]}"
            print(f"--- generator {label} " + "-" * (58 - len(label)))

            # One draft per claim, reused by every rung below.
            drafts = []
            for spec, claim, truth in cases:
                result = run_llm_method(gen_client, args.generator, spec, claim, truth)
                drafts.append(None if result.predicted is None
                              else Decimal(str(result.predicted)))
            spend = sum(c.usage.cost_usd for c in clients.values())
            n_wrong = sum(1 for (_, _, t), d in zip(cases, drafts, strict=True)
                          if d is None or abs(d - t) > 1)
            print(f"  drafts: {len(cases) - n_wrong}/{len(cases)} exact   "
                  f"${spend:.4f} spent")

            rung_plan: list[tuple[str, str | None]] = [
                ("none", None),
                ("deterministic_gate", None),
                ("self_consistency", None),
                ("chain_of_verification", None),
            ]
            # A judge from every family, so same-family and cross-family are
            # measured against the identical drafts.
            rung_plan += [("llm_judge", name) for name in clients]

            for rung, checker_name in rung_plan:
                if spend >= args.budget:
                    print("  [budget reached]")
                    break
                checks = []
                for (spec, claim, truth), draft in zip(cases, drafts, strict=True):
                    checks.append(run_rung(
                        rung, spec, claim, truth, draft,
                        generator=targets[gen_name],
                        generator_client=gen_client,
                        checker_client=clients[checker_name] if checker_name else None,
                    ))
                    spend = sum(c.usage.cost_usd for c in clients.values())
                    if spend >= args.budget:
                        break
                if not checks:
                    continue
                summary = summarise_rung(checks)
                summaries.append(summary)
                all_checks.extend(checks)
                name = rung if not checker_name else f"{rung}@{checker_name}"
                print(f"  {name:<28} exact {summary.exact_before:>4.0%} -> "
                      f"{summary.exact_after:>4.0%}   caught "
                      f"{pct(summary.recall)} of errors   ${spend:.4f}")

    # ------------------------------------------------------------ the ladder
    print(f"\n{'=' * 104}")
    print("  THE LADDER — what each rung does to the answer")
    print(f"  {'generator':<12} {'rung':<26} {'exact':>13} {'catastrophic':>16} "
          f"{'MAE Rs':>19} {'$':>8}")
    print("-" * 104)
    for s in summaries:
        gen = s.generator.split("/")[0]
        rung = s.rung if s.rung != "llm_judge" else f"llm_judge@{s.checker.split('/')[0]}"
        print(f"  {gen:<12} {rung:<26} "
              f"{s.exact_before:>5.0%} ->{s.exact_after:>5.0%}  "
              f"{s.catastrophic_before:>6.0%} ->{s.catastrophic_after:>6.0%}  "
              f"{num(s.mae_before, 8)} ->{num(s.mae_after, 8)}  {s.cost_usd:>7.4f}")

    # ------------------------------------------------------- the mechanism
    print(f"\n{'=' * 104}")
    print("  THE MECHANISM — a checker is only worth its miss rate")
    print("  miss rate = P(checker accepts | the generator was wrong). Lower is better.")
    print("  Aggregate accuracy hides this: most drafts are right, so a checker")
    print("  that rubber-stamps everything still scores well.\n")
    print(f"  {'generator':<10} {'rung':<22} {'checker':<16} {'same':>5} "
          f"{'wrong':>6} {'miss':>6} {'false alarm':>12} {'phi det':>8} "
          f"{'phi shared':>11} {'same answer':>12}")
    print("-" * 118)
    for s in summaries:
        if s.rung == "none":
            continue
        # phi off one or two wrong drafts is +/-1.00 by arithmetic. Print the
        # count and withhold the correlation rather than publish an artefact.
        det = phi(s.phi_detection) if s.correlation_reportable else "    n/a"
        shared = phi(s.phi_shared_error) if s.correlation_reportable else "    n/a"
        print(f"  {s.generator.split('/')[0]:<10} {s.rung:<22} "
              f"{(s.checker.split('/')[-1])[:16]:<16} "
              f"{('yes' if s.same_family else 'no'):>5} {s.n_draft_wrong:>6} "
              f"{pct(s.miss_rate)} {pct(s.false_alarm_rate):>12} "
              f"{det:>8} {shared:>11} {pct(s.agreement_on_wrong):>12}")
    if summaries and not any(s.correlation_reportable for s in summaries):
        print(f"\n  every correlation withheld: fewer than "
              f"{MIN_ERRORS_FOR_CORRELATION} wrong drafts per arm. Raise --claims.")

    harmful = [s for s in summaries if s.exact_after < s.exact_before]
    if harmful:
        print("\n  rungs that made the answer WORSE by acting on their own verdict:")
        for s in harmful:
            print(f"    {s.generator.split('/')[0]:<10} {s.rung}@"
                  f"{s.checker.split('/')[-1]:<22} "
                  f"{s.exact_before:.0%} -> {s.exact_after:.0%} exact, "
                  f"false alarms on {pct(s.false_alarm_rate).strip()} of correct drafts")
        print("    A checker you act on has to be better than the thing it checks.")

    same = [s for s in summaries if s.rung == "llm_judge" and s.same_family
            and s.miss_rate is not None]
    cross = [s for s in summaries if s.rung == "llm_judge" and not s.same_family
             and s.miss_rate is not None]
    if same and cross:
        # Pool the counts rather than averaging the rates: two arms with 13 and
        # 9 wrong drafts do not each carry half the evidence.
        def pooled(arms):
            wrong = sum(a.n_draft_wrong for a in arms)
            misses = sum(round(a.miss_rate * a.n_draft_wrong) for a in arms)
            return misses, wrong

        same_miss, same_n = pooled(same)
        cross_miss, cross_n = pooled(cross)
        same_rate = same_miss / same_n
        cross_rate = cross_miss / cross_n
        # What one claim is worth. Below this the comparison cannot resolve a
        # difference at all, and printing a verdict would be reading noise.
        resolution = 1 / min(same_n, cross_n)

        print(f"\n  same-family judges miss  {same_rate:>4.0%} "
              f"({same_miss}/{same_n} of the generator's errors)")
        print(f"  cross-family judges miss {cross_rate:>4.0%} "
              f"({cross_miss}/{cross_n})")
        print(f"  one claim is worth {resolution:.0%}, so this comparison "
              f"resolves nothing finer than that")

        if abs(same_rate - cross_rate) <= resolution:
            print("  -> NO measurable same-family penalty. The plan predicted one;")
            print("     at this sample size the data does not show it, and the")
            print("     difference here is smaller than a single claim.")
        elif same_rate > cross_rate:
            print(f"  -> same-family checkers fail together: "
                  f"{same_rate - cross_rate:+.0%} more errors missed")
        else:
            print(f"  -> cross-family checkers miss MORE, "
                  f"{cross_rate - same_rate:+.0%}, the opposite of the prediction")

        rubber = [s for s in summaries if s.rung == "llm_judge"
                  and s.miss_rate == 1.0 and (s.false_alarm_rate or 0) == 0.0]
        if rubber:
            print("\n  what the family split hides: a judge that never disagrees "
                  "at all.")
            for s in rubber:
                print(f"    {s.checker.split('/')[-1]:<24} judging "
                      f"{s.generator.split('/')[0]:<10} missed every one of "
                      f"{s.n_draft_wrong} errors, raised no false alarm, and")
                print(f"    {'':<24} reproduced the candidate figure on "
                      f"{pct(s.agreement_on_wrong).strip()} of them.")
            print("    That is anchoring on the answer it was shown, not "
                  "checking it, and it")
            print("    is a property of the judge rather than of whose family "
                  "it shares.")

    gate = [s for s in summaries if s.rung == "deterministic_gate"]
    if gate:
        print(f"\n  the gate raised {sum(s.false_alarm_rate or 0 for s in gate):.0f} "
              f"false alarms across {sum(s.n for s in gate)} checks, as designed,")
        print("  and its own error vector is constant, so the correlation with the")
        print("  generator is undefined rather than zero — a stronger property.")

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "results.json"
    path.write_text(to_json(summaries, all_checks), encoding="utf-8")
    print(f"\n  total spend ${spend:.4f}")
    print(f"  -> {path}")


if __name__ == "__main__":
    main()
