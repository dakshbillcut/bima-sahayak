"""PolicySpec v1.

The machine-readable form of a health policy. This is the interface between
document understanding (hard, error-prone) and claim adjudication
(deterministic, provably correct). Everything the claims engine needs must be
here, and nothing here may exist without provenance.

A PolicySpec is assembled from **two** documents, not one. This was measured,
not assumed (see docs/STATUS.md):

    CIS / wording      the RULES. Room cap basis ("1% of sum insured per
                       day"), co-pay percentage, waiting periods,
                       proportionate-deduction clause, exclusions.
    Policy Schedule /  the INSTANCE VALUES. Sum insured, policy period,
    Certificate of     insured members, the deductible actually chosen.
    Insurance

The IRDAI-mandated Customer Information Sheet is still the right first parse
target for the rules: it is a fixed tabular template and parses far more
reliably than a 66-page wording. But it is a *product* template, issued per
product with placeholders, not a *policy* document. Across 77 real health CIS
its sum-insured row most often reads "Kindly refer to Your Policy schedule" or
leaves "Individual Sum Insured (SI): Rs. ____" blank.

So ``sum_insured`` being absent from a CIS-derived spec is correct behaviour,
not an extraction failure, and the two cases must not be conflated. The
schedule is also the document a real claimant actually holds.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import ClassVar, Literal

from pydantic import BaseModel, Field

from .provenance import Sourced


class Money(BaseModel):
    """Rupee amount. Decimal, never float: this is money."""

    amount: Decimal = Field(..., ge=0)
    currency: str = "INR"

    model_config = {"frozen": True}

    def __str__(self) -> str:
        return f"INR {self.amount:,.2f}"


class LimitBasis(str, Enum):
    """How a monetary cap is expressed."""

    ABSOLUTE = "absolute"                # flat rupee cap
    PCT_SUM_INSURED = "pct_sum_insured"  # e.g. 1% of SI per day
    PCT_CLAIM = "pct_claim"
    NO_LIMIT = "no_limit"


class Limit(BaseModel):
    """A monetary cap, per-day or per-event."""

    basis: LimitBasis
    amount: Decimal | None = Field(None, ge=0, description="Rupees when basis is ABSOLUTE")
    percent: Decimal | None = Field(None, ge=0, le=100, description="Percent when basis is PCT_*")
    per: str = Field("day", description="day | event | policy_year | hospitalisation")

    def resolve(
        self, sum_insured: Decimal | None, claim_amount: Decimal | None = None
    ) -> Decimal | None:
        """Return the rupee cap, or None when uncapped or unresolvable.

        ``sum_insured=None`` means the schedule that would state it was not
        available. A percent-of-SI cap is then *unresolvable*, which is not the
        same as a cap of zero — passing Decimal(0) here used to yield a room
        entitlement of INR 0, deducting the entire room charge and scaling
        every associated head to nothing. Returning None leaves the cap
        unapplied, which the caller is expected to warn about.
        """
        if self.basis is LimitBasis.NO_LIMIT:
            return None
        if self.basis is LimitBasis.ABSOLUTE:
            return self.amount
        if self.basis is LimitBasis.PCT_SUM_INSURED and self.percent is not None:
            if sum_insured is None:
                return None
            return (sum_insured * self.percent / Decimal(100)).quantize(Decimal("0.01"))
        if self.basis is LimitBasis.PCT_CLAIM and self.percent is not None and claim_amount:
            return (claim_amount * self.percent / Decimal(100)).quantize(Decimal("0.01"))
        return None


class RoomRentRule(BaseModel):
    """Room rent entitlement, and what happens when it is breached.

    The proportionate-deduction clause here is the single largest source of
    disputed rupees in Indian health claims: exceed the room cap by one
    category and the insurer scales down every associated charge, not just the
    room charge. Whether that scaling is legitimate, and which heads it may be
    applied to, is exactly what the ombudsman awards argue about.
    """

    normal_room: Sourced[Limit | None] = Field(..., description="Per-day cap on normal room")
    icu: Sourced[Limit | None] = Field(..., description="Per-day cap on ICU/ITU")
    room_category: Sourced[str | None] = Field(
        ..., description="Entitled category as worded, e.g. Single Private AC Room"
    )
    proportionate_deduction_applies: Sourced[bool | None] = Field(
        ..., description="Whether breaching the room cap scales other charges"
    )
    proportionate_deduction_excluded_heads: Sourced[list[str] | None] = Field(
        ...,
        description=(
            "Heads the wording exempts from scaling, typically pharmacy, "
            "consumables and implants. Getting this list right moves the "
            "settled amount by tens of thousands of rupees."
        ),
    )
    #: Whether an ICU stay above the ICU cap scales the associated heads.
    #: False where the wording carries IRDAI's June 2020 clause 7 ("Insurers
    #: are not permitted to apply proportionate deduction for 'ICU charges'",
    #: IRDAI/HLT/REG/CIR/151/06/2020, p. 1), e.g. "Proportionate deductions
    #: are not applicable for ICU charges". Added 28 Nov 2026 (review AREG);
    #: older specs load with it not stated, which keeps the engine's earlier
    #: behaviour (and every stored benchmark key) and adds a warning.
    proportionate_deduction_on_icu_stay: Sourced[bool | None] = Field(
        default_factory=lambda: _not_stated())


class CoPay(BaseModel):
    """Percentage of the admissible claim the insured bears."""

    percent: Decimal = Field(..., ge=0, le=100)
    applies_when: str = Field(
        "always", description="always | age_above_N | zone_mismatch | voluntary"
    )
    age_threshold: int | None = None


class WaitingPeriod(BaseModel):
    """A time bar on cover."""

    kind: str = Field(..., description="initial | specific_disease | ped | maternity")
    months: int = Field(..., ge=0)
    applies_to: list[str] = Field(
        default_factory=list, description="Named conditions/procedures; empty means all"
    )
    exclusion_code: str | None = Field(
        None, description="IRDAI standard code where applicable: Excl01, Excl02, Excl03"
    )


class SubLimit(BaseModel):
    """A per-procedure or per-condition cap (cataract, hernia, maternity, ...)."""

    name: str
    limit: Limit
    applies_to_codes: list[str] = Field(
        default_factory=list, description="PMJAY HBP or CGHS procedure codes, when mappable"
    )


class Exclusion(BaseModel):
    """One exclusion. Standard ones carry their IRDAI code."""

    code: str | None = Field(None, description="Excl01..Excl18 for IRDAI standard exclusions")
    title: str
    text: str
    is_standard: bool = False
    permanent: bool = True


class AgeBound(BaseModel):
    """An entry-age limit as the wording states it ("91 days", "18 years").

    ``value=None`` means the wording says there is **no** such limit ("Maximum
    - No capping", "no upper age limit"). A limit the wording does not mention
    at all is not an AgeBound: the enclosing ``Sourced`` is absent instead.
    """

    value: int | None = Field(None, ge=0)
    unit: Literal["days", "months", "years"] = "years"

    model_config = {"frozen": True}

    @property
    def no_limit(self) -> bool:
        return self.value is None

    @property
    def years(self) -> Decimal | None:
        """The limit in years (days / 365, months / 12), or None for no limit."""
        if self.value is None:
            return None
        if self.unit == "years":
            return Decimal(self.value)
        per = Decimal(365) if self.unit == "days" else Decimal(12)
        return (Decimal(self.value) / per).quantize(Decimal("0.001"))


class SumInsuredOptions(BaseModel):
    """The sums insured a buyer can choose, as the wording lists them.

    ``amounts`` holds every amount the wording names, ascending, in rupees. A
    range ("50k to 10L in multiples of 50k") is stored as its two ends with
    ``step``, and ``is_range`` says so. Lists for several plans in one wording
    are merged, so a value inside [min_amount, max_amount] may belong to only
    some plans.
    """

    amounts: list[Decimal] = Field(..., min_length=1)
    min_amount: Decimal
    max_amount: Decimal
    is_range: bool = False
    step: Decimal | None = None


#: How a wording treats maternity: in the base cover, as an optional cover or
#: plan the buyer chooses, or excluded (IRDAI Excl18 with no maternity benefit).
MaternityCover = Literal["base", "optional", "excluded"]

#: What the deductible is a threshold of. ``indemnity``: an ordinary policy,
#: which since 28 Nov 2026 also takes the deductible and co-payment before the
#: sum-insured cap (the wording order, the engine's default); only
#: ``stage_order("cap_first")`` applies its old order, cap first, to reproduce
#: the version-1 and version-2 keys. ``top_up``: the insurer pays
#: the part of each claim (or hospitalisation) above the deductible, up to the
#: sum insured. ``super_top_up``: the same, with the deductible on the
#: aggregate of admissible claims in the policy year. For both top-up kinds the
#: deductible and the co-payment come before the sum insured in either order, as the corpus's
#: top-up wordings state (Niva Bupa Health Recharge, p. 21; Care Supreme
#: Enhance, p. 27; Aditya Birla Super Health Plus Top Up, p. 17).
CoverType = Literal["indemnity", "top_up", "super_top_up"]


def _not_stated() -> Sourced:
    return Sourced(value=None, evidence=[], confidence=1.0, extractor="not stated in document")


class ClaimsProcedure(BaseModel):
    """Deadlines the insured must meet. Breaching these is a common denial ground."""

    cashless_preauth_hours: Sourced[int | None]
    emergency_intimation_hours: Sourced[int | None]
    planned_intimation_hours: Sourced[int | None]
    document_submission_days: Sourced[int | None]


class PolicySpec(BaseModel):
    """A health policy, in the form the claims engine can execute."""

    # ---- identity --------------------------------------------------------
    insurer: str
    product_name: str
    uin: str | None = Field(None, description="IRDAI Unique Identification Number")
    doc_id: str = Field(..., description="sha256 prefix of the source PDF")
    source_kind: str = Field("cis", description="cis | wording | merged")
    wording_version: str | None = None
    extracted_at: date | None = None

    # ---- financial core --------------------------------------------------
    sum_insured: Sourced[Money | None]
    #: Bonus already **earned** by this customer, as a percentage of the sum
    #: insured; the engine adds it to the sum insured. Printed only on the
    #: policy schedule, so a product wording leaves it absent.
    cumulative_bonus_pct: Sourced[Decimal | None]
    #: The product's bonus **rate**: percentage of the sum insured added per
    #: claim-free year, as the wording states it. Never added to the sum
    #: insured. (Until 16 Nov 2026 the parser wrote this rate into
    #: ``cumulative_bonus_pct``; specs written before then still load, with
    #: this field absent.)
    cumulative_bonus_rate_pct: Sourced[Decimal | None] = Field(
        default_factory=lambda: Sourced(value=None, evidence=[], confidence=1.0,
                                        extractor="not stated in document"))
    restoration_available: Sourced[bool | None]
    deductible: Sourced[Money | None]
    #: Top-up or super top-up (see ``CoverType``). Added 28 Nov 2026; older
    #: specs load with it absent, which the engine treats as indemnity.
    cover_type: Sourced[CoverType | None] = Field(default_factory=_not_stated)
    co_pay: Sourced[CoPay | None]

    # ---- hospitalisation limits -----------------------------------------
    room_rent: RoomRentRule
    sub_limits: Sourced[list[SubLimit]]
    pre_hospitalisation_days: Sourced[int | None]
    post_hospitalisation_days: Sourced[int | None]
    day_care_covered: Sourced[bool | None]
    ayush_covered: Sourced[bool | None]
    domiciliary_covered: Sourced[bool | None]
    #: Rupee cap on road ambulance and what it is per (hospitalisation,
    #: policy_year, event, or "unstated"). Read since 16 Nov 2026 for List I
    #: item 67 ("AMBULANCE"); the engine does not use it yet. Older specs load
    #: with it absent.
    ambulance_benefit: Sourced[Limit | None] = Field(
        default_factory=lambda: Sourced(value=None, evidence=[], confidence=1.0,
                                        extractor="not stated in document"))

    # ---- time bars and exclusions ---------------------------------------
    waiting_periods: Sourced[list[WaitingPeriod]]
    exclusions: Sourced[list[Exclusion]]

    # ---- eligibility (read since 27 Nov 2026; older specs load with these
    # absent). For A1's ``filter_eligible``. Each is read from the wording
    # with its page and quote, or absent with "not stated in document".
    #: Minimum entry age for adults, or for every insured person when the
    #: wording gives one range without an adult/child split.
    entry_age_min: Sourced[AgeBound | None] = Field(default_factory=_not_stated)
    #: Maximum entry age, same scope. ``AgeBound(value=None)`` = "no limit".
    entry_age_max: Sourced[AgeBound | None] = Field(default_factory=_not_stated)
    #: Entry ages for dependent children, only where stated separately.
    child_entry_age_min: Sourced[AgeBound | None] = Field(default_factory=_not_stated)
    child_entry_age_max: Sourced[AgeBound | None] = Field(default_factory=_not_stated)
    sum_insured_options: Sourced[SumInsuredOptions | None] = Field(default_factory=_not_stated)
    maternity_cover: Sourced[MaternityCover | None] = Field(default_factory=_not_stated)
    #: The maternity waiting period in months (also in ``waiting_periods`` as
    #: kind "maternity" when read there).
    maternity_waiting_months: Sourced[int | None] = Field(default_factory=_not_stated)
    #: A rupee or %-of-sum-insured cap on maternity, per delivery or event.
    maternity_sub_limit: Sourced[Limit | None] = Field(default_factory=_not_stated)

    # ---- process ---------------------------------------------------------
    claims_procedure: ClaimsProcedure
    zone: Sourced[str | None] | None = Field(
        None, description="Tier/zone affecting co-pay or package rates"
    )

    # ---- convenience -----------------------------------------------------
    #: Fields a CIS or wording can state, because they are properties of the
    #: product. These are what document understanding is scored on.
    #: ClassVar, or pydantic treats them as model fields.
    RULE_FIELDS: ClassVar[tuple[str, ...]] = (
        "co_pay", "room_rent.normal_room", "room_rent.icu",
        "room_rent.proportionate_deduction_applies",
        "pre_hospitalisation_days", "post_hospitalisation_days",
        "day_care_covered", "ayush_covered",
    )

    #: Fields only the policy schedule carries, because they are per-customer.
    #: Scoring a CIS on these measures nothing about the extractor.
    INSTANCE_FIELDS: ClassVar[tuple[str, ...]] = ("sum_insured", "deductible")

    def _present(self, dotted: str) -> bool:
        obj = self
        for part in dotted.split("."):
            obj = getattr(obj, part)
        return obj is not None and not obj.is_missing

    @property
    def rule_completeness(self) -> float:
        """Fraction of product-rule fields filled.

        This is the honest extraction metric. Scoring a CIS-derived spec on
        sum insured penalises it for not containing something it structurally
        cannot contain.
        """
        return sum(self._present(f) for f in self.RULE_FIELDS) / len(self.RULE_FIELDS)

    @property
    def instance_completeness(self) -> float:
        """Fraction of per-customer fields filled. Expected to be 0 from a CIS."""
        return sum(self._present(f) for f in self.INSTANCE_FIELDS) / len(self.INSTANCE_FIELDS)

    @property
    def completeness(self) -> float:
        """Fraction of all core fields filled, rules and instance together.

        Kept because the claims engine needs both kinds to run: a spec with
        perfect rules and no sum insured still cannot adjudicate. Use
        ``rule_completeness`` to score an extractor, and this to judge whether
        a spec is executable.
        """
        fields = (*self.RULE_FIELDS, *self.INSTANCE_FIELDS)
        return sum(self._present(f) for f in fields) / len(fields)

    @property
    def is_executable(self) -> bool:
        """Whether the claims engine can produce a meaningful number from this.

        Without a sum insured there is no cap and every percent-of-SI limit is
        unresolvable, so the engine warns and leaves those caps unapplied. The
        figure it returns is then an upper bound, not a settlement.

        This docstring used to claim the engine would "under-deduct", which was
        wrong in the dangerous direction: the caller passed Decimal(0) for an
        absent sum insured, a 1%-of-SI room cap resolved to INR 0, and the
        engine deducted the entire room charge plus every associated head. See
        ``test_pct_of_si_room_limit_is_skipped_when_sum_insured_is_unknown``.
        """
        return self._present("sum_insured")

    def standard_exclusion_codes(self) -> set[str]:
        return {e.code for e in self.exclusions.value if e.code}
