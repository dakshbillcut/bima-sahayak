"""A4: the claim audit and the comparison with the insurer's deductions.

One bill throughout, on a policy with sum insured 5,00,000, room 1% a day
(5,000), proportionate deduction with pharmacy, consumables and implants
exempt, and a 10% co-pay:

    Room rent, 4 days at 8,000        32,000
    Surgeon fee                        60,000
    OT charges                         30,000
    Pharmacy                           20,000
    Gloves                                500     (IRDAI Annexure I, List I)
    bill                             1,42,500

    gloves                               -500     1,42,000
    room excess (8,000-5,000) x 4     -12,000     1,30,000
    proportionate 90,000 x 0.375      -33,750       96,250   (surgeon + OT)
    co-pay 10%                         -9,625       86,625   policy should pay
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from bima.claims.audit import Bill, NeedInput, audit
from bima.claims.settlement import categorise, parse_settlement_text
from bima.personal.policy import PersonalPolicy, from_user
from bima.schemas.policy_spec import CoPay, Limit, LimitBasis, WaitingPeriod

from .test_claims_engine import make_spec

LINES = (
    {"description": "Room rent", "head": "room", "amount": 32000, "qty": 4, "rate": 8000},
    {"description": "Surgeon fee", "head": "doctor", "amount": 60000},
    {"description": "OT charges", "head": "ot", "amount": 30000},
    {"description": "Pharmacy", "head": "pharmacy", "amount": 20000},
    {"description": "Gloves", "head": "consumables", "amount": 500},
)

CORRECT = """
ACME GENERAL INSURANCE - CLAIM SETTLEMENT ADVICE
Claim No: CL/2026/118822
Total bill amount            1,42,500
Deductions
1. Gloves (non payable item)                         500
2. Room rent excess over eligibility              12,000
3. Proportionate deduction                        33,750
4. Co-payment 10%                                  9,625
Total deductions                                  55,875
Net amount paid                                   86,625
"""

WRONGFUL = """
CLAIM SETTLEMENT ADVICE
Amount claimed               1,42,500
Deductions
1. Gloves (non payable item)                         500
2. Room rent excess over eligibility              12,000
3. Proportionate deduction                        41,250
4. OT charges - non medical expenses               5,000
5. Reasonable and customary deduction              4,000
6. Co-payment 10%                                  7,975
Total deductions                                  70,725
Amount settled                                    71,775
"""


def policy(**kw) -> PersonalPolicy:
    spec_kw = dict(
        room_limit=Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal("1"), per="day"),
        exempt_heads=["pharmacy", "consumables", "implant"],
        co_pay=CoPay(percent=Decimal("10")),
        waiting_periods=[WaitingPeriod(kind="ped", months=36, exclusion_code="Excl01")])
    spec_kw.update(kw)
    return PersonalPolicy(
        spec=make_spec(**spec_kw),
        **{k: from_user(v) for k, v in dict(
            sum_insured=Decimal("500000"), cumulative_bonus=Decimal("0"),
            deductible=Decimal("0"), continuous_since=date(2020, 1, 1),
            declared_conditions=[], claims_paid_this_year=Decimal("0")).items()})


def bill(**kw) -> Bill:
    defaults = dict(lines=LINES, admission_date=date(2026, 8, 11),
                    discharge_date=date(2026, 8, 15), diagnosis="Hernia repair")
    defaults.update(kw)
    return Bill(**defaults)


# ------------------------------------------------------------ adjudication


def test_what_the_policy_should_pay():
    result = audit(policy(), bill())
    assert result["bill"]["gross"] == 142500.0
    assert result["policy_should_pay"] == 86625.0
    assert result["you_bear"] == 55875.0
    assert result["bill"]["room_rate_per_day"] == 8000.0
    assert result["bill"]["room_days"] == 4
    assert result["bill"]["eligible_room_per_day"] == 5000.0
    assert result["gate"]["flagged"] is False
    assert result["assumptions"] == []


def test_each_line_carries_only_the_deductions_that_belong_to_it():
    """Room 12,000; surgeon 60,000 x 0.375 = 22,500; OT 11,250; gloves 500.
    Pharmacy is exempt. The co-pay belongs to no line."""
    result = audit(policy(), bill())
    rows = {r["description"]: r for r in result["bill"]["lines"]}
    assert rows["Room rent"]["deducted"] == 12000.0
    assert rows["Surgeon fee"]["deducted"] == 22500.0
    assert rows["OT charges"]["deducted"] == 11250.0
    assert rows["Pharmacy"]["deducted"] == 0.0
    assert rows["Gloves"]["deducted"] == 500.0
    assert rows["Gloves"]["payable_before_claim_level"] == 0.0
    assert rows["Surgeon fee"]["reasons"][0]["clause_id"] == "4.3"
    assert rows["Room rent"]["reasons"][0]["clause_id"] == "4.1"
    assert [(s["rule"], s["amount"]) for s in result["claim_level"]] == [("co_pay", 9625.0)]


def test_the_line_rows_and_claim_level_steps_reconcile_to_the_payable():
    for pol in (policy(), policy(proportionate=False), policy(co_pay=None),
                policy(exempt_heads=None), policy(sum_insured=Decimal("60000"))):
        result = audit(pol, bill())
        total = (sum(Decimal(str(r["payable_before_claim_level"]))
                     for r in result["bill"]["lines"])
                 - sum(Decimal(str(s["amount"])) for s in result["claim_level"]))
        assert total == Decimal(str(result["policy_should_pay"]))


def test_non_payable_status_comes_from_the_irdai_list_not_the_caller():
    lines = LINES[:4] + ({"description": "Gloves", "head": "consumables",
                          "amount": 500, "is_non_payable": False},)
    assert audit(policy(), bill(lines=lines))["policy_should_pay"] == 86625.0


def test_a_room_line_without_a_rate_is_not_checked_and_says_so():
    lines = ({"description": "Room rent", "head": "room", "amount": 32000},) + LINES[1:]
    result = audit(policy(), bill(lines=lines))
    assert result["bill"]["room_rate_per_day"] is None
    assert any("does not state a rate per day" in n for n in result["notes"])
    # 1,42,000 after gloves, 10% co-pay
    assert result["policy_should_pay"] == 127800.0
    told = audit(policy(), bill(lines=lines, room_rate_per_day=Decimal("8000"), room_days=4))
    assert told["policy_should_pay"] == 86625.0


def test_icu_lines_are_paid_as_billed_with_a_note():
    lines = LINES + ({"description": "ICU charges", "head": "icu", "amount": 30000,
                      "qty": 2, "rate": 15000},)
    result = audit(policy(), bill(lines=lines, discharge_date=date(2026, 8, 17)))
    assert any("ICU" in n and "not checked" in n for n in result["notes"])
    # Ward excess still runs over the 4 ward days, not the 6-day stay.
    room = next(r for r in result["bill"]["lines"] if r["description"] == "Room rent")
    assert room["deducted"] == 12000.0
    icu = next(r for r in result["bill"]["lines"] if r["description"] == "ICU charges")
    assert icu["deducted"] == 0.0


def test_a_claim_inside_a_waiting_period_is_repudiated_with_a_dated_flag():
    pp = policy()
    pp.continuous_since = from_user(date(2025, 3, 14))
    pp.declared_conditions = from_user(["Hypertension"])
    result = audit(pp, bill(for_declared_condition=True))
    assert result["repudiated"] and result["policy_should_pay"] == 0.0
    assert any(f["date"] == "2028-03-14" for f in result["flags"])


def test_a_skipped_personal_field_is_priced_both_ways():
    pp = policy()
    pp.claims_paid_this_year = from_user(None)
    [row] = audit(pp, bill())["assumptions"]
    assert row["field"] == "claims_paid_this_year"
    assert row["policy_pays_assumed"] == 86625.0
    assert row["policy_pays_alternative"] == 86625.0      # 2,50,000 still covers it


def test_bad_bills_are_refused_with_the_field_named():
    with pytest.raises(NeedInput, match="lines"):
        audit(policy(), bill(lines=()))
    with pytest.raises(NeedInput, match="head"):
        audit(policy(), bill(lines=({"description": "x", "head": "zzz", "amount": 5},)))
    with pytest.raises(NeedInput, match="discharge_date"):
        audit(policy(), bill(discharge_date=date(2026, 8, 1)))


# ----------------------------------------------------- reading the letter


def test_the_settlement_letter_is_read():
    s = parse_settlement_text(WRONGFUL)
    assert (s.claimed, s.paid, s.total_deducted) == (
        Decimal("142500"), Decimal("71775"), Decimal("70725"))
    assert [(d.description, d.amount, d.category) for d in s.deductions] == [
        ("Gloves", Decimal("500"), "non_payable"),
        ("Room rent excess over eligibility", Decimal("12000"), "room"),
        ("Proportionate deduction", Decimal("41250"), "proportionate"),
        ("OT charges", Decimal("5000"), "non_payable"),
        ("Reasonable and customary deduction", Decimal("4000"), "customary"),
        ("Co-payment 10%", Decimal("7975"), "co_pay"),
    ]
    assert s.deductions[0].reason == "non payable item"
    assert s.reconciliation()["status"] == "ok"


def test_a_letter_whose_figures_do_not_add_up_is_reported():
    s = parse_settlement_text(WRONGFUL.replace("71,775", "61,775"))
    rec = s.reconciliation()
    assert rec["status"] == "mismatch"
    assert "+10,000.00 is not explained" in rec["message"]


def test_a_letter_without_totals_is_incomplete_not_ok():
    s = parse_settlement_text("Deductions\nCo-payment 10%   9,625\n")
    assert s.reconciliation()["status"] == "incomplete"


@pytest.mark.parametrize("text,category", [
    ("Proportionate deduction on room rent", "proportionate"),
    ("Co-pay 20% as per policy", "co_pay"),
    ("Room category eligibility exceeded", "room"),
    ("Voluntary deductible", "deductible"),
    ("Cataract sub-limit applied", "sub_limit"),
    ("Sum insured exhausted", "sum_insured"),
    ("Non-medical expenses", "non_payable"),
    ("As per PPN tariff", "customary"),
    ("Discharge summary not submitted", "documents"),
    ("MRI not related to ailment", "not_related"),
    ("Miscellaneous", "other"),
])
def test_deduction_categories(text, category):
    assert categorise(text) == category


# ------------------------------------------------------------- comparison


def test_a_correct_settlement_is_consistent_throughout():
    result = audit(policy(), bill(), parse_settlement_text(CORRECT))
    c = result["comparison"]
    assert c["counts"] == {"consistent": 4, "not_supported": 0, "unclear": 0}
    assert c["amount_you_may_be_owed"] == 0.0
    assert result["disputed_items"] == [] and result["offer_appeal"] is False
    gloves = c["items"][0]
    assert gloves["bill_line"] == "Gloves" and "IRDAI" in gloves["why"]


def test_wrongful_deductions_are_found_with_amounts_and_reasons():
    """The insurer scaled pharmacy too (41,250 against 33,750), cut 5,000 of
    the theatre charge as 'non medical', and took 4,000 as 'reasonable and
    customary'. Paid 71,775 against 86,625: 14,850 may be owed."""
    result = audit(policy(), bill(), parse_settlement_text(WRONGFUL))
    c = result["comparison"]
    by = {i["description"]: i for i in c["items"]}

    prop = by["Proportionate deduction"]
    assert prop["verdict"] == "not_supported"
    assert (prop["supported_amount"], prop["unsupported_amount"]) == (33750.0, 7500.0)
    assert "33,750" in prop["why"] and prop["clause_id"] == "4.3"

    ot = by["OT charges"]
    assert ot["verdict"] == "not_supported" and ot["unsupported_amount"] == 5000.0
    assert ot["bill_line"] == "OT charges"

    rc = by["Reasonable and customary deduction"]
    assert rc["verdict"] == "unclear" and "tariff" in rc["needs_document"]

    assert by["Gloves"]["verdict"] == "consistent"
    assert by["Room rent excess over eligibility"]["verdict"] == "consistent"
    # 7,975 is less than the 9,625 the policy allows: the insurer's co-pay base
    # was smaller because of its own over-deductions.
    assert by["Co-payment 10%"]["verdict"] == "consistent"
    assert "deducted less" in by["Co-payment 10%"]["why"]

    assert c["counts"] == {"consistent": 3, "not_supported": 2, "unclear": 1}
    assert c["amount_you_may_be_owed"] == 14850.0
    assert (c["not_supported_total"], c["unclear_total"]) == (12500.0, 4000.0)
    assert c["owed_range"]["low"] <= 14850.0 <= c["owed_range"]["high"]

    assert result["offer_appeal"] is True
    assert [(d["label"], d["amount"]) for d in result["disputed_items"]] == [
        ("OT charges", 5000.0), ("Proportionate deduction", 7500.0)]


