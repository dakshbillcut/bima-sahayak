"""The two policy scores, against the checks `docs/SCORES.md` §5 requires.

The metamorphic relations are the point. There is no gold "correct score" for a
policy, so what can be checked is that the score moves the way the clauses say
it must: a co-pay never helps, a tighter room cap never helps, removing a
flagged clause never hurts.

The one that matters most is §5.6 — a policy with no stated room rule must get
`coverage: null`, never 0. A missing score and a terrible score are different
facts, and conflating them would brand every silent document as the worst in
the market.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.reference.exclusions import STANDARD_EXCLUSIONS  # noqa: E402
from bima.schemas.build import absent, sourced  # noqa: E402
from bima.schemas.policy_spec import (  # noqa: E402
    CoPay,
    Limit,
    LimitBasis,
    Money,
    PolicySpec,
    RoomRentRule,
)
from bima.scoring.basket import BASKET, BASKET_B  # noqa: E402
from bima.scoring.scores import (  # noqa: E402
    PENALTY,
    PRECISION_FLOOR,
    clarity,
    coverage,
)

TITLES = {e.code: e.title for e in STANDARD_EXCLUSIONS}
ALL_ELIGIBLE = {d: {"detector": d, "precision": 1.0} for d in
                ("D1", "D2", "D3", "D4")}
DOC = "test_doc"


#: A real parsed spec, used as the base for every variant.
#:
#: Hand-building a PolicySpec means keeping a second copy of the schema's
#: required fields in the test file, which drifts: the first version of this
#: helper omitted `claims_procedure` and failed nineteen tests on validation
#: rather than on anything about scoring. Starting from a real document also
#: means the relations are exercised against the shape the parser actually
#: produces.
_SPECS = sorted((ROOT / "data" / "policy_specs" / "wordings").glob("*.json"))


def spec(*, room_cap_pct=1.0, copay=None, proportionate=True,
         exempt=None, room_rule=True) -> PolicySpec:
    """A real spec with the fields under test overridden.

    `room_rule=False` makes it fail the coverage gate in SCORES.md §2.
    """
    if not _SPECS:
        pytest.skip("no parsed specs on disk (Track B's V1 step 1 output)")
    base = PolicySpec.model_validate_json(_SPECS[0].read_text(encoding="utf-8"))
    s = base.model_copy(deep=True)

    s.sum_insured = sourced(Money(amount="500000"), doc_id=DOC, page=1,
                            quote="Sum Insured Rs 5,00,000")
    s.deductible = absent()
    s.co_pay = (sourced(CoPay(percent=copay), doc_id=DOC, page=1,
                        quote=f"co-payment {copay}%")
                if copay is not None else absent())
    s.room_rent = RoomRentRule(
        normal_room=(sourced(
            Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=room_cap_pct,
                  per="day"), doc_id=DOC, page=1,
            quote=f"Room rent {room_cap_pct}% of SI per day")
            if room_rule else absent()),
        icu=absent(), room_category=absent(),
        proportionate_deduction_applies=sourced(
            proportionate, doc_id=DOC, page=1, quote="clause 4.3"),
        proportionate_deduction_excluded_heads=(
            sourced(exempt, doc_id=DOC, page=1, quote="exempt heads")
            if exempt is not None else absent()),
    )
    return s


CLEAN = """
DEFINITIONS
2.1 Hospital means an institution established for in-patient care.
2.2 Cashless Facility means direct settlement with the Network Provider.
BENEFITS
1. Coverage
The Company shall indemnify Hospital expenses under Cashless Facility.
2. Conditions
Premium is payable annually.
Excl01 Pre-Existing Diseases are excluded for 48 months.
"""

MESSY = CLEAN + """
3. Exclusions
Benefits are payable at the sole discretion of the Company and in the opinion
of the Company. Claims must be made to the satisfaction of the Company.
This is subject to Clause 97 and Clause 98 below.
We shall not be liable for Rest Cure, rehabilitation and respite care.
"""


# ------------------------------------------------- §5.6, the important one

def test_a_policy_with_no_room_rule_gets_null_not_zero():
    """A missing score and a terrible score are different facts. Scoring a
    silent document 0 would brand it the worst in the market for saying
    nothing."""
    c = coverage(spec(room_rule=False))
    assert c.score is None
    assert "room rent rule" in c.reason
    assert c.as_dict()["score"] is None


def test_a_policy_with_a_room_rule_is_scored():
    c = coverage(spec(room_cap_pct=1.0))
    assert c.score is not None
    assert 0 <= c.score <= 100


# ------------------------------------------- §5.1-5.3, coverage relations

def test_adding_a_co_pay_never_raises_the_coverage_score():
    without = coverage(spec(copay=None)).score
    with_copay = coverage(spec(copay=20)).score
    assert with_copay <= without + 1e-9


def test_a_bigger_co_pay_is_never_better():
    small = coverage(spec(copay=5)).score
    big = coverage(spec(copay=30)).score
    assert big <= small + 1e-9


def test_a_tighter_room_cap_never_raises_the_coverage_score():
    """A tighter cap means a lower entitled room rate, so the basket's
    at-entitlement claims shrink and the upgrade claim is punished harder."""
    generous = coverage(spec(room_cap_pct=2.0)).score
    tight = coverage(spec(room_cap_pct=0.5)).score
    assert tight <= generous + 1e-9


def test_exempting_heads_from_proportionate_deduction_never_hurts():
    none_exempt = coverage(spec(exempt=None)).score
    exempted = coverage(spec(exempt=["pharmacy", "consumables", "implant"])).score
    assert exempted >= none_exempt - 1e-9


def test_a_policy_without_proportionate_deduction_is_never_worse():
    with_pd = coverage(spec(proportionate=True)).score
    without = coverage(spec(proportionate=False)).score
    assert without >= with_pd - 1e-9


def test_every_basket_claim_is_scored_and_keeps_its_outcome():
    c = coverage(spec())
    assert len(c.claims) == len(BASKET)
    for row in c.claims:
        assert row["bill"] > 0
        assert 0 <= row["share_paid"] <= 1
        assert row["outcome"]
        assert row["bill"] == pytest.approx(
            row["policy_pays"] + row["you_pay"], abs=1)


def test_the_second_basket_also_scores():
    c = coverage(spec(), BASKET_B)
    assert c.score is not None
    assert len(c.claims) == len(BASKET_B)


# ----------------------------------- the defaults are recorded, not hidden

def test_every_assumed_field_is_named_in_defaults_used():
    c = coverage(spec(copay=None, exempt=None))
    text = " ".join(c.defaults_used).lower()
    assert "co-pay" in text
    assert "exempt heads" in text
    assert c.as_dict()["n_defaults"] == len(c.defaults_used)


def test_a_fully_stated_policy_uses_fewer_defaults():
    vague = coverage(spec(copay=None, exempt=None))
    stated = coverage(spec(copay=10, exempt=["pharmacy"]))
    assert len(stated.defaults_used) < len(vague.defaults_used)


def test_silence_is_never_rewarded_on_proportionate_deduction():
    """SCORES.md §4: a document that does not mention the clause is assumed to
    have it, because assuming otherwise would score silence as a benefit."""
    silent = spec()
    silent.room_rent.proportionate_deduction_applies = absent()
    c = coverage(silent)
    assert any("proportionate" in d for d in c.defaults_used)
    assert c.score <= coverage(spec(proportionate=False)).score + 1e-9


# --------------------------------------------- §5.4, clarity relations

def test_removing_flagged_clauses_never_lowers_the_clarity_score():
    messy = clarity(MESSY, "m.pdf", TITLES, ALL_ELIGIBLE).score
    clean = clarity(CLEAN, "c.pdf", TITLES, ALL_ELIGIBLE).score
    assert clean >= messy


def test_discretionary_language_is_penalised():
    c = clarity(MESSY, "m.pdf", TITLES, ALL_ELIGIBLE)
    assert c.penalties["D2 discretionary language"] > 0


def test_a_dangling_reference_is_penalised():
    c = clarity(MESSY, "m.pdf", TITLES, ALL_ELIGIBLE)
    assert c.penalties["D3 dangling references"] > 0


def test_no_definitions_section_is_penalised_by_its_stated_weight():
    c = clarity("BENEFITS\nThe Company indemnifies.", "x.pdf", TITLES,
                ALL_ELIGIBLE)
    assert c.penalties["no definitions section"] == PENALTY["no_definitions"]


def test_each_penalty_respects_its_cap():
    spammy = CLEAN + ("Payable at the sole discretion of the Company. "
                      "In the opinion of the Company. "
                      "To the satisfaction of the Company. "
                      "As determined by the Company. " * 50)
    c = clarity(spammy, "s.pdf", TITLES, ALL_ELIGIBLE)
    assert c.penalties["D2 discretionary language"] <= PENALTY["discretion_cap"]


# ------------------------------- a detector only counts once it is checked

def test_an_unchecked_detector_does_not_contribute():
    none_eligible = clarity(MESSY, "m.pdf", TITLES, {})
    assert "D2 discretionary language" not in none_eligible.penalties
    assert "D1 undefined terms" not in none_eligible.penalties


def test_a_detector_below_the_precision_floor_is_excluded_and_named():
    weak = {"D2": {"detector": "D2", "precision": 0.5}}
    c = clarity(MESSY, "m.pdf", TITLES, weak)
    assert "D2 discretionary language" not in c.penalties
    assert "D2" in c.excluded_detectors


def test_the_precision_floor_is_the_one_scores_md_states():
    assert PRECISION_FLOOR == 0.80


# -------------------------------------------------- §5.5, bounds

@pytest.mark.parametrize("kwargs", [
    {}, {"copay": 50}, {"room_cap_pct": 0.1}, {"room_cap_pct": 10},
    {"proportionate": False}, {"exempt": ["pharmacy"]},
])
def test_both_scores_stay_in_range(kwargs):
    cov = coverage(spec(**kwargs))
    assert cov.score is None or 0 <= cov.score <= 100
    cl = clarity(MESSY, "m.pdf", TITLES, ALL_ELIGIBLE)
    assert 0 <= cl.score <= 100


def test_the_scores_are_never_merged_into_one_number():
    """Two scores, kept apart. A wording can be clear and stingy."""
    cov, cl = coverage(spec()), clarity(CLEAN, "c.pdf", TITLES, ALL_ELIGIBLE)
    assert set(cov.as_dict()) & set(cl.as_dict()) <= {"score"}


# -------------------------------------- the computed results on disk

def test_the_published_run_matches_what_scores_md_promises():
    path = ROOT / "results" / "v1_scores.json"
    if not path.exists():
        pytest.skip("run scripts/run_policy_scores.py first")
    body = json.loads(path.read_text(encoding="utf-8"))
    s = body["summary"]
    assert s["n_coverage_scored"] + s["n_no_room_rule"] == s["n_specs"]
    assert body["on_screen"].startswith("These scores describe the wording")
    for p in body["policies"]:
        c = p["coverage"]
        assert (c["score"] is None) == bool(c["reason"])
        if c["score"] is not None:
            assert c["n_defaults"] == len(c["defaults_used"])


# ---------------------------- exclusions in the coverage score (16 Nov 2026)
#
# Owner's decision of 16 November: the coverage score applies each policy's
# own exclusions. Until then `_policy_dict` -> `build_policy` gave every
# scored policy an empty exclusion list, so the basket's maternity claim was
# paid on policies that exclude maternity (reports/A0_engine_fixes.md §5).

def _with_exclusions(s: PolicySpec, codes: list[str], *, maternity_wait=None):
    from bima.schemas.policy_spec import Exclusion, WaitingPeriod
    s.exclusions = sourced(
        [Exclusion(code=c, title=TITLES[c], text=TITLES[c], is_standard=True)
         for c in codes], doc_id=DOC, page=2, quote="Exclusions")
    waits = [w for w in s.waiting_periods.value if w.kind != "maternity"]
    if maternity_wait is not None:
        waits.append(WaitingPeriod(kind="maternity", months=maternity_wait))
    s.waiting_periods = sourced(waits, doc_id=DOC, page=2, quote="Waiting periods")
    return s


def _maternity_row(c):
    return next(r for r in c.claims if r["key"] == "maternity")


def test_a_maternity_exclusion_repudiates_the_baskets_maternity_claim():
    base = coverage(_with_exclusions(spec(), []))
    excluded = coverage(_with_exclusions(spec(), ["Excl18"]))
    row = _maternity_row(excluded)
    assert row["repudiated"] and row["policy_pays"] == 0
    assert any("Excl18" in g for g in row["grounds"])
    assert excluded.score < base.score


def test_a_policy_with_maternity_cover_is_not_barred_by_excl18():
    """A maternity waiting period means maternity is covered once served; the
    basket's maternity claim falls at 48 months, after a 24-month wait."""
    covered = coverage(_with_exclusions(spec(), ["Excl18"], maternity_wait=24))
    row = _maternity_row(covered)
    assert not any("Excl18" in g for g in row["grounds"])


def test_an_exclusion_never_raises_the_coverage_score():
    for codes in (["Excl18"], ["Excl04", "Excl18"], ["Excl08", "Excl15"]):
        assert (coverage(_with_exclusions(spec(), codes)).score
                <= coverage(_with_exclusions(spec(), [])).score)
