"""A2 (examiner review): draw the seeded sample of health Ombudsman awards.

    python scripts/a2_draw_award_sample.py            # writes the ID list
    python scripts/a2_draw_award_sample.py --extend   # S3, only if the design's rule triggers

Design: ``reports/review/A2_design.md`` (committed before this script was run).
This script reads only ``award_id``, ``line`` and ``full_text`` (for the
stratum regex), and writes award IDs and stratum names. It prints no award
text, amounts or outcomes, so the draw can be committed before any sampled
award is read.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402

SEED = 20261128
CORPUS = [ROOT / "data/processed/awards.jsonl", ROOT / "data/processed/awards_recent.jsonl"]
OUT = ROOT / "results/a2_award_sample.json"

#: Stratum D: awards whose text mentions a deduction the engine computes.
DEDUCTION_RE = re.compile(
    r"room\s*-?\s*rent|proportionat|co-?\s*pay|sub-?\s*limit|capping|customary"
    r"|non-?\s*payable|deduct",
    re.IGNORECASE,
)
N_S1, N_S2, N_S3 = 30, 20, 30


def frame() -> tuple[list[str], set[str]]:
    ids, ded = [], set()
    for path in CORPUS:
        with path.open(encoding="utf-8") as fh:
            for raw in fh:
                r = json.loads(raw)
                if r["line"] != "health":
                    continue
                ids.append(r["award_id"])
                if DEDUCTION_RE.search(r.get("full_text") or ""):
                    ded.add(r["award_id"])
    if len(ids) != len(set(ids)):
        raise SystemExit("duplicate award_id in the health frame")
    return sorted(ids), ded


def draw(extend: bool = False) -> dict:
    ids, ded = frame()
    s1 = random.Random(SEED).sample(ids, N_S1)
    d_rest = sorted(ded - set(s1))
    s2 = random.Random(SEED + 1).sample(d_rest, N_S2)
    out = {"seed": SEED, "frame_health": len(ids), "frame_deduction_mention": len(ded),
           "deduction_regex": DEDUCTION_RE.pattern,
           "S1_corpus_srs": s1, "S2_deduction_srs": s2}
    if extend:
        d_rest3 = sorted(ded - set(s1) - set(s2))
        out["S3_deduction_extension"] = random.Random(SEED + 2).sample(d_rest3, N_S3)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--extend", action="store_true")
    a = ap.parse_args()
    out = draw(a.extend)
    write_json(OUT, out, script=__file__, seed=SEED, inputs=CORPUS)
    print(f"health frame {out['frame_health']}, deduction-mention frame "
          f"{out['frame_deduction_mention']}; wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
