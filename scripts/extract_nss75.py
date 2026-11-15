"""B5: hospitalisation rates and cost per case from NSS 75th round (2017-18).

Source: MoSPI, "Key Indicators of Social Consumption in India: Health",
NSS KI (75/25.0), July 2017 – June 2018. Downloaded 16 Nov 2026 from
https://mospi.gov.in/sites/default/files/publication_reports/KI_Health_75th_Final.pdf
(mospi.gov.in serves no robots.txt rules) into the data checkout's
``data/raw/public_health_stats/``. Its SHA-256 goes in the output.

* Table A10 (p. A-12, PDF p. 52): cases of hospitalisation per 1,000 persons
  in 365 days, by age group, sex and sector, excluding childbirth.
* Table A16 (p. A-19, PDF p. 59): average medical expenditure (Rs.) during the
  hospital stay per case, by ailment category, type of hospital and sector,
  excluding childbirth, transport and food.

Read from the PDF's text layer by position, then checked against the report's
own summary statements (3.7 and 3.15/3.16): every all-India figure printed
twice must agree, or the script stops.

Outputs: data/reference/nss75_hospitalisation_rates.csv,
data/reference/nss75_cost_per_case.csv, results/nss75_extract.json.

    BIMA_DATA_ROOT=<data checkout> python scripts/extract_nss75.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
PDF = DATA / "data" / "raw" / "public_health_stats" / "KI_Health_75th_Final.pdf"
URL = "https://mospi.gov.in/sites/default/files/publication_reports/KI_Health_75th_Final.pdf"
REF = ROOT / "data" / "reference"
SOURCE = "NSS KI (75/25.0) Key Indicators of Social Consumption in India: Health, MoSPI"
AGES = ["0-4", "5-14", "15-29", "30-44", "45-59", "60-69", "70-74", "75-79", "80+", "all", "70+", "60+"]
CATEGORIES = ["Infections", "Cardio-vascular ailments", "Gastro-intestinal ailment",
              "Respiratory ailments", "Genito-urinary ailments", "Musculo-skeletal ailments",
              "Psychiatric and neurological ailments", "Eye ailments", "Cancers", "Any ailment"]


def page_tokens(doc, pdf_page: int) -> list[str]:
    return [t for t in re.split(r"\s*\n\s*", doc[pdf_page - 1].get_text()) if t.strip()]


def table_a10(doc) -> list[dict]:
    toks = page_tokens(doc, 52)
    start = toks.index("0-4")
    rows = []
    i = start
    for age in AGES:
        assert toks[i].strip() == age, (age, toks[i:i + 3])
        nums = [int(x) for x in toks[i + 1:i + 10]]
        i += 10
        for k, (sector, sex) in enumerate((s, x) for s in ("rural", "urban", "rural+urban")
                                          for x in ("male", "female", "all")):
            rows.append({"age_group": age, "sector": sector, "sex": sex,
                         "hospitalisations_per_1000_per_year": nums[k],
                         "source": SOURCE, "table": "A10", "page": "A-12 (PDF p. 52)",
                         "note": "excluding hospitalisation for childbirth"})
    return rows


def table_a16(doc) -> list[dict]:
    toks = page_tokens(doc, 59)
    rows = []
    for sector, label in (("rural", "Rural"), ("urban", "Urban"), ("rural+urban", "Rural +")):
        i = toks.index(label) if label != "Rural +" else toks.index("Rural +")
        j = i + 1
        for cat in CATEGORIES:
            while not toks[j].rstrip().endswith(cat):
                j += 1
            nums = [int(x) for x in toks[j + 1:j + 4]]
            for hosp, v in zip(("public", "private", "all"), nums, strict=True):
                rows.append({"ailment_category": cat, "sector": sector, "hospital": hosp,
                             "rupees_per_case": v, "price_year": "2017-18",
                             "source": SOURCE, "table": "A16", "page": "A-19 (PDF p. 59)",
                             "note": "medical expenditure during the stay; excludes childbirth, transport, food"})
            j += 4
    return rows


def check(doc, a10: list[dict], a16: list[dict]) -> list[str]:
    """Figures printed twice in the report must agree."""
    text = re.sub(r"\s+", " ", doc[19].get_text())       # p. 20, Statement 3.7
    st37 = re.search(r"rural (\d+(?: \d+){7}) urban (\d+(?: \d+){7}) all (\d+(?: \d+){7})", text)
    assert st37, "Statement 3.7 not found"
    ages37 = ["0-4", "5-14", "15-29", "30-44", "45-59", "60-69", "70+", "all"]
    look = {(r["age_group"], r["sector"], r["sex"]): r["hospitalisations_per_1000_per_year"] for r in a10}
    bad = []
    for grp, sector in zip(st37.groups(), ("rural", "urban", "rural+urban"), strict=True):
        for age, v in zip(ages37, map(int, grp.split()), strict=True):
            if look[(age, sector, "all")] != v:
                bad.append(f"A10 {age} {sector}: {look[(age, sector, 'all')]} v. statement 3.7 {v}")
    text = re.sub(r"\s+", " ", doc[25].get_text())       # p. 26, Statements 3.15, 3.16
    cost = {(r["ailment_category"], r["sector"], r["hospital"]): r["rupees_per_case"] for r in a16}
    for cat in CATEGORIES[:-1]:
        m = re.search(re.escape(cat) + r" ([\d,]+) ([\d,]+) ([\d,]+)", text)
        assert m, f"Statement 3.16 row {cat} not found"
        for hosp, v in zip(("public", "private", "all"), m.groups(), strict=True):
            if cost[(cat, "rural+urban", hosp)] != int(v.replace(",", "")):
                bad.append(f"A16 {cat} {hosp}: {cost[(cat, 'rural+urban', hosp)]} v. statement 3.16 {v}")
    return bad


def main() -> None:
    import pymupdf
    data = PDF.read_bytes()
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        a10, a16 = table_a10(doc), table_a16(doc)
        problems = check(doc, a10, a16)
    if problems:
        print("\n".join(problems))
        sys.exit("cross-check failed: nothing written")
    for name, rows in (("nss75_hospitalisation_rates.csv", a10), ("nss75_cost_per_case.csv", a16)):
        with (REF / name).open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    out = {"source": SOURCE, "url": URL, "retrieved": "2026-11-16",
           "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
           "rates_rows": len(a10), "cost_rows": len(a16),
           "cross_checked": "Statement 3.7 (24 figures) and Statement 3.16 (27 figures): all agree"}
    write_json(ROOT / "results" / "nss75_extract.json", out, script=__file__, inputs=[PDF])
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
