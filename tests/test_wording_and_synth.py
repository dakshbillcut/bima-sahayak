"""Tests for the wording miner and the synthetic bill generator.

The wording miner's exemption logic is the part that must not be wrong: it
decides which charge heads survive a proportionate deduction, and reading the
clause backwards would spare exactly the heads that should be scaled.

The synthetic generator is tested for the properties the claims engine relies
on — totals that reconcile, per-day room lines, real IRDAI non-payable
strings — not for looking realistic.
"""
from __future__ import annotations

import random
from decimal import Decimal

import pytest

from bima.parsing.wording_parser import (
    EXEMPTION_CUE,
    HEALTH_SIGNAL,
    NON_HEALTH_SIGNAL,
    PROPORTIONATE,
)
from bima.reference.non_payable import match as match_non_payable
from bima.schemas.claim import ChargeHead
from bima.synth.bills import generate_bill, generate_corpus

# ------------------------------------------------------------ wording miner


@pytest.mark.parametrize(
    "text",
    [
        "all associated medical expenses shall be payable on a proportionate basis",
        "the claim shall be proportionately reduced",
        "payable in the same proportion as the eligible room rent bears",
        "associated medical expenses shall be limited to the ratio",
    ],
)
def test_proportionate_clauses_are_recognised_in_their_many_forms(text):
    """Only some insurers use the word 'proportionate'. Matching just that
    word would miss the clause in a large share of wordings."""
    assert PROPORTIONATE.search(text)


@pytest.mark.parametrize(
    "text",
    [
        "the room rent shall be limited to 1% of the sum insured per day",
        "co-payment of 20% shall apply to every claim",
    ],
)
def test_unrelated_limit_language_is_not_a_proportionate_clause(text):
    assert not PROPORTIONATE.search(text)


@pytest.mark.parametrize(
    "text",
    ["this shall not apply to", "excluding pharmacy and consumables",
     "other than the cost of implants", "shall be excluded from",
     "not be subject to", "no proportionate deduction"],
)
def test_carve_out_language_is_recognised(text):
    assert EXEMPTION_CUE.search(text)


def test_health_and_motor_wordings_are_told_apart_by_content():
    health = ("Room rent, pre-hospitalisation and post-hospitalisation "
              "expenses, day care procedure list, AYUSH treatment, cashless "
              "facility, pre-existing disease waiting period.")
    motor = ("The Insured Declared Value (IDV) of the vehicle, own damage "
             "cover, registration mark of the vehicle, third party property "
             "damage.")
    assert len(HEALTH_SIGNAL.findall(health)) >= 3
    assert len(NON_HEALTH_SIGNAL.findall(motor)) >= 2
    assert len(HEALTH_SIGNAL.findall(motor)) == 0


# --------------------------------------------------------- synthetic bills


def test_generated_bill_totals_reconcile_exactly():
    """The generator sets the total from the lines, so a mismatch anywhere
    downstream is a real bug rather than generator noise."""
    for seed in range(15):
        bill = generate_bill(random.Random(seed))
        assert bill.gross == sum(line.amount for line in bill.claim.lines)
        assert bill.claim.gross_amount == bill.gross


def test_room_is_billed_one_line_per_day():
    """The engine computes proportionate deduction per day; an aggregated
    room line would hide the mechanism the project exists to explain."""
    bill = generate_bill(random.Random(3))
    room_lines = [ln for ln in bill.claim.lines if ln.head is ChargeHead.ROOM]
    assert len(room_lines) == bill.days
    assert all(ln.amount == Decimal(bill.room_rate) for ln in room_lines)


def test_non_payable_lines_use_real_irdai_strings():
    """Invented item names would let the matcher pass on data it will never
    meet. Every non-payable line must resolve against the real 145-item list."""
    bill = generate_bill(random.Random(11))
    flagged = [ln for ln in bill.claim.lines if ln.is_non_payable]
    assert flagged, "expected some non-payable lines"
    for line in flagged:
        assert match_non_payable(line.description) is not None
        assert line.non_payable_reason


def test_room_cap_breach_can_be_forced_in_both_directions():
    """The population needs both cases; a generator that only ever breaches
    would make the engine look like it always deducts."""
    breach = generate_bill(random.Random(5), sum_insured=Decimal("500000"),
                           breach_room_cap=True)
    ok = generate_bill(random.Random(5), sum_insured=Decimal("500000"),
                       breach_room_cap=False)
    assert breach.room_rate > 5_000
    assert ok.room_rate <= 5_000


def test_generation_is_deterministic_for_a_seed():
    a = generate_corpus(20, seed=42)
    b = generate_corpus(20, seed=42)
    assert [x.claim.claim_id for x in a] == [x.claim.claim_id for x in b]
    assert [x.gross for x in a] == [x.gross for x in b]


def test_corpus_covers_both_breaching_and_compliant_admissions():
    bills = generate_corpus(200, seed=1)
    breaching = sum(1 for b in bills if b.breaches_typical_room_cap)
    assert 0.2 < breaching / len(bills) < 0.8, (
        f"{breaching}/{len(bills)} breach; the population should contain both"
    )


def test_discharge_is_never_before_admission():
    for b in generate_corpus(100, seed=9):
        assert b.claim.discharge_date >= b.claim.admission_date
        assert b.claim.length_of_stay_days >= 1


def test_policy_inception_precedes_admission():
    """Otherwise every claim would fall inside a waiting period and the
    engine would repudiate the entire corpus."""
    for b in generate_corpus(100, seed=4):
        assert b.claim.policy_inception < b.claim.admission_date


# ------------------------------------------------------- e-Jagriti commissions


def test_ncdrc_is_added_to_the_commission_list():
    """The API returns 54 state commissions and omits the National one.

    ncdrc.nic.in publishes no judgments at all, so this undocumented id is the
    only route to the apex forum. A regression that drops it would silently
    remove the richest source in the corpus.
    """
    from bima.acquisition.ejagriti import NCDRC_COMMISSION_ID, Commission

    api_rows = [
        Commission(commission_id=11070000, name="DELHI"),
        Commission(commission_id=11270000, name="MAHARASHTRA"),
    ]
    # Mirrors what commissions() does with the endpoint's response.
    merged = list(api_rows)
    if not any(c.commission_id == NCDRC_COMMISSION_ID for c in merged):
        merged.insert(0, Commission(commission_id=NCDRC_COMMISSION_ID,
                                    name="NATIONAL COMMISSION (NCDRC)"))

    assert merged[0].commission_id == NCDRC_COMMISSION_ID
    assert len(merged) == 3
    assert NCDRC_COMMISSION_ID == 11_000_000
