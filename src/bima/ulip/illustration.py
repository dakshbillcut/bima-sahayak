"""A7 — a benefit illustration as data, whether parsed, typed in, or synthetic.

The shape follows the prescribed formats (``bima.ulip.source``): one row per
policy year, one block of rows per illustrated scenario (4% and 8% gross for
anything with non-guaranteed benefits; a single "guaranteed" block for a
non-par plan whose benefits are all fixed). Every rupee is the illustration's
own figure; nothing here is computed except the checks in :func:`problems`.

``source.kind`` says where the numbers came from and travels to the screen:
``parsed`` (read from the user's text or PDF), ``manual`` (typed into the
form), or ``synthetic`` (built by ``bima.ulip.synthetic`` for the demo and the
tests; not any real policy's figures).
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Row(BaseModel):
    year: int = Field(ge=1, le=100)
    premium: float | None = Field(None, description="annualised premium for the year (column 2)")
    mortality: float | None = Field(None, description="mortality and morbidity charges")
    other_charges: float | None = None
    gst: float | None = None
    fund_end: float | None = Field(None, description="fund at end of year (linked)")
    surrender: float | None = None
    death_benefit: float | None = None
    survival_benefit: float | None = Field(None, description="paid at the end of the year (non-linked)")
    maturity_benefit: float | None = None
    # Annexure 1 Part B detail, when the illustration has it.
    premium_allocation: float | None = None
    policy_admin: float | None = None
    guarantee: float | None = None
    fmc: float | None = None
    line: int | None = Field(None, description="line of the source text this row was read from")
    page: int | None = None


class Scenario(BaseModel):
    label: Literal["4%", "8%", "guaranteed"]
    gross_pct: float | None
    rows: list[Row]
    printed_net_yield_pct: float | None = Field(
        None, description="as printed; IRDAI has it only at 8% (clause 54.7.1)")

    @field_validator("rows")
    @classmethod
    def _years_in_order(cls, rows: list[Row]) -> list[Row]:
        years = [r.year for r in rows]
        if years != sorted(set(years)):
            raise ValueError("rows must be one per policy year, in order")
        return rows

    def row(self, year: int) -> Row | None:
        return next((r for r in self.rows if r.year == year), None)


class Source(BaseModel):
    kind: Literal["parsed", "manual", "synthetic"]
    file: str | None = None
    note: str | None = None
    #: True for a synthetic illustration however it arrived (built here, or
    #: parsed back from its rendered text, which carries a marker line).
    synthetic: bool = False


class Illustration(BaseModel):
    kind: Literal["linked", "non_linked"]
    participating: bool | None = None
    annexure: int | None = Field(None, description="Schedule B annexure number of the format")
    product_name: str | None = None
    insurer: str | None = None
    uin: str | None = None
    age: int | None = Field(None, ge=0, le=100)
    policy_term: int = Field(ge=1, le=100)
    premium_term: int = Field(ge=1, le=100)
    sum_assured: float | None = None
    annual_premium: float = Field(gt=0, description="annualised premium as illustrated")
    premium_paid_year1: float | None = Field(
        None, description="what the policyholder pays in year 1, with GST, if stated")
    premium_paid_later: float | None = Field(
        None, description="what the policyholder pays each later year, with GST, if stated")
    scenarios: list[Scenario]
    source: Source

    @field_validator("scenarios")
    @classmethod
    def _one_per_label(cls, sc: list[Scenario]) -> list[Scenario]:
        labels = [s.label for s in sc]
        if not labels or len(labels) != len(set(labels)):
            raise ValueError("one scenario per label (4%, 8%, guaranteed), at least one")
        return sc

    def scenario(self, label: str) -> Scenario | None:
        return next((s for s in self.scenarios if s.label == label), None)

    @property
    def synthetic(self) -> bool:
        return self.source.kind == "synthetic" or self.source.synthetic

    def outlays(self) -> list[float]:
        """What leaves the policyholder's pocket in each policy year.

        The premium the person states paying (with GST) wins over the
        illustration's annualised premium, which for non-linked plans excludes
        GST by the format's own note (Annexures 4 and 6). For linked plans GST
        is taken inside the fund (Part A column 5), so the premium is the outlay.
        """
        rows = {r.year: r for r in (self.scenarios[0].rows if self.scenarios else [])}
        out = []
        for k in range(1, self.premium_term + 1):
            if k == 1 and self.premium_paid_year1:
                out.append(float(self.premium_paid_year1))
            elif k > 1 and self.premium_paid_later:
                out.append(float(self.premium_paid_later))
            elif rows.get(k) and rows[k].premium:
                out.append(float(rows[k].premium))
            else:
                out.append(float(self.annual_premium))
        return out


def problems(ill: Illustration) -> list[str]:
    """Consistency checks a reader would make; each one becomes a warning."""
    out = []
    if ill.premium_term > ill.policy_term:
        out.append(f"premium term {ill.premium_term} is longer than the policy term {ill.policy_term}")
    for s in ill.scenarios:
        last = s.rows[-1].year if s.rows else 0
        if last < ill.policy_term:
            out.append(f"{s.label}: rows stop at year {last}, before the policy term "
                       f"({ill.policy_term}); the maturity value is not in the illustration")
        for r in s.rows:
            for name in ("fund_end", "surrender", "death_benefit", "maturity_benefit"):
                v = getattr(r, name)
                if v is not None and v < 0:
                    out.append(f"{s.label}, year {r.year}: {name} is negative ({v})")
        if s.printed_net_yield_pct is not None and s.label != "8%":
            out.append(f"{s.label}: a net yield is printed, but IRDAI requires one only at 8% "
                       "(Master Circular on Life Insurance Products, clause 54.7.1)")
    four, eight = ill.scenario("4%"), ill.scenario("8%")
    if four and eight and ill.kind == "linked":
        for r4 in four.rows:
            r8 = eight.row(r4.year)
            if r8 and r4.fund_end is not None and r8.fund_end is not None \
                    and r4.fund_end > r8.fund_end + 1:
                out.append(f"year {r4.year}: the fund at 4% ({inr(r4.fund_end)}) is above the "
                           f"fund at 8% ({inr(r8.fund_end)}); check the columns")
    return out


def inr(v: float | None) -> str:
    """Indian digit grouping, as illustrations print: 12,34,567."""
    if v is None:
        return "-"
    digits = str(abs(round(v)))
    if len(digits) > 3:
        head, parts = digits[:-3], [digits[-3:]]
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        digits = ",".join(parts)
    return ("-" if v < 0 else "") + digits
