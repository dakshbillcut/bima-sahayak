"""B4: every UIN printed on the first pages of every held PDF.

Reads the data checkout's raw document folders (health wordings, life
wordings, CIS, general wordings), pulls text from the first three pages of
each PDF with PyMuPDF, and records every UIN-shaped string with the page it
was found on. File names and URLs carry a UIN for only 172 documents; most
documents print theirs on page 1.

Output: data/census/held_uins.csv (folder, file, sha256, uin, page, pattern)
and results/b4_held_uins.json (counts). No network.

    BIMA_DATA_ROOT=<data checkout> python scripts/extract_held_uins.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
RAW = DATA / "data" / "raw"
#: b4_crawl holds the polite crawl of insurers' own sites (16 Nov 2026); LIC's
#: document store serves PDFs without a .pdf name, so files are tested by header.
FOLDERS = ("health_wordings", "life_wordings", "cis", "wordings", "b4_crawl")
OUT_CSV = ROOT / "data" / "census" / "held_uins.csv"
OUT_JSON = ROOT / "results" / "b4_held_uins.json"
PAGES = 3
#: Brochures often print the UIN only at the back, so the last pages are read too.
LAST_PAGES = 2

#: Non-life UINs since 2016 (CHIHLIP26055V092526, BAJHLIP23020V012223,
#: SHAPAIP..., TATTIOP...): three letters, a four-letter class, five digits,
#: V, two version digits, four year digits.
UIN_NONLIFE = re.compile(r"\b([A-Z]{3}[A-Z]{4}\d{5}V\d{6})\b")
#: Life UINs: registration number, class letter, serial, version (512N001V01).
#: Private life insurers are registered 101-163; LIC is 512 (missed before 16 Nov).
UIN_LIFE = re.compile(r"\b((?:1\d{2}|512)[A-Z]\d{3}V\d{2})\b")
#: The pre-2016 non-life format: IRDA/NL-HLT/CHI/P-H/V.I/146/13-14.
UIN_OLD = re.compile(r"\b(IRDAI?/(?:NL-)?HLT/[A-Z0-9&\-]+/[A-Z\-]+/V\.?[IVX0-9]+/\d+/\d{2,4}-\d{2,4})",
                     re.I)


def main() -> None:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        print("PyMuPDF (fitz) is needed")
        sys.exit(1)
    rows, per_file = [], []
    for folder in FOLDERS:
        base = RAW / folder
        if not base.exists():
            continue
        for pdf in sorted(f for f in base.rglob("*") if f.is_file()):
            data = pdf.read_bytes()
            if not data.startswith(b"%PDF"):
                continue
            sha = hashlib.sha256(data).hexdigest()
            found: dict[str, tuple[int, str]] = {}
            err = ""
            try:
                with fitz.open(stream=data, filetype="pdf") as doc:
                    n = len(doc)
                    for i in sorted(set(range(min(PAGES, n))) | set(range(max(0, n - LAST_PAGES), n))):
                        text = doc[i].get_text()
                        compact = re.sub(r"\s+", "", text)  # "SHAHLIP 23172 V012223" splits
                        for name, rx, src in (("nonlife", UIN_NONLIFE, compact),
                                              ("life", UIN_LIFE, text),
                                              ("old", UIN_OLD, text)):
                            for m in rx.finditer(src.upper() if name != "old" else src):
                                found.setdefault(m.group(1).upper(), (i + 1, name))
            except Exception as exc:  # noqa: BLE001 - recorded per file
                err = f"{type(exc).__name__}: {exc}"[:120]
            rel = pdf.relative_to(RAW).as_posix()
            per_file.append({"file": rel, "uins": len(found), "error": err})
            for uin, (page, name) in sorted(found.items()):
                rows.append({"folder": folder, "file": rel, "sha256": sha, "uin": uin,
                             "page": page, "pattern": name})
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["folder", "file", "sha256", "uin", "page", "pattern"])
        w.writeheader()
        w.writerows(rows)
    by_folder = Counter(f["file"].split("/")[0] for f in per_file)
    with_uin = Counter(f["file"].split("/")[0] for f in per_file if f["uins"])
    out = {"pdfs": len(per_file), "pdfs_by_folder": dict(by_folder),
           "pdfs_with_a_uin": dict(with_uin),
           "distinct_shas": len({r["sha256"] for r in rows}),
           "distinct_uins": len({r["uin"] for r in rows}),
           "uins_by_pattern": dict(Counter(r["pattern"] for r in {r["uin"]: r for r in rows}.values())),
           "read_errors": sum(1 for f in per_file if f["error"]),
           "pages_read": f"first {PAGES} and last {LAST_PAGES}"}
    write_json(OUT_JSON, out, script=__file__)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
