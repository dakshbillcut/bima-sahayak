"""Extract the CGHS and PMJAY procedure rate tables to CSV.

These are the only reference prices available for checking whether a hospital
charge is reasonable. Without them, "is this bill inflated?" has no answer,
and package-rate disputes are a large share of cashless denials.

Neither document draws ruling lines around its cells, so ``pdfplumber``'s
table detection finds nothing useful in either. They then need **different**
strategies, because they emit their text differently:

**CGHS — row-major.** The text stream reads serial, name, rate, serial, name,
rate. ``extract`` walks it and uses the *serial number as the record
delimiter*: a bare integer continuing the running sequence opens a new row.
Anchoring on sequence rather than on position survives the column drift and
repeated page headers throughout these files.

**PMJAY — column-major.** The package master emits a whole column at a time:
page 39 yields serials 921-971 in one block, *then* the columns beside them.
Read in stream order that is 51 numbers followed by 51 names with no way to
pair them, and the row-major parser correctly returns zero. ``extract_pmjay``
therefore groups words by y-coordinate to rebuild the visual rows, then
anchors on the procedure code (``SB016A``), which appears once per procedure
with its rate on the same line.

The lesson generalises: stream order is not row order, and which extractor is
right is a property of the document, not of the library.
"""
from __future__ import annotations

import csv
import re
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "data" / "raw" / "reference"
OUT = ROOT / "data" / "reference"

#: Lines that are page furniture, not data.
NOISE = re.compile(
    r"(?i)^\s*(sr\.?\s*no|s\.?\s*no|page\s*\d+|cghs|nabh|nabl|rates?|"
    r"treatment\s+procedure|investigation\s+list|annexure|contd|"
    r"name\s+of\s+(the\s+)?(procedure|test)|hbp|package|code|specialit(y|ies))\b",
    re.I,
)

#: Below this, the file is a manual or summary rather than a rate schedule.
MIN_RATE_ROWS = 200

INT = re.compile(r"^\s*(\d{1,6})\s*$")
#: Rates carry thousands separators and stray decimals in places.
RATE = re.compile(r"^\s*(?:Rs\.?\s*)?([\d][\d,]*)(?:\.\d{1,2})?\s*$")


@dataclass
class RateRow:
    serial: int
    procedure: str
    rate: int | None
    rate_secondary: int | None
    source: str
    page: int


def _clean(name: str) -> str:
    name = re.sub(r"\s+", " ", name).strip(" .-–—")
    return name


def extract(path: Path, *, max_gap: int = 3) -> list[RateRow]:
    """Read one rate-list PDF into rows.

    ``max_gap`` allows the serial sequence to skip a little: these documents
    genuinely omit numbers here and there, and a strict +1 rule stops dead at
    the first gap.
    """
    import pymupdf

    doc = pymupdf.open(path)
    rows: list[RateRow] = []
    expected = 1
    pending_serial: int | None = None
    pending_name: list[str] = []
    pending_page = 1
    numbers_after_name: list[int] = []

    def flush() -> None:
        nonlocal pending_serial, pending_name, numbers_after_name
        if pending_serial is None:
            return
        name = _clean(" ".join(pending_name))
        if name:
            rows.append(RateRow(
                serial=pending_serial,
                procedure=name,
                rate=numbers_after_name[0] if numbers_after_name else None,
                # Many CGHS lists print NABH and non-NABH rates side by side.
                rate_secondary=numbers_after_name[1] if len(numbers_after_name) > 1 else None,
                source=path.name,
                page=pending_page,
            ))
        pending_serial = None
        pending_name = []
        numbers_after_name = []

    for page_no in range(doc.page_count):
        for raw_line in doc[page_no].get_text("text").splitlines():
            line = raw_line.strip()
            if not line or NOISE.match(line):
                continue

            as_int = INT.match(line)
            if as_int:
                value = int(as_int.group(1))
                # A bare integer that continues the sequence starts a new row.
                if expected <= value <= expected + max_gap and pending_name:
                    flush()
                    pending_serial = value
                    pending_page = page_no + 1
                    expected = value + 1
                    continue
                if pending_serial is None and value <= expected + max_gap:
                    pending_serial = value
                    pending_page = page_no + 1
                    expected = value + 1
                    continue
                # Otherwise it is a rate for the row being built.
                if pending_serial is not None:
                    numbers_after_name.append(value)
                continue

            rate = RATE.match(line)
            if rate and pending_serial is not None and pending_name:
                numbers_after_name.append(int(rate.group(1).replace(",", "")))
                continue

            if pending_serial is not None:
                pending_name.append(line)

    flush()
    doc.close()
    return rows


def extract_by_coordinates(path: Path, *, row_tolerance: float = 3.0) -> list[list[str]]:
    """Recover rows from a column-major PDF using word coordinates.

    The PMJAY package master emits its text column by column: page 39 yields
    serials 921 through 971 in a block, *then* the columns beside them. Reading
    the text stream in order therefore produces 51 numbers followed by 51
    names, with no way to pair them. The line-based extractor gets zero rows
    from it and is not wrong to — the information simply is not in the stream
    order.

    Grouping words by their y-coordinate reconstructs the visual rows, which
    is what the document means regardless of emission order.
    """
    import pymupdf

    doc = pymupdf.open(path)
    out: list[list[str]] = []
    for page_no in range(doc.page_count):
        words = doc[page_no].get_text("words")  # (x0, y0, x1, y1, word, ...)
        if not words:
            continue
        bands: dict[float, list[tuple[float, str]]] = {}
        for x0, y0, _x1, _y1, word, *_ in words:
            if not word.strip():
                continue
            # Snap to a band so words on the same visual line group together
            # despite sub-pixel baseline differences.
            key = round(y0 / row_tolerance) * row_tolerance
            bands.setdefault(key, []).append((x0, word))
        for key in sorted(bands):
            cells = [w for _, w in sorted(bands[key])]
            if cells:
                out.append([str(page_no + 1), *cells])
    doc.close()
    return out


