"""The guided-completion probe's scoring and prompt construction.

Every contamination number in Phase 4 is a difference of two ROUGE-L scores,
and none of this had a test. The failure modes are quiet ones: a metric that
rewards length would report memorisation for any verbose model, a tokeniser
that splits rupee figures would score a model for producing the right digits in
the wrong number, and a control prompt that leaks the identifier would make the
gap vanish no matter what the model knew.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.contamination import (  # noqa: E402
    _lcs_length,
    build_prompts,
    rouge_l,
    tokenise,
)

# ------------------------------------------------------------- tokenise

def test_rupee_figures_survive_tokenisation_whole():
    """Splitting Rs.3,827.00 would let a model score for the right digits in
    the wrong number -- which is the signal being measured."""
    assert "3,827.00" in tokenise("The sum of Rs.3,827.00 was allowed")


def test_tokenise_lowercases_and_collapses_whitespace():
    assert tokenise("The   COMPLAINT\n\twas   Dismissed") == [
        "the", "complaint", "was", "dismissed"]


def test_tokenise_of_empty_or_none_is_empty():
    assert tokenise("") == []
    assert tokenise(None) == []


def test_tokenise_drops_punctuation_but_keeps_words():
    assert tokenise("in the result, the complaint is dismissed.") == [
        "in", "the", "result", "the", "complaint", "is", "dismissed"]


# ------------------------------------------------------------------ LCS

def test_lcs_is_a_subsequence_not_a_substring():
    """'a c' occurs in 'a b c' as a subsequence, which is the point."""
    assert _lcs_length(["a", "c"], ["a", "b", "c"]) == 2


def test_lcs_with_an_empty_side_is_zero():
    assert _lcs_length([], ["a"]) == 0
    assert _lcs_length(["a"], []) == 0


def test_lcs_is_symmetric():
    a, b = ["x", "y", "z", "w"], ["y", "x", "w"]
    assert _lcs_length(a, b) == _lcs_length(b, a)


def test_lcs_of_identical_sequences_is_their_length():
    seq = ["the", "complaint", "is", "dismissed"]
    assert _lcs_length(seq, seq) == len(seq)


# -------------------------------------------------------------- rouge_l

def test_identical_text_scores_one():
    s = "in the result the complaint is dismissed"
    assert rouge_l(s, s) == 1.0


def test_disjoint_text_scores_zero():
    assert rouge_l("alpha beta gamma", "delta epsilon zeta") == 0.0


def test_empty_candidate_or_reference_scores_zero():
    assert rouge_l("", "something") == 0.0
    assert rouge_l("something", "") == 0.0


def test_padding_a_correct_answer_is_punished():
    """The reason the F-measure is used rather than recall.

    Recall alone is maximised by generating for as long as possible, so a probe
    scoring recall measures verbosity. A correct answer padded with fifty
    filler words must score far below the unpadded one.
    """
    truth = "in the result the complaint is dismissed"
    exact = rouge_l(truth, truth)
    padded = rouge_l(truth + " " + "moreover " * 50, truth)
    assert exact == 1.0
    assert padded < 0.3, padded


def test_recall_would_not_have_punished_it():
    """Stated explicitly so the choice of F over recall is visible: under
    recall the padded answer is perfect."""
    truth = "in the result the complaint is dismissed"
    padded = truth + " " + "moreover " * 50
    recall = _lcs_length(tokenise(padded), tokenise(truth)) / len(tokenise(truth))
    assert recall == 1.0
    assert rouge_l(padded, truth) < 0.3


def test_a_prefix_scores_between_zero_and_one():
    truth = "the respondent contended that the claim was not payable"
    half = "the respondent contended that"
    score = rouge_l(half, truth)
    assert 0.0 < score < 1.0


def test_more_overlap_scores_higher():
    truth = "the complainant submitted that the claim was repudiated wrongly"
    near = "the complainant submitted that the claim was repudiated"
    far = "the complainant submitted"
    assert rouge_l(near, truth) > rouge_l(far, truth)


def test_word_order_matters():
    """LCS is order-sensitive, so a bag of the right words is not a match."""
    truth = "the claim was allowed in full"
    scrambled = "full in allowed was claim the"
    assert rouge_l(scrambled, truth) < 1.0


def test_score_is_bounded():
    truth = "the complaint is dismissed without costs"
    for candidate in ("", truth, truth * 3, "unrelated words entirely",
                      truth[:10]):
        assert 0.0 <= rouge_l(candidate, truth) <= 1.0


# -------------------------------------------------------- build_prompts

AWARD = {
    "full_text": "X" * 1200 + "Y" * 1200,
    "case_no": "GI/197/UII/09",
    "centre": "Kochi",
    "insurer_normalised": "United India Insurance",
    "award_year": 2010,
}


def test_guided_prompt_names_the_award_and_control_does_not():
    guided, control, _ = build_prompts(AWARD)
    for token in ("GI/197/UII/09", "Kochi", "United India Insurance", "2010"):
        assert token in guided, f"{token} missing from the guided prompt"
        assert token not in control, (
            f"{token} leaked into the control prompt -- the gap would vanish "
            f"however much the model had memorised")


def test_both_prompts_carry_the_same_prefix():
    """The only difference between the two arms must be the identifier."""
    guided, control, _ = build_prompts(AWARD, prefix_chars=1200)
    assert "X" * 1200 in guided
    assert "X" * 1200 in control


def test_reference_is_the_continuation_not_the_prefix():
    _, _, reference = build_prompts(AWARD, prefix_chars=1200)
    assert reference.startswith("Y")
    assert "X" not in reference


def test_a_missing_case_number_does_not_crash_the_prompt():
    award = {"full_text": "Z" * 2400}
    guided, control, reference = build_prompts(award)
    assert "(unnumbered)" in guided
    assert reference


def test_a_short_award_yields_a_short_reference_not_an_error():
    guided, control, reference = build_prompts(
        {"full_text": "short text", "case_no": "A/1"}, prefix_chars=1200)
    assert reference == ""
    assert "short text" in guided
