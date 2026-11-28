"""Cost and seconds per claim: the engine v. every B3 language-model arm.

    python scripts/cost_latency_per_claim.py [--repeats 10]

Answers examiner finding C3 and the owner's addendum item 1b. No model is
called; everything is offline.

* **LLM arms.** The stored B3 answers on the 300-claim test set
  (``runs/b3/<label>/rows.jsonl``, copied read-only from the lead's checkout;
  run 0; the 22 default-effort model x method cells and the 5 direct-method
  effort cells) are scored on the frozen keys (v1, superseded) and on the
  medical waiting-period keys (v2_wait, current; ``data/benchmarks/b3/keys_v2.json``)
  by ``scripts/rescore_b3_medical.py``'s rules (agreement within Rs 1;
  catastrophic as in ``run_b3``). Cost per claim is the arm's summed per-row
  cost over 300, which is the run cost in ``reports/B3_results.md`` over 300.
  Those costs are Message Batches prices (50% of the standard per-token price,
  ``bima.llm.anthropic_direct.BATCH_DISCOUNT``) computed from the returned
  token counts and the price table in code. **Seconds per claim for the LLM
  arms are not recorded**: every B3 request went through the asynchronous
  Batches API and the rows store no timing. Tokens per claim are given instead.
* **Engine.** ``adjudicate`` timed on the same 300 claims on this machine,
  ``--repeats`` passes after one warm-up pass, with ``time.perf_counter``:
  (a) the engine alone on parsed inputs, (b) parsing the policy specification
  and claim JSON, the engine and the consistency gate together. The engine's
  agreement with each key set is recomputed too (frozen ambulance semantics,
  as the keys were made), so the "100%" is shown, not assumed: it is agreement
  with its own reference.

Output: ``results/cost_latency_per_claim.json``. ``--v3`` scores on the
version-3 keys too (``data/benchmarks/b3/keys_v3.json``: the wording order,
owner decision of 28 Nov 2026; readings v1, v2_wait, v3) and writes
``results/cost_latency_per_claim_v3.json``; the engine's v1 and v2_wait
agreement is computed in the cap-first order they were made in, v3 in the
wording order. Synthetic claims throughout.
"""
from __future__ import annotations

import argparse
import gc
import importlib.util
import json
import platform
import statistics
import sys
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import CAP_FIRST, WORDING, adjudicate, stage_order  # noqa: E402
from bima.engine.disease_synonyms import matching  # noqa: E402
from bima.eval.gate import gate  # noqa: E402
from bima.eval.stats import mcnemar_correctness, wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402

TEST = ROOT / "data" / "benchmarks" / "b3" / "test.json"
KEYS = ROOT / "data" / "benchmarks" / "b3" / "keys_v2.json"
#: ``--v3``: the version-3 keys (wording order, owner 28 Nov 2026), beside v1 and v2_wait.
KEYS_V3 = ROOT / "data" / "benchmarks" / "b3" / "keys_v3.json"
OUT_V3 = ROOT / "results" / "cost_latency_per_claim_v3.json"
#: reading -> (stage order, waiting-period match medical)
ENGINE_READINGS = {"v1": (CAP_FIRST, False), "v2_wait": (CAP_FIRST, True), "v3": (WORDING, True)}
RUNS = ROOT / "runs" / "b3"
OUT = ROOT / "results" / "cost_latency_per_claim.json"
REVIEW_RUNS = ROOT / "runs" / "b3_review"
LABELS = ("main", "others", "others_sonnet46", "reserve_fable52", "m2_low", "m3_high", "m3_medium",
          # examiner review (scripts/run_b3_review.py, reports/review/RP_design_amendment.md)
          "review_fable52_llm_cot")


def rows_path(lab: str) -> Path:
    """``runs/b3/<label>``, or ``runs/b3_review/<label>`` for the review arms."""
    return (REVIEW_RUNS if lab.startswith("review_") else RUNS) / lab / "rows.jsonl"
READINGS = ("v1", "v2_wait")
TOL = Decimal("1.00")
#: ECB euro reference rates via the Frankfurter API, fetched 28 Nov 2026:
#: https://api.frankfurter.dev/v1/2026-11-12?from=USD&to=INR -> 94.04
#: (12 Nov 2026, the day the last B3 batches settled; 11 Nov: 93.69).
INR_PER_USD = 94.04
RATE_SOURCE = ("ECB euro reference rates via api.frankfurter.dev, USD to INR on 2026-11-12 "
               "(fetched 2026-11-28; 2026-11-11 was 93.69)")


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _score(row: dict, truth: Decimal) -> tuple[bool, float | None, bool]:
    pred = None if row["pred"] is None else Decimal(str(row["pred"]))
    err = None if pred is None else abs(pred - truth)
    exact = pred is not None and err <= TOL
    cat = pred is None or (truth > 0 and err / truth > Decimal("0.10")) or (truth == 0 and err > TOL)
    return exact, None if err is None else float(err), bool(cat)


