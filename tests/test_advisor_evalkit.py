"""A1 step-5 hooks: deterministic synthetic profiles, the shortlist, slot accuracy."""
from __future__ import annotations

import json
from datetime import date

from bima.advisor import evalkit
from bima.advisor.report import fit_report
from bima.household.profile import from_payload


def test_profiles_are_deterministic_and_valid():
    a, b = evalkit.synthetic_profiles(), evalkit.synthetic_profiles()
    assert a == b and len(a) == 100
    assert json.dumps(a) != json.dumps(evalkit.synthetic_profiles(seed=1))
    for p in a:
        body = {k: v for k, v in p.items() if not k.startswith("_")}
        prof = from_payload(body)
        assert prof.missing() == []


def test_shortlist_of_a_report():
    p = {k: v for k, v in evalkit.synthetic_profiles(3)[2].items() if not k.startswith("_")}
    r = fit_report(from_payload(p), today=date(2026, 11, 27))
    s = evalkit.shortlist(r)
    assert s["ready"] and len(s["order"]) + len(s["not_eligible"]) == 110
    assert evalkit.shortlist({"ready": False, "missing": ["members"]})["ready"] is False


def test_slot_accuracy():
    got = {"members": {"value": [{"age": 34, "sex": None}, {"age": 32, "sex": "female"}]},
           "sum_insured": {"value": 1000000.0}, "plans_child": {"value": False}}
    acc = evalkit.slot_accuracy({"members": [{"age": 32}, {"age": 34}],
                                 "sum_insured": 1000000, "plans_child": True}, got)
    assert acc == {"members": True, "sum_insured": True, "plans_child": False}
