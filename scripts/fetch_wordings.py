"""Download the policy wordings.

The CIS gives product rules; the wording gives the terms that decide money.
The clearest example is already documented: a CIS states "room rent 1% of sum
insured" but never enumerates which charge heads are exempt from the
proportionate deduction that a room-rent breach triggers. That list is worth
tens of thousands of rupees on a single claim and it exists only in the
wording.

Also the source for: the full specified-disease list behind Excl02, per-product
sub-limits, day-care procedure lists, and the exact Excl01-Excl18 text as each
insurer reproduces it.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.download import run  # noqa: E402

MANIFEST = ROOT / "data" / "manifests" / "insurer_docs_manifest.csv"
OUT = ROOT / "data" / "manifests" / "wordings_manifest.csv"
DEST = ROOT / "data" / "raw" / "wordings"


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    rows = [r for r in csv.DictReader(MANIFEST.open(encoding="utf-8"))
            if r.get("doc_type") == "wording"]
    print(f"{len(rows)} wordings in the manifest")

    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=[*rows[0].keys(), "is_pdf"])
        w.writeheader()
        for r in rows:
            w.writerow({**r, "is_pdf": "1"})

    run(OUT, DEST, url_col="url", wayback_col=None, workers=6)


if __name__ == "__main__":
    main()
