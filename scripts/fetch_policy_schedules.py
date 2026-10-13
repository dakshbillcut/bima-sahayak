"""Download specimen policy schedules and certificates of insurance.

The gap this closes: a CIS states the product's *rules* but never the
per-customer *values*, so only 13% of CIS-derived PolicySpecs are executable.
The missing values live on the policy schedule.

Insurers do not publish a customer's schedule — but they publish **specimen**
and **sample** ones, and for this project the format is what matters. With the
field layout known, realistic schedules can be generated with known values,
which is exactly what A1 needs and what a real customer's document could never
safely provide anyway.

Deliberately narrow matching. "Policy document" appears on thousands of
ordinary wordings; only names that actually announce a schedule or specimen
are taken.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.download import run  # noqa: E402

WAYBACK = ROOT / "data" / "manifests" / "insurer_docs_wayback.csv"
BROWSER = ROOT / "data" / "manifests" / "insurer_docs_browser.csv"
OUT = ROOT / "data" / "manifests" / "policy_schedules.csv"
DEST = ROOT / "data" / "raw" / "schedules"

#: Names that genuinely announce a schedule or a specimen. Anchored on the
#: word "schedule" or an explicit sample/specimen marker — a looser pattern
#: pulled 957 ordinary ICICI product wordings on the strength of "policy".
SCHEDULE = re.compile(
    r"(?i)"
    r"(?:sample|specimen|model|illustrative)[\s_%+-]*policy[\s_%+-]*(?:schedule|document|contract)"
    r"|policy[\s_%+-]*schedule"
    r"|schedule[\s_%+-]*(?:of|to)[\s_%+-]*(?:the[\s_%+-]*)?(?:insurance|policy)"
    r"|certificate[\s_%+-]*of[\s_%+-]*insurance"
    r"|(?:sample|specimen)[\s_%+-]*(?:certificate|coi)"
)
#: Excludes things that match the words but are not schedules.
NOT_SCHEDULE = re.compile(
    r"(?i)signature|fee[\s_%+-]*schedule|time[\s_%+-]*schedule|"
    r"scheduled[\s_%+-]*bank|schedule[\s_%+-]*of[\s_%+-]*charges|"
    r"tender|vacanc|meeting"
)

FIELDS = ["insurer", "line", "url", "wayback_url", "filename", "doc_type",
          "source", "is_pdf"]


def looks_like_schedule(row: dict) -> bool:
    text = f"{row.get('filename', '')} {row.get('url', '')}"
    return bool(SCHEDULE.search(text)) and not NOT_SCHEDULE.search(text)


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    csv.field_size_limit(10_000_000)

    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--limit", type=int, default=400)
    args = ap.parse_args()

    rows: dict[str, dict] = {}
    for source, path in (("wayback", WAYBACK), ("browser", BROWSER)):
        if not path.exists():
            continue
        for r in csv.DictReader(path.open(encoding="utf-8")):
            if not looks_like_schedule(r) or r.get("url") in rows:
                continue
            rows[r["url"]] = {
                "insurer": r.get("insurer", ""), "line": r.get("line", ""),
                "url": r["url"], "wayback_url": r.get("wayback_url", ""),
                "filename": r.get("filename", ""),
                "doc_type": r.get("doc_type", ""),
                "source": source, "is_pdf": "1",
            }

    items = list(rows.values())[: args.limit]
    print(f"{len(rows)} specimen schedules found, downloading {len(items)}")
    print(f"  by line   : {dict(Counter(r['line'] for r in items))}")
    print("  by insurer:")
    for k, v in Counter(r["insurer"] for r in items).most_common(12):
        print(f"     {k:<26} {v:4d}")
    print("\n  sample names:")
    for r in items[:10]:
        print(f"     {r['filename'][:78]}")

    if not items:
        return

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(items)

    print(f"\ndownloading -> {DEST}")
    run(OUT, DEST, url_col="url", wayback_col="wayback_url", workers=args.workers)


if __name__ == "__main__":
    main()
