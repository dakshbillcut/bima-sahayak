"""A1: POST /api/advisor/fit and POST /api/assistant/turn through the router."""
from __future__ import annotations

from bima.api.router import dispatch

TODAY = "2026-11-27"
PROFILE = {"members": [{"age": 45, "sex": "female"}], "sum_insured": 500000,
           "plans_child": False}


def test_fit_returns_the_report_the_profile_and_the_notice():
    status, body = dispatch("POST", "/api/advisor/fit", {"profile": PROFILE, "today": TODAY})
    assert status == 200, body
    assert body["ready"] and body["counts"]["candidates"] == 110
    assert "not a recommendation by a licensed adviser" in body["notice"]
    assert {r["slot"] for r in body["profile_table"]} >= {"members", "sum_insured"}


def test_fit_without_a_sum_insured_says_what_is_missing():
    status, body = dispatch("POST", "/api/advisor/fit",
                            {"profile": {"members": [{"age": 30}]}})
    assert status == 200 and body["ready"] is False and body["missing"] == ["sum_insured"]


def test_bad_profile_and_bad_date_are_400():
    assert dispatch("POST", "/api/advisor/fit", {"profile": {"members": [{"age": -1}]}})[0] == 400
    assert dispatch("POST", "/api/advisor/fit", {"profile": PROFILE, "today": "soon"})[0] == 400
    assert dispatch("POST", "/api/assistant/turn", {"message": ""})[0] == 400
    assert dispatch("POST", "/api/assistant/turn", {"message": "hi", "lang": "fr"})[0] == 400
    assert dispatch("POST", "/api/assistant/turn",
                    {"message": "hi", "use_model": True, "model": "gpt-5"})[0] == 400
    assert dispatch("POST", "/api/assistant/turn",
                    {"message": "hi", "asking": "wealth"})[0] == 400


def test_turn_offline_is_a_locked_template_even_when_a_model_is_asked_for():
    status, body = dispatch("POST", "/api/assistant/turn",
                            {"message": "compare policies", "profile": PROFILE,
                             "use_model": True, "today": TODAY})
    assert status == 200, body
    assert body["reply"]["lock"]["passed"]
    # The test machine is offline unless a cached reply exists for this exact
    # request; either way the reply is locked.
    assert body["reply"]["source"] in ("template", "model")
    assert body["fit"]["ready"]


def test_turn_with_a_policy_answers_from_its_clauses():
    status, body = dispatch("POST", "/api/assistant/turn",
                            {"message": "What are the waiting periods?",
                             "policy": {"doc_id": "c7129fd19a356f30"}, "today": TODAY})
    assert status == 200, body
    assert body["intent"] == "explain" and body["policy"]["doc_id"] == "c7129fd19a356f30"
    assert body["answer"]["citations"]
