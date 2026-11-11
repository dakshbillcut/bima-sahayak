"""B3: Claude models on the frozen B3 claim sets (reports/B3_design.md).

    python scripts/run_b3.py --set dev --limit 21 --models claude-haiku-4-5,claude-sonnet-5-5,claude-opus-5-5 --label pilot --dry-run
    python scripts/run_b3.py --set test --models ... --runs 3 --label main

Every request goes through the Message Batches API (50% price) with the
owner's Anthropic key, one batch per (model, effort), charged to ledger task
``B3_ladder``. Batch ids go to ``runs/b3/<label>/state.json`` as soon as they
exist and every scored row to ``rows.jsonl``, so an interrupted run resumes
without paying twice.

Before anything is sent, every frozen case's stored engine answer is
recomputed with the current engine; any difference stops the run (the engine
is Track A's and changes; a moved answer key would score models against the
wrong number).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.stats import wilson  # noqa: E402
from bima.llm import anthropic_direct as ad  # noqa: E402
from bima.llm.budget import Ledger  # noqa: E402
from bima.models.deduction_a1 import (  # noqa: E402
    EXACT_TOLERANCE,
    SYSTEM,
    ground_truth,
    max_tokens_for,
    parse_for,
    prompt_for,
)
from bima.models.llm import LlmResponse  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402

SETS = ROOT / "data" / "benchmarks" / "b3"
METHODS = ["llm_direct", "llm_cot", "llm_structured", "pal"]
#: Output tokens per call measured in the dev pilot (results/b3_pilot.json), x1.5.
#: Models not in the pilot get 2,000. Used only for the pre-call reservation.
OUT_EST = {"claude-haiku-4-5": 1100, "claude-sonnet-5-5": 1700, "claude-opus-5-5": 1600,
           # temperature 0, no thinking: assumed to write about as much as Haiku 4.5
           "claude-sonnet-4-6": 1100, "claude-opus-4-5": 1100}

#: Set by main() from the command line.
CFG = {"methods": METHODS, "run_offset": 0, "task": "B3_ladder", "approval": None}

#: For reservations once the main run exists: a model not yet run borrows the
#: measured usage of its closest relative (same tokenizer and thinking mode).
PROXY = {"claude-sonnet-4-6": "claude-haiku-4-5", "claude-opus-4-5": "claude-haiku-4-5",
         "claude-fable-5-2": "claude-opus-5-5", "claude-haiku-5-5": "claude-sonnet-5-5"}


def measured_usage() -> dict[tuple[str, str], tuple[float, float]]:
    """Mean (input, output) tokens per call by (model, method) from runs/b3/main."""
    path = ROOT / "runs" / "b3" / "main" / "rows.jsonl"
    if not path.exists():
        return {}
    acc: dict = defaultdict(lambda: [0, 0, 0])
    for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()):
        a = acc[(r["model"], r["method"])]
        a[0] += r["in"]
        a[1] += r["out"]
        a[2] += 1
    return {k: (v[0] / v[2], v[1] / v[2]) for k, v in acc.items()}


def reservation(model: str, reqs: list) -> float:
    """Pre-call estimate: measured usage x1.3 where available, else the pilot rule."""
    pin, pout = ad.PRICES[model]
    usage = measured_usage()
    src = model if any(k[0] == model for k in usage) else PROXY.get(model)
    total = 0.0
    for cid, p in reqs:
        method = cid.split("--", 1)[0]
        if src and (src, method) in usage:
            tin, tout = usage[(src, method)]
            tin, tout = tin * 1.3, tout * 1.3
        else:
            tin = (len(json.dumps(p["messages"])) + len(p.get("system", ""))) / 4
            tout = OUT_EST.get(model, 2000)
        total += tin * pin + tout * pout
    return total / 1e6 * ad.BATCH_DISCOUNT


def load(name: str, limit: int | None, stratum: str | None = None) -> list[dict]:
    cases = json.loads((SETS / f"{name}.json").read_text(encoding="utf-8"))
    if stratum:
        cases = [c for c in cases if c["stratum"] == stratum]
    if limit:
        per: dict[str, list] = defaultdict(list)
        for c in cases:
            per[c["stratum"]].append(c)
        k = -(-limit // len(per))
        cases = [c for s in sorted(per) for c in per[s][:k]]
    out = []
    for c in cases:
        spec = PolicySpec.model_validate(c["spec"])
        claim = ClaimInput.model_validate(c["claim"])
        truth = ground_truth(spec, claim)
        if truth != Decimal(c["payable"]):
            sys.exit(f"engine answer moved for {c['claim_id']}: frozen {c['payable']}, "
                     f"now {truth}. Stop: the answer key no longer matches the engine.")
        out.append({**c, "_spec": spec, "_claim": claim, "_truth": truth})
    return out


def mt_for(model: str, method: str) -> int | None:
    return max_tokens_for(method) if ad.SETTINGS[model].temperature is not None else None


def score(model, effort, method, run, case, resp) -> dict:
    pred = parse_for(method, resp)[0] if resp.ok else None
    truth = case["_truth"]
    err = None if pred is None else abs(pred - truth)
    usage = (resp.raw or {}).get("usage", {}) if isinstance(resp.raw, dict) else {}
    thinking = int((usage.get("output_tokens_details") or {}).get("thinking_tokens") or 0)
    return {"model": model, "effort": effort or "default", "method": method, "run": run,
            "claim_id": case["claim_id"], "stratum": case["stratum"],
            "interacting_rules": case["interacting_rules"],
            "truth": float(truth), "pred": None if pred is None else float(pred),
            "exact": pred is not None and err <= EXACT_TOLERANCE,
            "abs_err": None if err is None else float(err),
            "catastrophic": pred is None or (truth > 0 and err / truth > Decimal("0.10"))
            or (truth == 0 and err > EXACT_TOLERANCE),
            "error": resp.error, "stop": resp.finish_reason,
            "in": resp.prompt_tokens, "out": resp.completion_tokens, "thinking": thinking,
            "visible_out": max(resp.completion_tokens - thinking, 0), "cost": resp.cost_usd,
            "temperature_pinned": ad.SETTINGS[model].temperature is not None,
            "raw": (resp.text or "")[:400]}


def requests(model, effort, cases, runs):
    reqs = []
    for c in cases:
        for m in CFG["methods"]:
            prompt = prompt_for(m, c["_spec"], c["_claim"], 0)
            for r in range(CFG["run_offset"], CFG["run_offset"] + runs):
                reqs.append((f"{m}--r{r}--{c['claim_id']}",
                             ad.params_for(model, prompt, SYSTEM, mt_for(model, m), effort)))
    return reqs


def run_model(model, effort, cases, runs, out: Path, state: dict, ledger: Ledger,
              submit_only: bool) -> None:
    key = f"{model}@{effort or 'default'}"
    rows_path = out / "rows.jsonl"
    if state.get(key, {}).get("scored"):
        return
    by_id = {c["claim_id"]: c for c in cases}
    if key not in state:
        reqs = requests(model, effort, cases, runs)
        est = reservation(model, reqs)
        rid = ledger.reserve(CFG["task"], est, model=model, track="B",
                             approval=CFG["approval"],
                             purpose=f"B3 {out.name} {key}, {len(reqs)} requests")
        state[key] = {"id": ad.submit_batch(reqs), "reservation": rid,
                      "requests": len(reqs), "estimate": est}
        (out / "state.json").write_text(json.dumps(state, indent=1), encoding="utf-8")
        print(f"{key}: submitted {state[key]['id']} ({len(reqs)} req, est ${est:.2f})", flush=True)
    if submit_only:
        return
    info = state[key]
    while (st := ad.batch_status(info["id"]))["processing_status"] != "ended":
        print(f"  {key}: {st['processing_status']} {st.get('request_counts')}", flush=True)
        time.sleep(60)
    rows, total = [], 0.0
    for line in ad.batch_results(info["id"]):
        method, run, claim_id = line["custom_id"].split("--", 2)
        res = line["result"]
        resp = (ad.to_response(model, res["message"], batch=True) if res["type"] == "succeeded"
                else LlmResponse(text="", model=model,
                                 error=f"batch {res['type']}: {json.dumps(res.get('error'))[:200]}"))
        total += resp.cost_usd
        rows.append(score(model, effort, method, int(run[1:]), by_id[claim_id], resp))
    with rows_path.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    if not info.get("settled"):
        ledger.settle(info["reservation"], total, note=f"batch {info['id']}")
    info.update(settled=True, scored=True, cost=total)
    (out / "state.json").write_text(json.dumps(state, indent=1), encoding="utf-8")
    print(f"{key}: {len(rows)} rows, ${total:.2f}", flush=True)


def summarise(rows: list[dict]) -> dict:
    cells: dict = defaultdict(list)
    for r in rows:
        cells[(r["model"], r["effort"], r["method"])].append(r)
    out = []
    for (model, effort, method), rs in sorted(cells.items()):
        runs = sorted({r["run"] for r in rs})
        entry = {"model": model, "effort": effort, "method": method, "runs": len(runs),
                 "temperature_pinned": rs[0]["temperature_pinned"], "strata": {}}
        for stratum in ("all", "easy", "medium", "hard"):
            x = [r for r in rs if stratum == "all" or r["stratum"] == stratum]
            if not x:
                continue
            k = sum(r["exact"] for r in x)
            iv = wilson(k, len(x))
            by_claim = defaultdict(list)
            for r in x:
                by_claim[r["claim_id"]].append(r["exact"])
            errs = [r["abs_err"] for r in x if r["abs_err"] is not None]
            entry["strata"][stratum] = {
                "n_rows": len(x), "claims": len(by_claim), "exact": k,
                "rate": round(k / len(x), 4), "ci": [round(iv.lo, 4), round(iv.hi, 4)],
                "pass_all_runs": (round(sum(all(v) for v in by_claim.values()) / len(by_claim), 4)
                                  if len(runs) > 1 else None),
                "catastrophic": sum(r["catastrophic"] for r in x),
                "unparsed": sum(r["pred"] is None for r in x),
                "mae_rupees": round(sum(errs) / len(errs), 2) if errs else None,
                "tokens_in": sum(r["in"] for r in x), "tokens_out": sum(r["out"] for r in x),
                "thinking": sum(r["thinking"] for r in x),
                "cost_usd": round(sum(r["cost"] for r in x), 4)}
        out.append(entry)
    return {"cells": out}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, choices=["dev", "test", "hard"])
    ap.add_argument("--models", required=True)
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--effort", default=None, help="omit for each model's default")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--label", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--methods", default=",".join(METHODS))
    ap.add_argument("--stratum", default=None, choices=["easy", "medium", "hard"],
                    help="only this stratum (the design's extra runs on hard claims)")
    ap.add_argument("--run-offset", type=int, default=0,
                    help="index of the first run, so repeat runs get distinct ids")
    ap.add_argument("--task", default="B3_ladder")
    ap.add_argument("--approval", default=None, help="required for reserve_nov")
    a = ap.parse_args()
    if a.set == "test" and a.limit:
        sys.exit("test is scored once and whole; --limit is for dev")
    CFG.update(methods=[m.strip() for m in a.methods.split(",")], run_offset=a.run_offset,
               task=a.task, approval=a.approval)
    models = [m.strip() for m in a.models.split(",")]
    cases = load(a.set, a.limit, a.stratum)
    out = ROOT / "runs" / "b3" / a.label
    print(f"{a.set}{'/' + a.stratum if a.stratum else ''}: {len(cases)} cases, engine answers "
          f"re-checked; models {models}; methods {CFG['methods']}; runs {a.runs} from "
          f"{a.run_offset}; effort {a.effort or 'default'}; task {a.task}")
    if a.dry_run:
        for m in models:
            reqs = requests(m, a.effort, cases, a.runs)
            chars = sum(len(json.dumps(p["messages"])) for _, p in reqs)
            est = reservation(m, reqs)
            print(f"  {m}: {len(reqs)} requests, ~{chars / 4 / 1e6:.2f}M input tokens, "
                  f"reservation ${est:.2f}")
        return
    out.mkdir(parents=True, exist_ok=True)
    state_path = out / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    ledger = Ledger()
    for m in models:                          # submit all first, so batches run in parallel
        run_model(m, a.effort, cases, a.runs, out, state, ledger, submit_only=True)
    for m in models:
        run_model(m, a.effort, cases, a.runs, out, state, ledger, submit_only=False)
    rows = [json.loads(x) for x in (out / "rows.jsonl").read_text(encoding="utf-8").splitlines()]
    write_json(ROOT / "results" / f"b3_{a.label}.json",
               {"design": "reports/B3_design.md", "set": a.set, "limit": a.limit,
                "stratum": a.stratum, "methods": CFG["methods"], "run_offset": a.run_offset,
                "models": models, "runs": a.runs, "effort": a.effort or "default",
                "ledger_task": a.task,
                **summarise(rows)}, script=__file__, inputs=[SETS / f"{a.set}.json"])
    print(json.dumps(summarise(rows), indent=1)[:4000])


if __name__ == "__main__":
    main()
