"""Premium tables printed as text in insurers' own prospectuses (B5.2, 16 Nov 2026).

A table is an "Age" header, a run of sum-insured column headings, then rows of
an age label followed by exactly one premium per column. Text extraction gives
one cell per line, so the parser walks the page's lines:

    Age-Band | 50,000 | 100,000 | ... | 0-17 | 2,494 | 2,785 | ... | 18-35 | ...

The lines above the header up to the previous table (plan, city tier,
deductible, members, "Gross Premium excluding tax") are kept as the table's
label, verbatim. Nothing is inferred that the page does not print: the tax
basis is "excluding GST" only when the label or page says so, else "unstated".

Rows between the header and the first age row that are not ages ("Reserve
Benefit 5,000 ...") are skipped and counted. Tables whose rows do not line up
with the header are dropped whole, never partly read.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

#: An age label: "0-17", "18 - 35", "> 70", ">80", "91 Days -17 Year",
#: "60", "76+", "Up to 35", "36 to 45".
AGE_LABEL = re.compile(
    r"(?i)^(?:(?:[<>]=?|up\s*to|upto|above|below)\s*)?"
    r"\d{1,3}\s*(?:days?|d|months?|m|years?|yrs?|y)?\s*"
    r"(?:(?:-|–|to)\s*\d{1,3}\s*(?:years?|yrs?|y)?)?\s*(?:\+|and\s+above|&\s*above|years?)?$")
HEADER = re.compile(r"(?i)^age\b")
#: A sum-insured heading: 50,000 / 3,00,000 / 1,00,00,000 / 500000 / "5 Lakh" / "1 Cr".
SI_CELL = re.compile(r"(?i)^(?:rs\.?\s*|₹\s*|inr\s*)?(\d{1,3}(?:,\d{2,3})+|\d{5,9})$")
SI_WORDS = re.compile(r"(?i)^(\d+(?:\.\d+)?)\s*(lakhs?|lacs?|l|crores?|cr)$")
MONEY = re.compile(r"^(?:rs\.?\s*|₹\s*)?(\d{1,3}(?:,\d{2,3})+|\d{2,9})(?:\.\d{1,2})?$", re.I)
SKIP_IN_HEADER = re.compile(r"(?i)^(?:band|bands|sum\s*insured|insured|si|\(in\s*rs\.?\)|\(rs\.?\)|rs\.?|"
                            r"bands?\s*/?\s*sum|/\s*sum\s*insured|sum)$")
#: A cell for a combination the plan does not offer.
NOT_OFFERED = re.compile(r"(?i)^(?:-|–|—|na|n\.a\.?|not\s+available|0)$")
#: Indian grouping cut before its last digit ("10,00,00" + "0").
WRAPPED = re.compile(r"^\d{1,3}(?:,\d{2})*,\d{2}$")
EXCL_TAX = re.compile(r"(?i)excl(?:uding|usive\s+of|\.)?\s*(?:of\s+)?(?:gst|tax|service\s+tax)")
INCL_TAX = re.compile(r"(?i)inclusive\s+of\s+(?:gst|tax)|including\s+(?:gst|tax)")
UIN = re.compile(r"[A-Z]{3}[A-Z]{4}\d{5}V\d{6}")


@dataclass
class Table:
    page: int
    index: int
    label: str
    tax_basis: str
    sums_insured: list[int]
    #: Premiums per age row; None where the page prints "-", "NA" or "0"
    #: (a combination not offered).
    rows: list[tuple[str, list[int | None]]] = field(default_factory=list)
    skipped_rows: list[str] = field(default_factory=list)


def _int(s: str) -> int:
    return int(s.replace(",", "").split(".")[0])


def _si(tok: str) -> int | None:
    m = SI_CELL.match(tok)
    if m:
        v = _int(m.group(1))
        return v if v >= 10000 else None
    m = SI_WORDS.match(tok)
    if m:
        unit = 100000 if m.group(2).lower().startswith("l") else 10000000
        return int(float(m.group(1)) * unit)
    return None


def _cells(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # "400,000 450,000 500,000" on one line: split runs of numbers.
        parts = line.split()
        if len(parts) > 1 and all(MONEY.match(p) for p in parts):
            out.extend(parts)
        else:
            out.append(line)
    # A heading wrapped inside its cell: "10,00,00" then "0" on the next line.
    joined: list[str] = []
    for cell in out:
        if joined and WRAPPED.match(joined[-1]) and cell.isdigit() and len(cell) == 1:
            joined[-1] += cell
        else:
            joined.append(cell)
    return joined


def tables_on_page(text: str, page: int, start_index: int = 0) -> list[Table]:
    cells = _cells(text)
    found: list[Table] = []
    last_end = 0
    i = 0
    while i < len(cells):
        if not HEADER.match(cells[i]):
            i += 1
            continue
        # Column headings: sums insured, skipping words like "Sum Insured".
        j, sis = i + 1, []
        while j < len(cells):
            v = _si(cells[j])
            if v is not None:
                sis.append(v)
            elif not SKIP_IN_HEADER.match(cells[j]) or sis:
                break
            j += 1
        n = len(sis)
        if n < 2:
            i += 1
            continue
        label_cells = [c for c in cells[last_end:i] if not MONEY.match(c)][-6:]
        label = " | ".join(label_cells)
        tax = ("excluding GST" if EXCL_TAX.search(label) or EXCL_TAX.search(text) else
               "including GST" if INCL_TAX.search(label) else "unstated")
        t = Table(page=page, index=start_index + len(found), label=label, tax_basis=tax,
                  sums_insured=sis)
        k = j
        while k + n < len(cells) + 1:
            head, vals = cells[k], cells[k + 1: k + 1 + n]
            if len(vals) < n or not all(MONEY.match(v) or NOT_OFFERED.match(v) for v in vals):
                break
            if all(NOT_OFFERED.match(v) for v in vals) and not AGE_LABEL.match(head):
                break
            premiums = [None if NOT_OFFERED.match(v) else _int(MONEY.match(v).group(1))
                        for v in vals]
            if AGE_LABEL.match(head):
                t.rows.append((" ".join(head.split()), premiums))
            elif not t.rows:
                t.skipped_rows.append(head)
            else:
                break
            k += 1 + n
        priced = [p for _, ps in t.rows for p in ps if p is not None]
        if len(t.rows) >= 3 and priced and all(100 <= p <= 50_000_000 for p in priced):
            found.append(t)
            last_end = k
            i = k
        else:
            i += 1
    return found


def uin_on(text: str) -> str | None:
    m = UIN.search(re.sub(r"\s+", "", text).upper())
    return m.group(0) if m else None


def monotonic_breaks(t: Table) -> int:
    """Cells where a larger sum insured costs less than the one before, in the same row."""
    return sum(1 for _, ps in t.rows for a, b in zip(ps, ps[1:], strict=False)
               if a is not None and b is not None and b < a)
