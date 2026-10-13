"""Tests for the ombudsman award parser.

Two things are being protected here. The obvious one is label correctness:
the outcome is the supervision signal for B2 and a large part of A3, so a
systematically inverted label would quietly corrupt those results.

The less obvious one is runtime. The noise-stripping regex was originally one
alternation under a ``+`` whose branches overlapped on whitespace, which
backtracks catastrophically and hung the parse on real input rather than
failing. A timing assertion catches that class of bug, which is otherwise
invisible until a full corpus build stops making progress.
"""
from __future__ import annotations

import time
from datetime import date

import pytest

from bima.parsing.award_parser import (
    DATED_AT,
    INLINE_VS,
    RULES2017_CASE,
    _find_award_starts,
    _parse_date,
    classify_grounds,
    classify_outcome,
    extract_amounts,
    normalise_insurer,
    strip_trailing_noise,
)
from bima.schemas.award import AwardOutcome, DenialGround

# ------------------------------------------------------------ noise stripping


@pytest.mark.parametrize(
    "raw,expected_end",
    [
        ("Repudiation set aside. ***************** AHMEDABAD OMBUDSMAN CENTRE",
         "Repudiation set aside."),
        ("In the result complaint fails to succeed. -----o------ KOLKATA OMBUDSMAN CENTRE",
         "In the result complaint fails to succeed."),
        ("The grievances thus resolved. AHMEDABAD OMBUDSMAN CENTRE",
         "The grievances thus resolved."),
        ("Claim is payable. ====== OFFICE OF THE INSURANCE OMBUDSMAN, KOCHI",
         "Claim is payable."),
        ("Repudiation upheld. Award dated 22-10-2008",
         "Repudiation upheld."),
    ],
)
def test_trailing_noise_is_stripped(raw, expected_end):
    assert strip_trailing_noise(raw) == expected_end


def test_stripping_leaves_clean_text_untouched():
    text = "The respondent was directed to settle the full claim."
    assert strip_trailing_noise(text) == text


def test_noise_stripping_is_not_catastrophic():
    """A pathological tail must not blow up.

    Whitespace, asterisks and near-miss header words are exactly the input
    that made the original single-alternation pattern backtrack forever.
    """
    hostile = "Some award text. " + " * " * 400 + "OMBUDSMAN CENT"
    start = time.perf_counter()
    strip_trailing_noise(hostile)
    assert time.perf_counter() - start < 1.0


# -------------------------------------------------------------------- outcome


@pytest.mark.parametrize(
    "text,expected",
    [
        ("... and therefore the Repudiation was set aside and Respondent was "
         "directed to settle the claim.", AwardOutcome.ALLOWED),
        ("In the result, the complaint succeeds.", AwardOutcome.ALLOWED),
        ("Accordingly an Award is passed with a direction to the insurance "
         "company to make the payment of admissible amount.", AwardOutcome.ALLOWED),
        ("In the result complaint fails to succeed.", AwardOutcome.DISMISSED),
        ("Therefore Respondent's decision is justified without any relief to "
         "the complainant.", AwardOutcome.DISMISSED),
        ("So the action of the O.P. in repudiating claim cannot be faulted with.",
         AwardOutcome.DISMISSED),
        ("Repudiation upheld.", AwardOutcome.DISMISSED),
        ("As a result of mediation by this forum, both the parties mutually "
         "agreed for payment of the claim for Rs 18790/-. The grievances thus "
         "resolved.", AwardOutcome.SETTLED),
        ("The complaint is partly allowed.", AwardOutcome.PARTIALLY_ALLOWED),
        ("The complaint is withdrawn by the complainant.", AwardOutcome.WITHDRAWN),
        ("The weather was pleasant that day.", AwardOutcome.UNKNOWN),
    ],
)
def test_outcome_classification(text, expected):
    outcome, _ = classify_outcome(text)
    assert outcome is expected


def test_specific_outcome_wins_over_general_at_the_same_position():
    """'partly allowed' also matches the broader 'allowed' rule.

    Both end at the same character, so the tie must break towards the more
    specific rule or every partial award is mislabelled as fully allowed.
    """
    outcome, _ = classify_outcome("In the result the complaint is partly allowed.")
    assert outcome is AwardOutcome.PARTIALLY_ALLOWED