#: PMJAY procedure codes: two letters for the specialty, three digits, and an
#: optional letter for the variant. SB016A, MC003, SC002B.
PMJAY_CODE = re.compile(r"^([A-Z]{2})(\d{3})([A-Z]?)$")


@dataclass
class PmjayRow:
    code: str
    specialty: str
    procedure: str
    rate: int | None
    page: int
    source: str


def extract_pmjay(path: Path, *, min_rate: int = 100) -> list[PmjayRow]:
    """Parse the PMJAY package master.

    Anchored on the procedure code rather than on row position. Cells in this
    document wrap across several visual lines, so "one line = one row" does
    not hold, but a code appears exactly once per procedure and the rate sits
    on the same visual line as its code.
    """
    rows: list[PmjayRow] = []
    seen: set[str] = set()

    for line in extract_by_coordinates(path):
        page, cells = int(line[0]), line[1:]
        code_at = next(
            (i for i, c in enumerate(cells) if PMJAY_CODE.match(c)), None
        )
        if code_at is None:
            continue
        code = cells[code_at]
        if code in seen:
            continue

        # The first plausible rupee figure after the code is the rate. NA and
        # small integers (counts, flags) are skipped by the floor.
        rate = None
        name_parts: list[str] = []
        for cell in cells[code_at + 1:]:
            digits = cell.replace(",", "")
            if digits.isdigit() and int(digits) >= min_rate:
                rate = int(digits)
                break
            if cell.isalpha() or "-" in cell or "(" in cell:
                name_parts.append(cell)

        # Specialty sits before the code, after the leading serial if present.
        before = [c for c in cells[:code_at] if not c.replace(",", "").isdigit()]
        specialty = " ".join(before[:-1]) if len(before) > 1 else (
            before[0] if before else "")

        seen.add(code)
        rows.append(PmjayRow(
            code=code,
            specialty=_clean(specialty),
            procedure=_clean(" ".join(name_parts)),
            rate=rate,
            page=page,
            source=path.name,
        ))
    return rows


def write_pmjay_csv(rows: list[PmjayRow], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["code", "specialty", "procedure", "rate", "page", "source"])
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))
    return path


def write_csv(rows: list[RateRow], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["serial", "procedure", "rate", "rate_secondary",
                            "source", "page"])
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))
    return path


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    # --- PMJAY: column-major, needs the coordinate route ------------------
    pmjay_masters = sorted(SRC.glob("pmjay__*aster*.pdf"))
    if pmjay_masters:
        print("PMJAY package master (coordinate-based)")
        print("-" * 74)
        for path in pmjay_masters:
            try:
                rows = extract_pmjay(path)
            except Exception as err:  # noqa: BLE001
                print(f"  {path.name[:48]:<50} ERROR {type(err).__name__}: {err}")
                continue
            priced = [r for r in rows if r.rate]
            median = sorted(r.rate for r in priced)[len(priced) // 2] if priced else 0
            out = write_pmjay_csv(rows, OUT / f"{path.stem.replace(' ', '_')[:60]}.csv")
            print(f"  {path.name[:48]:<50} {len(rows):>5} codes, "
                  f"{len(priced):>5} priced, median {median}")
            print(f"    -> {out}")
        print()

    # --- CGHS and the rest: row-major, line-based -------------------------
    targets = [p for p in sorted(SRC.glob("*.pdf")) if p not in pmjay_masters]
    if not targets:
        print(f"no PDFs in {SRC}; run scripts/fetch_rate_tables_wayback.py first")
        return

    print(f"{'file':<46} {'rows':>6} {'with rate':>10} {'median':>8}")
    print("-" * 74)
    summary = []
    for path in targets:
        try:
            rows = extract(path)
        except Exception as err:  # noqa: BLE001
            print(f"{path.name[:44]:<46} ERROR {type(err).__name__}: {err}")
            continue
        priced = [r for r in rows if r.rate]
        median = (sorted(r.rate for r in priced)[len(priced) // 2]
                  if priced else 0)
        # Most of these PDFs are manuals and summaries, not rate lists. A
        # handful of rows means the extractor found scattered numbers in
        # prose, and writing that as a reference table would put junk beside
        # the real ones.
        if len(priced) < MIN_RATE_ROWS:
            print(f"{path.name[:44]:<46} {len(rows):>6} {len(priced):>10} "
                  f"{median:>8}   not a rate list, skipped")
            continue

        print(f"{path.name[:44]:<46} {len(rows):>6} {len(priced):>10} {median:>8}")
        stem = path.stem.replace(" ", "_")[:60]
        out = write_csv(rows, OUT / f"{stem}.csv")
        summary.append((path.name, len(rows), len(priced), str(out)))

    print(f"\n  -> {OUT}")
    print("\n  Sanity checks before use: CGHS should be roughly 2,584 procedures")
    print("  and PMJAY HBP 2.0 roughly 1,592. A count far below that means the")
    print("  serial-sequence anchor broke somewhere and stopped early.")

    for name, n, priced, _ in summary:
        if n and priced / n < 0.5:
            print(f"  WARNING {name}: only {priced}/{n} rows carry a rate")


if __name__ == "__main__":
    main()