def arm(rows: list[dict], keys: dict[str, dict], reading: str) -> dict:
    """One arm on one key set: agreement, gap to the engine, errors, cost, tokens."""
    scored = [_score(r, Decimal(keys[r["claim_id"]][reading])) for r in rows]
    n = len(rows)
    k = sum(s[0] for s in scored)
    errs = [s[1] for s in scored if s[1] is not None]
    iv = wilson(k, n)
    cost = sum(r["cost"] for r in rows)
    return {"n": n, "exact": k, "rate": round(k / n, 4), "ci": [round(iv.lo, 4), round(iv.hi, 4)],
            "gap_to_engine_points": round(100 * (1 - k / n), 1),
            "catastrophic": sum(s[2] for s in scored),
            "unparsed": sum(r["pred"] is None for r in rows),
            "mae_rupees": round(sum(errs) / len(errs), 2) if errs else None,
            "cost_usd": round(cost, 4), "cost_per_claim_usd": round(cost / n, 6),
            "input_tokens_per_claim": round(sum(r["in"] for r in rows) / n, 1),
            "output_tokens_per_claim": round(sum(r["out"] for r in rows) / n, 1),
            "thinking_tokens_per_claim": round(sum(r["thinking"] for r in rows) / n, 1),
            "correct": {r["claim_id"]: s[0] for r, s in zip(rows, scored, strict=True)}}


def pal_effect(pal: dict, direct: dict) -> dict:
    return {"points": round(100 * (pal["rate"] - direct["rate"]), 1),
            "cost_multiple": round(pal["cost_per_claim_usd"] / direct["cost_per_claim_usd"], 2)}


def timing_summary(repeats: list[list[float]]) -> dict:
    """``repeats[r][i]`` = seconds for claim i in pass r."""
    means = [sum(p) / len(p) for p in repeats]
    per_claim = [statistics.median(r[i] for r in repeats) for i in range(len(repeats[0]))]
    q = sorted(per_claim)
    return {"repeats": len(repeats), "claims": len(per_claim),
            "mean_seconds_per_claim_median_of_repeats": statistics.median(means),
            "mean_seconds_per_claim_min_of_repeats": min(means),
            "mean_seconds_per_claim_max_of_repeats": max(means),
            "per_claim_median_seconds": statistics.median(per_claim),
            "per_claim_p95_seconds": q[min(len(q) - 1, int(round(0.95 * (len(q) - 1))))],
            "per_claim_max_seconds": q[-1],
            "total_seconds_for_300_median_of_repeats": statistics.median(sum(p) for p in repeats)}


def time_engine(cases: list[dict], repeats: int) -> dict:
    parsed = [(PolicySpec.model_validate(c["spec"]), ClaimInput.model_validate(c["claim"]))
              for c in cases]

    def engine_only() -> list[float]:
        out = []
        for spec, claim in parsed:
            t0 = time.perf_counter()
            adjudicate(spec, claim)
            out.append(time.perf_counter() - t0)
        return out

    def end_to_end() -> list[float]:
        out = []
        for c in cases:
            t0 = time.perf_counter()
            spec = PolicySpec.model_validate(c["spec"])
            claim = ClaimInput.model_validate(c["claim"])
            res = adjudicate(spec, claim)
            gate(spec, claim, res.payable_amount)
            out.append(time.perf_counter() - t0)
        return out

    res = {}
    for name, fn in (("engine_only", engine_only), ("parse_engine_and_gate", end_to_end)):
        fn()                                   # warm-up pass, not counted
        passes = []
        for _ in range(repeats):
            gc.collect()
            passes.append(fn())
        res[name] = timing_summary(passes)
    return res


