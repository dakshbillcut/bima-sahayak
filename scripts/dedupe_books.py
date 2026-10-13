"""The CIO webserver is case-insensitive, so Mediclaim-BookN.pdf and
MediClaim-BookN.pdf are the same file. Keep one spelling per path."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
src = ROOT / "data" / "manifests" / "cio_books_manifest.csv"
dst = ROOT / "data" / "manifests" / "cio_books_dedup.csv"

rows = list(csv.DictReader(src.open(encoding="utf-8")))
seen, keep = set(), []
for r in sorted(rows, key=lambda r: r["url"]):
    key = r["url"].lower()
    if key in seen:
        continue
    seen.add(key)
    r["is_pdf"] = "1"
    keep.append(r)

with dst.open("w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(keep[0].keys()))
    w.writeheader()
    w.writerows(keep)

lines = {}
for r in keep:
    part = r["url"].split("/GIC/")[-1].split("/LIC/")[-1].split("/")[0]
    lines[part] = lines.get(part, 0) + 1
print(f"{len(rows)} rows -> {len(keep)} unique files")
for k, v in sorted(lines.items()):
    print(f"  {k:<20} {v:3d}")
print(f"-> {dst}")
