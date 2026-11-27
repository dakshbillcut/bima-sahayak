"""A member's sex from the user's own words (28 Nov, after the A1 v2 test).

Every v2 failure (P3, P4) was a member whose sex the user gave by a relation
word or by Hindi agreement, with the profile holding the relation but not the
sex. These are known-answer cases for the deterministic fill: the v2 failure
patterns (the v2 set is now a development set), more Hindi and Hinglish, and
words that fill nothing. No test calls a live API.
"""
from __future__ import annotations

import json
from datetime import date

import pytest

from bima.assistant import conversation as conv
from bima.assistant import orchestrator as orch
from bima.assistant.model import ModelClient
from bima.assistant.slots import extract, fill_sex, merge_members, relation_sex, speaker_sex
from bima.household.profile import from_payload

TODAY = date(2026, 11, 28)


def _members(text):
    return [(m["relation"], m["age"], m["sex"]) for m in extract(text).slots.get("members", [])]


# ------------------------------------------------------------ relation words

@pytest.mark.parametrize("word, sex", [
    ("wife", "female"), ("husband", "male"), ("mother", "female"), ("father", "male"),
    ("son", "male"), ("daughter", "female"), ("brother", "male"), ("sister", "female"),
    ("grandmother", "female"), ("grandfather", "male"), ("uncle", "male"), ("aunt", "female"),
    ("Grandmother", "female"), (" Brother ", "male"),
    ("पत्नी", "female"), ("पति", "male"), ("माँ", "female"), ("पिता", "male"),
    ("बेटा", "male"), ("बेटी", "female"), ("भाई", "male"), ("बहन", "female"),
    ("दादी", "female"), ("दादा", "male"), ("नानी", "female"), ("नाना", "male"),
    ("चाचा", "male"), ("चाची", "female"),
    ("bhai", "male"), ("behen", "female"), ("papa", "male"), ("mummy", "female"),
    ("dadi", "female"), ("nana", "male"), ("chacha", "male"),
    # As a model writes it in update_profile (seen in the v2 tool calls)
    ("grandfather (नाना)", "male"), ("grandmother (नानी)", "female"),
    ("maternal grandmother", "female"), ("paternal uncle", "male"),
    ("mother-in-law", "female"), ("father-in-law", "male"),
])
def test_relation_word_gives_the_sex(word, sex):
    got, matched = relation_sex(word)
    assert got == sex and matched


@pytest.mark.parametrize("word", [
    "parent", "parents", "child", "kid", "spouse", "partner", "sibling", "माता-पिता",
    "बच्चा", "self", "adult", "teenager", "", None, "friend",
    "mother/father",          # two sexes in one relation: fill nothing
])
def test_words_without_a_sex_fill_nothing(word):
    assert relation_sex(word) == (None, None)


# --------------------------------------------------- the speaker's agreement

@pytest.mark.parametrize("text, sex", [
    ("मैं 28 साल की हूँ, अकेली।", "female"),            # v2hi05
    ("main 52 saal ka hoon, restoration wali policy chahiye", "male"),   # v2hi09
    ("मेरी उम्र 60 साल है, गाँव में रहता हूँ।", "male"),   # v2hi13
    ("main 41 ki hoon aur mere do bachche hain, 10 aur 7 saal ke", "female"),  # v2hi24
    ("मैं दिल्ली में रहती हूँ", "female"),
    ("मैं 35 का हूं", "male"),
    ("मैं अकेला हूँ", "male"),
    ("main pune mein rehti hoon", "female"),
    ("main kaam karta hun", "male"),
    ("मैं पॉलिसी लेना चाहती हूँ", "female"),
])
def test_speaker_sex_from_hindi_agreement(text, sex):
    got, matched = speaker_sex([text])
    assert got == sex and matched


@pytest.mark.parametrize("text", [
    "I am 30",
    "मेरी उम्र 30 है",                    # no verb that agrees
    "मेरी बहन 26 साल की है।",           # है: about the sister, not the speaker
    "दादी 79 की हैं।",
    "main 30 ka hoon aur pune mein rehti hoon",   # contradicts itself: nothing
    "मैं भारतीय हूँ",                     # an adjective with no gender
    "मैं माता हूँ",                         # a noun ending -ता, not a verb
])
def test_speaker_sex_not_read(text):
    assert speaker_sex([text]) == (None, None)


def test_explicit_english_statement_is_read_for_the_speaker():
    assert speaker_sex(["I am a woman, 31"])[0] == "female"
    assert speaker_sex(["I am a man"])[0] == "male"


