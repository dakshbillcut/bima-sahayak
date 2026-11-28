"""Top-up and super top-up products: the deductible comes before the sum insured.

Examiner's case (review finding D1, 28 Nov 2026): sum insured Rs 10,00,000,
deductible Rs 5,00,000, admissible bill Rs 12,00,000.

    indemnity order (cap, then deductible): min(12, 10) - 5 = Rs 5,00,000
    top-up order (deductible, then cap):    min(12 - 5, 10) = Rs 7,00,000

The top-up order is the one the corpus's own top-up wordings state, e.g.
Niva Bupa Health Recharge (doc be42ae78d6ae4433, p. 21): "The Deductible ...
shall be applied to the aggregate of all claims ... The claim amount assessed
above would be deducted from the amount / sub-limit ... and Sum Insured".
An ordinary indemnity product kept the engine's original order until the
owner's decision of 28 Nov 2026 made the wording order the default for every
policy (``tests/test_engine_stage_order.py``). The ordinary-policy tests below
therefore pin ``order=CAP_FIRST``, the old order they were written for, which
stays reachable to reproduce the version-1 and version-2 keys.
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from bima.engine.claims import CAP_FIRST, adjudicate
from bima.schemas.build import sourced
from bima.schemas.claim import ChargeHead
from bima.schemas.policy_spec import CoPay

from .test_claims_engine import line, make_claim, make_spec

L = Decimal("100000")  # one lakh


def topup_spec(cover_type: str | None, **kw):
    spec = make_spec(sum_insured=10 * L, deductible=5 * L, proportionate=None, **kw)
    if cover_type is not None:
        spec.cover_type = sourced(cover_type, page=1, clause_id="TYPE",
                                  quote="Super Top-up" if "super" in cover_type else "Top Up")
    return spec


def bill(amount: Decimal, **kw):
    return make_claim([line("Surgery package", ChargeHead.PROCEDURE, str(amount))], **kw)


def test_examiner_case_on_an_indemnity_spec_keeps_the_original_order_and_warns():
    """Unchanged arithmetic (pinned): Rs 5,00,000. The warning states Rs 700,000."""
    r = adjudicate(topup_spec(None), bill(12 * L), order=CAP_FIRST)
    assert r.payable_amount == Decimal("500000.00")
    order = [s.rule_id for s in r.steps]
    assert order.index("sum_insured_cap") < order.index("deductible")
    warn = [w for w in r.warnings if "order" in w and "700,000" in w]
    assert warn, r.warnings


def test_a_typed_top_up_keeps_the_wording_order_under_cap_first():
    r = adjudicate(topup_spec("super_top_up"), bill(12 * L), order=CAP_FIRST)
    assert r.payable_amount == Decimal("700000.00")


def test_super_top_up_applies_the_deductible_before_the_sum_insured_cap():
    """12 - 5 = 7 is inside the 10 lakh cover, so the cap never binds."""
    r = adjudicate(topup_spec("super_top_up"), bill(12 * L))
    assert r.payable_amount == Decimal("700000.00")
    assert [s.rule_id for s in r.steps] == ["deductible"]
    assert not [w for w in r.warnings if "order" in w]


def test_top_up_examiner_case_is_also_7_lakh():
    r = adjudicate(topup_spec("top_up"), bill(12 * L))
    assert r.payable_amount == Decimal("700000.00")


def test_a_bill_inside_the_deductible_pays_nothing():
    r = adjudicate(topup_spec("super_top_up"), bill(4 * L))
    assert r.payable_amount == Decimal("0.00")


def test_super_top_up_deductible_is_aggregate_over_the_policy_year():
    """Rs 3,00,000 of earlier admissible claims this year already count against
    the Rs 5,00,000 aggregate deductible, so only Rs 2,00,000 is left:
    12 - 2 = 10, capped at the 10 lakh sum insured."""
    r = adjudicate(topup_spec("super_top_up"),
                   bill(12 * L, deductible_already_met=3 * L))
    assert r.payable_amount == Decimal("1000000.00")
    ded = next(s for s in r.steps if s.rule_id == "deductible")
    assert ded.amount == Decimal("200000.00")


def test_aggregate_deductible_already_met_in_full_deducts_nothing():
    r = adjudicate(topup_spec("super_top_up"),
                   bill(3 * L, deductible_already_met=6 * L))
    assert r.payable_amount == Decimal("300000.00")
    assert all(s.rule_id != "deductible" for s in r.steps)


def test_top_up_deductible_is_per_claim_and_ignores_earlier_claims():
    r = adjudicate(topup_spec("top_up"), bill(12 * L, deductible_already_met=3 * L))
    assert r.payable_amount == Decimal("700000.00")


def test_top_up_applies_co_pay_before_the_sum_insured_cap():
    """Health Recharge's order: deductible, then co-payment, then the sum
    insured. 20 - 5 = 15; 10% co-pay leaves 13.5; capped at 10."""
    spec = topup_spec("super_top_up", co_pay=CoPay(percent=Decimal("10")))
    r = adjudicate(spec, bill(20 * L))
    assert r.payable_amount == Decimal("1000000.00")
    order = [s.rule_id for s in r.steps]
    assert order.index("deductible") < order.index("co_pay") < order.index("sum_insured_cap")


def test_prior_sum_insured_use_still_reduces_a_top_up_cap():
    r = adjudicate(topup_spec("super_top_up"),
                   bill(12 * L, sum_insured_already_used=6 * L))
    assert r.payable_amount == Decimal("400000.00")  # 7 lakh above the deductible, 4 left


def test_indemnity_order_warning_is_silent_when_the_cap_does_not_bind():
    spec = make_spec(sum_insured=5 * L, deductible=Decimal("10000"), proportionate=None)
    r = adjudicate(spec, bill(Decimal("100000")))
    assert r.payable_amount == Decimal("90000.00")
    assert not [w for w in r.warnings if "order" in w]


def test_indemnity_order_warning_covers_a_co_pay_when_the_cap_binds():
    """No deductible, 20% co-pay, bill 6 lakh on a 5 lakh cover: the engine
    pays 5 x 0.8 = 4 lakh; co-pay first, then the cap, pays min(4.8, 5) = 4.8."""
    spec = make_spec(sum_insured=5 * L, co_pay=CoPay(percent=Decimal("20")), proportionate=None)
    r = adjudicate(spec, bill(6 * L), order=CAP_FIRST)
    assert r.payable_amount == Decimal("400000.00")
    assert [w for w in r.warnings if "order" in w and "480,000" in w], r.warnings


def test_explicit_indemnity_type_behaves_as_before():
    r = adjudicate(topup_spec("indemnity"), bill(12 * L), order=CAP_FIRST)
    assert r.payable_amount == Decimal("500000.00")


def test_an_unknown_cover_type_is_rejected():
    with pytest.raises(ValidationError):
        topup_spec(None).model_validate(
            {**topup_spec(None).model_dump(mode="json"),
             "cover_type": {"value": "excess_of_loss", "evidence": [],
                            "confidence": 1.0, "extractor": None}})


def test_old_specs_without_the_field_load_as_not_stated():
    data = topup_spec(None).model_dump(mode="json")
    data.pop("cover_type", None)
    spec = type(topup_spec(None)).model_validate(data)
    assert spec.cover_type.is_missing
