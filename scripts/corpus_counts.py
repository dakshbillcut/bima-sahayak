"""Award corpus counts for the paper: by line, outcome, year and insurer.

Counts rows and distinct award ids in ``awards.jsonl`` and
``awards_recent.jsonl``, and distinct *texts*, because id-based counts miss
duplicates that came in under a different filename (docs/PAPER_FACTS.md
item 2: a casing-variant copy of one book gave 167 health awards two ids).

    python scripts/corpus_counts.py          -> results/corpus_counts.json

``BIMA_DATA_ROOT`` points at the checkout holding ``data/processed``.
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
FIELDS = {"line": lambda r: r.get("line") if r.get("line") in ("health", "life") else "other",
          "outcome": lambda r: r.get("outcome"),
          "year": lambda r: r.get("award_year"),
          "insurer": lambda r: r.get("insurer_normalised") or "unnormalised"}


def load(name: str) -> list[dict]:
    with (DATA / name).open(encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def distinct(rows: list[dict]) -> list[dict]:
    first: dict[str, dict] = {}
    for r in rows:
        first.setdefault(r["award_id"], r)
    return list(first.values())


def summary(rows: list[dict]) -> dict:
    out = {"n": len(rows),
           "distinct_texts": len({" ".join(r["full_text"].split()) for r in rows}),
           "source_documents": len({r["source_doc"] for r in rows})}
    for name, key in FIELDS.items():
        out[f"by_{name}"] = {str(k): v for k, v in
                             sorted(Counter(key(r) for r in rows).items(),
                                    key=lambda kv: (-kv[1], str(kv[0])))}
    out["by_line_and_outcome"] = {f"{a}|{b}": v for (a, b), v in sorted(
        Counter((FIELDS["line"](r), r.get("outcome")) for r in rows).items(),
        key=lambda kv: (kv[0][0], -kv[1]))}
    return out


def main() -> None:
    old, recent = load("awards.jsonl"), load("awards_recent.jsonl")
    old_d, recent_d = distinct(old), distinct(recent)
    shared = {r["award_id"] for r in old_d} & {r["award_id"] for r in recent_d}
    combined = distinct(old_d + recent_d)
    out = {
        "awards_rows": summary(old),
        "awards_distinct": summary(old_d),
        "recent_rows": summary(recent),
        "recent_distinct": summary(recent_d),
        "combined_distinct": summary(combined),
        "ids_in_both_files": sorted(shared),
    }
    write_json(ROOT / "results" / "corpus_counts.json", out, script=__file__,
               inputs=[DATA / "awards.jsonl", DATA / "awards_recent.jsonl"])
    for name in ("awards_rows", "awards_distinct", "recent_distinct", "combined_distinct"):
        s = out[name]
        print(f"{name:<18} n={s['n']:>6}  texts={s['distinct_texts']:>6}  "
              f"docs={s['source_documents']:>4}  lines={s['by_line']}")


if __name__ == "__main__":
    main()
