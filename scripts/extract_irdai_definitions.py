"""A1: read IRDAI's 46 standard definitions from the circular into JSON.

    BIMA_DATA_ROOT=<data checkout> python scripts/extract_irdai_definitions.py

Reads ``data/manual/irdai/regulations/Master_Circular_on_Standardization_of_
Health_Insurance_Products.pdf`` (the owner's download of 15 Nov 2026; URL in
``data/manual/irdai/SOURCES.txt``), checks its SHA-256 against
``data/manual/irdai/MANIFEST.sha256``, and writes
``data/reference/irdai_standard_definitions.json``. Refuses to write if the
hash differs or fewer than 46 definitions are found.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from dataclasses import asdict, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.assistant.definitions import (  # noqa: E402
    FIRST_PAGE,
    LAST_PAGE,
    STORE,
    parse_definitions,
)

NAME = "Master_Circular_on_Standardization_of_Health_Insurance_Products.pdf"
CORRIGENDUM = "Master_Circular_on_Standardization_of_Health_Insurance_Products_Corrigendum.pdf"
CORRIGENDUM_REF = "IRDAI/HLT/REG/CIR/225/08/2020"
CORRIGENDUM_DATE = "2020-08-28"
#: The corrigendum is a scan; its text layer has OCR artefacts. Each repair
#: is listed here and stored with the definition, so nothing changes unseen.
OCR_REPAIRS = (("shall. not", "shall not"), ("01 st", "01st"))
SOURCE = "IRDAI, Master Circular on Standardization of Health Insurance Products, Chapter I"
RETRIEVED = "2026-11-15"   # the owner's download date (SOURCES.txt)
EXPECTED = 46


def _manifest_hash(manual: Path, name: str = NAME) -> str:
    for line in (manual / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip().endswith(f"regulations/{name}"):
            return line.split()[0]
    raise SystemExit(f"{name} is not in MANIFEST.sha256")


def _url(manual: Path, name: str = NAME) -> str:
    for line in (manual / "SOURCES.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith(f"regulations/{name} |"):
            return line.split("|", 1)[1].split(" (found via")[0].strip()
    raise SystemExit(f"{name} is not in SOURCES.txt")


def _checked(pdf: Path, manual: Path, name: str) -> str:
    if not pdf.exists():
        raise SystemExit(f"not found: {pdf} (set BIMA_DATA_ROOT to the data checkout)")
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    if digest != _manifest_hash(manual, name):
        raise SystemExit(f"SHA-256 of {name} ({digest}) does not match MANIFEST.sha256")
    return digest


def corrigendum_text(text: str) -> str:
    """Definition 33's replacement text, from the corrigendum's text layer."""
    start = re.search(r"33\.\s*Pre-Existing Disease[^:]*:\s*", text)
    end = re.search(r"onwards\)", text)
    if not start or not end or end.end() <= start.end():
        raise SystemExit("could not find definition 33 in the corrigendum")
    body = re.sub(r"\s+", " ", text[start.end():end.end()]).strip()
    for bad, good in OCR_REPAIRS:
        body = body.replace(bad, good)
    return body


def main() -> None:
    import pymupdf

    data_root = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
    manual_tracked = ROOT / "data" / "manual" / "irdai"
    regs = data_root / "data" / "manual" / "irdai" / "regulations"
    pdf = regs / NAME
    digest = _checked(pdf, manual_tracked, NAME)
    cpdf = regs / CORRIGENDUM
    cdigest = _checked(cpdf, manual_tracked, CORRIGENDUM)
    doc = pymupdf.open(pdf)
    pages = [(n, doc[n - 1].get_text()) for n in range(FIRST_PAGE, LAST_PAGE + 1)]
    defs = parse_definitions(pages)
    if [d.number for d in defs] != list(range(1, EXPECTED + 1)):
        raise SystemExit(f"expected definitions 1..{EXPECTED}, got {[d.number for d in defs]}")
    ctext = "".join(p.get_text() for p in pymupdf.open(cpdf))
    defs[32] = replace(defs[32], text=corrigendum_text(ctext), amended_by={
        "reference": CORRIGENDUM_REF, "date": CORRIGENDUM_DATE, "file": CORRIGENDUM,
        "url": _url(manual_tracked, CORRIGENDUM), "sha256": cdigest,
        "ocr_repairs": [list(r) for r in OCR_REPAIRS]})
    STORE.write_text(json.dumps({
        "source": SOURCE, "file": NAME, "url": _url(manual_tracked), "sha256": digest,
        "retrieved": RETRIEVED, "pages": [FIRST_PAGE, LAST_PAGE],
        "command": "python scripts/extract_irdai_definitions.py",
        "definitions": [asdict(d) for d in defs],
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(defs)} definitions -> {STORE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
