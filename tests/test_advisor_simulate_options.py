"""A6's three keyword options on ``bima.advisor.simulate.simulate``.

A6 ("My policies") runs the advisor's basket through ``simulate`` on policies
the household already holds. It needs three things the advisor does not:

* ``admit_on``: admit every claim on one date (the report date) instead of the
  policy's fifth year;
* ``ages_at``: the date the members' ages are given at, so a member aged 58
  today is 58 on a claim admitted today (the advisor ages members from the
  start, because its start is the day the report is made);
* ``sum_insured_already_used`` and ``exclusion_exceptions``: passed straight to
  the engine's ``ClaimInput`` (a floater drawn down by an earlier claim; a
  maternity benefit the schedule carries).

Each is checked against the engine called by hand, and the defaults are
checked to leave the advisor's behaviour unchanged.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from bima.advisor.simulate import simulate
from bima.engine.claims import adjudicate
from bima.household.basket import Basket, personal_basket
from bima.household.profile import from_payload
from bima.personal.policy import PersonalPolicy, effective_spec, from_user, load_spec
from bima.schemas.claim import ChargeHead, ClaimInput, ClaimLine

SPEC = "9b577e1226bbfde5"          # Star Health Assure (A2's worked example)
TODAY = date(2026, 11, 28)


def _basket(age=58, sex="male", plans_child=False):
    p = from_payload({"members": [{"age": age, "sex": sex, "relation": "self"}],
                      "sum_insured": 300000, "plans_child": plans_child})
    return personal_basket(p, price_level=Decimal(1))


def _by_hand(spec, claim, *, si, inception, admission, age, used=Decimal(0), exc=()):
    eff = effective_spec(PersonalPolicy(spec=spec, sum_insured=from_user(si)))
    lines = [ClaimLine(line_id=f"L{j:03d}", description=label, head=ChargeHead(head),
                       amount=amount) for j, (head, label, amount) in enumerate(claim.lines)]
    return adjudicate(eff, ClaimInput(
        claim_id="x", policy_inception=inception, admission_date=admission,
        discharge_date=admission + timedelta(days=claim.rule.days), lines=lines,
        room_rate_charged=claim.room_rate,
        room_category_occupied="Room at the hospital you would use",
        insured_age=age, diagnosis=claim.rule.diagnosis, is_pre_existing=False,
        is_accident=False, sum_insured_already_used=used,
        exclusion_exceptions=list(exc)))


def test_defaults_are_the_advisors_fifth_year_and_ageing():
    spec = load_spec(SPEC)
    run = simulate(spec, _basket(), sum_insured=Decimal(300000), start=TODAY)
    for c in run.claims:
        assert c.admission == date(2030, 11, 28)
        assert c.age_at_claim == 62


def test_admit_on_and_ages_at_match_the_engine_by_hand():
    spec = load_spec(SPEC)
    inception = date(2022, 1, 1)
    b = _basket()
    run = simulate(spec, b, sum_insured=Decimal(300000), start=inception,
                   admit_on=TODAY, ages_at=TODAY)
    for got, claim in zip(run.claims, b.claims, strict=True):
        assert got.admission == TODAY and got.age_at_claim == 58
        want = _by_hand(spec, claim, si=Decimal(300000), inception=inception,
                        admission=TODAY, age=58)
        assert got.policy_pays == want.payable_amount
        assert got.bill == want.gross_amount


def test_sum_insured_already_used_is_passed_to_the_engine():
    spec = load_spec(SPEC)
    b = _basket()
    angio = next(c for c in b.claims if c.rule.key == "angioplasty")
    one = Basket([angio], b.price_level, b.room_rate)
    fresh = simulate(spec, one, sum_insured=Decimal(300000), start=date(2020, 1, 1),
                     admit_on=TODAY, ages_at=TODAY).claims[0]
    used = simulate(spec, one, sum_insured=Decimal(300000), start=date(2020, 1, 1),
                    admit_on=TODAY, ages_at=TODAY,
                    sum_insured_already_used=Decimal(250000)).claims[0]
    want = _by_hand(spec, angio, si=Decimal(300000), inception=date(2020, 1, 1),
                    admission=TODAY, age=58, used=Decimal(250000))
    assert used.policy_pays == want.payable_amount
    assert used.policy_pays <= Decimal(50000) < fresh.policy_pays


def test_exclusion_exceptions_lift_the_maternity_exclusion_as_the_engine_does():
    spec = load_spec(SPEC)
    b = _basket(age=30, sex="female", plans_child=True)
    plain = simulate(spec, b, sum_insured=Decimal(300000), start=date(2020, 1, 1),
                     admit_on=TODAY, ages_at=TODAY)
    lifted = simulate(spec, b, sum_insured=Decimal(300000), start=date(2020, 1, 1),
                      admit_on=TODAY, ages_at=TODAY, exclusion_exceptions=("Excl18",))
    for a, c, claim in zip(plain.claims, lifted.claims, b.claims, strict=True):
        want = _by_hand(spec, claim, si=Decimal(300000), inception=date(2020, 1, 1),
                        admission=TODAY, age=30, exc=("Excl18",))
        assert c.policy_pays == want.payable_amount
        if claim.rule.is_maternity:
            assert a.policy_pays == 0 and a.grounds
