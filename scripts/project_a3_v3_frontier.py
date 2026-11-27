"""B2 L10: project the cost of the Sonnet 5.5 / Opus 5.5 test runs from the dev pilot.

Rule fixed in reports/B2_design.md, amendment 2: per model, one test run costs
(test prompt characters x pilot input tokens per character, at the batch
input price) + (794 x pilot mean output tokens per call, per arm, at the batch
output price), times 1.25. Runs R = the largest of 3, 2, 1 with
R x (P_Sonnet + P_Opus) <= cap - pilot spend. Reads only the pilot rows (dev)
and the test prompts' lengths; no test answer is read.

    python scripts/project_a3_v3_frontier.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from bima.llm import anthropic_direct as ad  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from run_a3_v3_prompted import SYSTEM, build_shots, pilot_sample, prompts  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "a3_entailment_v3"
PILOT = ROOT / "runs" / "a3_v3_frontier_pilot" / "rows.jsonl"
MODELS = ("claude-sonnet-5-5", "claude-opus-5-5")
CAP, SAFETY, PILOT_N = 40.0, 1.25, 30


def chars_by_arm(rows, shots) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for arm, r, p in prompts(rows, shots):
        out.setdefault(arm, {})[r["example_id"]] = len(p) + len(SYSTEM)
    return out


def choose_runs(per_run: dict[str, float], left: float) -> int:
    for r in (3, 2, 1):
        if r * sum(per_run.values()) <= left:
            return r
    return 0


def main() -> None:
    load = lambda name: [json.loads(x) for x in (DATA / name).open(encoding="utf-8")]  # noqa: E731
    train, dev, test = load("train.jsonl"), load("dev.jsonl"), load("test.jsonl")
    shots = build_shots(train, 3)
    dev_chars = chars_by_arm(pilot_sample(dev, PILOT_N), shots)
    test_chars = chars_by_arm(test, shots)
    rows = [json.loads(x) for x in PILOT.read_text(encoding="utf-8").splitlines()]
    pilot_cost = sum(r["cost"] for r in rows)
    out = {"pilot": {"split": "dev", "examples": PILOT_N, "rows": len(rows),
                     "cost_usd": round(pilot_cost, 4)}, "models": {}}
    per_run = {}
    for m in MODELS:
        pin, pout = (x * ad.BATCH_DISCOUNT for x in ad.PRICES[m])
        arms = {}
        total = 0.0
        for arm in ("zero_shot", "3_shot"):
            rs = [r for r in rows if r["model"] == m and r["arm"] == arm]
            tpc = sum(r["in"] for r in rs) / sum(dev_chars[arm][r["example_id"]] for r in rs)
            out_mean = sum(r["out"] for r in rs) / len(rs)
            tin = tpc * sum(test_chars[arm].values())
            tout = out_mean * len(test_chars[arm])
            cost = (tin * pin + tout * pout) / 1e6
            total += cost
            arms[arm] = {"pilot_calls": len(rs), "tokens_per_char": round(tpc, 4),
                         "pilot_mean_out": round(out_mean, 1),
                         "unparsed": sum(r["pred"] is None for r in rs),
                         "projected_in_tokens": round(tin), "projected_out_tokens": round(tout),
                         "projected_usd": round(cost, 3)}
        per_run[m] = total * SAFETY
        out["models"][m] = {"arms": arms, "per_run_usd": round(total, 3),
                            "per_run_with_safety_usd": round(per_run[m], 3),
                            "pilot_mean_cost_per_call": round(
                                sum(r["cost"] for r in rows if r["model"] == m)
                                / sum(1 for r in rows if r["model"] == m), 6)}
    left = CAP - pilot_cost
    runs = choose_runs(per_run, left)
    out["decision"] = {"cap_usd": CAP, "left_after_pilot_usd": round(left, 4), "safety": SAFETY,
                       "runs_per_model": runs,
                       "projected_total_usd": round(runs * sum(per_run.values()), 3),
                       "rule": "largest R in {3,2,1} with R x (P_Sonnet + P_Opus) <= cap - pilot spend"}
    write_json(ROOT / "results" / "a3_v3_frontier_projection.json", out, script=__file__,
               inputs=[PILOT, DATA / "test.jsonl", DATA / "dev.jsonl"])
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
