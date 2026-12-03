"""A7 — read a benefit illustration from text, in the prescribed layouts.

Rules, not a model. The parser knows the two layouts a user is most likely to
hold (``bima.ulip.source``):

* **Annexure 1, Part A** (linked life): rows of 14 numbers, columns 3 to 8 at
  4% and 9 to 14 at 8%;
* **Annexure 6** (non-linked non-par life): rows of 9 numbers, every benefit
  guaranteed.

A row is a line that starts with a policy year and carries exactly the
layout's number of numeric cells; "-" is read as a blank. Header fields are
read from "Label: value" lines. Anything it cannot read is listed in
``unread`` with the reason; it never fills a gap. The result goes to the user
as a table to check before anything is computed (the screen's confirm step),
and each row keeps the line and page it came from.

Annexure 4 (par) puts guaranteed and non-guaranteed benefits in 19 columns
whose use varies by product; it is not parsed and the user is sent to the
form, which says so.
"""
from __future__ import annotations

import re

from .illustration import Illustration, Row, Scenario, Source, problems
from .synthetic import MARKER

NUM = re.compile(r"^-?\d{1,3}(?:,\d{2,3})*(?:\.\d+)?$|^-?\d+(?:\.\d+)?$")
UIN = re.compile(r"\b(\d{3}[LN]\d{3}V\d{2})\b", re.I)


def _num(tok: str) -> float | None | str:
    tok = tok.strip().strip("₹").replace("Rs.", "")
    if tok in {"-", "–", "—", "NA", "N.A.", "nil", "Nil"}:
        return None
    if NUM.match(tok):
        return float(tok.replace(",", ""))
    return "bad"


def _money(text: str, label: str) -> float | None:
    m = re.search(label + r"\s*[:\-]?\s*(?:Rs\.?|₹|INR)?\s*([\d,]+(?:\.\d+)?)", text, re.I)
    return float(m.group(1).replace(",", "")) if m else None


def _int(text: str, label: str) -> int | None:
    m = re.search(label + r"\s*[:\-]?\s*(\d{1,3})\b", text, re.I)
    return int(m.group(1)) if m else None


def _rows(text: str, width: int) -> tuple[list[tuple[int, int, list]], list[str]]:
    """(line number, page, cells) for every line that looks like a table row."""
    out, skipped, page = [], [], 1
    # Not splitlines(): it also splits on the form feed that marks a new page.
    for n, line in enumerate(text.replace("\r\n", "\n").split("\n"), start=1):
        page += line.count("\f")
        toks = line.replace("\f", " ").split()
        if not toks or not toks[0].isdigit():
            continue
        cells = [_num(t) for t in toks]
        if "bad" in cells:
            continue
        if len(cells) == width and 1 <= int(cells[0]) <= 100:
            out.append((n, page, cells))
        elif len(cells) > 3 and 1 <= int(cells[0]) <= 100 and len(cells) != width:
            skipped.append(f"line {n}: {len(cells)} numbers, expected {width}")
    # The column-number line "1 2 3 ... 14" is a heading, not policy year 1.
    out = [r for r in out if [c for c in r[2]] != [float(i) for i in range(1, width + 1)]]
    return out, skipped


def detect(text: str) -> int | None:
    t = text.lower()
    if re.search(r"annexure\s*1\b", t) or ("part a" in t and "gross investment return" in t):
        return 1
    if re.search(r"annexure\s*6\b", t) or ("non par" in t.replace("-", " ") and "guaranteed" in t):
        return 6
    if re.search(r"annexure\s*4\b", t):
        return 4
    return None


