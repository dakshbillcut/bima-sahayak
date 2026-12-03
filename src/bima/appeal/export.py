"""A drafted letter as a .docx or a .pdf, written with the standard library.

**Why no library.** The plan says to pick one small library and record why.
The choice recorded here is none for the .docx and almost none for the .pdf:
the laptop demo must run in a room with no internet, and a letter is plain
paragraphs.

* a .docx is a zip of three XML files, written here;
* a .pdf is a handful of objects and a cross-reference table, written here
  too, with two embedded fonts (`bima.appeal.pdftext`).

`python-docx` and `fpdf2` (which pulls in `fonttools` and Pillow) were the
candidates. Either becomes the right choice the day a letter needs a table or
a letterhead.

**The rupee sign and Hindi (A5, 27 Nov).** Built-in PDF fonts have neither.
The PDF now embeds Noto Sans and Noto Sans Devanagari (OFL 1.1, subset to 28
KB and 161 KB) and shapes the text with HarfBuzz (`uharfbuzz`, one wheel), so
"₹1,48,275" and a Hindi letter print as written and copy back out as text.
Only the shaping needs the extra package; if it is missing, `to_pdf` falls
back to the old writer below and says so (`pdf_font()`).

**The fallback, and its one limit.** Courier, a font every PDF reader has
built in, so nothing is embedded: Western European text only. The rupee sign
is written as "Rs" (the templates already print "Rs"). Any other character
outside the font is replaced with "?" and **returned in a list**, so the
caller can say "use the Word file for this letter" instead of shipping a
letter with holes. The .docx has no such limit. Courier, because it is
monospaced: every character is 600/1000 of the font size wide, so line
wrapping is exact arithmetic with no font-metrics table.

The export changes no words. `tests/test_appeal_export.py` reads both files
back with independent readers and compares the text.
"""
from __future__ import annotations

import io
import zipfile
from xml.sax.saxutils import escape

# ------------------------------------------------------------------- docx

_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '</Types>')

_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
    '</Relationships>')

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

#: A fixed timestamp, so the same letter always produces the same bytes.
_ZIP_DATE = (2026, 1, 1, 0, 0, 0)


def to_docx(text: str) -> bytes:
    """One paragraph per line of the letter, blank lines kept as blank
    paragraphs, leading spaces preserved."""
    paragraphs = []
    for line in text.rstrip("\n").split("\n"):
        run = (f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
               f'<w:sz w:val="22"/></w:rPr>'
               f'<w:t xml:space="preserve">{escape(line)}</w:t></w:r>'
               if line else "")
        paragraphs.append(
            '<w:p><w:pPr><w:spacing w:after="0" w:line="276" w:lineRule="auto"/>'
            f'</w:pPr>{run}</w:p>')
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{_W}"><w:body>{"".join(paragraphs)}'
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" '
        'w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
        '</w:body></w:document>')

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in (("[Content_Types].xml", _CONTENT_TYPES),
                           ("_rels/.rels", _RELS),
                           ("word/document.xml", document)):
            info = zipfile.ZipInfo(name, date_time=_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, body.encode("utf-8"))
    return buffer.getvalue()


# -------------------------------------------------------------------- pdf

PAGE_W, PAGE_H = 595, 842          # A4 in points
MARGIN = 60
FONT_SIZE = 10
LEADING = 13
CHAR_W = FONT_SIZE * 0.6           # Courier: every glyph is 600/1000 em
PDF_COLUMNS = int((PAGE_W - 2 * MARGIN) / CHAR_W)       # 79
PDF_ROWS = int((PAGE_H - 2 * MARGIN) / LEADING)         # 55


def wrap(line: str, width: int = PDF_COLUMNS) -> list[str]:
    """Break one line at spaces, keeping its indentation on continuation
    lines. A single word longer than the line is split, never dropped."""
    if len(line) <= width:
        return [line]
    indent = line[: len(line) - len(line.lstrip(" "))]
    hang = indent + ("    " if line.lstrip().startswith("- ") else "")
    out: list[str] = []
    current = indent
    for word in line.split():
        sep = " " if current.strip() else ""
        if len(current) + len(sep) + len(word) <= width:
            current += sep + word
            continue
        if current.strip():
            out.append(current)
            current = hang
        while len(current) + len(word) > width:
            room = width - len(current)
            out.append(current + word[:room])
            word = word[room:]
            current = hang
        current += word
    if current.strip():
        out.append(current)
    return out


def _printable(text: str) -> tuple[str, list[str]]:
    """Text the built-in font can print, and the characters it could not."""
    text = text.replace("₹", "Rs ").replace("Rs  ", "Rs ")
    text = text.replace("\t", "    ")
    unsupported: list[str] = []
    out = []
    for ch in text:
        if ch == "\n":
            out.append(ch)
            continue
        try:
            ch.encode("cp1252")
        except UnicodeEncodeError:
            if ch not in unsupported:
                unsupported.append(ch)
            out.append("?")
            continue
        out.append(ch if ch.isprintable() else " ")
    return "".join(out), unsupported


def _pdf_string(line: str) -> bytes:
    raw = line.encode("cp1252")
    return (raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(")
            .replace(b")", b"\\)"))


def pdf_font() -> dict:
    """Which PDF writer `to_pdf` will use, and why."""
    from . import pdftext
    ok, why = pdftext.available()
    if ok:
        return {"embedded": True, "font": "Noto Sans + Noto Sans Devanagari "
                "(embedded, OFL 1.1)", "reason": ""}
    return {"embedded": False, "font": "Courier (built in)", "reason": why}


def to_pdf(text: str) -> tuple[bytes, list[str]]:
    """The letter as A4 pages, with ₹ and Devanagari where the embedded-font
    writer can run, else in Courier.

    Returns ``(pdf bytes, characters that could not be printed)``.
    """
    from . import pdftext
    if pdftext.available()[0]:
        return pdftext.to_pdf(text)
    return _to_pdf_courier(text)


def _to_pdf_courier(text: str) -> tuple[bytes, list[str]]:
    """The letter as A4 pages of 10-point Courier (the fallback).

    Returns ``(pdf bytes, characters that could not be printed)``.
    """
    printable, unsupported = _printable(text.rstrip("\n"))
    lines: list[str] = []
    for line in printable.split("\n"):
        lines.extend(wrap(line))
    pages = [lines[i:i + PDF_ROWS] for i in range(0, len(lines), PDF_ROWS)] or [[]]

    objects: list[bytes] = []          # object n is objects[n - 1]
    n_pages = len(pages)
    font_id = 3
    first_page_id = 4
    kids = " ".join(f"{first_page_id + 2 * i} 0 R" for i in range(n_pages))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier "
                   b"/Encoding /WinAnsiEncoding >>")
    for i, page_lines in enumerate(pages):
        content_id = first_page_id + 2 * i + 1
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>".encode())
        stream = [b"BT", f"/F1 {FONT_SIZE} Tf".encode(),
                  f"{LEADING} TL".encode(),
                  f"{MARGIN} {PAGE_H - MARGIN - FONT_SIZE} Td".encode()]
        for line in page_lines:
            stream.append(b"(" + _pdf_string(line) + b") Tj T*")
        stream.append(b"ET")
        body = b"\n".join(stream)
        objects.append(b"<< /Length " + str(len(body)).encode() + b" >>\nstream\n"
                       + body + b"\nendstream")

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_at}\n%%EOF\n").encode()
    return bytes(out), unsupported


FORMATS = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}
