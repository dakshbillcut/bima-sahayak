"""A1: /api/assistant/ask and /api/assistant/scenario."""
from __future__ import annotations

import pytest

from bima.api.router import dispatch
from bima.assistant import library

CARE_HEART = {"doc_id": "c7129fd19a356f30"}


@pytest.fixture(autouse=True)
def _needs_store():
    if not library.STORE.exists():
        pytest.skip("clause store not built")


def test_ask_returns_a_cited_answer_that_passed_the_lock():
    status, body = dispatch("POST", "/api/assistant/ask",
                            {"policy": CARE_HEART, "question": "What is the room rent limit?"})
    assert status == 200, body
    a = body["answer"]
    assert a["text"].startswith("Room rent is covered up to 1% of the sum insured per day.")
    assert a["lock"]["passed"] and a["source"] == "template"
    assert a["citations"][0]["page"] == 10
    assert body["policy"]["product_name"] == "Care Heart"
    assert "not a recommendation" in body["disclaimer"]


def test_ask_needs_a_question_and_a_policy():
    assert dispatch("POST", "/api/assistant/ask", {"policy": CARE_HEART})[0] == 400
    assert dispatch("POST", "/api/assistant/ask", {"question": "room rent?"})[0] == 400
    status, body = dispatch("POST", "/api/assistant/ask",
                            {"policy": CARE_HEART, "question": "x" * 2001})
    assert status == 400 and "2,000" in body["error"]


def test_ask_honours_a_language_choice():
    status, body = dispatch("POST", "/api/assistant/ask",
                            {"policy": CARE_HEART, "question": "room rent", "lang": "hi"})
    assert status == 200 and body["answer"]["lang"] == "hi"
    assert "कमरे का किराया" in body["answer"]["text"]


def test_scenario_runs_the_engine_at_the_users_sum_insured():
    status, body = dispatch("POST", "/api/assistant/scenario", {
        "policy": CARE_HEART, "procedure_cost": 200000, "sum_insured": 500000,
        "days": 4, "room_rate": 8000})
    assert status == 200, body
    a = body["answer"]
    assert a["route"] == "scenario" and a["lock"]["passed"]
    opt = body["result"]["options"][0]
    assert opt["bill"] == opt["policy_pays"] + opt["you_pay"]
    assert "₹" in a["text"]


def test_scenario_takes_the_admission_date_so_fixtures_do_not_drift():
    """A8: without `today` the scenario was dated by the clock, so every
    fixture run rewrote assistant_scenario.json. `today` pins the admission
    date, as the advisor routes do."""
    req = {"policy": CARE_HEART, "procedure_cost": 200000, "sum_insured": 500000,
           "days": 4, "room_rate": 8000, "today": "2026-11-27"}
    status, body = dispatch("POST", "/api/assistant/scenario", req)
    assert status == 200, body
    assert "2026-11-27" in str(body["result"])
    status, again = dispatch("POST", "/api/assistant/scenario", req)
    assert again == body


def test_scenario_rejects_a_bad_today():
    status, body = dispatch("POST", "/api/assistant/scenario", {
        "policy": CARE_HEART, "procedure_cost": 200000, "sum_insured": 500000,
        "today": "27/11/2026"})
    assert status == 400 and "today" in body["error"]


def test_scenario_refuses_without_a_sum_insured():
    status, body = dispatch("POST", "/api/assistant/scenario", {
        "policy": CARE_HEART, "procedure_cost": 200000, "days": 4})
    assert status == 400 and "sum_insured" in body["error"]
