"""Known-answer tests for eligibility facts (entry ages, sum-insured options,
maternity) read from wordings for A1's filter_eligible. Sentences are taken
from wordings in the library, with the doc_id they came from."""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from bima.parsing.eligibility import entry_ages, maternity, sum_insured_options
from bima.parsing.wording_spec import Document, build_spec
from bima.schemas.policy_spec import AgeBound, LimitBasis, PolicySpec

#: Enough health machinery for ``classify`` to read the document as health.
HEALTH_BODY = (
    "In-patient hospitalisation expenses are covered. Pre-hospitalisation "
    "medical expenses incurred up to 60 days before admission and "
    "post-hospitalisation expenses up to 90 days after discharge are covered. "
    "Day care procedures are covered. AYUSH treatment is covered up to the sum "
    "insured. Cashless facility is available at network hospitals. "
    "Room rent, boarding and nursing expenses up to 1% of the sum insured per day. ")
EXCLUSIONS = (
    "Excl01 Pre-Existing Diseases: Expenses related to the treatment of a "
    "pre-existing Disease (PED) shall be excluded until the expiry of 36 months "
    "of continuous coverage after the date of inception of the first policy. ")


def _doc(*pages: str) -> Document:
    return Document(path=Path("Test-Policy-Wording.pdf"), doc_id="test0000", pages=list(pages))


def _ages(text: str) -> dict[str, tuple[int | None, str]]:
    return {k: (h.value.value, h.value.unit) for k, h in entry_ages(_doc(text)).items()}


# ------------------------------------------------------------------ entry ages


def test_adult_and_child_entry_ages_in_one_note():
    # GoActive (d3730667111a0c9e) p. 40
    got = _ages("Notes: - Entry age for Adults is 18 years - 65 Years (last birthday) and from "
                "91 days to 21 years (last birthday) for children (dependent children). ")
    assert got == {"min": (18, "years"), "max": (65, "years"),
                   "child_min": (91, "days"), "child_max": (21, "years")}


def test_no_capping_is_a_stated_absence_of_a_maximum():
    # Activ One MAX (73ff738922e11968) p. 46
    got = _ages("Product Benefit Table Minimum - 18 Years, Maximum - No capping Dependent Child "
                "(Floater / Multi Individual) - 91 Days to 25 Years Individual - minimum age of "
                "entry - 5 Years")
    assert got["min"] == (18, "years")
    assert got["max"] == (None, "years")
    assert got["child_min"] == (91, "days") and got["child_max"] == (25, "years")


def test_two_cell_table_and_no_limit():
    # Group Activ Health (d0eeff62adc29d61) p. 35
    got = _ages("Minimum Entry Age Maximum Entry Age 1 day No Limit Product Name: Group Activ Health")
    assert got == {"min": (1, "days"), "max": (None, "years")}


def test_no_minimum_or_maximum_entry_age():
    # Oriental OSSSP (9dcb37dbebc9e6d6) p. 49
    got = _ages("5.31 ENTRY AGE: There is no Minimum or Maximum entry age for new policyholders.")
    assert got == {"min": (None, "years"), "max": (None, "years")}


def test_dependent_children_range_across_an_abbreviation():
    # Activ Health (c9baf8e38cb5b530)
    got = _ages("iii. Dependent Children (upto 3) (i.e. natural or legally adopted) between the "
                "age 3 months to 25 years.")
    assert got == {"child_min": (3, "months"), "child_max": (25, "years")}


@pytest.mark.parametrize("text", [
    # a benefit's own age condition, not entry to the policy
    "b) Minimum Age at entry of the female insured is Age 18 to 45 Years, however claims can be made",
    "New Born Baby means baby born during the Policy Period and is aged between 1 day and 90 days",
    "Intending couple are married and between the age of 23 to 50 years in case of female",
    "Health check-up is provided for persons aged 18 years and above",
])
def test_age_ranges_that_are_not_entry_ages_are_ignored(text):
    assert _ages(text) == {}


def test_a_child_range_running_into_the_next_table_row_is_dropped():
    # Activ One (73ff738922e11968): "Dependent Children (upto 25 yrs) ... Waiting
    # Period: 2 years to 1 year" once read as child entry 2 to 1 years.
    assert _ages("Dependent Children (upto 25 yrs)\nSelf and Spouse\nOptional Covers\n"
                 "Reduction in Specific Disease Waiting Period: 2 years to 1 year") == {}


def test_age_bound_in_years():
    assert AgeBound(value=91, unit="days").years == Decimal("0.249")
    assert AgeBound(value=3, unit="months").years == Decimal("0.250")
    assert AgeBound(value=65).years == Decimal(65)
    assert AgeBound(value=None).no_limit and AgeBound(value=None).years is None


# ------------------------------------------------------- sum-insured options


def _si(text: str):
    r = sum_insured_options(_doc(text))
    return None if r is None else r[0]


def test_slash_list_with_l_suffix():
    # Care Freedom CIS (02d3b6d0f32c5088) p. 2
    o = _si("- Sum Insured : 2L / 3L/ 4L/ 5L/ 7L/ 10L Policy Coverage (What the policy covers?)")
    assert [int(a) for a in o.amounts] == [200000, 300000, 400000, 500000, 700000, 1000000]
    assert not o.is_range and o.min_amount == 200000 and o.max_amount == 1000000


