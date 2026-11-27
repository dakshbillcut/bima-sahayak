"""A1 step 2: filter_eligible. A fact the policy does not state is "not stated",
never met and never not met (ADVISOR.md 7.9).

On the real eligibility fields of PolicySpec (library stream, merged 28 Nov):
``entry_age_min/max`` and ``child_entry_age_min/max`` (AgeBound),
``sum_insured_options`` (SumInsuredOptions), ``maternity_cover`` and
``maternity_waiting_months``.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from bima.advisor import eligibility as el
from bima.advisor.candidates import candidates, load
from bima.household.profile import from_payload
from bima.schemas.policy_spec import AgeBound, PolicySpec, SumInsuredOptions
from bima.schemas.provenance import Evidence, Sourced

START = date(2026, 12, 1)
NOT_STATED = Sourced(value=None)


def _ev(page: int, quote: str) -> list[Evidence]:
    return [Evidence(doc_id="x", page=page, clause_id="Entry", quote=quote)]


def _age(value, unit="years", page=3) -> Sourced:
    return Sourced(value=AgeBound(value=value, unit=unit), evidence=_ev(page, f"{value} {unit}"))


SI_5L = Sourced(value=SumInsuredOptions(amounts=[Decimal(500000)], min_amount=Decimal(500000),
                                        max_amount=Decimal(500000)),
                evidence=_ev(4, "Sum insured Rs 5 lakh"))
BLANK = {"entry_age_min": NOT_STATED, "entry_age_max": NOT_STATED,
         "child_entry_age_min": NOT_STATED, "child_entry_age_max": NOT_STATED,
         "sum_insured_options": SI_5L, "maternity_cover": NOT_STATED,
         "maternity_waiting_months": NOT_STATED}


def _spec(**facts) -> PolicySpec:
    """A library spec with its eligibility facts replaced: none stated except
    the sum-insured options (Rs 5 lakh), unless a test sets them."""
    base = load(candidates()[0].doc_id)
    return base.model_copy(update={**BLANK, **facts})


def _profile(**slots):
    slots.setdefault("sum_insured", 500000)
    return from_payload(slots)


def test_a_fact_not_stated_on_the_parse_is_never_read_as_met_or_not_met():
    p = _profile(members=[{"age": 64}, {"age": 9}], requires_restoration=True)
    seen_not_stated = 0
    for c in candidates():
        e = el.filter_eligible(load(c.doc_id), p, START)
        for cond in e.conditions:
            if cond.status == el.NOT_STATED:
                seen_not_stated += 1
            elif cond.name.startswith("entry age"):
                assert cond.fact is not None and cond.fact.stated, (c.doc_id, cond)
    assert seen_not_stated > 100          # fill is low: 13 of 110 state entry ages


def test_adapter_reads_the_merged_fields():
    stated = [c for c in candidates() if not load(c.doc_id).entry_age_min.is_missing]
    assert stated, "no candidate states an entry age"
    f = el.read_fact(load(stated[0].doc_id), "entry_age_min_adult")
    assert f.stated and f.field == "entry_age_min" and f.page is not None


def test_adult_above_the_stated_maximum_is_not_met_with_the_clause():
    s = _spec(entry_age_min=_age(18), entry_age_max=_age(65))
    e = el.filter_eligible(s, _profile(members=[{"age": 66}]), START)
    assert e.status == "not_eligible"
    c = e.conditions[0]
    assert c.status == el.NOT_MET and c.as_dict()["citation"]["page"] == 3
    assert el.filter_eligible(s, _profile(members=[{"age": 65}]), START).status == "eligible"


def test_no_upper_limit_is_met():
    s = _spec(entry_age_min=_age(18), entry_age_max=_age(None))
    e = el.filter_eligible(s, _profile(members=[{"age": 90}]), START)
    assert e.conditions[0].status == el.MET and "no upper limit" in e.conditions[0].detail


def test_only_one_end_stated_is_not_stated_not_met():
    s = _spec(entry_age_min=_age(18))
    e = el.filter_eligible(s, _profile(members=[{"age": 90}]), START)
    assert e.status == "unconfirmed"
    assert e.conditions[0].status == el.NOT_STATED
    assert e.conditions[0].as_dict()["note"] == el.CONFIRM


def test_child_limits_in_days():
    s = _spec(entry_age_min=_age(18), entry_age_max=_age(65),
              child_entry_age_min=_age(91, "days"), child_entry_age_max=_age(25))
    e = el.filter_eligible(s, _profile(members=[{"age": 40}, {"age": 0}]), START)
    # A child of 0 whole years is 0 to 364 days old: against a 91-day minimum
    # that cannot be decided, so it is "not stated", never "not met".
    assert [c.status for c in e.conditions] == [el.MET, el.NOT_STATED, el.MET]
    assert e.status == "unconfirmed"
    assert el.filter_eligible(s, _profile(members=[{"age": 40}, {"age": 5}]),
                              START).status == "eligible"


def test_age_zero_reads_confirm_on_the_insurers_page():
    s = _spec(child_entry_age_min=_age(91, "days"), child_entry_age_max=_age(25))
    c = el.filter_eligible(s, _profile(members=[{"age": 0}]), START).conditions[0]
    d = c.as_dict()
    assert c.status == el.NOT_STATED and d["note"] == el.CONFIRM
    assert "days" in c.detail and d["citation"]["page"] == 3


def test_age_in_days_given_is_compared():
    s = _spec(child_entry_age_min=_age(91, "days"), child_entry_age_max=_age(25))

    def status(**m):
        return el.filter_eligible(s, _profile(members=[{"age": 0, **m}]),
                                  START).conditions[0].status
    assert status(age_days=60) == el.NOT_MET
    assert status(age_days=90) == el.NOT_MET
    assert status(age_days=91) == el.MET
    assert status(age_days=200) == el.MET


def test_whole_year_bounds_are_unchanged_by_the_age_zero_rule():
    s = _spec(child_entry_age_min=_age(1), child_entry_age_max=_age(25))
    c = el.filter_eligible(s, _profile(members=[{"age": 0}]), START).conditions[0]
    assert c.status == el.NOT_MET                   # 0 whole years < 1 year, surely
    assert el.filter_eligible(s, _profile(members=[{"age": 1}]),
                              START).conditions[0].status == el.MET
    s5 = _spec(child_entry_age_min=_age(5), child_entry_age_max=_age(15))
    assert el.filter_eligible(s5, _profile(members=[{"age": 4}]),
                              START).conditions[0].status == el.NOT_MET
    assert el.filter_eligible(s5, _profile(members=[{"age": 16}]),
                              START).conditions[0].status == el.NOT_MET


def test_a_fractional_minimum_above_zero_years():
    s = _spec(child_entry_age_min=_age(6, "months"), child_entry_age_max=_age(25))
    st = [el.filter_eligible(s, _profile(members=[m]), START).conditions[0].status
          for m in ({"age": 0}, {"age": 1}, {"age": 0, "age_days": 100},
                    {"age": 0, "age_days": 200})]
    assert st == [el.NOT_STATED, el.MET, el.NOT_MET, el.MET]


def test_age_days_must_agree_with_age():
    import pytest

    from bima.household.profile import ProfileError
    with pytest.raises(ProfileError):
        _profile(members=[{"age": 0, "age_days": 400}])
    with pytest.raises(ProfileError):
        _profile(members=[{"age": 2, "age_days": 100}])
    assert _profile(members=[{"age": 1, "age_days": 400}]).members.value[0].age_days == 400


def test_a_child_uses_the_general_range_only_when_it_starts_below_18():
    adult_only = _spec(entry_age_min=_age(18), entry_age_max=_age(65))
    e = el.filter_eligible(adult_only, _profile(members=[{"age": 5}]), START)
    assert e.conditions[0].status == el.NOT_STATED
    everyone = _spec(entry_age_min=_age(91, "days"), entry_age_max=_age(65))
    e = el.filter_eligible(everyone, _profile(members=[{"age": 5}]), START)
    assert e.conditions[0].status == el.MET


def test_sum_insured_list_and_range_with_step():
    s = _spec(sum_insured_options=Sourced(value=SumInsuredOptions(
        amounts=[Decimal(300000), Decimal(500000), Decimal(1000000)],
        min_amount=Decimal(300000), max_amount=Decimal(1000000)), evidence=_ev(4, "3/5/10 L")))
    assert el._sum_insured(s, _profile(sum_insured=500000)).status == el.MET
    assert el._sum_insured(s, _profile(sum_insured=700000)).status == el.NOT_MET
    r = _spec(sum_insured_options=Sourced(value=SumInsuredOptions(
        amounts=[Decimal(50000), Decimal(1000000)], min_amount=Decimal(50000),
        max_amount=Decimal(1000000), is_range=True, step=Decimal(50000)),
        evidence=_ev(4, "50k to 10L in multiples of 50k")))
    assert el._sum_insured(r, _profile(sum_insured=700000)).status == el.MET
    assert el._sum_insured(r, _profile(sum_insured=725000)).status == el.NOT_MET
    assert el._sum_insured(r, _profile(sum_insured=2000000)).status == el.NOT_MET
    assert el._sum_insured(_spec(sum_insured_options=NOT_STATED),
                           _profile()).status == el.NOT_STATED


def test_maternity_cover_values():
    p = _profile(members=[{"age": 30, "sex": "female"}], plans_child=True)
    base = load(candidates()[0].doc_id)
    no_wait = base.waiting_periods.model_copy(update={"value": [
        w for w in base.waiting_periods.value if w.kind != "maternity"]})
    excluded = _spec(maternity_cover=Sourced(value="excluded", evidence=_ev(9, "Excl18")))
    assert el._maternity(excluded, p, START).status == el.NOT_MET
    for v in ("base", "optional"):
        ok = _spec(maternity_cover=Sourced(value=v, evidence=_ev(9, "maternity")),
                   maternity_waiting_months=Sourced(value=24, evidence=_ev(9, "24 months")),
                   waiting_periods=no_wait)
        c = el._maternity(ok, p, START)
        assert c.status == el.MET and "24-month" in c.detail


def test_maternity_waiting_period_after_the_planned_date_is_not_met_with_the_date():
    spec = next(load(c.doc_id) for c in candidates()
                if any(w.kind == "maternity" for w in load(c.doc_id).waiting_periods.value)
                and load(c.doc_id).maternity_cover.value != "excluded")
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
    e = el.filter_eligible(_spec(), _profile(members=[{"age": 30}]), START)
    assert {c.name for c in e.conditions} == {"entry age, member 1 (age 30)",
                                              "sum insured offered"}
    assert e.as_dict()["never_checked"] == list(el.NEVER_CHECKED)


def test_age_years():
    assert el.age_years(18) == 18
    assert el.age_years("91 days") == Decimal(91) / 365
    assert el.age_years({"value": 3, "unit": "months"}) == Decimal("0.25")
    assert el.age_years(AgeBound(value=91, unit="days")) == Decimal("0.249")
    assert el.age_years(AgeBound(value=None)) is None
    assert el.age_years("no limit") is None
