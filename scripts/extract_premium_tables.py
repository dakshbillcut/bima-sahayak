"""B5.2: premium tables from insurers' own prospectuses and brochures.

Reads every PDF the polite crawl collected (data checkout ``data/raw/b4_crawl``),
finds the premium tables printed as text (``bima.parsing.premium_tables``) and
writes one row per cell:

    data/premiums/tables.csv       one row per table: table_id, insurer, uin,
                                   product (census name when the UIN is in the
                                   census), file, sha256, source url, retrieved,
                                   page, label (verbatim plan / tier /
                                   deductible / members), tax basis
    data/premiums/cells.csv        table_id, age band, column as printed, sum
                                   insured, deductible, members, premium
                                   (columns are sums insured in most tables; a
                                   top-up's are deductibles at one sum insured;
                                   some are family compositions such as "2A 1C")
    results/b5_premiums.json       counts, census join, checks

Premium tables printed as pictures are not read (counted from
``scripts/survey_premium_tables.py``); they need OCR. No quote engine or
aggregator is used, and nothing is inferred that the page does not print.

    BIMA_DATA_ROOT=<data checkout> python scripts/extract_premium_tables.py
"""
from __future__ import annotations

import csv
import hashlib
import os
import sys
from collections import Counter
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.parsing.premium_tables import monotonic_breaks, tables_on_page, uin_on  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
CRAWL = DATA / "data" / "raw" / "b4_crawl"
CENSUS = ROOT / "data" / "census" / "products.csv"
LOG = ROOT / "data" / "census" / "crawl_log.csv"
#: 27 Nov 2026: the B4 crawl's batches each keep their own log (crawl_log_a/b/c.csv).
LOGS = [LOG, *sorted(LOG.parent.glob("crawl_log_[a-z].csv"))]
OUT_TABLES = ROOT / "data" / "premiums" / "tables.csv"
OUT_CELLS = ROOT / "data" / "premiums" / "cells.csv"
OUT_JSON = ROOT / "results" / "b5_premiums.json"
TABLE_FIELDS = ["table_id", "insurer", "uin", "product", "in_census", "file", "sha256",
                "source_url", "retrieved_utc", "page", "label", "tax_basis", "column_kind",
                "fixed_sum_insured", "ages", "columns"]
CELL_FIELDS = ["table_id", "age_band", "column", "sum_insured", "deductible", "members", "premium"]


def main() -> None:
    with CENSUS.open(encoding="utf-8") as fh:
        census = {r["uin"]: r for r in csv.DictReader(fh) if r["uin"]}
    by_sha = {}
    for log in LOGS:
        with log.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["kind"] == "pdf" and r["sha256"]:
                    by_sha.setdefault(r["sha256"], (r["url"], r["utc"]))
    rows, table_rows, docs, tables, breaks, skipped = [], [], Counter(), [], 0, Counter()
    not_offered = 0
    rejected: list = []
    for pdf in sorted(f for f in CRAWL.rglob("*") if f.is_file()):
        data = pdf.read_bytes()
        if data[:4] != b"%PDF":
            continue
        sha = hashlib.sha256(data).hexdigest()
        insurer = pdf.parent.name
        url, utc = by_sha.get(sha, ("", ""))
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            texts = [p.get_text() for p in doc]
        doc_uin = next((u for u in map(uin_on, texts[:3] + texts[-2:]) if u), None)
        index = 0
        for pno, text in enumerate(texts, 1):
            if "premium" not in text.lower():
                continue
            found = tables_on_page(text, pno, index, rejected=rejected)
            index += len(found)
            uin = uin_on(text) or doc_uin
            for t in found:
                tables.append(t)
                breaks += monotonic_breaks(t)
                skipped.update(t.skipped_rows)
                docs[(insurer, pdf.name)] += 1
                c = census.get(uin or "")
                tid = f"{sha[:12]}-p{pno}-t{t.index}"
                table_rows.append({
                    "table_id": tid, "insurer": insurer, "uin": uin or "",
                    "product": c["product_name"] if c else "", "in_census": bool(c),
                    "file": pdf.name, "sha256": sha, "source_url": url, "retrieved_utc": utc,
                    "page": pno, "label": t.label, "tax_basis": t.tax_basis,
                    "column_kind": t.column_kind, "fixed_sum_insured": t.fixed_sum_insured or "",
                    "ages": len(t.rows), "columns": len(t.columns)})
                for age, premiums in t.rows:
                    for ci, prem in enumerate(premiums):
                        if prem is None:
                            not_offered += 1
                            continue
                        head = t.columns[ci]
                        si = (t.sums_insured[ci] if t.column_kind == "sum_insured"
                              else t.fixed_sum_insured)
                        rows.append({"table_id": tid, "age_band": age, "column": head,
                                     "sum_insured": si if si is not None else "",
                                     "deductible": (int(head.replace(",", ""))
                                                    if t.column_kind == "deductible" else ""),
                                     "members": head if t.column_kind == "members" else "",
                                     "premium": prem, "_uin": uin or "", "_tax": t.tax_basis,
                                     "_kind": t.column_kind})
    OUT_TABLES.parent.mkdir(parents=True, exist_ok=True)
    with OUT_TABLES.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=TABLE_FIELDS)
        w.writeheader()
        w.writerows(table_rows)
    with OUT_CELLS.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CELL_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    uins = {r["uin"] for r in table_rows if r["uin"]}
    out = {
        "source": "insurers' own prospectuses and brochures from the 16 and 27 Nov polite crawls "
                  "(data/census/crawl_log*.csv); no quote engine or aggregator",
        "documents_with_tables": len(docs), "tables": len(tables), "cells": len(rows),
        "by_insurer": dict(Counter(k[0] for k in docs)),
        "uins": sorted(uins), "uins_in_census": sorted(u for u in uins if u in census),
        "census_products_with_premiums": len({census[u]["product_id"] for u in uins if u in census}),
        "cells_without_uin": sum(1 for r in rows if not r["_uin"]),
        "tax_basis_by_cell": dict(Counter(r["_tax"] for r in rows)),
        "column_kind_by_table": dict(Counter(t["column_kind"] for t in table_rows)),
        "checks": {
            "cells_priced_against_the_grain": breaks,
            "against_the_grain_means": "a larger sum insured costing less, or a larger "
                                       "deductible costing more, in the same row",
            "non_age_rows_skipped": dict(skipped),
            "cells_printed_as_not_offered": not_offered,
            "tables_dropped": dict(Counter(why for _, why in rejected)),
        },
        "not_read": "premium tables printed as images (scripts/survey_premium_tables.py b4_crawl "
                    "lists the candidate pages); they need OCR",
    }
    write_json(OUT_JSON, out, script=__file__, inputs=[CENSUS, *LOGS])
    print({k: v for k, v in out.items() if k not in ("uins", "uins_in_census")})


if __name__ == "__main__":
    main()
