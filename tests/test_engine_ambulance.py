"""Road ambulance on the bill: IRDAI List I item 67, and the policy's own cap.

The owner's decision (lead prompt L8(b), 26 Nov 2026): an ambulance charge is
not payable as a bill line (IRDAI List I, item 67, "AMBULANCE"), but a policy
that states its own capped ambulance benefit (``PolicySpec.ambulance_benefit``,
read by Track B's parser since 4fc1a37) still pays it up to that cap.

Primary source for the list item: Master Circular on Standardization of Health
Insurance Products, IRDAI/HLT/REG/CIR/193/07/2020, Section 1, Annexure I,
"List I - Optional Items" ("Items specified in the list are the Optional Items
to which Insurers may offer coverage"), item 67 "AMBULANCE", p. 28 of 155; the
same item is no. 67 of Annexure-A List I of the standard product (p. 137),
whose own wording pays "road Ambulance subject to a maximum of Rs.2000/- per
hospitalisation" (clause 4.1.1 v, p. 121).

Every case below is worked by hand in its docstring. All bills are synthetic.
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal

import pytest

from bima.engine.claims import adjudicate
from bima.eval import metamorphic as mm
from bima.eval.gate import deduction_interval, gate
from bima.schemas.build import absent, sourced
from bima.schemas.claim import ChargeHead
from bima.schemas.policy_spec import CoPay, Limit, LimitBasis

from .test_claims_engine import line, make_claim, make_spec

ABS = LimitBasis.ABSOLUTE


def with_ambulance(spec, amount: str | None, per: str = "hospitalisation",
                   basis: LimitBasis = ABS, percent: str | None = None):
    """The spec with an ambulance benefit stated at clause 4.7, page 5."""
    if amount is None and basis is ABS:
        return spec.model_copy(update={"ambulance_benefit": absent()})
    lim = Limit(basis=basis, amount=Decimal(amount) if amount else None,
                percent=Decimal(percent) if percent else None, per=per)
    return spec.model_copy(update={
        "ambulance_benefit": sourced(lim, page=5, clause_id="4.7")})


def bill(*extra):
    """Room 20,000, doctor 30,000, plus the given lines."""
    return make_claim([line("Room 4 days", ChargeHead.ROOM, "20000"),
                       line("Surgeon fees", ChargeHead.DOCTOR, "30000"), *extra])


def amb(amount: str, desc: str = "Ambulance charges", **kw):
    return line(desc, ChargeHead.AMBULANCE, amount, **kw)


def plain():
    """No room cap, no proportionate clause, nothing else that deducts."""
    return make_spec(room_limit=None, proportionate=None)


# ------------------------------------------------------------ known answers


def test_no_ambulance_benefit_stated_makes_the_line_not_payable():
    """53,000 billed; the policy states no ambulance benefit.
    ambulance 3,000 off (List I item 67)       payable 50,000."""
    result = adjudicate(with_ambulance(plain(), None), bill(amb("3000")))
    [step] = result.steps
    assert step.rule_id == "ambulance_list_i"
    assert step.amount == Decimal("3000.00")
    assert "193/07/2020" in step.clause_id
    assert "item 67" in step.explanation
    assert result.payable_amount == Decimal("50000.00")


def test_a_stated_benefit_pays_up_to_its_cap():
    """Cap 2,000 per hospitalisation; ambulance billed 3,000.
    1,000 above the cap off                    payable 52,000.
    The step cites the policy's own clause, not the circular."""
    result = adjudicate(with_ambulance(plain(), "2000"), bill(amb("3000")))
    [step] = result.steps
    assert step.rule_id == "ambulance_benefit_cap"
    assert step.amount == Decimal("1000.00")
    assert (step.clause_id, step.page) == ("4.7", 5)
    assert result.payable_amount == Decimal("52000.00")


def test_a_charge_within_the_cap_is_paid_in_full():
    """Cap 5,000; ambulance 3,000: nothing deducted, payable 53,000."""
    result = adjudicate(with_ambulance(plain(), "5000"), bill(amb("3000")))
    assert result.steps == []
    assert result.payable_amount == Decimal("53000.00")


def test_the_cap_is_shared_by_every_ambulance_line_on_the_bill():
    """Two trips of 1,500 against a 2,000 cap per hospitalisation:
    3,000 billed, 2,000 allowed, 1,000 off     payable 52,000."""
    claim = bill(amb("1500", "Ambulance pick-up"), amb("1500", "Ambulance drop"))
    result = adjudicate(with_ambulance(plain(), "2000"), claim)
    [step] = result.steps
    assert step.amount == Decimal("1000.00")
    assert result.payable_amount == Decimal("52000.00")


