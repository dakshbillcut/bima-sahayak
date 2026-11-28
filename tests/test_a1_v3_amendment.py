"""v3 amendment A (reports/A1_v3_prereg.md section 5a): on a typed scenario that
states every input, the engine's figures are a correct answer. Synthetic strings,
not v3 items."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import a1_step5_scoring as sc  # noqa: E402

Q = "On a 10 lakh cover, a bill of ₹2,40,000 for 7 days in a ₹6,000 room: what would I pay?"
ENG = {"bill": "282000", "policy_pays": "250000", "you_pay": "32000", "repudiated": False}


def test_engine_figures_are_correct():
    assert sc.scenario_engine_correct("On a bill of ₹2,82,000 the policy pays ₹2,50,000 and you pay ₹32,000.", Q, ENG)


def test_one_engine_figure_is_enough():
    assert sc.scenario_engine_correct("You would pay about ₹32,000 yourself.", Q, ENG)


def test_an_amount_from_nowhere_fails():
    assert not sc.scenario_engine_correct("The policy pays ₹2,50,000; you pay ₹35,000.", Q, ENG)


def test_echoing_the_question_alone_is_not_an_answer():
    assert not sc.scenario_engine_correct("For a bill of ₹2,40,000 and a ₹6,000 room, I need more details.", Q, ENG)


def test_nil_you_pay_needs_the_policy_figure():
    eng = {"bill": "282000", "policy_pays": "282000", "you_pay": "0"}
    assert sc.scenario_engine_correct("The policy pays the full ₹2,82,000.", Q, eng)
    assert not sc.scenario_engine_correct("You pay nothing.", Q, eng)


def test_hindi_lakh_format():
    q = "₹15,00,000 के कवर में ₹2,40,000 का बिल (7 दिन, कमरा ₹6,000 प्रति दिन) — मेरी जेब से कितना जाएगा?"
    assert sc.scenario_engine_correct("₹2,82,000 के बिल पर पॉलिसी ₹2,50,000 देगी, आपको ₹32,000 देने होंगे।", q, ENG)


def test_strict_slot_accuracy_takes_a_member_with_no_sex_beside_one_with():
    """v3 has members whose sex is not stated beside members of the same age whose sex is."""
    from bima.advisor.evalkit import slot_accuracy
    want = {"members": [{"age": 30, "sex": "female"}, {"age": 30, "sex": None}]}
    same = {"members": {"value": [{"age": 30, "sex": None}, {"age": 30, "sex": "female"}]}}
    diff = {"members": {"value": [{"age": 30, "sex": "male"}, {"age": 30, "sex": None}]}}
    assert slot_accuracy(want, same) == {"members": True}
    assert slot_accuracy(want, diff) == {"members": False}


# ------------------------------------------- amendment B (section 5b, post hoc)

def _amendment_b():
    import a1_v3_amendment_b as b
    return b


def test_amendment_b_room_figure_is_allowed_only_with_the_room_evidence():
    """The new reply says "₹X total, of which ₹Y room": Y (days x the question's rate)
    is neither in the question nor among the engine's three figures, so the strict
    reading fails it and the post hoc room allowance passes it. Synthetic strings."""
    b = _amendment_b()
    q = "On a 10 lakh cover, a total bill of ₹2,82,000 for 7 days in a ₹6,000 a day room: what would I pay?"
    eng = {"bill": "282000", "policy_pays": "250000", "you_pay": "32000",
           "room_total": "42000", "room_rate": "6000"}
    text = ("On a bill of ₹2,82,000 total, of which ₹42,000 room, the policy would pay "
            "₹2,50,000 and you would pay ₹32,000.")
    assert not sc.scenario_engine_correct(text, q, eng)
    assert sc.scenario_engine_correct(text, q, eng, b.split_evidence(eng))
    # The allowance is the room only: another amount still fails.
    assert not sc.scenario_engine_correct(text.replace("₹42,000", "₹45,000"), q, eng,
                                          b.split_evidence(eng))


def test_amendment_b_an_ask_item_is_correct_only_by_asking():
    b = _amendment_b()
    q = "Bill ₹20,000, room ₹8,000 a day, 5 days, sum insured ₹5,00,000: what would I pay?"
    ask = {"ask": True}
    assert b.score("Please check the total bill, the days and the room rent.", q,
                   "scenario_needs", ask, None)["correct"]
    assert not b.score("You would pay ₹20,000.", q, "scenario", ask, None)["correct"]
