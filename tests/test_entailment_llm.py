"""A3's LLM arm: label parsing and the things that quietly inflate a score.

Two failure modes get pinned here, both of which have already happened once
elsewhere in this project:

  - a three-class task collapsing to two, because "NOT ENTAILED" contains
    "ENTAILED" and a substring search reads a model's clearest negative as its
    opposite;
  - an arm improving its F1 by not answering, which is how A1's empty-output
    arm came out at the top of the MAE column.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.models.entailment_llm import (  # noqa: E402
    LABELS,
    build_shots,
    parse_label,
)

# --------------------------------------------------------------- label parsing


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("ENTAILED", "ENTAILED"),
        ("CONTRADICTED", "CONTRADICTED"),
        ("NOT_MENTIONED", "NOT_MENTIONED"),
        ("NOT MENTIONED", "NOT_MENTIONED"),          # written with a space
        ("not_mentioned", "NOT_MENTIONED"),          # lower case
        ("The answer is NOT_MENTIONED.", "NOT_MENTIONED"),
        ("Answer: CONTRADICTED", "CONTRADICTED"),
    ],
)
def test_the_three_labels_are_read_however_they_are_written(reply, expected):
    assert parse_label(reply) == expected


@pytest.mark.parametrize("reply", ["NOT ENTAILED", "NOT_ENTAILED", "NOT CONTRADICTED"])
def test_a_negated_label_is_no_answer_rather_than_its_opposite(reply):
    """The bug a substring search would introduce, and it is the worst kind.

    "NOT ENTAILED" contains "ENTAILED". A bare search reads the model's
    clearest statement that the ground does *not* hold as a statement that it
    does — an inverted label, on exactly the examples the model was most sure
    about. It is also not one of the three labels the prompt asks for, so the
    honest reading is no answer at all.
    """
    assert parse_label(reply) is None


@pytest.mark.parametrize("reply", ["UNENTAILED", "CONTRADICTEDLY", "MENTIONED"])
def test_a_label_inside_a_longer_word_is_not_a_label(reply):
    assert parse_label(reply) is None


def test_the_last_label_wins_because_models_restate_the_options():
    """A model that reasons aloud lists the choices before choosing one."""
    reply = ("The options are ENTAILED, CONTRADICTED and NOT_MENTIONED. "
             "The award does not discuss this ground, so: NOT_MENTIONED")
    assert parse_label(reply) == "NOT_MENTIONED"


def test_an_empty_or_useless_reply_is_none_not_a_guess():
    for reply in ("", "   ", "I am not sure.", None):
        assert parse_label(reply) is None


# ------------------------------------------------------------------- the shots


def _rows(counts: dict[str, int]) -> list[dict]:
    return [{"label": label, "premise": f"{label} premise {i}",
             "hypothesis": f"{label} hypothesis {i}"}
            for label, n in counts.items() for i in range(n)]


def test_the_few_shot_block_is_balanced_across_the_three_labels():
    """The test split is 56/99/198. Sampling train at random hands the model
    that prior along with the format, and a prompt that encodes the answer
    distribution measures the prior rather than the reasoning."""
    shots = build_shots(_rows({"ENTAILED": 40, "CONTRADICTED": 40,
                               "NOT_MENTIONED": 40}), 6)
    for label in LABELS:
        assert shots.count(f"Answer: {label}") == 2


def test_no_shots_means_no_block_at_all():
    assert build_shots(_rows({"ENTAILED": 5}), 0) == ""


def test_a_scarce_label_does_not_stall_the_whole_block():
    """Balance is the aim, not a precondition. If one class runs out the block
    still fills from the others rather than coming back short or looping."""
    shots = build_shots(_rows({"ENTAILED": 1, "CONTRADICTED": 9,
                               "NOT_MENTIONED": 9}), 9)
    assert shots.count("Answer:") == 9
    assert shots.count("Answer: ENTAILED") == 1


def test_shots_come_from_the_rows_handed_in_and_nowhere_else():
    """The runner passes the train split. If this ever reads dev or test the
    comparison with the fine-tuned encoders is void."""
    rows = _rows({"ENTAILED": 3, "CONTRADICTED": 3, "NOT_MENTIONED": 3})
    shots = build_shots(rows, 3)
    for row in rows:
        if row["hypothesis"] in shots:
            break
    else:
        pytest.fail("no supplied row appeared in the block")
