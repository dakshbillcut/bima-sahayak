"""Fable 5.2 chain-of-thought and structured JSON on the frozen B3 test set (examiner review).

    python scripts/run_b3_review.py --method llm_cot --dry-run
    python scripts/run_b3_review.py --method llm_cot
    python scripts/run_b3_review.py --method llm_structured --measured-from review_fable52_llm_cot

Design: ``reports/review/RP_design_amendment.md`` and the 28 Nov amendment in
``reports/B3_design.md``, both committed before the first call. Same requests
as every other B3 arm: ``scripts/run_b3.py``'s system prompt, variant 0,
default effort, no temperature (the 5-generation models refuse it), the
model's default output ceiling, one run, Message Batches at half price. Two
things differ from ``run_b3.py``, and both keep the arm comparable:

* **The sheet the models saw.** Since 28 Nov the default policy sheet states
  the medical match; every B3 arm of 11-12 Nov saw the keyword sheet. This
  runner renders ``prompt_for(..., sheet="keyword_b3")``, which reproduces all
  1,200 B3 test prompts of git 3b15a9f byte for byte
  (``tests/test_describe_b3.py``).
* **The key check.** ``run_b3.load`` stops when today's engine moves a frozen
  key, and today's engine moves 39 test keys (36 by the ambulance rule, L8(b);
  8 by the medical match; 5 by both). As the B3 design's 27 and 28 Nov amendments say, the keys
  stay frozen: this runner checks that the frozen-key semantics of
  ``scripts/b3_rekey_medical.py`` (ambulance as before L8(b), keyword match)
  reproduce all 300 frozen keys, and stops otherwise. Scores on v2_wait and
  v2_both come from ``scripts/b3_review_grid.py``.

Charged to ledger task ``R_review`` ($25) on the shared ledger, with the lead's
stop at $20: an arm starts only if ``spent + its upper estimate <= $20``.
Synthetic claims only.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import time
import urllib.error
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402

MODEL = "claude-fable-5-2"
TASK = "R_review"
STOP_USD = Decimal("20.00")
SHEET = "keyword_b3"
TEST = ROOT / "data" / "benchmarks" / "b3" / "test.json"
LOCK = ROOT / "results" / "b3_sets.json"
OUT_RUNS = ROOT / "runs" / "b3_review"
PRICES = (8.0, 40.0)          # claude-fable-5-2, $ per million tokens (anthropic_direct.PRICES)
BATCH = 0.5


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _tokens(label: str, model: str) -> dict[str, tuple[int, int]]:
    d = json.loads((ROOT / "results" / f"b3_{label}.json").read_text(encoding="utf-8"))
    return {c["method"]: (c["strata"]["all"]["tokens_in"], c["strata"]["all"]["tokens_out"])
            for c in d["cells"] if c["model"] == model and c["effort"] == "default"}


def estimate_arm(tokens_in: int, tokens_out: int, *, ratios: tuple[float, ...],
                 prices: tuple[float, float] = PRICES) -> tuple[float, ...]:
    """USD for one arm: Opus 5.5's input (same tokenizer) and its output times
    each Fable/Opus output ratio, at the batch price."""
    pin, pout = prices
    return tuple((tokens_in * pin + tokens_out * r * pout) / 1e6 * BATCH for r in ratios)


def fable_ratios() -> tuple[float, float]:
    """Fable 5.2 / Opus 5.5 output tokens on the same 300 prompts: direct, PAL."""
    opus, fable = _tokens("main", "claude-opus-5-5"), _tokens("reserve_fable52", MODEL)
    return tuple(fable[m][1] / opus[m][1] for m in ("llm_direct", "pal"))


def arm_estimate(method: str, ratios: tuple[float, ...] | None = None) -> tuple[float, ...]:
    tin, tout = _tokens("main", "claude-opus-5-5")[method]
    return estimate_arm(tin, tout, ratios=ratios or fable_ratios())


def may_start(*, spent: Decimal, upper: float, stop: Decimal = STOP_USD) -> bool:
    return spent + Decimal(str(round(upper, 4))) <= stop


def unreproduced(cases: list[dict]) -> list[str]:
    """Claims whose frozen key the frozen-key semantics do not reproduce."""
    rk = _module("b3_rekey_medical")
    bad = []
    for c in cases:
        spec = PolicySpec.model_validate(c["spec"])
        claim = ClaimInput.model_validate(c["claim"])
        if rk.payable(rk.frozen(spec), claim, wait=False, sub=False) != Decimal(c["payable"]):
            bad.append(c["claim_id"])
    return bad


def load_test() -> list[dict]:
    digest = hashlib.sha256(TEST.read_bytes()).hexdigest()
    locked = json.loads(LOCK.read_text(encoding="utf-8"))["sets"]["test"]["sha256"]
    if digest != locked:
        sys.exit(f"test.json sha256 {digest} differs from the lock {locked}; stop")
    cases = json.loads(TEST.read_text(encoding="utf-8"))
    bad = unreproduced(cases)
    if bad:
        sys.exit(f"frozen-key semantics fail to reproduce {len(bad)} keys ({bad[:5]}); stop")
    return [{**c, "_spec": PolicySpec.model_validate(c["spec"]),
             "_claim": ClaimInput.model_validate(c["claim"]), "_truth": Decimal(c["payable"])}
            for c in cases]


def requests(method: str, cases: list[dict]) -> list[tuple[str, dict]]:
    from bima.llm import anthropic_direct as ad
    from bima.models.deduction_a1 import SYSTEM, prompt_for
    rb3 = _module("run_b3")
    return [(f"{method}--r0--{c['claim_id']}",
             ad.params_for(MODEL, prompt_for(method, c["_spec"], c["_claim"], 0, sheet=SHEET),
                           SYSTEM, rb3.mt_for(MODEL, method), None)) for c in cases]


def _iso(ts: str | None) -> datetime | None:
    return None if not ts else datetime.fromisoformat(ts.replace("Z", "+00:00"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", required=True, choices=["llm_cot", "llm_structured"])
    ap.add_argument("--measured-from", default=None,
                    help="label of a finished review arm: its Fable/Opus output ratio sets "
                         "this arm's estimate (the amendment's rule for the second arm)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    import bima.api.settings  # noqa: F401  (loads .env: the API key and the shared ledger path)
    from bima.llm import anthropic_direct as ad
    from bima.llm.budget import shared_ledger
    from bima.models.llm import LlmResponse

    rb3 = _module("run_b3")
    label = f"review_fable52_{a.method}"
    cases = load_test()
    reqs = requests(a.method, cases)
    lo, hi = arm_estimate(a.method)
    rule = "pre-registered upper (Fable/Opus output ratio on PAL)"
    if a.measured_from:
        prev = json.loads((ROOT / "results" / f"b3_{a.measured_from}.json").read_text(encoding="utf-8"))
        r = prev["fable_over_opus_output_ratio"]
        hi = arm_estimate(a.method, (r,))[0]
        rule = f"measured ratio {r:.4f} from {a.measured_from}"
    ledger = shared_ledger()
    spent = ledger.summary().tasks[TASK].committed if TASK in ledger.summary().tasks else Decimal(0)
    print(f"test: 300 cases, frozen keys reproduced; {len(reqs)} requests, sheet {SHEET}; "
          f"estimate ${lo:.2f}-${hi:.2f} ({rule}); {TASK} committed ${spent}; stop ${STOP_USD}")
    if not may_start(spent=spent, upper=hi):
        sys.exit(f"not started: ${spent} + ${hi:.2f} > ${STOP_USD} (the amendment's stop rule)")
    if a.dry_run:
        return
    out = OUT_RUNS / label
    out.mkdir(parents=True, exist_ok=True)
    state_path = out / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    if "id" not in state:
        rid = ledger.reserve(TASK, round(hi, 4), model=MODEL, track="lead",
                             purpose=f"B3 review {label}: {len(reqs)} batch requests")
        try:
            batch_id = ad.submit_batch(reqs)
        except urllib.error.HTTPError as e:    # refused before any work: nothing was billed
            ledger.cancel(rid, note=f"batch submit refused: HTTP {e.code}")
            sys.exit(f"batch submit refused, reservation cancelled: HTTP {e.code} "
                     f"{e.read().decode(errors='replace')[:500]}")
        state = {"id": batch_id, "reservation": rid, "requests": len(reqs),
                 "estimate_usd": [round(lo, 4), round(hi, 4)], "estimate_rule": rule}
        state_path.write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"submitted {state['id']}", flush=True)
    while (st := ad.batch_status(state["id"]))["processing_status"] != "ended":
        print(f"  {st['processing_status']} {st.get('request_counts')}", flush=True)
        time.sleep(60)
    by_id = {c["claim_id"]: c for c in cases}
    rows, total = [], 0.0
    for line in ad.batch_results(state["id"]):
        method, run, claim_id = line["custom_id"].split("--", 2)
        res = line["result"]
        resp = (ad.to_response(MODEL, res["message"], batch=True) if res["type"] == "succeeded"
                else LlmResponse(text="", model=MODEL,
                                 error=f"batch {res['type']}: {json.dumps(res.get('error'))[:200]}"))
        total += resp.cost_usd
        rows.append(rb3.score(MODEL, None, method, int(run[1:]), by_id[claim_id], resp))
    rows.sort(key=lambda r: r["claim_id"])
    (out / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows),
                                    encoding="utf-8", newline="\n")
    if not state.get("settled"):
        ledger.settle(state["reservation"], total, note=f"batch {state['id']}")
    t0, t1 = _iso(st.get("created_at")), _iso(st.get("ended_at"))
    state.update(settled=True, cost_usd=round(total, 4), created_at=st.get("created_at"),
                 ended_at=st.get("ended_at"), request_counts=st.get("request_counts"))
    state_path.write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8", newline="\n")
    opus_out = _tokens("main", "claude-opus-5-5")[a.method][1]
    wall = (t1 - t0).total_seconds() if t0 and t1 else None
    write_json(ROOT / "results" / f"b3_{label}.json", {
        "design": ["reports/review/RP_design_amendment.md", "reports/B3_design.md"],
        "set": "test", "methods": [a.method], "models": [MODEL], "runs": 1,
        "effort": "default", "sheet": SHEET, "ledger_task": TASK,
        "batch_id": state["id"], "calls": len(rows),
        "api_errors": sum(r["error"] is not None for r in rows),
        "cost_usd": round(total, 4), "cost_per_claim_usd": round(total / len(rows), 5),
        "estimate_usd": state["estimate_usd"], "estimate_rule": state["estimate_rule"],
        "batch_wall_seconds": wall,
        "batch_wall_seconds_per_claim": None if wall is None else round(wall / len(rows), 2),
        "latency_note": "Message Batches report no per-request latency; the wall time is the "
                        "batch's turnaround (created to ended), not seconds of model time per claim",
        "fable_over_opus_output_ratio": round(sum(r["out"] for r in rows) / opus_out, 4),
        "truth": "frozen keys (v1); v2_wait / v2_both in results/b3_review_grid.json",
        "synthetic": True, **rb3.summarise(rows)},
        script=__file__, inputs=[TEST, out / "rows.jsonl"])
    s = rb3.summarise(rows)["cells"][0]["strata"]["all"]
    print(f"{label}: {s['exact']}/{s['n_rows']} exact (v1), ${total:.2f}, wall {wall}s")


if __name__ == "__main__":
    main()
