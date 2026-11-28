"""A1: typed scenario questions on the explainer path (28 Nov, after the v2 test's P7).

On the v2 test the model asked for one scenario input at a time ("who is
covered?") instead of running the engine or naming what it needs. The rule
now, on both paths:

* the question gives the bill, the days and the sum insured: the engine runs
  (the same ``run_scenario`` as ``/api/assistant/scenario``) and the reply
  states its figures, nothing else;
* an input is missing: the reply names all four inputs (bill, days, room rent,
  sum insured) and points to the "What would I pay?" form.

Known answers come from the engine through the scenario route, never from
this file. No test calls a live API.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import pytest

from bima.api.router import dispatch
from bima.assistant import conversation as conv
from bima.assistant import explain, library
from bima.assistant import orchestrator as orch
from bima.assistant.model import ModelClient
from bima.assistant.scenario import is_scenario, read_inputs
from bima.personal.policy import load_spec

TODAY = date(2026, 11, 27)
CARE_HEART = "c7129fd19a356f30"
D = Decimal


@pytest.fixture(autouse=True)
def _needs_store():
    if not library.STORE.exists():
        pytest.skip("clause store not built")


def _spec():
    spec = load_spec(CARE_HEART)
    if spec is None:
        pytest.skip("Care Heart spec not on this machine")
    return spec


# ------------------------------------------------------- reading the inputs

@pytest.mark.parametrize(("question", "bill", "days", "room", "si"), [
    # English
    ("My bill is ₹1,20,000 for 3 days and my sum insured is ₹5,00,000. How much will I pay?",
     120000, 3, None, 500000),
    ("What would I pay for a 4-day stay at ₹8,000 a day?", None, 4, 8000, None),
    ("With a sum insured of ₹5 lakh, how much would I pay on a ₹1.5 lakh bill for a "
     "4-day stay in a ₹6,000 a day room?", 150000, 4, 6000, 500000),
    ("How much will I pay for a knee surgery costing ₹2,00,000 with a sum insured of "
     "₹5,00,000?", 200000, None, None, 500000),
    ("My bill is Rs 90000 for 3 days in a 6000 a day room. How much will I pay?",
     90000, 3, 6000, None),
    ("How much will I pay for a knee surgery?", None, None, None, None),
    # Hindi
    ("मेरा बिल ₹2,00,000 का है, 4 दिन भर्ती, बीमा राशि ₹5,00,000 है। मुझे कितना देना होगा?",
     200000, 4, None, 500000),
    ("₹80,000 के बिल पर मुझे अपनी जेब से कितना देना होगा?", 80000, None, None, None),
    ("3 दिन भर्ती, कमरे का किराया ₹4,000 प्रति दिन, बिल ₹1,00,000, पॉलिसी कितना देगी?",
     100000, 3, 4000, None),
    # Hinglish
    ("bill 1,50,000 rupaye ka hai, 5 din, sum insured 10 lakh hai, mujhe kitna dena padega?",
     150000, 5, None, 1000000),
    ("operation ka kharcha 150000 rupaye hai, policy kitna degi?", 150000, None, None, None),
])
def test_scenario_inputs_are_read_in_english_hindi_and_hinglish(question, bill, days, room,
                                                                 si):
    assert is_scenario(question)
    got = read_inputs(question)
    assert (got.procedure_cost, got.days, got.room_rate, got.sum_insured) == (
        None if bill is None else D(bill), days, None if room is None else D(room),
        None if si is None else D(si))


def test_two_unlabelled_amounts_are_not_guessed_between():
    got = read_inputs("₹50,000 or ₹70,000: how much will I pay for 3 days with a sum "
                      "insured of ₹5,00,000?")
    assert got.procedure_cost is None and got.sum_insured == D(500000)
    assert "procedure_cost" in got.missing()


@pytest.mark.parametrize("question", [
    "What is the room rent limit?", "Is the room rent capped if I buy the 5 lakh option?",
    "What is the waiting period for pre-existing diseases?", "Does it cover space travel?",
    "कमरे का किराया कितना मिलेगा?",
])
def test_field_questions_are_not_scenarios(question):
    assert not is_scenario(question)


# ---------------------------------------------- template path: known answers

def _engine(spec, bill, si, days, room=None, lang="en"):
    """The known answer: the scenario route, run on the same inputs."""
    req = {"policy": {"doc_id": spec.doc_id}, "procedure_cost": bill, "sum_insured": si,
           "days": days, "today": TODAY.isoformat(), "lang": lang}
    if room is not None:
        req["room_rate"] = room
    status, body = dispatch("POST", "/api/assistant/scenario", req)
    assert status == 200, body
    return body


@pytest.mark.parametrize(("question", "lang", "bill", "si", "days", "room"), [
    ("My bill is ₹1,20,000 for 3 days and my sum insured is ₹5,00,000. How much will I pay?",
     "en", 120000, 500000, 3, None),
    ("With a sum insured of ₹5 lakh, how much would I pay on a ₹1.5 lakh bill for a "
     "4-day stay in a ₹6,000 a day room?", "en", 150000, 500000, 4, 6000),
    ("मेरा बिल ₹2,00,000 का है, 4 दिन भर्ती, बीमा राशि ₹5,00,000 है। मुझे कितना देना होगा?",
     "hi", 200000, 500000, 4, None),
    ("bill 1,50,000 rupaye ka hai, 5 din, sum insured 10 lakh hai, mujhe kitna dena padega?",
     "hi", 150000, 1000000, 5, None),
])
def test_a_question_with_the_inputs_runs_the_engine(question, lang, bill, si, days, room):
    spec = _spec()
    a = explain.answer(spec, question, today=TODAY)
    # The typed bill is the total, room included (owner decision 28 Nov): the
    # known answer is the form given that total.
    want = _total(spec, bill, si, days, room, lang)
    assert a.route == "scenario" and a.lang == lang
    assert a.lock["passed"], a.lock
    run = [c for c in a.tool_calls if c["tool"] == "run_scenario"]
    assert len(run) == 1 and run[0]["data"] == want["result"]
    # The engine's own sentence, as the scenario form gives it.
    assert a.text.startswith(want["answer"]["text"])
    opt = want["result"]["options"][0]
    assert conv.inr(opt["you_pay"]) in a.text and conv.inr(opt["policy_pays"]) in a.text


@pytest.mark.parametrize(("question", "lang", "missing"), [
    ("What would I pay for a 4-day stay at ₹8,000 a day?", "en",
     ["procedure_cost", "sum_insured"]),
    ("How much will I pay for a knee surgery?", "en",
     ["procedure_cost", "days", "room_rate", "sum_insured"]),
    ("₹80,000 के बिल पर मुझे अपनी जेब से कितना देना होगा?", "hi",
     ["days", "room_rate", "sum_insured"]),
    ("operation ka kharcha 150000 rupaye hai, policy kitna degi?", "hi",
     ["days", "room_rate", "sum_insured"]),
])
def test_a_question_without_the_inputs_names_them_all_and_points_to_the_form(
        question, lang, missing):
    a = explain.answer(_spec(), question, today=TODAY)
    assert a.route == "scenario_needs" and a.lang == lang
    assert a.needs == missing
    assert not [c for c in a.tool_calls if c["tool"] == "run_scenario"]
    assert a.lock["passed"], a.lock
    low = a.text.lower()
    if lang == "en":
        for word in ("bill", "days", "room rent", "sum insured"):
            assert word in low, word
    else:
        for word in ("बिल", "दिन", "कमरे का किराया", "बीमा राशि"):
            assert word in a.text, word
    assert "What would I pay?" in a.text
    # No rupee figure but the user's own.
    asked = conv.text_facts(question).amounts
    stated = conv.text_facts(a.text).amounts
    assert stated <= asked, stated - asked


def test_the_ask_route_returns_the_engine_result_for_a_typed_scenario():
    q = "My bill is ₹1,20,000 for 3 days and my sum insured is ₹5,00,000. How much will I pay?"
    status, body = dispatch("POST", "/api/assistant/ask",
                            {"policy": {"doc_id": CARE_HEART}, "question": q,
                             "today": TODAY.isoformat()})
    assert status == 200, body
    assert body["answer"]["route"] == "scenario"
    assert body["result"] == _total(_spec(), 120000, 500000, 3)["result"]
    status, body = dispatch("POST", "/api/assistant/ask",
                            {"policy": {"doc_id": CARE_HEART},
                             "question": "What is the room rent limit?"})
    assert status == 200 and body.get("result") is None


def test_the_template_turn_gives_the_engine_answer_with_a_policy_selected():
    q = "My bill is ₹1,20,000 for 3 days and my sum insured is ₹5,00,000. How much will I pay?"
    r = conv.turn({"message": q, "_spec": _spec()}, today=TODAY)
    assert r["intent"] == "explain" and r["answer"]["route"] == "scenario"
    assert r["reply"]["source"] == "template" and r["reply"]["lock"]["passed"]
    opt = _total(_spec(), 120000, 500000, 3)["result"]["options"][0]
    assert conv.inr(opt["you_pay"]) in r["reply"]["text"]
    assert any(c["tool"] == "run_scenario" for c in r["tool_calls"])
    r = conv.turn({"message": "What would I pay for a 4-day stay at ₹8,000 a day?",
                   "_spec": _spec()}, today=TODAY)
    assert r["intent"] == "explain" and r["answer"]["route"] == "scenario_needs"
    assert "What would I pay?" in r["reply"]["text"] and r["reply"]["lock"]["passed"]


# ------------------------------------------------------------- model path

def test_the_prompt_has_the_scenario_rule():
    """So the rule cannot silently drop from the orchestrator prompt."""
    s = orch.SYSTEM
    rule = next(line for line in s.split("\n") if line.startswith("8."))
    rule = s[s.index(rule):]
    assert "ask_policy" in rule and "What would I pay?" in rule
    for word in ("bill", "days", "room rent", "sum insured"):
        assert word in rule, word
    assert "one at a time" in rule and "never work out" in rule.lower()
    # Rule 4 (one thing at a time) says it is not for scenario questions.
    four = s[s.index("\n4. "):s.index("\n5. ")]
    assert "rule 8" in four


def test_an_explainer_scenario_turn_is_told_what_the_engine_still_needs():
    spec = _spec()
    text = orch._user_content("What would I pay for a 4-day stay at ₹8,000 a day?", "en",
                              conv.from_payload({}), spec, "explain")
    assert "[Scenario question:" in text and "ask_policy" in text
    assert "the expected bill" in text and "your sum insured" in text
    assert "What would I pay?" in text
    text = orch._user_content("My bill is ₹1,20,000 for 3 days and my sum insured is "
                              "₹5,00,000. How much will I pay?", "en",
                              conv.from_payload({}), spec, "explain")
    assert "[Scenario question:" in text and "runs the engine" in text
    plain = orch._user_content("What is the co-pay?", "en", conv.from_payload({}), spec,
                               "explain")
    assert "Scenario question" not in plain


class Script:
    def __init__(self, *replies):
        self.replies, self.bodies = list(replies), []

    def __call__(self, body):
        self.bodies.append(json.loads(json.dumps(body)))
        r = self.replies.pop(0)
        return r(body) if callable(r) else r


def _tool(name, args, i="t1"):
    return {"stop_reason": "tool_use", "content": [
        {"type": "tool_use", "id": i, "name": name, "input": args}]}


def _text(t):
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": t}]}


def _client(tmp_path, script):
    return ModelClient("claude-haiku-5-5", live=False, transport=script, cache_dir=tmp_path)


def test_ask_policy_gives_the_model_the_engine_figures_or_the_needs(tmp_path):
    q = "My bill is ₹1,20,000 for 3 days and my sum insured is ₹5,00,000. How much will I pay?"

    def restate(body):
        res = json.loads(body["messages"][-1]["content"][0]["content"])
        assert res["route"] == "scenario"
        return _text(res["text"])

    r = conv.turn({"message": q, "_spec": _spec(), "use_model": True}, today=TODAY,
                  client=_client(tmp_path, Script(_tool("ask_policy", {"question": q}),
                                                  restate)))
    assert r["reply"]["source"] == "model" and r["reply"]["lock"]["passed"]
    assert r["reply"]["model_violations"] == []

    def needs(body):
        res = json.loads(body["messages"][-1]["content"][0]["content"])
        assert res["route"] == "scenario_needs"
        assert res["needs"] == ["the expected bill", "your sum insured"]
        assert res["form"] == "What would I pay?"
        return _text("I can't work this out here: I need the bill, the days, the room rent "
                     "and your sum insured. Use the What would I pay? form.")

    q2 = "What would I pay for a 4-day stay at ₹8,000 a day?"
    r = conv.turn({"message": q2, "_spec": _spec(), "use_model": True}, today=TODAY,
                  client=_client(tmp_path, Script(_tool("ask_policy", {"question": q2}),
                                                  needs)))
    assert r["reply"]["source"] == "model" and r["reply"]["lock"]["passed"]


def test_a_payout_the_model_works_out_itself_is_caught(tmp_path):
    q2 = "What would I pay for a 4-day stay at ₹8,000 a day?"
    script = Script(_tool("ask_policy", {"question": q2}),
                    _text("You would pay ₹32,000 for the room."),
                    _text("You would pay ₹32,000 for the room."))
    r = conv.turn({"message": q2, "_spec": _spec(), "use_model": True}, today=TODAY,
                  client=_client(tmp_path, script))
    assert r["reply"]["fell_back"] and r["reply"]["lock"]["passed"]
    assert [v["kind"] for v in r["reply"]["model_violations"]][:1] == ["amount"]
    assert "What would I pay?" in r["reply"]["text"]


# ------------------------------------- a typed bill is the total (28 Nov, amendment B)
#
# Owner decision, 28 Nov: "A typed 'bill' is the total, room included: room = days x room
# rent, the rest is treatment; if the room comes to more than the bill, ask." The engine
# is given the treatment (bill - days x rate) as its procedure cost, so its bill is the
# typed total. Without a room rent the rate is the one the estimate measures at (the
# policy's room entitlement, or the assumed rate when it has none), and the reply says it
# was assumed.

def _total(spec, total, si, days, room=None, lang="en"):
    """The known answer: the scenario route, given the total bill."""
    req = {"policy": {"doc_id": spec.doc_id}, "bill_total": total, "sum_insured": si,
           "days": days, "today": TODAY.isoformat(), "lang": lang}
    if room is not None:
        req["room_rate"] = room
    status, body = dispatch("POST", "/api/assistant/scenario", req)
    assert status == 200, body
    return body


def test_a_typed_bill_is_the_total_with_the_room_inside_it():
    spec = _spec()
    q = ("My bill is ₹1,20,000 for 3 days in a ₹6,000 a day room and my sum insured is "
         "₹5,00,000. How much will I pay?")
    a = explain.answer(spec, q, today=TODAY)
    assert a.route == "scenario" and a.lock["passed"], a.lock
    run = next(c for c in a.tool_calls if c["tool"] == "run_scenario")
    assert run["args"]["bill_total"] == "120000"
    # The engine was given the treatment: the total less 3 days at ₹6,000.
    assert run["args"]["procedure_cost"] == "102000"
    opt = run["data"]["options"][0]
    assert opt["bill"] == 120000 and opt["room_rate_per_day"] == 6000
    split = run["data"]["bill_split"]
    assert split == {"bill_total": 120000.0, "days": 3, "room_rate": 6000.0,
                     "room_rate_assumed": False, "room_basis": "given",
                     "room_total": 18000.0, "treatment": 102000.0}
    assert a.text.startswith("On a bill of ₹1,20,000 total, of which ₹18,000 room, the "
                             "policy would pay ")
    assert conv.inr(opt["policy_pays"]) in a.text and conv.inr(opt["you_pay"]) in a.text
    # The same figures as the form, given the same total.
    want = _total(spec, 120000, 500000, 3, 6000)
    assert run["data"] == want["result"]
    assert a.text.startswith(want["answer"]["text"])
    # And the same engine figures as the old treatment-cost input at ₹1,02,000.
    old = _engine(spec, 102000, 500000, 3, 6000)["result"]["options"][0]
    assert (old["bill"], old["policy_pays"], old["you_pay"]) == (
        opt["bill"], opt["policy_pays"], opt["you_pay"])


def test_without_a_room_rent_the_rate_is_assumed_and_the_reply_says_so():
    spec = _spec()
    q = "My bill is ₹1,20,000 for 3 days and my sum insured is ₹5,00,000. How much will I pay?"
    a = explain.answer(spec, q, today=TODAY)
    assert a.route == "scenario" and a.lock["passed"], a.lock
    run = next(c for c in a.tool_calls if c["tool"] == "run_scenario")
    split = run["data"]["bill_split"]
    # Care Heart pays a room up to 1% of the sum insured a day: ₹5,000 at ₹5,00,000.
    assert split["room_rate_assumed"] and split["room_basis"] == "entitlement"
    assert split["room_rate"] == 5000.0 and split["room_total"] == 15000.0
    assert run["data"]["options"][0]["bill"] == 120000
    assert len(run["data"]["options"]) == 1
    assert "₹1,20,000 total, of which ₹15,000 room" in a.text
    assert "assumed ₹5,000 a day" in a.text and "room entitlement" in a.text


def test_hindi_and_hinglish_replies_split_the_total_too():
    spec = _spec()
    a = explain.answer(spec, "मेरा बिल ₹2,00,000 का है, 4 दिन भर्ती, कमरा ₹6,000 प्रति दिन, "
                             "बीमा राशि ₹5,00,000 है। मुझे कितना देना होगा?", today=TODAY)
    assert a.route == "scenario" and a.lang == "hi" and a.lock["passed"], a.lock
    assert a.text.startswith("₹2,00,000 के कुल बिल पर (जिसमें ₹24,000 कमरे का है) पॉलिसी ")
    a = explain.answer(spec, "bill 1,50,000 rupaye ka hai, 5 din, sum insured 10 lakh hai, "
                             "mujhe kitna dena padega?", today=TODAY)
    assert a.route == "scenario" and a.lang == "hi" and a.lock["passed"], a.lock
    # No room rent given: 1% of ₹10,00,000 a day for 5 days.
    assert "₹1,50,000 के कुल बिल पर (जिसमें ₹50,000 कमरे का है)" in a.text
    assert "मानी हुई" in a.text


@pytest.mark.parametrize(("question", "lang"), [
    ("My bill is ₹20,000 for 5 days in a ₹8,000 a day room and my sum insured is "
     "₹5,00,000. How much will I pay?", "en"),
    ("बिल ₹20,000 का है, 5 दिन भर्ती, कमरा ₹8,000 प्रति दिन, बीमा राशि ₹5,00,000 है। "
     "मुझे कितना देना होगा?", "hi"),
    ("bill 20,000 rupaye ka hai, 5 din, room 8,000 roz ka, sum insured 5 lakh hai, "
     "mujhe kitna dena padega?", "hi"),
    # No room rent: at the assumed ₹5,000 a day, 5 days are more than ₹20,000.
    ("My bill is ₹20,000 for 5 days and my sum insured is ₹5,00,000. How much will I pay?",
     "en"),
])
def test_a_room_larger_than_the_bill_is_asked_about_not_computed(question, lang):
    a = explain.answer(_spec(), question, today=TODAY)
    assert a.route == "scenario_needs" and a.lang == lang
    assert a.lock["passed"], a.lock
    assert a.needs == ["procedure_cost", "days", "room_rate"]
    run = [c for c in a.tool_calls if c["tool"] == "run_scenario"]
    assert len(run) == 1 and not run[0]["ok"] and run[0]["data"]["room_exceeds_bill"]
    assert a.result is None
    # It names the inputs and states no figure at all.
    assert conv.text_facts(a.text).amounts == set()
    if lang == "en":
        assert "room included" in a.text and "room rent" in a.text and "days" in a.text
    else:
        assert "कमरे समेत" in a.text and "कमरे का किराया" in a.text
    assert "What would I pay?" in a.text


def test_the_form_route_takes_the_total_bill():
    body = _total(_spec(), 232000, 500000, 4, 8000)
    assert body["answer"]["route"] == "scenario" and body["answer"]["lock"]["passed"]
    opt = body["result"]["options"][0]
    assert opt["bill"] == 232000
    assert body["answer"]["text"].startswith(
        "On a bill of ₹2,32,000 total, of which ₹32,000 room, the policy would pay ")
    hi = _total(_spec(), 232000, 500000, 4, 8000, lang="hi")
    assert hi["answer"]["text"].startswith("₹2,32,000 के कुल बिल पर (जिसमें ₹32,000 कमरे का है)")
    # Too small a total for the room: asked, not computed.
    low = _total(_spec(), 20000, 500000, 4, 8000)
    assert low["answer"]["route"] == "scenario_needs" and low["result"] is None
    assert conv.text_facts(low["answer"]["text"]).amounts == set()


def test_the_form_route_takes_one_bill_input_not_both():
    base = {"policy": {"doc_id": CARE_HEART}, "sum_insured": 500000, "days": 4,
            "today": TODAY.isoformat()}
    status, body = dispatch("POST", "/api/assistant/scenario",
                            {**base, "bill_total": 232000, "procedure_cost": 200000})
    assert status == 400 and "bill_total" in body["error"]
    status, body = dispatch("POST", "/api/assistant/scenario", base)
    assert status == 400 and "bill_total" in body["error"]


def test_the_prompt_says_the_bill_is_the_total():
    rule = orch.SYSTEM[orch.SYSTEM.index("\n8. "):]
    assert "total" in rule and "room included" in rule
    assert "more than the bill" in rule


def test_the_form_field_is_labelled_as_the_total_bill():
    from pathlib import Path
    web = Path(__file__).resolve().parents[1] / "web" / "src" / "features" / "assistant"
    screen = (web / "AskScreen.tsx").read_text(encoding="utf-8")
    assert "Total bill, room included" in screen and "कुल बिल, कमरे समेत" in screen
    assert "bill_total" in screen and "procedure_cost" not in screen
    assert "bill_total" in (web / "api.ts").read_text(encoding="utf-8")
