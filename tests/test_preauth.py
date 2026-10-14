"""W2 — the pre-authorisation pack.

The rule this feature lives or dies by: **every field is either filled from the
policy or the user's input, or left blank and marked "fill at hospital".
Nothing is guessed.** A pre-auth form carrying an invented policy number is
worse than a blank one, because the desk will act on it.

The second thing under test is that the expected amount agrees with V0 for the
same input. Two screens quoting different settlements for one admission would
destroy the only thing this project is selling.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.adjudication import BadRequest  # noqa: E402
from bima.api.adjudication import run as run_adjudication  # noqa: E402
from bima.api.estimate import build_expected_bill  # noqa: E402
from bima.api.preauth import CHRONIC_HISTORY, SOURCE, build_pack  # noqa: E402
from bima.api.router import dispatch  # noqa: E402

POLICY = {"sum_insured": 500000, "room_cap_pct": 1, "copay_pct": 10,
          "deductible": 0, "proportionate": True, "exclude_pharmacy": True,
          "exclude_consumables": True, "exclude_implant": True,
          "insurer": "Demo General Insurance", "policy_number": "DGI/2024/99887"}

PATIENT = {"name": "A. Kumar", "gender": "Male", "age": 54,
           "dob": "1971-03-02", "phone": "98xxxxxx10",
           "card_id": "DGI-CARD-5521", "address": "Pune"}


def pack(**over) -> dict:
    body = {
        "policy": dict(POLICY), "patient": dict(PATIENT),
        "admission": {"date": "2024-06-10", "days": 4, "icu_days": 0,
                      "room_type": "Single Private AC Room",
                      "room_rate_per_day": 5000, "planned": True},
        "procedure_cost": 150000, "procedure_name": "Appendicectomy",
        "city_tier": "tier1",
    }
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(body.get(k), dict):
            body[k] = {**body[k], **v}
        else:
            body[k] = v
    return build_pack(body)


# ------------------------------------------------- nothing is invented

def test_no_field_is_filled_with_a_value_we_were_not_given():
    """The rule. Every non-empty field must name where its value came from."""
    p = pack()
    for f in p["fields"]:
        if f["value"]:
            assert f["source"], f"{f['label']} has a value but no source"
            assert not f["fill_at_hospital"]


def test_fields_we_cannot_know_are_blank_and_marked():
    p = pack()
    by_label = {f["label"]: f for f in p["fields"]}
    for label in ("Name of hospital", "Rohini ID", "ICD-10 code",
                  "Provisional diagnosis", "Name of the treating doctor",
                  "Hospital seal including hospital ID"):
        f = by_label[label]
        assert f["value"] == "", f"{label} was filled in; we cannot know it"
        assert f["fill_at_hospital"] is True
        assert f["source"], f"{label} is blank with no explanation"


def test_a_missing_patient_detail_is_blank_not_fabricated():
    p = pack(patient={"name": "", "card_id": "", "phone": ""})
    by_label = {f["label"]: f for f in p["fields"]}
    for label in ("Name of the patient", "Insured card ID number",
                  "Contact number"):
        assert by_label[label]["value"] == ""
        assert by_label[label]["fill_at_hospital"] is True


def test_the_policy_number_comes_from_the_policy_or_stays_blank():
    filled = pack()
    by = {f["label"]: f for f in filled["fields"]}
    assert by["Policy number / name of corporate"]["value"] == "DGI/2024/99887"

    blank = pack(policy={**POLICY, "policy_number": ""})
    by2 = {f["label"]: f for f in blank["fields"]}
    assert by2["Policy number / name of corporate"]["value"] == ""
    assert by2["Policy number / name of corporate"]["fill_at_hospital"] is True


# -------------------------------------------------- the form is the form

def test_the_form_cites_the_circular_that_prescribes_it():
    """Rule 6: regulatory text comes from the primary source, with its date."""
    assert SOURCE["circular"] == "IRDA/HLT/REG/CIR/86/05/2019"
    assert SOURCE["dated"] == "2019-05-27"
    assert SOURCE["effective"] == "2019-07-01"
    assert SOURCE["url"].startswith("https://irdai.gov.in/")
    assert SOURCE["retrieved"]
    assert build_pack({
        "policy": POLICY, "procedure_cost": 100000,
        "admission": {"room_rate_per_day": 5000}})["source"] == SOURCE


def test_every_section_of_part_c_is_present():
    sections = {f["section"] for f in pack()["fields"]}
    assert sections == {
        "TPA / insurer / hospital", "Insured / patient",
        "Treating doctor (hospital fills)", "Admission and cost estimate",
        "Declarations"}


def test_the_chronic_history_list_matches_the_circular():
    """Part C names these nine by name, and each is a condition a claimant can
    later be accused of suppressing."""
    assert len(CHRONIC_HISTORY) == 9
    for named in ("Diabetes", "Hypertension", "Cancer"):
        assert named in CHRONIC_HISTORY


# --------------------------------------------- agreement with V0

def test_the_expected_amount_equals_the_engine_for_the_same_input():
    """The acceptance criterion from the plan. Two screens disagreeing about
    one admission would be fatal to the product's claim."""
    p = pack()
    bill = build_expected_bill(
        __import__("decimal").Decimal(str(p["expected"]["bill"] and 150000)),
        __import__("decimal").Decimal("5000"), 4)
    direct = run_adjudication({
        "policy": POLICY,
        "claim": {"admission_date": "2024-06-10", "discharge_date": "2024-06-14",
                  "diagnosis": "Appendicectomy", "is_pre_existing": False,
                  "is_icu": False, "room_occupied": "Single Private AC Room",
                  "room_charged_per_day": 5000, "lines": bill}})
    assert p["expected"]["policy_pays"] == pytest.approx(direct["payable"], abs=1)
    assert p["expected"]["bill"] == pytest.approx(direct["gross"], abs=1)


