"""A3 health v2: the four prompted arms (zero-shot and 3-shot, Claude and Gemini)
on the re-split test set, every call through the spend ledger.

Charged to the ledger's ``reserve`` with the owner's approval (14 Oct 2026:
"Re-run prompted arms (~$1.30)"). Same runner and settings as Phase 2
(``scripts/run_a3_llm.py --shots 3``); only the split directory differs.

    python scripts/run_a3_v2_prompted.py
    python scripts/run_a3_v2_prompted.py --rerun-claude-3shot   # complete the cut-short arm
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

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "a3_entailment_v2"
APPROVAL = "owner, 14 Oct 2026 chat: 'Re-run prompted arms (~$1.30)' for the A3 health re-split"


def main() -> None:
    os.environ["BIMA_LEDGER_PURPOSE"] = "A3 v2 prompted arms"
    llm.LlmClient = ledgered_client("reserve", track="B", approval=APPROVAL)
    if "--rerun-claude-3shot" in sys.argv:
        # The first run's per-arm cap ($0.40) stopped 3-shot Claude at 165 of 351.
        sys.argv = ["run_a3_llm.py", "--shots", "3", "--only", "3_shot", "--providers",
                    "anthropic", "--budget", "1.2", "--data-dir", str(DATA),
                    "--out-dir", str(ROOT / "runs" / "a3_v2_llm_claude_3shot")]
    else:
        sys.argv = ["run_a3_llm.py", "--shots", "3", "--budget", "1.6",
                    "--data-dir", str(DATA), "--out-dir", str(ROOT / "runs" / "a3_v2_llm")]
    runpy.run_path(str(ROOT / "scripts" / "run_a3_llm.py"), run_name="__main__")


if __name__ == "__main__":
    main()