def test_explicit_statement_beats_agreement():
    assert speaker_sex(["I am a woman. main pune mein rehta hoon"])[0] == "female"


# -------------------------------------------------- the deterministic filler

@pytest.mark.parametrize("text, want", [
    ("I need a policy for my grandmother, she is 81.", [("grandmother", 81, "female")]),
    ("Can you help me compare plans? It's for my brother, who is 24.",
     [("brother", 24, "male")]),
    ("Please find options for my uncle who is 73.", [("uncle", 73, "male")]),
    ("मैं 28 साल की हूँ, अकेली।", [("self", 28, "female")]),
    ("main 52 saal ka hoon, restoration wali policy chahiye", [("self", 52, "male")]),
    ("दादी 79 की हैं।", [("grandmother", 79, "female")]),
    ("bhai 31 ka hai, uske liye 5 lakh ki policy", [("brother", 31, "male")]),
    ("मेरी उम्र 60 साल है, गाँव में रहता हूँ।", [("self", 60, "male")]),
    ("मेरी बहन 26 साल की है।", [("sister", 26, "female")]),
    ("चाचा 65 के हैं।", [("uncle", 65, "male")]),
    ("main 41 ki hoon aur mere do bachche hain, 10 aur 7 saal ke",
     [("self", 41, "female"), ("child", 10, None), ("child", 7, None)]),
    # "bhai" used to address someone is not a brother aged 30
    ("bhai, main 30 ka hoon", [("self", 30, "male")]),
    ("my sister 30 and my aunt 58", [("sister", 30, "female"), ("aunt", 58, "female")]),
    ("नाना 80 और नानी 76", [("grandfather", 80, "male"), ("grandmother", 76, "female")]),
    ("behen 22 hai", [("sister", 22, "female")]),
    ("I am a woman, I am 31", [("self", 31, "female")]),
    ("I am 30", [("self", 30, None)]),
])
def test_extract_fills_the_sex(text, want):
    assert sorted(_members(text), key=str) == sorted(want, key=str)


def test_extract_says_which_words_gave_the_sex():
    ex = extract("मैं 28 साल की हूँ और दादी 79 की हैं")
    assert any("की हूँ" in n and "female" in n for n in ex.sex_from)
    assert any("दादी" in n and "female" in n for n in ex.sex_from)
    assert not extract("I am 30").sex_from


def test_apply_records_chat_with_the_matched_words():
    ex = extract("I need a policy for my grandmother, she is 81.")
    p = conv.apply(from_payload({}), ex, None)
    assert p.members.source == "chat"
    assert p.members.value[0].sex == "female"
    assert "grandmother" in p.members.note and "female" in p.members.note


def test_agreement_in_a_later_message_fills_the_speaker():
    p = conv.apply(from_payload({}), extract("मेरी उम्र 60 साल है"), None)
    assert p.members.value[0].sex is None
    p = conv.apply(p, extract("गाँव में रहता हूँ"), None)
    assert p.members.value[0].sex == "male"
    assert "रहता हूँ" in p.members.note


def test_agreement_never_overrides_an_explicit_sex():
    p = from_payload({"members": [{"age": 30, "relation": "self", "sex": "female"}]})
    p = conv.apply(p, extract("main pune mein rehta hoon"), None)
    assert p.members.value[0].sex == "female"


def test_a_restated_member_keeps_its_sex():
    old = [{"age": 30, "relation": "self", "sex": "female"}]
    got = merge_members(old, [{"age": 31, "relation": "self", "sex": None}])
    assert got == [{"age": 31, "relation": "self", "sex": "female"}]


def test_two_siblings_are_both_kept():
    got = merge_members([], [{"age": 24, "relation": "brother", "sex": "male"},
                             {"age": 20, "relation": "brother", "sex": "male"}])
    assert [m["age"] for m in got] == [24, 20]


# ----------------------------------------------- update_profile (the model)

def test_fill_sex_from_the_relation_the_model_wrote():
    members, notes = fill_sex([{"age": 81, "relation": "grandmother"}],
                              ["I need a policy for my grandmother, she is 81."])
    assert members[0]["sex"] == "female" and "grandmother" in notes[0]


def test_fill_sex_cites_the_users_word_when_the_model_translated_it():
    members, notes = fill_sex([{"age": 79, "relation": "grandmother"}], ["दादी 79 की हैं।"])
    assert members[0]["sex"] == "female" and "दादी" in notes[0]


