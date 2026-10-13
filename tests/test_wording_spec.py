"""Known-answer tests for the wording-to-PolicySpec extractor (V1 step 1)."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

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
    assert r.spec.cumulative_bonus_pct.is_missing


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
    assert r.spec.cumulative_bonus_pct.is_missing
    r2 = _spec("Cumulative Bonus: 10% per annum upto 100% of Sum insured. ")
    assert r2.spec.cumulative_bonus_pct.value == Decimal(10)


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
