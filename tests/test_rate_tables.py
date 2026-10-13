"""Tests for the CGHS and PMJAY rate-table extractors.

These produce the reference prices a bill is checked against, so a silent
off-by-one in the serial anchor or a misread rate propagates straight into
"this charge is unreasonable" advice.

The parsing helpers are tested directly; the PDF-reading paths are exercised
by the integration check at the bottom, which runs only when the corpus is
present.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from bima.reference.rate_tables import (
    MIN_RATE_ROWS,
    NOISE,
    PMJAY_CODE,
    RATE,
    _clean,
)

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "data" / "reference"


# ------------------------------------------------------------------ helpers


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("  Nerve   Biopsy  ", "Nerve Biopsy"),
        ("Brain Biopsy .", "Brain Biopsy"),
        ("- Lumbar Discectomy -", "Lumbar Discectomy"),
        ("Spasticity Surgery -  ", "Spasticity Surgery"),
    ],
)
def test_clean_normalises_whitespace_and_trailing_punctuation(raw, expected):
    assert _clean(raw) == expected


@pytest.mark.parametrize(
    "line",
    ["Sr. No.", "S.No", "Page 12", "CGHS TREATMENT PROCEDURE", "NABH Rates",
     "Investigation List", "Annexure I", "Name of the Procedure"],
)
def test_page_furniture_is_recognised_as_noise(line):
    assert NOISE.match(line)


@pytest.mark.parametrize(
    "line", ["Nerve Biopsy", "Brain Mapping", "Lumbar Discectomy",
             "Anterior Cervical Spine Surgery with fusion"],
)
def test_real_procedure_names_are_not_noise(line):
    assert not NOISE.match(line)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("6210", 6210),
        ("28,980", 28980),
        ("Rs. 20700", 20700),
        ("1,500.00", 1500),
    ],
)
def test_rate_parsing_handles_separators_and_prefixes(raw, expected):
    match = RATE.match(raw)
    assert match is not None
    assert int(match.group(1).replace(",", "")) == expected


@pytest.mark.parametrize("raw", ["NA", "", "Hard palate", "-"])
def test_non_rates_are_rejected(raw):
    assert RATE.match(raw) is None


# --------------------------------------------------------------- PMJAY codes


@pytest.mark.parametrize(
    "code,specialty",
    [("SB016A", "SB"), ("MC003", "MC"), ("SC002B", "SC"), ("ER001", "ER")],
)
def test_pmjay_codes_parse_into_specialty_and_number(code, specialty):
    match = PMJAY_CODE.match(code)
    assert match is not None
    assert match.group(1) == specialty


@pytest.mark.parametrize(
    "text",
    ["S1500008", "SB01", "SB0161AB", "sb016a", "20,000", "Palatectomy"],
)
def test_non_codes_do_not_match(text):
    """S1500008 is the *old* package number and must not be mistaken for a
    procedure code; matching it would pair every row with the wrong rate."""
    assert PMJAY_CODE.match(text) is None


# ------------------------------------------------- integration on real output


def _read_csv(path: Path) -> list[dict]:
    import csv

    return list(csv.DictReader(path.open(encoding="utf-8")))


@pytest.mark.skipif(
    not (REFERENCE / "pmjay__HBP-2.0-Package-master.csv").exists(),
    reason="PMJAY master not extracted; run python -m src.bima.reference.rate_tables",
)
def test_pmjay_master_has_about_the_documented_procedure_count():
    """HBP 2.0 documents ~1,592 procedures. A count far off that means the
    code anchor either missed rows or matched something it should not."""
    rows = _read_csv(REFERENCE / "pmjay__HBP-2.0-Package-master.csv")
    assert 1400 <= len(rows) <= 1800, f"got {len(rows)}"

    priced = [r for r in rows if r["rate"]]
    assert len(priced) / len(rows) > 0.8

    codes = [r["code"] for r in rows]
    assert len(codes) == len(set(codes)), "procedure codes must be unique"
    assert all(PMJAY_CODE.match(c) for c in codes)


@pytest.mark.skipif(
    not (REFERENCE / "cghs__New_CGHS_rate_list_2020.csv").exists(),
    reason="CGHS list not extracted; run python -m src.bima.reference.rate_tables",
)
def test_cghs_rates_are_plausible_rupee_amounts():
    rows = _read_csv(REFERENCE / "cghs__New_CGHS_rate_list_2020.csv")
    assert len(rows) > MIN_RATE_ROWS

    rates = [int(r["rate"]) for r in rows if r["rate"]]
    assert len(rates) / len(rows) > 0.9
    # A CGHS procedure rate below ~10 or above ~10 lakh is a parse error, not
    # a price: the list covers consultations through cardiac surgery.
    assert all(10 <= v <= 1_000_000 for v in rates[:200])

    serials = [int(r["serial"]) for r in rows]
    assert serials == sorted(serials), "serials must be monotonic"


@pytest.mark.skipif(
    not (REFERENCE / "cghs__New_CGHS_rate_list_2020.csv").exists(),
    reason="CGHS list not extracted",
)
def test_cghs_procedure_names_are_not_stray_numbers():
    """A common failure mode: the name column collects digits when the serial
    anchor slips, producing rows whose 'procedure' is '2014' or '1,500'."""
    rows = _read_csv(REFERENCE / "cghs__New_CGHS_rate_list_2020.csv")
    numeric_names = [r for r in rows if re.fullmatch(r"[\d,.\s]+", r["procedure"])]
    assert len(numeric_names) / len(rows) < 0.02