@pytest.mark.parametrize("relation, text, sex", [
    ("दादी", "दादी 79 की हैं।", "female"),
    ("चाचा", "चाचा 65 के हैं।", "male"),
    ("brother", "bhai 31 ka hai", "male"),
    ("sister", "मेरी बहन 26 साल की है।", "female"),
    ("uncle", "Please find options for my uncle who is 73.", "male"),
    # "spouse" says no sex, but the user said "wife" (v2en05)
    ("spouse", "My wife and I are 31 and 30 and hoping to start a family soon.", "female"),
    ("partner", "my husband is 40", "male"),
    ("self", "मैं 28 साल की हूँ, अकेली।", "female"),
    ("self", "main 52 saal ka hoon", "male"),
    ("me", "main 41 ki hoon", "female"),
])
def test_fill_sex_cases(relation, text, sex):
    members, notes = fill_sex([{"age": 30, "relation": relation}], [text])
    assert members[0]["sex"] == sex and len(notes) == 1


@pytest.mark.parametrize("relation, text", [
    ("parent", "for my parent, 60"),
    ("child", "my child is 5"),
    ("spouse", "my spouse is 30"),
    ("partner", "my partner is 30"),
    ("spouse", "my wife and her sister's husband"),        # both: nothing
    ("self", "I am 30"),
    ("parent", "माता-पिता 60 और 58"),
    ("child", "एक बच्चा 3 साल का"),
    (None, "मैं 28 साल की हूँ"),          # no relation: not assumed to be the speaker
])
def test_fill_sex_no_fill(relation, text):
    members, notes = fill_sex([{"age": 30, "relation": relation}], [text])
    assert members[0].get("sex") is None and notes == []


def test_fill_sex_never_overrides_a_stated_sex():
    members, notes = fill_sex([{"age": 81, "relation": "grandmother", "sex": "male"}],
                              ["grandmother 81"])
    assert members[0]["sex"] == "male" and notes == []


def test_fill_sex_keeps_the_sex_already_in_the_profile():
    old = [{"age": 28, "relation": "self", "sex": "female"}]
    members, _ = fill_sex([{"age": 28, "relation": "self"}], ["तीन लाख"], old=old)
    assert members[0]["sex"] == "female"


# The model path end to end, with a scripted fake transport

class Script:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.bodies: list[dict] = []

    def __call__(self, body):
        self.bodies.append(json.loads(json.dumps(body)))
        return self.replies.pop(0)


def _tool(name, args):
    return {"stop_reason": "tool_use", "content": [
        {"type": "tool_use", "id": "t1", "name": name, "input": args}]}


def _text(t):
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": t}]}


@pytest.mark.parametrize("message, relation, sex", [
    ("I need a policy for my grandmother, she is 81.", "grandmother", "female"),
    ("दादी 79 की हैं।", "दादी", "female"),
    ("मैं 28 साल की हूँ, अकेली।", "self", "female"),
    ("मेरी उम्र 60 साल है, गाँव में रहता हूँ।", "self", "male"),
    ("My wife and I are 31 and 30 and hoping to start a family soon.", "spouse", "female"),
])
def test_update_profile_fills_the_sex(tmp_path, message, relation, sex):
    script = Script(_tool("update_profile", {"members": [{"age": 30, "relation": relation}]}),
                    _text("What sum insured should we compare at?"))
    client = ModelClient("claude-haiku-5-5", live=False, transport=script, cache_dir=tmp_path)
    # The scripted reply is English, so the reply language is fixed to English
    # (a Hindi turn would regenerate a reply in the wrong language).
    r = conv.turn({"message": message, "use_model": True, "lang": "en"}, today=TODAY,
                  client=client)
    m = r["profile"]["members"]
    assert m["source"] == "chat" and m["value"][0]["sex"] == sex
    assert m["note"] and sex in m["note"]
    # The tool result the model saw has the filled profile too
    res = json.loads(script.bodies[1]["messages"][-1]["content"][0]["content"])
    assert res["profile"]["members"]["value"][0]["sex"] == sex


def test_update_profile_reads_agreement_from_an_earlier_user_turn():
    state = orch._Turn(from_payload({}), None, TODAY,
                       user_texts=["main 52 saal ka hoon", "15 lakh"])
    out = state.run("update_profile", {"members": [{"age": 52, "relation": "self"}]})
    assert out["profile"]["members"]["value"][0]["sex"] == "male"


def test_update_profile_keeps_a_stated_sex():
    state = orch._Turn(from_payload({}), None, TODAY, user_texts=["main pune mein rehti hoon"])
    out = state.run("update_profile",
                    {"members": [{"age": 30, "relation": "self", "sex": "male"}]})
    assert out["profile"]["members"]["value"][0]["sex"] == "male"
