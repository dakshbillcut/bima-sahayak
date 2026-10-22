"""A3 health v2: zero-shot and 3-shot prompting on the current Claude models.

An addition to reports/A3_resplit_design.md, fixed before any call (22 Oct
2026, owner's Anthropic credit). Exactly the Phase 2 prompt, task text, system
prompt, 3 training shots and label parser (``bima.models.entailment_llm``),
on the locked v2 test set (351 examples). Models at their defaults (adaptive
thinking; the API rejects temperature 0 on these models): Haiku 5.5, Sonnet
5.5, Opus 5.5, Fable 5.1. Through Message Batches (50% price), ledger task
``claude_direct``. Unparsed answers count as wrong, as in Phase 2.

Analysis: as in the design. Seed-free (one run per arm), award-clustered
macro-F1 interval by ``scripts/analyse_a3_v2.py``, which picks these arms up
from ``runs/a3_v2_claude_models/results.json``.

    BIMA_DATA_ROOT=<checkout with data/processed> python scripts/run_a3_v2_claude_models.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.metrics import classification_report  # noqa: E402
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
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "a3_entailment_v2"
OUT = ROOT / "runs" / "a3_v2_claude_models"
STATE = OUT / "state.json"
MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5", "claude-fable-5-1"]
#: Rough per-call estimate for the reservation (thinking + ~2k input), batch price.
EST = {"claude-haiku-5-5": 0.0005, "claude-sonnet-5-5": 0.008, "claude-opus-5-5": 0.016,
       "claude-fable-5-1": 0.04}


def main() -> None:
    test = [json.loads(x) for x in (DATA / "test.jsonl").open(encoding="utf-8")]
    train = [json.loads(x) for x in (DATA / "train.jsonl").open(encoding="utf-8")]
    shots = build_shots(train, 3)
    arms = {"zero_shot": "", "3_shot": shots}
    OUT.mkdir(parents=True, exist_ok=True)
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    ledger = Ledger()
    for model in MODELS:
        if model in state:
            continue
        reqs = []
        for arm, block in arms.items():
            for r in test:
                prompt = PROMPT.format(task=TASK, shots=block, premise=r["premise"][:PREMISE_CHARS],
                                       hypothesis=r["hypothesis"])
                reqs.append((f"{arm}--{r['example_id']}", ad.params_for(model, prompt, SYSTEM)))
        est = len(reqs) * EST[model] * 1.5
        rid = ledger.reserve("claude_direct", est, model=model, track="B",
                             purpose=f"A3 v2 prompted, {len(reqs)} requests")
        state[model] = {"id": ad.submit_batch(reqs), "reservation": rid, "estimate": est}
        STATE.write_text(json.dumps(state, indent=1), encoding="utf-8")
        print(f"{model}: submitted {state[model]['id']} ({len(reqs)} requests, est ${est:.2f})",
              flush=True)

    gold_of = {r["example_id"]: r["label"] for r in test}
    results = []
    for model in MODELS:
        info = state[model]
        while (st := ad.batch_status(info["id"]))["processing_status"] != "ended":
            print(f"  {model}: {st['request_counts']}", flush=True)
            time.sleep(60)
        lines = ad.batch_results(info["id"])
        (OUT / f"{model}.jsonl").write_text("\n".join(json.dumps(x) for x in lines),
                                             encoding="utf-8")
        total = 0.0
        for arm in arms:
            gold, pred, preds, unparsed, refusals = [], [], [], 0, 0
            for line in lines:
                a, eid = line["custom_id"].split("--", 1)
                if a != arm:
                    continue
                res = line["result"]
                resp = ad.to_response(model, res["message"], batch=True) \
                    if res["type"] == "succeeded" else None
                total += resp.cost_usd if resp else 0.0
                refusals += bool(resp and resp.error)
                label = parse_label(resp.text) if resp and resp.ok else None
                if label not in LABELS:
                    unparsed += 1
                    label = next(x for x in LABELS if x != gold_of[eid])
                gold.append(gold_of[eid])
                pred.append(label)
                preds.append({"example_id": eid, "gold": gold_of[eid], "pred": label,
                              "error": None if resp and resp.ok else
                              (resp.error if resp else res["type"])})
            rep = classification_report(gold, pred, LABELS)
            results.append({"arm": f"{arm}@{model}", "model": model, "n": len(gold),
                            "macro_f1": rep.macro_f1, "accuracy": rep.accuracy,
                            "unparsed": unparsed, "refusals": refusals, "predictions": preds})
            print(f"  {arm}@{model}: macro-F1 {rep.macro_f1:.3f}  n={len(gold)}  "
                  f"unparsed {unparsed}  refusals {refusals}", flush=True)
        if not info.get("settled"):
            ledger.settle(info["reservation"], total, note=f"batch {info['id']}")
            info["settled"], info["cost"] = True, total
            STATE.write_text(json.dumps(state, indent=1), encoding="utf-8")
    (OUT / "results.json").write_text(json.dumps(results), encoding="utf-8")
    write_json(ROOT / "results" / "a3_v2_claude_models.json",
               {"arms": [{k: v for k, v in r.items() if k != "predictions"} for r in results],
                "cost_by_model": {m: state[m].get("cost") for m in MODELS}},
               script=__file__, inputs=[DATA / "test.jsonl"])


if __name__ == "__main__":
    main()