def test_a_deduction_the_policy_has_no_clause_for_says_why():
    """No proportionate clause in this policy: the whole 33,750 is unsupported."""
    result = audit(policy(proportionate=False), bill(), parse_settlement_text(CORRECT))
    prop = next(i for i in result["comparison"]["items"]
                if i["category"] == "proportionate")
    assert prop["verdict"] == "not_supported" and prop["unsupported_amount"] == 33750.0
    assert "no clause allowing a proportionate deduction" in prop["why"]


def test_a_co_pay_the_policy_does_not_have_is_not_supported():
    result = audit(policy(co_pay=None), bill(), parse_settlement_text(CORRECT))
    cp = next(i for i in result["comparison"]["items"] if i["category"] == "co_pay")
    assert cp["verdict"] == "not_supported" and cp["unsupported_amount"] == 9625.0
    assert "co-pay" in cp["why"]


def test_a_non_payable_deduction_on_a_consumable_is_unclear_not_wrong():
    """The list matcher is lexical; on a consumable it may have missed."""
    letter = CORRECT.replace("1. Gloves (non payable item)                         500",
                             "1. Pharmacy - non payable consumables            3,000")
    result = audit(policy(), bill(), parse_settlement_text(letter))
    item = result["comparison"]["items"][0]
    assert item["verdict"] == "unclear" and "Annexure I" in item["needs_document"]


