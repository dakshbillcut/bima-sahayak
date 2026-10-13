"""Validate and repair the Wayback insurer manifest.

This exists because the manifest was corrupted twice by the same cause.

Wayback had archived a penetration test of kotaklife.com — XSS payloads, Java
deserialization strings, SQL injection probes — all indexed as URLs ending
``.pdf``. Their embedded quotes and commas break CSV round-tripping: writing
44,162 rows and reading them back yields 28,308, with the ``doc_type`` column
filled with URL fragments. Nothing raises; the file just gets smaller and
wrong.

Run this to check a manifest, and with ``--repair`` to drop the bad rows.
``--from-backup`` rebuilds from a known-good copy.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

_spec = importlib.util.spec_from_file_location(
    "harvest_wayback", ROOT / "scripts" / "harvest_insurer_docs_wayback.py")
_harvest = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harvest)

MANIFEST = ROOT / "data" / "manifests" / "insurer_docs_wayback.csv"

FIELDS = ["insurer", "line", "url", "wayback_url", "filename", "doc_type",
          "is_health", "is_life", "uin", "bytes", "timestamp", "is_pdf"]
VALID_TYPES = {"wording", "cis", "brochure", "filing", "form", "other"}
VALID_LINES = {"health", "life", "general"}


def validate(rows: list[dict]) -> tuple[list[dict], Counter]:
    """Split rows into good and bad, with reasons."""
    good: list[dict] = []
    reasons: Counter = Counter()

    for row in rows:
        url = (row.get("url") or "").strip()
        if not url:
            reasons["no url"] += 1
            continue
        if row.get("doc_type") not in VALID_TYPES:
            # The tell-tale of a broken round-trip: doc_type holding a URL
            # fragment instead of one of six words.
            reasons["doc_type not a valid type (CSV corruption)"] += 1
            continue
        if row.get("line") not in VALID_LINES:
            reasons["line not a valid line of business"] += 1
            continue
        if not _harvest.is_plausible_document(url):
            reasons["scanner artefact / unsafe URL"] += 1
            continue
        good.append(row)
    return good, reasons


def round_trip_ok(rows: list[dict], tmp: Path) -> tuple[bool, int]:
    """Write and read back. The check that was missing when this first broke."""
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in FIELDS})
    back = list(csv.DictReader(tmp.open(encoding="utf-8")))
    bad = sum(1 for r in back if r.get("doc_type") not in VALID_TYPES)
    return len(back) == len(rows) and bad == 0, len(back)


def main() -> None:
    csv.field_size_limit(10_000_000)

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", default=str(MANIFEST))
    ap.add_argument("--from-backup", default=None,
                    help="rebuild from this known-good CSV instead")
    ap.add_argument("--repair", action="store_true",
                    help="write the cleaned rows back; otherwise report only")
    args = ap.parse_args()

    source = Path(args.from_backup or args.manifest)
    if not source.exists():
        print(f"no such file: {source}")
        return

    rows = list(csv.DictReader(source.open(encoding="utf-8")))
    print(f"read {len(rows)} rows from {source.name}")

    good, reasons = validate(rows)
    print(f"\n  valid   {len(good):6d}")
    print(f"  dropped {len(rows) - len(good):6d}")
    for reason, n in reasons.most_common():
        print(f"     {n:6d}  {reason}")

    target = Path(args.manifest)
    ok, n_back = round_trip_ok(good, target.with_suffix(".roundtrip.tmp"))
    print(f"\n  round-trip: wrote {len(good)}, read back {n_back}  "
          f"{'OK' if ok else 'STILL CORRUPTED'}")
    target.with_suffix(".roundtrip.tmp").unlink(missing_ok=True)

    if not ok:
        print("\n  refusing to write: the cleaned rows still do not round-trip")
        sys.exit(1)

    types = Counter(r["doc_type"] for r in good)
    lines = Counter(r["line"] for r in good)
    print(f"\n  by line : {dict(lines)}")
    print(f"  by type : {dict(types)}")
    print(f"  policy documents (wording + cis): "
          f"{types['wording'] + types['cis']}")

    if not args.repair:
        print("\n  report only; pass --repair to write")
        return

    with target.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for row in good:
            w.writerow({k: row.get(k, "") for k in FIELDS})
    print(f"\n  repaired -> {target}")


if __name__ == "__main__":
    main()
