"""Reading an uploaded bill: the row grouping, with and without tilt.

The OCR engine itself is optional and is not needed here: ``rows_from_boxes``
takes OCR-shaped boxes, so the deskewing that R7 found decisive is tested with
boxes placed by arithmetic.
"""
from __future__ import annotations

import math

import pytest

from bima.bills.lines import parse_bill_text
from bima.bills.reader import read_document, rows_from_boxes, skew_angle

LINES = [("Room rent 3 days", "18,000.00"), ("Surgeon fees", "55,000.00"),
         ("Operation theatre charges", "22,000.00"), ("Pharmacy and medicines", "12,400.00"),
         ("Laboratory investigations", "6,300.00"), ("Total", "1,13,700.00")]


def boxes(degrees: float, line_gap: float = 34.0) -> list:
    """A page 1,100 px wide: description at x=60, amount at x=900, tilted."""
    a = math.radians(degrees)

    def rot(x: float, y: float) -> list[float]:
        return [x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)]

    out = []
    for i, (desc, amount) in enumerate(LINES):
        y = 100 + i * line_gap
        for x0, x1, text in ((60, 60 + 11 * len(desc), desc), (900, 1040, amount)):
            out.append(([rot(x0, y), rot(x1, y), rot(x1, y + 22), rot(x0, y + 22)],
                        text, 0.99))
    return out


def test_a_straight_page_groups_into_its_lines():
    rows, angle = rows_from_boxes(boxes(0.0))
    assert rows == [f"{d}  {a}" for d, a in LINES]
    assert angle == 0.0


@pytest.mark.parametrize("degrees", [1.5, 3.0, -3.0])
def test_a_tilted_page_keeps_each_line_together_once_deskewed(degrees):
    """At 3 degrees the amount column sits 44 px below its description, more
    than a line apart. Deskewed, every row is whole and the bill reconciles."""
    rows, angle = rows_from_boxes(boxes(degrees))
    assert rows == [f"{d}  {a}" for d, a in LINES]
    assert math.degrees(angle) == pytest.approx(degrees, abs=0.05)
    parsed = parse_bill_text("\n".join(rows))
    assert len(parsed.lines) == 5 and parsed.reconciliation()["status"] == "ok"


def test_without_deskewing_the_same_tilt_tears_the_lines_apart():
    """The failure R7 measured, in miniature: the reason deskew is the default."""
    rows, _ = rows_from_boxes(boxes(3.0), deskew=False)
    assert rows != [f"{d}  {a}" for d, a in LINES]
    parsed = parse_bill_text("\n".join(rows))
    assert parsed.reconciliation()["status"] != "ok" or len(parsed.lines) != 5


def test_skew_ignores_narrow_boxes():
    narrow = [([[0, 0], [40, 30], [40, 50], [0, 20]], "x", 0.9)]
    assert skew_angle(narrow) == 0.0


def test_pasted_text_is_used_as_it_is():
    r = read_document(text="Surgeon fees  55,000\n")
    assert (r.method, r.ok, r.pages) == ("text", True, 1)


def test_nothing_uploaded_says_so():
    r = read_document()
    assert not r.ok and "nothing was uploaded" in r.reason


def test_a_file_that_is_neither_pdf_nor_image_says_so():
    r = read_document(data=b"hello, this is a text file pretending")
    assert not r.ok and "neither a PDF nor an image" in r.reason


def test_an_image_without_the_ocr_engine_gives_a_reason_not_a_crash():
    """Runs both ways: with RapidOCR installed it reads the image; without, it
    must explain what to do instead."""
    import io

    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (200, 80), "white").save(buf, format="PNG")
    r = read_document(data=buf.getvalue())
    assert r.method in ("ocr", "none")
    if r.method == "none":
        assert "OCR engine" in r.reason and "paste the text" in r.reason
