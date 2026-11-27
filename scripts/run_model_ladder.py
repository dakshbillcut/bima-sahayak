"""A1 across the Claude model ladder: does a frontier model match the engine?

The paper's thesis is that tools decide and the model explains. The strongest
form of that argument is not "a cheap model gets arithmetic wrong" — it is
"the best available model still does not match a hundred lines of deterministic
code, on a task the code solves exactly."

This runs the existing A1 deduction task, unchanged, across model tiers. Ground
truth is the engine, so the task has an exact answer and scoring needs no
judgement.

    python scripts/run_model_ladder.py --pilot                    # 3 claims
    python scripts/run_model_ladder.py --claims 60 --effort low    # M1
    python scripts/run_model_ladder.py --claims 60 --effort default \
        --methods llm_direct --models claude-opus-5-5,... --out-label thinking
    python scripts/run_model_ladder.py --claims 60 --effort max \
        --methods llm_direct --models claude-opus-5-5 --out-label effort-max

The design, fixed before any of these were run, is `docs/MODEL_LADDER.md`.

**Three confounds this run has and the earlier cross-provider runs did not**,
all reported rather than smoothed over:

1. The structured-JSON arm is prompt-only here. The Messages API has no
   `response_format`, so nothing constrains the decoder, while the Google runs
   used OpenRouter's native JSON mode. A low structured score may be the
   missing constraint rather than the model.
2. These are direct API calls, not OpenRouter, so model ids and routing differ
   from the earlier A1 figures. Compare within this study, not across.
3. The 5-generation models reject `temperature`, so they cannot be pinned to 0
   and carry sampling variance the 4-generation models do not. Every cell
   records whether temperature was accepted.
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

sys.path.insert(0, str(ROOT / "scripts"))

from bima.api.settings import SETTINGS  # noqa: E402,F401  (loads .env)
from bima.models.anthropic_client import TIERS, AnthropicClient  # noqa: E402
from bima.models.deduction_a1 import ground_truth, run_llm_method  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

# spec_for lives in the demo script; run_a1_scaled imports it from there too,
# so both studies build their policies identically.
from demo_synthetic_bills import spec_for  # noqa: E402

#: The same four arms the published A1 study used.
METHODS_LLM = ["llm_direct", "llm_cot", "llm_structured", "pal"]

SEED = 20261022

#: One model per tier for the main study, newest and oldest of the big tiers so
#: a generation gap is visible. Overridable with --models.
LADDER = [
    "claude-haiku-4-5-20251001",
    "claude-haiku-5-5",
    "claude-sonnet-4-6",
    "claude-sonnet-5-5",
    "claude-opus-4-5-20251101",
    "claude-opus-5-5",
    "claude-fable-5-1",
]

#: The 5-generation models, which think by default. Used by the thinking arm.
GEN5 = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5",
        "claude-fable-5-1"]


class _EffortClient:
    """Wraps AnthropicClient so every call carries one fixed effort.

    `deduction_a1.run_llm_method` is shared with the published OpenRouter A1
    study and must keep behaving identically there, so the effort setting is
    injected here rather than added to its signature.
    """

    def __init__(self, client: AnthropicClient, effort: str | None) -> None:
        self._client = client
        self._effort = effort

    def complete(self, prompt: str, **kw):                       # noqa: ANN003
        return self._client.complete(prompt, effort=self._effort, **kw)

    def __getattr__(self, name: str):
        return getattr(self._client, name)


def build_claims(n: int) -> list[tuple]:
    """n (spec, claim, truth) triples, built exactly as run_a1_scaled does so
    the two studies are over the same claim population."""
    bills = generate_corpus(n, seed=SEED, version=1)
    out = []
    for bill in bills:
        spec = spec_for(bill.sum_insured,
                        exempt=["pharmacy", "consumables", "implant"])
        out.append((spec, bill.claim, ground_truth(spec, bill.claim)))
    return out


def run_cell(model: str, method: str, cases: list[tuple],
             workers: int = 4, effort: str | None = None) -> dict:
    """One model x one method over every claim."""
    raw = AnthropicClient(model)
    client = _EffortClient(raw, effort)
    started = time.perf_counter()

    # Settle the parameter negotiation on one cheap call before fanning out.
    # Without this, every worker independently discovers that this model
    # refuses `temperature` or `effort`, so a cell spends `workers` wasted
    # 400s and `thinking_mode` depends on which thread lost the race.
    warmup = client.complete("Reply with the digit 7 only.", max_tokens=16)
    negotiated = {"ok": not warmup.error, "error": warmup.error or ""}

    def one(case):
        spec, claim, truth = case
        try:
            return run_llm_method(client, method, spec, claim, truth)
        except Exception as exc:                                 # noqa: BLE001
            return None, str(exc)[:120]

    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for r in pool.map(one, cases):
            results.append(r)

    ok = [r for r in results if r is not None and not isinstance(r, tuple)]
    exact = sum(1 for r in ok if getattr(r, "exact", False))
    unparsed = sum(1 for r in ok if getattr(r, "predicted", None) is None)
    errors = len(results) - len(ok)

    spend = raw.spend.snapshot()

    # A cell that never reached the API must not be reported as a score.
    #
    # The first run of this study showed every 5-generation model at 0.0%
    # exact. They had not scored 0: every call was refused with
    # "HTTP 400: `temperature` is deprecated for this model", and the harness
    # counted a refusal as an unparsed answer. Zero input tokens is the tell —
    # a call that reached the model always bills for its prompt. Publishing
    # that table would have claimed the newest models cannot do arithmetic.
    ran = spend["input_tokens"] > 0 and bool(ok)
    api_errors = sorted({(r.error or "")[:140] for r in ok
                         if getattr(r, "error", None)})

    return {
        "model": model, "method": method,
        "ran": ran,
        "n": len(cases), "scored": len(ok) if ran else 0,
        "exact": exact if ran else None,
        "exact_rate": (round(exact / len(ok), 4) if (ran and ok) else None),
        "unparsed": unparsed if ran else None,
        "errors": errors,
        "api_errors": api_errors[:3],
        "not_run_reason": ("" if ran else
                           (api_errors[0] if api_errors
                            else negotiated["error"]
                            or "no call reached the API; 0 input tokens")),
        "seconds": round(time.perf_counter() - started, 1),
        "input_tokens": spend["input_tokens"],
        "output_tokens": spend["output_tokens"],
        # Billed as output, returned empty. The gap between output_tokens and
        # thinking_tokens is what a reader could actually audit.
        "thinking_tokens": spend["thinking_tokens"],
        "calls": spend["calls"], "failures": spend["failures"],
        # What the arm actually was, not what it was labelled.
        "effort_requested": effort or "model default",
        "thinking_mode": raw.thinking_mode,
        "temperature_pinned": raw.temperature_in_effect is not None,
        "temperature_value": raw.temperature_in_effect,
        "temperature_ever_refused": not raw.sends_temperature,
        "api_notes": list(raw.api_notes),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", type=int, default=60)
    ap.add_argument("--pilot", action="store_true",
                    help="3 claims, to measure tokens before committing")
    ap.add_argument("--models", default=",".join(LADDER),
                    help="comma-separated, or the word gen5")
    ap.add_argument("--methods", default=",".join(METHODS_LLM))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--effort", default="low",
                    help="low|medium|high|xhigh|max, or 'default' to send "
                         "nothing and let the model reason as it pleases")
    ap.add_argument("--out-label", default="",
                    help="suffix for results/model_ladder{_label}.json, so "
                         "the arms of the study do not overwrite each other")
    ap.add_argument("--max-output-tokens", type=int, default=3_000_000,
                    help="hard stop; the run aborts rather than overspending")
    args = ap.parse_args()

    n = 3 if args.pilot else args.claims
    raw_models = args.models.strip()
    models = (GEN5 if raw_models == "gen5"
              else [m.strip() for m in raw_models.split(",") if m.strip()])
    methods = [m.strip() for m in args.methods.split(",") if m.strip()]
    effort = None if args.effort == "default" else args.effort
    label = f"_{args.out_label}" if args.out_label else ""
    out = ROOT / "results" / f"model_ladder{label}.json"

    cases = build_claims(n)
    print(f"{len(cases)} claims x {len(methods)} methods x {len(models)} models "
          f"= {len(cases) * len(methods) * len(models):,} calls")
    print(f"effort={args.effort}  -> {out.name}\n")
    print("  tier       model                            method          "
          "exact   unparsed   in/out/think tokens        time")
    print("  " + "-" * 108)

    tier_of = {m: t for t, ms in TIERS.items() for m in ms}
    rows, total_out = [], 0
    for model in models:
        for method in methods:
            row = run_cell(model, method, cases, args.workers, effort)
            rows.append(row)
            total_out += row["output_tokens"]
            if not row["ran"]:
                print(f"  {tier_of.get(model, '?'):<10} {model:<32} "
                      f"{method:<15}  DID NOT RUN  "
                      f"{row['not_run_reason'][:46]}")
            else:
                rate = f"{row['exact_rate'] * 100:5.1f}%"
                print(f"  {tier_of.get(model, '?'):<10} {model:<32} "
                      f"{method:<15} {rate}  "
                      f"{row['unparsed']:>5}/{row['scored']:<4} "
                      f"{row['input_tokens']:>8,}/{row['output_tokens']:<8,}"
                      f"/{row['thinking_tokens']:<7,} "
                      f"{row['seconds']:>7.1f}s")
            if total_out > args.max_output_tokens:
                print(f"\n  STOPPED: {total_out:,} output tokens exceeds the "
                      f"{args.max_output_tokens:,} cap.")
                break
        else:
            continue
        break

    by_model: dict[str, dict] = {}
    for r in rows:
        m = by_model.setdefault(r["model"], {"input_tokens": 0,
                                             "output_tokens": 0,
                                             "thinking_tokens": 0, "calls": 0})
        m["input_tokens"] += r["input_tokens"]
        m["output_tokens"] += r["output_tokens"]
        m["thinking_tokens"] += r["thinking_tokens"]
        m["calls"] += r["calls"]

    write_json(out, {
        "seed": SEED, "claims": len(cases),
        "models": models, "methods": methods,
        "effort_requested": args.effort,
        "cells": rows,
        "totals": {
            "calls": sum(r["calls"] for r in rows),
            "input_tokens": sum(r["input_tokens"] for r in rows),
            "output_tokens": sum(r["output_tokens"] for r in rows),
            "thinking_tokens": sum(r["thinking_tokens"] for r in rows),
            "by_model": by_model,
        },
        "confounds": [
            "the structured arm is prompt-only: the Messages API has no "
            "response_format, so nothing constrains the decoder, unlike the "
            "earlier Google runs which used OpenRouter's native JSON mode",
            "direct API calls, not OpenRouter: model ids and routing differ "
            "from the earlier A1 figures, so compare within this study",
            "the 5-generation models refuse `temperature`, so they cannot be "
            "pinned to 0 and carry sampling variance the 4-generation models "
            "do not; per-cell `temperature_pinned` records which is which",
            "`thinking_mode` per cell records what the API accepted, not what "
            "was asked for: an arm whose prompt forbids explanation still "
            "reasons unless effort pins it, and that reasoning is billed as "
            "output tokens and returned with empty content",
        ],
        "cost_note": ("tokens only. Per-model prices are not stored anywhere "
                      "in this repository, because a stale price table "
                      "produces a confident wrong spend figure. Multiply "
                      "against the published rate on the day."),
    }, script=__file__, seed=SEED, inputs=[])

    print(f"\n  totals: {sum(r['calls'] for r in rows):,} calls, "
          f"{sum(r['input_tokens'] for r in rows):,} in / "
          f"{sum(r['output_tokens'] for r in rows):,} out "
          f"({sum(r['thinking_tokens'] for r in rows):,} of it hidden "
          f"reasoning)")
    print(f"-> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
