"""Known-answer tests for the wording-to-PolicySpec extractor (V1 step 1)."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from bima.engine.claims import adjudicate
from bima.parsing.wording_spec import Document, build_spec, classify
from bima.schemas.policy_spec import LimitBasis

# Standard sentences as IRDAI's 2020 master circular words them, padded with
# enough health machinery to classify as a hospitalisation policy.
HEALTH_BODY = (
    "In-patient hospitalisation expenses are covered. Pre-hospitalisation "
    "medical expenses incurred up to 60 days before admission and "
    "post-hospitalisation expenses up to 90 days after discharge are covered. "
    "Day care procedures are covered. AYUSH treatment is covered up to the sum "
    "insured. Cashless facility is available at network hospitals. "
    "Room rent, boarding and nursing expenses up to 1% of the sum insured per "
    "day. ICU charges up to 2% of the sum insured per day. "
)
EXCLUSIONS = (
    "Excl01 Pre-Existing Diseases: Expenses related to the treatment of a "
    "pre-existing Disease (PED) and its direct complications shall be excluded "
    "until the expiry of 36 months of continuous coverage after the date of "
    "inception of the first policy with insurer. "
    "Excl02 Specified disease/procedure waiting period: Expenses related to the "
    "treatment of the listed Conditions, surgeries/treatments shall be excluded "
    "until the expiry of 24 months of continuous coverage after the date of "
    "inception of the first policy with us. "
    "Excl03 30-day waiting period: Expenses related to the treatment of any "
    "illness within 30 days from the first policy commencement date shall be "
    "excluded except claims arising due to an accident. "
)
PROPORTIONATE = (
    "If the insured is admitted in a room category higher than the one that is "
    "eligible, then the policy will pay only a proportionate deduction of the "
    "associated medical expenses. Proportionate deductions shall not be applied "
    "in respect of pharmacy, consumables, implants and medical devices. "
)


def _doc(*pages: str) -> Document:
    return Document(path=Path("Test-Policy-Wording.pdf"), doc_id="test0000", pages=list(pages))


def test_standard_waiting_periods_are_read_from_their_own_sentences():
    r = build_spec(_doc(HEALTH_BODY, EXCLUSIONS), insurer="test")
    waits = {w.kind: w.months for w in r.spec.waiting_periods.value}
    assert waits == {"ped": 36, "specific_disease": 24, "initial": 1}
    # every waiting period cites its own page and the regulation's code
    ev = r.spec.waiting_periods.evidence
    assert {e.clause_id for e in ev} == {"Excl01", "Excl02", "Excl03"}
    assert all(e.page == 2 for e in ev)


def test_room_and_icu_caps_and_proportionate_exemptions():
    r = build_spec(_doc(HEALTH_BODY + PROPORTIONATE, EXCLUSIONS), insurer="test")
    rr = r.spec.room_rent
    assert rr.normal_room.value.basis is LimitBasis.PCT_SUM_INSURED
    assert rr.normal_room.value.percent == Decimal(1)
    assert rr.icu.value.percent == Decimal(2)
    assert rr.proportionate_deduction_applies.value is True
    assert set(rr.proportionate_deduction_excluded_heads.value) >= {
        "pharmacy", "consumables", "implant"}


def test_conditional_co_pay_is_age_scoped():
    text = HEALTH_BODY + ("A co-payment of 20% shall apply on every claim if the "
                          "insured person is aged above 60 years at entry. ")
    cp = build_spec(_doc(text, EXCLUSIONS), insurer="t").spec.co_pay.value
    assert cp.percent == Decimal(20)
    assert cp.applies_when == "age_above_60" and cp.age_threshold == 60


def test_optional_deductible_is_not_a_product_term():
    text = HEALTH_BODY + ("You may opt for a voluntary deductible of Rs 25,000 "
                          "for a premium discount. ")
    r = build_spec(_doc(text, EXCLUSIONS), insurer="t")
    assert r.spec.deductible.is_missing
    assert any("optional" in n for n in r.notes)


def test_silent_fields_stay_absent_not_zero():
    r = build_spec(_doc(HEALTH_BODY, EXCLUSIONS), insurer="t")
    assert r.spec.co_pay.is_missing
    assert r.spec.deductible.is_missing
    assert r.spec.room_rent.proportionate_deduction_applies.is_missing


def test_sum_insured_is_labelled_as_an_assumption():
    si = build_spec(_doc(HEALTH_BODY, EXCLUSIONS), insurer="t").spec.sum_insured
    assert si.value.amount == Decimal(500_000)
    assert si.confidence == 0.0
    assert si.extractor == "assumed:policy-schedule-not-available"


def test_every_extracted_quote_is_on_its_page():
    pages = (HEALTH_BODY + PROPORTIONATE, EXCLUSIONS)
    spec = build_spec(_doc(*pages), insurer="t").spec
    norm = [" ".join(p.split()) for p in pages]
    fields = [spec.room_rent.normal_room, spec.room_rent.icu,
              spec.room_rent.proportionate_deduction_applies,
              spec.room_rent.proportionate_deduction_excluded_heads,
              spec.waiting_periods, spec.pre_hospitalisation_days]
    for f in fields:
        for ev in f.evidence:
            assert ev.quote in norm[ev.page - 1], (ev.page, ev.quote[:60])


def test_non_health_documents_are_refused_with_the_reason():
    motor = _doc("This add-on cover for your private car pays the insured declared "
                 "value (IDV) in case of own damage. IDV is defined below. Private car "
                 "owners may opt. Own damage claims follow the IDV schedule.")
    life = _doc("The death benefit equals the sum assured on death. A maturity benefit "
                "is payable at the end of the term. Surrender value is available. "
                "The death benefit is paid to the nominee. " * 3)
    assert build_spec(motor, insurer="t").failure.startswith("not a health")
    assert classify(life)[0] == "life"
    assert classify(_doc("short"))[0] == "no_text"


def test_a_parsed_spec_runs_through_the_engine():
    from bima.synth.bills import generate_corpus

    spec = build_spec(_doc(HEALTH_BODY + PROPORTIONATE, EXCLUSIONS), insurer="t").spec
    for bill in generate_corpus(20, seed=11):
        adj = adjudicate(spec, bill.claim)
        assert 0 <= adj.payable_amount <= adj.gross_amount


def test_fixed_benefit_and_travel_products_are_named_not_parsed():
    cash = _doc("Star Hospital Cash pays a daily cash allowance. Hospital cash is "
                "paid per day. Critical illness lump sum benefit. Daily cash limit. "
                "The hospital daily cash benefit is fixed. " * 6)
    trip = _doc("This travel policy covers overseas medical expenses during a trip. "
                "Passport loss and baggage delay are covered on travel. " * 6)
    assert classify(cash)[0] == "fixed_benefit"
    assert classify(trip)[0] == "travel"


def test_short_indemnity_product_without_room_rent_terms_is_health():
    text = ("Hospitalisation expenses are indemnified. In case of hospitalisation "
            "the Company shall indemnify the insured. Hospitalization must exceed "
            "24 hours. Hospitalisation in a network hospital. Hospitalisation "
            "expenses beyond the deductible are indemnified. ") * 2
    assert classify(_doc(text))[0] == "health"


# ---- regressions from the first hand check (results/v1_field_sample.json) ----

def _spec(extra: str):
    return build_spec(_doc(HEALTH_BODY.replace(
        "Room rent, boarding and nursing expenses up to 1% of the sum insured per "
        "day. ", "") + extra, EXCLUSIONS), insurer="t")


def test_room_rent_actually_incurred_is_not_no_limit():
    # sample #9, #12, #31, #36, #40, #47: a proportionate-deduction formula
    r = _spec("Deduction = (Eligible Room Rent limit / Room Rent actually incurred) "
              "* total Associated Medical Expenses. ")
    assert r.spec.room_rent.normal_room.is_missing


def test_room_rent_at_actuals_is_no_limit():
    r = _spec("Room rent: at actuals, any room category. ")
    assert r.spec.room_rent.normal_room.value.basis is LimitBasis.NO_LIMIT


def test_booster_sum_insured_proportionately_reduced_is_not_room_rent():
    # sample #7, #33
    r = _spec("If you reduce the Base Sum Insured, Booster+ Sum Insured will be "
              "proportionately reduced in the same ratio for the next policy year. "
              + "Filler text about renewals and portability. " * 12)
    assert r.spec.room_rent.proportionate_deduction_applies.is_missing


def test_co_pay_for_entry_age_61_and_above_is_age_scoped():
    # sample #20, #44
    r = _spec("Mandatory Co-payment: This policy is subject to co-payment of 20% of "
              "each and every claim amount for fresh as well as renewal policies for "
              "Insured Persons whose age at the time of entry is 61 years and above. ")
    cp = r.spec.co_pay.value
    assert cp.percent == Decimal(20)
    assert cp.applies_when == "age_above_60" and cp.age_threshold == 60


def test_network_conditional_co_pay_is_not_recorded_as_always():
    # sample #38
    r = _spec("If treatment is taken outside the Preferred Provider Network, then the "
              "Insured Person shall bear a Co-Payment of 10% on each and every claim. ")
    assert r.spec.co_pay.is_missing
    assert any("network" in n for n in r.notes)


def test_post_hospitalisation_does_not_take_the_pre_figure():
    # sample #19
    body = ("Room rent and in-patient hospitalisation are covered; cashless at network "
            "hospitals; day care treatment and AYUSH are covered. ")
    r = build_spec(_doc(body + "Pre-Hospitalization Medical Expenses and Post- "
                        "Hospitalization Medical Expenses: Pre-hospitalization - "
                        "treatment prior to admission of 30 days. Post-hospitalization "
                        "- treatment after discharge of 60 days. " + body, EXCLUSIONS),
                   insurer="t")
    assert r.spec.pre_hospitalisation_days.value == 30
    assert r.spec.post_hospitalisation_days.value == 60


def test_accident_section_bonus_is_not_the_health_bonus():
    # sample #15
    r = _spec("Cumulative Bonus (Section II): payable for Accidental Death or Permanent "
              "total disablement 5% for each claim-free year. ")
    assert r.spec.cumulative_bonus_rate_pct.is_missing


def test_flattened_sub_limit_table_is_not_attributed():
    # sample #32
    r = _spec("Sub-limits: a. Hernia b. Hysterectomy c. Prostate d. Stones Up to "
              "Rs.50,000 Up to Rs.65,000 Treatment for each. ")
    assert r.spec.sub_limits.value == []


# ---- regressions from the second hand check (results/v1_field_sample_v2.json) ----

def test_claim_submission_deadline_is_not_a_cover_period():
    # sample 2 #5, #30
    body = ("Room rent and in-patient hospitalisation are covered; cashless at network "
            "hospitals; day care treatment and AYUSH are covered. ")
    r = build_spec(_doc(body * 2 + "Reimbursement of Post hospitalization within 15 days "
                        "after date of discharge from hospital. ", EXCLUSIONS), insurer="t")
    assert r.spec.post_hospitalisation_days.is_missing


def test_before_and_after_in_one_sentence():
    # sample 2 #36
    body = ("Room rent and in-patient hospitalisation are covered; cashless at network "
            "hospitals; day care treatment and AYUSH are covered. ")
    r = build_spec(_doc(body * 2 + "Pre-Hospitalization Medical Expenses & Post-"
                        "Hospitalization Medical Expenses: indemnifies medical expenses "
                        "incurred 30 days immediately before hospitalization & 60 days "
                        "immediately after discharge. ", EXCLUSIONS), insurer="t")
    assert r.spec.post_hospitalisation_days.value == 60
    assert r.spec.pre_hospitalisation_days.value == 30


def test_percentage_cap_with_rupee_maximum_is_absent_with_reason():
    # sample 2 #9, #28
    r = _spec("Room Rent, Boarding, Nursing Expenses up to 2% of the sum insured subject "
              "to maximum of Rs.5000/- per day. ")
    assert r.spec.room_rent.normal_room.is_missing
    assert any("rupee maximum" in n for n in r.notes)


def test_reimbursement_only_co_pay_is_conditional():
    # sample 2 #18
    r = _spec("If the insured avails reimbursement instead of cashless, the Insured "
              "Person shall bear a Co-Payment of 20% on each and every Claim. ")
    assert r.spec.co_pay.is_missing


def test_deductible_options_table_is_not_a_product_term():
    # sample 2 #3
    r = _spec("Aggregate Deductible Options Discount offered: Rs.25,000 15% "
              "Rs.50,000 20%. ")
    assert r.spec.deductible.is_missing


def test_bonus_ceiling_is_not_the_rate():
    # sample 2 #41
    r = _spec("The accumulated No Claim Bonus shall not exceed 50% of the Sum Insured. ")
    assert r.spec.cumulative_bonus_rate_pct.is_missing
    r2 = _spec("Cumulative Bonus: 10% per annum upto 100% of Sum insured. ")
    assert r2.spec.cumulative_bonus_rate_pct.value == Decimal(10)


def test_the_bonus_rate_is_never_read_as_bonus_earned():
    # Track A's NEEDS-B (A2): the engine adds cumulative_bonus_pct to the sum
    # insured, so a wording's rate must not land there.
    r2 = _spec("Cumulative Bonus: 10% per annum upto 100% of Sum insured. ")
    assert r2.spec.cumulative_bonus_pct.is_missing
    assert "schedule" in r2.spec.cumulative_bonus_pct.extractor


def test_a_spec_written_before_the_split_still_loads():
    from bima.schemas.policy_spec import PolicySpec
    spec = _spec("Cumulative Bonus: 10% per annum upto 100% of Sum insured. ").spec
    old = spec.model_dump(mode="json")
    del old["cumulative_bonus_rate_pct"]
    loaded = PolicySpec.model_validate(old)
    assert loaded.cumulative_bonus_rate_pct.is_missing


def test_plan_or_band_dependent_sub_limit_is_skipped():
    # sample 2 #19, #42
    r = _spec("Treatment of Cataract: Up to Rs. 20,000 per eye (up to SI 4L) and Up to "
              "Rs. 30,000 above. ")
    assert r.spec.sub_limits.value == []


def test_fifteen_day_initial_wait_is_not_rounded_to_a_month():
    # sample 2 #46
    text = EXCLUSIONS.replace("within 30 days from the first policy commencement",
                              "within 15 days from the first policy commencement")
    r = build_spec(_doc(HEALTH_BODY, text), insurer="t")
    assert "initial" not in {w.kind for w in r.spec.waiting_periods.value}


# ---------------------------------------------------------------------------
# Track A's NEEDS-B (16 Nov): the waiting-period flag, the clause each
# exclusion quotes, and a readable product name.

def _excl(*pages: str) -> dict:
    spec = build_spec(_doc(HEALTH_BODY, *pages), insurer="t").spec
    return {e.code: e for e in spec.exclusions.value}


def test_waiting_period_codes_are_not_permanent():
    ex = _excl(EXCLUSIONS + "Excl10 Breach of law: expenses arising from a crime. ")
    assert [ex[c].permanent for c in ("Excl01", "Excl02", "Excl03")] == [False] * 3
    assert ex["Excl10"].permanent is True


def test_cis_table_quote_is_its_own_title_not_the_next_one():
    # CIS layout: "Title ExclNN Next title ExclMM" (Star CIS sheets).
    ex = _excl("Standard Exclusions Rest Cure, rehabilitation and respite care Excl 05 "
               "Obesity / Weight Control Excl 06 Change-of-Gender treatments Excl 07 ")
    assert ex["Excl05"].text.startswith("Rest Cure")
    assert "Obesity" not in ex["Excl05"].text
    assert ex["Excl06"].text.startswith("Obesity")
    assert ex["Excl06"].text.endswith("Excl 06")
    assert "Change-of-Gender" not in ex["Excl06"].text


def test_title_code_body_layout_keeps_the_body_and_stops_at_the_next_title():
    ex = _excl("V. Obesity/ Weight Control (Code- Excl06) Expenses related to the "
               "surgical treatment of obesity that does not fulfil all the conditions. "
               "VI. Change-of-Gender treatments (Code- Excl07) Expenses related to any "
               "treatment to change characteristics of the body. ")
    six = ex["Excl06"].text
    assert six.startswith("Obesity/ Weight Control (Code- Excl06) Expenses related")
    assert "Change-of-Gender" not in six and not six.endswith("VI.")


def test_code_after_body_layout_quotes_the_body_before_the_code():
    ex = _excl("4.1.12 Treatments received in health hydros, nature cure clinics, spas "
               "or similar establishments. (Code- Excl13) 4.1.13. Refractive Error "
               "(Code- Excl15) Expenses related to correction of eye sight. ")
    thirteen = ex["Excl13"].text
    assert thirteen.startswith("Treatments received in health hydros")
    assert thirteen.rstrip(") ").endswith("Excl13")
    assert "Refractive" not in thirteen


def test_a_hazardous_or_adventure_title_starts_at_its_first_word():
    ex = _excl("Hazardous or Adventure sports Excl 09 Breach of law Excl 10 ")
    assert ex["Excl09"].text == "Hazardous or Adventure sports Excl 09"


def test_the_last_standard_exclusion_stops_at_the_specific_exclusions_heading():
    ex = _excl("Maternity Excl 18 Specific Exclusions 16. Circumcision unless necessary. ")
    assert ex["Excl18"].text == "Maternity Excl 18"


def _named(first_page: str, file: str = "Test-Policy-Wording.pdf"):
    doc = Document(path=Path(file), doc_id="test0000", pages=[first_page + HEALTH_BODY, EXCLUSIONS])
    r = build_spec(doc, insurer="t")
    return r.spec.product_name, r.product_name_source[0]


def test_product_name_from_the_label_drops_the_uin_and_the_company():
    assert _named("Product Name: ReAssure 2.0 | Product UIN: NBHHLIP23169V012223 ") == (
        "ReAssure 2.0", "label")
    assert _named("Product Name: Corona Kavach Policy, Niva Bupa Health Insurance Co. Ltd. "
                  "| Product UIN: X ") == ("Corona Kavach Policy", "label")


def test_product_name_from_the_preamble():
    assert _named("1. Preamble This ‘Health Premia’ policy is a contract of insurance. ") == (
        "Health Premia", "preamble")


def test_product_name_from_the_file_name_without_storage_noise():
    assert _named("", "CIS_Star_Health_Assure_Insurance_Policy_V_2_380ce4ce6b.pdf") == (
        "Star Health Assure Insurance", "file-name")
    assert _named("", "care-plus----policy-terms-and-conditions-(effective-from-"
                      "september-2024).pdf") == ("Care Plus", "file-name")


def test_an_uploaded_wording_with_no_name_keeps_its_stem_and_says_so():
    assert _named("", "uploaded-wording.pdf") == ("uploaded-wording", "file-stem")


def test_a_given_product_name_wins():
    doc = _doc("Product Name: Something Else | UIN: X " + HEALTH_BODY, EXCLUSIONS)
    r = build_spec(doc, insurer="t", product_name="My Plan")
    assert r.spec.product_name == "My Plan" and r.product_name_source[0] == "given"


# ---- Excl02 lists (16 Nov; attached to the spec once Track A flips the switch)

STAR_LIST = (
    "Specified disease / procedure waiting period; A. Expenses related to the treatment of "
    "the following listed Conditions, surgeries/treatments shall be excluded until the expiry "
    "of 24 months of continuous coverage after the date of inception of the first policy with "
    "us. F. List of specific diseases/procedures; 1. Treatment of Cataract, Diseases of ENT "
    "2. Pilonidal Sinus, Umbilical Sinus, Lipoma 3. All types of Hernia and Hydrocele "
    "4. Hemorrhoids, Fissure or Fistula Excl 02 Pre-Existing Diseases (Code- Excl01) "
    "Expenses related to Gout shall be excluded. ")


def test_the_specified_list_is_read_up_to_the_next_waiting_period():
    from bima.parsing.wording_spec import specified_list
    terms, hit = specified_list(_doc(HEALTH_BODY, STAR_LIST))
    assert {"cataract", "hernia", "hydrocele", "lipoma", "fistula", "fissure",
            "haemorrhoid", "hemorrhoid", "piles"} <= set(terms)
    assert "sinusitis" not in terms          # "Pilonidal Sinus" is not sinusitis
    assert "gout" not in terms               # after the list ends
    assert hit.page == 2


def test_no_list_heading_means_no_list():
    from bima.parsing.wording_spec import specified_list
    assert specified_list(_doc(HEALTH_BODY, EXCLUSIONS)) is None


def test_the_list_is_attached_only_when_switched_on(monkeypatch):
    import bima.parsing.wording_spec as ws
    def wp(on):
        monkeypatch.setattr(ws, "ATTACH_SPECIFIED_LISTS", on)
        spec = build_spec(_doc(HEALTH_BODY, EXCLUSIONS + STAR_LIST), insurer="t").spec
        return next(w for w in spec.waiting_periods.value if w.kind == "specific_disease")
    assert wp(False).applies_to == []
    assert "hernia" in wp(True).applies_to


def test_a_condition_named_only_as_an_exception_is_not_on_the_list():
    # sample 3 #32 (16 Nov): "(other than retinal detachment)" had produced "retina".
    from bima.parsing.wording_spec import specified_list
    text = ("F. List of specific diseases/procedures; 1. Treatment of Cataract and diseases of the "
            "anterior and posterior chamber of the Eye(other than retinal detachment), Diseases of "
            "ENT 2. All types of Hernia Excl 02 Pre-Existing Diseases (Code- Excl01) ")
    terms, _ = specified_list(_doc(HEALTH_BODY, text))
    assert "cataract" in terms and "hernia" in terms
    assert "retina" not in terms


@pytest.mark.parametrize("text,amount,per", [
    ("Road Ambulance: Up to Rs. 750/- per hospitalization and Up to Rs.1,500/- per Policy Period",
     "750", "hospitalisation"),
    ("Expenses incurred on road ambulance subject to a maximum of Rs.2000/- per hospitalisation.",
     "2000", "hospitalisation"),
    ("Emergency Ambulance: Up to Rs. 2,000/- per policy period", "2000", "policy_year"),
    ("Ambulance Cover: in an emergency situation covered up to Rs.1000. 4. Maternity", "1000", "unstated"),
])
def test_ambulance_cap_and_basis(text, amount, per):
    from bima.parsing.wording_spec import ambulance_benefit
    hit = ambulance_benefit(_doc(HEALTH_BODY, text))
    assert str(hit.value.amount) == amount and hit.value.per == per and hit.page == 2


def test_ambulance_collar_is_not_an_ambulance_benefit():
    from bima.parsing.wording_spec import ambulance_benefit
    assert ambulance_benefit(_doc(HEALTH_BODY, "List I: Ambulance collar, up to Rs 500 each")) is None


# Care Heart (c7129fd19a356f30), p. 10, Specific Conditions B.1-2 (Track A's
# NEEDS-B, A1). The co-payment rate is on the schedule; the 10% is the yearly
# increase after the eldest insured turns 71.
CARE_HEART_SPECIFIC_CONDITIONS = (
    "B. Specific Conditions Specific Conditions shall be applicable only if the Specific "
    "Condition is specified to be applicable to the Insured Person in the Policy Schedule. "
    "1. The Policyholder shall bear a Co-payment per Claim (as specified in the Policy "
    "Schedule) of the final amount admitted as payable by the Company in accordance with "
    "Clause 6.1.6 and the Company's liability shall be restricted to payment of the balance "
    "amount subject to the available Sum Insured. 2. The applicable Co-payment will increase "
    "by 10% per Claim in the Policy Year following the Insured Person (or eldest Insured "
    "Person in the case of a Floater cover) attaining Age 71. ")


def test_co_pay_increase_after_an_age_is_not_a_flat_co_pay():
    r = _spec(CARE_HEART_SPECIFIC_CONDITIONS)
    assert r.spec.co_pay.is_missing
    assert any("schedule" in n for n in r.notes)


def test_an_additional_co_pay_is_a_surcharge_not_the_rate():
    # ReAssure 3.0 (e33a168ae932ad5b), p. 44: only on late intimation.
    r = _spec("In event of failure to intimate within 7 days from date of hospitalization, "
              "an additional cumulative co-payment of 10% will be levied on your final "
              "admissible amount. ")
    assert r.spec.co_pay.is_missing
    assert any("additional" in n or "increase" in n for n in r.notes)


def test_a_flat_co_pay_on_every_claim_is_still_read():
    # Arogya Sanjeevani: the unconditional 5% must survive the fix above.
    r = _spec("Each and every claim under the Policy shall be subject to a co-payment of 5% "
              "applicable to claim amount admissible and payable. ")
    cp = r.spec.co_pay.value
    assert cp.percent == Decimal(5) and cp.applies_when == "always"


# The three co-pay misreads the L6 library pass left open (lead/product,
# 27 Nov). Each quote is the wording's own text, on the page named.

CARE_SUPREME_P6 = (
    "19. Medical Practitioners: The Company offers independent Medical Practitioners "
    "empaneled within the Company's network. If the Insured Person takes medical "
    "treatment, without first consulting the independent Medical Practitioners "
    "empanelled by the Company ( other than due to Emergency), then the Insured Person "
    "will have to pay a co-payment of 10% on each and every hospitalization claim. "
    "20. Health Management Program: Designed for Insured diagnosed/ suffering from "
    "specified diseases. ")

ASPIRE_P11 = (
    "You can choose between a Standard Single Room and a Shared Room up to Sum Insured. "
    "Irrespective of the Room type you choose, ICU admission will always be paid up to "
    "Sum Insured. Note: You will have to bear additional co-payment IF treatment is "
    "taken in a higher room category than the eligible room category Category "
    "Available in the Base Plan Category Claimed for Co-Payment Percentage Shared Room "
    "Standard Single Room 10% Shared Room Deluxe/Suite Room 25% Standard Single Room "
    "Deluxe/Suite Room 15% 4.1.19. Personal Accident ")

SENIOR_FIRST_P9 = (
    "4.1. Co-payment Co-payment once chosen CAN NOT be changed. It's the percentage of "
    "admissible claim amount You would have to bear, Rest we will pay. The default "
    "co-payment in the product is 50% which You can modify to 40% or 30% or 20% at "
    "inception of the first policy. Note: a. Co-payment will NOT apply to Ambulance and "
    "Health Check-up benefits. ")


def test_a_co_pay_whose_if_is_beyond_the_old_window_is_conditional():
    # Care Supreme (0ee0258712855b18), p. 6: the "If" opens the sentence,
    # about 200 characters before "co-payment".
    r = _spec(CARE_SUPREME_P6)
    assert r.spec.co_pay.is_missing
    assert any("circumstance" in n for n in r.notes)


def test_a_room_category_co_pay_table_is_an_additional_co_pay():
    # Aspire (ecb9091c62ef48f5 p. 11, e970f2d6593535b5 p. 14): 10/15/25% only
    # when a higher room category is taken; "additional" is in the sentence
    # that leads into the table, not within 40 characters of it.
    r = _spec(ASPIRE_P11)
    assert r.spec.co_pay.is_missing
    assert any("additional" in n or "circumstance" in n for n in r.notes)


def test_the_product_default_co_pay_is_still_read():
    # Senior First (cb42f5537482f39d), p. 9: 50% is the product's default on
    # every claim; the buyer may lower it at inception, and the schedule then
    # states it. Read as the default, not dropped.
    r = _spec(SENIOR_FIRST_P9)
    cp = r.spec.co_pay.value
    assert cp.percent == Decimal(50) and cp.applies_when == "always"
