"""R6 quote anchoring and agreement."""
from __future__ import annotations

from bima.eval.r6 import anchor, same

PAGE = ("4.1 Room Rent: up to 1% of Sum Insured per day. Associated medical expenses shall be "
        "payable proportionately. 4.2 ICU: up to 2% of Sum Insured per day.")


def test_anchor_needs_the_quote_on_the_page_and_the_value_in_the_quote():
    assert anchor("1% of sum insured", "up to 1% of Sum Insured per day", PAGE)[0]
    assert not anchor("1% of sum insured", "up to 1% of the sum insured daily", PAGE)[0]
    assert not anchor("3% of sum insured", "up to 1% of Sum Insured per day", PAGE)[0]
    assert anchor("true", "payable proportionately", PAGE)[0]
    assert not anchor(None, "payable proportionately", PAGE)[0]


def test_agreement_is_tolerant_to_format_but_not_to_numbers():
    assert same("1% of sum insured", "1% of Sum Insured")
    assert same("Rs 5,000", "Rs 5000")
    assert not same("1% of sum insured", "2% of sum insured")
    assert not same("1%", "1")
