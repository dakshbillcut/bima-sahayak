"""A7: every rule reference in ``bima.ulip.source`` is checked against the PDF.

Two kinds of check:

* always: each source's hash equals its line in the committed
  ``data/manual/irdai/MANIFEST.sha256``, and its URL is the one in
  ``SOURCES.txt`` (the draft had shortened URLs that were not the real ones);
* when the PDFs are on the machine (``data/manual/irdai/regulations/`` in this
  checkout or under ``BIMA_DATA_ROOT``): every quote is found, word for word,
  on the page it names, and the column headings of Annexure 1 Part A and
  Annexure 6 are on their pages.
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

import pytest

from bima.ulip import source

ROOT = Path(__file__).resolve().parents[1]
MANUAL = ROOT / "data" / "manual" / "irdai"


def _pdf_dir() -> Path | None:
    for base in (ROOT, Path(os.environ.get("BIMA_DATA_ROOT", ROOT))):
        d = base / "data" / "manual" / "irdai"
        if (d / source.SOURCES["life_products"]["file"]).exists():
            return d
    return None


PDFS = _pdf_dir()
needs_pdfs = pytest.mark.skipif(
    PDFS is None, reason="IRDAI PDFs not in this checkout (set BIMA_DATA_ROOT)")


def norm(text: str) -> str:
    """Compare words only: the PDFs break lines, hyphenate and use curly quotes."""
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return " ".join(re.sub(r"[^a-z0-9%]+", " ", text.lower()).split())


def test_hashes_match_the_committed_manifest():
    manifest = {}
    for line in (MANUAL / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 3 and len(parts[0]) == 64 and parts[1].isdigit():
            manifest[parts[-1]] = (parts[0], int(parts[1]))
    for key, s in source.SOURCES.items():
        assert manifest[s["file"]] == (s["sha256"], s["bytes"]), key


def test_urls_are_the_ones_the_files_came_from():
    for key in source.SOURCES:
        url = source.source_url(key)
        assert url and url.startswith("https://irdai.gov.in/documents/37343/"), key
    # The draft's shortened URL is not what SOURCES.txt records.
    assert "+-+English.pdf/56f5b93b" in source.source_url("life_products")


def test_retrieval_date_is_the_download_date():
    text = (MANUAL / "SOURCES.txt").read_text(encoding="utf-8")
    assert "2026-11-15" in text.splitlines()[1]
    assert all(s["retrieved"] == "2026-11-15" for s in source.SOURCES.values())


def test_the_two_scenarios_and_the_single_net_yield():
    assert source.GROSS_RATES_PCT == (4.0, 8.0)
    assert source.NET_YIELD_AT_PCT == 8.0
    assert "Currently such rate is 8% p.a." in source.REFS["54.7.1"]["quote"]


def test_part_a_has_fourteen_numbered_columns_in_two_blocks():
    nums = [c[0] for c in source.PART_A_COLUMNS]
    assert nums == list(range(1, 15))
    four = [c[1] for c in source.PART_A_COLUMNS if c[2] == 4.0]
    eight = [c[1] for c in source.PART_A_COLUMNS if c[2] == 8.0]
    assert four == eight and len(four) == 6


def test_cite_carries_reference_clause_page_and_quote():
    c = source.cite("lock_in")
    assert c["ref"] == "IRDAI/ACTL/MSTCIR/MISC/89/6/2024" and c["page"] == 4
    assert c["quote"].startswith("Lock-in period of 5 years")


@pytest.fixture(scope="module")
def docs():
    pymupdf = pytest.importorskip("pymupdf")
    return {k: pymupdf.open(PDFS / s["file"]) for k, s in source.SOURCES.items()}


@needs_pdfs
def test_pdf_bytes_match_the_recorded_hash():
    for key, s in source.SOURCES.items():
        data = (PDFS / s["file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == s["sha256"], key
        assert len(data) == s["bytes"], key


@needs_pdfs
def test_page_counts(docs):
    for key, s in source.SOURCES.items():
        assert len(docs[key]) == s["pages"], key


@needs_pdfs
@pytest.mark.parametrize("key", sorted(source.REFS))
def test_every_quote_is_on_the_page_it_names(docs, key):
    ref = source.REFS[key]
    page = docs[ref["doc"]][ref["page"] - 1].get_text()
    for part in ref["quote"].split("..."):           # an elision is marked "..."
        assert norm(part) in norm(page), f"{key}: not on page {ref['page']}"


@needs_pdfs
def test_annexure_1_part_a_headings_are_on_printed_page_161(docs):
    page = norm(docs["policyholders_interests"][160].get_text())
    for heading in ("Mortality", "Morbidity", "Other", "GST", "Fund at", "Surrender",
                    "Death", "At 4% p.a. Gross Investment Return",
                    "At 8% p.a. Gross Investment Return"):
        assert norm(heading) in page, heading


@needs_pdfs
def test_annexure_6_has_no_charge_columns(docs):
    page = norm(docs["policyholders_interests"][177].get_text())
    for heading in ("Survival", "Maturity", "Death", "surrender"):
        assert norm(heading) in page
    assert "mortality" not in page and "allocation" not in page


@needs_pdfs
def test_illustration_not_required_list_is_schedule_b_clause_3(docs):
    page = norm(docs["policyholders_interests"][157].get_text())
    for item in ("Regular Premium Pure term products", "Regular Premium Pure health products",
                 "Group term products", "Group credit life products",
                 "Group fund based products"):
        assert norm(item) in page
    assert len(source.ILLUSTRATION_NOT_REQUIRED) == 5


@needs_pdfs
def test_annexure_9_is_monthly_over_180_months(docs):
    text = norm(docs["policyholders_interests"][185].get_text()
                + docs["policyholders_interests"][186].get_text())
    assert "term 15 years" in text and "180" in text
    assert source.RIY_IS_MONTHLY
