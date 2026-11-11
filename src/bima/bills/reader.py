"""Get text out of an uploaded bill: pasted text, a PDF, or a photograph.

Three routes, tried in the order that loses least:

1. **Pasted text** is used as it is.
2. **A PDF with a text layer** is read with ``pdfplumber``.
3. **An image, or a scanned PDF page,** goes through OCR, and the OCR boxes
   are grouped into rows *after undoing the page's tilt*.

The tilt correction is the one finding of R7 that matters here. On synthetic
bills RapidOCR read the characters of a tilted scan well and the row grouping
then tore each line apart: fully-read bills went from 17 to 49 of 60 at the
poorest scan quality once rows were grouped along the median text slope
(``reports/R7_synthetic_bill_reading.md``; post-hoc there, the default here).
``rows_from_boxes`` is that grouping, with no OCR dependency of its own so it
can be tested without the engine installed.

**Which OCR engine.** R7 used RapidOCR 1.4.4 on CPU. Track B's B7 benchmark is
to say which reader is best; until it does this uses RapidOCR when it can be
imported (``BIMA_OCR_VENDOR`` may point at a directory holding it) and
otherwise says, in the response, that scans cannot be read on this machine and
asks for a text PDF or typed lines. Everything measured so far is on
synthetic images; nothing here has seen a real hospital bill.

Nothing is written to disk.
"""
from __future__ import annotations

import io
import math
import os
import sys
from dataclasses import dataclass, field
from statistics import median

MAX_PAGES = 12


@dataclass
class Reading:
    text: str = ""
    method: str = "none"            # text | pdf_text | ocr | none
    pages: int = 0
    skew_degrees: list[float] = field(default_factory=list)
    reason: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.text.strip())

    def as_dict(self) -> dict:
        return {"method": self.method, "pages": self.pages,
                "skew_degrees": [round(a, 2) for a in self.skew_degrees],
                "reason": self.reason, "characters": len(self.text)}


def skew_angle(boxes: list) -> float:
    """Median slope of the top edge of wide text boxes, in radians.

    ``boxes`` are RapidOCR's: ``(four corner points, text, score)``. Narrow
    boxes are ignored: their slope is mostly noise.
    """
    slopes = [math.atan2(b[1][1] - b[0][1], b[1][0] - b[0][0])
              for b, _text, _score in boxes if b[1][0] - b[0][0] > 100]
    return float(median(slopes)) if slopes else 0.0


def rows_from_boxes(boxes: list, deskew: bool = True) -> tuple[list[str], float]:
    """Group OCR boxes into text rows; returns ``(rows, skew in radians)``.

    With ``deskew`` the box centres are rotated by minus the page's skew
    first, so a tilted line stays one row across the page. Columns within a
    row are joined with two spaces, which is what the line reader expects
    between a description and its amount.
    """
    angle = skew_angle(boxes) if deskew else 0.0
    placed = []
    for box, text, _score in boxes:
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        y = -cx * math.sin(angle) + cy * math.cos(angle)
        x = min(xs) * math.cos(angle) + cy * math.sin(angle)
        h = (max(ys) - min(ys)) - abs(math.sin(angle)) * (max(xs) - min(xs))
        placed.append((y, x, max(h, 10.0), str(text)))
    placed.sort()
    rows: list[str] = []
    current: list[tuple[float, str]] = []
    centre = None
    for y, x, h, text in placed:
        if centre is None or abs(y - centre) <= max(h * 0.6, 8):
            current.append((x, text))
            centre = y if centre is None else (centre + y) / 2
        else:
            rows.append("  ".join(t for _, t in sorted(current)))
            current, centre = [(x, text)], y
    if current:
        rows.append("  ".join(t for _, t in sorted(current)))
    return rows, angle


_ENGINE = None


def _ocr_engine():
    """RapidOCR, or ``(None, reason)``. Loaded once."""
    global _ENGINE
    if _ENGINE is not None:
        return _ENGINE, ""
    vendor = os.environ.get("BIMA_OCR_VENDOR")
    if vendor and vendor not in sys.path:
        sys.path.insert(0, vendor)
    try:
        from rapidocr_onnxruntime import RapidOCR
    except Exception as exc:                                      # noqa: BLE001
        return None, (
            "a scanned bill needs the OCR engine (rapidocr-onnxruntime), which "
            f"is not installed on this machine ({type(exc).__name__}). Upload "
            "a PDF that has selectable text, paste the text, or type the lines.")
    _ENGINE = RapidOCR()
    return _ENGINE, ""


def _ocr_image(image) -> tuple[list[str], float] | tuple[None, str]:
    engine, reason = _ocr_engine()
    if engine is None:
        return None, reason
    import numpy as np
    result, _ = engine(np.asarray(image.convert("RGB")))
    return rows_from_boxes(list(result or []))


def read_document(*, text: str | None = None, data: bytes | None = None) -> Reading:
    """Text of a bill or a letter, by the gentlest route that works."""
    if text and text.strip():
        return Reading(text=text, method="text", pages=text.count("\f") + 1)
    if not data:
        return Reading(reason="nothing was uploaded: send text, a PDF or an image")

    if data[:5] == b"%PDF-":
        try:
            import pdfplumber
        except ImportError:
            return Reading(reason="reading a PDF needs the pdfplumber package, "
                                  "which is not installed; paste the text instead")
        try:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                pages = pdf.pages[:MAX_PAGES]
                texts = [(p.extract_text() or "") for p in pages]
                if any(t.strip() for t in texts):
                    return Reading(text="\f".join(texts), method="pdf_text",
                                   pages=len(pages))
                # A scan inside a PDF: render each page and OCR it.
                rows_all, skews = [], []
                for p in pages:
                    got = _ocr_image(p.to_image(resolution=200).original)
                    if got[0] is None:
                        return Reading(pages=len(pages), reason=got[1])
                    rows_all.append("\n".join(got[0]))
                    skews.append(math.degrees(got[1]))
                return Reading(text="\f".join(rows_all), method="ocr",
                               pages=len(pages), skew_degrees=skews)
        except Exception as exc:                                  # noqa: BLE001
            return Reading(reason=f"the PDF could not be read ({type(exc).__name__})")

    try:
        from PIL import Image
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception:                                             # noqa: BLE001
        return Reading(reason="the file is neither a PDF nor an image this "
                              "machine can open")
    got = _ocr_image(image)
    if got[0] is None:
        return Reading(pages=1, reason=got[1])
    return Reading(text="\n".join(got[0]), method="ocr", pages=1,
                   skew_degrees=[math.degrees(got[1])])
