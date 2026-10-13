"""Verify the life policy corpus is usable before anything is built on it.

Having 2,430 files is not the same as having a corpus. Three questions, in
order of how badly a wrong answer would hurt:

1. **Do they carry a text layer?** If they are scans, an OCR stage has to be
   added and every cost estimate changes.
2. **Are they really life policy documents?** They were classified by
   filename, and filename classification has now been wrong three separate
   times on this project. Content is the only reliable check.
3. **Do they contain the terms a life PolicySpec needs?** Death benefit,
   maturity, surrender value, free-look, suicide clause, revival. A corpus of
   marketing brochures would pass checks 1 and 2 and still be useless.

Reports per-insurer so a single insurer's bad batch cannot hide in an average.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pymupdf  # noqa: E402

from bima.acquisition.download import safe_name  # noqa: E402

MANIFEST = ROOT / "data" / "manifests" / "life_policy_docs.csv"
DOCS = ROOT / "data" / "raw" / "life_wordings"
OUT = ROOT / "data" / "processed" / "life_corpus_verified.csv"

#: Clauses a life policy contract must contain. These are contractual
#: machinery, not marketing language, so a brochure will not match them.
LIFE_TERMS = {
    "death_benefit": r"death\s+benefit|sum\s+assured\s+on\s+death",
    "maturity_benefit": r"maturity\s+benefit|on\s+maturity",
    "surrender_value": r"surrender\s+value|guaranteed\s+surrender",
    "free_look": r"free[\s-]*look",
    "grace_period": r"grace\s+period",
    "revival": r"revival|reinstat",
    "suicide_clause": r"suicide",
    "nomination": r"nomination|nominee",
    "exclusions": r"exclusion",
    "premium_payment": r"premium\s+(?:payment|paying)\s+term|policy\s+term",
}

#: Section 45 of the Insurance Act is the non-disclosure provision that
#: **2,381 of the life awards turn on**. A wording that cites it is directly
#: pairable with those awards, which is the whole reason for this corpus.
SECTION_45 = r"section\s*45|non[\s-]*disclosure|misstatement|material\s+fact"


def main() -> None:
    import re
    import warnings
    warnings.filterwarnings("ignore")

    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--max-pages", type=int, default=25)
    args = ap.parse_args()

    patterns = {k: re.compile(v, re.I) for k, v in LIFE_TERMS.items()}
    section45 = re.compile(SECTION_45, re.I)

    rows = list(csv.DictReader(MANIFEST.open(encoding="utf-8")))
    if args.limit:
        rows = rows[: args.limit]

    results = []
    per_insurer: dict[str, Counter] = defaultdict(Counter)
    term_hits = Counter()
    missing = scanned = 0

    for i, row in enumerate(rows, 1):
        path = DOCS / safe_name(row["url"])
        if not path.exists() or path.stat().st_size == 0:
            missing += 1
            continue
        try:
            doc = pymupdf.open(path)
            pages = min(args.max_pages, doc.page_count)
            text = "\n".join(doc[p].get_text("text") for p in range(pages))
            total_pages = doc.page_count
            doc.close()
        except Exception:  # noqa: BLE001
            missing += 1
            continue

        chars_per_page = len(text) / max(pages, 1)
        text_based = chars_per_page > 200
        if not text_based:
            scanned += 1

        found = [k for k, p in patterns.items() if p.search(text)]
        term_hits.update(found)
        has_45 = bool(section45.search(text))

        # A real policy contract carries most of this machinery. Marketing
        # material carries a couple of terms at most.
        is_contract = text_based and len(found) >= 5

        insurer = row["insurer"]
        per_insurer[insurer]["total"] += 1
        per_insurer[insurer]["text"] += int(text_based)
        per_insurer[insurer]["contract"] += int(is_contract)
        per_insurer[insurer]["section45"] += int(has_45)

        results.append({
            "insurer": insurer, "filename": row["filename"],
            "doc_type": row["doc_type"], "pages": total_pages,
            "chars_per_page": round(chars_per_page),
            "text_based": int(text_based), "terms_found": len(found),
            "is_contract": int(is_contract), "has_section_45": int(has_45),
            "terms": "|".join(found),
        })
        if i % 400 == 0:
            print(f"  {i}/{len(rows)} checked")

    if not results:
        print("nothing to verify")
        return

    n = len(results)
    text_ok = sum(r["text_based"] for r in results)
    contracts = sum(r["is_contract"] for r in results)
    s45 = sum(r["has_section_45"] for r in results)

    print(f"\n{'=' * 68}")
    print(f"  files checked            {n:6d}   ({missing} missing or unreadable)")
    print(f"  carry a text layer       {text_ok:6d}   {text_ok/n:6.0%}")
    print(f"  look like real contracts {contracts:6d}   {contracts/n:6.0%}")
    print(f"  cite Section 45 / non-disclosure {s45:6d}   {s45/n:6.0%}")
    if scanned:
        print(f"  WOULD NEED OCR           {scanned:6d}   {scanned/n:6.0%}")

    print(f"\n  contractual term coverage (of {n} documents)")
    print("  " + "-" * 50)
    for term in LIFE_TERMS:
        c = term_hits[term]
        bar = "#" * int(c / n * 30)
        print(f"    {term:<20} {c:6d}  {c/n:4.0%} {bar}")

    print(f"\n  {'insurer':<26} {'docs':>6} {'text':>6} {'contract':>9} {'s45':>6}")
    print("  " + "-" * 58)
    for insurer, c in sorted(per_insurer.items(), key=lambda kv: -kv[1]["total"])[:18]:
        t = c["total"]
        print(f"    {insurer:<24} {t:>6} {c['text']/t:>5.0%} "
              f"{c['contract']/t:>8.0%} {c['section45']/t:>5.0%}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)
    print(f"\n  -> {OUT}")


if __name__ == "__main__":
    main()
