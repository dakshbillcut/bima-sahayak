"""B6: summarise the 10 clause-classifier runs on silver-dev (no test data touched).

    python scripts/summarise_b6_models.py  ->  results/b6_models_silver_dev.json

Silver-dev labels are where the two pre-labelling model families agreed, so
these are agreement-with-silver scores, not accuracy against people. The
human test set (tools/term_review) is scored by scripts/eval_b6.py once the
two people's labels exist.
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

RUNS = ROOT / "runs" / "b6_model"


def main() -> None:
    out, recs = {}, sorted(RUNS.glob("*.json"))
    for arm in ("InLegalBERT", "ModernBERT-large"):
        rs = [json.loads(p.read_text("utf-8")) for p in recs if p.stem.startswith(arm + "-s")]
        best = [r["best_silver_dev_macro_f1"] for r in rs]
        flags = {}
        for r in rs:
            ep = next(c for c in r["curve"] if c["epoch"] == r["best_epoch"])
            for f, v in ep["per_flag"].items():
                flags.setdefault(f, []).append(v)
        out[arm] = {
            "runs": len(rs), "seeds": [r["seed"] for r in rs],
            "silver_dev_macro_f1_mean": round(st.mean(best), 4),
            "silver_dev_macro_f1_seed_sd": round(st.stdev(best), 4),
            "per_run": best, "best_epochs": [r["best_epoch"] for r in rs],
            "per_flag_mean": {f: round(st.mean(v), 4) for f, v in flags.items()},
            "per_flag_sd": {f: round(st.stdev(v), 4) for f, v in flags.items()},
            "train_minutes_total": round(sum(r["train_seconds"] for r in rs) / 60, 1),
            "peak_gpu_mem_mb_max": max(r["peak_gpu_mem_mb"] for r in rs),
            "device": rs[0]["device"],
            "weights_sha256": {f"s{r['seed']}": r["weights_sha256"] for r in rs},
        }
    out["note"] = ("Silver-dev = clauses where Claude Haiku 5.5 and Gemini 2.5 Flash-Lite agreed; "
                   "'conflicting' has no dev positives and is not scored. Not a human evaluation.")
    write_json(ROOT / "results" / "b6_models_silver_dev.json", out, script=__file__,
               inputs=recs)
    for arm in ("InLegalBERT", "ModernBERT-large"):
        o = out[arm]
        print(arm, o["silver_dev_macro_f1_mean"], "sd", o["silver_dev_macro_f1_seed_sd"],
              o["per_flag_mean"], o["train_minutes_total"], "min", o["peak_gpu_mem_mb_max"], "MB")


if __name__ == "__main__":
    main()
