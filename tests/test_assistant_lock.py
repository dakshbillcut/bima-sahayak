"""A1: the assistant's fact lock. Every figure in a reply must come from a
tool result in the same turn.

The appeal lock (V2) deliberately ignores percentages and periods, because in
a letter they are mostly statute ("thirty days", "rule 17"). In a policy
explainer they are the facts: "the PED waiting period is 36 months", "a 20%
co-payment". So this lock checks them, and the tests plant each kind of
fabrication.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from bima.assistant.lock import Facts, passes, verify

FACTS = Facts(
    amounts={Decimal("5000"), Decimal("148275")},
    percents={Decimal("20"), Decimal("1")},
    periods={(Decimal("36"), "month"), (Decimal("30"), "day"), (Decimal("61"), "year")},
    dates={"2027-03-14"},
    sections={"4.1", "excl02"},
    uins={"ADIHLIP27048V022627"},
)

CLEAN = [
    "Room rent is capped at 1% of the sum insured, up to Rs 5,000 per day (section 4.1).",
    "Pre-existing diseases are covered after 36 months of continuous cover.",
    "The 36-month waiting period for pre-existing diseases ends on 14 March 2027.",
    "A co-payment of 20 percent applies if you are aged 61 years or more.",
    "That is three years of continuous cover.",           # 36 months, in words
    "Claims must be intimated within 30 days.",
    "Your policy (UIN ADIHLIP27048V022627) would pay ₹1,48,275.",
    "प्रतीक्षा अवधि 36 महीने है।",
    "सह-भुगतान २० प्रतिशत है।",                             # Devanagari digits
    "The policy has 2 waiting periods.",                  # a bare count is not a fact
]


@pytest.mark.parametrize("text", CLEAN)
def test_a_reply_that_states_only_tool_facts_passes(text):
    assert verify(text, FACTS) == [], verify(text, FACTS)


PLANTED = [
    ("Room rent is capped at 2% of the sum insured.", "percent"),
    ("Pre-existing diseases are covered after 48 months.", "period"),
    ("Pre-existing diseases are covered after 4 years.", "period"),
    ("Pre-existing diseases are covered after two years.", "period"),
    ("The room limit is Rs 6,000 per day.", "amount"),
    ("The policy would pay ₹1,50,000.", "amount"),
    ("The waiting period ends on 14 April 2027.", "date"),
    ("See clause 7.3 of the policy.", "clause"),
    ("This is UIN SHAHLIP22027V012122.", "uin"),
    ("प्रतीक्षा अवधि 24 महीने है।", "period"),
    ("सह-भुगतान ३० प्रतिशत है।", "percent"),
    ("कमरे का किराया 6,000 रुपये प्रति दिन है।", "amount"),
]


@pytest.mark.parametrize(("text", "kind"), PLANTED)
def test_each_kind_of_fabrication_is_caught(text, kind):
    found = verify(text, FACTS)
    assert [v.kind for v in found] == [kind], found


def test_passes_is_verify_is_empty():
    assert passes(CLEAN[0], FACTS)
    assert not passes(PLANTED[0][0], FACTS)


def test_facts_merge_across_tools_in_a_turn():
    a = Facts(amounts={Decimal(1000)})
    b = Facts(percents={Decimal(10)}, periods={(Decimal(2), "year")})
    m = a | b
    assert passes("Rs 1,000 with a 10% co-pay after 24 months.", m)


def test_an_empty_turn_allows_no_figures_at_all():
    assert not passes("The co-payment is 10%.", Facts())
    assert passes("The policy does not say.", Facts())


# Hindi section words (28 Nov, after A1 step 5: "धारा 4" and "खंड 6.1" were
# not read, so Hindi clause numbers went unchecked; 10 of the 14 misses).

@pytest.mark.parametrize("text", [
    "यह पॉलिसी की धारा 4.1 में लिखा है।",
    "खंड 4.1 के अनुसार कमरे का किराया सीमित है।",
    "खण्ड 4.1 देखें।",
    "यह Excl02 में है।",
])
def test_a_hindi_section_word_with_an_allowed_number_passes(text):
    assert verify(text, FACTS) == [], verify(text, FACTS)


@pytest.mark.parametrize("text", [
    "यह जानकारी पॉलिसी की धारा 4(1.1)(v) में दी गई है।",   # step 5, hi008
    "GoActive पॉलिसी के खंड 6.1 (I) के अनुसार",             # step 5, hi044
    "पॉलिसी की धारा 2(I) देखें।",
    "खण्ड 9.7 देखें।",
])
def test_a_hindi_section_word_with_a_number_no_tool_cited_is_caught(text):
    assert [v.kind for v in verify(text, FACTS)] == ["clause"], verify(text, FACTS)


def test_hindi_section_words_are_read_from_source_text_too():
    from bima.assistant.tools import facts_in
    assert facts_in("धारा 6.1 और खंड 3.2.29").sections == {"6.1", "3.2.29"}
