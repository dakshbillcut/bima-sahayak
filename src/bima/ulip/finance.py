"""A7 — the arithmetic: IRR, the no-charge fund, and term cover plus an index fund.

Every number A7 shows comes from here or from the illustration itself. No
model is involved, and nothing here is tuned: the functions are checked
against closed forms and against Excel's IRR (``tests/test_ulip_finance.py``).

Conventions, stated once and shown on screen:

* time is in policy years; the premium for policy year *k* is paid at the
  start of that year (t = k - 1), and a benefit "at the end of year *k*" is
  paid at t = k;
* money paid by the policyholder is negative, money received is positive;
* rates are effective annual rates, as the illustration's 4% and 8% are.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

Flow = tuple[float, float]          # (time in years, amount)


def npv(rate: float, flows: Sequence[Flow]) -> float:
    return sum(a / (1.0 + rate) ** t for t, a in flows)


def sign_changes(flows: Sequence[Flow]) -> int:
    signs = [a > 0 for _, a in sorted(flows) if a != 0]
    return sum(1 for i in range(1, len(signs)) if signs[i] != signs[i - 1])


def irr(flows: Sequence[Flow], *, tol: float = 1e-13) -> float | None:
    """The annual rate at which the flows' present value is zero.

    ``None`` when money only goes one way (no rate can balance it). Bisection
    on a bracket found by a fixed scan, so the answer does not depend on a
    starting guess. With one change of sign (pay, then receive) the root is
    unique; with more, the first root above -99% is returned and the caller
    is told by :func:`sign_changes`.
    """
    flows = [(float(t), float(a)) for t, a in flows if a]
    if not flows or sign_changes(flows) == 0:
        return None
    grid = [-0.99, -0.9, -0.75, -0.5, -0.25, -0.1, 0.0, 0.05, 0.1, 0.2, 0.35, 0.5,
            0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0, 50.0]
    values = [npv(r, flows) for r in grid]
    bracket = None
    for i in range(len(grid) - 1):
        if values[i] == 0:
            return grid[i]
        if (values[i] > 0) != (values[i + 1] > 0):
            bracket = i
            break
    if bracket is None:
        return None
    lo, hi, flo = grid[bracket], grid[bracket + 1], values[bracket]
    for _ in range(300):
        mid = (lo + hi) / 2
        fm = npv(mid, flows)
        if fm == 0 or hi - lo < tol:
            return mid
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def policy_flows(outlays: Sequence[float], benefits: Mapping[int, float]) -> list[Flow]:
    """Premium for year k at t = k - 1 (negative); benefit at end of year k at t = k."""
    out = [(float(k), -float(p)) for k, p in enumerate(outlays) if p]
    out += [(float(k), float(b)) for k, b in sorted(benefits.items()) if b]
    return sorted(out)


def fv_no_charges(outlays: Sequence[float], *, gross_pct: float, years: int) -> float:
    """What the premiums alone would grow to at the gross rate, with no charges."""
    g = 1.0 + gross_pct / 100.0
    return sum(p * g ** (years - k) for k, p in enumerate(outlays) if k < years)


@dataclass
class Alternative:
    final_value: float
    fund_by_year: list[float]          # end of each year, after any withdrawal
    shortfall_years: list[int] = field(default_factory=list)
    net_pct: float = 0.0


def _alt_rate(gross_pct: float, expense_pct: float) -> float:
    return (gross_pct - expense_pct) / 100.0


def alternative(outlays: Sequence[float], *, term_premium: float, term_years: int,
                gross_pct: float, expense_pct: float, years: int,
                withdrawals: Mapping[int, float] | None = None) -> Alternative:
    """Buy term cover and invest the rest: the same money out of pocket each year.

    At the start of year k the person spends what the policy would have cost
    them (``outlays[k-1]``, zero after the premium term); the term premium for
    that year comes out of it, and the rest goes into a fund earning the gross
    rate less the expense ratio. When the outlay is less than the term premium
    (after the policy's premium term), the difference is taken from the fund.
    ``withdrawals`` matches a policy's survival benefits: taken from the fund
    at the end of the year they are paid. A year that ends with the fund
    below zero is listed in ``shortfall_years``: the plan would not have been
    affordable on the same outlay, and the screen says so.
    """
    net = _alt_rate(gross_pct, expense_pct)
    withdrawals = withdrawals or {}
    fund, by_year, short = 0.0, [], []
    for k in range(1, years + 1):
        outlay = float(outlays[k - 1]) if k - 1 < len(outlays) else 0.0
        cover = float(term_premium) if k <= term_years else 0.0
        fund += outlay - cover
        fund *= 1.0 + net
        fund -= float(withdrawals.get(k, 0.0))
        by_year.append(fund)
        if fund < -1e-9:
            short.append(k)
    return Alternative(final_value=fund, fund_by_year=by_year, shortfall_years=short,
                       net_pct=gross_pct - expense_pct)


def break_even_term_premium(outlays: Sequence[float], *, target_final: float,
                            term_years: int, gross_pct: float, expense_pct: float,
                            years: int, withdrawals: Mapping[int, float] | None = None
                            ) -> float:
    """The yearly term premium at which the alternative ends exactly at ``target_final``.

    The alternative's final value falls by the same amount for each rupee of
    term premium, so this is solved exactly, not searched. A term plan that
    costs less than this leaves the person better off than the policy at this
    rate; a negative answer means even free cover could not match it.
    """
    free = alternative(outlays, term_premium=0.0, term_years=term_years, gross_pct=gross_pct,
                       expense_pct=expense_pct, years=years, withdrawals=withdrawals)
    g = 1.0 + _alt_rate(gross_pct, expense_pct)
    per_rupee = sum(g ** (years - k + 1) for k in range(1, min(term_years, years) + 1))
    return (free.final_value - target_final) / per_rupee
