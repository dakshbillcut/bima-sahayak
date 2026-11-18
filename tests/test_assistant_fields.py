"""A1: get_field, read from parsed specs, cited only where the document agrees."""
from __future__ import annotations

import glob
from decimal import Decimal
from pathlib import Path

import pytest

from bima.assistant import fields, library
from bima.assistant.lock import passes
from bima.schemas.policy_spec import PolicySpec

SPECS = Path(__file__).resolve().parents[1] / "data" / "policy_specs" / "wordings"


def _spec(doc_id: str) -> PolicySpec:
    path = next(SPECS.glob(f"*{doc_id}.json"), None)
    if path is None:
        pytest.skip("parsed specs not on this machine")
    return PolicySpec.model_validate_json(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def all_specs():
    paths = sorted(glob.glob(str(SPECS / "*.json")))
    if not paths or not library.STORE.exists():
        pytest.skip("parsed specs or clause store not on this machine")
    return [PolicySpec.model_validate_json(Path(p).read_text(encoding="utf-8")) for p in paths]


# ---- known answers on one policy, read off its wording by hand (18 Nov) ------

CARE_HEART = "c7129fd19a356f30"


def test_room_rent_known_answer():
    a = fields.get_field(_spec(CARE_HEART), "room_rent")
    assert a.read
    assert "1% of the sum insured per day" in a.en
    assert "Single Private Room" in a.en
    assert a.facts.percents == {Decimal("1")}
    assert a.citations and a.citations[0]["page"] == 10


def test_ped_waiting_period_known_answer():
    a = fields.get_field(_spec(CARE_HEART), "waiting_ped")
    assert a.en == "The waiting period for pre-existing diseases is 24 months."
    assert a.citations[0]["section"] == "15" and a.citations[0]["page"] == 17
    assert "24 months of continuous coverage" in a.citations[0]["quote"]


def test_pre_hospitalisation_known_answer():
    a = fields.get_field(_spec(CARE_HEART), "pre_hospitalisation")
    assert a.en == "Medical expenses before admission are covered for 30 days."
    assert a.citations[0]["section"] == "3.1.2"


# ---- rules -------------------------------------------------------------------

def test_every_template_passes_its_own_lock_on_every_library_policy(all_specs):
    """A template that failed the lock would be replaced by... itself. So every
    figure a template states must be among the facts it returns."""
    bad = []
    for spec in all_specs:
        for entry in fields.CATALOGUE:
            a = fields.get_field(spec, entry.key)
            for text in (a.en, a.hi):
                if not passes(text, a.facts):
                    bad.append((spec.doc_id, entry.key, text))
    assert bad == []


def test_an_assumed_sum_insured_is_never_presented_as_the_policys(all_specs):
    for spec in all_specs:
        assumed = any(e.doc_id.startswith("assumption:") for e in spec.sum_insured.evidence)
        if assumed:
            a = fields.get_field(spec, "sum_insured")
            assert not a.read and not a.facts.amounts
            assert "schedule" in a.note


def test_a_field_not_read_states_no_figure_and_hands_over_a_search(all_specs):
    spec = next(s for s in all_specs if s.deductible.is_missing)
    a = fields.get_field(spec, "deductible")
    assert not a.read and a.value is None
    assert a.facts.as_dict() == fields.Facts().as_dict()
    assert "could not read" in a.en and "does not say" not in a.en
    assert a.search


def test_a_citation_is_dropped_when_the_document_does_not_contain_the_quote(monkeypatch):
    spec = _spec(CARE_HEART)
    toy = library.Policy(CARE_HEART, [library.Clause("x:c1", 10, "10", "unrelated text only")])
    monkeypatch.setattr(library, "policy", lambda doc_id, store=None: toy)
    a = fields.get_field(spec, "room_rent")
    assert a.read and a.citations == [] and a.unverified_evidence >= 1


def test_citations_name_document_section_and_page(all_specs):
    for spec in all_specs[:40]:
        for entry in fields.CATALOGUE:
            for c in fields.get_field(spec, entry.key).citations:
                assert c["doc_id"] == spec.doc_id
                assert isinstance(c["page"], int) and c["page"] >= 1
                assert c["quote"]
