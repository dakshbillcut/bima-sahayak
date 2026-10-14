"""The standard claim basket, exactly as `docs/SCORES.md` §3 fixes it.

Twelve claims chosen to span the mechanisms that decide Indian health
settlements — the room rule, waiting periods, the sum-insured cap, day care,
implants — not to be representative of claim frequency. The basket is fixed
before any score is computed; changing it is a separate commit that recomputes
every score.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

#: Scored at these, per SCORES.md §3.
SUM_INSURED = Decimal("500000")
CITY_TIER = "metro"

#: The policy's 4th year: the 30-day initial and 24-month specific-disease
#: waits are served, the 36-month PED wait is not. Claim 6 tests exactly that.
POLICY_INCEPTION = "2020-06-01"
ADMISSION_YEAR = 2024


@dataclass(frozen=True)
class BasketClaim:
    key: str
    name: str
    cost: Decimal
    days: int
    #: Room rate in rupees per day, the SAME for every policy.
    #:
    #: Not a multiple of the policy's own entitlement: that scored a stingy
    #: policy on a cheaper hospital stay and made a tighter cap score BETTER.
    #: See the amendment note in docs/SCORES.md section 3.
    room_rate: Decimal
    tests: str
    is_icu: bool = False
    is_pre_existing: bool = False
    is_accident: bool = False
    is_maternity: bool = False
    is_day_care: bool = False
    #: Months after inception at admission. None means the default 4th year.
    months_in: int | None = None


BASKET: list[BasketClaim] = [
    BasketClaim("planned_private", "Planned surgery, private room",
                Decimal("250000"), 4, Decimal("5000"),
                "the base case"),
    BasketClaim("room_upgrade", "Same surgery, room one category above",
                Decimal("250000"), 4, Decimal("10000"),
                "proportionate deduction"),
    BasketClaim("icu_week", "ICU, seven days",
                Decimal("450000"), 7, Decimal("10000"),
                "ICU sub-limit, if any", is_icu=True),
    BasketClaim("cataract_day_care", "Cataract, day care",
                Decimal("45000"), 1, Decimal("5000"),
                "day-care cover and sub-limits", is_day_care=True),
    BasketClaim("maternity", "Maternity, normal delivery",
                Decimal("85000"), 3, Decimal("5000"),
                "maternity cover, usually excluded", is_maternity=True),
    BasketClaim("ped_inside", "Pre-existing condition, 24 months in",
                Decimal("120000"), 3, Decimal("5000"),
                "PED waiting period", is_pre_existing=True, months_in=24),
    BasketClaim("ped_outside", "Pre-existing condition, 48 months in",
                Decimal("120000"), 3, Decimal("5000"),
                "the same claim past the waiting period",
                is_pre_existing=True, months_in=48),
    BasketClaim("near_si", "High value, near the sum insured",
                Decimal("480000"), 6, Decimal("5000"),
                "the sum-insured cap"),
    BasketClaim("above_si", "High value, above the sum insured",
                Decimal("750000"), 8, Decimal("5000"),
                "what happens past the cap"),
    BasketClaim("accident", "Accident, emergency admission",
                Decimal("180000"), 4, Decimal("5000"),
                "accident cover, initial waiting-period waiver",
                is_accident=True, months_in=1),
    BasketClaim("knee_implant", "Knee replacement, implant-heavy",
                Decimal("320000"), 5, Decimal("5000"),
                "implant sub-limits and proportionate exemption"),
    BasketClaim("short_stay", "Short admission, investigation-heavy",
                Decimal("55000"), 1, Decimal("5000"),
                "the 24-hour rule and non-payables"),
]

assert len(BASKET) == 12, "SCORES.md §3 fixes the basket at twelve claims"
assert len({c.key for c in BASKET}) == 12, "basket keys must be unique"


#: A second basket, used only for the sensitivity check in SCORES.md §5.7.
#: Deliberately different in cost scale and room mix, so a ranking that only
#: survives the first basket is visible as such.
#: Room rates here are absolute too, and deliberately spread across a wider
#: range than basket A, so a ranking that only survives one room mix shows up.
BASKET_B: list[BasketClaim] = [
    BasketClaim("b_small", "Minor procedure", Decimal("35000"), 1,
                Decimal("3000"), "small claims"),
    BasketClaim("b_mid_upgrade", "Mid-value with a room upgrade",
                Decimal("160000"), 3, Decimal("7500"), "mild upgrade"),
    BasketClaim("b_icu_long", "Long ICU stay", Decimal("620000"), 12,
                Decimal("12000"), "long ICU", is_icu=True),
    BasketClaim("b_ped", "Pre-existing, 30 months in", Decimal("90000"), 2,
                Decimal("4000"), "PED boundary", is_pre_existing=True,
                months_in=30),
    BasketClaim("b_big_upgrade", "High value, big room upgrade",
                Decimal("400000"), 6, Decimal("15000"), "severe upgrade"),
    BasketClaim("b_accident", "Accident in month 2", Decimal("210000"), 5,
                Decimal("6000"), "accident", is_accident=True, months_in=2),
]
