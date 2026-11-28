"""E1 (examiner review): what the 610 "other" awards in the de-duplicated corpus are.

    python scripts/review_award_lines.py

Counts the ``line`` field of the two de-duplicated award files
(``data/processed/awards.jsonl``, ``awards_recent.jsonl``). ``results/award_dedup.json``
reports health, life and "other" (any line that is not health or life); this
splits "other". Output: ``results/review_award_lines.json``. No network, no model.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402

FILES = [ROOT / "data" / "processed" / n for n in ("awards.jsonl", "awards_recent.jsonl")]
OUT = ROOT / "results" / "review_award_lines.json"


def main() -> None:
    per_file, total = {}, Counter()
    for f in FILES:
        c = Counter(json.loads(x).get("line") or "missing"
                    for x in f.read_text(encoding="utf-8").splitlines() if x.strip())
        per_file[f.name] = dict(sorted(c.items()))
        total.update(c)
    other = {k: v for k, v in total.items() if k not in ("health", "life")}
    dedup = json.loads((ROOT / "results" / "award_dedup.json").read_text(encoding="utf-8"))
    want = sum(dedup[n]["after"]["by_line"].get("other", 0) for n in per_file)
    if sum(other.values()) != want:
        sys.exit(f"other lines sum to {sum(other.values())}, award_dedup.json says {want}; stop")
    out = {"per_file": per_file, "total": dict(sorted(total.items())),
           "distinct_awards": sum(total.values()),
           "other_split": dict(sorted(other.items())), "other_total": sum(other.values()),
           "reproduces": "results/award_dedup.json after.by_line (health, life, other)"}
    write_json(OUT, out, script=__file__, inputs=[*FILES, ROOT / "results" / "award_dedup.json"])
    print(json.dumps({k: v for k, v in out.items() if k != "per_file"}, indent=1))


if __name__ == "__main__":
    main()
