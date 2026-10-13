"""Survey the complaint-number and section-header formats actually present.

The plan describes one complaint-number shape (BNG-L-029-2122-0136). The 2011
digests use another (11-014-0797). Writing a parser against a single assumed
format would silently drop whole centres and whole years, so the formats are
counted first and the parser is written against what is measurably there.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]

CANDIDATE_PATTERNS = {
    # BNG-L-029-2122-0136  (centre / line / insurer / FY / serial), post-2017
    "centre_line_fy": re.compile(r"\b[A-Z]{2,4}-[LG]-\d{3}-\d{4}-\d{4,5}\b"),
    # 11-014-0797  (FY / insurer / serial), the older digest style
    "short_numeric": re.compile(r"\b\d{2}-\d{3}-\d{3,5}\b"),
    # GI/123/NIA/11  and similar slash forms
    "slash_form": re.compile(r"\b(?:GI|LI|HI)/[A-Z0-9]{2,6}/[A-Z]{2,6}/\d{2,4}\b"),
    # CHN-G-050-2223-0456 variant with a 4-digit serial
    "centre_g_variant": re.compile(r"\b[A-Z]{2,4}-[A-Z]-\d{2,3}-\d{4}-\d{3,5}\b"),
}

HEADERS = {
    "complaint_no": re.compile(r"complaint\s*no", re.I),
    "award_no": re.compile(r"award\s*no", re.I),
    "policy_no": re.compile(r"policy\s*(no|number)", re.I),
    "ombudsman_centre": re.compile(r"ombudsman\s*cent(er|re)", re.I),
    "award_dated": re.compile(r"award\s*dated", re.I),
    "date_of_award": re.compile(r"date\s*of\s*award", re.I),
    "nature_of_complaint": re.compile(r"nature\s*of\s*complaint", re.I),
    "observations": re.compile(r"observations?\s*(and|&)\s*conclusions?", re.I),
    "decision": re.compile(r"^\s*(AWARD|DECISION|ORDER)\s*$", re.I | re.M),
    "vrs": re.compile(r"^\s*(vrs?\.?|v/?s\.?|versus)\s*$", re.I | re.M),
    "rupees": re.compile(r"Rs\.?\s*[\d,]+", re.I),
}


def read_text(path: Path, max_pages: int | None = None) -> str:
    doc = pymupdf.open(path)
    pages = range(doc.page_count if max_pages is None else min(doc.page_count, max_pages))
    text = "\n".join(doc[i].get_text("text") for i in pages)
    doc.close()
    return text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(ROOT / "data" / "raw" / "cio_books"))
    ap.add_argument("--glob", default="GIC__mediclaim*.pdf")
    ap.add_argument("--limit", type=int, default=20)
    args = ap.parse_args()

    files = sorted(Path(args.dir).glob(args.glob))[: args.limit]
    print(f"Surveying {len(files)} files from {args.dir}\n")

    pattern_totals: Counter[str] = Counter()
    header_docs: Counter[str] = Counter()
    per_file: list[tuple[str, int, dict[str, int]]] = []
    examples: dict[str, set[str]] = {k: set() for k in CANDIDATE_PATTERNS}

    for path in files:
        try:
            text = read_text(path)
        except Exception as err:  # noqa: BLE001
            print(f"  ERROR {path.name}: {err}")
            continue

        counts = {}
        for name, pat in CANDIDATE_PATTERNS.items():
            hits = pat.findall(text)
            counts[name] = len(hits)
            pattern_totals[name] += len(hits)
            for h in hits[:3]:
                if len(examples[name]) < 6:
                    examples[name].add(h)
        for name, pat in HEADERS.items():
            if pat.search(text):
                header_docs[name] += 1
        per_file.append((path.name, len(text), counts))

    print(f"{'file':<44} {'chars':>8} " + " ".join(f"{k[:12]:>13}" for k in CANDIDATE_PATTERNS))
    print("-" * 110)
    for name, nchars, counts in per_file:
        print(f"{name[:44]:<44} {nchars:>8} " +
              " ".join(f"{counts[k]:>13}" for k in CANDIDATE_PATTERNS))

    print("\nTotal matches per complaint-number pattern")
    for name, n in pattern_totals.most_common():
        print(f"  {name:<20} {n:6d}   e.g. {sorted(examples[name])[:4]}")

    print(f"\nSection headers present, out of {len(per_file)} documents")
    for name, n in header_docs.most_common():
        print(f"  {name:<22} {n:3d}/{len(per_file)}")


if __name__ == "__main__":
    main()
