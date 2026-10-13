"""Verify the corpus assumption that award PDFs carry a text layer.

If these are scanned images an OCR stage has to be added to the pipeline,
which changes the cost and error profile of everything downstream. The check
is cheap and the answer decides architecture, so it runs before any parsing
work is committed to.

Also samples the structure of a mediclaim award digest so the parser can be
written against what the documents actually look like rather than a guess.
"""
from __future__ import annotations

import argparse
import re
import statistics
from pathlib import Path

import fitz  # pymupdf

ROOT = Path(__file__).resolve().parents[1]

# Structural markers described in the plan: complaint numbers look like
# BNG-L-029-2122-0136 (centre / L or G / insurer code / FY / serial).
COMPLAINT_NO = re.compile(r"\b([A-Z]{2,4}-[LG]-\d{3}-\d{4}-\d{3,5})\b")
AWARD_NO = re.compile(r"AWARD\s*NO[.:\s]*([A-Za-z0-9/\-]+)", re.I)
SECTION_MARKERS = [
    ("complaint_no", re.compile(r"complaint\s+no", re.I)),
    ("award_no", re.compile(r"award\s+no", re.I)),
    ("policy_no", re.compile(r"policy\s+(no|number)", re.I)),
    ("sum_assured", re.compile(r"sum\s+(assured|insured)", re.I)),
    ("nature_of_complaint", re.compile(r"nature\s+of\s+complaint", re.I)),
    ("date_of_hearing", re.compile(r"date\s+of\s+hearing", re.I)),
    ("observations", re.compile(r"observations?\s*(and|&)\s*conclusions?", re.I)),
    ("award_operative", re.compile(r"^\s*AWARD\s*$", re.I | re.M)),
    ("ombudsman", re.compile(r"insurance\s+ombudsman", re.I)),
]


def analyse(path: Path, sample_pages: int = 25) -> dict:
    doc = fitz.open(path)
    n = doc.page_count
    pages = range(min(n, sample_pages))
    chars, blocks, images = [], 0, 0
    text_parts = []
    for i in pages:
        page = doc[i]
        text = page.get_text("text")
        chars.append(len(text.strip()))
        blocks += len(page.get_text("blocks"))
        images += len(page.get_images(full=True))
        text_parts.append(text)
    doc.close()

    full = "\n".join(text_parts)
    mean_chars = statistics.mean(chars) if chars else 0
    return {
        "file": path.name,
        "pages": n,
        "mean_chars_per_page": round(mean_chars),
        # A scanned page yields a handful of characters at most; a text page in
        # this corpus runs to thousands.
        "text_based": mean_chars > 200,
        "images": images,
        "complaint_nos": len(set(COMPLAINT_NO.findall(full))),
        "award_nos": len(set(AWARD_NO.findall(full))),
        "markers": {name: bool(pat.search(full)) for name, pat in SECTION_MARKERS},
        "sample": full[:0],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(ROOT / "data" / "raw" / "cio_books"))
    ap.add_argument("--glob", default="*.pdf")
    ap.add_argument("--limit", type=int, default=12)
    ap.add_argument("--dump", default=None, help="print the first N chars of this file")
    args = ap.parse_args()

    if args.dump:
        doc = fitz.open(args.dump)
        out = "\n".join(doc[i].get_text("text") for i in range(min(6, doc.page_count)))
        doc.close()
        print(out[:9000])
        return

    files = sorted(Path(args.dir).glob(args.glob))[: args.limit]
    if not files:
        print(f"no files matching {args.glob} in {args.dir}")
        return

    print(f"{'file':<48} {'pg':>4} {'chars/pg':>9} {'text?':>6} {'cmpl':>5} {'awd':>4}")
    print("-" * 84)
    scanned = []
    for path in files:
        try:
            info = analyse(path)
        except Exception as err:  # noqa: BLE001
            print(f"{path.name[:48]:<48}  ERROR {type(err).__name__}: {err}")
            continue
        print(f"{info['file'][:48]:<48} {info['pages']:>4} "
              f"{info['mean_chars_per_page']:>9} {str(info['text_based']):>6} "
              f"{info['complaint_nos']:>5} {info['award_nos']:>4}")
        if not info["text_based"]:
            scanned.append(info["file"])

    last = analyse(files[-1])
    print("\nStructural markers in", last["file"])
    for name, present in last["markers"].items():
        print(f"   {'YES' if present else ' no'}  {name}")

    if scanned:
        print(f"\nWARNING: {len(scanned)} file(s) look scanned -> OCR stage needed: {scanned[:5]}")
    else:
        print("\nAll sampled files carry a text layer. No OCR stage needed.")


if __name__ == "__main__":
    main()
