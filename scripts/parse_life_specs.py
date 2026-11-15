"""B4 step 7: every held life policy document into a LifeSpec.

Reads the data checkout's ``data/raw/life_wordings/`` (2,525 PDFs), skips
byte-identical duplicates, parses each with ``bima.parsing.life_spec`` and
writes ``data/processed/life_specs.jsonl`` in the data checkout (one LifeSpec
per line, with the file name). The committed summary
``results/life_specs_summary.json`` has fill rates per field, counts by plan
kind and linked/non-linked, and UIN coverage against the census.

    BIMA_DATA_ROOT=<data checkout> python scripts/parse_life_specs.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.parsing.life_spec import build_life_spec  # noqa: E402
from bima.parsing.wording_spec import read_pdf  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
RAW = DATA / "data" / "raw" / "life_wordings"
OUT = DATA / "data" / "processed" / "life_specs.jsonl"
FIELDS = ["individual", "linked", "participating", "plan_kind", "free_look_days",
          "grace_period_days", "surrender_after_years", "revival_years", "policy_loan"]
CHARGES = ["fund_management_pct_pa", "premium_allocation", "policy_administration", "mortality",
           "discontinuance"]


def main() -> None:
    census = {r["uin"] for r in csv.DictReader((ROOT / "data" / "census" / "products.csv").open(encoding="utf-8"))
              if r["line"] == "life"}
    seen, rows, errors = set(), [], Counter()
    pdfs = sorted(RAW.glob("*.pdf"))
    with OUT.open("w", encoding="utf-8") as fh:
        for k, pdf in enumerate(pdfs, 1):
            sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
            if sha in seen:
                errors["duplicate"] += 1
                continue
            seen.add(sha)
            try:
                doc = read_pdf(pdf, max_pages=60)
            except Exception as exc:  # noqa: BLE001 - counted, not swallowed
                errors[type(exc).__name__] += 1
                continue
            if len(doc.full.strip()) < 500:
                errors["no_text"] += 1
                continue
            spec = build_life_spec(doc)
            d = spec.model_dump(mode="json")
            d["file"] = pdf.name
            fh.write(json.dumps(d) + "\n")
            rows.append(spec)
            if k % 250 == 0:
                print(f"{k}/{len(pdfs)}", flush=True)
    n = len(rows)
    fill = {f: sum(not getattr(s, f).is_missing for s in rows) for f in FIELDS}
    linked = [s for s in rows if not s.linked.is_missing and s.linked.value]
    out = {
        "pdfs": len(pdfs), "parsed": n, "skipped": dict(errors),
        "with_uin": sum(bool(s.uin) for s in rows),
        "uin_in_census": sum(bool(s.uin) and s.uin in census for s in rows),
        "riders": sum(s.is_rider for s in rows),
        "fill_rate": {f: round(v / n, 3) for f, v in fill.items()} if n else {},
        "plan_kind": dict(Counter(s.plan_kind.value for s in rows if not s.plan_kind.is_missing)),
        "linked_documents": len(linked),
        "linked_charge_fill_rate": {c: round(sum(not getattr(s.charges, c).is_missing for s in linked)
                                             / len(linked), 3) for c in CHARGES} if linked else {},
        "specs_file": "data/processed/life_specs.jsonl (data checkout)",
    }
    write_json(ROOT / "results" / "life_specs_summary.json", out, script=__file__)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
