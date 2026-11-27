"""Finding 3 answered: the key A1 and B4 comparisons, once, on claims no prompt has seen.

Every LLM experiment so far used a prefix of one seed-11 claim sequence, and
prompts and token limits were adjusted on claims inside later test sets
(docs/PAPER_FACTS.md finding 3). The owner asked (14 Oct 2026) for a fresh
claim set and one frozen run of PAL vs CoT, structured JSON, and gate detection.

**Frozen before any call** (``FROZEN`` below; its sha256 is printed and stored
with the result, and the file is committed before the run):

* claims: ``generate_corpus(150, seed=20261231)``, a seed no file in the
  repository used before 14 Oct 2026 (checked by grep);
* policy: the same synthetic policy as every A1/B4 experiment (``spec_for``);
* A1: methods ``llm_cot``, ``pal``, ``llm_structured`` with their **v0** prompts,
  ``max_tokens_for(method)``, temperature 0, ``SYSTEM``, ``parse_for``;
* B4: one draft per claim from ``COT_FOR_SAMPLING`` with ``COVE_SYSTEM``,
  max_tokens 4,000, temperature 0, ``parse_cot``; then the deterministic gate
  (``bima.eval.gate.gate``, no API);
* models: ``anthropic/claude-haiku-4.5`` and ``google/gemini-2.5-flash-lite``;
* one run. Nothing is re-run after results are seen; a failure is reported.

Results: per-call rows appended to ``runs/holdout/rows.jsonl`` as each cell
finishes; summary ``results/holdout_a1_b4.json``.

    python scripts/run_holdout.py                         # dry run: estimate only
    python scripts/run_holdout.py --run --task holdout    # needs the owner's go-ahead
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.eval.gate import gate  # noqa: E402
from bima.eval.stats import paired_bootstrap_diff, wilson  # noqa: E402
from bima.models.deduction_a1 import (  # noqa: E402
    EXACT_TOLERANCE,
    SYSTEM,
    describe_claim,
    describe_policy,
    ground_truth,
    max_tokens_for,
    parse_cot,
    parse_for,
    prompt_for,
)
from bima.models.verification_b4 import COT_FOR_SAMPLING, COVE_SYSTEM  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402
from demo_synthetic_bills import spec_for  # noqa: E402

FROZEN = {
    "seed": 20261231,
    "n_claims": 150,
    "models": {"anthropic": "anthropic/claude-haiku-4.5",
               "google": "google/gemini-2.5-flash-lite"},
    "a1_methods": ["llm_cot", "pal", "llm_structured"],
    "a1_variant": 0,
    "temperature": 0.0,
    "b4_draft": {"prompt": "COT_FOR_SAMPLING", "system": "COVE_SYSTEM", "max_tokens": 4000},
    "exempt_heads": ["pharmacy", "consumables", "implant"],
    "tolerance_inr": float(EXACT_TOLERANCE),
}
#: Measured cost per call (R5 and Phase 5 runs), used only for the estimate.
COST = {"anthropic": {"llm_cot": 0.0055, "pal": 0.0058, "llm_structured": 0.0050, "draft": 0.0055},
        "google": {"llm_cot": 0.0004, "pal": 0.0004, "llm_structured": 0.0004, "draft": 0.0004}}
OUT_ROWS = ROOT / "runs" / "holdout" / "rows.jsonl"
OUT = ROOT / "results" / "holdout_a1_b4.json"


def frozen_hash() -> str:
    """Hash of the settings and the exact prompt texts the run will send."""
    from bima.models.deduction_a1 import PROMPT_VARIANTS
    blob = json.dumps({"frozen": FROZEN, "system": SYSTEM, "cove_system": COVE_SYSTEM,
                       "cot_for_sampling": COT_FOR_SAMPLING,
                       "a1_prompts": {m: PROMPT_VARIANTS[m][0] for m in FROZEN["a1_methods"]},
                       "max_tokens": {m: max_tokens_for(m) for m in FROZEN["a1_methods"]}},
                      sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def cases():
    bills = generate_corpus(FROZEN["n_claims"], seed=FROZEN["seed"], version=1)
    out = []
    for bill in bills:
        spec = spec_for(bill.sum_insured, exempt=FROZEN["exempt_heads"])
        out.append((spec, bill.claim, ground_truth(spec, bill.claim)))
    return out


def _ci(k: int, n: int) -> list[float]:
    iv = wilson(k, n)
    return [round(iv.lo, 4), round(iv.hi, 4)]


def estimate() -> float:
    n = FROZEN["n_claims"]
    return sum(n * (sum(COST[p][m] for m in FROZEN["a1_methods"]) + COST[p]["draft"])
               for p in FROZEN["models"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true", help="send calls (default: dry run)")
    ap.add_argument("--task", default="holdout", help="ledger task the spend is charged to")
    ap.add_argument("--approval", default=None, help="owner approval note, if the task needs one")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    cs = cases()
    est = estimate()
    print(f"frozen settings sha256 {frozen_hash()}")
    print(f"{len(cs)} claims, seed {FROZEN['seed']}; "
          f"{sum(1 for c in cs if c[2] > 0)} payable")
    calls = len(cs) * (len(FROZEN["a1_methods"]) + 1) * len(FROZEN["models"])
    print(f"{calls} calls, estimated ${est:.2f} (+15% margin ${est * 1.15:.2f})")
    if not args.run:
        print("dry run: no calls sent")
        return
    if OUT.exists() or OUT_ROWS.exists():
        sys.exit("results already exist: this run is done once; refusing to overwrite")

    from bima.llm.ledgered import ledgered_client
    os.environ["BIMA_LEDGER_PURPOSE"] = "holdout A1+B4 (finding 3)"
    Client = ledgered_client(args.task, track="B", approval=args.approval)  # noqa: N806
    OUT_ROWS.parent.mkdir(parents=True, exist_ok=True)
    rows_by_arm: dict[str, list[dict]] = {}
    started = time.perf_counter()

    def keep(arm: str, rows: list[dict]) -> None:
        rows_by_arm[arm] = rows
        with OUT_ROWS.open("a", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps({"arm": arm, **r}, default=str) + "\n")

    for provider, model in FROZEN["models"].items():
        with Client(model=model) as client:
            for method in FROZEN["a1_methods"]:
                prompts = [prompt_for(method, s, c, FROZEN["a1_variant"]) for s, c, _ in cs]
                resp = client.complete_many(prompts, system=SYSTEM,
                                            max_tokens=max_tokens_for(method),
                                            temperature=FROZEN["temperature"],
                                            json_mode=(method == "llm_structured"),
                                            workers=args.workers)
                rows = []
                for (_s, c, truth), r in zip(cs, resp, strict=True):
                    pred, err = parse_for(method, r) if r.ok else (None, r.error)
                    rows.append({"claim_id": c.claim_id, "truth": float(truth),
                                 "predicted": None if pred is None else float(pred),
                                 "exact": pred is not None and abs(pred - truth) <= EXACT_TOLERANCE,
                                 "error": err, "cost": r.cost_usd, "raw": (r.text or "")[:400]})
                keep(f"a1/{method}@{provider}", rows)
                print(f"  a1 {method:<15} @{provider:<9} "
                      f"{sum(x['exact'] for x in rows)}/{len(rows)} exact", flush=True)

            prompts = [COT_FOR_SAMPLING.format(policy=describe_policy(s), claim=describe_claim(c))
                       for s, c, _ in cs]
            resp = client.complete_many(prompts, system=COVE_SYSTEM,
                                        max_tokens=FROZEN["b4_draft"]["max_tokens"],
                                        temperature=FROZEN["temperature"], workers=args.workers)
            rows = []
            for (s, c, truth), r in zip(cs, resp, strict=True):
                draft = parse_cot(r.text) if r.ok else None
                flagged = draft is None or gate(s, c, draft).flagged
                rows.append({"claim_id": c.claim_id, "truth": float(truth),
                             "draft": None if draft is None else float(draft),
                             "draft_right": draft is not None
                             and abs(draft - truth) <= EXACT_TOLERANCE,
                             "flagged": flagged, "error": None if r.ok else r.error,
                             "cost": r.cost_usd})
            keep(f"b4/gate@{provider}", rows)
            wrong = [x for x in rows if not x["draft_right"]]
            print(f"  b4 gate           @{provider:<9} flags {sum(x['flagged'] for x in wrong)}"
                  f"/{len(wrong)} wrong drafts", flush=True)

    summary = {}
    for arm, rows in rows_by_arm.items():
        if arm.startswith("a1/"):
            k = sum(r["exact"] for r in rows)
            summary[arm] = {"exact": k, "n": len(rows), "rate": k / len(rows),
                            "ci95": _ci(k, len(rows))}
        else:
            wrong = [r for r in rows if not r["draft_right"]]
            right = [r for r in rows if r["draft_right"]]
            kd, kf = sum(r["flagged"] for r in wrong), sum(r["flagged"] for r in right)
            summary[arm] = {"drafts_wrong": len(wrong), "detected": kd,
                            "detection": kd / len(wrong) if wrong else None,
                            "detection_ci95": _ci(kd, len(wrong)) if wrong else None,
                            "drafts_right": len(right), "false_flags": kf,
                            "false_flag_rate": kf / len(right) if right else None,
                            "false_flag_ci95": _ci(kf, len(right)) if right else None}
    comparisons = {}
    for provider in FROZEN["models"]:
        a = [float(r["exact"]) for r in rows_by_arm[f"a1/pal@{provider}"]]
        b = [float(r["exact"]) for r in rows_by_arm[f"a1/llm_cot@{provider}"]]
        d = paired_bootstrap_diff(a, b, None, seed=0)
        comparisons[f"pal - cot @{provider}"] = {"diff": d.point, "lo": d.lo, "hi": d.hi}
    write_json(OUT, {"frozen": FROZEN, "frozen_sha256": frozen_hash(), "summary": summary,
                     "comparisons": comparisons,
                     "minutes": round((time.perf_counter() - started) / 60, 1)},
               script=__file__, seed=FROZEN["seed"])
    print(json.dumps({"summary": summary, "comparisons": comparisons}, indent=1, default=str))


if __name__ == "__main__":
    main()
