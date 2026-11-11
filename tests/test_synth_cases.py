"""B3 case generator: varied policies, ICU stays, exclusions, interacting rules, stage tags."""
from __future__ import annotations

from collections import Counter
from decimal import Decimal

from bima.engine.claims import adjudicate
from bima.synth.bills import generate_corpus
from bima.synth.cases import (
    INTERACTING,
    generate_cases,
    interacting_rules,
    stage_tags,
    stratum,
)


def test_same_seed_same_cases_and_different_seed_different_cases():
    a = generate_cases(40, seed=5)
    b = generate_cases(40, seed=5)
    c = generate_cases(40, seed=6)
    assert [x.fingerprint for x in a] == [x.fingerprint for x in b]
    assert [x.fingerprint for x in a] != [x.fingerprint for x in c]


def test_the_old_generator_is_untouched():
    """Earlier experiments are prefixes of generate_corpus(seed=11); it must not move."""
    first = generate_corpus(3, seed=11)
    assert [b.claim.claim_id for b in first] == [
        "SGR-202407-5557", first[1].claim.claim_id, first[2].claim.claim_id]


def test_tags_are_what_the_engine_did():
    for case in generate_cases(60, seed=7):
        result = adjudicate(case.spec, case.claim)
        assert case.stages == stage_tags(result)
        assert case.payable == result.payable_amount
        assert case.stratum == stratum(case.stages)


def test_population_exercises_every_stage_icu_and_exclusions():
    cases = generate_cases(600, seed=1)
    seen = Counter(s for c in cases for s in c.stages)
    for stage in ("non_payable_items", "room_rent_cap", "room_rent_proportionate", "sub_limit",
                  "sum_insured_cap", "deductible", "co_pay", "policy_exclusion", "repudiated"):
        assert seen[stage] > 0, stage
    assert any(c.claim.icu_days > 0 for c in cases)
    assert any(c.claim.icu_days > 0 and "room_rent_cap" in c.stages for c in cases)
    assert any(g.startswith("Excl") and g[:6] not in ("Excl01", "Excl02", "Excl03")
               for c in cases for g in c.repudiation_codes)
    strata = Counter(c.stratum for c in cases)
    assert strata["hard"] >= 60 and strata["easy"] >= 60 and strata["medium"] >= 60


def test_icu_stays_are_icu_only():
    """Mixed ward + ICU stays are excluded: the engine treats them as all-ICU (known limit)."""
    for c in generate_cases(300, seed=3):
        heads = {ln.head.value for ln in c.claim.lines}
        if c.claim.icu_days:
            assert "room" not in heads and c.claim.icu_days == c.claim.length_of_stay_days
        else:
            assert "icu" not in heads


def test_stratum_counts_interacting_rules():
    assert interacting_rules({"non_payable_items", "co_pay"}) == 1
    assert interacting_rules({"room_rent_cap", "room_rent_proportionate", "co_pay"}) == 2
    assert interacting_rules({"room_rent_proportionate", "sub_limit", "co_pay",
                              "sum_insured_cap"}) == 4
    assert stratum({"repudiated"}) == "easy"
    assert stratum({"non_payable_items", "co_pay"}) == "easy"
    assert stratum({"room_rent_cap", "co_pay"}) == "medium"
    assert stratum({"room_rent_cap", "room_rent_proportionate", "sub_limit", "co_pay"}) == "hard"
    assert "non_payable_items" not in INTERACTING


def test_amounts_are_money():
    for c in generate_cases(30, seed=9):
        assert all(ln.amount == ln.amount.quantize(Decimal("1")) for ln in c.claim.lines)
        assert c.payable >= 0