def test_an_unnamed_lump_of_non_payables_above_what_matched_is_unclear():
    letter = CORRECT.replace("1. Gloves (non payable item)                         500",
                             "1. Non-medical expenses                            6,500")
    result = audit(policy(), bill(), parse_settlement_text(letter))
    item = result["comparison"]["items"][0]
    assert item["verdict"] == "unclear" and "did not name the items" in item["why"]


def test_an_insurer_that_paid_more_than_the_policy_owes_nothing_further():
    letter = "Amount claimed 1,42,500\nCo-payment 10%  9,625\nAmount settled 1,32,875\n"
    c = audit(policy(), bill(), parse_settlement_text(letter))["comparison"]
    assert c["amount_you_may_be_owed"] == 0.0
    assert c["insurer_paid_more_than_policy"] is True


def test_a_rejection_on_a_waiting_period_the_dates_do_not_support():
    letter = ("We regret to inform you that the claim is repudiated as the ailment "
              "falls within the pre-existing disease waiting period.\n"
              "Amount claimed 1,42,500\n")
    result = audit(policy(), bill(), parse_settlement_text(letter))
    rep = result["comparison"]["repudiation"]
    assert rep["verdict"] == "not_supported"
    assert result["comparison"]["amount_you_may_be_owed"] == 86625.0
    assert result["disputed_items"][0]["label"] == "Rejection of the whole claim"


