"""B2: prompted arms on the A3 health v3 test set (reports/B2_design.md).

Phase 2's prompt, task, system prompt, 3 training shots (now from v3 train)
and label parser (``bima.models.entailment_llm``), zero-shot and 3-shot,
``--runs`` runs each, on the 794 v3 test examples. Claude models through the
Message Batches API; Gemini 2.5 Flash-Lite through OpenRouter at temperature
0. Every call through the ledger (``--task``, default B3_ladder: the design's
choice, since the plan gives B2 no cap). Rows to ``runs/a3_v3_prompted/rows.jsonl``
as they arrive; a re-run skips what exists.

    BIMA_DATA_ROOT=<data> python scripts/run_a3_v3_prompted.py --models claude-haiku-5-5,gemini --runs 3
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.llm import anthropic_direct as ad  # noqa: E402
from bima.llm.budget import Ledger  # noqa: E402
from bima.models.entailment_llm import (  # noqa: E402
    LABELS,
    PREMISE_CHARS,
    PROMPT,
    SYSTEM,
    TASK,
    build_shots,
    parse_label,
)
from bima.models.llm import LlmResponse  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "a3_entailment_v3"
OUT = ROOT / "runs" / "a3_v3_prompted"
GEMINI = "google/gemini-2.5-flash-lite"
#: Measured on v2 (results/a3_v2_claude_models.json, a3_v2 ledger): dollars per call, batch.
PER_CALL = {"claude-haiku-5-5": 0.00017, "claude-haiku-4-5": 0.0017}


def prompts(test, shots):
    for arm, block in (("zero_shot", ""), ("3_shot", shots)):
        for r in test:
            yield arm, r, PROMPT.format(task=TASK, shots=block, premise=r["premise"][:PREMISE_CHARS],
                                        hypothesis=r["hypothesis"])


def have() -> set[tuple]:
    f = OUT / "rows.jsonl"
    return ({(r["model"], r["arm"], r["run"], r["example_id"])
             for r in map(json.loads, f.read_text(encoding="utf-8").splitlines())}
            if f.exists() else set())


def write(rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "rows.jsonl").open("a", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in rows)


def row(model, arm, run, r, resp: LlmResponse) -> dict:
    label = parse_label(resp.text) if resp.ok else None
    return {"model": model, "arm": arm, "run": run, "example_id": r["example_id"],
            "award_id": r["award_id"], "gold": r["label"],
            "pred": label if label in LABELS else None, "error": resp.error,
            "in": resp.prompt_tokens, "out": resp.completion_tokens, "cost": resp.cost_usd}


def run_claude(model, test, shots, runs, task, ledger):
    state_f = OUT / f"state_{model}.json"
    state = json.loads(state_f.read_text(encoding="utf-8")) if state_f.exists() else {}
    done = have()
    if all((model, arm, k, r["example_id"]) in done for arm, r, _ in prompts(test, shots)
           for k in range(runs)):
        return
    if "id" not in state:
        reqs = [(f"{arm}--r{k}--{r['example_id']}", ad.params_for(model, p, SYSTEM))
                for arm, r, p in prompts(test, shots) for k in range(runs)]
        est = len(reqs) * PER_CALL.get(model, 0.01) * 1.5
        rid = ledger.reserve(task, est, model=model, track="B",
                             purpose=f"B2 A3 v3 prompted, {len(reqs)} requests")
        state = {"id": ad.submit_batch(reqs), "reservation": rid, "estimate": est}
        OUT.mkdir(parents=True, exist_ok=True)
        state_f.write_text(json.dumps(state), encoding="utf-8")
        print(f"{model}: submitted {state['id']} ({len(reqs)}, est ${est:.2f})", flush=True)
    while ad.batch_status(state["id"])["processing_status"] != "ended":
        time.sleep(60)
    by = {r["example_id"]: r for r in test}
    rows, total = [], 0.0
    for line in ad.batch_results(state["id"]):
        arm, run, eid = line["custom_id"].split("--", 2)
        res = line["result"]
        resp = (ad.to_response(model, res["message"], batch=True) if res["type"] == "succeeded"
                else LlmResponse(text="", model=model, error=f"batch {res['type']}"))
        total += resp.cost_usd
        rows.append(row(model, arm, int(run[1:]), by[eid], resp))
    write(rows)
    if not state.get("settled"):
        ledger.settle(state["reservation"], total, note=f"batch {state['id']}")
        state.update(settled=True, cost=total)
        state_f.write_text(json.dumps(state), encoding="utf-8")
    print(f"{model}: {len(rows)} rows, ${total:.2f}", flush=True)


def run_gemini(test, shots, runs, task):
    from bima.llm.ledgered import ledgered_client
    os.environ["BIMA_LEDGER_PURPOSE"] = "B2 A3 v3 prompted (Gemini)"
    done = have()
    with ledgered_client(task, track="B")(model=GEMINI) as client:
        for k in range(runs):
            jobs = [(arm, r, p) for arm, r, p in prompts(test, shots)
                    if (GEMINI, arm, k, r["example_id"]) not in done]
            for i in range(0, len(jobs), 400):
                chunk = jobs[i:i + 400]
                resps = client.complete_many([p for *_, p in chunk], system=SYSTEM, max_tokens=50,
                                             temperature=0.0, workers=8)
                write([row(GEMINI, arm, k, r, resp) for (arm, r, _), resp in
                       zip(chunk, resps, strict=True)])
            print(f"gemini run {k}: done", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--task", default="B3_ladder")
    a = ap.parse_args()
    test = [json.loads(x) for x in (DATA / "test.jsonl").open(encoding="utf-8")]
    train = [json.loads(x) for x in (DATA / "train.jsonl").open(encoding="utf-8")]
    shots = build_shots(train, 3)
    ledger = Ledger()
    for m in a.models.split(","):
        if m == "gemini":
            run_gemini(test, shots, a.runs, a.task)
        else:
            run_claude(m, test, shots, a.runs, a.task, ledger)


if __name__ == "__main__":
    main()