def test_the_ambulance_cut_comes_before_the_co_pay():
    """Cap 2,000, ambulance 3,000, 10% co-pay.
    53,000 - 1,000 = 52,000; co-pay 5,200       payable 46,800."""
    spec = with_ambulance(make_spec(room_limit=None, proportionate=None,
                                    co_pay=CoPay(percent=Decimal("10"))), "2000")
    result = adjudicate(spec, bill(amb("3000")))
    assert [s.rule_id for s in result.steps] == ["ambulance_benefit_cap", "co_pay"]
    assert result.payable_amount == Decimal("46800.00")


def test_an_ambulance_line_already_marked_non_payable_is_cut_once():
    """'Ambulance collar' is List I item 49 in its own right. It is cut as a
    non-payable item and is not counted against the ambulance cap again.
    53,000 + 400 billed; 400 off               payable 53,000."""
    collar = amb("400", "Ambulance collar", is_non_payable=True,
                 non_payable_reason="IRDAI Annexure I List I: not payable")
    result = adjudicate(with_ambulance(plain(), "2000"), bill(amb("3000"), collar))
    by_rule = {s.rule_id: s.amount for s in result.steps}
    assert by_rule == {"non_payable_items": Decimal("400.00"),
                       "ambulance_benefit_cap": Decimal("1000.00")}
    assert result.payable_amount == Decimal("52000.00")


def test_a_per_policy_year_cap_warns_that_earlier_use_is_unknown():
    result = adjudicate(with_ambulance(plain(), "2000", per="policy_year"),
                        bill(amb("1500")))
    assert result.payable_amount == Decimal("51500.00")
    assert any("policy year" in w and "ambulance" in w.lower() for w in result.warnings)


def test_an_unstated_basis_is_applied_per_hospitalisation_with_a_warning():
    result = adjudicate(with_ambulance(plain(), "1000", per="unstated"),
                        bill(amb("1500")))
    assert result.payable_amount == Decimal("51000.00")
    assert any("ambulance" in w.lower() and "per" in w for w in result.warnings)


def test_a_percent_cap_with_no_sum_insured_is_not_applied_and_says_so():
    """1% of an unknown sum insured cannot be resolved: nothing is cut, and
    the warning says the figure is an upper bound."""
    spec = with_ambulance(make_spec(sum_insured=None, room_limit=None, proportionate=None),
                          None, basis=LimitBasis.PCT_SUM_INSURED, percent="1")
    result = adjudicate(spec, bill(amb("3000")))
    assert not any(s.rule_id.startswith("ambulance") for s in result.steps)
    assert any("ambulance" in w.lower() and "upper bound" in w for w in result.warnings)


def test_a_percent_cap_resolves_against_the_sum_insured():
    """0.5% of 5,00,000 = 2,500; ambulance 3,000: 500 off, payable 52,500."""
    spec = with_ambulance(plain(), None, basis=LimitBasis.PCT_SUM_INSURED, percent="0.5")
    result = adjudicate(spec, bill(amb("3000")))
    assert result.payable_amount == Decimal("52500.00")


def test_proportionate_scaling_uses_only_the_allowed_ambulance_amount():
    """Room capped at 5,000/day, charged 10,000/day for 2 days; the policy
    exempts pharmacy only, so ambulance is scaled.

    gross          20,000 + 30,000 + 3,000            = 53,000
    ambulance      3,000 - cap 2,000                  =  1,000 off
    room excess    (10,000 - 5,000) x 2               = 10,000 off
    ratio          5,000 / 10,000                     = 0.5
    proportionate  (30,000 + 2,000) x 0.5             = 16,000 off
    payable                                           = 26,000
    """
    spec = with_ambulance(make_spec(
        room_limit=Limit(basis=ABS, amount=Decimal("5000"), per="day"),
        exempt_heads=["pharmacy"]), "2000")
    claim = make_claim([line("Room 2 days", ChargeHead.ROOM, "20000"),
                        line("Surgeon fees", ChargeHead.DOCTOR, "30000"), amb("3000")],
                       room_rate_charged=Decimal("10000"), room_days=2)
    result = adjudicate(spec, claim)
    by_rule = {s.rule_id: s.amount for s in result.steps}
    assert by_rule["ambulance_benefit_cap"] == Decimal("1000.00")
    assert by_rule["room_rent_proportionate"] == Decimal("16000.00")
    assert result.payable_amount == Decimal("26000.00")


def test_the_default_exempt_heads_still_spare_the_allowed_ambulance_amount():
    """Same bill, no exempt list in the policy: the default exempts ambulance.
    proportionate  30,000 x 0.5 = 15,000      payable 53,000 - 1,000 - 10,000
    - 15,000 = 27,000."""
    spec = with_ambulance(make_spec(
        room_limit=Limit(basis=ABS, amount=Decimal("5000"), per="day")), "2000")
    claim = make_claim([line("Room 2 days", ChargeHead.ROOM, "20000"),
                        line("Surgeon fees", ChargeHead.DOCTOR, "30000"), amb("3000")],
                       room_rate_charged=Decimal("10000"), room_days=2)
    assert adjudicate(spec, claim).payable_amount == Decimal("27000.00")


