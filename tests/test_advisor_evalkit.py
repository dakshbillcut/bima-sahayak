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


def test_prf_from_counts_hand_made():
    m = evalkit.prf(8, 2, 4)                  # P = 8/10, R = 8/12, F1 = 16/22
    assert m["precision"] == 0.8 and abs(m["recall"] - 8 / 12) < 1e-12
    assert abs(m["f1"] - 16 / 22) < 1e-12
    assert evalkit.prf(0, 0, 0)["f1"] is None


def test_bootstrap_interval_contains_the_point_and_is_deterministic():
    units = [(1, 0, 0)] * 8 + [(0, 1, 0), (0, 0, 1), (1, 0, 1)]
    a, b = evalkit.prf_bootstrap(units), evalkit.prf_bootstrap(units)
    assert a == b and a["units"] == 11 and a["n_boot"] == 1000
    lo, hi = a["f1_ci95"]
    assert lo <= a["f1"] <= hi


def test_lock_detection_per_fault_type_and_macro_rule():
    replies = [{"planted": [("amount", "99999")], "caught": [("amount", "99999")]}] * 5 + [
        {"planted": [("date", "2031-03-03")], "caught": []},
        {"planted": [], "caught": [("period", "64 year")]}]
    r = evalkit.lock_detection(replies)
    assert r["per_class"]["amount"]["f1"] == 1.0
    assert r["per_class"]["date"]["fn"] == 1 and r["per_class"]["period"]["fp"] == 1
    assert r["macro_over"] == ["amount"]
    assert set(r["left_out_of_macro"]) == {"date", "period"}
    assert r["micro"]["tp"] == 5 and r["micro"]["fp"] == 1 and r["micro"]["fn"] == 1


def test_eligibility_and_routing_detection():
    pairs = [{"profile": "p1", "predicted": "not_eligible", "truth": "not_eligible"},
             {"profile": "p1", "predicted": "unconfirmed", "truth": "not_eligible"},
             {"profile": "p2", "predicted": "eligible", "truth": "eligible"},
             {"profile": "p2", "predicted": "not_eligible", "truth": "eligible"}]
    e = evalkit.eligibility_detection(pairs)
    assert (e["tp"], e["fp"], e["fn"]) == (1, 1, 1) and e["unconfirmed"] == 1
    turns = [{"dialogue": "d1", "predicted": "profile", "truth": "profile"},
             {"dialogue": "d1", "predicted": "explain", "truth": "profile"},
             {"dialogue": "d2", "predicted": "explain", "truth": "explain"}]
    r = evalkit.routing_detection(turns)
    assert r["per_class"]["profile"]["recall"] == 0.5
    assert r["per_class"]["explain"]["precision"] == 0.5
