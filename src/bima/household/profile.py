"""The household's needs profile (A1 advisor, step 2).

Every slot says where its value came from, and the screen prints that next to
it (plan, Part 1 rule 2; the same rule as ``bima.personal.policy.Provided``):

* ``user``: typed or picked in the profile form;
* ``chat``: read from what the user said in the conversation. Shown in the
  profile so the user can correct it;
* ``assumed``: a stated default (``ADVISOR.md`` section 2: the ₹5,000 room,
  urban NSS rates). Every assumed value is printed as an assumption;
* ``not_provided``: nothing yet.

The profile is the whole state of an advisor conversation. The server keeps
none: the screen sends the profile back with each turn, edited or not.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import ClassVar, Generic, Literal, TypeVar

from pydantic import BaseModel, Field, ValidationError, model_validator

T = TypeVar("T")

Source = Literal["user", "chat", "assumed", "not_provided"]
Criterion = Literal["lowest_out_of_pocket", "lowest_premium", "lowest_expected_out_of_pocket"]
CRITERIA: tuple[str, ...] = ("lowest_out_of_pocket", "lowest_premium",
                             "lowest_expected_out_of_pocket")
CRITERION_LABEL = {
    "lowest_out_of_pocket": "lowest out-of-pocket on your basket of claims",
    "lowest_premium": "lowest premium (only where a premium is known)",
    "lowest_expected_out_of_pocket": "lowest expected out-of-pocket a year",
}

#: ADVISOR.md section 2: the room when the user gives none (V1's standard
#: basket, 1% of ₹5,00,000), and the two rates the order is re-checked at.
ASSUMED_ROOM_RATE = Decimal(5000)
ROOM_SENSITIVITY = (Decimal(3000), Decimal(8000))
#: Price levels the report is computed at when the user gives none (owner, 18 Nov).
PRICE_LEVELS = (Decimal(1), Decimal(2), Decimal(3))

_LABELS = {"user": "you told us", "chat": "from what you said: check it",
           "assumed": "assumed", "not_provided": "not provided"}


class Slot(BaseModel, Generic[T]):
    value: T | None = None
    source: Source = "not_provided"
    note: str | None = None

    @property
    def given(self) -> bool:
        return self.source in ("user", "chat") and self.value is not None

    @property
    def label(self) -> str:
        return _LABELS[self.source if self.value is not None else "not_provided"]


class Member(BaseModel):
    age: int = Field(..., ge=0, le=120)
    sex: Literal["male", "female"] | None = None
    relation: str | None = None
    #: Optional age in days, for a baby: a child of 0 whole years is 0 to 364
    #: days old, so a minimum entry age in days ("91 days") can be checked
    #: only when this is given (otherwise the condition is "not stated").
    age_days: int | None = Field(None, ge=0, le=366 * 121)

    @model_validator(mode="after")
    def _days_match_years(self) -> Member:
        d = self.age_days
        if d is not None and not (365 * self.age <= d < 366 * (self.age + 1)):
            raise ValueError(f"age_days {d} does not match an age of {self.age} years")
        return self


class CurrentPolicy(BaseModel):
    """The policy held now, for porting (W4). Every field from the user."""

    doc_id: str
    continuous_months: int | None = Field(None, ge=0, le=1200)
    sum_insured: Decimal | None = Field(None, gt=0)
    renewal_date: date | None = None


class NeedsProfile(BaseModel):
    members: Slot[list[Member]] = Slot()
    #: The sum insured to compare policies at. Required: no default.
    sum_insured: Slot[Decimal] = Slot()
    #: NSS 75 sector for the admission rates. Urban when not given (assumed).
    sector: Slot[Literal["urban", "rural"]] = Slot()
    #: Recorded only. The CGHS list on disk is Delhi/NCR's and no city-tier
    #: rule is on disk (ADVISOR.md 7.1); the price level is the adjustment.
    city: Slot[str] = Slot()
    #: A multiple of the CGHS NABH rate: what the user's hospital charges.
    price_level: Slot[Decimal] = Slot()
    #: Rupees a day for a room at the hospital the user would use.
    room_rate: Slot[Decimal] = Slot()
    plans_child: Slot[bool] = Slot()
    planned_delivery: Slot[date] = Slot()
    requires_restoration: Slot[bool] = Slot()
    criterion: Slot[Criterion] = Slot()
    #: When the new policy would start; waiting periods run from it.
    start_date: Slot[date] = Slot()
    #: The user's own premium quotes, rupees a year, by library doc_id.
    premiums: Slot[dict[str, Decimal]] = Slot()
    current_policy: Slot[CurrentPolicy] = Slot()
    #: Shown with each policy's PED waiting period; never excludes a policy.
    pre_existing: Slot[list[str]] = Slot()

    #: Without these no fit report is computed; the conversation asks for them.
    REQUIRED: ClassVar[tuple[str, ...]] = ("members", "sum_insured")
    #: The order the conversation asks in, after the required ones.
    OPTIONAL_ORDER: ClassVar[tuple[str, ...]] = ("plans_child", "room_rate", "price_level",
                                       "criterion")

    def missing(self) -> list[str]:
        return [n for n in self.REQUIRED if not self._has(n)]

    def _has(self, name: str) -> bool:
        s: Slot = getattr(self, name)
        if s.source == "not_provided":
            return False
        if s.value is None:
            # Skipped by the user: the stated default is used. Never for a
            # required slot.
            return s.source == "assumed" and name not in self.REQUIRED
        return not (name == "members" and not s.value)

    def next_question(self) -> str | None:
        """The slot the conversation should ask about next, or None."""
        for n in (*self.REQUIRED, *self.OPTIONAL_ORDER):
            if not self._has(n):
                return n
        return None

    # The values the tools use, with the stated defaults.
    def criterion_value(self) -> str:
        return self.criterion.value if self._has("criterion") else "lowest_out_of_pocket"

    def sector_value(self) -> str:
        return self.sector.value if self._has("sector") else "urban"

    def table(self) -> list[dict]:
        """Every slot with its value and source, for the screen."""
        rows = []
        for name in type(self).model_fields:
            s: Slot = getattr(self, name)
            rows.append({"slot": name, "value": _plain(s.value) if s.value is not None else None,
                         "source": s.source if s.value is not None else "not_provided",
                         "source_label": s.label, "note": s.note,
                         "required": name in self.REQUIRED})
        return rows

    def as_dict(self) -> dict:
        return {name: {"value": _plain(getattr(self, name).value),
                       "source": getattr(self, name).source,
                       "note": getattr(self, name).note}
                for name in type(self).model_fields}


def _plain(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, BaseModel):
        d = v.model_dump()
        if isinstance(v, Member) and d.get("age_days") is None:
            d.pop("age_days")          # optional; left out when not given
        return {k: _plain(x) for k, x in d.items()}
    if isinstance(v, list):
        return [_plain(x) for x in v]
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    return v


class ProfileError(ValueError):
    """A profile payload that does not validate; the message names the slot."""


def from_payload(payload: dict | None) -> NeedsProfile:
    """A profile from JSON. A slot may be ``{"value", "source"?, "note"?}`` or a
    bare value, which counts as typed by the user."""
    data: dict = {}
    for name, raw in (payload or {}).items():
        if name not in NeedsProfile.model_fields:
            raise ProfileError(f"profile.{name}: not a profile slot; one of "
                               f"{sorted(NeedsProfile.model_fields)}")
        if raw is None:
            continue
        if isinstance(raw, dict) and "value" in raw and set(raw) <= {"value", "source", "note"}:
            slot = dict(raw)
            slot.setdefault("source", "user")
            if slot["value"] is None and slot["source"] != "assumed":
                slot["source"] = "not_provided"      # "assumed" + None: skipped
        else:
            slot = {"value": raw, "source": "user"}
        data[name] = slot
    try:
        return NeedsProfile.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"] if p != "value")
        raise ProfileError(f"profile.{where}: {first['msg']}") from exc
