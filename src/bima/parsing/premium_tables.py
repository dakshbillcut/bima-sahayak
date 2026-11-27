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
#: Family-composition column headings: "1A", "2A 1C", "2A+2C", "Additional Child".
MEMBERS = re.compile(r"(?i)^(?:\d\s*[AC](?:\s*\+?\s*\d\s*[AC])*|additional(?:\s+child)?|child)$")
#: Deductible columns printed on one line before the age header:
#: "Deductible 100000 200000 300000".
DEDUCTIBLE_LINE = re.compile(r"(?i)^deductibles?\s*((?:[\d,]{5,}\s*){2,})$")
AFTER_AGE = re.compile(r"(?i)^(?:group|band|bands|/)$")


@dataclass
class Table:
    page: int
    index: int
    label: str
    tax_basis: str
    #: Sums insured when the columns are sums insured (most tables); else empty.
    sums_insured: list[int]
    #: Premiums per age row; None where the page prints "-", "NA" or "0"
    #: (a combination not offered).
    rows: list[tuple[str, list[int | None]]] = field(default_factory=list)
    skipped_rows: list[str] = field(default_factory=list)
    #: What the columns are: "sum_insured", "deductible" (a top-up's
    #: deductible at one sum insured) or "members" ("1A", "2A 1C" ...).
    column_kind: str = "sum_insured"
    #: Column headings as printed.
    columns: list[str] = field(default_factory=list)
    #: The one sum insured the table is for, when its columns are something else.
    fixed_sum_insured: int | None = None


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


def _columns(cells: list[str], i: int) -> tuple[str, list[str], list[int], int]:
    """Column headings for the age header at ``cells[i]``: kind, headings as
    printed, sums insured (for that kind only), and where the rows start."""
    # 1. Sums insured after the header, skipping words like "Sum Insured".
    j, sis, heads = i + 1, [], []
    while j < len(cells):
        v = _si(cells[j])
        if v is not None:
            sis.append(v)
            heads.append(cells[j])
        elif not SKIP_IN_HEADER.match(cells[j]) or sis:
            break
        j += 1
    if len(sis) >= 2:
        return "sum_insured", heads, sis, j
    # 2. Family compositions after the header ("1A | 2A | 2A 1C | Additional | Child").
    j, heads = i + 1, []
    while j < len(cells) and AFTER_AGE.match(cells[j]):
        j += 1
    while j < len(cells) and MEMBERS.match(cells[j]):
        if heads and heads[-1].lower() == "additional" and cells[j].lower() == "child":
            heads[-1] = "Additional Child"
        else:
            heads.append(cells[j])
        j += 1
    if len(heads) >= 2:
        return "members", heads, [], j
    # 3. Deductibles on the line before the header ("Deductible 100000 200000 ...").
    for back in (1, 2):
        m = DEDUCTIBLE_LINE.match(cells[i - back]) if i - back >= 0 else None
        if m:
            heads = m.group(1).split()
            j = i + 1
            while j < len(cells) and AFTER_AGE.match(cells[j]):
                j += 1
            return "deductible", heads, [], j
    return "sum_insured", [], [], i + 1


def _fixed_si(cells: list[str]) -> int | None:
    """The sum insured printed above a table whose columns are not sums insured."""
    for a, b in zip(cells, cells[1:], strict=False):
        if re.search(r"(?i)insured\s*$", a) and _si(b) is not None:
            return _si(b)
    return None


def tables_on_page(text: str, page: int, start_index: int = 0,
                   rejected: list | None = None) -> list[Table]:
    """Every premium table printed as text on one page.

    Dropped whole (27 Nov 2026): a table whose age bands repeat (two grids
    printed side by side read as one, rows interleaved), and a table whose
    "sum insured" columns repeat one value (year 1/2/3 premiums at one sum
    insured, not a sum-insured grid).
    ``rejected``, when given, collects ``(table, reason)`` for such tables.
    """
    cells = _cells(text)
    found: list[Table] = []
    last_end = 0
    i = 0
    while i < len(cells):
        if not HEADER.match(cells[i]):
            i += 1
            continue
        kind, columns, sis, j = _columns(cells, i)
        n = len(columns)
        if n < 2:
            i += 1
            continue
        label_cells = [c for c in cells[last_end:i] if not MONEY.match(c)][-6:]
        label = " | ".join(label_cells)
        tax = ("excluding GST" if EXCL_TAX.search(label) or EXCL_TAX.search(text) else
               "including GST" if INCL_TAX.search(label) else "unstated")
        t = Table(page=page, index=start_index + len(found), label=label, tax_basis=tax,
                  sums_insured=sis, column_kind=kind, columns=columns,
                  fixed_sum_insured=None if kind == "sum_insured" else _fixed_si(cells[last_end:i]))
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
        ages = [a for a, _ in t.rows]
        why = ("age bands repeat: two grids side by side read as one" if len(set(ages)) < len(ages) else
               "the same sum insured heads several columns, so they are not sums insured"
               if kind == "sum_insured" and len(set(sis)) < len(sis) else None)
        if len(t.rows) >= 3 and priced and why:
            if rejected is not None:
                rejected.append((t, why))
            i = k
            last_end = k
            continue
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
    """Cells priced against the grain, in the same row: a larger sum insured
    costing less, or a larger deductible costing more. Members: not checked."""
    sign = {"sum_insured": 1, "deductible": -1}.get(t.column_kind)
    if sign is None:
        return 0
    return sum(1 for _, ps in t.rows for a, b in zip(ps, ps[1:], strict=False)
               if a is not None and b is not None and (b - a) * sign < 0)
