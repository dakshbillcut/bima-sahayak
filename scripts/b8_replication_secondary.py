"""B8 item 5, pre-registered secondary: the exchangeability excess without the
sequences that contain a duplicated award excerpt, on SmolLM3-3B-Base.

Pre-registered in reports/B8_exchangeability_replication_design.md (unlike
R3's post-hoc version). Sequences are rebuilt from the pre-dedup award file,
which is byte-identical to the file R3 read; as a check, the same rule is
applied to the Qwen2.5-3B run and must reproduce R3's published p = 0.025.

    BIMA_DATA_ROOT=<data checkout> python scripts/b8_replication_secondary.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

_load = importlib.util.spec_from_file_location
_spec = _load("rx", ROOT / "scripts" / "run_exchangeability.py")
rx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rx)
_spec2 = _load("r3d", ROOT / "scripts" / "r3_duplicate_sensitivity.py")
r3d = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(r3d)

PRE_DEDUP = rx.AWARDS.parent / "awards.with_duplicates.jsonl"
RUNS = {
    "Qwen/Qwen2.5-3B (check)": "results/exchangeability__Qwen-Qwen2-5-3B.json",
    "HuggingFaceTB/SmolLM3-3B-Base": "results/exchangeability__HuggingFaceTB-SmolLM3-3B-Base.json",
}


def main() -> None:
    rx.AWARDS = PRE_DEDUP
    seqs = rx.load_sequences(60, 12, 600, np.random.default_rng(rx.SEED))
    out = {"pre_registered": True, "award_file": str(PRE_DEDUP)}
    for model, path in RUNS.items():
        per = json.loads((ROOT / path).read_text(encoding="utf-8"))["per_sequence"]
        assert all(s["source_doc"] == r["source_doc"] and s["start"] == r["start"]
                   for s, r in zip(seqs, per, strict=True)), f"sequences differ from the {model} run"
        groups = {"all_usable": [], "without_duplicate": [], "with_duplicate": []}
        for s, r in zip(seqs, per, strict=True):
            if r["control_is_identity"] or not np.isfinite(r["z_excess"]):
                continue
            groups["all_usable"].append(r["z_excess"])
            dup = bool(r3d.duplicate_pairs(s["excerpts"]))
            groups["with_duplicate" if dup else "without_duplicate"].append(r["z_excess"])
        res = {}
        for key, vals in groups.items():
            t = stats.ttest_1samp(vals, 0.0) if len(vals) > 2 else None
            res[key] = {"n": len(vals), "mean_excess": round(float(np.mean(vals)), 4) if vals else None,
                        "t": round(float(t.statistic), 3) if t else None,
                        "p": round(float(t.pvalue), 4) if t else None}
        out[model] = res
        print(model, json.dumps(res))
    write_json(ROOT / "results" / "b8_replication_secondary.json", out, script=__file__,
               seed=rx.SEED, inputs=[PRE_DEDUP] + [ROOT / p for p in RUNS.values()])


if __name__ == "__main__":
    main()
