"""R4: re-check the 56 CIS documents the first classifier marked "uncertain".

The first pass (``scripts/fetch_and_classify_cis.py``) counted a handful of
keywords and left 56 of 251 CIS undecided. This re-reads each of them with the
content classifier built for V1 step 1 (``bima.parsing.wording_spec.classify``:
health indemnity, life, motor, personal accident, travel, fixed benefit), and
runs the ones that are health indemnity through the same deterministic
extractor, so any new PolicySpec meets the V1 step 1 standard (every value
with its page and quote, unrepresentable terms left absent with a reason).

No API calls. Reports how many changed and to what.

    python scripts/recheck_uncertain_cis.py
        -> results/r4_uncertain_cis.json
        -> data/policy_specs/cis_recheck/*.json
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.parsing.wording_spec import build_spec, read_pdf  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

RAW = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "raw" / "cis"
MANIFEST = ROOT / "data" / "manifests" / "cis_classified.csv"
OUT_SPECS = ROOT / "data" / "policy_specs" / "cis_recheck"


def main() -> None:
    by_url = {}
    for line in (RAW / "_download_log.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            e = json.loads(line)
            by_url[e["url"]] = Path(e["path"].replace("\\", "/")).name
    with MANIFEST.open(encoding="utf-8") as fh:
        uncertain = [r for r in csv.DictReader(fh) if r["verdict"] == "uncertain"]

    OUT_SPECS.mkdir(parents=True, exist_ok=True)
    basket = [b.claim for b in generate_corpus(20, seed=11, version=1)]
    ledger, seen = [], {}
    for row in uncertain:
        name = by_url.get(row["url"])
        entry = {"insurer": row["insurer"], "filename": row["filename"], "url": row["url"],
                 "first_pass": {"health_hits": row["health_hits"],
                                "non_health_hits": row["non_health_hits"]}}
        path = RAW / name if name else None
        if path is None or not path.exists():
            entry.update(verdict="missing", reason="file not on disk")
            ledger.append(entry)
            continue
        doc = read_pdf(path)
        if doc.doc_id in seen:
            entry.update(verdict="duplicate", reason=f"same bytes as {seen[doc.doc_id]}")
            ledger.append(entry)
            continue
        seen[doc.doc_id] = row["filename"]
        result = build_spec(doc, insurer=row["insurer"], product_name=path.stem,
                            source_kind="cis")
        entry.update(verdict=result.line, evidence=result.line_evidence)
        if result.spec is not None:
            ok = all(0 <= adjudicate(result.spec, c).payable_amount <= c.gross_amount
                     for c in basket)
            out = OUT_SPECS / f"{row['insurer']}__{result.spec.doc_id}.json"
            out.write_text(result.spec.model_dump_json(indent=1), encoding="utf-8")
            entry.update(spec=str(out.relative_to(ROOT)).replace("\\", "/"),
                         executable=ok, fields_found=sorted(result.fields_found),
                         notes=result.notes)
        ledger.append(entry)

    counts = Counter(e["verdict"] for e in ledger)
    summary = {"uncertain_in_first_pass": len(uncertain), "now": dict(counts),
               "new_health_specs": sum(1 for e in ledger if e.get("spec")),
               "executable": sum(1 for e in ledger if e.get("executable"))}
    write_json(ROOT / "results" / "r4_uncertain_cis.json",
               {"summary": summary, "documents": ledger}, script=__file__, inputs=[MANIFEST])
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
