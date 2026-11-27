"""Number words to digits (bima.speech.numwords) and the voice-study text measures."""
import pytest

from bima.speech.numwords import normalise_numbers as n
from bima.speech.textnorm import (
    char_jaccard,
    shares_word_ngram,
    token_jaccard,
    too_close,
    wer_text,
    word_errors,
    words,
)


@pytest.mark.parametrize("text,expected", [
    # the five script lines of reports/A1_voice.md
    ("My father is sixty four and has high blood pressure.", "My father is 64 and has high blood pressure."),
    ("The insurer cut forty two thousand rupees from my bill.", "The insurer cut 42000 rupees from my bill."),
    ("मेरे पापा की उम्र चौंसठ साल है", "मेरे पापा की उम्र 64 साल है"),
    ("मेरे बिल में से बयालीस हज़ार रुपये काट लिए", "मेरे बिल में से 42000 रुपये काट लिए"),
    ("मेरा हॉस्पिटल बिल नब्बे हज़ार का है", "मेरा हॉस्पिटल बिल 90000 का है"),
    # what the systems wrote for them
    ("The insurer cut 42,000 from a bill.", "The insurer cut 42000 from a bill."),
    ("मेरे बिल से 42,000 रुपये", "मेरे बिल से 42000 रुपये"),
    ("1,50,000 and 2,500,000", "150000 and 2500000"),
    ("sixty-four", "64"),
    ("one hundred and fifty", "150"),
    ("one lakh fifty thousand", "150000"),
    ("two crore", "20000000"),
    ("a lakh", "100000"),
    ("42 thousand", "42000"),
    ("पाँच सौ", "500"),
    ("पांच सौ", "500"),
    ("डेढ़ लाख", "150000"),
    ("ढाई हज़ार", "2500"),
    ("साढ़े तीन लाख", "350000"),
    ("दो लाख", "200000"),
    ("एक लाख", "100000"),
    ("हजार", "हजार"),
    ("४२ हज़ार", "42000"),
    ("thirty days", "30 days"),
])
def test_numbers(text, expected):
    assert n(text) == expected


@pytest.mark.parametrize("text", [
    "Which one should I buy?",
    "Is there a cap on it?",
    "मुझे बता दो",
    "कौन सी एक पॉलिसी",
    "What is the room rent limit in my policy?",
    "",
    "Section 4.2 says so",
])
def test_ambiguous_words_left_alone(text):
    assert n(text) == text


def test_ambiguous_words_before_units():
    assert n("after one year") == "after 1 year"
    assert n("दो साल बाद") == "2 साल बाद"
    assert n("एक महीने") == "1 महीने"


def test_danda_is_not_part_of_a_word():
    assert n("चौंसठ।") == "64।"


def test_wer_text():
    assert wer_text("Is cataract surgery covered, and is there a cap on it?") == \
        "is cataract surgery covered and is there a cap on it"
    assert wer_text("कागज़ चाहिए?") == wer_text("कागज चाहिए")
    assert wer_text("sixty four") == wer_text("64") == "64"
    assert wer_text("42,000") == "42000"
    assert wer_text("पूँजी") == wer_text("पूंजी")


def test_word_errors():
    assert word_errors([], []) == 0
    assert word_errors(["a", "b", "c"], ["a", "b", "c"]) == 0
    assert word_errors(["a", "b", "c"], ["a", "x", "c"]) == 1
    assert word_errors(["a", "b", "c"], ["a", "c"]) == 1
    assert word_errors(["a", "b"], ["a", "b", "c", "d"]) == 2
    assert word_errors(["a"], []) == 1


def test_word_errors_matches_jiwer():
    jiwer = pytest.importorskip("jiwer")
    ref = "प्रपोर्शनेट डिडक्शन का मतलब क्या है"
    hyp = "प्रपोर्शनेट डिस्कशन का मतलब है जी"
    assert word_errors(words(ref), words(hyp)) / len(words(ref)) == pytest.approx(
        jiwer.wer(wer_text(ref), wer_text(hyp)))


def test_similarity_measures():
    s = "What is the room rent limit in my policy?"
    assert char_jaccard(s, s) == 1.0
    assert token_jaccard(s, s) == 1.0
    assert token_jaccard(s, "Does my plan pay for the ambulance?") < 0.5
    assert shares_word_ngram(s, "Tell me what is the room rent limit today")
    assert not shares_word_ngram(s, "room rent limit")


def test_too_close():
    scripts = ["What is the room rent limit in my policy?",
               "Does my policy cover ambulance charges?"]
    hit, worst = too_close("What is the room rent limit in my Star policy for a single room?", scripts)
    assert hit
    hit, worst = too_close("How many days of hospital stay before admission are paid?", scripts)
    assert not hit
    assert 0 <= worst["char_jaccard"] < 0.45


def test_template_number_words_round_trip():
    """Every number the training-text templates speak comes back as its digits."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import voice_adapt_templates as vt

    values = set(vt.AGES + vt.CHILD_AGES + vt.AMOUNTS + vt.SUMS + vt.PERCENTS + vt.DAYS
                 + vt.WAIT_DAYS + vt.MONTHS + vt.YEARS + vt.ROOM_RENT) | set(range(2, 100))
    for v in sorted(values):
        assert n(vt.en_words(v)) == str(v), vt.en_words(v)
        # Lone दो is ambiguous ("give") and stays a word; with a unit it is 2.
        unit = " साल" if v == 2 else ""
        assert n(vt.hi_words(v) + unit) == str(v) + unit, vt.hi_words(v)