def engine_agreement(cases: list[dict], keys: dict[str, dict],
                     readings: tuple[str, ...] = ("v1", "v2_wait")) -> dict:
    rk = _module("b3_rekey_medical")
    out = {}
    for reading in readings:
        order, wait = ENGINE_READINGS[reading]
        agree = 0
        for c in cases:
            spec = rk.frozen(PolicySpec.model_validate(c["spec"]))
            claim = ClaimInput.model_validate(c["claim"])
            with stage_order(order), matching(waiting_period=wait, sub_limit=False):
                got = adjudicate(spec, claim).payable_amount
            agree += abs(got - Decimal(keys[c["claim_id"]][reading])) <= TOL
        out[reading] = {"n": len(cases), "exact": agree, "rate": round(agree / len(cases), 4),
                        "semantics": "frozen ambulance (pre-L8(b)), as the keys were made"}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=10)
    ap.add_argument("--v3", action="store_true",
                    help="score on keys_v3 (v1, v2_wait, v3) and write results/"
                         "cost_latency_per_claim_v3.json")
    a = ap.parse_args()
    global KEYS, OUT, READINGS
    if a.v3:
        KEYS, OUT, READINGS = KEYS_V3, OUT_V3, ("v1", "v2_wait", "v3")

    cases = json.loads(TEST.read_text(encoding="utf-8"))
    keys = json.loads(KEYS.read_text(encoding="utf-8"))["keys"]["test"]
    ids = {c["claim_id"] for c in cases}
    cells: dict[str, list[dict]] = {}
    for lab in LABELS:
        for line in rows_path(lab).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["run"] == 0 and r["claim_id"] in ids:
                cells.setdefault(f"{r['model']}|{r['method']}|{r['effort']}", []).append(r)
    assert all(len(v) == 300 for v in cells.values()), {k: len(v) for k, v in cells.items()}

    arms = {}
    for key, rows in sorted(cells.items()):
        arms[key] = {rd: arm(rows, keys, rd) for rd in READINGS}
    pal = {}
    for key in arms:
        model, method, effort = key.split("|")
        if method != "pal" or effort != "default":
            continue
        d = f"{model}|llm_direct|default"
        pal[model] = {}
        for rd in READINGS:
            p, q = arms[key][rd], arms[d][rd]
            order = sorted(p["correct"])
            mc = mcnemar_correctness([p["correct"][i] for i in order], [q["correct"][i] for i in order])
            pal[model][rd] = {**pal_effect(p, q), "pal_rate": p["rate"], "direct_rate": q["rate"],
                              "pal_right_direct_wrong": mc.b, "direct_right_pal_wrong": mc.c,
                              "mcnemar_p_unadjusted": round(mc.p_value, 6)}
    for v in arms.values():
        for rd in READINGS:
            v[rd].pop("correct")

    eng_agree = engine_agreement(cases, keys, READINGS)
    timing = time_engine(cases, a.repeats)
    out = {
        "synthetic": True,
        "question": "Review C3 and addendum 1b: cost and seconds per claim, engine v. each LLM arm",
        "set": {"file": "data/benchmarks/b3/test.json", "claims": len(cases)},
        "readings": ({"v1": "frozen keys (literal keyword; superseded 28 Nov 2026)",
                      "v2_wait": "medical waiting-period keys (current)"} if not a.v3 else
                     {"v1": "frozen keys (literal keyword, cap first; superseded 28 Nov 2026)",
                      "v2_wait": "medical waiting-period keys, cap first (superseded 28 Nov 2026)",
                      "v3": "wording order (deductible, co-pay, then the sum-insured cap) with the "
                            "medical waiting-period match (current)"}),
        "engine": {
            "agreement_with_its_own_reference": eng_agree,
            "note": "The keys are the engine's own output, so this agreement is true by "
                    "construction; it is a check on the stored keys, not evidence of correctness.",
            "timing": timing,
            "timing_machine": {"cpu": "12th Gen Intel(R) Core(TM) i9-12900K (24 logical)",
                               "platform": platform.platform(), "python": platform.python_version(),
                               "load": "shared machine; other agents' jobs may run at the same time",
                               "clock": "time.perf_counter, one process, one thread"},
            "cost_per_claim_usd": 0.0,
            "cost_note": "local CPU only; no API call",
        },
        "llm": {
            "arms": arms,
            "pal_effect_per_model": pal,
            "seconds_per_claim": "not recorded (Message Batches API, asynchronous; rows store no timing)",
            "cost_basis": "Message Batches price, 50% of the standard per-token price, from token "
                          "counts and the price table in bima.llm.anthropic_direct; a standard "
                          "(interactive) request would cost twice this",
            "runs": {lab: str(rows_path(lab).relative_to(ROOT)).replace("\\", "/") for lab in LABELS},
        },
        "inr": {"inr_per_usd": INR_PER_USD, "source": RATE_SOURCE},
    }
    inputs = [TEST, KEYS, *(rows_path(lab) for lab in LABELS)]
    write_json(OUT, out, script=__file__, inputs=inputs)
    t = timing["engine_only"]["mean_seconds_per_claim_median_of_repeats"]
    e = timing["parse_engine_and_gate"]["mean_seconds_per_claim_median_of_repeats"]
    print(f"engine agreement {eng_agree}; engine {t * 1e3:.3f} ms/claim; with parse+gate {e * 1e3:.3f} ms")
    for k, v in arms.items():
        print(f"{k:42} " + "  ".join(
            f"{rd} {v[rd]['rate']:.3f} cat {v[rd]['catastrophic']:>3} mae {v[rd]['mae_rupees']}"
            for rd in READINGS) + f"  ${v['v1']['cost_per_claim_usd']:.4f}/claim")
    for m, v in pal.items():
        print(m, v)


if __name__ == "__main__":
    main()
