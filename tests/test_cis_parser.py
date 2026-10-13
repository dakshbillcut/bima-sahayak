"""Tests for the CIS value parsers.

The unit converters are the load-bearing part. Indian wordings mix lakh and
crore words with digits and use two different digit groupings, so an amount
parser that is right on "Rs. 5,00,000" but wrong on "5 Lakh" silently halves
or decuples a sum insured, and every deduction downstream inherits the error.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from bima.parsing.cis_parser import (
    _classify_label,
    parse_limit,
    to_amount,
    to_months,
)
from bima.schemas.policy_spec import LimitBasis


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Rs. 5,00,000", Decimal("500000")),        # Indian grouping
        ("INR 500,000", Decimal("500000")),         # international grouping
        ("5 Lakh", Decimal("500000")),
        ("5 lakhs", Decimal("500000")),
        ("7.5 Lac", Decimal("750000")),
        ("1 Crore", Decimal("10000000")),
        ("1.5 crore", Decimal("15000000")),
        ("Rs.2000/- per day", Decimal("2000")),
        ("no amount here", None),
    ],
)
def test_amount_parsing_handles_lakh_crore_and_both_groupings(text, expected):
    assert to_amount(text) == expected


def test_lakh_wins_over_the_bare_digits_before_it():
    """'5 Lakh' must not parse as 5. The unit word governs the figure."""
    assert to_amount("Sum Insured: 5 Lakh") == Decimal("500000")


@pytest.mark.parametrize(
    "text,expected",
    [
        ("48 months", 48),
        ("4 years", 48),
        ("3 yrs", 36),
        ("30 days", 1),
        ("24 Months from policy inception", 24),
        ("no duration", None),
    ],
)
def test_waiting_period_normalisation_to_months(text, expected):
    assert to_months(text) == expected


def test_room_limit_as_percent_of_sum_insured():
    limit = parse_limit("1% of Sum Insured per day")
    assert limit is not None
    assert limit.basis is LimitBasis.PCT_SUM_INSURED
    assert limit.percent == Decimal("1")


def test_room_limit_as_flat_amount():
    limit = parse_limit("Rs. 5,000 per day")
    assert limit is not None
    assert limit.basis is LimitBasis.ABSOLUTE
    assert limit.amount == Decimal("5000")


@pytest.mark.parametrize(
    "text",
    [
        "No room rent capping",
        "Up to Sum Insured",
        "At actuals",
        "No sub-limit",
    ],
)
def test_uncapped_room_phrases_resolve_to_no_limit(text):
    limit = parse_limit(text)
    assert limit is not None
    assert limit.basis is LimitBasis.NO_LIMIT


def test_a_percent_not_tied_to_sum_insured_is_not_read_as_a_room_cap():
    """'10% co-pay' in a room row must not become a 10%-of-SI room limit."""
    limit = parse_limit("Subject to 10% co-payment")
    assert limit is None or limit.basis is not LimitBasis.PCT_SUM_INSURED


def test_percent_scan_finds_every_candidate_not_just_the_first():
    """A co-pay row can carry percentages that are not the co-pay.

    One real CIS reads "125% of sum insured" in its co-pay row. Taking the
    first percentage produced a 125% co-pay, which fails model validation and
    aborted the whole 77-document extraction run. The parser now picks the
    first *plausible* value instead.
    """
    from bima.parsing.cis_parser import PERCENT

    row = "Restoration up to 125% of sum insured. Co-payment of 20% applies."
    found = [m.group(1) for m in PERCENT.finditer(row)]
    assert found == ["125", "20"]
    plausible = [f for f in found if 0 < int(f) <= 100]
    assert plausible[0] == "20"


@pytest.mark.parametrize(
    "label,expected_field",
    [
        ("Sum Insured", "sum_insured"),
        ("Room Rent Limit", "room_rent"),
        ("ICU Charges", "icu"),
        ("Room rent and ICU charges", "icu"),   # narrower pattern wins
        ("Co-payment", "co_pay"),
        ("Pre-existing diseases", "waiting_ped"),
        ("Specific disease waiting period", "waiting_specific"),
        ("Pre-hospitalisation", "pre_hosp"),
        ("Post-Hospitalization Expenses", "post_hosp"),
        ("AYUSH treatment", "ayush"),
        ("Nominee details", None),
    ],
)
def test_cis_row_labels_map_to_policy_spec_fields(label, expected_field):
    assert _classify_label(label) == expected_field
