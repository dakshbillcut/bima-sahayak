"""Download health policy documents from both acquisition routes.

The two routes are complementary, which is the point of running both:

  Wayback CDX     reaches insurers whose sites are gone or reorganised, and
                  recovers documents for retired products. 66 policy
                  documents across 5 health insurers.
  Browser crawl   reaches insurers the archive never captured. Star Health
                  has **zero** archived PDFs yet yields 328 live, including
                  56 CIS — it is the largest standalone health insurer in
                  India and neither route alone would have found it.

Wayback rows carry a snapshot URL and are fetched from it; browser rows are
live URLs only.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.download import run  # noqa: E402

WAYBACK = ROOT / "data" / "manifests" / "insurer_docs_wayback.csv"
BROWSER = ROOT / "data" / "manifests" / "insurer_docs_browser.csv"
MERGED = ROOT / "data" / "manifests" / "health_policy_docs.csv"
DEST = ROOT / "data" / "raw" / "health_wordings"

FIELDS = ["insurer", "line", "url", "wayback_url", "filename", "doc_type",
          "is_health", "source", "is_pdf"]


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    ap = argparse.ArgumentParser()
    ap.add_argument("--types", default="wording,cis")
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    wanted = {t.strip() for t in args.types.split(",")}
    rows: dict[str, dict] = {}

    if WAYBACK.exists():
        for r in csv.DictReader(WAYBACK.open(encoding="utf-8")):
            if r.get("line") == "health" and r.get("doc_type") in wanted:
                rows[r["url"]] = {
                    "insurer": r["insurer"], "line": "health", "url": r["url"],
                    "wayback_url": r.get("wayback_url", ""),
                    "filename": r.get("filename", ""), "doc_type": r["doc_type"],
                    "is_health": r.get("is_health", "1"),
                    "source": "wayback", "is_pdf": "1",
                }

    if BROWSER.exists():
        for r in csv.DictReader(BROWSER.open(encoding="utf-8")):
            if r.get("doc_type") in wanted and r["url"] not in rows:
                rows[r["url"]] = {
                    "insurer": r["insurer"], "line": r.get("line", "health"),
                    "url": r["url"], "wayback_url": "",
                    "filename": r.get("filename", ""), "doc_type": r["doc_type"],
                    "is_health": r.get("is_health", "1"),
                    "source": "browser", "is_pdf": "1",
                }

    items = list(rows.values())
    if args.limit:
        items = items[: args.limit]

    print(f"{len(items)} health policy documents of type {sorted(wanted)}")
    print(f"  by source : {dict(Counter(r['source'] for r in items))}")
    print(f"  by type   : {dict(Counter(r['doc_type'] for r in items))}")
    print("  by insurer:")
    for k, v in Counter(r["insurer"] for r in items).most_common():
        print(f"     {k:<26} {v:4d}")

    if not items:
        print("\nnothing to download")
        return

    MERGED.parent.mkdir(parents=True, exist_ok=True)
    with MERGED.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(items)

    print(f"\ndownloading -> {DEST}")
    run(MERGED, DEST, url_col="url", wayback_col="wayback_url",
        workers=args.workers)


if __name__ == "__main__":
    main()
