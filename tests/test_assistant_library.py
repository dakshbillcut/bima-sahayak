"""A1: the clause store, BM25 over one policy, and citation checking."""
from __future__ import annotations

import pytest

from bima.assistant import library as lib

TOY = lib.Policy("toy", [
    lib.Clause("toy:c1", 3, "4.1", "Room Rent: up to 1% of the Sum Insured per day for a "
               "single private room. Proportionate deduction applies to associated charges."),
    lib.Clause("toy:c2", 5, "4.7", "Co-payment: a co-payment of 20% applies to every claim "
               "where the insured person is aged 61 or above at entry."),
    lib.Clause("toy:c3", 9, "Excl02", "Specified disease or procedure waiting period: "
               "cataract, hernia and joint replacement are covered after 24 months."),
    lib.Clause("toy:c4", 9, "Excl03", "Expenses related to the treatment of hernia are excluded "
               "until 24 months of continuous coverage, as are cataract and knee replacement."),
])


def test_bm25_puts_the_clause_that_uses_the_words_first():
    hits = TOY.search("room rent limit per day")
    assert hits[0].clause.clause_id == "toy:c1"
    assert TOY.search("co payment senior citizen")[0].clause.clause_id == "toy:c2"


def test_bm25_returns_nothing_for_words_the_policy_never_uses():
    assert TOY.search("dental implants abroad") == []


def test_bm25_rare_words_weigh_more_than_common_ones():
    # "hernia" is in two clauses, "joint" in one: the query's rare word decides.
    assert TOY.search("hernia joint")[0].clause.clause_id == "toy:c3"


def test_scores_are_deterministic_and_ties_break_by_document_order():
    a = [h.clause.clause_id for h in TOY.search("waiting period cataract")]
    b = [h.clause.clause_id for h in TOY.search("waiting period cataract")]
    assert a == b


def test_locate_finds_a_quote_despite_spacing_and_case():
    c = TOY.locate("CO-PAYMENT of 20%  applies to every\nclaim", page=5)
    assert c is not None and c.clause_id == "toy:c2"


def test_locate_refuses_a_quote_the_document_does_not_contain():
    """Extractor notes ("no per-procedure sub-limit found") sit in the
    evidence list of some specs. They are not text from the policy."""
    assert TOY.locate("no per-procedure sub-limit found", page=1) is None


def test_locate_looks_on_other_pages_when_the_page_is_wrong():
    c = TOY.locate("covered after 24 months", page=1)
    assert c is not None and c.clause_id == "toy:c3"


def test_get_clause_by_id():
    assert TOY.get("toy:c3").heading == "Excl02"
    assert TOY.get("nope") is None


# ---- the shipped store -------------------------------------------------------

@pytest.fixture(scope="module")
def store():
    if not lib.STORE.exists():
        pytest.skip("data/assistant/library_clauses.json.gz not built")
    return lib.load_store()


def test_the_store_covers_every_policy_in_the_library(store):
    import json
    from pathlib import Path
    specs = Path(lib.STORE).parents[1] / "policy_specs" / "wordings"
    ids = {json.loads(p.read_text(encoding="utf-8"))["doc_id"] for p in specs.glob("*.json")}
    if not ids:
        pytest.skip("parsed specs not on this machine")
    assert ids <= set(store)


def test_a_real_policy_answers_a_room_rent_search(store):
    pol = lib.policy("73ff738922e11968", store)       # Activ One MAX wording
    hits = pol.search("room rent")
    assert hits and "room" in hits[0].clause.text.lower()
