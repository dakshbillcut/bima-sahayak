"""A6: every rule ``bima.portfolio.rules`` quotes is on the page it names.

Always: the source's hash and size equal its line in the committed
``data/manual/irdai/MANIFEST.sha256``. When the PDF is on the machine (this
checkout or ``BIMA_DATA_ROOT``): each quote is found word for word on its page.
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

import pytest

from bima.portfolio import rules

ROOT = Path(__file__).resolve().parents[1]
MANUAL = ROOT / "data" / "manual" / "irdai"


def _pdf(key: str) -> Path | None:
    for base in (ROOT, Path(os.environ.get("BIMA_DATA_ROOT", ROOT))):
        p = base / "data" / "manual" / "irdai" / rules.SOURCES[key]["file"]
        if p.exists():
            return p
    return None


def norm(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'")
    return " ".join(re.sub(r"[^a-z0-9%]+", " ", text.lower()).split())


def test_hash_and_size_match_the_committed_manifest():
    manifest = {}
    for line in (MANUAL / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 3 and len(parts[0]) == 64 and parts[1].isdigit():
            manifest[parts[-1]] = (parts[0], int(parts[1]))
    for key, s in rules.SOURCES.items():
        assert manifest[s["file"]] == (s["sha256"], s["bytes"]), key


def test_every_quote_is_on_its_page():
    path = _pdf("health_business")
    if path is None:
        pytest.skip("IRDAI PDFs not in this checkout (set BIMA_DATA_ROOT)")
    pymupdf = pytest.importorskip("pymupdf")
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == rules.SOURCES["health_business"]["sha256"]
    doc = pymupdf.open(stream=data, filetype="pdf")
    assert doc.page_count == rules.SOURCES["health_business"]["pages"]
    for key, ref in rules.REFS.items():
        page = norm(doc[ref["page"] - 1].get_text("text"))
        assert norm(ref["quote"]) in page, key


def test_cite_carries_document_clause_page_and_quote():
    c = rules.cite("multiple_indemnity")
    assert c["ref"] == "IRDAI/HLT/CIR/PRO/84/5/2024" and c["page"] == 10
    assert c["quote"].startswith("A policyholder can file")
    assert c["file"].endswith("Master_Circular_on_Health_Insurance_Business_English.pdf")