def test_holding_beats_an_earlier_recital_of_the_insurers_position():
    """Awards quote the insurer before overturning it.

    Reading the first match labels this award DISMISSED, which is backwards.
    """
    text = (
        "The respondent contended that the repudiation is justified and the "
        "claim is not payable. I have considered the submissions. After due "
        "consideration I hold that the repudiation is not justified and the "
        "insurer is directed to pay the claim."
    )
    outcome, evidence = classify_outcome(text)
    assert outcome is AwardOutcome.ALLOWED
    assert evidence and "directed to pay" in evidence


def test_outcome_survives_the_trailing_centre_header():
    text = ("Repudiation set aside. **************** AHMEDABAD OMBUDSMAN CENTRE")
    assert classify_outcome(text)[0] is AwardOutcome.ALLOWED


# ------------------------------------------- the structured AWARD/ORDER field


@pytest.mark.parametrize(
    "verdict,expected",
    [
        ("DISMISSED", AwardOutcome.DISMISSED),
        ("dismissed.", AwardOutcome.DISMISSED),
        ("ALLOWED", AwardOutcome.ALLOWED),
        ("Partly Allowed", AwardOutcome.PARTIALLY_ALLOWED),
        ("RECOMMENDATION ORDER", AwardOutcome.SETTLED),
    ],
)
def test_structured_award_order_field_is_read(verdict, expected):
    """Later awards print the holding as a field, not as prose.

    This is the ombudsman's own one-word summary and is worth more than any
    sentence in the narrative. It resolved a large share of the life awards
    the prose rules could not.
    """
    text = f"...narrative text of the award...\nAWARD/ORDER : {verdict}\n"
    outcome, evidence = classify_outcome(text)
    assert outcome is expected
    assert evidence and "AWARD/ORDER" in evidence


def test_structured_field_beats_contrary_prose():
    """The narrative recites the insurer's case; the field states the holding."""
    text = (
        "The respondent submitted that the repudiation is justified and the "
        "complaint should be dismissed. AWARD/ORDER : ALLOWED"
    )
    assert classify_outcome(text)[0] is AwardOutcome.ALLOWED


@pytest.mark.parametrize(
    "text,expected",
    [
        ("The complaint is, therefore, dismissed.", AwardOutcome.DISMISSED),
        ("So, the complaint stands dismissed.", AwardOutcome.DISMISSED),
        ("Hence, the complaint stands dismissed.", AwardOutcome.DISMISSED),
        ("The complaint is, therefore, not allowed.", AwardOutcome.DISMISSED),
        ("The complainant did not get any relief.", AwardOutcome.DISMISSED),
        ("As such, the decision of the respondent to repudiate the claim was upheld.",
         AwardOutcome.DISMISSED),
        ("The decision of the respondent to repudiate the claim was set aside.",
         AwardOutcome.ALLOWED),
    ],
)
def test_life_award_phrasings(text, expected):
    """Life death-claim and mis-selling awards phrase the holding differently
    from the mediclaim digests the ruleset was first tuned on."""
    assert classify_outcome(text)[0] is expected


def test_closing_boilerplate_does_not_bury_the_holding():
    """"Copies of the award to both the parties" follows the holding and, on a
    long award, pushes it out of the tail window entirely."""
    text = (
        "The complaint is therefore dismissed. "
        "The award shall be implemented within 30 days of receipt of the same. "
        "The compliance of the same shall be intimated to my office for "
        "information and record. Copies of the award to both the parties."
    )
    assert classify_outcome(text)[0] is AwardOutcome.DISMISSED


# --------------------------------------------------------------------- fields


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("04.10.2004", date(2004, 10, 4)),
        ("11.7.2011", date(2011, 7, 11)),
        ("10th Day of Oct., 2011", date(2011, 10, 10)),
        ("7th May 2012", date(2012, 5, 7)),
        ("22-10-2008", date(2008, 10, 22)),
    ],
)
def test_award_date_parsing_across_eras(raw, expected):
    assert _parse_date(raw) == expected


def test_two_digit_years_land_in_this_century():
    """strptime defaults 04 to 1904; these awards are all 2000s."""
    parsed = _parse_date("04.10.04")
    assert parsed is not None and parsed.year == 2004


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("The New India Assurance Co. Ltd.", "New India Assurance"),
        ("United India Ins. Co. Ltd.", "United India Insurance"),
        ("Cholamandam MS General Ins. Company Ltd.", "Cholamandalam MS"),
        ("Star Health and Allied Insurance", "Star Health"),
        ("Some Unlisted Insurer Pvt Ltd", None),
        (None, None),
    ],
)
def test_insurer_normalisation(raw, expected):
    assert normalise_insurer(raw) == expected


