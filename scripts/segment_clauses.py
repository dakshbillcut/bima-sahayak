"""B6 step 1: segment every parsed health document into clauses.

Input: the 133 documents with status "parsed" in results/v1_step1_parse.json
(70 wordings, 63 CIS). Output: data/processed/clauses/health_clauses.jsonl in
the data checkout (one clause per line: id, doc sha, file, insurer, doc type,
UIN, page, heading, text), and results/b6_clauses.json (counts and hash).

    BIMA_DATA_ROOT=<data checkout> python scripts/segment_clauses.py
"""
from __future__ import annotations

import hashlib
import json
import os
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.parsing.clauses import segment_pdf  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
PDFS = DATA / "data" / "raw" / "health_wordings"
OUT = DATA / "data" / "processed" / "clauses" / "health_clauses.jsonl"


def main() -> None:
    ledger = json.loads((ROOT / "results" / "v1_step1_parse.json").read_text(encoding="utf-8"))
    docs = [d for d in ledger["documents"] if d["status"] == "parsed"]
    rows, per_doc = [], []
    for d in docs:
        doc_id = d["sha256"][:12]
        clauses = segment_pdf(PDFS / d["file"], doc_id=doc_id)
        per_doc.append({"file": d["file"], "insurer": d["insurer"], "doc_type": d["doc_type"],
                        "clauses": len(clauses),
                        "with_heading": sum(c.heading is not None for c in clauses)})
        for c in clauses:
            rows.append({"clause_id": c.clause_id, "doc_sha256": d["sha256"], "file": d["file"],
                         "insurer": d["insurer"], "doc_type": d["doc_type"], "uin": d.get("uin"),
                         "page": c.page, "heading": c.heading, "text": c.text})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    blob = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
    OUT.write_bytes(blob)
    lengths = [len(r["text"]) for r in rows]
    summary = {
        "documents": len(docs), "clauses": len(rows),
        "by_doc_type": dict(Counter(r["doc_type"] for r in rows)),
        "by_insurer": dict(Counter(r["insurer"] for r in rows)),
        "with_heading_share": round(sum(r["heading"] is not None for r in rows) / len(rows), 4),
        "chars": {"median": statistics.median(lengths), "p90": sorted(lengths)[int(.9 * len(lengths))],
                  "max": max(lengths)},
        "distinct_texts": len({r["text"] for r in rows}),
        "output": str(OUT.relative_to(DATA)), "sha256": hashlib.sha256(blob).hexdigest(),
        "per_doc": per_doc,
    }
    write_json(ROOT / "results" / "b6_clauses.json", summary, script=__file__)
    print(json.dumps({k: v for k, v in summary.items() if k != "per_doc"}, indent=1))


if __name__ == "__main__":
    main()
