"""Fresh-claims holdout across Claude models (and Gemini), as fixed in
reports/holdout_design.md before any call on the held-out claims.

    python scripts/run_holdout_v2.py --dry-run    # estimate only, no calls
    python scripts/run_holdout_v2.py              # submit, wait, fetch, score

Claude arms go through the Message Batches API (50% price) with the owner's
Anthropic key (ledger task ``claude_direct``); Gemini goes through OpenRouter
(ledger task ``R5``). Batch ids are written to ``runs/holdout_v2/state.json``
the moment they exist, and every result row to ``runs/holdout_v2/rows.jsonl``,
so an interrupted run resumes without paying twice.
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
from bima.llm import anthropic_direct as ad  # noqa: E402
from bima.llm.budget import Ledger  # noqa: E402
from bima.models.deduction_a1 import (  # noqa: E402
    EXACT_TOLERANCE,
    PROMPT_VARIANTS,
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

SEED, N = 20261231, 300
CLAUDE = ["claude-haiku-4-5", "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5",
          "claude-fable-5-1"]
GEMINI = "google/gemini-2.5-flash-lite"
METHODS = ["llm_direct", "llm_cot", "llm_structured", "pal"]
DRAFT = "b4_draft"
#: Pilot cost per call (sync, results/pilot_claude_models.json); batch halves it.
PILOT_COST = {"claude-haiku-4-5": 0.00402, "claude-haiku-5-5": 0.00082,
              "claude-sonnet-5-5": 0.01214, "claude-opus-5-5": 0.02676,
              "claude-fable-5-1": 0.05379}
OUT = ROOT / "runs" / "holdout_v2"
STATE, ROWS = OUT / "state.json", OUT / "rows.jsonl"
RESULT = ROOT / "results" / "holdout_v2.json"


def cases():
    out = []
    for bill in generate_corpus(N, seed=SEED, version=1):
        spec = spec_for(bill.sum_insured, exempt=["pharmacy", "consumables", "implant"])
        out.append((spec, bill.claim, ground_truth(spec, bill.claim)))
    return out


def prompts(spec, claim) -> dict[str, tuple[str, str]]:
    p = {m: (prompt_for(m, spec, claim, 0), SYSTEM) for m in METHODS}
    p[DRAFT] = (COT_FOR_SAMPLING.format(policy=describe_policy(spec),
                                        claim=describe_claim(claim)), COVE_SYSTEM)
    return p


def frozen_sha() -> str:
    blob = json.dumps({"seed": SEED, "n": N, "claude": CLAUDE, "gemini": GEMINI,
                       "settings": {m: vars(s) for m, s in ad.SETTINGS.items()},
                       "prompts": {m: PROMPT_VARIANTS[m][0] for m in METHODS},
                       "draft": COT_FOR_SAMPLING, "system": SYSTEM, "cove_system": COVE_SYSTEM},
                      sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def load_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"batches": {}}


def save_state(state: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1), encoding="utf-8")


def done_keys() -> set[tuple[str, str, str]]:
    if not ROWS.exists():
        return set()
    return {(r["model"], r["method"], r["claim_id"])
            for r in map(json.loads, ROWS.read_text(encoding="utf-8").splitlines())}


def append_rows(rows: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with ROWS.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, default=str) + "\n")


def score_row(model, method, resp, spec, claim, truth) -> dict:
    if method == DRAFT:
        pred = parse_cot(resp.text) if resp.ok else None
        flagged = pred is None or gate(spec, claim, pred).flagged
    else:
        pred = parse_for(method, resp)[0] if resp.ok else None
        flagged = None
    return {"model": model, "method": method, "claim_id": claim.claim_id,
            "truth": float(truth), "pred": None if pred is None else float(pred),
            "exact": pred is not None and abs(pred - truth) <= EXACT_TOLERANCE,
            "flagged": flagged, "error": resp.error, "stop": resp.finish_reason,
            "in": resp.prompt_tokens, "out": resp.completion_tokens, "cost": resp.cost_usd,
            "raw": (resp.text or "")[:400]}


def complete_rows(model: str, cs) -> bool:
    have = done_keys()
    return all((model, m, c.claim_id) in have for _, c, _ in cs for m in METHODS + [DRAFT])


def run_claude(model: str, cs, state: dict, ledger: Ledger, *, submit_only: bool = False) -> None:
    by_id = {c.claim_id: (s, c, t) for s, c, t in cs}
    if complete_rows(model, cs):
        print(f"{model}: all rows present")
        return
    info = state["batches"].get(model)
    if info is None:
        reqs = []
        for spec, claim, _ in cs:
            for m, (prompt, system) in prompts(spec, claim).items():
                mt = (max_tokens_for(m) if m != DRAFT else 4000) \
                    if model == "claude-haiku-4-5" else None
                reqs.append((f"{m}--{claim.claim_id}", ad.params_for(model, prompt, system, mt)))
        est = len(reqs) * PILOT_COST[model] * ad.BATCH_DISCOUNT * 1.5
        rid = ledger.reserve("claude_direct", est, model=model, track="B",
                             purpose=f"holdout v2 batch, {len(reqs)} requests")
        batch_id = ad.submit_batch(reqs)
        state["batches"][model] = {"id": batch_id, "reservation": rid, "requests": len(reqs),
                                   "estimate": est}
        save_state(state)
        print(f"{model}: submitted batch {batch_id} ({len(reqs)} requests, est ${est:.2f})")
        info = state["batches"][model]
    if submit_only:
        return
    while (st := ad.batch_status(info["id"]))["processing_status"] != "ended":
        c = st.get("request_counts", {})
        print(f"  {model}: {st['processing_status']} {c}", flush=True)
        time.sleep(60)
    rows, total = [], 0.0
    for line in ad.batch_results(info["id"]):
        method, claim_id = line["custom_id"].split("--", 1)
        spec, claim, truth = by_id[claim_id]
        res = line["result"]
        if res["type"] == "succeeded":
            resp = ad.to_response(model, res["message"], batch=True)
        else:
            from bima.models.llm import LlmResponse
            resp = LlmResponse(text="", model=model, error=f"batch {res['type']}: "
                               f"{json.dumps(res.get('error'))[:200]}")
        total += resp.cost_usd
        rows.append(score_row(model, method, resp, spec, claim, truth))
    append_rows(rows)
    if not info.get("settled"):
        ledger.settle(info["reservation"], total, note=f"batch {info['id']}")
        info["settled"], info["cost"] = True, total
        save_state(state)
    print(f"{model}: {len(rows)} rows, ${total:.2f}")


def run_gemini(cs) -> None:
    have = done_keys()
    todo = [(s, c, t) for s, c, t in cs
            if not all((GEMINI, m, c.claim_id) in have for m in METHODS + [DRAFT])]
    if not todo:
        print("gemini: all rows present")
        return
    import bima.models.llm as llm
    from bima.llm.ledgered import ledgered_client
    os.environ["BIMA_LEDGER_PURPOSE"] = "holdout v2 (Gemini)"
    client_cls = ledgered_client("R5", track="B")
    with client_cls(model=GEMINI) as client:
        for m in METHODS + [DRAFT]:
            jobs = [(s, c, t, prompts(s, c)[m]) for s, c, t in todo]
            resps = client.complete_many(
                [p for *_, (p, _) in jobs], system=jobs[0][3][1],
                max_tokens=max_tokens_for(m) if m != DRAFT else 4000, temperature=0.0,
                json_mode=(m == "llm_structured"), workers=8)
            append_rows([score_row(GEMINI, m, r, s, c, t)
                         for (s, c, t, _), r in zip(jobs, resps, strict=True)])
            print(f"gemini {m}: done")
    del llm


def summarise() -> dict:
    rows = [json.loads(x) for x in ROWS.read_text(encoding="utf-8").splitlines()]
    models = [m for m in CLAUDE + [GEMINI] if any(r["model"] == m for r in rows)]
    out = {"models": {}, "comparisons": {}}
    for model in models:
        rs = [r for r in rows if r["model"] == model]
        entry = {}
        for m in METHODS:
            x = [r for r in rs if r["method"] == m]
            k = sum(r["exact"] for r in x)
            iv = wilson(k, len(x))
            entry[m] = {"exact": k, "n": len(x), "rate": round(k / len(x), 4),
                        "ci": [round(iv.lo, 4), round(iv.hi, 4)],
                        "errors": sum(r["error"] is not None for r in x)}
        d = [r for r in rs if r["method"] == DRAFT]
        wrong = [r for r in d if not r["exact"]]
        right = [r for r in d if r["exact"]]
        kd, kf = sum(r["flagged"] for r in wrong), sum(r["flagged"] for r in right)
        entry["gate"] = {"drafts_right": len(right), "drafts_wrong": len(wrong),
                         "detected": kd, "false_flags": kf,
                         "detection_ci": [round(v, 4) for v in (wilson(kd, len(wrong)).lo,
                                                                 wilson(kd, len(wrong)).hi)]
                         if wrong else None,
                         "false_flag_ci": [round(v, 4) for v in (wilson(kf, len(right)).lo,
                                                                  wilson(kf, len(right)).hi)]
                         if right else None}
        entry["cost_usd"] = round(sum(r["cost"] for r in rs), 4)
        entry["cost_per_claim"] = round(entry["cost_usd"] / N, 5)
        out["models"][model] = entry
        ids = sorted({r["claim_id"] for r in rs})
        get = {(r["method"], r["claim_id"]): float(r["exact"]) for r in rs}
        for a, b in (("pal", "llm_cot"), ("llm_cot", "llm_structured"), ("llm_cot", "llm_direct")):
            dd = paired_bootstrap_diff([get[(a, i)] for i in ids], [get[(b, i)] for i in ids],
                                       None, seed=0)
            out["comparisons"][f"{model}: {a} - {b}"] = {
                "diff": round(dd.point, 4), "ci": [round(dd.lo, 4), round(dd.hi, 4)],
                "excludes_zero": dd.lo > 0 or dd.hi < 0}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--models", default=",".join(CLAUDE + ["gemini"]))
    args = ap.parse_args()
    wanted = [m.strip() for m in args.models.split(",")]
    cs = cases()
    assert len({c.claim_id for _, c, _ in cs}) == N
    est = sum(N * 5 * PILOT_COST[m] * ad.BATCH_DISCOUNT for m in CLAUDE if m in wanted)
    print(f"frozen settings sha256 {frozen_sha()}")
    print(f"{N} claims (seed {SEED}); Claude estimate ${est:.2f} with the batch discount")
    if args.dry_run:
        return
    state = load_state()
    ledger = Ledger()
    for m in CLAUDE:                      # submit every batch first, so they run in parallel
        if m in wanted:
            run_claude(m, cs, state, ledger, submit_only=True)
    for m in CLAUDE:
        if m in wanted:
            run_claude(m, cs, state, ledger)
    if "gemini" in wanted:
        run_gemini(cs)
    summary = summarise()
    write_json(RESULT, {"design": "reports/holdout_design.md", "frozen_sha256": frozen_sha(),
                        "seed": SEED, "n_claims": N, **summary},
               script=__file__, seed=SEED)
    print(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
