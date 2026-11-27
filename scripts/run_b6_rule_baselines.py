"""B6 item 4: the four rule detectors, per clause, on the 300 human-labelled clauses.

    python scripts/run_b6_rule_baselines.py      # CPU, seconds; no API

Each of the 300 texts is judged with its source document (the ``clause_id`` in
``tools/term_review/gold_sample.json``), whose clauses come from
``data/processed/clauses/health_clauses.jsonl`` (D1 needs the document's definitions and term
counts). Adaptations and the flag mapping: ``bima.models.term_baselines`` (pre-registered in
reports/B6_dicey_terms.md §2.4). Writes ``results/b6_rule_baselines.json``; scored by
``scripts/score_b6_on_gold.py``.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.models.term_baselines import (  # noqa: E402
    MAPPING,
    d1_clause,
    d2_clause,
    d3_clause,
    d4_clause,
    doc_terms,
)
from bima.runprov import write_json  # noqa: E402

SAMPLE = ROOT / "tools" / "term_review" / "gold_sample.json"
TEXTS = ROOT / "data" / "benchmarks" / "b6" / "gold_texts.json"
CLAUSES = ROOT / "data" / "processed" / "clauses" / "health_clauses.jsonl"
STANDARD = ROOT / "data" / "reference" / "irdai_standard_exclusions.csv"
OUT = ROOT / "results" / "b6_rule_baselines.json"


def main() -> None:
    items = json.loads(SAMPLE.read_text(encoding="utf-8"))["items"]
    texts = {r["text_id"]: r["text"] for r in json.loads(TEXTS.read_text(encoding="utf-8"))}
    want = {x["clause_id"].split(":")[0] for x in items}
    by_doc: dict[str, list[str]] = defaultdict(list)
    with CLAUSES.open(encoding="utf-8") as fh:
        for line in fh:
            c = json.loads(line)
            d = c["clause_id"].split(":")[0]
            if d in want:
                by_doc[d].append(c["text"])
    with STANDARD.open(encoding="utf-8", newline="") as fh:
        titles = {r["code"]: r["title"] for r in csv.DictReader(fh)}
    terms = {d: doc_terms(v) for d, v in by_doc.items()}
    preds = {}
    for x in items:
        t, d = texts[x["text_id"]], x["clause_id"].split(":")[0]
        preds[x["text_id"]] = {"D1": d1_clause(t, terms[d]), "D2": d2_clause(t), "D3": d3_clause(t),
                               "D4": d4_clause(t, titles)}
    hits = {k: sum(p[k] for p in preds.values()) for k in MAPPING}
    write_json(OUT, {"mapping": MAPPING, "documents": len(by_doc),
                     "document_clauses": sum(len(v) for v in by_doc.values()),
                     "hits_on_300": hits, "predictions": preds},
               script=__file__, inputs=[SAMPLE, TEXTS, CLAUSES, STANDARD])
    print(json.dumps({"documents": len(by_doc), "hits_on_300": hits}))


if __name__ == "__main__":
    main()
