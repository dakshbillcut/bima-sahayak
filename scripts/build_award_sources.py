"""B9: one row per award PDF on disk, with its source URL, archive URL and sha256.

The download manifests (data/manifests/cio_books_dedup.csv, cio_manifest.csv)
record where each book came from but not its hash. This joins them to the
files actually parsed (data/raw/cio_books, data/raw/cio_awards in the data
checkout; local name = URL path with "/" -> "__") and adds sha256 and size,
so a rebuild can check it has the same bytes. Output:
data/manifests/award_sources.csv (committed).

    BIMA_DATA_ROOT=<data checkout> python scripts/build_award_sources.py
"""
from __future__ import annotations

import csv
import hashlib
import os
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
MAN = ROOT / "data" / "manifests"


def local_name(url: str) -> str:
    return unquote(urlparse(url).path).lstrip("/").replace("/", "__")


def main() -> None:
    urls: dict[str, dict] = {}
    with (MAN / "cio_books_dedup.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r.get("is_pdf") in ("1", "True", "true"):
                urls[local_name(r["url"])] = {"url": r["url"], "archive_url": "",
                                              "retrieved_via": r["source"]}
    with (MAN / "cio_manifest.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r.get("is_pdf") == "1":
                urls.setdefault(local_name(r["original"]), {
                    "url": r["original"], "archive_url": r["wayback_url"],
                    "retrieved_via": "wayback"})
    rows, missing = [], []
    for folder in ("cio_books", "cio_awards"):
        for pdf in sorted((DATA / "data" / "raw" / folder).glob("*.pdf")):
            src = urls.get(pdf.name)
            if src is None:
                missing.append(f"{folder}/{pdf.name}")
            blob = pdf.read_bytes()
            rows.append({"folder": folder, "file": pdf.name, "bytes": len(blob),
                         "sha256": hashlib.sha256(blob).hexdigest(),
                         **(src or {"url": "", "archive_url": "", "retrieved_via": "not recorded"})})
    with (MAN / "award_sources.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["folder", "file", "bytes", "sha256", "url",
                                           "archive_url", "retrieved_via"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} PDFs; {len(rows) - len(missing)} matched to a source URL; "
          f"{len(missing)} not recorded")
    for m in missing[:20]:
        print("  no source:", m)
    if missing and len(missing) > len(rows) // 2:
        sys.exit("most files unmatched: the name mapping is wrong")


if __name__ == "__main__":
    main()
