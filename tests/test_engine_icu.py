"""The engine's ICU path, exercised (A0.3, November).

Track B's finding 9: the synthetic claim generator never sets ``icu_days``, so
across every experiment the ICU branch of the engine ran in exactly one unit
test. These are hand-computed cases for that branch, and one for what it does
not do, so the limit is on record rather than discovered in a demo.

How the engine treats ICU today: a claim with ``icu_days > 0`` is an ICU stay.
The ICU limit replaces the normal-room limit, ``room_rate_charged`` is read as
the ICU rate, and the excess runs over the whole length of stay.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from bima.engine.claims import adjudicate
from bima.eval import metamorphic as mm
from bima.eval.gate import gate
from bima.schemas.claim import ChargeHead
from bima.schemas.policy_spec import CoPay, Limit, LimitBasis

from .test_claims_engine import line, make_claim, make_spec

PCT = LimitBasis.PCT_SUM_INSURED


def icu_spec(**kw):
    defaults = dict(
        room_limit=Limit(basis=PCT, percent=Decimal("1"), per="day"),
        icu_limit=Limit(basis=PCT, percent=Decimal("2"), per="day"),
        exempt_heads=["pharmacy", "consumables", "implant"],
    )
    defaults.update(kw)
    return make_spec(**defaults)


def icu_claim(rate: str, days: int = 3, **kw):
    """Three ICU days: ICU charge, doctor 60,000, pharmacy 30,000."""
    return make_claim(
        [line(f"ICU {days} days", ChargeHead.ICU, str(Decimal(rate) * days)),
         line("Intensivist fees", ChargeHead.DOCTOR, "60000"),
         line("Pharmacy", ChargeHead.PHARMACY, "30000")],
        admission_date=date(2024, 6, 1), discharge_date=date(2024, 6, 1 + days),
        room_rate_charged=Decimal(rate), icu_days=days, **kw)


def test_icu_within_a_percent_of_sum_insured_cap_pays_in_full():
    """2% of 5,00,000 = 10,000 a day. Charged 9,000: nothing deducted.
    27,000 + 60,000 + 30,000 = 1,17,000."""
    result = adjudicate(icu_spec(), icu_claim("9000"))
    assert result.steps == []
    assert result.payable_amount == Decimal("117000.00")


def test_icu_above_the_cap_loses_the_excess_and_scales_associated_heads():
    """Charged 15,000 against 10,000 for 3 days.

    excess         (15,000 - 10,000) x 3            = 15,000
    ratio          10,000 / 15,000                   = 0.666667
    proportionate  60,000 x (1 - 0.666667)           = 19,999.98
                   (doctor only: pharmacy is exempt, ICU is capped already)
    payable        1,35,000 - 15,000 - 19,999.98     = 1,00,000.02
    """
    result = adjudicate(icu_spec(), icu_claim("15000"))
    by_rule = {s.rule_id: s for s in result.steps}
    assert by_rule["room_rent_cap"].amount == Decimal("15000.00")
    assert by_rule["room_rent_cap"].clause_id == "4.2", "must cite the ICU clause"
    assert by_rule["room_rent_proportionate"].amount == Decimal("19999.98")
    assert result.payable_amount == Decimal("100000.02")


def test_the_normal_room_cap_is_not_applied_to_an_icu_stay():
    """A policy that caps the ward and is silent on ICU does not cap ICU.
    15,000 a day would breach a 5,000 ward cap threefold; nothing is cut."""
    spec = icu_spec(icu_limit=None)
    result = adjudicate(spec, icu_claim("15000"))
    assert result.steps == []
    assert result.payable_amount == Decimal("135000.00")


def test_icu_cap_then_co_pay_in_that_order():
    """The excess comes off first, then 10% of what is left.
    proportionate off: 1,35,000 - 15,000 = 1,20,000; co-pay 12,000; 1,08,000."""
    spec = icu_spec(proportionate=False, co_pay=CoPay(percent=Decimal("10")))
    result = adjudicate(spec, icu_claim("15000"))
    assert [s.rule_id for s in result.steps] == ["room_rent_cap", "co_pay"]
    assert result.payable_amount == Decimal("108000.00")


def test_the_gate_accepts_the_engine_on_an_icu_claim():
    spec, claim = icu_spec(), icu_claim("15000")
    verdict = gate(spec, claim, adjudicate(spec, claim).payable_amount)
    assert not verdict.flagged, verdict.violations
    assert verdict.p_lo <= Decimal("100000.02") <= verdict.p_hi


def test_every_metamorphic_relation_holds_on_icu_claims():
    """The thirteen relations, on the branch the synthetic corpus never takes."""
    cases = [(icu_spec(), icu_claim(rate, days))
             for rate in ("8000", "10000", "12000", "15000", "25000")
             for days in (1, 3, 7)]
    cases += [(icu_spec(proportionate=False, co_pay=CoPay(percent=Decimal("20"))),
               icu_claim("18000", 5))]
    results = mm.run_suite(cases, seed=5)
    failed = [(r.relation, [f.detail for f in r.failures[:2]])
              for r in results if r.failures]
    assert not failed, failed
    by_id = {r.relation: r for r in results}
    assert by_id["MR11"].checked >= 6, "the ICU cap must actually bind in some"


def test_a_mixed_stay_is_treated_as_all_icu__known_limitation():
    """Two ICU days in a five-day stay: the engine has one room rate and one
    limit per claim, so it applies the ICU limit to all five days.

    Here that under-deducts. The ward was charged 8,000 against a 5,000 cap
    for three days (9,000 of excess a split calculation would find), but the
    single stated rate is the ICU's 9,000, inside the 10,000 ICU cap, so
    nothing is cut.

    This test pins the behaviour so a change is deliberate. A split
    calculation needs the rule for which ratio scales the associated charges
    on a mixed stay, taken from the primary source; it is an open item in
    PARKING_LOT.md, and the claim understander (A4) says so when a bill has
    both ward and ICU days.
    """
    claim = make_claim(
        [line("ICU 2 days", ChargeHead.ICU, "18000"),
         line("Ward 3 days", ChargeHead.ROOM, "24000"),
         line("Doctor", ChargeHead.DOCTOR, "40000")],
        admission_date=date(2024, 6, 1), discharge_date=date(2024, 6, 6),
        room_rate_charged=Decimal("9000"), icu_days=2)
    result = adjudicate(icu_spec(), claim)
    assert result.steps == []
    assert result.payable_amount == Decimal("82000.00")


def test_room_days_charges_the_ward_excess_on_ward_days_only():
    """The same five-day stay, entered the way the claim understander (A4)
    enters a mixed bill: the ward rate, and the three days it was charged for.

    ward excess    (8,000 - 5,000) x 3                = 9,000
    ratio          5,000 / 8,000                      = 0.625
    proportionate  40,000 x 0.375 (doctor only)       = 15,000
    payable        82,000 - 9,000 - 15,000            = 58,000

    Without ``room_days`` the excess would run over all five days (15,000),
    charging the ward's excess for the two days spent in ICU.

    What this still does not do: check the ICU's 9,000 a day against the ICU
    limit. One claim has one room limit.
    """
    lines = [line("ICU 2 days", ChargeHead.ICU, "18000"),
             line("Ward 3 days", ChargeHead.ROOM, "24000"),
             line("Doctor", ChargeHead.DOCTOR, "40000")]
    kw = dict(admission_date=date(2024, 6, 1), discharge_date=date(2024, 6, 6),
              room_rate_charged=Decimal("8000"))
    spec = icu_spec()

    result = adjudicate(spec, make_claim(lines, room_days=3, **kw))
    by_rule = {s.rule_id: s.amount for s in result.steps}
    assert by_rule == {"room_rent_cap": Decimal("9000.00"),
                       "room_rent_proportionate": Decimal("15000.00")}
    assert result.payable_amount == Decimal("58000.00")
    verdict = gate(spec, make_claim(lines, room_days=3, **kw), result.payable_amount)
    assert not verdict.flagged, verdict.violations

    whole_stay = adjudicate(spec, make_claim(lines, **kw))
    assert whole_stay.steps[0].amount == Decimal("15000.00")


def test_room_days_absent_means_the_whole_stay_as_before():
    claim = icu_claim("15000")
    assert claim.room_days is None
    assert claim.room_days_charged == claim.length_of_stay_days == 3
