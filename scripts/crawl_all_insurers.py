"""Crawl every registered insurer: health, general and life.

Two-stage. Plain HTTP for sites that allow it, a real browser for the four
that do not. Writes one combined manifest.
"""
from __future__ import annotations

import asyncio
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.browser_crawler import crawl, write_manifest  # noqa: E402
from bima.acquisition.insurer_registry import ALL, summary  # noqa: E402

OUT = ROOT / "data" / "manifests" / "insurer_docs_all.csv"
BROWSER_OUT = ROOT / "data" / "manifests" / "insurer_docs_browser.csv"
EXISTING = ROOT / "data" / "manifests" / "insurer_docs_manifest.csv"


async def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None,
                    help="comma-separated insurer keys, for a focused run")
    ap.add_argument("--line", default=None, choices=["health", "life", "general"])
    ap.add_argument("--headless", action="store_true", default=True)
    ap.add_argument("--delay", type=float, default=1.0)
    args = ap.parse_args()

    print(summary())

    targets = ALL
    if args.line:
        targets = [i for i in targets if i.line == args.line]
    if args.only:
        keys = {k.strip() for k in args.only.split(",")}
        targets = [i for i in targets if i.key in keys]

    print(f"\ncrawling {len(targets)} insurers with a browser\n")
    docs, reports = await crawl(targets, headless=args.headless, delay=args.delay)

    write_manifest(docs, BROWSER_OUT)

    print(f"\n{'=' * 70}")
    print(f"  {len(docs)} PDFs from {len({d.insurer for d in docs})} insurers")
    by_line = Counter(d.line for d in docs)
    by_type = Counter(d.doc_type for d in docs)
    print(f"  by line : {dict(by_line)}")
    print(f"  by type : {dict(by_type)}")
    print(f"  health-flagged: {sum(1 for d in docs if d.is_health)}")
    print(f"  distinct UINs : {len({d.uin for d in docs if d.uin})}")

    empty = [r.insurer for r in reports if r.pdfs_found == 0]
    if empty:
        print(f"\n  no documents from: {', '.join(empty)}")

    # Merge with the earlier httpx manifest so downstream sees one file.
    merged: dict[str, dict] = {}
    if EXISTING.exists():
        for row in csv.DictReader(EXISTING.open(encoding="utf-8")):
            row.setdefault("line", "general")
            merged[row["url"]] = row
    for d in docs:
        merged[d.url] = {
            "insurer": d.insurer, "line": d.line, "url": d.url,
            "filename": d.filename, "doc_type": d.doc_type,
            "is_health": int(d.is_health), "uin": d.uin or "",
            "found_on": d.found_on,
        }

    fields = ["insurer", "line", "url", "filename", "doc_type", "is_health",
              "uin", "found_on"]
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in merged.values():
            w.writerow({k: row.get(k, "") for k in fields})
    print(f"\n  merged manifest: {len(merged)} PDFs -> {OUT}")


if __name__ == "__main__":
    asyncio.run(main())
