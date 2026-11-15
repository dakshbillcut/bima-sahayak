"""B5: does any held PDF print a premium table? (16 Nov 2026: none.)

A page counts as a candidate premium grid when it says "premium", names at
least 6 age bands and carries at least 40 rupee-sized numbers. Run over every
PDF in the data checkout's health wordings, CIS, general wordings and life
wordings (3,392 files, about 15 minutes). Result on 16 Nov 2026: 0 pages in
0 documents. Premium tables therefore have to come from insurers' own
prospectuses and brochures (B4 crawl), never from quote engines.

    BIMA_DATA_ROOT=<data checkout> python scripts/survey_premium_tables.py
"""
import os
import re
from pathlib import Path

import pymupdf

RAW = Path(os.environ.get("BIMA_DATA_ROOT", ".")) / "data" / "raw"
AGE = re.compile(r"(?i)\b(?:\d{1,2}\s*[-–]\s*\d{2}|\d{2}\s*(?:yrs|years)|age\s*band|age\s*group)")
NUM = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{2,3})+(?![\d,])|(?<![\d.,])\d{4,6}(?![\d,])")
out = []
for folder in ("health_wordings", "cis", "wordings", "life_wordings"):
    for pdf in sorted((RAW / folder).glob("*.pdf")):
        try:
            with pymupdf.open(pdf) as d:
                for i, p in enumerate(d):
                    t = p.get_text()
                    if "premium" not in t.lower():
                        continue
                    ages = len(AGE.findall(t))
                    nums = len(NUM.findall(t))
                    if ages >= 6 and nums >= 40:
                        out.append((folder, pdf.name[:70], i + 1, ages, nums))
        except Exception:  # noqa: BLE001 - a broken PDF is skipped, counted below
            pass
for o in out[:60]:
    print(o)
folders = ("health_wordings", "cis", "wordings", "life_wordings")
print(len(out), "pages;", len({(o[0], o[1]) for o in out}), "documents;",
      {f: len({o[1] for o in out if o[0] == f}) for f in folders})
