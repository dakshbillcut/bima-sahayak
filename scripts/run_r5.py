"""R5: the Claude prompt-paraphrase study and Claude guided completion at n = 200.

Both runners are the published ones, unchanged except that every LLM call
goes through the spend ledger under task ``R5`` (cap $14): the ledgered client
is installed before either runner is imported, so a call that would cross the
cap is refused before it is sent. Design: ``reports/R5_design.md`` (committed
before running).

    python scripts/run_r5.py paraphrase     # ~2,400 calls, est. $10.3
    python scripts/run_r5.py guided         # ~400 calls,  est. $1.1
    python scripts/run_r5.py pal            # 600 calls,   est. $2.6 (after the interruption)
    python scripts/run_r5.py control        # 150 calls,   est. ~$0.5 (post-hoc)
"""
from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import bima.models.llm as llm  # noqa: E402
from bima.llm.ledgered import ledgered_client  # noqa: E402

JOBS = {
    # v1-v4 only: v0 (the original prompt) ran on Claude at n = 150 in Phase 5.
    "paraphrase": ("run_a1_scaled.py",
                   ["--claims", "150", "--repeats", "1", "--variants", "4",
                    "--variant-offset", "1", "--providers", "anthropic",
                    "--workers", "8", "--budget", "12.5", "--yes"]),
    # Gemini ran at n = 200 in Phase 4; Claude's null rested on n = 115.
    "guided": ("run_contamination.py",
               ["--guided", "200", "--providers", "anthropic", "--budget", "1.5"]),
    # PAL only: the 01:43 interruption killed "paraphrase" after direct, CoT
    # and structured had run (their rates survive in the console log only).
    "pal": ("run_a1_scaled.py",
            ["--claims", "150", "--repeats", "1", "--variants", "4",
             "--variant-offset", "1", "--methods", "pal", "--providers", "anthropic",
             "--workers", "8", "--budget", "3.0", "--yes"]),
    # PAL v4 again: the "pal" job's --budget 3.0 (an estimate at $0.0043/call;
    # PAL cost ~$0.006) is cumulative across variants and stopped 81 of v4's
    # 150 calls before they were sent.
    "pal_v4": ("run_a1_scaled.py",
               ["--claims", "150", "--repeats", "1", "--variants", "1",
                "--variant-offset", "4", "--methods", "pal", "--providers", "anthropic",
                "--workers", "8", "--budget", "1.2", "--yes"]),
    # Inspection only (10 claims each), to read raw outputs that the
    # interrupted paraphrase run did not keep: does "direct" v1 reason before
    # answering, and why did structured v4 fail to parse 41%?
    "inspect_direct": ("run_a1_scaled.py",
                       ["--claims", "10", "--repeats", "1", "--variants", "1",
                        "--variant-offset", "1", "--methods", "llm_direct",
                        "--providers", "anthropic", "--budget", "0.1", "--yes"]),
    "inspect_structured": ("run_a1_scaled.py",
                           ["--claims", "10", "--repeats", "1", "--variants", "1",
                            "--variant-offset", "4", "--methods", "llm_structured",
                            "--providers", "anthropic", "--budget", "0.1", "--yes"]),
    # Post-hoc drift control (design amendment, reports/R5_design.md §3):
    # v0 "direct" again, because v1-v4 direct scored 51-60% against 2.0% for
    # v0 in Phase 5.
    "control": ("run_a1_scaled.py",
                ["--claims", "150", "--repeats", "1", "--variants", "1",
                 "--methods", "llm_direct", "--providers", "anthropic",
                 "--workers", "8", "--budget", "1.0", "--yes"]),
}


def main() -> None:
    job = sys.argv[1] if len(sys.argv) > 1 else ""
    if job not in JOBS:
        sys.exit(f"usage: run_r5.py {{{'|'.join(JOBS)}}}")
    script, argv = JOBS[job]
    os.environ["BIMA_LEDGER_PURPOSE"] = f"R5 {job}"
    llm.LlmClient = ledgered_client("R5", track="B")
    sys.argv = [script, *argv]
    runpy.run_path(str(ROOT / "scripts" / script), run_name="__main__")


if __name__ == "__main__":
    main()
