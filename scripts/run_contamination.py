"""Phase 4: contamination probes over the award corpus.

    --date-split          free; re-slices existing results by award date
    --guided N            API; the guided-completion probe on N awards
    --providers a,b       which providers to probe

Every run reports the result either way. A null result here is as publishable
as a positive one and considerably more reassuring.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.contamination import (  # noqa: E402
    GUIDED_SYSTEM,
    CompletionProbe,
    ProbeSummary,
    build_prompts,
    rouge_l,
)
from bima.eval.stats import cluster_bootstrap, paired_bootstrap_diff  # noqa: E402
from bima.models.llm import LlmClient, remaining_credit, resolve_provider_models  # noqa: E402
from bima.runprov import merge_json  # noqa: E402

#: data/processed is gitignored; BIMA_DATA_ROOT points at the checkout with it.
DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
AWARDS = DATA / "awards.jsonl"
RECENT = DATA / "awards_recent.jsonl"
A3_TEST = DATA / "a3_entailment" / "test.jsonl"
OUT = ROOT / "results" / "contamination.json"


def source_label(src: Path) -> str:
    """The input's path as recorded in the results, relative to the data root.

    It used to be ``src.relative_to(ROOT)``, which raises once the data lives
    in another checkout (BIMA_DATA_ROOT): R5's n = 200 guided run crashed on
    this line after all 400 calls, and its per-award rows were lost.
    """
    return src.relative_to(DATA.parents[1]).as_posix()
SEED = 20260924

#: Stop a provider's leg after this many calls in a row fail. An exhausted
#: account, a revoked key or a withdrawn model all look the same from here:
#: every call fails, the sample silently shrinks, and the summary still
#: reports a number computed on whatever got through.
MAX_CONSECUTIVE_FAILURES = 8

#: Stated training cutoffs are not published precisely enough to pin a single
#: date, so the split is swept over candidate years and the whole sweep is
#: reported. If every award falls on one side of every candidate, the sweep
#: says so and the probe is void — which is the actual situation here.
CANDIDATE_CUTOFFS = [2019, 2020, 2021, 2022, 2023, 2024]


def date_split() -> dict:
    """Re-slice the evaluated results by award date. Free."""
    test = [json.loads(line) for line in A3_TEST.open(encoding="utf-8")]
    years = Counter(r.get("award_year") for r in test)

    corpus_years: Counter = Counter()
    for line in AWARDS.open(encoding="utf-8"):
        corpus_years[json.loads(line).get("award_year")] += 1

    recent_years: Counter = Counter()
    if RECENT.exists():
        for line in RECENT.open(encoding="utf-8"):
            recent_years[json.loads(line).get("award_year")] += 1

    dated = {y: n for y, n in years.items() if y}
    sweep = []
    for cutoff in CANDIDATE_CUTOFFS:
        before = sum(n for y, n in dated.items() if y < cutoff)
        after = sum(n for y, n in dated.items() if y >= cutoff)
        sweep.append({"cutoff": cutoff, "before": before, "after": after,
                      "usable": before > 0 and after > 0})

    return {
        "a3_test_year_counts": {str(k): v for k, v in sorted(
            years.items(), key=lambda kv: (kv[0] is None, kv[0]))},
        "a3_test_dated": sum(dated.values()),
        "a3_test_undated": years.get(None, 0),
        "a3_test_year_range": [min(dated), max(dated)] if dated else None,
        "corpus_year_range": [
            min(y for y in corpus_years if y),
            max(y for y in corpus_years if y)] if corpus_years else None,
        "corpus_dated_2018_or_later": sum(
            n for y, n in corpus_years.items() if y and y >= 2018),
        "recent_corpus_available": RECENT.exists(),
        "recent_corpus_year_counts": {str(k): v for k, v in sorted(
            recent_years.items(), key=lambda kv: (kv[0] is None, kv[0]))},
        "cutoff_sweep": sweep,
        "any_usable_split": any(s["usable"] for s in sweep),
    }


def guided_completion(n: int, providers: list[str], budget: float,
                      prefix_chars: int = 1200,
                      source: Path | None = None,
                      year_min: int | None = None,
                      year_max: int | None = None,
                      label: str = "all") -> dict:
    """Probe N awards with and without their identifier.

    ``year_min`` / ``year_max`` select a cohort, which is how the recency
    contrast is run: the same probe over an old cohort and a recent one.
    """
    rng = np.random.default_rng(SEED)
    src = source or AWARDS
    awards = [json.loads(line) for line in src.open(encoding="utf-8")]
    if year_min is not None or year_max is not None:
        awards = [a for a in awards
                  if a.get("award_year")
                  and (year_min is None or a["award_year"] >= year_min)
                  and (year_max is None or a["award_year"] <= year_max)]
    # Only awards long enough to have a real continuation to compare against.
    usable = [a for a in awards
              if len(a.get("full_text", "")) > prefix_chars + 800
              and a.get("case_no")]
    picked = [usable[i] for i in rng.choice(len(usable), size=min(n, len(usable)),
                                            replace=False)]
    print(f"  {len(picked)} awards sampled from {len(usable):,} long enough to probe")

    targets = {k: v for k, v in resolve_provider_models().items()
               if k in set(providers)}
    print(f"  providers: {targets}")

    summaries = []
    for provider, model_id in targets.items():
        probes: list[CompletionProbe] = []
        started = time.perf_counter()
        with LlmClient(model=model_id) as client:
            consecutive_failures = 0
            for award in picked:
                if client.usage.cost_usd >= budget / max(len(targets), 1):
                    print(f"    [budget reached for {provider}]")
                    break
                # A leg that cannot complete a single call must stop, not grind
                # through the rest of the sample at three retries apiece. When
                # the account ran out of credit mid-leg the run continued for
                # half an hour, silently reducing n from 120 to 82 with nothing
                # in the results file saying why (silent bug 17).
                if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                    print(f"    [{provider}: {consecutive_failures} consecutive "
                          f"failures, abandoning this leg]")
                    break
                guided_prompt, control_prompt, reference = build_prompts(
                    award, prefix_chars)
                probe = CompletionProbe(
                    award_id=award.get("award_id", ""),
                    case_no=award.get("case_no", ""),
                    centre=award.get("centre"),
                    insurer=award.get("insurer_normalised"),
                    award_year=award.get("award_year"),
                    reference=reference[:400])

                g = client.complete(guided_prompt, system=GUIDED_SYSTEM,
                                    max_tokens=700, temperature=0.0)
                c = client.complete(control_prompt, system=GUIDED_SYSTEM,
                                    max_tokens=700, temperature=0.0)
                if not g.ok or not c.ok:
                    probe.error = (g.error or c.error or "")[:120]
                    consecutive_failures += 1
                else:
                    consecutive_failures = 0
                    probe.guided_text = g.text[:400]
                    probe.control_text = c.text[:400]
                    probe.guided_rouge = rouge_l(g.text, reference)
                    probe.control_rouge = rouge_l(c.text, reference)
                probes.append(probe)

        ok = [p for p in probes if p.gap is not None]
        # Why a probe failed has to survive into the results file: a gap
        # computed on a subset is only interpretable if the dropout is.
        errors = Counter(p.error or "unknown" for p in probes
                         if p.gap is None)
        if errors:
            print(f"    {provider:<10} dropped {sum(errors.values())} of "
                  f"{len(probes)}:")
            for reason, count in errors.most_common(5):
                print(f"        {count:>4}  {reason[:88]}")
        if ok:
            gaps = [p.gap for p in ok]
            guided = [p.guided_rouge for p in ok]
            control = [p.control_rouge for p in ok]
            diff = paired_bootstrap_diff(guided, control, None, np.mean, seed=SEED)
            g_iv = cluster_bootstrap(guided, None, np.mean, seed=SEED)
            c_iv = cluster_bootstrap(control, None, np.mean, seed=SEED)
            summary = ProbeSummary(
                model=model_id, n=len(ok),
                guided_mean=g_iv.point, control_mean=c_iv.point,
                gap_mean=float(np.mean(gaps)),
                gap_lo=diff.lo, gap_hi=diff.hi,
                n_failed=len(probes) - len(ok),
                failure_reasons=dict(errors),
                per_award=[{"award_id": p.award_id, "case_no": p.case_no,
                            "year": p.award_year, "guided": p.guided_rouge,
                            "control": p.control_rouge, "gap": p.gap}
                           for p in ok])
        else:
            summary = ProbeSummary(model=model_id, n=0, guided_mean=None,
                                   control_mean=None, gap_mean=None,
                                   gap_lo=None, gap_hi=None,
                                   n_failed=len(probes),
                                   failure_reasons=dict(errors))
        summaries.append(summary)
        elapsed = time.perf_counter() - started
        print(f"    {provider:<10} n={summary.n:<4} guided "
              f"{summary.guided_mean or 0:.4f}  control "
              f"{summary.control_mean or 0:.4f}  gap "
              f"{summary.gap_mean or 0:+.4f} "
              f"[{summary.gap_lo or 0:+.4f}, {summary.gap_hi or 0:+.4f}]  "
              f"{elapsed / 60:.1f} min")

    return {"prefix_chars": prefix_chars,
            "n_requested": n,
            "cohort": label,
            "source": source_label(src),
            "year_min": year_min, "year_max": year_max,
            "summaries": [s.__dict__ for s in summaries]}


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(line_buffering=True)

    ap = argparse.ArgumentParser()
    ap.add_argument("--date-split", action="store_true")
    ap.add_argument("--guided", type=int, default=0)
    ap.add_argument("--recency", type=int, default=0,
                    help="run the old-vs-recent contrast on N awards per cohort")
    ap.add_argument("--providers", default="anthropic,google")
    ap.add_argument("--budget", type=float, default=2.0)
    args = ap.parse_args()

    out: dict = {}

    if args.date_split or args.guided == 0:
        print("4.1  date split (free)")
        out["date_split"] = date_split()
        d = out["date_split"]
        print(f"     A3 test years        : {d['a3_test_year_counts']}")
        print(f"     corpus year range    : {d['corpus_year_range']}")
        print(f"     corpus dated >= 2018 : {d['corpus_dated_2018_or_later']}")
        print(f"     recent corpus parsed : {d['recent_corpus_available']}"
              + (f"  years {sorted(k for k in d['recent_corpus_year_counts'] if k != 'None')}"
                 if d["recent_corpus_available"] else ""))
        for s in d["cutoff_sweep"]:
            print(f"       cutoff {s['cutoff']}: before {s['before']:>4}  "
                  f"after {s['after']:>4}  usable {s['usable']}")
        print(f"     ANY USABLE SPLIT     : {d['any_usable_split']}")

    if args.guided:
        credit = remaining_credit()
        print(f"\n4.2  guided completion   (${credit.get('usage', 0):.2f} used "
              f"of ${credit.get('limit')})")
        run = guided_completion(
            args.guided, [p.strip() for p in args.providers.split(",")],
            args.budget)
        # Append, never replace. A repeat run of this probe is a replication,
        # and after bug 16 the whole point is that a later run cannot delete
        # what an earlier one measured. `guided_completion` stays pointing at
        # the newest run so existing readers keep working.
        prior = []
        if OUT.exists():
            try:
                prior = json.loads(OUT.read_text(encoding="utf-8")).get(
                    "guided_completion_runs", [])
            except json.JSONDecodeError:
                prior = []
        out["guided_completion_runs"] = prior + [run]
        out["guided_completion"] = run

    if args.recency:
        if not RECENT.exists():
            print("\n4.1b recency contrast: awards_recent.jsonl not built; skipped")
        else:
            credit = remaining_credit()
            print(f"\n4.1b recency contrast   "
                  f"(${credit.get('usage', 0):.2f} of ${credit.get('limit')})")
            providers = [p.strip() for p in args.providers.split(",")]
            print("  old cohort (2003-2012, on the web for a decade or more):")
            old_cohort = guided_completion(args.recency, providers,
                                           args.budget / 2, source=AWARDS,
                                           year_max=2012, label="2003-2012")
            print("  recent cohort (2019-2023):")
            new_cohort = guided_completion(args.recency, providers,
                                           args.budget / 2, source=RECENT,
                                           year_min=2019, label="2019-2023")
            gaps = {}
            for cohort, name in ((old_cohort, "old"), (new_cohort, "recent")):
                for summary in cohort["summaries"]:
                    gaps.setdefault(summary["model"], {})[name] = summary["gap_mean"]
            print(f"\n  {'model':<34} {'old gap':>10} {'recent gap':>12} "
                  f"{'difference':>12}")
            for model, g in gaps.items():
                o, r = g.get("old"), g.get("recent")
                diff = (o - r) if (o is not None and r is not None) else None
                print(f"  {model[:34]:<34} "
                      f"{(o if o is not None else float('nan')):>10.4f} "
                      f"{(r if r is not None else float('nan')):>12.4f} "
                      f"{(diff if diff is not None else float('nan')):>12.4f}")
            print("  A positive difference would mean older awards are better")
            print("  recalled, which is what memorisation would look like.")
            run = {"old": old_cohort, "recent": new_cohort, "gaps": gaps,
                   "providers": providers}
            # Append, for the same reason as the guided probe: a run covering
            # one provider must not delete a run covering another.
            prior_runs = []
            if OUT.exists():
                try:
                    prior_runs = json.loads(OUT.read_text(encoding="utf-8")).get(
                        "recency_contrast_runs", [])
                except json.JSONDecodeError:
                    prior_runs = []
            out["recency_contrast_runs"] = prior_runs + [run]
            out["recency_contrast"] = run

    # merge, never replace: this script writes one block per probe and a run
    # that exercises one probe must not destroy the others (silent bug 16).
    merge_json(OUT, out, script=__file__, seed=SEED,
               inputs=[AWARDS, A3_TEST] + ([RECENT] if RECENT.exists() else []))
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
