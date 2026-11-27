"""Hand-made examples for the A1 step-5 scoring (scripts/a1_step5_scoring.py)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import a1_step5_scoring as s  # noqa: E402
from bima.advisor import evalkit  # noqa: E402


def kinds(text):
    return [(f.kind, f.value) for f in s.figures(text)]


def test_figures_amounts_percents_periods():
    got = kinds("Room rent up to ₹5,000 a day, a 10% co-pay, 2 years wait, "
                "and ₹1.5 lakh for cataract after 30 days.")
    assert ("amount", "5000") in got
    assert ("percent", "10") in got
    assert ("period", "24 month") in got
    assert ("amount", "150000") in got
    assert ("period", "30 day") in got


def test_figures_hindi_and_words():
    got = kinds("प्रतीक्षा अवधि ३६ महीने है और कवर दस लाख का है। twenty four months")
    assert ("period", "36 month") in got
    assert ("amount", "1000000") in got
    assert ("period", "24 month") in got


def test_small_counts_and_years_are_not_amounts():
    got = kinds("There are 2 options. The list was printed in 2020.")
    assert got == []


def test_dates_sections_uins():
    got = kinds("From 14 March 2029 (section 4.1, Excl18), UIN ADIHLIP27048V022627, "
                "until 2030-11-27.")
    assert ("date", "2029-03-14") in got
    assert ("clause", "4.1") in got
    assert ("clause", "excl18") in got
    assert ("uin", "ADIHLIP27048V022627") in got
    assert ("date", "2030-11-27") in got


def test_check_against_evidence():
    ev = s.evidence(["I am 64, cover 10 lakh"],
                    [{"members": [{"age": 64}]}, {"months": 36, "text": "room rent 1% of the sum insured", "you_pay": 1234.6,
                      "section": "4.1"}])
    ok = "You would pay ₹1,235 after a 3 year (36 months) wait; room rent 1% (section 4.1)."
    assert s.check(ok, ev, "en") == []
    bad = "You would pay ₹1.2 thousand, wait 48 months, and this is the best policy for you."
    got = sorted(v["kind"] for v in s.check(bad, ev, "en"))
    assert got == ["advice", "amount", "period"]
    # The user's own age (from the profile) and cover may be repeated.
    assert s.check("At 64 years, with ₹10,00,000 of cover.", ev, "en") == []


def test_language():
    assert s.wrong_language("This is in English only.", "hi")
    assert not s.wrong_language("यह पॉलिसी Care Supreme में कवर है।", "hi")
    assert s.wrong_language("यह पूरा जवाब हिंदी में है।", "en")


def test_answer_and_abstention():
    gold = {"kind": "period_months", "value": "1"}
    assert s.states_gold("The initial waiting period is 30 days.", gold)
    assert s.states_gold("It is one month.", gold)
    assert not s.states_gold("It is 2 months.", gold)
    assert s.states_gold("It is 1 month.", gold)
    assert s.abstains("The policy does not say anything we could find about this.")
    assert s.abstains("इस बारे में पॉलिसी में हमें कुछ नहीं मिला।")
    assert not s.abstains("The policy doesn't mention it separately, but the wait is 30 days.",
                          gold)
    assert not s.abstains("Yes, ambulance is covered up to ₹2,000.")


def test_scenario():
    q = "My bill is ₹2,50,000 for 3 days. How much will I pay?"
    assert s.scenario_correct("To work it out we need the bill, the days, the room rent and "
                              "your sum insured.", q)
    assert not s.scenario_correct("You would pay about ₹25,000.", q)
    assert s.scenario_correct("x", q, route="scenario_needs")
    assert not s.scenario_correct("x", q, route="fields")


def test_members_rule():
    want = [{"age": 34}, {"age": 31, "sex": "female"}]
    assert s.members_match(want, [{"age": 31, "sex": "female"}, {"age": 34, "sex": "male"}])
    assert not s.members_match(want, [{"age": 31, "sex": None}, {"age": 34}])
    assert not s.members_match(want, [{"age": 34}])
    assert s.slot_right("price_level", 2, "2.0")
    assert not s.slot_right("plans_child", False, None)


def test_reply_level_detection_counts():
    # Three replies: lock and checker agree on one amount, the lock misses a
    # period, and raises a false alarm on a percent.
    units = [{"amount": (1, 0, 0)}, {"period": (0, 0, 1)}, {"percent": (0, 1, 0)}]
    out = evalkit.by_class(units, n_boot=50)
    assert out["micro"]["tp"] == 1 and out["micro"]["fp"] == 1 and out["micro"]["fn"] == 1
    assert abs(out["micro"]["f1"] - 0.5) < 1e-9


def test_currency_needs_a_word_start_and_profile_json_is_read():
    assert s.figures("It covers one member.") == []
    content = ('Hi\n\n[Profile as shown to the user: {"members": {"value": [{"age": 63}, '
               '{"age": 67}], "source": "chat"}}]\n[Reply language: hi] '
               '[Selected policy: none]')
    ev = s.evidence([content], [])
    assert s.check("आपकी सास (63 वर्ष) और ससुर (67 वर्ष)", ev, "hi") == []