def test_range_with_step():
    # Arogya Sanjeevani, Care (a284044647d63264) p. 2
    o = _si("Sum Insured : 50k to 10L (in multiple of 50k) Policy Coverage")
    assert o.is_range and o.step == 50000
    assert (o.min_amount, o.max_amount) == (50000, 1000000)


def test_bare_numbers_take_the_trailing_unit():
    # Oriental OSSSP (9dcb37dbebc9e6d6) p. 9
    o = _si("i(a) Sum Insured Available Individual Plan: Coverage options of ₹ 2, 3, 4, 5, 6, 7, 8, "
            "9 and 10 lakhs for fresh Policyholders.")
    assert [int(a) / 100000 for a in o.amounts] == [2, 3, 4, 5, 6, 7, 8, 9, 10]


def test_lists_for_several_plans_are_merged():
    # Heartbeat (65fa88838c14c193) pp. 38-39
    r = sum_insured_options(_doc("Silver Plan Base Sum Insured: 1Lacs, 2Lacs, 3Lacs, 4Lacs & 5Lacs per",
                                 "Gold Plan Base Sum Insured: 5Lacs, 10 Lacs & 15 Lacs"))
    o, hits = r
    assert [int(a) / 100000 for a in o.amounts] == [1, 2, 3, 4, 5, 10, 15]
    assert [h.page for h in hits] == [1, 2]


@pytest.mark.parametrize("text", [
    # The CIS premium illustration's one sum insured is not the menu.
    "Total Premium for all members of the family is Rs.32,451/-. Sum Insured available for each "
    "individual is Rs.5,00,000/-",
    # A benefit available only for some sums insured.
    "Unlimited Automatic Recharge: Available for Sum Insured - 2/3/5/7/10/20/25/50 L only",
    # One amount is not a list of options.
    "Sum Insured : Rs. 5,00,000 per family",
])
def test_not_a_sum_insured_menu(text):
    assert _si(text) is None


# ------------------------------------------------------------------ maternity


def _mat(*pages: str, excl18: bool = False):
    hits, note = maternity(_doc(*pages), excl18)
    return {k: h.value for k, h in hits.items()}, note


def test_maternity_benefit_in_the_base_cover():
    # Health Premia (1faddea2d287db36) p. 3
    got, _ = _mat("3.10 Maternity Benefit What is covered: We will indemnify the Maternity "
                  "Expenses incurred during the Policy Period.")
    assert got == {"cover": "base"}


def test_maternity_as_an_optional_benefit_with_its_wait():
    # Care Protect Plus (2c21db03e0bae8e8) p. 3
    got, _ = _mat("Optional Benefits Maternity Expenses Indemnifies the amount for the Medical "
                  "Expenses associated with Hospitalization of the Insured Person, for the "
                  "delivery of the child during the Policy Year. Note : - Waiting period : 9 months")
    assert got["cover"] == "optional" and got["waiting_months"] == 9


def test_star_delivery_expenses_with_a_percentage_cap():
    # Star Health Assure (9b577e1226bbfde5) p. 7
    got, _ = _mat("15. Delivery Expenses: Expenses for a Delivery including Delivery by Caesarean "
                  "section (including pre-natal and postnatal expenses) up to 10% of the Sum "
                  "Insured is payable. B(15)")
    assert got["cover"] == "base"
    assert got["sub_limit"].basis is LimitBasis.PCT_SUM_INSURED and got["sub_limit"].percent == 10


def test_only_the_standard_exclusion_means_excluded():
    got, note = _mat("Maternity expenses shall include a. Medical treatment expenses traceable to "
                     "childbirth.", "15. Maternity: (Code Excl18) a. Medical treatment expenses "
                     "traceable to childbirth (including complicated deliveries)", excl18=True)
    assert got == {"cover": "excluded"} and note is None


def test_a_negated_benefit_is_not_cover():
    # Group Activ Health (d0eeff62adc29d61) p. 17
    got, _ = _mat("Note: Maternity Expenses incurred for delivery of a child under this benefit "
                  "will not be covered.", "Maternity (Code-Excl18)", excl18=True)
    assert got == {"cover": "excluded"}


def test_an_unread_mention_outside_the_exclusion_is_not_called_excluded():
    # Super Star CIS (2e00f24e049bf6df): optional covers listed by name only.
    got, note = _mat("Optional covers: Future Shield III(4) Maternity Expenses III(5) Women Care",
                     "15. Maternity Excl 18 Specific Exclusions", excl18=True)
    assert got == {} and "not determined" in note


def test_hospital_names_are_not_maternity_mentions():
    got, note = _mat("List of Hospitals where Claim will not be admitted: Nulife Hospital and "
                     "Maternity Centre, New Delhi", "15. Maternity: (Code Excl18) a. ...",
                     excl18=True)
    assert got == {"cover": "excluded"} and note is None