def test_denial_grounds_are_multi_label():
    text = (
        "The claim was repudiated on the ground of pre-existing disease and "
        "also for delay in submission of claim beyond 30 days from the date "
        "of completion of the treatment."
    )
    grounds = set(classify_grounds(text))
    assert DenialGround.PRE_EXISTING_DISEASE in grounds
    assert DenialGround.LATE_SUBMISSION in grounds


def test_amount_extraction_assigns_roles():
    text = (
        "The complainant incurred an expenditure of Rs.32,280.67 for the "
        "treatment. The sum insured was Rs. 100000/-. The respondent is "
        "directed to pay Rs 18,790/- to the complainant."
    )
    amounts = extract_amounts(text)
    roles = {a.role for a in amounts}
    assert "billed" in roles
    assert "awarded" in roles
    values = {a.amount for a in amounts}
    assert any(str(v) == "32280.67" for v in values)


# -------------------------------------------------------------------- splitter


def test_splitter_needs_a_party_block_not_just_a_case_number():
    """Contents pages and cross-references carry case numbers too.

    Without the party-block requirement the splitter fragments every bundle
    at its index page.
    """
    contents_only = (
        "INDEX\nCase No. 11-002-0001 .......... 4\n"
        "Case No. 11-002-0002 .......... 9\n"
    )
    assert _find_award_starts(contents_only) == []

    real = (
        "Ahmedabad Ombudsman Centre\n"
        "Case No. 11.002.0001\n"
        "Mr. Ashok B. Shah\n"
        "Vs\n"
        "The New India Assurance Company Ltd.\n"
        "Award Dated 04.10.2004\n"
        "The complainant was hospitalised. Repudiation upheld.\n"
    )
    starts = _find_award_starts(real)
    assert len(starts) == 1
    assert starts[0].case_no == "11.002.0001"


def test_splitter_finds_each_award_in_a_multi_award_block():
    def award(case_no: str, name: str) -> str:
        return (
            f"Ahmedabad Ombudsman Centre\nCase No. {case_no}\n{name}\nVs\n"
            "The New India Assurance Company Ltd.\nAward Dated 04.10.2004\n"
            + ("Narrative text explaining the dispute at some length. " * 12)
            + "\nRepudiation upheld.\n"
        )

    text = award("11.002.0001", "Mr A") + award("11.002.0002", "Mr B") + award("11.002.0003", "Ms C")
    starts = _find_award_starts(text)
    assert [s.case_no for s in starts] == ["11.002.0001", "11.002.0002", "11.002.0003"]

# ------------------------------------------------ the measured pattern additions
#
# Eight patterns were added after measuring each against the 6,377 awards that
# already carried a label: a pattern that fires on an award labelled something
# else is a relabelling, not a gain. Three tempting candidates were dropped on
# that test. Coverage went 64.9% -> 67.8%, +290 awards, with no award losing a
# label it already had.


@pytest.mark.parametrize(
    "tail",
    [
        # The largest single gap: no party between "directed" and "to pay".
        "He set aside repudiation decision of the insurance company and "
        "directed to pay Rs. 3827.00 to the complainant within one month.",
        "Thus, Respondent's decision is set aside and directed to pay the "
        "admissible amount.",
        "After deduction of policy excess the complainant is entitled to get "
        "Rs. 3827.00 only.",
        "Hence ordered that the admissible amount of claim should be paid by "
        "the insurer to the complainant.",
        "The Forum directed to settle the claim.",
    ],
)
def test_allowed_phrasings_the_ruleset_used_to_miss(tail):
    assert classify_outcome(tail)[0] is AwardOutcome.ALLOWED


@pytest.mark.parametrize(
    "tail",
    [
        "As such, the decision of the respondent to repudiate the claim was upheld.",
        "Hence the decision of the respondent to reject the claim cannot be "
        "interfered with and the complaint stands closed.",
        "As such, the complaint failed to succeed.",
    ],
)
def test_dismissed_phrasings_the_ruleset_used_to_miss(tail):
    assert classify_outcome(tail)[0] is AwardOutcome.DISMISSED


