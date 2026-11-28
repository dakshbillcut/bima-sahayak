"""A3 part 1: unfavourable terms compared with the market (docs/TERM_FLAGS.md §1)."""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from bima.schemas.policy_spec import PolicySpec
from bima.terms import market as mk

ROOT = Path(__file__).resolve().parents[1]
SPECS = sorted((ROOT / "data" / "policy_specs" / "wordings").glob("*.json"))


def V(value, *, term="co_pay"):
    return mk.TermValue(term=term, value=None if value is None else Decimal(str(value)),
                        display=str(value), page=1, quote="q", clause_id=None)


def test_a_value_worse_than_three_quarters_of_the_market_is_flagged():
    # co-pay: higher is worse. 20% is worse than 3 of the 4 others (0, 0, 5, 10).
    others = [V(0), V(0), V(5), V(10), V(20)]
    flag = mk.compare(V(20), others)
    assert flag is not None
    assert flag.worse_than == 4 and flag.n == 5
    assert flag.worse_than_pct == pytest.approx(80.0)


def test_a_value_worse_than_fewer_than_three_quarters_is_not_flagged():
    others = [V(0), V(5), V(10), V(10), V(20)]
    assert mk.compare(V(10), others) is None          # worse than 2 of 5


def test_ties_are_not_worse():
    others = [V(20)] * 9 + [V(0)]
    assert mk.compare(V(20), others) is None          # worse than 1 of 10


def test_lower_is_worse_for_a_room_cap():
    caps = [V(v, term="room_cap") for v in (5000, 10000, 10000, "inf", "inf")]
    flag = mk.compare(caps[0], caps)
    assert flag is not None and flag.worse_than == 4


def test_a_policy_that_does_not_state_the_term_is_never_flagged():
    others = [V(0), V(0), V(5), V(10)]
    assert mk.compare(V(None), others) is None


def test_categorical_terms_need_half_the_market_in_the_better_category():
    def P(flag):
        return mk.TermValue(term="proportionate_scope", value=flag, display="",
                            page=1, quote="q", clause_id=None)
    worse = P(True)                                       # all heads scaled
    market_ = [P(True), P(False), P(False), P(False)]
    flag = mk.compare(worse, market_)
    assert flag is not None and flag.worse_than == 3 and flag.n == 4
    assert mk.compare(worse, [P(True), P(True), P(False)]) is None


# ------------------------------------------------- on the real parsed specs

needs_specs = pytest.mark.skipif(not SPECS, reason="no parsed specs on disk")


@needs_specs
def test_the_comparison_population_is_the_110_standalone_hospitalisation_specs():
    """Owner decision of 28 Nov (OWNER_ANSWERS_28NOV.md §5 item 2): the market is the 110
    specs that results/spec_product_lines.json files under category "hospitalisation" (L6),
    not the 123 in-patient specs of the file-name filter (docs/TERM_FLAGS.md §1)."""
    lines = json.loads((ROOT / "results" / "spec_product_lines.json").read_text(encoding="utf-8"))
    want = sorted(r["spec"] for r in lines["rows"] if r.get("category") == "hospitalisation")
    specs = mk.load_population()
    assert len(specs) == 110
    assert sorted(mk.population_files()) == want


@needs_specs
def test_every_flag_names_its_clause_and_its_market():
    m = mk.Market.from_specs(mk.load_population())
    flagged = 0
    for spec in mk.load_population():
        for f in m.flags(spec):
            flagged += 1
            assert f.n >= 4 and 75 <= f.worse_than_pct <= 100
            assert f.page is not None and f.quote
            assert f"worse than {int(f.worse_than_pct)}%" in f.reason or "do not have" in f.reason
    assert flagged > 0


@needs_specs
def test_a_policy_with_no_room_rule_gets_no_room_flag():
    m = mk.Market.from_specs(mk.load_population())
    for spec in mk.load_population():
        if spec.room_rent.normal_room is None or spec.room_rent.normal_room.is_missing:
            assert not [f for f in m.flags(spec) if f.term == "room_cap"]


@needs_specs
def test_raising_a_co_pay_never_removes_a_co_pay_flag():
    pop = mk.load_population()
    m = mk.Market.from_specs(pop)
    for spec in pop:
        if spec.co_pay is None or spec.co_pay.is_missing:
            continue
        before = any(f.term == "co_pay" for f in m.flags(spec))
        worse = spec.model_copy(deep=True)
        worse.co_pay.value.percent = Decimal(min(spec.co_pay.value.percent + 30, 100))
        after = any(f.term == "co_pay" for f in m.flags(worse))
        assert after or not before


@needs_specs
def test_a_spec_loads_and_its_values_carry_their_page():
    spec = PolicySpec.model_validate_json(SPECS[0].read_text(encoding="utf-8"))
    for tv in mk.term_values(spec).values():
        if tv.value is not None:
            assert tv.page is not None
    json.dumps([tv.as_dict() for tv in mk.term_values(spec).values()])
