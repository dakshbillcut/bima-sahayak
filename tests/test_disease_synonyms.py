"""The cited disease-synonym table (owner decision, 28 Nov 2026).

Every term must carry an ICD-10 (WHO 2019) citation that is checkable against
the extract of the WHO browser in ``data/reference/icd10_who2019_extract.json``;
every word the generators and the wording parser use must be in the table; and
the match must keep the literal keyword as a subset.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from bima.engine import disease_synonyms as ds
from bima.parsing.wording_spec import SPECIFIED_VOCAB, SUB_LIMIT_PROCEDURES
from bima.synth.bills import PROCEDURES
from bima.synth.cases import SPECIFIC_DISEASES, SUB_LIMITS

ROOT = Path(__file__).resolve().parents[1]
EXTRACT = json.loads((ROOT / "data" / "reference" / "icd10_who2019_extract.json")
                     .read_text(encoding="utf-8"))
CODES, BLOCKS = EXTRACT["codes"], EXTRACT["blocks"]
SPELLING = {"hemorrhoid": "haemorrhoid", "cesarean": "caesarean", "goiter": "goitre"}


def _norm(s: str) -> str:
    return " ".join(re.split(r"[\s\-]+", s.lower().replace("[", " ").replace("]", " "))).strip()


def _texts(code: str) -> list[str]:
    if code in CODES:
        return [CODES[code]["title"], *CODES[code]["inclusions"]]
    if code in BLOCKS:
        return [BLOCKS[code]["title"], *BLOCKS[code]["notes"]]
    raise AssertionError(f"{code} is not in the WHO extract")


def _within(code: str, parent: str) -> bool:
    """Is ``code`` (a category, subcategory or block) inside ``parent``?"""
    def span(c):
        lo, _, hi = c.partition("-")
        return lo, hi or lo
    lo, hi = span(code)
    plo, phi = span(parent)
    return plo[:3] <= lo[:3] and hi[:3] <= phi[:3] and (len(plo) == 3 or lo.startswith(plo))


def test_every_listed_word_is_in_the_table():
    words = set(SPECIFIC_DISEASES) | {n for n, _ in SUB_LIMITS} | set(SUB_LIMIT_PROCEDURES)
    words |= {w for _, ws in SPECIFIED_VOCAB for w in ws}
    missing = {w for w in words if w not in ds.WORD_GROUPS and w not in ds.KEYWORD_ONLY}
    assert not missing
    assert not set(ds.WORD_GROUPS) & set(ds.KEYWORD_ONLY)
    assert all(g in ds.GROUPS for gs in ds.WORD_GROUPS.values() for g in gs)


def test_group_codes_and_titles_are_verbatim_who():
    for gid, g in ds.GROUPS.items():
        assert g.codes, gid
        for code, title in g.codes:
            assert title == _texts(code)[0], (gid, code, title)


@pytest.mark.parametrize("gid", sorted(ds.GROUPS))
def test_every_term_is_cited_and_its_citation_checks(gid):
    g = ds.GROUPS[gid]
    for t in g.terms:
        assert t.evidence in _texts(t.code), (gid, t)
        assert any(_within(t.code, c) or _within(c, t.code) for c, _ in g.codes), (gid, t)
        term, ev = _norm(t.term), _norm(t.evidence)
        if t.kind in ("title", "inclusion", "note"):
            assert term in ev, (gid, t)
        elif t.kind == "derived":
            assert set(term.split()) <= set(re.findall(r"[a-z]+", ev)), (gid, t)
        elif t.kind == "spelling":
            british = SPELLING[t.term]
            assert british in ev, (gid, t)
        else:
            raise AssertionError(f"unknown kind {t.kind}")


def test_the_extract_records_every_fetch():
    urls = [f["url"] for f in EXTRACT["fetched"]]
    assert all(u.startswith("https://icd.who.int/") for u in urls)
    assert all(f["status"] in (200, 404) for f in EXTRACT["fetched"])
    assert len(urls) == len(set(urls))


# ------------------------------------------------------------------ matching

@pytest.mark.parametrize("word,diagnosis,literal", [
    ("calculus", "Cholelithiasis", False),
    ("calculus", "Renal calculus", True),
    ("calculus", "Choledocholithiasis with cholangitis", False),
    ("calculus", "Kidney stones, left", False),
    ("gallstone", "Cholelithiasis", False),
    ("gall bladder", "Acute cholecystitis", False),
    ("haemorrhoids", "Piles, grade II", False),
    ("haemorrhoids", "Hemorrhoids", False),
    ("fibroid", "Intramural leiomyoma of uterus", False),
    ("osteoarthritis", "Primary gonarthrosis, bilateral", False),
    ("knee", "Gonarthrosis", False),
    ("hernia", "Bubonocele", False),
    ("thyroid", "Multinodular goitre", False),
    ("caesarean", "Repeat cesarean section", False),
])
def test_diagnoses_in_the_group_match(word, diagnosis, literal):
    m = ds.condition_match(word, diagnosis, "waiting_period")
    assert m is not None and m.literal is literal
    if not literal:
        assert m.citation and "ICD-10 WHO 2019" in m.citation


@pytest.mark.parametrize("word,diagnosis", [
    ("calculus", "Cholelithiasisx"),               # word boundary
    ("calculus", "Acute appendicitis"),
    ("coronary", "Myocardial infarction"),          # left out: I21 is not titled coronary
    ("hernia", "Vaginal enterocele"),               # left out: N81.5
    ("varicose", "Oesophageal varices"),            # left out: I85
    ("fibroid", "Leiomyoma of stomach"),            # D25 is the uterus only
    ("glaucoma", None),
    ("", "Cataract"),
])
def test_diagnoses_outside_the_group_do_not(word, diagnosis):
    assert ds.condition_match(word, diagnosis, "sub_limit") is None


def test_the_literal_keyword_is_a_subset():
    """Everything the pre-28-Nov substring test matched still matches."""
    words = list(ds.WORD_GROUPS) + list(ds.KEYWORD_ONLY)
    diagnoses = [d for *_, d in PROCEDURES] + ["Grade III haemorrhoids", "Osteoarthritis knee",
                                               "Maternity - caesarean delivery"]
    for w in words:
        for d in diagnoses:
            if w.lower() in d.lower():
                assert ds.condition_match(w, d, "waiting_period").literal


def test_on_the_generator_diagnoses_only_cholelithiasis_is_new():
    """The generators' 15 diagnoses against their own listed words: the
    medical reading adds exactly one pairing, gallstones under 'calculus'."""
    words = set(SPECIFIC_DISEASES) | {n for n, _ in SUB_LIMITS}
    diagnoses = {d for *_, d in PROCEDURES}
    new = {(w, d) for w in words for d in diagnoses
           if (m := ds.condition_match(w, d, "sub_limit")) is not None and not m.literal}
    assert new == {("calculus", "Cholelithiasis")}


def test_the_context_switch_reproduces_the_keyword_engine():
    with ds.matching(waiting_period=False, sub_limit=False):
        assert ds.condition_match("calculus", "Cholelithiasis", "waiting_period") is None
        assert ds.condition_match("calculus", "Renal calculus", "sub_limit").literal
    with ds.matching(waiting_period=True, sub_limit=False):
        assert ds.condition_match("calculus", "Cholelithiasis", "waiting_period")
        assert ds.condition_match("calculus", "Cholelithiasis", "sub_limit") is None
    assert ds.condition_match("calculus", "Cholelithiasis", "sub_limit")   # default restored
    with pytest.raises(ValueError):
        ds.medical("room_rent")


def test_sheet_note_names_codes_and_terms():
    note = ds.sheet_note("calculus")
    assert note.startswith("calculus: ICD-10 K80 Cholelithiasis; N20 Calculus of kidney")
    assert "cholelithiasis" in note and "nephrolithiasis" in note
    assert ds.sheet_note("hysterectomy") is None


def test_the_published_table_file_is_the_module_table():
    """``data/reference/disease_synonyms_table.json`` is the table as data, for
    checkers that must not import the engine (the A4 reference calculator)."""
    path = ROOT / "data" / "reference" / "disease_synonyms_table.json"
    assert json.loads(path.read_text(encoding="utf-8")) == ds.table_data()
