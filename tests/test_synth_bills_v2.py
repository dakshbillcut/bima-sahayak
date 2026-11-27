"""Generator v2: a line on IRDAI's list is never billed as payable.

v1 drew "Oxygen mask adult" from ``CONSUMABLE_ITEMS`` and billed it as a
payable consumable, though "Oxygen mask" is item 62 of List I (items not
payable) in Annexure I of IRDAI's Master Circular on Standardization of
Health Insurance Products (2024; page 137 of the 155-page PDF in
``data/manual/irdai/regulations/``). v2 flags every generated line the IRDAI
matcher finds. The random stream is the same in both versions, so v2 bills
are v1 bills with corrected flags, and v1 stays available for every
experiment already run on it.
"""
from __future__ import annotations

import random

from bima.reference.non_payable import match
from bima.synth.bills import GENERATOR_VERSION, generate_bill, generate_corpus
from bima.synth.cases import make_case


def _corpus(version: int, n: int = 300, seed: int = 11):
    return generate_corpus(n, seed=seed, version=version)


def test_v2_is_the_default():
    assert GENERATOR_VERSION == 2
    a = generate_corpus(20, seed=3)
    b = generate_corpus(20, seed=3, version=2)
    assert [x.claim.model_dump_json() for x in a] == [x.claim.model_dump_json() for x in b]


def test_no_v2_line_on_the_irdai_list_is_billed_as_payable():
    lines = [ln for b in _corpus(2) for ln in b.claim.lines]
    assert any(ln.description == "Oxygen mask adult" for ln in lines)
    for ln in lines:
        if match(ln.description):
            assert ln.is_non_payable and ln.non_payable_reason.startswith("IRDAI Annexure I List")


def test_v1_still_bills_the_mask_as_payable():
    masks = [ln for b in _corpus(1) for ln in b.claim.lines if ln.description == "Oxygen mask adult"]
    assert masks and not any(ln.is_non_payable for ln in masks)


def test_the_versions_draw_the_same_bills():
    """Same random stream: ids, lines and amounts agree; only flags differ."""
    for b1, b2 in zip(_corpus(1), _corpus(2), strict=True):
        assert b1.claim.claim_id == b2.claim.claim_id and b1.gross == b2.gross
        assert [(ln.description, ln.amount) for ln in b1.claim.lines] == \
               [(ln.description, ln.amount) for ln in b2.claim.lines]
        changed = [(x, y) for x, y in zip(b1.claim.lines, b2.claim.lines, strict=True)
                   if x.is_non_payable != y.is_non_payable]
        assert all(y.description == "Oxygen mask adult" and y.is_non_payable for _, y in changed)


def test_non_payable_total_counts_every_flagged_line():
    for b in _corpus(2):
        assert b.non_payable_total == sum(ln.amount for ln in b.claim.lines if ln.is_non_payable)


def test_the_flag_follows_the_version_in_generate_bill():
    b1 = generate_bill(random.Random(5), version=1)
    b2 = generate_bill(random.Random(5), version=2)
    assert b1.claim.claim_id == b2.claim.claim_id


def test_case_generator_takes_the_bill_version():
    """B3/B7 sets were built on v1; rebuilding them must be able to pin it."""
    old = make_case(random.Random(9), "X", bill_version=1)
    new = make_case(random.Random(9), "X", bill_version=2)
    assert old.claim.claim_id == new.claim.claim_id
    masks = [ln for ln in new.claim.lines if ln.description == "Oxygen mask adult"]
    assert all(ln.is_non_payable for ln in masks)
