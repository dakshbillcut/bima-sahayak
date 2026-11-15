"""LifeSpec: what a life insurance policy document says, each value with its source.

Built for the advisor (A1) and the ULIP / endowment true-cost check (A7). Same
convention as ``PolicySpec``: every field is ``Sourced`` (value, page, quote),
and a field the document does not state is absent with the reason, never
guessed. Parsed from the policy documents IRDAI requires life insurers to
publish (``bima.parsing.life_spec``).
"""
from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field

from .provenance import Sourced


class LifeCharges(BaseModel):
    """ULIP charges as the document states them (absent for non-linked plans)."""

    fund_management_pct_pa: Sourced[Decimal | None]
    premium_allocation: Sourced[bool | None]
    policy_administration: Sourced[bool | None]
    mortality: Sourced[bool | None]
    discontinuance: Sourced[bool | None]


class LifeSpec(BaseModel):
    insurer_reg: str | None = Field(None, description="IRDAI registration number (first 3 digits of the UIN)")
    product_name: str
    uin: str | None = None
    doc_id: str
    #: From the IRDAI classification line ("Individual, Non Linked, Non-Participating, ...").
    individual: Sourced[bool | None]
    linked: Sourced[bool | None]
    participating: Sourced[bool | None]
    plan_kind: Sourced[str | None] = Field(
        description="term | savings | annuity | pension | health | rider | other, from the classification line")
    is_rider: bool = False
    free_look_days: Sourced[int | None]
    grace_period_days: Sourced[int | None]
    surrender_after_years: Sourced[int | None] = Field(
        description="full policy years of premiums after which a surrender value is acquired")
    revival_years: Sourced[int | None]
    policy_loan: Sourced[bool | None]
    charges: LifeCharges
