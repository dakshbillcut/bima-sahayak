"""The household's basket of likely claims, priced from CGHS (ADVISOR.md section 2).

Each member gets the claims people of that age and sex are likely to make,
each priced from one row of the **CGHS 2020 rate list for Delhi/NCR**
(``data/reference/cghs__New_CGHS_rate_list_2020.csv``), NABH column, times the
user's **price level** (a multiple: private hospitals charge more than
government package rates). There is no city-tier adjustment: no tier rule is
on disk, and the price level is the user's own adjustment (ADVISOR.md 7.1).

The package price is split across bill heads with V0's ``BILL_SHAPE`` and the
room is added as days × the room rate. Nothing here is a forecast.

Weights for the expected cost a year come from NSS 75 Table A10
(``bima.advisor_data.hospitalisation_rate``), per member.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from .profile import ASSUMED_ROOM_RATE, Member, NeedsProfile

ROOT = Path(__file__).resolve().parents[3]
CGHS = ROOT / "data" / "reference" / "cghs__New_CGHS_rate_list_2020.csv"
CGHS_SOURCE = ("CGHS treatment procedure/investigation list (Delhi/NCR), 2020, "
               "NABH/NABL rates")
CGHS_FILE = "data/raw/reference/cghs__New CGHS rate list 2020.pdf"


@dataclass(frozen=True)
class Rule:
    """One row of ADVISOR.md section 2's table."""

    key: str
    name: str
    serial: int            # CGHS serial number
    expect: str            # the row's procedure name starts with this
    days: int
    diagnosis: str         # what the engine is told the admission is for
    min_age: int = 0
    max_age: int = 120
    female_only: bool = False
    needs_planned_child: bool = False
    is_maternity: bool = False
    is_day_care: bool = False


RULES: tuple[Rule, ...] = (
    Rule("hernia", "Hernia repair (hernioplasty), planned surgery", 428,
         "Inguinal Hernia - Hernioplasty", 3, "Inguinal hernia repair (hernioplasty)",
         min_age=18),
    Rule("appendix", "Appendix removal", 449, "Appendicectomy", 3, "Appendicectomy",
         max_age=17),
    Rule("cataract", "Cataract, day care", 156, "Phaco with foldable IOL", 1,
         "Cataract surgery (phaco with foldable IOL), day care", min_age=50,
         is_day_care=True),
    Rule("angioplasty", "Heart attack treated by angioplasty", 545,
         "Balloon coronary angioplasty/PTCA without VCD", 4,
         "Heart attack treated by balloon coronary angioplasty (PTCA)", min_age=45),
    Rule("normal_delivery", "Normal delivery", 611, "Normal delivery", 3,
         "Normal delivery (maternity)", min_age=18, max_age=45, female_only=True,
         needs_planned_child=True, is_maternity=True),
    Rule("caesarean", "Caesarean delivery", 614, "Cesarean Section", 4,
         "Caesarean delivery (maternity)", min_age=18, max_age=45, female_only=True,
         needs_planned_child=True, is_maternity=True),
)
BY_KEY = {r.key: r for r in RULES}


@dataclass(frozen=True)
class ScheduleRow:
    serial: int
    procedure: str
    nabh_rate: Decimal
    page: int

    def citation(self) -> dict:
        return {"source": CGHS_SOURCE, "file": CGHS_FILE, "page": self.page,
                "serial": self.serial, "row": self.procedure,
                "rate": float(self.nabh_rate), "column": "NABH/NABL rate",
                "year": "2020"}


_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])")


@lru_cache(maxsize=1)
def schedule() -> dict[int, ScheduleRow]:
    """The CGHS rows the basket uses, by serial. The NABH rate is the larger
    figure printed on the row (ADVISOR.md 7.1)."""
    out: dict[int, ScheduleRow] = {}
    wanted = {r.serial for r in RULES}
    with CGHS.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            try:
                serial = int(row["serial"])
            except (TypeError, ValueError):
                continue
            if serial not in wanted:
                continue
            figures = [Decimal(x) for x in (row["rate"], row["rate_secondary"]) if x]
            # The CSV put the non-NABH figure of some rows into the name.
            name = row["procedure"].strip()
            tail = _NUM.findall(name)
            if tail and name.endswith(tail[-1]):
                figures.append(Decimal(tail[-1]))
                name = name[: -len(tail[-1])].strip()
            out[serial] = ScheduleRow(serial, name, max(figures), int(row["page"]))
    return out


