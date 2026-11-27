"""A1 step 3: the conversation turn, template and model paths, and the fact lock.

No test calls a live API: the model is a scripted fake transport, and the
cache lives in a temporary directory.
"""
from __future__ import annotations

import json
from datetime import date

import pytest

from bima.assistant import conversation as conv
from bima.assistant.model import ModelClient, cache_key
from bima.personal.policy import load_spec

TODAY = date(2026, 11, 27)
CARE_HEART = "c7129fd19a356f30"


def _turn(message, profile=None, asking=None, **kw):
    payload = {"message": message, "profile": profile or {}, "asking": asking, **kw}
    return conv.turn(payload, today=TODAY, client=kw.pop("client", None))


def _walk(messages, **kw):
    profile, asking, out = {}, None, []
    for m in messages:
        r = conv.turn({"message": m, "profile": profile, "asking": asking, **kw}, today=TODAY)
        out.append(r)
        profile, asking = r["profile"], r["next_question"]
    return out


def test_slot_filling_dialogue_reaches_a_fit_report_in_english():
    rs = _walk(["Which policy should we look at? I am 34, my wife is 32.", "10 lakh", "no",
                "skip", "2", "lowest out of pocket"])
    assert rs[0]["next_question"] == "sum_insured"
    assert rs[0]["fit"] is None
    assert rs[1]["fit"]["ready"] is True
    assert rs[-1]["next_question"] is None
    last = rs[-1]
    p = last["profile"]
    assert p["sum_insured"]["value"] == 1000000.0 and p["sum_insured"]["source"] == "chat"
    assert p["room_rate"]["source"] == "assumed" and p["room_rate"]["value"] is None
    assert p["price_level"]["value"] == 2.0
    for r in rs:
        assert r["reply"]["lock"]["passed"], r["reply"]
        assert r["reply"]["source"] == "template"
    assert conv.rp.NOTICE in last["reply"]["text"]


def test_hindi_dialogue_is_answered_in_hindi_and_locked():
    rs = _walk(["मेरे पापा की उम्र चौंसठ साल है, उनके लिए कौन सी हेल्थ पॉलिसी ठीक रहेगी?",
                "पाँच लाख", "नहीं"])
    assert rs[0]["understood"] == ["members: father 64"]
    assert rs[0]["reply"]["lang"] == "hi"
    assert rs[1]["profile"]["sum_insured"]["value"] == 500000.0
    assert rs[2]["fit"]["ready"]
    for r in rs:
        assert r["reply"]["lock"]["passed"], r["reply"]
    assert conv.rp.NOTICE_HI in rs[2]["reply"]["text"]


def test_the_edited_profile_is_used_as_sent():
    r = _turn("show me the policies", profile={
        "members": [{"age": 40, "sex": "female"}], "sum_insured": 300000,
        "plans_child": False, "criterion": "lowest_expected_out_of_pocket"})
    assert r["fit"]["criterion"] == "lowest_expected_out_of_pocket"
    assert r["profile"]["members"]["source"] == "user"


def test_a_policy_question_with_a_policy_selected_goes_to_the_explainer():
    spec = load_spec(CARE_HEART)
    r = conv.turn({"message": "What is the room rent limit?", "_spec": spec}, today=TODAY)
    assert r["intent"] == "explain" and r["answer"]["route"] == "fields"
    assert r["reply"]["text"] == r["answer"]["text"] and r["reply"]["lock"]["passed"]


def test_number_words_and_digits_fill_the_same_slots():
    a = _turn("My father is sixty four, cover of five lakh")
    b = _turn("My father is 64, cover of 5 lakh")
    assert a["profile"] == b["profile"]


@pytest.mark.parametrize("message", ["", "x" * 2001])
def test_bad_messages(message):
    with pytest.raises(ValueError):
        _turn(message)


def test_template_replies_pass_the_lock_across_many_profiles():
    import random
    rnd = random.Random(20261127)
    for _ in range(25):
        members = [{"age": rnd.randint(0, 80), "sex": rnd.choice(["male", "female", None])}
                   for _ in range(rnd.randint(1, 4))]
        r = _turn("compare policies", profile={
            "members": members, "sum_insured": rnd.choice([300000, 500000, 1000000]),
            "plans_child": rnd.random() < 0.3, "room_rate": rnd.choice([None, 3000, 9000]),
            "criterion": rnd.choice(list(conv.rp.CRITERION_LABEL))},
            lang=rnd.choice(["en", "hi"]))
        assert r["reply"]["lock"]["passed"], (members, r["reply"])


# ------------------------------------------------------------------ the lock

