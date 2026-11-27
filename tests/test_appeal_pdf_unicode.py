"""A5: the letter PDF prints the rupee sign and Devanagari (embedded fonts).

Each PDF is read back by a reader other than the writer (PyMuPDF, and pypdf
where it is installed). "Renders" is checked three ways: the shaper found a
real glyph for every character (no .notdef), the text extracts back exactly,
and the page has ink where the Hindi line is.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re

import pytest

from bima.api.router import dispatch
from bima.appeal import export, pdftext

pytestmark = pytest.mark.skipif(not pdftext.available()[0],
                                reason=pdftext.available()[1] or "fonts unavailable")

HINDI_LETTER = """सेवा में,
शिकायत निवारण अधिकारी
डेमो जनरल इंश्योरेंस

विषय: पॉलिसी संख्या DGI/2024/99887 के अंतर्गत दावा CL/2026/118822 का कम भुगतान

महोदय/महोदया,

अस्पताल का बिल ₹2,52,000 था। आपने ₹96,000 का भुगतान किया।
पॉलिसी के अनुसार ₹1,48,275 देय है, इसलिए ₹52,275 की कमी है।
आनुपातिक कटौती (क्लॉज़ 4.3) इस पॉलिसी में लागू नहीं होती।
कृपया बीमा लोकपाल नियम, 2017 के नियम 14(3)(a) के अनुसार 30 दिनों में उत्तर दें।