def test_a_repudiated_claim_takes_no_ambulance_step():
    from bima.schemas.policy_spec import WaitingPeriod
    spec = with_ambulance(make_spec(room_limit=None, proportionate=None, waiting_periods=[
        WaitingPeriod(kind="initial", months=1)]), None)
    claim = make_claim([amb("3000")], policy_inception=date(2024, 5, 20))
    result = adjudicate(spec, claim)
    assert result.payable_amount == 0 and result.steps == []


# ------------------------------------------------------------ the gate


@pytest.mark.parametrize("cap", [None, "1000", "2000", "5000"])
def test_the_gate_accepts_the_engine_with_an_ambulance_line(cap):
    spec = with_ambulance(make_spec(
        room_limit=Limit(basis=ABS, amount=Decimal("5000"), per="day"),
        co_pay=CoPay(percent=Decimal("10"))), cap)
    claim = make_claim([line("Room 2 days", ChargeHead.ROOM, "20000"),
                        line("Surgeon fees", ChargeHead.DOCTOR, "30000"), amb("3000")],
                       room_rate_charged=Decimal("10000"), room_days=2)
    paid = adjudicate(spec, claim).payable_amount
    verdict = gate(spec, claim, paid)
    assert not verdict.flagged, verdict.violations


def test_the_gate_floor_counts_the_ambulance_cut():
    """The cut is fixed by the contract, so the least possible deduction
    includes it: with nothing else deducting, D_lo is the 3,000 itself
    (less the gate's rounding allowance)."""
    d_lo, d_hi = deduction_interval(with_ambulance(plain(), None), bill(amb("3000")))
    assert Decimal("2999") <= d_lo <= Decimal("3000") <= d_hi


# ------------------------------------------------------------ metamorphic


CAPS = [None, "0", "500", "1000", "2000", "3000", "10000"]


@pytest.mark.parametrize("amount", ["800", "2500", "6000"])
def test_a_higher_cap_never_pays_less(amount):
    """Monotone in the cap: no benefit <= cap 0 <= 500 <= ... <= 10,000."""
    pays = [adjudicate(with_ambulance(plain(), c), bill(amb(amount))).payable_amount
            for c in CAPS]
    assert pays == sorted(pays), pays


@pytest.mark.parametrize("cap", CAPS)
@pytest.mark.parametrize("amount", ["800", "2500", "6000"])
def test_an_ambulance_line_adds_at_most_the_smaller_of_charge_and_cap(cap, amount):
    """Adding an ambulance line of a moves the payable by between 0 and
    min(a, cap); with no benefit stated, by exactly 0."""
    spec = with_ambulance(make_spec(room_limit=None, proportionate=None,
                                    co_pay=CoPay(percent=Decimal("20"))), cap)
    without = adjudicate(spec, bill()).payable_amount
    with_it = adjudicate(spec, bill(amb(amount))).payable_amount
    ceiling = Decimal(0) if cap is None else min(Decimal(amount), Decimal(cap))
    assert Decimal(0) <= with_it - without <= ceiling


def _ambulance_cases():
    rng = random.Random(67)
    cases = []
    for i in range(24):
        cap = rng.choice(CAPS)
        spec = with_ambulance(make_spec(
            room_limit=Limit(basis=ABS, amount=Decimal(rng.choice(["4000", "8000"])), per="day"),
            exempt_heads=rng.choice([None, ["pharmacy"], ["pharmacy", "ambulance"]]),
            co_pay=rng.choice([None, CoPay(percent=Decimal("10"))]),
            deductible=rng.choice([None, Decimal("5000")])), cap)
        rate = Decimal(rng.choice(["3000", "6000", "9000"]))
        days = rng.randint(1, 5)
        lines = [line("Room", ChargeHead.ROOM, str(rate * days)),
                 line("Surgeon", ChargeHead.DOCTOR, str(rng.randint(10, 60) * 1000)),
                 line("Medicines", ChargeHead.PHARMACY, str(rng.randint(2, 20) * 1000))]
        lines += [amb(str(rng.randint(5, 40) * 100), f"Ambulance trip {j}")
                  for j in range(rng.randint(1, 2))]
        # The stay matches the room days: MR11 re-prices the room over the
        # length of stay.
        claim = make_claim(lines, claim_id=f"AMB{i}", room_rate_charged=rate,
                           admission_date=date(2024, 6, 1),
                           discharge_date=date(2024, 6, 1) + timedelta(days=days))
        cases.append((spec, claim))
    return cases


def test_every_metamorphic_relation_holds_on_bills_with_ambulance_lines():
    """The thirteen relations, on bills that carry ambulance charges under
    policies with no benefit, a zero cap and caps that do and do not bind.
    MR6 needs the cap scaled with the other rupee limits and MR13 needs it
    lifted with the other per-claim caps."""
    results = mm.run_suite(_ambulance_cases(), seed=67)
    failed = [(r.relation, [f.detail for f in r.failures[:2]]) for r in results if r.failures]
    assert not failed, failed
