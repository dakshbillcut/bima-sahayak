"""A1: the explainer's offline path (router, tools, templates)."""
from __future__ import annotations

import glob
from pathlib import Path

import pytest

from bima.assistant import explain, library
from bima.schemas.policy_spec import PolicySpec

SPECS = Path(__file__).resolve().parents[1] / "data" / "policy_specs" / "wordings"
CARE_HEART = "c7129fd19a356f30"


def _spec(doc_id: str = CARE_HEART) -> PolicySpec:
    path = next(SPECS.glob(f"*{doc_id}.json"), None)
    if path is None or not library.STORE.exists():
        pytest.skip("parsed specs or clause store not on this machine")
    return PolicySpec.model_validate_json(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(("question", "lang"), [
    ("What is the room rent limit?", "en"),
    ("कमरे का किराया कितना है?", "hi"),
    ("PED ka waiting period kitna hai?", "hi"),
    ("Is cataract covered?", "en"),
])
def test_language(question, lang):
    assert explain.language(question) == lang


@pytest.mark.parametrize(("question", "keys"), [
    ("What is the room rent limit?", ["room_rent"]),
    ("Is there a co-payment?", ["co_pay"]),
    ("What is the ICU room limit?", ["icu"]),
    ("What are the waiting periods?", list(explain.WAITING_KEYS)),
    ("What is the waiting period for pre-existing diseases?", ["waiting_ped"]),
    ("मातृत्व प्रतीक्षा अवधि कितनी है?", ["waiting_maternity"]),
    ("Does it pay for an ambulance?", ["ambulance"]),
    # Hindi in Devanagari transliteration (28 Nov, after A1 step 5: the
    # DEMO_SCRIPT's own "रूम रेंट" found no field).
    ("मेरी पॉलिसी में रूम रेंट की लिमिट कितनी है?", ["room_rent"]),
    ("रूम कैटेगरी की लिमिट क्या है?", ["room_rent"]),
    ("आईसीयू रूम का खर्च कितना मिलेगा?", ["icu"]),
])
def test_routing(question, keys):
    assert explain.route_fields(question) == keys


def test_room_rent_known_answer_with_its_clause():
    a = explain.answer(_spec(), "What is the room rent limit?")
    assert a.route == "fields"
    assert a.text.startswith("Room rent is covered up to 1% of the sum insured per day.")
    assert a.citations[0]["page"] == 10
    assert a.lock["passed"]


def test_the_same_question_in_hindi_gives_the_same_figure():
    a = explain.answer(_spec(), "कमरे का किराया कितना मिलेगा?")
    assert a.lang == "hi" and a.route == "fields"
    assert "1%" in a.text and "प्रति दिन" in a.text


def test_what_is_x_defines_only_an_exact_term():
    assert explain.answer(_spec(), "What is co-payment?").route == "define"
    assert explain.answer(_spec(), "What is the room rent limit?").route == "fields"


def test_hinglish_definition():
    a = explain.answer(_spec(), "co-payment ka matlab kya hai")
    assert a.route == "define" and a.lang == "hi"
    assert "Co-payment means" in a.text


def test_a_question_the_policy_does_not_answer_abstains():
    a = explain.answer(_spec(), "Does it cover space travel?")
    assert a.abstained and "does not say" in a.text and a.citations == []


def test_a_field_not_read_shows_clauses_rather_than_abstaining():
    a = explain.answer(_spec(), "Is there a deductible?")
    assert not a.abstained
    assert "could not read" in a.text and a.clauses


def test_a_scenario_question_asks_for_what_it_needs():
    a = explain.answer(_spec(), "How much will I pay for a knee surgery?")
    assert a.route == "scenario_needs"
    assert set(a.needs) == {"procedure_cost", "days", "room_rate", "sum_insured"}


QUESTIONS = (
    "What is the room rent limit?", "What are the waiting periods?",
    "Is there a co-payment?", "How long are pre-hospitalisation expenses covered?",
    "Is AYUSH covered?", "What is excluded?", "Is there a cumulative bonus?",
    "Does it pay for an ambulance?", "What is a deductible?", "Are dental treatments covered?",
    "कमरे का किराया कितना है?", "प्रतीक्षा अवधि कितनी है?",
)


def test_every_template_answer_passes_the_lock_on_every_library_policy():
    paths = sorted(glob.glob(str(SPECS / "*.json")))
    if not paths or not library.STORE.exists():
        pytest.skip("parsed specs or clause store not on this machine")
    failed = []
    for p in paths:
        spec = PolicySpec.model_validate_json(Path(p).read_text(encoding="utf-8"))
        for q in QUESTIONS:
            a = explain.answer(spec, q)
            if not a.lock["passed"]:
                failed.append((spec.doc_id, q, a.lock["violations"]))
    assert failed == []
