"""Public data the advisor's personal claim basket is built from (B5, Track B).

Every number comes back with its source, table and page; nothing here is
estimated, adjusted or invented. Tools decide, the model explains: the
advisor's language model may phrase these, never change them.

What exists (16 Nov 2026):

* **How often people are admitted**: NSS 75th round (2017-18), Table A10:
  hospitalisations per 1,000 persons per year by age group, sex and
  rural/urban, excluding childbirth.
* **What an admission costs**: NSS 75th round, Table A16: average medical
  expenditure during the stay per case, by ailment category, public or private
  hospital, rural/urban, in **2017-18 rupees** (not inflated here; the year is
  returned with every figure so the screen can say so).
* **Premiums**: none yet. No document we hold carries an insurer's premium
  table (B5 survey); ``premium_rows()`` returns an empty list and says why.

Built by ``scripts/extract_nss75.py`` into ``data/reference/nss75_*.csv``.

    from bima.advisor_data import hospitalisation_rate, cost_per_case, household_basket
    hospitalisation_rate(52, sex="female", sector="urban")
    household_basket([(38, "male"), (36, "female"), (9, "male")], sector="urban")
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from decimal import Decimal
from functools import cache
from pathlib import Path

REF = Path(__file__).resolve().parents[2] / "data" / "reference"
PREMIUMS = Path(__file__).resolve().parents[2] / "data" / "premiums"
SECTORS = ("rural", "urban", "rural+urban")
SEXES = ("male", "female", "all")
HOSPITALS = ("public", "private", "all")
#: Age groups of Table A10, as (low, high inclusive, label).
AGE_GROUPS = ((0, 4, "0-4"), (5, 14, "5-14"), (15, 29, "15-29"), (30, 44, "30-44"),
              (45, 59, "45-59"), (60, 69, "60-69"), (70, 74, "70-74"), (75, 79, "75-79"),
              (80, 200, "80+"))


@dataclass(frozen=True)
class Cited:
    value: Decimal
    unit: str
    source: str
    table: str
    page: str
    note: str
    price_year: str | None = None

    def as_dict(self) -> dict:
        d = asdict(self)
        d["value"] = float(self.value)
        return d


@cache
def _rates() -> dict[tuple[str, str, str], dict]:
    with (REF / "nss75_hospitalisation_rates.csv").open(encoding="utf-8") as fh:
        return {(r["age_group"], r["sector"], r["sex"]): r for r in csv.DictReader(fh)}


@cache
def _costs() -> dict[tuple[str, str, str], dict]:
    with (REF / "nss75_cost_per_case.csv").open(encoding="utf-8") as fh:
        return {(r["ailment_category"], r["sector"], r["hospital"]): r for r in csv.DictReader(fh)}


def age_group(age: int) -> str:
    if age < 0:
        raise ValueError("age must be 0 or more")
    return next(label for lo, hi, label in AGE_GROUPS if lo <= age <= hi)


def _check(value: str, allowed: tuple[str, ...], name: str) -> None:
    if value not in allowed:
        raise ValueError(f"{name} must be one of {allowed}, got {value!r}")


def hospitalisation_rate(age: int, *, sex: str = "all", sector: str = "urban") -> Cited:
    """Admissions per 1,000 persons per year for someone of this age."""
    _check(sex, SEXES, "sex")
    _check(sector, SECTORS, "sector")
    r = _rates()[(age_group(age), sector, sex)]
    return Cited(Decimal(r["hospitalisations_per_1000_per_year"]), "per 1,000 persons per year",
                 r["source"], r["table"], r["page"],
                 f"age group {r['age_group']}, {sector}, {sex}; {r['note']}")


def ailment_categories() -> list[str]:
    return sorted({k[0] for k in _costs()})


def cost_per_case(category: str = "Any ailment", *, hospital: str = "private",
                  sector: str = "urban") -> Cited:
    """Average medical expenditure during the stay, per admission (2017-18 rupees)."""
    _check(hospital, HOSPITALS, "hospital")
    _check(sector, SECTORS, "sector")
    key = (category, sector, hospital)
    if key not in _costs():
        raise ValueError(f"unknown ailment category {category!r}; one of {ailment_categories()}")
    r = _costs()[key]
    return Cited(Decimal(r["rupees_per_case"]), "rupees per admission", r["source"], r["table"],
                 r["page"], f"{category}, {hospital} hospitals, {sector}; {r['note']}",
                 price_year=r["price_year"])


def household_basket(members: list[tuple[int, str]], *, sector: str = "urban",
                     hospital: str = "private") -> dict:
    """Expected admissions a year and their average cost, member by member.

    ``members`` is a list of (age, sex) with sex "male", "female" or "all".
    The cost per admission is the all-ailment average for the hospital type;
    it is in 2017-18 rupees and is not a forecast of anyone's bill. Use it to
    order policies by the user's own household, never as a promise.
    """
    cost = cost_per_case("Any ailment", hospital=hospital, sector=sector)
    rows, total_rate = [], Decimal(0)
    for age, sex in members:
        rate = hospitalisation_rate(age, sex=sex, sector=sector)
        expected = rate.value / Decimal(1000)
        total_rate += expected
        rows.append({"age": age, "sex": sex, "age_group": age_group(age),
                     "admissions_per_year": float(expected), "rate": rate.as_dict()})
    return {"members": rows,
            "expected_admissions_per_year": float(total_rate),
            "average_cost_per_admission": cost.as_dict(),
            "expected_cost_per_year_2017_18_rupees": float(
                (total_rate * cost.value).quantize(Decimal("1"))),
            "caveats": [
                "Rates and costs are 2017-18 national survey averages, excluding childbirth.",
                "Costs are in 2017-18 rupees and have not been adjusted to today's prices.",
                "An average household figure, not a prediction for this household.",
            ]}


def premium_rows() -> tuple[list[dict], str]:
    """Published premium-table rows, or none with the reason."""
    files = sorted(PREMIUMS.glob("*.csv")) if PREMIUMS.exists() else []
    if not files:
        return [], ("no insurer premium table has been collected yet: none of the documents "
                    "held prints one (B5 survey, 16 Nov 2026); premiums come from the "
                    "user or from insurers' own published tables, never from quote engines")
    rows = []
    for f in files:
        with f.open(encoding="utf-8") as fh:
            rows.extend(csv.DictReader(fh))
    return rows, f"{len(rows)} rows from {len(files)} published tables"
