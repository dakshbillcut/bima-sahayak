"""LLM seconds per call on settlement, from stored run records only (examiner C3).

    python scripts/llm_latency_stored_runs.py

No model is called (the Anthropic account is out of credit; owner, 28 Nov). The
owner's instruction: use timings already stored in run records if any exist;
otherwise report engine latency only and say LLM latency was not measured.

* **B3 rows** (``runs/b3/<label>/rows.jsonl`` and ``runs/b3_review/<label>/rows.jsonl``,
  the 300-claim test runs behind Table 7.1): scanned for any timing field. Every B3
  request went through the Message Batches API, which reports no per-request time.
* **B3 review batch** (``results/b3_review_fable52_llm_cot.json``): the batch's
  turnaround (created to ended), which is queueing plus model time for the whole
  batch, not seconds per claim.
* **22 Oct pilot** (``results/pilot_claude_models.json``, ``scripts/pilot_claude_models.py``):
  the only per-call timings on the settlement task. Standard (non-batch) API, 3
  throwaway claims (seed 777001, not the B3 test set), 6 requests in parallel, each
  call timed on its own with ``time.perf_counter``. Models: Haiku 4.5, Haiku 5.5,
  Sonnet 5.5, Opus 5.5 and Fable 5.1 (Fable 5.2 was not in the pilot). Summarised
  per model and method (median and range over n = 3); ``b4_draft`` (a verification
  draft, not a settlement answer) is listed but left out of the per-model total.

Output: ``results/llm_latency_stored_runs.json``. Synthetic claims throughout.
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

PILOT = ROOT / "results" / "pilot_claude_models.json"
REVIEW_BATCH = ROOT / "results" / "b3_review_fable52_llm_cot.json"
RUN_DIRS = (ROOT / "runs" / "b3", ROOT / "runs" / "b3_review")
OUT = ROOT / "results" / "llm_latency_stored_runs.json"
TIMING = re.compile(r"(latenc|elapsed|duration|second|_ms$|wall|time_s)", re.I)
NOT_SETTLEMENT = {"b4_draft"}


def timing_fields(row: dict) -> list[str]:
    """Names of numeric fields in ``row`` that hold a time."""
    return sorted(k for k, v in row.items()
                  if TIMING.search(k) and isinstance(v, (int, float)) and not isinstance(v, bool))


def scan_rows(path: Path) -> dict:
    n = with_t = 0
    fields: set[str] = set()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            n += 1
            f = timing_fields(json.loads(line))
            if f:
                with_t += 1
                fields.update(f)
    return {"rows": n, "rows_with_timing": with_t, "timing_fields": sorted(fields)}


def _stats(xs: list[float]) -> dict:
    return {"n": len(xs), "median": round(statistics.median(xs), 2),
            "min": min(xs), "max": max(xs)}


def summarise(rows: list[dict]) -> dict:
    """{model: {method: stats, "all_settlement_methods": stats}} over ``seconds``."""
    by: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if isinstance(r.get("seconds"), (int, float)):
            by[r["model"]][r["method"]].append(float(r["seconds"]))
    out = {}
    for model, methods in by.items():
        out[model] = {m: _stats(xs) for m, xs in sorted(methods.items())}
        settle = [x for m, xs in methods.items() if m not in NOT_SETTLEMENT for x in xs]
        if settle:
            out[model]["all_settlement_methods"] = _stats(settle)
    return out


def main() -> None:
    from bima.runprov import write_json

    b3 = {}
    inputs = []
    for d in RUN_DIRS:
        for p in sorted(d.glob("*/rows.jsonl")) if d.exists() else []:
            b3[str(p.relative_to(ROOT)).replace("\\", "/")] = scan_rows(p)
            inputs.append(p)
    batch = json.loads(REVIEW_BATCH.read_text(encoding="utf-8"))
    pilot = json.loads(PILOT.read_text(encoding="utf-8"))
    per = summarise(pilot["rows"])
    settle_all = [float(r["seconds"]) for r in pilot["rows"]
                  if r["method"] not in NOT_SETTLEMENT and isinstance(r.get("seconds"), (int, float))]
    payload = {
        "question": "LLM seconds per claim on settlement, from stored run records (no new call)",
        "b3_rows": {"files": b3,
                    "any_timing": any(v["rows_with_timing"] for v in b3.values()),
                    "note": "B3 test runs went through the Message Batches API; no row stores a time"},
        "b3_review_batch_turnaround": {
            "run": "Fable 5.2 chain-of-thought, 300 test claims, 28 Nov 2026",
            "batch_wall_seconds": batch.get("batch_wall_seconds"),
            "batch_wall_seconds_per_claim": batch.get("batch_wall_seconds_per_claim"),
            "note": batch.get("latency_note")},
        "pilot_22_oct": {
            "source": "results/pilot_claude_models.json (scripts/pilot_claude_models.py, "
                      f"git {pilot['_provenance']['git']['commit']}, "
                      f"{pilot['_provenance']['utc']})",
            "design": "standard API, 3 throwaway claims (seed 777001, not the B3 test set), "
                      "6 requests in parallel, each call timed with time.perf_counter; "
                      "Fable 5.1, not 5.2",
            "per_model": per,
            "all_models_settlement_methods": _stats(settle_all)},
        "conclusion": ("LLM latency was not measured on the B3 runs. The only per-call "
                       "timings on the settlement task are the 22 Oct pilot's (n = 3 per "
                       "model and method, standard API, older claims and prompts)."),
    }
    write_json(OUT, payload, script=__file__, inputs=[PILOT, REVIEW_BATCH, *inputs])
    print(f"B3 rows with any timing: {payload['b3_rows']['any_timing']} "
          f"({len(b3)} files)")
    for model, d in per.items():
        a = d.get("all_settlement_methods")
        print(f"  {model:20s} median {a['median']:5.2f} s, range {a['min']}-{a['max']} "
              f"(n {a['n']})")
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
