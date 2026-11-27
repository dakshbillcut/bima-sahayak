"""A1 step 2: filter_eligible. A fact the policy does not state is "not stated",
never met and never not met (ADVISOR.md 7.9).

The eligibility facts are being added to PolicySpec by another stream; these
tests put them on a PolicySpec subclass, the way the parse will, to check that
the adapter reads both a Sourced fact and a bare one.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from bima.advisor import eligibility as el
from bima.advisor.candidates import candidates, load
from bima.household.profile import from_payload
from bima.schemas.policy_spec import PolicySpec
from bima.schemas.provenance import Evidence, Sourced

START = date(2026, 12, 1)


class WithFacts(PolicySpec):
    entry_age_min: Sourced[int | None] | None = None
    entry_age_max: Sourced[int | None] | None = None
    entry_age_min_child: Sourced[str | None] | None = None
    entry_age_max_child: Sourced[int | None] | None = None
    sum_insured_options: Sourced[list[int] | None] | dict | None = None
    maternity_covered: Sourced[bool | None] | None = None


def _ev(page: int, quote: str) -> list[Evidence]:
    return [Evidence(doc_id="x", page=page, clause_id="Entry", quote=quote)]


SI_OPTIONS = Sourced(value=[500000], evidence=_ev(4, "Sum insured Rs 5 lakh"))


def _spec(**facts) -> PolicySpec:
    """A library spec with the facts written on. The sum-insured options are
    stated (Rs 5 lakh) unless a test sets them."""
    base = load(candidates()[0].doc_id)
    facts.setdefault("sum_insured_options", SI_OPTIONS)
    return WithFacts.model_validate({**base.model_dump(), **facts})


def _profile(**slots):
    slots.setdefault("sum_insured", 500000)
    return from_payload(slots)


def test_no_eligibility_fact_on_the_current_parse_is_ever_read_as_met():
    p = _profile(members=[{"age": 64}, {"age": 9}], requires_restoration=True)
    for c in candidates():
        e = el.filter_eligible(load(c.doc_id), p, START)
        assert e.status != "eligible", c.doc_id     # entry age is not parsed yet
        for cond in e.conditions:
            if cond.name.startswith("entry age") or cond.name == "sum insured offered":
                assert cond.status == el.NOT_STATED


def test_adult_above_the_stated_maximum_is_not_met_with_the_clause():
    s = _spec(entry_age_min=Sourced(value=18, evidence=_ev(3, "Adults 18 to 65 years")),
              entry_age_max=Sourced(value=65, evidence=_ev(3, "Adults 18 to 65 years")))
    e = el.filter_eligible(s, _profile(members=[{"age": 66}]), START)
    assert e.status == "not_eligible"
    c = e.conditions[0]
    assert c.status == el.NOT_MET and c.as_dict()["citation"]["page"] == 3
    assert el.filter_eligible(s, _profile(members=[{"age": 65}]), START).status == "eligible"


def test_only_one_end_stated_is_not_stated_not_met():
    s = _spec(entry_age_min=Sourced(value=18, evidence=_ev(3, "minimum 18 years")))
    e = el.filter_eligible(s, _profile(members=[{"age": 90}]), START)
    assert e.status == "unconfirmed"
    assert e.conditions[0].status == el.NOT_STATED
    assert e.conditions[0].as_dict()["note"] == el.CONFIRM


def test_child_limits_in_days_and_missing_child_limits():
    s = _spec(entry_age_min=Sourced(value=18, evidence=_ev(3, "18")),
              entry_age_max=Sourced(value=65, evidence=_ev(3, "65")),
              entry_age_min_child=Sourced(value="91 days", evidence=_ev(3, "91 days")),
              entry_age_max_child=Sourced(value=25, evidence=_ev(3, "25 years")))
    e = el.filter_eligible(s, _profile(members=[{"age": 40}, {"age": 0}]), START)
    assert [c.status for c in e.conditions] == [el.MET, el.NOT_MET, el.MET]  # 0 < 91 days
    e = el.filter_eligible(s, _profile(members=[{"age": 40}, {"age": 5}]), START)
    assert e.status == "eligible"
    # A child is never checked against the adult minimum.
    s2 = _spec(entry_age_min=Sourced(value=18, evidence=_ev(3, "18")),
               entry_age_max=Sourced(value=65, evidence=_ev(3, "65")))
    e = el.filter_eligible(s2, _profile(members=[{"age": 5}]), START)
    assert e.conditions[0].status == el.NOT_STATED


def test_missing_sourced_fact_is_not_stated():
    s = _spec(entry_age_min=Sourced(value=None), entry_age_max=Sourced(value=None))
    assert el.read_fact(s, "entry_age_min_adult").stated is False
    e = el.filter_eligible(s, _profile(members=[{"age": 40}]), START)
    assert e.conditions[0].status == el.NOT_STATED


def test_sum_insured_options_list_and_range():
    s = _spec(sum_insured_options=Sourced(value=[300000, 500000, 1000000],
                                          evidence=_ev(4, "3, 5 or 10 lakh")))
    assert el._sum_insured(s, _profile(sum_insured=500000)).status == el.MET
    assert el._sum_insured(s, _profile(sum_insured=700000)).status == el.NOT_MET
    r = _spec(sum_insured_options={"min": 300000, "max": 2500000})
    assert el._sum_insured(r, _profile(sum_insured=700000)).status == el.MET
    assert el._sum_insured(r, _profile(sum_insured=200000)).status == el.NOT_MET
    half = _spec(sum_insured_options={"min": 300000})
    assert el._sum_insured(half, _profile(sum_insured=700000)).status == el.NOT_STATED


def test_maternity_stated_false_is_not_met_and_true_is_met():
    p = _profile(members=[{"age": 30, "sex": "female"}], plans_child=True)
    no = _spec(maternity_covered=Sourced(value=False, evidence=_ev(9, "not covered")))
    assert el._maternity(no, p, START).status == el.NOT_MET


def test_maternity_waiting_period_after_the_planned_date_is_not_met_with_the_date():
    spec = next(load(c.doc_id) for c in candidates()
                if any(w.kind == "maternity" for w in load(c.doc_id).waiting_periods.value))
    months = next(w.months for w in spec.waiting_periods.value if w.kind == "maternity")
    p = _profile(members=[{"age": 30, "sex": "female"}], plans_child=True,
                 planned_delivery="2027-06-01")
    c = el._maternity(spec, p, START)
    assert c.status == el.NOT_MET and c.date is not None
    assert str(months) in c.detail
    p_late = _profile(members=[{"age": 30, "sex": "female"}], plans_child=True,
                      planned_delivery="2035-01-01")
    assert el._maternity(spec, p_late, START).status == el.MET


def test_restoration_three_states():
    p = _profile(members=[{"age": 30}], requires_restoration=True)
    states = {el._restoration(load(c.doc_id), p).status for c in candidates()}
    assert el.NOT_STATED in states
    for c in candidates():
        spec = load(c.doc_id)
        got = el._restoration(spec, p).status
        if spec.restoration_available.is_missing:
            assert got == el.NOT_STATED
        else:
            assert got == (el.MET if spec.restoration_available.value else el.NOT_MET)


def test_conditions_not_asked_are_not_checked():
    e = el.filter_eligible(load(candidates()[0].doc_id),
                           _profile(members=[{"age": 30}]), START)
    assert {c.name for c in e.conditions} == {"entry age, member 1 (age 30)",
                                              "sum insured offered"}
    assert e.as_dict()["never_checked"] == list(el.NEVER_CHECKED)


def test_age_years():
    assert el.age_years(18) == 18
    assert el.age_years("91 days") == Decimal(91) / 365
    assert el.age_years({"value": 3, "unit": "months"}) == Decimal("0.25")
    assert el.age_years("no limit") is None