def test_a_maternity_limit_that_varies_by_plan_is_not_recorded():
    # Health Premia's plan table: one limit per plan.
    got, _ = _mat("Maternity Benefit We will indemnify the Maternity Expenses.",
                  "Maternity Benefit (covered for up to 2 pregnancies) Covered up to Rs 40,000 "
                  "Covered up to Rs 60,000 Covered up to Rs 1,00,000")
    assert "sub_limit" not in got


# ------------------------------------------------------- spec integration


def test_eligibility_fields_reach_the_spec_with_pages():
    r = build_spec(_doc(HEALTH_BODY + "Entry age for Adults is 18 years - 65 Years. Sum Insured : "
                        "3L / 5L / 10L. ", EXCLUSIONS), insurer="t")
    s = r.spec
    assert s.entry_age_min.value == AgeBound(value=18) and s.entry_age_min.evidence[0].page == 1
    assert s.entry_age_max.value == AgeBound(value=65)
    assert [int(a) for a in s.sum_insured_options.value.amounts] == [300000, 500000, 1000000]
    assert s.child_entry_age_min.is_missing
    assert s.maternity_cover.is_missing and s.maternity_cover.extractor == "not stated in document"
    for name in ("entry_age_min", "entry_age_max", "sum_insured_options"):
        assert name in r.fields_found


def test_a_spec_written_before_eligibility_still_loads():
    path = Path(__file__).resolve().parents[1] / "data" / "policy_specs" / "wordings"
    old = json.loads(next(iter(sorted(path.glob("*.json")))).read_text(encoding="utf-8"))
    for k in ("entry_age_min", "entry_age_max", "child_entry_age_min", "child_entry_age_max",
              "sum_insured_options", "maternity_cover", "maternity_waiting_months",
              "maternity_sub_limit"):
        old.pop(k, None)
    s = PolicySpec.model_validate(old)
    assert s.entry_age_min.is_missing and s.sum_insured_options.is_missing


# ---- fixes after the first precision sample (27 Nov; results/eligibility_facts.json)


def test_a_features_applicable_sums_insured_are_not_the_menu():
    # Activ One MAX (73ff738922e11968) p. 47
    assert _si("Option 2 - INR 25,000 10% Discount Applicable Base Sum Insured Options - INR 10 "
               "Lacs, INR 15 Lacs, INR 20 Lacs and INR 25 Lacs Base Sum Insured Options - INR 10 "
               "Lacs, INR 15 Lacs, INR 20 Lacs, INR 25 Lacs, and INR 50 Lacs Pre-Existing Disease") is None


def test_comma_and_before_the_last_option():
    o = _si("Base Sum Insured Options : INR 10 Lacs, INR 25 Lacs, and INR 50 Lacs per policy")
    assert [int(a) / 100000 for a in o.amounts] == [10, 25, 50]


def test_another_benefits_waiting_period_is_not_the_maternity_wait():
    # Heartbeat (10c99ba09f666f6d) p. 54, a benefit table
    got, _ = _mat("Maternity Benefit (covered for up to 2 pregnancies or terminations) New Born Baby "
                  "Living Organ Donor Transplant Emergency Ambulance HIV / AIDS (waiting period of 4 "
                  "years) Emergency assistance services. Maternity Benefit We will indemnify the "
                  "Maternity Expenses.")
    assert "waiting_months" not in got


def test_a_maternity_limit_by_plan_column_is_not_recorded():
    # Care (7377ec73b8a13a54) p. 5
    got, _ = _mat("Maternity Cover - We will pay up to a specified amount, for the delivery of a "
                  "child, provided that : - The delivery occurs after the completion of a waiting "
                  "period of 24 months since the r r r r r up to Rs 1 Lac up to Rs 2 Lac r r Clause 3.1.15")
    assert got["cover"] in ("base", "optional") and "sub_limit" not in got


def test_a_percentage_maternity_cap_with_a_rupee_maximum_is_not_recorded():
    # OSSSP (9dcb37dbebc9e6d6) p. 21
    got, _ = _mat("A. MATERNITY EXPENSES: The Company shall pay the Medical Expenses for delivery. "
                  "Maximum liability per delivery or termination shall be limited to upto 10% of the "
                  "Sum Insured max 2 lakhs as stated.")
    assert "sub_limit" not in got


def test_a_maternity_limit_per_policy_period():
    # Star Super Surplus Floater (dee7ad7164961f85) p. 2
    got, _ = _mat("11. Delivery Expenses: Expenses for a Delivery including Delivery by Caesarean "
                  "section up to Rs.50,000/- per policy period III(H)")
    assert got["sub_limit"].amount == 50000 and got["sub_limit"].per == "policy_year"


def test_maternity_listed_under_an_optional_benefits_heading_is_optional():
    # Care Classic CIS (e694b13914542855) pp. 4-5
    got, _ = _mat("Base Benefits 1. In-patient Care. Optional Benefits 1. Waiver of Sub-limits. "
                  "13. Air Ambulance Cover: covered Up to Rs. 5 Lacs per Policy Year. 14. Maternity & "
                  "New Born Cover: Medical Expenses for Hospitalization of Insured Person for the "
                  "delivery of a child, covered up to specified amount.")
    assert got["cover"] == "optional"
