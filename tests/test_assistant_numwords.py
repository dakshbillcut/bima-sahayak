"""Number words written as digits before clause search (A1 fix, lead prompt 2.5).

Speech-to-text writes "64"; the voice scripts say "sixty four". The explainer
must give the same answer to both (reports/A1_voice.md found that it did not).
"""
from __future__ import annotations

import json

import pytest

from bima.assistant import explain
from bima.assistant.numwords import normalise, value_of
from bima.personal.policy import load_spec


@pytest.mark.parametrize("text, expected", [
    ("My father is sixty four", "My father is 64"),
    ("my father is sixty-four years old", "my father is 64 years old"),
    ("Forty Two thousand rupees", "42000 rupees"),
    ("forty two thousand", "42000"),
    ("two lakh fifty thousand", "250000"),
    ("one hundred and twenty days", "120 days"),
    ("a hundred days", "100 days"),
    ("five lakh", "500000"),
    ("2 lakh", "200000"),
    ("1.5 lakh", "150000"),
    ("Rs 3 lakhs", "Rs 300000"),
    ("42 thousand", "42000"),
    ("ten crore", "100000000"),
    ("thirty six months", "36 months"),
    ("nineteen", "19"),
    ("ninety-nine", "99"),
    ("forty", "40"),
])
def test_english(text, expected):
    assert normalise(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("मेरे पापा की उम्र चौंसठ साल है", "मेरे पापा की उम्र 64 साल है"),
    ("बयालीस हज़ार रुपये", "42000 रुपये"),
    ("नब्बे हज़ार का बिल", "90000 का बिल"),
    ("नब्बे हजार", "90000"),             # without the nukta
    ("पाँच लाख", "500000"),
    ("पांच लाख", "500000"),              # anusvara for chandrabindu
    ("डेढ़ लाख", "150000"),
    ("ढाई लाख", "250000"),
    ("दो लाख", "200000"),
    ("तीन सौ", "300"),
    ("छत्तीस महीने", "36 महीने"),
    ("अड़तालीस महीने", "48 महीने"),
    ("अडतालीस महीने", "48 महीने"),        # without the nukta
    ("एक करोड़", "10000000"),
    ("५ लाख", "500000"),                # Devanagari digits
    ("२ साल", "2 साल"),
    ("50 hazaar", "50000"),
    ("do lakh", "200000"),
    ("dedh lakh", "150000"),
])
def test_hindi_and_hinglish(text, expected):
    assert normalise(text) == expected


def test_every_hindi_number_from_one_to_ninety_nine_has_one_value():
    from bima.assistant.numwords import HINDI
    values = sorted(set(HINDI.values()))
    assert values[:99] == list(range(1, 100))


@pytest.mark.parametrize("text", [
    "Is there anyone who can help?",          # "one" inside a word
    "Is it one of the exclusions?",           # "one" not a count of anything
    "बता दो कि क्या कवर है",                   # "दो" = give
    "एक बात बताइए",                            # "एक" as an article
    "Is there a second opinion cover?",       # ordinals are not changed
    "Section 4.1 and Excl02",
    "What is 64?",
    "a room at Rs 5000 a day",
])
def test_words_that_are_not_figures_are_left_alone(text):
    assert normalise(text) == text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))


def test_ambiguous_small_words_convert_before_a_unit_or_multiplier():
    assert normalise("one year") == "1 year"
    assert normalise("एक साल") == "1 साल"
    assert normalise("दो साल") == "2 साल"
    assert normalise("one lakh") == "100000"


def test_value_of():
    assert value_of("sixty four") == 64
    assert value_of("चौंसठ") == 64
    assert value_of("not a number") is None


def _signature(a) -> str:
    calls = [(c["tool"], json.dumps(c["args"], sort_keys=True, ensure_ascii=False))
             for c in a.tool_calls]
    return json.dumps({"route": a.route, "abstained": a.abstained, "calls": calls,
                       "cited": sorted(c.get("clause_id", "") for c in a.citations),
                       "shown": sorted(c["clause_id"] for c in a.clauses)},
                      ensure_ascii=False)


@pytest.mark.parametrize("words, digits", [
    ("My father is sixty four and has high blood pressure. Which health policy should "
     "we look at?",
     "My father is 64 and has high blood pressure. Which health policy should we look at?"),
    ("The insurer cut forty two thousand rupees from my bill. Is that correct?",
     "The insurer cut 42,000 rupees from my bill. Is that correct?"),
    ("Is there a waiting period of thirty six months?",
     "Is there a waiting period of 36 months?"),
    ("मेरे पापा की उम्र चौंसठ साल है, उनके लिए कौन सी हेल्थ पॉलिसी ठीक रहेगी?",
     "मेरे पापा की उम्र 64 साल है, उनके लिए कौन सी हेल्थ पॉलिसी ठीक रहेगी?"),
    ("मेरा हॉस्पिटल बिल नब्बे हज़ार का है, पॉलिसी कितना देगी?",
     "मेरा हॉस्पिटल बिल 90,000 का है, पॉलिसी कितना देगी?"),
])
@pytest.mark.parametrize("doc_id", ["c7129fd19a356f30", "73ff738922e11968"])
def test_explainer_gives_the_same_answer_to_words_and_digits(words, digits, doc_id):
    spec = load_spec(doc_id)
    assert spec is not None
    assert _signature(explain.answer(spec, words)) == _signature(explain.answer(spec, digits))
