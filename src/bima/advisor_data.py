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
* **Premiums**: tables printed as text in insurers' own prospectuses, from
  the 16 Nov polite crawl (HDFC ERGO so far; ``scripts/extract_premium_tables.py``
  into ``data/premiums/``). ``premium_rows()`` returns one row per printed cell
  with the document, page, the table's own label (plan, city tier, deductible,
  members) and its tax basis as printed. Never from quote engines.

Built by ``scripts/extract_nss75.py`` into ``data/reference/nss75_*.csv``.

    from bima.advisor_data import hospitalisation_rate, cost_per_case, household_basket
    hospitalisation_rate(52, sex="female", sector="urban")
    household_basket([(38, "male"), (36, "female"), (9, "male")], sector="urban")
"""
from __future__ import annotations

import csv
import re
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


def age_range(band: str) -> tuple[int, int] | None:
    """Years covered by an age-band label as printed: "18-35" -> (18, 35),
    ">80" -> (81, 120), "76+" -> (76, 120), "60" -> (60, 60),
    "91 Days -17 Year" -> (0, 17). None when the label cannot be read."""
    b = band.lower().replace("–", "-").strip()
    nums = [int(x) for x in re.findall(r"\d+", b)]
    if not nums:
        return None
    if "day" in b or "month" in b:
        return (0, nums[-1]) if len(nums) > 1 else (0, 0)
    if b.startswith(">"):
        return (nums[0] + (0 if b.startswith(">=") else 1), 120)
    if b.startswith("<") or b.startswith("up"):
        return (0, nums[0] - (0 if ("=" in b or b.startswith("up")) else 1))
    if b.endswith("+") or "above" in b:
        return (nums[0], 120)
    if len(nums) >= 2:
        return (nums[0], nums[1])
    return (nums[0], nums[0])


def premium_rows(*, uin: str | None = None, age: int | None = None,
                 sum_insured: int | None = None) -> tuple[list[dict], str]:
    """Published premium-table cells, optionally for one UIN, age and sum insured.

    Each row: insurer, uin, product, in_census, label (the table's own heading:
    plan, city tier, deductible, members, verbatim), tax_basis ("excluding GST"
    or "unstated", as printed), age_band, column (heading as printed),
    column_kind ("sum_insured", "deductible" or "members"), sum_insured (None
    when the table does not print one), deductible, members ("2A 1C"),
    premium (rupees a year, as printed), file, page, source_url,
    retrieved_utc, table_id.
    """
    tables_csv, cells_csv = PREMIUMS / "tables.csv", PREMIUMS / "cells.csv"
    if not (tables_csv.exists() and cells_csv.exists()):
        return [], ("no insurer premium table has been collected yet; premiums come from the "
                    "user or from insurers' own published tables, never from quote engines")
    with tables_csv.open(encoding="utf-8") as fh:
        tables = {r["table_id"]: r for r in csv.DictReader(fh)}
    keep = ("insurer", "uin", "product", "in_census", "label", "tax_basis", "file", "page",
            "source_url", "retrieved_utc")
    rows = []
    with cells_csv.open(encoding="utf-8") as fh:
        for c in csv.DictReader(fh):
            t = tables[c["table_id"]]
            if uin and t["uin"] != uin:
                continue
            if sum_insured is not None and (not c["sum_insured"]
                                            or int(c["sum_insured"]) != sum_insured):
                continue
            if age is not None:
                span = age_range(c["age_band"])
                if span is None or not span[0] <= age <= span[1]:
                    continue
            row = {k: t[k] for k in keep}
            row.update(table_id=c["table_id"], age_band=c["age_band"], column=c["column"],
                       column_kind=t["column_kind"],
                       sum_insured=int(c["sum_insured"]) if c["sum_insured"] else None,
                       deductible=int(c["deductible"]) if c["deductible"] else None,
                       members=c["members"] or None, premium=int(c["premium"]),
                       in_census=t["in_census"] == "True", page=int(t["page"]))
            rows.append(row)
    insurers = sorted({r["insurer"] for r in rows})
    return rows, (f"{len(rows)} printed premiums from {len({r['table_id'] for r in rows})} tables "
                  f"in insurers' own prospectuses ({', '.join(insurers) or 'none match'})")
