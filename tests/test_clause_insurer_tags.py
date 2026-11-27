"""Every clause carries the insurer of its own document (bug of 28 Nov).

A distinct clause text found in two insurers' wordings keeps its clause ids in
reading order and its insurers as a sorted set, so the two lists do not line
up. The gold sample took ``insurers[0]`` beside ``clause_ids[0]`` and tagged
the IRDAI standard fraud clause of Niva Bupa Heart Beat (``10c99ba09f66``) as
Aditya Birla, the alphabetically first insurer that prints the same text.
"""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from pathlib import Path

import pytest

from bima.parsing.clauses import doc_of, doc_sources, source_of

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
CLAUSES = DATA / "data" / "processed" / "clauses" / "health_clauses.jsonl"
HEART_BEAT = "10c99ba09f66"

ROWS = [
    {"clause_id": "10c99ba09f66:c127.p2", "insurer": "niva_bupa", "doc_type": "wording"},
    {"clause_id": "39e454dea561:c112.p2", "insurer": "aditya_birla_health", "doc_type": "wording"},
    {"clause_id": "1e9ee1f49ca3:c12.p8", "insurer": "star_health", "doc_type": "cis"},
]
# the distinct-text record as run_b6_prelabels writes it: ids in reading order, insurers sorted
FRAUD = {"text_id": "161ee1a9ce81fb83",
         "clause_ids": ["10c99ba09f66:c127.p2", "39e454dea561:c112.p2"],
         "insurers": ["aditya_birla_health", "niva_bupa"], "doc_types": ["wording"]}


def test_doc_of():
    assert doc_of("10c99ba09f66:c127.p2") == HEART_BEAT
    assert doc_of("10c99ba09f66:c5") == HEART_BEAT


def test_source_is_the_insurer_of_the_clause_not_the_first_of_the_set():
    src = source_of(FRAUD, doc_sources(ROWS))
    assert src == {"clause_id": "10c99ba09f66:c127.p2", "insurer": "niva_bupa",
                   "doc_type": "wording"}


def test_a_document_with_two_insurers_is_refused():
    rows = ROWS + [{"clause_id": "10c99ba09f66:c9", "insurer": "aditya_birla_health",
                    "doc_type": "wording"}]
    with pytest.raises(ValueError, match="10c99ba09f66"):
        doc_sources(rows)


def test_a_clause_from_an_unknown_document_is_refused():
    with pytest.raises(KeyError):
        source_of({**FRAUD, "clause_ids": ["ffffffffffff:c1"]}, doc_sources(ROWS))


@pytest.mark.skipif(not CLAUSES.exists(), reason="clause corpus not in this checkout (set BIMA_DATA_ROOT)")
def test_corpus_every_document_has_one_insurer_and_heart_beat_is_niva_bupa():
    rows = [json.loads(x) for x in CLAUSES.open(encoding="utf-8")]
    sources = doc_sources(rows)                     # raises if any doc carries two insurers
    assert sources[HEART_BEAT] == ("niva_bupa", "wording")


def _tags() -> dict[str, dict[str, set[str]]]:
    """file -> doc id -> insurers, over the committed files that tag clauses."""
    out: dict[str, dict[str, set[str]]] = {}
    sample = json.loads((ROOT / "tools" / "term_review" / "gold_sample.json").read_text("utf-8"))
    out["gold_sample"] = defaultdict(set)
    for it in sample["items"]:
        out["gold_sample"][doc_of(it["clause_id"])].add(it["insurer"])
    out["b6_gold"] = defaultdict(set)
    for g in json.loads((ROOT / "data" / "benchmarks" / "b6" / "gold.json").read_text("utf-8")):
        out["b6_gold"][g["doc"]].add(g["insurer"])
    out["c4"] = defaultdict(set)
    for it in json.loads((ROOT / "tools" / "handchecks" / "c4.json").read_text("utf-8"))["items"]:
        ins, _, cid = (s.strip() for s in it["src"].split("·"))
        out["c4"][doc_of(cid)].add(ins)
    page = (ROOT / "tools" / "term_review" / "index.html").read_text("utf-8")
    items = json.loads(re.search(r"const ITEMS = (\[.*?\]);?\s*\n", page, re.S).group(1))
    out["term_review_page"] = defaultdict(set)
    for it in items:
        ins, _, cid = (s.strip() for s in it["src"].split("·"))
        out["term_review_page"][doc_of(cid)].add(ins)
    return out


def test_committed_files_tag_each_document_with_one_insurer():
    bad = {f"{name}:{doc}": sorted(ins) for name, m in _tags().items()
           for doc, ins in m.items() if len(ins) != 1}
    assert not bad


def test_committed_files_tag_heart_beat_as_niva_bupa():
    for name, m in _tags().items():
        assert m[HEART_BEAT] == {"niva_bupa"}, name
