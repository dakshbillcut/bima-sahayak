"""B6 pre-label prompt and parser."""
from __future__ import annotations

from bima.models.term_prelabel import FLAGS, build_prompt, parse_labels

CLAUSE = ("Note: Expenses relating to Associated Expenses will be considered in proportion "
          "to the eligible room rent/room category.")


def test_prompt_carries_the_guideline_and_the_clause():
    p = build_prompt(CLAUSE)
    for f in FLAGS:
        assert f in p
    assert CLAUSE in p


def test_parses_flags_and_keeps_only_verbatim_spans():
    raw = ('```json\n{"flags": ["ambiguous", "hidden_limitation"], "spans": '
           '{"ambiguous": "in proportion to the eligible room rent/room category", '
           '"hidden_limitation": "a cap of Rs 5000"}, "not_a_clause": false}\n```')
    out = parse_labels(raw, CLAUSE)
    assert out.ok
    assert out.flags == ["ambiguous", "hidden_limitation"]
    assert out.spans == {"ambiguous": "in proportion to the eligible room rent/room category"}
    assert out.span_misses == ["hidden_limitation"]


def test_clear_is_no_flags_and_unknown_flags_are_dropped():
    out = parse_labels('{"flags": ["clear", "sneaky"], "spans": {}, "not_a_clause": false}',
                       CLAUSE)
    assert out.ok and out.flags == [] and out.unknown == ["clear", "sneaky"]


def test_not_a_clause_and_garbage():
    assert parse_labels('{"flags": [], "spans": {}, "not_a_clause": true}', CLAUSE).not_a_clause
    bad = parse_labels("I think it is ambiguous", CLAUSE)
    assert not bad.ok and bad.flags == []