def parse_text(text: str, *, file: str | None = None) -> dict:
    """Returns ``{"illustration": ... | None, "unread": [...], "warnings": [...], "layout": n}``."""
    layout = detect(text)
    unread: list[str] = []
    if layout not in (1, 6):
        reason = ("Annexure 4 (participating plans) is not read automatically: its 19 columns "
                  "vary by product. Enter the figures in the form.") if layout == 4 else (
            "This does not look like an IRDAI benefit illustration (Annexure 1 or 6 layout). "
            "Enter the figures in the form.")
        return {"illustration": None, "layout": layout, "unread": [reason], "warnings": []}

    head = {
        "product_name": (re.search(r"Name of the Product\s*:\s*(.+)", text, re.I) or [None, None])[1],
        "uin": (UIN.search(text) or [None, None])[1],
        "age": _int(text, r"(?<![A-Za-z])Age"),
        "sum_assured": _money(text, r"Sum assured"),
        "annual_premium": _money(text, r"Amount of Instalment premium"),
    }
    m = re.search(r"Policy Term\s*&\s*Premium Payment Term\s*:\s*(\d+)\D+(\d+)", text, re.I)
    if m:
        term, ppt = int(m.group(1)), int(m.group(2))
    else:
        term, ppt = _int(text, r"Policy term"), _int(text, r"Premium Payment Term")
    ny = re.search(r"Net Yield\s*:?\s*(\d+(?:\.\d+)?)\s*%", text, re.I)

    if layout == 1:
        rows, skipped = _rows(text, 14)
        r4, r8 = [], []
        for n, page, c in rows:
            common = {"year": int(c[0]), "premium": c[1], "line": n, "page": page}
            r4.append(Row(**common, mortality=c[2], other_charges=c[3], gst=c[4],
                          fund_end=c[5], surrender=c[6], death_benefit=c[7]))
            r8.append(Row(**common, mortality=c[8], other_charges=c[9], gst=c[10],
                          fund_end=c[11], surrender=c[12], death_benefit=c[13]))
        scenarios = [Scenario(label="4%", gross_pct=4.0, rows=r4),
                     Scenario(label="8%", gross_pct=8.0, rows=r8,
                              printed_net_yield_pct=float(ny.group(1)) if ny else None)]
        if not ny:
            unread.append("net yield at 8%: not found in the text")
    else:
        rows, skipped = _rows(text, 9)
        g = [Row(year=int(c[0]), premium=c[1], survival_benefit=c[2], maturity_benefit=c[4],
                 death_benefit=c[5], surrender=c[8] if c[8] is not None else c[6],
                 line=n, page=page) for n, page, c in rows]
        scenarios = [Scenario(label="guaranteed", gross_pct=None, rows=g)]

    unread += skipped
    if not rows:
        unread.append("no table rows with the layout's number of columns were found")
    if term is None and rows:
        term = int(rows[-1][2][0])
        unread.append("policy term: not found; taken as the last year in the table")
    if ppt is None and rows:
        ppt = sum(1 for _, _, c in rows if c[1])
        unread.append("premium payment term: not found; taken as the years with a premium")
    if head["annual_premium"] is None and rows and rows[0][2][1]:
        head["annual_premium"] = rows[0][2][1]
        unread.append("instalment premium: not found; taken from year 1 of the table")
    for k in ("product_name", "uin", "age", "sum_assured"):
        if head[k] is None:
            unread.append(f"{k.replace('_', ' ')}: not found in the text")
    if not rows or not term or not ppt or not head["annual_premium"]:
        return {"illustration": None, "layout": layout, "unread": unread, "warnings": []}

    ill = Illustration(
        kind="linked" if layout == 1 else "non_linked",
        participating=None if layout == 1 else False, annexure=layout,
        product_name=(head["product_name"] or "").strip() or None, uin=head["uin"],
        age=head["age"], policy_term=term, premium_term=ppt, sum_assured=head["sum_assured"],
        annual_premium=head["annual_premium"], scenarios=scenarios,
        source=Source(kind="parsed", file=file, synthetic=MARKER in text,
                      note=("read from a synthetic illustration's text; not a real policy"
                            if MARKER in text else None)))
    return {"illustration": ill, "layout": layout, "unread": unread, "warnings": problems(ill)}


def pdf_text(data: bytes) -> tuple[str | None, str | None]:
    """Text of a PDF with a form feed between pages, or (None, reason)."""
    try:
        import pymupdf
    except ImportError:
        return None, ("reading a PDF needs PyMuPDF, which the laptop demo does not install; "
                      "paste the illustration's text or use the form")
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:                                   # noqa: BLE001
        return None, f"not a readable PDF ({type(exc).__name__})"
    text = "\f".join(_layout_lines(p) for p in doc)
    if not text.strip():
        return None, "the PDF has no text layer (a scan); use the form"
    return text, None


def _layout_lines(page) -> str:
    """Rebuild a page's lines from word positions, so a table row is one line.

    A PDF stores a table as separate pieces of text; reading it in stream
    order puts each cell on its own line. Words whose vertical centres are
    within 3 points are one line, read left to right.
    """
    words = sorted(page.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines: list[list] = []
    for w in words:
        mid = (w[1] + w[3]) / 2
        if lines and abs(lines[-1][0] - mid) <= 3:
            lines[-1][1].append(w)
        else:
            lines.append([mid, [w]])
    return "\n".join(" ".join(x[4] for x in sorted(ws, key=lambda w: w[0])) for _, ws in lines)