भवदीय,
[आपका नाम]
"""


def text_of(data: bytes) -> str:
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open(stream=data, filetype="pdf")
    return "\n".join(page.get_text() for page in doc)


def squash(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def test_the_rupee_sign_is_printed_as_itself():
    data, unsupported = export.to_pdf("Payable: ₹1,48,275 under clause 4.3")
    assert unsupported == []
    assert squash(text_of(data)) == "Payable: ₹1,48,275 under clause 4.3"


def test_the_rupee_sign_reads_back_with_a_second_reader():
    pypdf = pytest.importorskip("pypdf")
    import io
    data, _ = export.to_pdf("Payable: ₹1,48,275")
    got = pypdf.PdfReader(io.BytesIO(data)).pages[0].extract_text()
    assert "₹1,48,275" in got


def test_a_hindi_letter_reads_back_exactly():
    data, unsupported = export.to_pdf(HINDI_LETTER)
    assert unsupported == []
    assert squash(text_of(data)) == squash(HINDI_LETTER)


def test_a_hindi_letter_reads_back_with_a_second_reader():
    """pypdf has no shaping-aware layout and puts a space where a shaped
    cluster ends; the characters and their order must still be exact."""
    pypdf = pytest.importorskip("pypdf")
    import io
    data, _ = export.to_pdf(HINDI_LETTER)
    got = "".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(data)).pages)
    assert re.sub(r"\s+", "", got) == re.sub(r"\s+", "", HINDI_LETTER)


def test_every_character_of_the_hindi_letter_has_a_real_glyph():
    """Glyph 0 is .notdef, the empty box a font draws for a character it
    does not have. Not one may appear."""
    layout = pdftext._Layout()
    for line in layout.clean(HINDI_LETTER).split("\n"):
        for cluster in layout.clusters(line):
            assert all(g[0] != 0 for g in cluster.glyphs), cluster.text


def test_devanagari_is_shaped_not_mapped_character_by_character():
    """शि: the vowel sign ि is drawn before the consonant it follows, and क्ष
    is one conjunct glyph. A writer that printed characters in order, one
    glyph each, would get both wrong."""
    layout = pdftext._Layout()
    (shi,) = [c for c in layout.clusters("शि") if c.text == "शि"]
    assert len(shi.glyphs) == 2
    # The consonant is the second glyph drawn; the first is the vowel sign
    # (a width-matched variant of it, so not the nominal ि glyph).
    assert layout.deva.nominal.get(shi.glyphs[0][0]) != "श"
    assert layout.deva.nominal.get(shi.glyphs[1][0]) == "श"
    (ksha,) = [c for c in layout.clusters("क्ष") if c.text == "क्ष"]
    assert len(ksha.glyphs) == 1
    assert layout.deva.nominal.get(ksha.glyphs[0][0]) is None


def test_the_hindi_line_is_drawn_on_the_page():
    pymupdf = pytest.importorskip("pymupdf")
    data, _ = export.to_pdf("बीमा लोकपाल")
    pix = pymupdf.open(stream=data, filetype="pdf")[0].get_pixmap(dpi=72)
    dark = sum(1 for i in range(0, len(pix.samples), pix.n)
               if pix.samples[i] < 128)
    assert dark > 50, "the page is blank where the Hindi line should be"


def test_both_fonts_are_embedded_only_when_used():
    english, _ = export.to_pdf("Payable: ₹1,48,275")
    hindi, _ = export.to_pdf("देय ₹1,48,275")
    assert english.count(b"/FontFile2") == 1
    assert b"NotoSansDevanagari" not in english
    assert hindi.count(b"/FontFile2") == 2
    assert len(english) < 40_000, "an English letter should stay small"


def test_the_embedded_fonts_are_the_pinned_ones():
    record = json.loads((pdftext.FONT_DIR / "fonts.json").read_text(encoding="utf-8"))
    for name in (pdftext.LATIN_FONT, pdftext.DEVANAGARI_FONT):
        body = (pdftext.FONT_DIR / name).read_bytes()
        assert hashlib.sha256(body).hexdigest() == record["fonts"][name]["sha256"]
    assert (pdftext.FONT_DIR / "OFL.txt").read_text(encoding="utf-8").count(
        "SIL Open Font License") >= 1


def test_the_pdf_is_byte_for_byte_reproducible():
    assert export.to_pdf(HINDI_LETTER) == export.to_pdf(HINDI_LETTER)


def test_a_character_in_neither_font_is_reported_not_dropped():
    data, unsupported = export.to_pdf("Rs 100 中")       # a CJK character
    assert unsupported == ["中"]
    assert "Rs 100" in text_of(data)


def test_long_hindi_lines_wrap_without_losing_a_word():
    line = " ".join(["दावा", "कटौती", "प्रोफ़ेसर", "₹1,48,275"] * 30)
    data, _ = export.to_pdf(line)
    assert squash(text_of(data)) == line
    layout = pdftext._Layout()
    assert all(layout.width(w) <= pdftext.TEXT_WIDTH for w in layout.wrap(line))


def test_a_latin_letter_keeps_the_courier_page_length():
    data, _ = export.to_pdf("\n".join(f"line {i}" for i in range(150)))
    assert data.count(b"/Type /Page ") == 3


def test_the_courier_fallback_is_used_when_shaping_is_unavailable(monkeypatch):
    monkeypatch.setattr(pdftext, "available", lambda: (False, "no uharfbuzz"))
    data, unsupported = export.to_pdf("Payable: ₹1,48,275 बीमा")
    assert b"/Courier" in data
    assert b"Rs 1,48,275" in data
    assert unsupported
    assert export.pdf_font() == {"embedded": False, "font": "Courier (built in)",
                                 "reason": "no uharfbuzz"}


def test_the_export_endpoint_says_which_font_it_used():
    from .test_appeal_export import REQUEST
    status, body = dispatch("POST", "/api/appeal/export", {**REQUEST, "format": "pdf"})
    assert status == 200, body
    assert body["pdf_font"]["embedded"] is True
    assert body["note"] == ""
    text = text_of(base64.b64decode(body["content_base64"]))
    assert "Rs 96,000" in text


def test_an_edited_letter_in_hindi_exports_as_written():
    from .test_appeal_export import REQUEST
    _, letter = dispatch("POST", "/api/appeal/letter", REQUEST)
    edited = letter["letter"]["text"] + "\nकृपया शीघ्र उत्तर दें।\n"
    status, body = dispatch("POST", "/api/appeal/export",
                            {**REQUEST, "format": "pdf", "edited_text": edited})
    assert status == 200, body
    assert body["unsupported_characters"] == []
    assert "कृपया शीघ्र उत्तर दें।" in text_of(base64.b64decode(body["content_base64"]))