def test_a_partial_award_is_not_upgraded_by_a_later_direction_to_pay():
    """The regression the broader "directed to pay" rule would have caused.

    Nine awards reading "complaint partially succeeds and directed to pay
    Rs.7,250/-" were relabelled as fully allowed the moment that pattern went
    in, because the generic phrase sits later in the sentence and the
    classifier ranks on position. Partial is a refinement of allowed, so within
    the same operative passage it wins.
    """
    tail = ("In the result complaint partially succeeds and directed to pay a "
            "sum of Rs.7,250/- to the complainant.")
    assert classify_outcome(tail)[0] is AwardOutcome.PARTIALLY_ALLOWED


def test_partial_dominance_also_holds_across_a_sentence_boundary():
    tail = ("The complaint is allowed in part. The 'AWARD' is passed for "
            "Rs.20,000/- in favour of the Complainant. The O.P. is directed "
            "to pay the amount under the AWARD within 15 days.")
    assert classify_outcome(tail)[0] is AwardOutcome.PARTIALLY_ALLOWED


def test_an_ex_gratia_on_top_of_a_full_award_stays_fully_allowed():
    """Why the dominance rule reads only the unambiguous phrasings.

    "ex gratia" is in the partial-award rule, and rightly: an ex-gratia payment
    in place of a claim is partial relief. But it also appears where the
    ombudsman allows the claim in full and adds a goodwill sum on top, and
    letting it dominate relabelled 28 such awards.
    """
    tail = ("Accordingly it will be befitting if an ex-gratia amount of "
            "Rs.15,000/- over and above the amount allowed is paid. The "
            "insurer is directed to pay the same within 15 days.")
    assert classify_outcome(tail)[0] is AwardOutcome.ALLOWED


def test_a_distant_partial_recital_does_not_reach_the_holding():
    """The dominance window is bounded for this case.

    An award may recite an earlier partial settlement at length and then allow
    the present complaint in full. An unbounded preference would read the
    recital as the holding, which is the same mistake the position-ranking was
    introduced to avoid in the first place.
    """
    tail = ("The complainant states that his earlier claim was partly allowed "
            "by the insurer. " + "The forum examined the records in detail. " * 12
            + "The insurer is directed to pay the full claim amount.")
    assert classify_outcome(tail)[0] is AwardOutcome.ALLOWED

# ------------------------------- the Insurance Ombudsman Rules 2017 layout
#
# Every month-wise release from 2018 onward uses a different layout from the
# bound books: a PROCEEDINGS BEFORE banner, the party block *before* the
# complaint number rather than after it, an inline "V/S" instead of one on its
# own line, and a "Dated at <centre> on <date>" sign-off instead of "Award
# dated". The original splitter required a Vs line within 700 characters
# *after* a case number, so in this layout it found nothing at all.
#
# The symptom was silent and the number was plausible: 238 PDFs totalling 5 GB
# parsed to exactly one award, while the corpus went on reporting 9,832.

RULES2017_AWARD = """PROCEEDINGS BEFORE - THE INSURANCE OMBUDSMAN, STATE OF M.P. & C.G.
(UNDER RULE NO: 16(1)/17 OF THE INSURANCE OMBUDSMAN RULE 2017)
OMBUDSMAN - JUSTICE (RETD.) ANIL KUMAR SRIVASTAVA
Mr. Chandra Shekhar Sharma............................. Complainant
V/S
Bharti Axa Life Insurance Co.Ltd.....................Respondent
COMPLAINT NO:  BHP-L-008-1920-0087     ORDER NO: IO/BHP/A/LI/ 0120/2019-2020

Mr. Chandra Shekhar Sharma (Complainant) has filed a complaint against Bharti
Axa Life Insurance Co. Ltd. (Respondent) alleging mis-selling of the policy.
Brief facts of the case are that the complainant was persuaded to buy a policy
on the representation that it was a single premium plan.

OBSERVATIONS AND CONCLUSIONS
The Forum finds that the policy document was delivered and the free-look
period was not used. The complaint is therefore dismissed.

Dated at Bhopal on 30th July, 2019
(ANIL KUMAR SRIVASTAVA)
INSURANCE OMBUDSMAN
"""