def test_a_rejection_for_non_disclosure_is_unclear_and_names_the_proposal_form():
    letter = "Claim repudiated due to non-disclosure of material facts.\n"
    rep = audit(policy(), bill(), parse_settlement_text(letter))["comparison"]["repudiation"]
    assert rep["verdict"] == "unclear" and "proposal form" in rep["needs_document"]


def test_a_rejection_the_policy_agrees_with_is_consistent():
    pp = policy()
    pp.continuous_since = from_user(date(2025, 3, 14))
    letter = "Claim rejected: pre-existing disease waiting period not completed.\n"
    result = audit(pp, bill(for_declared_condition=True), parse_settlement_text(letter))
    assert result["comparison"]["repudiation"]["verdict"] == "consistent"
    assert result["disputed_items"] == []


def test_the_default_exempt_list_scaling_investigations_is_said_with_its_amount():
    """Exempt heads not stated: the default scales a 8,000 lab line by 0.375
    (3,000). IRDAI's 2020 norm kept diagnostics out; the audit says what is
    at stake instead of changing the engine's default quietly."""
    lines = LINES + ({"description": "Lab investigations", "head": "investigation",
                      "amount": 8000},)
    result = audit(policy(exempt_heads=None), bill(lines=lines))
    [note] = [n for n in result["notes"] if "investigation" in n]
    assert "Rs 3,000" in note and "151/06/2020" in note
    # stated exempt heads: the wording decides, no note
    stated = audit(policy(), bill(lines=lines))
    assert not [n for n in stated["notes"] if "investigation (diagnostic)" in n]
