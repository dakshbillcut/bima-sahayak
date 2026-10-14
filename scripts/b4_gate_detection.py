"""B4 reported as detection, not repair (owner's decision, 14 Oct 2026).

When a checker flags a draft, ``run_b4_scaled.py`` replaces it with the
engine's answer, which is also the answer key, so "+38/+42 points" is an
oracle-repair upper bound. The result that stands without the engine is how
well each checker *flags*: the share of wrong drafts it flags (detection) and
the share of right drafts it flags (false flags). A draft is right when it is
within ₹1 of the engine, as in B4.

    BIMA_DATA_ROOT=<checkout with runs/> python scripts/b4_gate_detection.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402
from bima.scorecard.awards import wilson  # noqa: E402

RUNS = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "runs" / "b4_scaled" / "results.json"
TOL = 1.0


def rate(k: int, n: int) -> dict:
    lo, hi = wilson(k, n) if n else (None, None)
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None,
            "ci95": [round(lo, 4), round(hi, 4)] if n else None}


def main() -> None:
    data = json.loads(RUNS.read_text(encoding="utf-8"))
    arms = {}
    for arm, rows in data["checks"].items():
        wrong = [r for r in rows if r["draft"] is None or abs(r["draft"] - r["truth"]) > TOL]
        right = [r for r in rows if r not in wrong]
        arms[arm] = {"detection": rate(sum(r["flagged"] for r in wrong), len(wrong)),
                     "false_flags": rate(sum(r["flagged"] for r in right), len(right)),
                     "n_claims": len(rows)}
        d, f = arms[arm]["detection"], arms[arm]["false_flags"]
        print(f"{arm:<36} detects {d['k']:>3}/{d['n']:<3} {d['rate']}  {d['ci95']}   "
              f"false flags {f['k']:>3}/{f['n']:<3} {f['rate']}  {f['ci95']}")
    write_json(ROOT / "results" / "b4_gate_detection.json",
               {"source": "runs/b4_scaled/results.json", "tolerance_inr": TOL,
                "framing": "detection is the result; the +38/+42 'gate effect' is an oracle-repair "
                           "upper bound (flagged drafts replaced by the engine's answer, the key)",
                "arms": arms}, script=__file__, inputs=[RUNS])


if __name__ == "__main__":
    main()
