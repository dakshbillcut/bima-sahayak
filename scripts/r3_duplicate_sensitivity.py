"""R3 post-hoc sensitivity: does the 3B excess survive dropping sequences
that contain a duplicated award excerpt?

Chosen after seeing R3's result (reports/R3_exchangeability_3B.md), so it is
labelled post-hoc. Rebuilds the exact sequences (same seed) and re-tests the
canonical-minus-control excess without the sequences holding a duplicate.

    BIMA_DATA_ROOT=<checkout with data/processed> python scripts/r3_duplicate_sensitivity.py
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

_spec = importlib.util.spec_from_file_location("rx", ROOT / "scripts" / "run_exchangeability.py")
rx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rx)


def duplicate_pairs(excerpts: list[str]) -> list[tuple[int, int]]:
    norm = [" ".join(e.split())[:300] for e in excerpts]
    return [(i, j) for i in range(len(norm)) for j in range(i + 1, len(norm))
            if norm[i] == norm[j]]


def main() -> None:
    seqs = rx.load_sequences(60, 12, 600, np.random.default_rng(rx.SEED))
    out = {"post_hoc": True}
    for model, path in (("Qwen/Qwen2.5-0.5B", "results/exchangeability.json"),
                        ("Qwen/Qwen2.5-3B", "results/exchangeability__Qwen-Qwen2-5-3B.json")):
        per = json.loads((ROOT / path).read_text(encoding="utf-8"))["per_sequence"]
        assert all(s["source_doc"] == r["source_doc"] and s["start"] == r["start"]
                   for s, r in zip(seqs, per, strict=True)), "sequences differ from the run"
        groups = {"with_duplicate": [], "without_duplicate": []}
        for s, r in zip(seqs, per, strict=True):
            if r["control_is_identity"]:
                continue
            key = "with_duplicate" if duplicate_pairs(s["excerpts"]) else "without_duplicate"
            groups[key].append(r["z_excess"])
        res = {}
        for key, vals in groups.items():
            t = stats.ttest_1samp(vals, 0.0) if len(vals) > 2 else None
            res[key] = {"n": len(vals), "mean_excess": round(float(np.mean(vals)), 4),
                        "t": round(float(t.statistic), 3) if t else None,
                        "p": round(float(t.pvalue), 4) if t else None}
        out[model] = res
        print(model, res)
    out["sequences_with_duplicates"] = sum(bool(duplicate_pairs(s["excerpts"])) for s in seqs)
    out["adjacent_duplicates"] = sum(any(j - i == 1 for i, j in duplicate_pairs(s["excerpts"]))
                                     for s in seqs)
    write_json(ROOT / "results" / "r3_duplicate_sensitivity.json", out, script=__file__,
               seed=rx.SEED)


if __name__ == "__main__":
    main()
