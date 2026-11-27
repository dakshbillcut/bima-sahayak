"""A5 step 1: a letter as a .docx and a .pdf.

The export adds no words and loses none. Both formats are written with the
standard library, so these tests read each file back with something other
than the writer: ``zipfile`` plus an XML parser for the .docx, and PyMuPDF for
the .pdf where it is installed.
"""
from __future__ import annotations

import base64
import io
import re
import zipfile
from xml.etree import ElementTree

import pytest

from bima.api.router import dispatch
from bima.appeal import export

LETTER = """To the Grievance Redressal Officer
Demo General Insurance

Subject: short payment of claim DEMO-0001 under policy no.
DGI/2024/99887

The hospital billed Rs 2,52,000. You settled
Rs 96,000.

  - Rs 71,750 under clause 4.3: Proportionate deduction. (a) & <b> "quoted"

Yours faithfully,

[your name]

This letter is a draft to help you. It is not legal advice.
"""

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        root = ElementTree.fromstring(z.read("word/document.xml"))
    paragraphs = []
    for p in root.iter(f"{W}p"):
        paragraphs.append("".join(t.text or "" for t in p.iter(f"{W}t")))
    return "\n".join(paragraphs)


# ------------------------------------------------------------------- docx


def test_docx_is_a_valid_package_with_the_three_required_parts():
    data = export.to_docx(LETTER)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        names = set(z.namelist())
    assert {"[Content_Types].xml", "_rels/.rels", "word/document.xml"} <= names


def test_docx_carries_every_line_and_nothing_else():
    assert docx_text(export.to_docx(LETTER)) == LETTER.rstrip("\n")


def test_docx_keeps_indentation_and_markup_characters():
    text = docx_text(export.to_docx(LETTER))
    assert '  - Rs 71,750 under clause 4.3: Proportionate deduction. (a) & <b> "quoted"' in text


def test_docx_keeps_hindi_and_the_rupee_sign():
    text = "बीमा लोकपाल को\n₹1,48,275 देय है।"
    assert docx_text(export.to_docx(text)) == text


def test_docx_is_byte_for_byte_reproducible():
    assert export.to_docx(LETTER) == export.to_docx(LETTER)


# -------------------------------------------------------------------- pdf


def test_pdf_has_the_structure_a_reader_needs():
    data, unsupported = export.to_pdf(LETTER)
    assert unsupported == []
    assert data.startswith(b"%PDF-1.4")
    assert data.rstrip().endswith(b"%%EOF")
    # The cross-reference table must point at real objects.
    start = int(re.search(rb"startxref\s+(\d+)", data).group(1))
    assert data[start:start + 4] == b"xref"
    for offset in re.findall(rb"(\d{10}) 00000 n", data):
        assert re.match(rb"\d+ 0 obj", data[int(offset):int(offset) + 12])


def test_pdf_text_reads_back_the_same():
    pymupdf = pytest.importorskip("pymupdf")
    data, _ = export.to_pdf(LETTER)
    doc = pymupdf.open(stream=data, filetype="pdf")
    got = "\n".join(page.get_text() for page in doc)
    def squash(s):
        return re.sub(r"\s+", " ", s).strip()
    assert squash(got) == squash(LETTER)


def test_pdf_wraps_long_lines_without_losing_a_word():
    pymupdf = pytest.importorskip("pymupdf")
    long_line = " ".join(f"word{i}" for i in range(60))
    data, _ = export.to_pdf(long_line)
    doc = pymupdf.open(stream=data, filetype="pdf")
    got = " ".join(doc[0].get_text().split())
    assert got == long_line
    assert all(len(line) <= export.PDF_COLUMNS for line in export.wrap(long_line))


def test_pdf_starts_a_new_page_when_one_is_full():
    data, _ = export.to_pdf("\n".join(f"line {i}" for i in range(150)))
    assert data.count(b"/Type /Page ") == 3
    assert f"/Count {3}".encode() in data


