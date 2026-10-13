"""The entailment builder must emit each example exactly once.

Two independent defects made it emit duplicates, and neither raised anything.

**Bug 18** -- ``build()`` iterated award *rows*. 2,622 of the 5,930 life rows
are exact duplicates of another row (same id, same text: the bundle printed the
award twice), so every hypothesis was generated twice. A test set reported as
738 examples held 294 distinct ones, and the repeats carried double weight in
macro-F1.

**Bug 19** -- the negative sampler walked the unpleaded grounds with a stride of
7 modulo their count. When exactly seven remain, stride 7 is stride 0: both
"negatives" are the same ground with the same example id. Restricting the life
sampler to eight grounds made this fire on every award pleading exactly one.

Health showed neither: it has no duplicate rows, and its sampleable set is large
enough that the stride rarely collides. A defect that only appears on the second
corpus you build is the kind these tests exist to hold down.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import bima.eval.entailment as ent  # noqa: E402
from bima.eval.entailment import build, examples_for_award  # noqa: E402


def _award(award_id: str, text: str, doc: str = "d1", line: str = "life") -> dict:
    return {"award_id": award_id, "source_doc": doc, "line": line,
            "full_text": text, "outcome": "dismissed",
            "insurer_normalised": "X", "centre": "Y", "award_year": 2015}


#: A premise that classifies to exactly one ground, so seven of the eight life
#: grounds remain unpleaded and the stride-7 collision is live.
ONE_GROUND = (
    "The complainant submitted that the claim was repudiated. The respondent "
    "contended that there was non-disclosure of material facts in the proposal "
    "form, the life assured having suppressed a pre-proposal ailment. " * 12
)


# ------------------------------------------------------------------ bug 18

def test_a_duplicated_award_row_yields_one_example_set():
    a = _award("dup1", ONE_GROUND)
    once = build([a], lines=("life",))
    twice = build([a, dict(a)], lines=("life",))
    assert len(once) == len(twice), (
        "the same award listed twice produced two example sets")
    assert [e.example_id for e in once] == [e.example_id for e in twice]


def test_build_emits_distinct_example_ids():
    awards = [_award(f"a{i}", ONE_GROUND) for i in range(12)]
    awards += [dict(a) for a in awards[:6]]          # duplicate rows
    examples = build(awards, lines=("life",))
    ids = [e.example_id for e in examples]
    assert len(ids) == len(set(ids)), "duplicate example ids reached the dataset"


def test_duplicate_rows_do_not_inflate_the_award_count():
    a, b = _award("x", ONE_GROUND), _award("y", ONE_GROUND)
    examples = build([a, b, dict(a), dict(b), dict(a)], lines=("life",))
    assert len({e.award_id for e in examples}) == 2


# ------------------------------------------------------------------ bug 19

def test_negatives_are_distinct_grounds():
    """The exact shape that collided: eight sampleable, one pleaded."""
    original = list(ent.SAMPLEABLE)
    try:
        ent.SAMPLEABLE = original[:8]
        out = examples_for_award(_award("s7", ONE_GROUND), negatives_per_award=2)
        negatives = [e for e in out if e.label == "NOT_MENTIONED"]
        assert len(negatives) == 2, f"expected 2 negatives, got {len(negatives)}"
        assert negatives[0].ground != negatives[1].ground, (
            "both negatives are the same ground -- stride 7 modulo 7")
        assert negatives[0].example_id != negatives[1].example_id
    finally:
        ent.SAMPLEABLE = original


def test_no_award_emits_a_duplicate_example_id_at_any_sampleable_size():
    """The collision is a property of the list length, so sweep it."""
    original = list(ent.SAMPLEABLE)
    try:
        for size in range(2, len(original) + 1):
            ent.SAMPLEABLE = original[:size]
            for n_neg in (1, 2, 3):
                out = examples_for_award(_award(f"k{size}_{n_neg}", ONE_GROUND),
                                         negatives_per_award=n_neg)
                ids = [e.example_id for e in out]
                assert len(ids) == len(set(ids)), (
                    f"duplicate example id at sampleable={size}, "
                    f"negatives={n_neg}: {[e.ground for e in out]}")
    finally:
        ent.SAMPLEABLE = original


def test_negative_selection_is_deterministic():
    """Reproducibility is the reason the sampler is seeded off the award id."""
    a = _award("det", ONE_GROUND)
    first = [e.ground for e in examples_for_award(a, negatives_per_award=2)]
    second = [e.ground for e in examples_for_award(a, negatives_per_award=2)]
    assert first == second


def test_different_awards_get_different_negatives():
    """A sampler that always picks the same ground is not sampling."""
    grounds = set()
    for i in range(24):
        out = examples_for_award(_award(f"v{i}", ONE_GROUND),
                                 negatives_per_award=1)
        grounds |= {e.ground for e in out if e.label == "NOT_MENTIONED"}
    assert len(grounds) > 1, "every award drew the same negative ground"


def test_asking_for_more_negatives_than_exist_is_not_an_error():
    original = list(ent.SAMPLEABLE)
    try:
        ent.SAMPLEABLE = original[:3]
        out = examples_for_award(_award("few", ONE_GROUND), negatives_per_award=99)
        ids = [e.example_id for e in out]
        assert len(ids) == len(set(ids))
    finally:
        ent.SAMPLEABLE = original


# ------------------------------------------------------------- the built set

def test_the_built_life_splits_contain_no_repeats():
    """The recovery, pinned against the files on disk."""
    import json
    d = ROOT / "data" / "processed" / "a3_life_entailment"
    if not (d / "test.jsonl").exists():
        import pytest
        pytest.skip("life entailment set not built in this checkout")
    for split in ("train", "dev", "test"):
        rows = [json.loads(line)
                for line in (d / f"{split}.jsonl").open(encoding="utf-8")]
        ids = [r["example_id"] for r in rows]
        assert len(ids) == len(set(ids)), (
            f"{split} holds {len(ids) - len(set(ids))} repeated example ids")