def test_lock_catches_a_planted_amount_a_date_and_advice():
    r = _turn("compare", profile={"members": [{"age": 40}], "sum_insured": 500000,
                                  "plans_child": False})
    facts = conv.result_facts(r["fit"]) | conv.profile_facts(conv.from_payload(r["profile"]))
    first = r["fit"]["top"][0]
    good = f"{first['product']} is first in your order: you would pay ₹{conv.inr(first['total_you_pay'])}."
    assert conv.lock(good, facts)["passed"]
    assert not conv.lock("You would pay ₹12,345 on it.", facts)["passed"]
    assert not conv.lock("Its waiting period ends on 3 March 2031.", facts)["passed"]
    bad = conv.lock(f"{first['product']} is the best policy for you.", facts)
    assert [v["kind"] for v in bad["violations"]] == ["advice"]
    assert not conv.lock("I recommend this one.", facts)["passed"]


# --------------------------------------------------------------- model path

class Script:
    """A fake Messages API: returns the scripted replies in order."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.bodies: list[dict] = []

    def __call__(self, body):
        self.bodies.append(json.loads(json.dumps(body)))
        r = self.replies.pop(0)
        return r(body) if callable(r) else r


def _tool(name, args, i="t1"):
    return {"stop_reason": "tool_use", "content": [
        {"type": "thinking", "thinking": "", "signature": "sig"},
        {"type": "tool_use", "id": i, "name": name, "input": args}]}


def _text(t):
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": t}]}


def _first_oop(body) -> str:
    """The first listed policy's out-of-pocket, read from the tool result the
    fake model was sent: what a faithful model would say."""
    res = json.loads(body["messages"][-1]["content"][0]["content"])
    top = res["top"][0]
    return _text(f"{top['product']} is first in your chosen order: you would pay "
                 f"₹{conv.inr(top['total_you_pay'])}. {conv.rp.NOTICE}")


PROFILE = {"members": [{"age": 40}], "sum_insured": 500000, "plans_child": False}


def _client(tmp_path, script):
    return ModelClient("claude-haiku-5-5", live=False, transport=script, cache_dir=tmp_path)


def test_model_reply_with_tool_figures_passes(tmp_path):
    script = Script(_tool("get_fit_report", {}), _first_oop)
    r = conv.turn({"message": "compare", "profile": PROFILE, "use_model": True},
                  today=TODAY, client=_client(tmp_path, script))
    assert r["reply"]["source"] == "model" and r["reply"]["attempts"] == 1
    assert r["reply"]["lock"]["passed"]
    assert [c["tool"] for c in r["tool_calls"] if c.get("by") == "model"] == ["get_fit_report"]
    # The assistant's content, thinking block included, went back unchanged.
    assert script.bodies[1]["messages"][-2]["content"][0]["type"] == "thinking"
    assert script.bodies[0]["tool_choice"] == {"type": "auto"}
    assert "temperature" not in script.bodies[0]


def test_fabricated_figure_is_regenerated_once_then_passes(tmp_path):
    script = Script(_tool("get_fit_report", {}), _text("You would pay ₹99,999."),
                    lambda body: _text("The first policy in your order is listed above. "
                                       + conv.rp.NOTICE))
    r = conv.turn({"message": "compare", "profile": PROFILE, "use_model": True},
                  today=TODAY, client=_client(tmp_path, script))
    assert r["reply"]["source"] == "model" and r["reply"]["attempts"] == 2
    assert "99,999" in script.bodies[2]["messages"][-1]["content"]


def test_two_failures_fall_back_to_the_template(tmp_path):
    script = Script(_tool("get_fit_report", {}), _text("You would pay ₹99,999."),
                    _text("This is the best policy for you."))
    r = conv.turn({"message": "compare", "profile": PROFILE, "use_model": True},
                  today=TODAY, client=_client(tmp_path, script))
    assert r["reply"]["source"] == "template" and r["reply"]["fell_back"]
    assert r["reply"]["lock"]["passed"]
    assert [v["kind"] for v in r["reply"]["model_violations"]] == ["amount", "advice"]


def test_model_can_fill_the_profile(tmp_path):
    script = Script(_tool("update_profile", {"members": [{"age": 61, "sex": "female",
                                                          "relation": "mother"}],
                                             "sum_insured": 700000}),
                    _text("Thanks. Are you planning a child in the next few years?"))
    r = conv.turn({"message": "for my mom, she's sixty-one; seven lakh cover",
                   "use_model": True}, today=TODAY, client=_client(tmp_path, script))
    assert r["reply"]["source"] == "model"
    assert r["profile"]["members"]["value"][0]["age"] == 61
    assert r["profile"]["members"]["source"] == "chat"


def test_offline_without_a_cached_reply_uses_the_template(tmp_path):
    client = ModelClient("claude-haiku-5-5", live=False, cache_dir=tmp_path)
    r = conv.turn({"message": "compare", "profile": PROFILE, "use_model": True},
                  today=TODAY, client=client)
    assert r["reply"]["source"] == "template" and r["reply"]["fell_back"]
    assert "not in the model cache" in r["reply"]["fallback_reason"]


def test_a_cached_reply_is_served_offline(tmp_path):
    script = Script(_tool("get_fit_report", {}), _first_oop)
    payload = {"message": "compare", "profile": PROFILE, "use_model": True}
    first = conv.turn(payload, today=TODAY, client=_client(tmp_path, script))
    assert len(list(tmp_path.glob("*.json"))) == 2
    offline = ModelClient("claude-haiku-5-5", live=False, cache_dir=tmp_path)
    again = conv.turn(payload, today=TODAY, client=offline)
    assert again["reply"]["source"] == "model" and again["reply"]["cached"] is True
    assert again["reply"]["text"] == first["reply"]["text"]


def test_cache_key_is_stable_and_order_free():
    assert cache_key({"a": 1, "b": [1, 2]}) == cache_key({"b": [1, 2], "a": 1})
    assert cache_key({"a": 1}) != cache_key({"a": 2})


def test_a_model_reply_in_the_wrong_language_is_regenerated(tmp_path):
    script = Script(_text("Here is the comparison for your father."),
                    _text("ठीक है, आपके पापा के लिए बीमा राशि बताइए।"))
    r = conv.turn({"message": "मेरे पापा की उम्र 64 साल है", "use_model": True},
                  today=TODAY, client=_client(tmp_path, script))
    assert r["reply"]["source"] == "model" and r["reply"]["attempts"] == 2
    assert "Hindi" in script.bodies[1]["messages"][-1]["content"]


def test_language_share():
    assert conv.devanagari_share("पहली पॉलिसी Care Heart है, आपकी जेब से कुछ नहीं") > 0.4
    assert conv.devanagari_share("Hello") == 0.0


def test_a_hindi_message_made_only_of_number_words_is_still_hindi():
    """"दस लाख" normalises to digits; the language is read before that."""
    r = _turn("दस लाख", profile={"members": [{"age": 64}]}, asking="sum_insured")
    assert r["reply"]["lang"] == "hi"
    assert r["profile"]["sum_insured"]["value"] == 1000000.0


def test_amounts_in_number_words_are_checked():
    facts = conv.text_facts("cover of 10 lakh")
    assert conv.lock("आपका कवर दस लाख है", facts)["passed"]
    bad = conv.lock("आपको बयालीस हज़ार देने होंगे", facts)
    assert not bad["passed"] and bad["violations"][0]["kind"] == "amount"
    assert not conv.lock("you would pay forty two thousand rupees", facts)["passed"]


def test_amount_with_a_multiplier_after_the_digits_and_ages_are_not_false_alarms():
    """Two false alarms seen in the development pilot (27 Nov)."""
    p = conv.from_payload({"members": [{"age": 64}], "sum_insured": 1000000})
    facts = conv.profile_facts(p)
    assert conv.lock("पापा (64 वर्ष) के लिए ₹10 लाख का कवर दर्ज है।", facts)["passed"]
    assert not conv.lock("₹12 लाख का कवर", facts)["passed"]
    assert not conv.lock("a 65 year waiting period", facts)["passed"]


# The clause quotes ask_policy passes to the model are in the lock's
# allow-list (28 Nov, after A1 step 5: figures in those quotes caused 332
# false alarms and a regeneration on 17% of explainer turns).

HEARTBEAT = "10c99ba09f666f6d"      # step 5 item fi002: a quote states "4 years"


def _restate_a_quoted_period(body):
    """A faithful model: repeat a period that is only in a clause quote."""
    from bima.assistant.lock import PERIOD
    res = json.loads(body["messages"][-1]["content"][0]["content"])
    for c in res["citations"]:
        m = next((m for m in PERIOD.finditer(c["quote"])
                  if m.group(0) not in res["text"]), None)
        if m:
            return _text(f"The clause quoted says: {m.group(0)}.")
    raise AssertionError("no quote with a period of its own")


def test_a_figure_from_a_clause_quote_the_model_was_shown_passes(tmp_path):
    spec = load_spec(HEARTBEAT)
    script = Script(_tool("ask_policy", {"question": "waiting period for specific diseases"}),
                    _restate_a_quoted_period)
    r = conv.turn({"message": "What is the waiting period for specific diseases?",
                   "_spec": spec, "use_model": True},
                  today=TODAY, client=_client(tmp_path, script))
    assert r["reply"]["source"] == "model" and r["reply"]["attempts"] == 1
    assert r["reply"]["model_violations"] == [], r["reply"]["model_violations"]


def test_a_figure_in_no_quote_is_still_caught_after_ask_policy(tmp_path):
    spec = load_spec(HEARTBEAT)
    script = Script(_tool("ask_policy", {"question": "waiting period for specific diseases"}),
                    _text("The waiting period is 41 months."),
                    _text("The waiting period is 41 months."))
    r = conv.turn({"message": "What is the waiting period for specific diseases?",
                   "_spec": spec, "use_model": True},
                  today=TODAY, client=_client(tmp_path, script))
    assert r["reply"]["fell_back"]
    assert {v["kind"] for v in r["reply"]["model_violations"]} == {"period"}


# Routing with a policy selected (28 Nov, after A1 step 5: "buy" in "how many
# days after buying ..." and a slot word in a field question sent explainer
# questions to the advisor).

@pytest.mark.parametrize("message", [
    "How soon after I buy this policy is maternity covered?",
    "If I buy it today, when does the pre-existing disease waiting period end?",
    "Is the room rent capped if I buy the 5 lakh option?",
    "After how many months is a pregnancy covered?",
    "रूम रेंट की लिमिट कितनी है?",
    "Purchase ke baad PED ka waiting period kitna hai?",
])
def test_a_field_question_with_a_policy_selected_goes_to_the_explainer(message):
    r = conv.turn({"message": message, "_spec": load_spec(CARE_HEART)}, today=TODAY)
    assert r["intent"] == "explain", r["understood"]
    assert r["answer"]["route"] == "fields"


@pytest.mark.parametrize("message", [
    "How much would I pay on a bill of ₹2,00,000 with a 5 lakh sum insured?",
    "₹80,000 के बिल पर मुझे अपनी जेब से कितना देना होगा?",
])
def test_a_scenario_question_with_a_policy_selected_goes_to_the_explainer(message):
    r = conv.turn({"message": message, "_spec": load_spec(CARE_HEART)}, today=TODAY)
    assert r["intent"] == "explain"


@pytest.mark.parametrize("message", [
    "Which policy should I buy for my family?",
    "Compare policies for me and my wife",
    "I want to buy a policy for my parents",
    "मेरे पापा की उम्र 64 साल है",
])
def test_advisor_messages_still_go_to_the_advisor_with_a_policy_selected(message):
    r = conv.turn({"message": message, "_spec": load_spec(CARE_HEART)}, today=TODAY)
    assert r["intent"] == "profile"


def test_without_a_policy_buy_still_goes_to_the_advisor():
    r = conv.turn({"message": "When does cover begin after I buy?"}, today=TODAY)
    assert r["intent"] == "profile"


@pytest.mark.parametrize("message", [
    "How long after I buy can I make my first claim?",
    "Can I use this policy to buy a car?",
])
def test_buy_in_a_question_about_the_selected_policy_is_not_an_advisor_request(message):
    r = conv.turn({"message": message, "_spec": load_spec(CARE_HEART)}, today=TODAY)
    assert r["intent"] == "explain"


# The orchestrator prompt (28 Nov, after A1 step 5 P5: with the profile
# complete the models mostly asked the next optional question instead of
# describing the fit report).

def test_the_prompt_says_to_call_the_fit_report_when_the_profile_is_complete():
    from bima.assistant import orchestrator as orch
    assert "get_fit_report" in orch.SYSTEM and "complete" in orch.SYSTEM.lower()
    done = conv.from_payload(PROFILE)
    assert "Missing from the profile: nothing" in orch._user_content("hi", "en", done, None)
    assert "call get_fit_report" in orch._user_content("hi", "en", done, None)
    part = conv.from_payload({"members": [{"age": 40}]})
    text = orch._user_content("hi", "en", part, None)
    assert "Missing from the profile: sum_insured" in text
    assert "call get_fit_report" not in text


def test_update_profile_accepts_an_age_in_days():
    from bima.assistant import orchestrator as orch
    member = next(t for t in orch.TOOLS if t["name"] == "update_profile")[
        "input_schema"]["properties"]["members"]["items"]
    assert "age_days" in member["properties"]


def test_an_explainer_turn_is_not_told_what_the_profile_lacks():
    from bima.assistant import orchestrator as orch
    text = orch._user_content("What is the co-pay?", "en", conv.from_payload({}),
                              load_spec(CARE_HEART), "explain")
    assert "Missing from the profile" not in text


def test_a_question_without_a_question_mark_is_still_a_question():
    # The QUESTION pattern had a backspace byte where \b was meant, so its
    # start-word branch never matched (found by test_no_control_bytes).
    assert conv.QUESTION.search("how long after I buy can I claim")
    r = conv.turn({"message": "how long after I buy can I make a claim",
                   "_spec": load_spec(CARE_HEART)}, today=TODAY)
    assert r["intent"] == "explain"