def _bill_shape():
    # Imported late: bima.api's package import pulls in the router.
    from ..api.estimate import BILL_SHAPE
    return BILL_SHAPE


@dataclass
class BasketClaim:
    rule: Rule
    member_index: int
    member: Member
    package_rate: Decimal          # CGHS NABH rate
    price_level: Decimal
    room_rate: Decimal
    lines: list[tuple[str, str, Decimal]]     # (head, label, rupees), room first
    citation: dict

    @property
    def bill(self) -> Decimal:
        return sum((a for _, _, a in self.lines), Decimal(0))

    def as_dict(self) -> dict:
        return {"key": self.rule.key, "name": self.rule.name,
                "member_index": self.member_index, "member_age": self.member.age,
                "member_relation": self.member.relation, "days": self.rule.days,
                "package_rate": float(self.package_rate),
                "price_level": float(self.price_level),
                "room_rate_per_day": float(self.room_rate), "bill": float(self.bill),
                "maternity": self.rule.is_maternity,
                "lines": [{"head": h, "label": label, "amount": float(a)}
                          for h, label, a in self.lines],
                "citation": self.citation}


@dataclass
class Basket:
    claims: list[BasketClaim]
    price_level: Decimal
    room_rate: Decimal
    notes: list[str] = field(default_factory=list)

    @property
    def total(self) -> Decimal:
        return sum((c.bill for c in self.claims), Decimal(0))


def claims_for(member: Member, plans_child: bool) -> list[Rule]:
    """The claims ADVISOR.md section 2 gives one member."""
    out = []
    for r in RULES:
        if not r.min_age <= member.age <= r.max_age:
            continue
        if r.female_only and member.sex != "female":
            continue
        if r.needs_planned_child and not plans_child:
            continue
        out.append(r)
    return out


def personal_basket(profile: NeedsProfile, *, price_level: Decimal,
                    room_rate: Decimal | None = None) -> Basket:
    """The household's basket at one price level and room rate.

    ``room_rate`` defaults to the profile's, else ₹5,000 (assumed)."""
    if price_level <= 0:
        raise ValueError("price_level must be positive")
    members = profile.members.value or []
    room = room_rate if room_rate is not None else (
        profile.room_rate.value if profile.room_rate.given else ASSUMED_ROOM_RATE)
    plans = bool(profile.plans_child.value) if profile.plans_child.given else False
    rows = schedule()
    shape = _bill_shape()
    claims: list[BasketClaim] = []
    notes: list[str] = []
    for i, m in enumerate(members):
        for r in claims_for(m, plans):
            row = rows[r.serial]
            cost = (row.nabh_rate * price_level).quantize(Decimal("1"))
            lines = [("room", f"Room rent ({r.days} day(s))", room * r.days)]
            for head, share, label in shape:
                amount = (cost * share).quantize(Decimal("1"))
                if amount > 0:
                    lines.append((head, label, amount))
            claims.append(BasketClaim(r, i, m, row.nabh_rate, price_level, room, lines,
                                      row.citation()))
    if plans and not any(c.rule.is_maternity for c in claims):
        notes.append("You plan a child, but no member is a woman aged 18 to 45 with her sex "
                     "given, so no delivery is in the basket.")
    return Basket(claims, price_level, room, notes)


def admission_rates(profile: NeedsProfile) -> list[dict]:
    """NSS 75 Table A10 admissions a year for each member, cited."""
    from ..advisor_data import hospitalisation_rate
    sector = profile.sector_value()
    out = []
    for i, m in enumerate(profile.members.value or []):
        r = hospitalisation_rate(m.age, sex=m.sex or "all", sector=sector)
        out.append({"member_index": i, "per_year": r.value / Decimal(1000),
                    "citation": r.as_dict()})
    return out