def test_courier_fallback_writes_the_rupee_sign_as_rs_and_reports_what_it_cannot_print():
    """The built-in PDF fonts have no rupee sign and no Devanagari. In the
    Courier fallback (used when uharfbuzz is missing) the rupee sign becomes
    'Rs', which is what the templates print anyway. Anything else outside the
    font is replaced and *reported*, never dropped silently."""
    data, unsupported = export._to_pdf_courier("Payable: ₹1,48,275")
    assert unsupported == []
    assert b"Rs 1,48,275" in data

    data, unsupported = export._to_pdf_courier("बीमा लोकपाल")
    assert unsupported, "Devanagari cannot be printed and must be reported"


def test_courier_fallback_escapes_parentheses_and_backslashes():
    data, _ = export._to_pdf_courier(r"rule 14(3)(a) and a back\slash")
    assert rb"rule 14\(3\)\(a\) and a back\\slash" in data


def test_pdf_keeps_parentheses_and_backslashes():
    pymupdf = pytest.importorskip("pymupdf")
    data, _ = export.to_pdf(r"rule 14(3)(a) and a back\slash")
    got = pymupdf.open(stream=data, filetype="pdf")[0].get_text()
    assert r"rule 14(3)(a) and a back\slash" in got


# ------------------------------------------------------------ the endpoint

REQUEST = {
    "policy": {"sum_insured": 500000, "room_cap_pct": 2, "copay_pct": 0,
               "deductible": 0, "proportionate": True,
               "exclude_consumables": True},
    "claim": {"lines": [
        {"description": "Room rent, 6 days", "head": "room", "amount": 108000},
        {"description": "Surgery", "head": "procedure", "amount": 120000},
        {"description": "Consumables", "head": "consumables", "amount": 24000}],
        "admission_date": "2026-08-11", "discharge_date": "2026-08-17"},
    "insurer_paid": 96000, "insurer": "Demo General Insurance",
    "policy_no": "DGI/2024/99887", "settlement": "2026-09-02",
    "representation_sent": "2026-09-10", "insurer_reply": "rejected",
    "reply_received": "2026-09-20", "filing_on": "2026-10-22",
    "kind": "grievance",
}


@pytest.mark.parametrize("fmt,magic", [("docx", b"PK"), ("pdf", b"%PDF")])
def test_export_endpoint_returns_the_drafted_letter_as_a_file(fmt, magic):
    status, body = dispatch("POST", "/api/appeal/export", {**REQUEST, "format": fmt})
    assert status == 200, body
    data = base64.b64decode(body["content_base64"])
    assert data.startswith(magic)
    assert body["filename"].endswith(f".{fmt}")
    assert body["bytes"] == len(data)
    assert body["letter_source"] == "template"
    assert body["violations"] == []


def test_export_endpoint_exports_the_same_text_the_letter_endpoint_drafts():
    _, letter = dispatch("POST", "/api/appeal/letter", REQUEST)
    _, body = dispatch("POST", "/api/appeal/export", {**REQUEST, "format": "docx"})
    assert docx_text(base64.b64decode(body["content_base64"])) == \
        letter["letter"]["text"].rstrip("\n")


def test_an_edited_letter_is_exported_and_checked_against_the_fact_sheet():
    """The user may edit the draft. Their text is exported as written, and the
    fact lock's findings on it come back with the file: a figure they typed
    that is not in the fact sheet is named, not silently printed."""
    _, letter = dispatch("POST", "/api/appeal/letter", REQUEST)
    edited = letter["letter"]["text"].replace("Rs 96,000", "Rs 69,000")
    status, body = dispatch("POST", "/api/appeal/export",
                            {**REQUEST, "format": "docx", "edited_text": edited})
    assert status == 200, body
    assert "Rs 69,000" in docx_text(base64.b64decode(body["content_base64"]))
    assert body["letter_source"] == "edited by you"
    assert any("69" in str(v) for v in body["violations"])


def test_export_endpoint_rejects_an_unknown_format():
    status, body = dispatch("POST", "/api/appeal/export", {**REQUEST, "format": "odt"})
    assert status == 400
    assert "format" in body["error"]