def test_the_expected_block_keeps_the_clause_citations():
    for step in pack()["expected"]["steps"]:
        assert step["clause_id"], f"{step['label']} has no clause"


def test_the_expected_block_carries_its_assumptions_and_disclaimer():
    e = pack()["expected"]
    assert e["assumptions"]
    assert "not an authorisation" in e["disclaimer"].lower()


# ------------------------------------------------------------- the flags

def test_a_room_above_entitlement_is_flagged_as_stop_with_the_clause():
    p = pack(admission={"room_rate_per_day": 10000})
    room = [f for f in p["flags"] if "above your entitlement" in f["title"]]
    assert room, "an over-entitlement room must be flagged"
    assert room[0]["severity"] == "stop"
    assert room[0]["clause_id"] == "4.3"
    # The flag must say the deduction is larger than the extra rent, which is
    # the whole reason the flag exists.
    assert "not the" in room[0]["detail"].lower()


def test_a_room_within_entitlement_is_not_flagged_as_a_problem():
    p = pack(admission={"room_rate_per_day": 5000})
    assert not [f for f in p["flags"]
                if f["severity"] == "stop" and "entitlement" in f["title"]]
    assert [f for f in p["flags"] if "within entitlement" in f["title"]]


def test_a_pre_existing_condition_is_flagged_with_the_exclusion_code():
    p = pack(admission={"is_pre_existing": True})
    ped = [f for f in p["flags"] if "pre-existing" in f["title"].lower()]
    assert ped and ped[0]["severity"] == "stop"
    assert ped[0]["clause_id"] == "Excl01"
    assert "non-disclosure" in ped[0]["detail"].lower()


def test_a_cost_above_the_sum_insured_is_flagged():
    p = pack(policy={**POLICY, "sum_insured": 100000},
             procedure_cost=400000)
    assert [f for f in p["flags"] if "above your sum insured" in f["title"]]


def test_a_co_pay_is_flagged_even_though_it_is_not_an_error():
    assert [f for f in pack()["flags"] if "co-payment" in f["title"]]


def test_no_co_pay_means_no_co_pay_flag():
    p = pack(policy={**POLICY, "copay_pct": 0})
    assert not [f for f in p["flags"] if "co-payment" in f["title"]]


def test_the_pack_tells_the_user_to_ask_for_part_d():
    """The circular requires the insurer to copy the authorisation letter to
    the policyholder. Almost nobody knows to ask."""
    f = [x for x in pack()["flags"] if "Part D" in x["title"]]
    assert f
    assert "ask" in f[0]["detail"].lower()


def test_every_flag_has_a_severity_the_ui_knows():
    for fl in pack(admission={"room_rate_per_day": 12000,
                              "is_pre_existing": True})["flags"]:
        assert fl["severity"] in ("stop", "warn", "info")
        assert fl["title"] and fl["detail"]


# --------------------------------------------------------- the checklist

def test_the_checklist_explains_why_each_document_is_needed():
    for item in pack()["checklist"]:
        assert item["item"] and item["why"]


def test_an_accident_adds_the_police_and_mlc_documents():
    plain = {i["item"] for i in pack()["checklist"]}
    crash = {i["item"] for i in pack(admission={"is_accident": True})["checklist"]}
    assert crash > plain
    assert any("FIR" in i for i in crash)


# --------------------------------------------------------- validation

@pytest.mark.parametrize("body,field", [
    ({"policy": {}}, "sum_insured"),
    ({"procedure_cost": 0}, "procedure_cost"),
])
def test_bad_input_is_refused_with_the_field_named(body, field):
    payload = {"policy": dict(POLICY), "procedure_cost": 150000,
               "admission": {"room_rate_per_day": 5000}}
    payload.update(body)
    with pytest.raises(BadRequest) as exc:
        build_pack(payload)
    assert field in str(exc.value)


def test_a_missing_room_rate_is_refused_rather_than_assumed():
    with pytest.raises(BadRequest, match="room_rate_per_day"):
        build_pack({"policy": POLICY, "procedure_cost": 150000,
                    "admission": {}})


def test_the_endpoint_works_and_counts_what_it_filled():
    status, body = dispatch("POST", "/api/preauth", {
        "policy": POLICY, "patient": PATIENT,
        "admission": {"date": "2024-06-10", "days": 4,
                      "room_rate_per_day": 10000,
                      "room_type": "Deluxe"},
        "procedure_cost": 150000, "procedure_name": "Appendicectomy"})
    assert status == 200
    assert body["filled_count"] > 5
    assert body["blank_count"] > 10
    assert body["filled_count"] + body["blank_count"] <= len(body["fields"])
