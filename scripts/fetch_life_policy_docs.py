"""Download the life policy documents found in the Wayback sweep.

Of 44,162 archived PDFs across 23 life insurers, 2,528 are policy documents —
2,123 wordings and 405 CIS. The rest are IRDAI financial filings (13,343),
customer forms (3,681) and brochures (3,429), which are correctly labelled and
deliberately skipped: they are not what PolicySpec is built from.

Fetched from the Wayback snapshot rather than the live URL. Most of these are
retired products whose documents the insurer has long since removed, and those
are exactly the ones needed to pair against 2004-2014 ombudsman awards.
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

SRC = ROOT / "data" / "manifests" / "insurer_docs_wayback.csv"
FILTERED = ROOT / "data" / "manifests" / "life_policy_docs.csv"
DEST = ROOT / "data" / "raw" / "life_wordings"


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    ap = argparse.ArgumentParser()
    ap.add_argument("--types", default="wording,cis")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    wanted = {t.strip() for t in args.types.split(",")}
    rows = [r for r in csv.DictReader(SRC.open(encoding="utf-8"))
            if r["doc_type"] in wanted]

    print(f"{len(rows)} policy documents of type {sorted(wanted)}")
    for k, v in Counter(r["insurer"] for r in rows).most_common(12):
        print(f"   {k:<26} {v:5d}")

    if args.limit:
        rows = rows[: args.limit]

    FILTERED.parent.mkdir(parents=True, exist_ok=True)
    with FILTERED.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"\ndownloading {len(rows)} -> {DEST}")
    run(FILTERED, DEST, url_col="url", wayback_col="wayback_url",
        workers=args.workers)


if __name__ == "__main__":
    main()
