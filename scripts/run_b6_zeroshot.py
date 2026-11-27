"""B6 item 4: the LLM zero-shot baseline on the human test set (reports/B6_dicey_terms.md §2.4).

    python scripts/run_b6_zeroshot.py --estimate     # cost estimate only, no call
    python scripts/run_b6_zeroshot.py                # submit (one batch), wait, write rows

Claude Sonnet 5.5, effort low, Message Batches API, max_tokens 1,200, the pre-label system prompt
and prompt unchanged (``bima.models.term_prelabel``: zero-shot, no examples), one request per
test clause (198), one run, no retries; a failed or unparseable response counts as "no flags".
Charged to ``B6_termrisk`` through the ledger. The estimate is conservative: prompt characters
/ 3 (the ledger's rule; the pre-registration said / 4, which is less strict) at the batch input
price plus every request using all 1,200 output tokens at the batch output price. If it exceeds
what is left on the cap, the script stops without calling.

Rows: ``results/b6_zeroshot_sonnet55.jsonl`` (kept, so a re-run never pays again); batch state in
``runs/b6/zeroshot/state.json``. Scored by ``scripts/score_b6_on_gold.py``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.llm import anthropic_direct as ad  # noqa: E402
from bima.llm.budget import Ledger  # noqa: E402
from bima.models.llm import LlmResponse  # noqa: E402
from bima.models.term_prelabel import SYSTEM, build_prompt, parse_labels  # noqa: E402

MODEL, EFFORT, MAX_TOKENS, TASK = "claude-sonnet-5-5", "low", 1200, "B6_termrisk"
SAMPLE = ROOT / "tools" / "term_review" / "gold_sample.json"
TEXTS = ROOT / "data" / "benchmarks" / "b6" / "gold_texts.json"
OUT = ROOT / "results" / "b6_zeroshot_sonnet55.jsonl"
STATE = ROOT / "runs" / "b6" / "zeroshot" / "state.json"


def todo() -> list[dict]:
    items = json.loads(SAMPLE.read_text(encoding="utf-8"))["items"]
    texts = {r["text_id"]: r["text"] for r in json.loads(TEXTS.read_text(encoding="utf-8"))}
    return [{"text_id": x["text_id"], "text": texts[x["text_id"]]} for x in items if x["split"] == "test"]


def estimate(rows: list[dict]) -> dict:
    pin, pout = ad.PRICES[MODEL]
    chars = sum(len(SYSTEM) + len(build_prompt(r["text"])) for r in rows)
    est = (chars / 3 * pin + len(rows) * MAX_TOKENS * pout) / 1e6 * ad.BATCH_DISCOUNT
    est4 = (chars / 4 * pin + len(rows) * MAX_TOKENS * pout) / 1e6 * ad.BATCH_DISCOUNT
    return {"requests": len(rows), "prompt_chars": chars, "estimate_usd": round(est, 4),
            "estimate_usd_chars_over_4": round(est4, 4), "max_tokens": MAX_TOKENS,
            "prices_per_million": [pin, pout], "batch_discount": ad.BATCH_DISCOUNT}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--estimate", action="store_true")
    a = ap.parse_args()
    rows = todo()
    est = estimate(rows)
    ledger = Ledger()
    left = float(ledger.summary().tasks[TASK].remaining)
    print(json.dumps({**est, "cap_left_usd": left}, indent=1))
    if a.estimate:
        return
    if OUT.exists():
        print(f"{OUT} exists; nothing to do (a re-run never pays again)")
        return
    STATE.parent.mkdir(parents=True, exist_ok=True)
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    if "id" not in state:
        if est["estimate_usd"] > left:
            raise SystemExit(f"estimate ${est['estimate_usd']} exceeds ${left} left on {TASK}: stopped")
        rid = ledger.reserve(TASK, est["estimate_usd"], model=MODEL, track="lead",
                             purpose=f"B6 item 4 zero-shot baseline, {len(rows)} test clauses (batch)")
        reqs = [(r["text_id"], ad.params_for(MODEL, build_prompt(r["text"]), SYSTEM, MAX_TOKENS, EFFORT))
                for r in rows]
        state = {"id": ad.submit_batch(reqs), "reservation": rid, **est}
        STATE.write_text(json.dumps(state), encoding="utf-8")
        print(f"submitted {state['id']}", flush=True)
    while (st := ad.batch_status(state["id"]))["processing_status"] != "ended":
        print(f"  {st.get('request_counts')}", flush=True)
        time.sleep(30)
    text_of = {r["text_id"]: r["text"] for r in rows}
    total, out = 0.0, {}
    for line in ad.batch_results(state["id"]):
        res = line["result"]
        resp = (ad.to_response(MODEL, res["message"], batch=True) if res["type"] == "succeeded"
                else LlmResponse(text="", model=MODEL, error=f"batch {res['type']}"))
        total += resp.cost_usd
        tid = line["custom_id"]
        if tid in text_of:
            lab = parse_labels(resp.text if resp.ok else "", text_of[tid])
            out[tid] = {"text_id": tid, "ok": lab.ok, "flags": lab.flags, "spans": lab.spans,
                        "not_a_clause": lab.not_a_clause, "error": resp.error,
                        "finish_reason": resp.finish_reason, "cost": resp.cost_usd,
                        "in": resp.prompt_tokens, "out": resp.completion_tokens,
                        "raw": (resp.text or "")[:300]}
    with OUT.open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(out.get(r["text_id"], {"text_id": r["text_id"], "ok": False, "flags": [],
                                                       "error": "no result", "cost": 0.0})) + "\n")
    if not state.get("settled"):
        ledger.settle(state["reservation"], total, note=f"batch {state['id']}")
        state.update(settled=True, cost=total)
        STATE.write_text(json.dumps(state), encoding="utf-8")
    print(f"{len(out)} rows, ${total:.4f}, unparsed {sum(not r['ok'] for r in out.values())}")


if __name__ == "__main__":
    main()