INLINE_PARTY_AWARD = """PROCEEDINGS BEFORE THE INSURANCE OMBUDSMAN, STATE OF KARNATAKA
(UNDER RULE NO: 16/17 of THE INSURANCE OMBUDSMAN RULES, 2017)
OMBUDSMAN -NEERJA SHAH
In the Matter of Mr. DEVARAJ S V/S CANARA HSBC OBC LIFE INSURANCE COMPANY LIMITED
Complaint No: BNG--L--020--1920--0053

The complainant states that the policy was mis-sold and that he was told it
was a single premium plan. The insurer is directed to refund the premium.

Dated at Bengaluru on 01st day of July 2019
(NEERJA SHAH)
INSURANCE OMBUDSMAN
"""


def _book_award(case_no: str, name: str) -> str:
    """One award in the bound-book layout, for the coexistence tests."""
    return (
        f"Ahmedabad Ombudsman Centre\nCase No. {case_no}\n{name}\nVs\n"
        "The New India Assurance Company Ltd.\nAward Dated 04.10.2004\n"
        + ("Narrative text explaining the dispute at some length. " * 12)
        + "\nRepudiation upheld.\n"
    )


def test_a_2017_rules_award_is_recognised_at_all():
    """The whole layout was invisible: one award from 238 files."""
    starts = _find_award_starts(RULES2017_AWARD)
    assert len(starts) == 1
    assert starts[0].case_no.startswith("BHP-L-008")


def test_the_banner_starts_an_award_even_without_a_standalone_vs_line():
    """Only 34 of 172 awards in one real file had "V/S" on its own line."""
    starts = _find_award_starts(INLINE_PARTY_AWARD)
    assert len(starts) == 1


def test_several_2017_rules_awards_in_one_bundle_are_split_apart():
    """A month-wise release holds hundreds of awards in a single PDF."""
    bundle = "\n\n".join(
        [RULES2017_AWARD, INLINE_PARTY_AWARD, RULES2017_AWARD])
    starts = _find_award_starts(bundle)
    assert len(starts) == 3, f"expected 3 awards, found {len(starts)}"


def test_the_dated_at_sign_off_is_read_as_the_award_date():
    for text in (RULES2017_AWARD, INLINE_PARTY_AWARD):
        match = DATED_AT.search(text)
        assert match is not None, "no 'Dated at ... on ...' found"
        parsed = _parse_date(match.group("d"))
        assert parsed is not None and parsed.year == 2019


def test_the_day_of_form_of_the_date_is_read():
    """"on 01st day of July 2019" is the commonest variant, and the first
    version of the pattern missed every one of them."""
    match = DATED_AT.search("Dated at Bengaluru on 01st day of July 2019")
    assert match is not None
    assert _parse_date(match.group("d")).month == 7


def test_double_dashed_complaint_numbers_are_read():
    """BNG--L--020--1920--0053 is as common as the single-dashed form."""
    match = RULES2017_CASE.search("Complaint No: BNG--L--020--1920--0053")
    assert match is not None
    assert match.group("case").startswith("BNG--L")


def test_a_ref_no_is_accepted_as_a_complaint_number():
    assert RULES2017_CASE.search("Ref No: CHN-L-036-2122-0412") is not None


def test_inline_parties_are_extracted_around_the_vs():
    match = INLINE_VS.search(INLINE_PARTY_AWARD)
    assert match is not None
    before = INLINE_PARTY_AWARD[: match.start()].splitlines()[-1]
    after = INLINE_PARTY_AWARD[match.end():].splitlines()[0]
    assert "DEVARAJ" in before
    assert "CANARA HSBC" in after


def test_the_bound_book_layout_still_parses_after_the_addition():
    """Both layouts share one splitter, so the new anchors must not disturb
    the old ones. That regression would be invisible: the books would simply
    yield fewer awards, and the total would still look plausible."""
    text = _book_award("11.002.0001", "Mr A") + _book_award("11.002.0002", "Mr B")
    starts = _find_award_starts(text)
    assert [s.case_no for s in starts] == ["11.002.0001", "11.002.0002"]


def test_the_two_layouts_can_coexist_in_one_document():
    """Nothing guarantees a bundle is homogeneous, and a mixed one must not
    lose either kind."""
    starts = _find_award_starts(
        _book_award("11.002.0009", "Mr D") + "\n\n" + RULES2017_AWARD)
    assert len(starts) == 2

