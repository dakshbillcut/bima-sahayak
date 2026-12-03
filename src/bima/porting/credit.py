"""W4: what a person keeps and what they lose by porting, computed per user.

Deterministic; no recommendation. For each waiting period of the **new**
policy:

* on the sum insured carried over (up to the old policy's sum insured), the
  months already served under continuous cover count towards it; the
  remaining wait is ``max(new_months - served, 0)``;
* on any **increase** in sum insured, the wait starts afresh in full when the
  new policy's wording says so (``enhanced_si_restarts``), because the
  continuity credit extends only "to the extent of the Sum Insured" ported.

The engine's waiting periods are in whole months, so the arithmetic is too.
Every result states which clause it rests on, or that the policy is silent.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from ..schemas.policy_spec import PolicySpec


@dataclass
class WaitResult:
    kind: str
    new_policy_months: int
    served_months: int
    remaining_on_ported_si: int
    remaining_on_enhanced_si: int | None    # None when there is no enhancement
    exclusion_code: str | None


def waiting_credit(new_spec: PolicySpec, *, continuous_months: int,
                   old_sum_insured: float, new_sum_insured: float,
                   enhanced_restarts: bool) -> list[WaitResult]:
    if continuous_months < 0:
        raise ValueError("continuous_months cannot be negative")
    enhanced = new_sum_insured > old_sum_insured
    out = []
    for wp in new_spec.waiting_periods.value or []:
        served = min(continuous_months, wp.months)
        remaining = max(wp.months - continuous_months, 0)
        on_enhanced = None
        if enhanced:
            on_enhanced = wp.months if enhanced_restarts else remaining
        out.append(WaitResult(kind=wp.kind, new_policy_months=wp.months,
                              served_months=served, remaining_on_ported_si=remaining,
                              remaining_on_enhanced_si=on_enhanced,
                              exclusion_code=wp.exclusion_code))
    return out


@dataclass
class Window:
    opens: date          # earliest day to apply
    closes: date         # last day to apply
    renewal: date
    open_today: bool
    days_until_close: int


def porting_window(renewal: date, *, at_least_days: int, not_earlier_than_days: int,
                   today: date) -> Window:
    """The dates between which the application to the new insurer must be made.

    "at least N days before, but not earlier than M days from the renewal
    date": apply on or after renewal − M, and on or before renewal − N.
    """
    if not 0 < at_least_days < not_earlier_than_days:
        raise ValueError("window must satisfy 0 < at_least_days < not_earlier_than_days")
    opens = renewal - timedelta(days=not_earlier_than_days)
    closes = renewal - timedelta(days=at_least_days)
    return Window(opens=opens, closes=closes, renewal=renewal,
                  open_today=opens <= today <= closes,
                  days_until_close=(closes - today).days)
