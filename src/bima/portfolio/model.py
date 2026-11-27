"""A6: the household and the policies it holds.

Every personal value says where it came from, with A2's ``Provided``
(``schedule`` with the page, ``user``, or ``not_provided``). Nothing is
assumed silently: a value that was not given stays not given, and
``bima.portfolio.check`` says what it could not compute without it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Literal

from ..personal.policy import PersonalPolicy, Provided

PlanType = Literal["term", "ulip", "endowment", "whole_life", "money_back", "other"]
PLAN_TYPES: tuple[str, ...] = ("term", "ulip", "endowment", "whole_life", "money_back",
                               "other")
FREQUENCY = ("annual", "half_yearly", "quarterly", "monthly", "single")
#: Relations counted as dependants when the user does not say (a child is a
#: dependant; anyone else only when the user marks them).
DEPENDANT_RELATIONS = ("child", "son", "daughter", "dependent child")


@dataclass
class Person:
    age: int
    name: str | None = None
    sex: Literal["male", "female"] | None = None
    relation: str | None = None
    #: The user's own figure, rupees a year. Never estimated.
    annual_income: Decimal | None = None
    dependant: bool | None = None

    @property
    def label(self) -> str:
        who = self.name or (self.relation or "member").capitalize()
        return f"{who} ({self.age})"

    @property
    def is_dependant(self) -> bool:
        if self.dependant is not None:
            return self.dependant
        return (self.relation or "").lower() in DEPENDANT_RELATIONS


@dataclass
class HealthHolding:
    id: str
    #: ``library`` (picked or matched by UIN), ``wording`` (the user's own
    #: wording parsed in memory) or ``typed`` (only the values the user typed).
    source: Literal["library", "wording", "typed"]
    personal: PersonalPolicy | None
    covers: list[int]
    #: Indemnity policies are run through the engine. A benefit policy (a fixed
    #: sum on an event) is listed, never added to the rupee figures.
    kind: Literal["indemnity", "benefit"] = "indemnity"
    floater: Provided[bool] = field(default_factory=Provided)
    premium: Provided[Decimal] = field(default_factory=Provided)
    premium_frequency: Provided[str] = field(default_factory=Provided)
    label: str | None = None
    #: Why the policy cannot be run, when it cannot (never a guess).
    unreadable: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        if self.label:
            return self.label
        if self.personal is not None:
            s = self.personal.spec
            insurer = s.insurer.replace("_", " ").title() if "_" in s.insurer else s.insurer
            return s.product_name if insurer.lower() in s.product_name.lower() else                 f"{insurer} {s.product_name}".strip()
        return self.id


@dataclass
class LifeHolding:
    id: str
    life_assured: int | None
    insurer: Provided[str] = field(default_factory=Provided)
    product_name: Provided[str] = field(default_factory=Provided)
    uin: Provided[str] = field(default_factory=Provided)
    plan_type: Provided[str] = field(default_factory=Provided)
    sum_assured: Provided[Decimal] = field(default_factory=Provided)
    premium: Provided[Decimal] = field(default_factory=Provided)
    premium_frequency: Provided[str] = field(default_factory=Provided)
    start: Provided[date] = field(default_factory=Provided)
    end: Provided[date] = field(default_factory=Provided)
    next_due: Provided[date] = field(default_factory=Provided)
    policy_number: Provided[str] = field(default_factory=Provided)
    label: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        if self.label:
            return self.label
        parts = [p.value for p in (self.insurer, self.product_name) if p.given]
        return " ".join(parts) or self.id


@dataclass
class Household:
    members: list[Person]
    health: list[HealthHolding] = field(default_factory=list)
    life: list[LifeHolding] = field(default_factory=list)
    #: A multiple of the CGHS NABH rate (the advisor's price level).
    price_level: Provided[Decimal] = field(default_factory=Provided)
    room_rate: Provided[Decimal] = field(default_factory=Provided)
    plans_child: Provided[bool] = field(default_factory=Provided)
    #: Years of income the user wants life cover to replace: the user's own
    #: number. There is no default (no rule on disk states one).
    life_multiple: Provided[Decimal] = field(default_factory=Provided)
