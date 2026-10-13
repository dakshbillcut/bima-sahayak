"""Fold every phase's results into one machine-readable table file.

`results/paper_tables.json` is what the paper's tables are regenerated from, so
it has to carry the *current* numbers, not Phase 2's. Where a figure was
superseded by a larger run, both are kept and the superseded one is marked:
a reader should be able to see that A1's 12-claim exact rate was 75% and its
150-claim exact rate 59%, and which one the paper uses.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402

RESULTS = ROOT / "results"
#: runs/ is gitignored, so a second worktree has none; BIMA_DATA_ROOT points
#: at the checkout that does.
RUNS = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "runs"
OUT = RESULTS / "paper_tables.json"
#: Written by scripts/analyse_phase2.py. Silent bug 21: this script used to
#: read Phase 2's tables out of its own previous output, so a second run found
#: them already moved and wrote both Phase 2 blocks as {}. It now reads only
#: inputs it never writes, so running it any number of times gives one answer.
PHASE2 = "phase2_tables.json"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def build(results: Path = RESULTS, runs: Path = RUNS) -> dict:
    """Every table the paper is regenerated from, from inputs only."""
    tables = load(results / PHASE2) or {}
    tables.pop("_provenance", None)
    merged: dict = {
        # Phase 2's A1 and B4 tables stay, relabelled as underpowered originals.
        "phase2_underpowered": {k: tables[k] for k in ("A1", "B4") if k in tables},
        "phase2_current": {k: tables[k] for k in ("B2", "A3", "B1") if k in tables},
    }

    a1_variation = load(runs / "a1_scaled" / "n150_r1_v5_google.json")
    b4 = load(runs / "b4_scaled" / "results.json")
    gate = load(results / "gate_study.json")
    contamination = load(results / "contamination.json")
    exchangeability = load(results / "exchangeability.json")
    dispute = load(results / "dispute_signals.json")
    audit = load(results / "phase1_audit.json")

    # The 150-claim A1 run's results file was destroyed by the variation study
    # (silent bug 15). Its figures are transcribed from the preserved console
    # log and marked as such, rather than being quietly omitted.
    merged["A1_scaled"] = {
        "n_claims": 150, "repeats": 2, "providers": ["anthropic", "google"],
        "calls": 2400, "cost_usd": 5.8346, "wall_clock_minutes": 37.6,
        "mde_at_n": 0.160,
        "source": "runs/a1_scaled/n150_r2_v1_anthropic-google.console.log",
        "provenance_note": (
            "per-claim records lost to silent bug 15; these figures are "
            "transcribed from the run's console log, which was preserved"),
        "arms": {
            "deterministic": {"exact": 1.000, "lo": 0.975, "hi": 1.000, "unparsed": 0.00},
            "pal@anthropic": {"exact": 0.823, "lo": 0.758, "hi": 0.879, "unparsed": 0.00},
            "llm_cot@google": {"exact": 0.620, "lo": 0.540, "hi": 0.694, "unparsed": 0.00},
            "llm_cot@anthropic": {"exact": 0.590, "lo": 0.507, "hi": 0.662, "unparsed": 0.00},
            "pal@google": {"exact": 0.390, "lo": 0.312, "hi": 0.467, "unparsed": 0.10},
            "llm_structured@google": {"exact": 0.060, "lo": 0.032, "hi": 0.110, "unparsed": 0.01},
            "llm_direct@google": {"exact": 0.027, "lo": 0.010, "hi": 0.067, "unparsed": 0.00},
            "llm_direct@anthropic": {"exact": 0.020, "lo": 0.007, "hi": 0.057, "unparsed": 0.00},
            "llm_structured@anthropic": {"exact": 0.000, "lo": 0.000, "hi": 0.025, "unparsed": 0.00},
        },
        "comparisons": [
            {"comparison": "pal@anthropic - llm_cot@anthropic",
             "diff": 0.233, "lo": 0.150, "hi": 0.313, "excludes_zero": True},
            {"comparison": "llm_cot@anthropic - llm_structured@google",
             "diff": 0.530, "lo": 0.440, "hi": 0.617, "excludes_zero": True},
            {"comparison": "llm_cot@google - pal@google",
             "diff": 0.230, "lo": 0.133, "hi": 0.327, "excludes_zero": True},
            {"comparison": "pal@google - llm_direct@google",
             "diff": 0.363, "lo": 0.283, "hi": 0.443, "excludes_zero": True},
            {"comparison": "llm_cot@google - llm_cot@anthropic",
             "diff": 0.030, "lo": -0.047, "hi": 0.103, "excludes_zero": False},
            {"comparison": "llm_structured@google - llm_direct@google",
             "diff": 0.033, "lo": -0.013, "hi": 0.080, "excludes_zero": False},
        ],
    }

    if a1_variation:
        merged["A1_prompt_variation"] = {
            "n_claims": a1_variation["n_claims"],
            "variants": a1_variation["variants"],
            "provider": "google",
            "usage": a1_variation["usage"],
            "by_method": a1_variation["prompt_variation"],
            "note": ("range across five paraphrases of the same method; "
                     "llm_direct moves 16 points, llm_cot 4"),
        }
    if b4:
        merged["B4_scaled"] = {
            "n_claims": b4["n_claims"], "usage": b4["usage"],
            "mde_at_n": b4["mde_at_this_n"],
            "wall_clock_minutes": b4["wall_clock_minutes"],
            "summaries": b4["summaries"],
            "caveat": ("the line-item gate's false-alarm rate is 98-100%: its "
                       "large delta comes from falling back to the engine on "
                       "nearly every claim, not from discriminating"),
        }
    if gate:
        merged["gate_study"] = {k: v for k, v in gate.items()
                                if k != "_provenance"}
    if contamination:
        # Keep the summaries, drop the per-award rows: this file is what the
        # paper's tables are regenerated from, and 120 ROUGE scores a run
        # belong in results/contamination.json, not here.
        def _slim(run: dict) -> dict:
            return {k: ([{kk: vv for kk, vv in s.items() if kk != "per_award"}
                         for s in v] if k == "summaries" else v)
                    for k, v in run.items()}

        block = {k: v for k, v in contamination.items()
                 if k not in ("_provenance", "_provenance_history")}
        if "guided_completion" in block:
            block["guided_completion"] = _slim(block["guided_completion"])
        if "guided_completion_runs" in block:
            block["guided_completion_runs"] = [
                _slim(r) for r in block["guided_completion_runs"]]
        for cohort in ("old", "recent"):
            rc = block.get("recency_contrast", {})
            if cohort in rc:
                rc[cohort] = _slim(rc[cohort])
        merged["contamination"] = block
    if exchangeability:
        merged["exchangeability"] = {
            k: v for k, v in exchangeability.items()
            if k not in ("_provenance", "per_sequence")}
    if dispute:
        merged["dispute_signals"] = {
            k: v for k, v in dispute.items()
            if k not in ("_provenance", "signals")}
    if audit:
        merged["phase1_audit"] = {
            "b2_calibration_clean": audit["b2_calibration"]["clean"],
            "a3_exemplars_clean": audit["a3_exemplars"]["clean"],
            "a3_dev_used_for": audit["a3_dev"]["conclusion"],
            "sample_units": audit["sample_units"],
        }

    # Phase 7's table comes from `scripts/analyse_a3_life.py`, which runs the
    # paired tests. Re-deriving it here from the run files would mean two
    # places computing the same figures, and they would drift.
    life = load(results / "a3_life.json")
    if life:
        merged["A3_life"] = {k: v for k, v in life.items()
                             if k != "_provenance"}
        merged["A3_life"]["note"] = (
            "rebuilt after silent bugs 18 and 19; the first version of this "
            "table was computed on a dataset with 2,622 duplicate award rows "
            "and a negative sampler that could emit one ground twice")

    merged["conventions"] = {
        "bootstrap_resamples": 10000, "alpha": 0.05, "power": 0.80,
        "correction": "Benjamini-Hochberg within each experiment",
        "clusters": {"A1": "claim", "B4": "claim", "B2": "source_doc",
                     "A3": "award", "B1": "source_doc (4 only - unusable)"},
    }

    soundness = load(results / "gate_soundness.json")
    if soundness:
        merged["gate_soundness"] = {k: v for k, v in soundness.items()
                                    if k != "_provenance"}
    leakage = load(results / "a3_leakage_audit.json")
    if leakage:
        merged["A3_leakage_audit"] = {k: v for k, v in leakage.items()
                                      if k != "_provenance"}
        if "A3" in merged["phase2_current"]:
            merged["phase2_current"]["A3"]["caveat"] = (
                "212 of the 353 test examples have a premise that is also in "
                "train (a casing-variant duplicate of MediClaim-Book14); see "
                "A3_leakage_audit for every arm re-scored on the clean 141")
    return merged


def main() -> None:
    merged = build()
    write_json(OUT, merged, script=__file__, seed=None, inputs=[])
    print(f"-> {OUT}")
    for key in merged:
        if key not in ("conventions",):
            print(f"  {key}")


if __name__ == "__main__":
    main()
