"""Pilot: measure tokens, cost and parse rate per Claude model before sizing
the frozen holdout run. Uses 3 throwaway claims from seed 777001 (not the
holdout's seed), so nothing about the held-out claims is seen.

    python scripts/pilot_claude_models.py      -> results/pilot_claude_models.json
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.llm import anthropic_direct as ad  # noqa: E402
from bima.models.deduction_a1 import (  # noqa: E402
    EXACT_TOLERANCE,
    SYSTEM,
    describe_claim,
    describe_policy,
    ground_truth,
    parse_cot,
    parse_for,
    prompt_for,
)
from bima.models.verification_b4 import COT_FOR_SAMPLING, COVE_SYSTEM  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402
from demo_synthetic_bills import spec_for  # noqa: E402

MODELS = list(ad.PRICES)
METHODS = ["llm_direct", "llm_cot", "llm_structured", "pal"]


def main() -> None:
    cases = []
    for bill in generate_corpus(3, seed=777001, version=1):
        spec = spec_for(bill.sum_insured, exempt=["pharmacy", "consumables", "implant"])
        cases.append((spec, bill.claim, ground_truth(spec, bill.claim)))
    jobs = []
    for model in MODELS:
        for spec, claim, truth in cases:
            for m in METHODS:
                jobs.append((model, m, prompt_for(m, spec, claim, 0), SYSTEM, truth))
            jobs.append((model, "b4_draft", COT_FOR_SAMPLING.format(
                policy=describe_policy(spec), claim=describe_claim(claim)), COVE_SYSTEM, truth))

    def run(job):
        model, method, prompt, system, truth = job
        t0 = time.perf_counter()
        r = ad.complete(model, prompt, system=system, task="claude_direct",
                        purpose="pilot: cost per model")
        if r.ok:
            pred = parse_cot(r.text) if method == "b4_draft" else parse_for(method, r)[0]
        else:
            pred = None
        return {"model": model, "method": method, "ok": r.ok, "error": r.error,
                "stop": r.finish_reason, "in": r.prompt_tokens, "out": r.completion_tokens,
                "cost": r.cost_usd, "seconds": round(time.perf_counter() - t0, 1),
                "parsed": pred is not None,
                "exact": pred is not None and abs(pred - truth) <= EXACT_TOLERANCE}

    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(run, jobs))
    summary = {}
    for model in MODELS:
        rs = [r for r in rows if r["model"] == model]
        summary[model] = {
            "calls": len(rs), "errors": sum(not r["ok"] for r in rs),
            "cost": round(sum(r["cost"] for r in rs), 4),
            "mean_cost_per_call": round(sum(r["cost"] for r in rs) / len(rs), 5),
            "mean_out_tokens": round(sum(r["out"] for r in rs) / len(rs)),
            "mean_seconds": round(sum(r["seconds"] for r in rs) / len(rs), 1),
            "parsed": sum(r["parsed"] for r in rs), "exact": sum(r["exact"] for r in rs),
            "by_method_out_tokens": {m: round(sum(r["out"] for r in rs if r["method"] == m) / 3)
                                     for m in METHODS + ["b4_draft"]},
            "stops": sorted({str(r["stop"]) for r in rs}),
            "error_examples": [r["error"][:160] for r in rs if r["error"]][:2],
        }
        print(model, json.dumps(summary[model]))
    write_json(ROOT / "results" / "pilot_claude_models.json",
               {"note": "pilot only; 3 throwaway claims (seed 777001)", "summary": summary,
                "rows": rows}, script=__file__, seed=777001)


if __name__ == "__main__":
    main()
