"""The engine reads ``PolicySpec.exclusions`` (A0, November).

Until this slice stage 1 checked waiting periods only, so a policy that
excludes maternity paid a maternity claim in full. These are known-answer
tests: one or more per IRDAI standard code (Excl01 to Excl18), since every one
of the eighteen appears in the parsed specs
(``data/policy_specs/wordings``: 81 to 97 of 133 specs per code).

Three things are being pinned, because each is a way to get this wrong:

1. An exclusion applies only when **the policy lists it** *and* the claim's
   facts trigger it. A denial on a ground the policy does not contain is the
   insurer's commonest overreach, so "asserted but not in the policy" must not
   repudiate.
2. Excl01 to Excl03 are waiting periods. The parser marks every standard
   exclusion ``permanent=True``, so trusting that flag would bar a pre-existing
   condition for ever. The reference table's ``kind`` decides, not the flag.
3. Conditional exclusions (obesity, cosmetic surgery, refractive error) have a
   carve-out written into the standard wording. The claim can state that it is
   met; the engine never guesses that it is.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from bima.engine.claims import adjudicate, check_admissibility
from bima.engine.exclusions import RULES, find_exclusions
from bima.reference.exclusions import BY_CODE, STANDARD_EXCLUSIONS
from bima.schemas.claim import ChargeHead, Outcome
from bima.schemas.policy_spec import Exclusion, WaitingPeriod
from bima.schemas.provenance import Evidence, Sourced

from .test_claims_engine import line, make_claim, make_spec

DOC = "test0000"


def with_exclusions(spec, codes=(), specific=()):
    """Attach exclusions the way the wording parser does: one Evidence per
    entry, in the same order, ``clause_id`` equal to the code."""
    items, evidence = [], []
    for i, code in enumerate(codes):
        items.append(Exclusion(code=code, title=BY_CODE[code].title,
                               text=f"{code}) standard wording", is_standard=True,
                               permanent=True))
        evidence.append(Evidence(doc_id=DOC, page=20 + i, clause_id=code,
                                 quote=f"{code}) standard wording"))
    for title, permanent in specific:
        items.append(Exclusion(code=None, title=title, text=f"We do not cover {title}",
                               is_standard=False, permanent=permanent))
        evidence.append(Evidence(doc_id=DOC, page=40, clause_id="7.3",
                                 quote=f"We do not cover {title}"))
    spec.exclusions = Sourced(value=items, evidence=evidence or [
        Evidence(doc_id=DOC, page=7, quote="no exclusions found")])
    return spec


def claim_for(diagnosis: str, **kw):
    return make_claim(
        [line("Room 4 days", ChargeHead.ROOM, "16000"),
         line("Surgeon fee", ChargeHead.DOCTOR, "60000"),
         line("Pharmacy", ChargeHead.PHARMACY, "24000")],
        diagnosis=diagnosis, room_rate_charged=Decimal("4000"), **kw)


ALL_CODES = [e.code for e in STANDARD_EXCLUSIONS]


# --------------------------------------------------------- structural checks


def test_every_standard_code_has_a_rule_or_is_a_waiting_period():
    for exc in STANDARD_EXCLUSIONS:
        if exc.kind == "waiting_period":
            assert exc.code not in RULES, (
                f"{exc.code} is a waiting period; the waiting_periods field "
                f"decides it, not the exclusion list")
        else:
            assert exc.code in RULES, f"no trigger rule for {exc.code}"


def test_an_empty_exclusion_list_changes_nothing():
    """Every experiment spec has an empty list; their numbers must not move."""
    spec = make_spec()
    claim = claim_for("Maternity, normal delivery")
    assert check_admissibility(spec, claim) == []
    assert adjudicate(spec, claim).payable_amount == Decimal("100000.00")


# -------------------------------------------- Excl01-03: waiting, not permanent


def test_excl01_listed_as_an_exclusion_does_not_bar_a_ped_for_ever():
    """The parser writes Excl01 with permanent=True. Past the waiting period a
    pre-existing condition is payable; inside it, the waiting period repudiates
    and cites Excl01."""
    spec = with_exclusions(
        make_spec(waiting_periods=[WaitingPeriod(kind="ped", months=36,
                                                 exclusion_code="Excl01")]),
        ["Excl01"])
    past = claim_for("Type 2 diabetes complication", is_pre_existing=True)
    assert adjudicate(spec, past).payable_amount == Decimal("100000.00")

    inside = claim_for("Type 2 diabetes complication", is_pre_existing=True,
                       policy_inception=date(2023, 1, 1))
    grounds = check_admissibility(spec, inside)
    assert len(grounds) == 1 and grounds[0].startswith("Excl01:")


def test_excl02_listed_as_an_exclusion_is_decided_by_its_waiting_period():
    spec = with_exclusions(
        make_spec(waiting_periods=[WaitingPeriod(
            kind="specific_disease", months=24, applies_to=["cataract"],
            exclusion_code="Excl02")]),
        ["Excl02"])
    assert adjudicate(spec, claim_for("Cataract surgery")).outcome is Outcome.PAYABLE
    inside = claim_for("Cataract surgery", policy_inception=date(2023, 6, 1))
    assert check_admissibility(spec, inside)[0].startswith("Excl02:")


def test_excl03_listed_as_an_exclusion_is_decided_by_its_waiting_period():
    spec = with_exclusions(
        make_spec(waiting_periods=[WaitingPeriod(kind="initial", months=1,
                                                 exclusion_code="Excl03")]),
        ["Excl03"])
    assert adjudicate(spec, claim_for("Dengue fever")).outcome is Outcome.PAYABLE
    inside = claim_for("Dengue fever", policy_inception=date(2024, 5, 20))
    assert check_admissibility(spec, inside)[0].startswith("Excl03:")


# ------------------------------------ permanent exclusions found in the diagnosis

DIAGNOSIS_TRIGGERS = [
    ("Excl05", "Admission for rest cure and custodial care"),
    ("Excl06", "Bariatric surgery for morbid obesity"),
    ("Excl07", "Gender reassignment surgery"),
    ("Excl08", "Cosmetic rhinoplasty"),
    ("Excl12", "Alcohol withdrawal syndrome"),
    ("Excl13", "Naturopathy treatment at a nature cure clinic"),
    ("Excl15", "LASIK for refractive error"),
    ("Excl17", "IVF cycle for primary infertility"),
    ("Excl18", "Maternity, normal delivery"),
]


@pytest.mark.parametrize("code,diagnosis", DIAGNOSIS_TRIGGERS)
def test_a_listed_exclusion_repudiates_and_cites_its_clause(code, diagnosis):
    spec = with_exclusions(make_spec(), ALL_CODES)
    result = adjudicate(spec, claim_for(diagnosis))
    assert result.outcome is Outcome.REPUDIATED
    assert result.payable_amount == 0
    [ground] = result.repudiation_grounds
    assert ground.startswith(f"{code}: ")
    assert BY_CODE[code].title in ground
    # The clause: the code as printed, and the page the parser found it on.
    page = 20 + ALL_CODES.index(code)
    assert f"clause {code}, page {page}" in ground


@pytest.mark.parametrize("code,diagnosis", DIAGNOSIS_TRIGGERS)
def test_the_same_claim_is_paid_when_the_policy_does_not_list_the_exclusion(
        code, diagnosis):
    spec = with_exclusions(make_spec(), [c for c in ALL_CODES if c != code])
    assert adjudicate(spec, claim_for(diagnosis)).payable_amount == Decimal("100000.00")


def test_an_ordinary_diagnosis_is_untouched_by_all_eighteen():
    spec = with_exclusions(make_spec(), ALL_CODES)
    for diagnosis in ("Laparoscopic cholecystectomy", "Dengue fever",
                      "Total knee replacement", "Acute myocardial infarction",
                      "Planned surgery, private room",
                      "Spinal fusion", "Respiratory failure"):
        assert check_admissibility(spec, claim_for(diagnosis)) == [], diagnosis


# --------------------------------- exclusions that need a fact, not a keyword

FACT_ONLY = ["Excl04", "Excl09", "Excl10", "Excl11", "Excl16"]


@pytest.mark.parametrize("code", FACT_ONLY)
def test_a_fact_based_exclusion_applies_only_when_the_fact_is_stated(code):
    """Whether an admission was 'primarily for evaluation', or the insured was
    a professional in a hazardous sport, is a fact about the case. No diagnosis
    string establishes it, so the engine needs it asserted."""
    spec = with_exclusions(make_spec(), ALL_CODES)
    plain = claim_for("Fracture of the femur")
    assert check_admissibility(spec, plain) == []

    asserted = claim_for("Fracture of the femur", asserted_exclusions=[code])
    result = adjudicate(spec, asserted)
    assert result.outcome is Outcome.REPUDIATED
    assert result.repudiation_grounds[0].startswith(f"{code}: ")
    assert "stated as a fact of this claim" in result.repudiation_grounds[0]


def test_an_exclusion_the_policy_does_not_contain_cannot_repudiate():
    """Asserting Excl09 against a policy that does not list it pays the claim
    and says why, in a warning. This is the insurer's commonest overreach."""
    spec = with_exclusions(make_spec(), ["Excl04"])
    result = adjudicate(spec, claim_for("Fracture of the femur",
                                        asserted_exclusions=["Excl09"]))
    assert result.payable_amount == Decimal("100000.00")
    assert any("Excl09" in w and "does not list" in w for w in result.warnings)


# ------------------------------------------------- the carve-outs in the wording


def test_excl08_does_not_apply_to_reconstruction_after_an_accident():
    spec = with_exclusions(make_spec(), ["Excl08"])
    claim = claim_for("Plastic surgery, facial reconstruction", is_accident=True)
    assert adjudicate(spec, claim).payable_amount == Decimal("100000.00")


@pytest.mark.parametrize("code,diagnosis", [
    ("Excl06", "Bariatric surgery for morbid obesity"),
    ("Excl08", "Plastic surgery after burns"),
    ("Excl15", "LASIK for refractive error"),
    ("Excl18", "Maternity, normal delivery"),
])
def test_a_stated_exception_lifts_a_conditional_exclusion(code, diagnosis):
    """BMI above 40, burns reconstruction, 7.5 dioptres or more, a maternity
    add-on on the schedule: each is the claimant's fact to state."""
    spec = with_exclusions(make_spec(), ALL_CODES)
    refused = adjudicate(spec, claim_for(diagnosis))
    assert refused.outcome is Outcome.REPUDIATED
    assert "unless" in refused.repudiation_grounds[0].lower()

    allowed = adjudicate(spec, claim_for(diagnosis, exclusion_exceptions=[code]))
    assert allowed.payable_amount == Decimal("100000.00")


def test_excl18_never_catches_an_ectopic_pregnancy():
    """The standard wording carves it out by name."""
    spec = with_exclusions(make_spec(), ["Excl18"])
    assert check_admissibility(spec, claim_for("Ruptured ectopic pregnancy")) == []


def test_excl18_gives_way_to_a_maternity_waiting_period():
    """A maternity waiting period means the product covers maternity after it.
    The waiting period then decides, and cites Excl18 itself while it runs."""
    spec = with_exclusions(
        make_spec(waiting_periods=[WaitingPeriod(kind="maternity", months=24)]),
        ["Excl18"])
    served = claim_for("Maternity, normal delivery")
    assert adjudicate(spec, served).payable_amount == Decimal("100000.00")

    inside = claim_for("Maternity, normal delivery", policy_inception=date(2023, 6, 1))
    grounds = check_admissibility(spec, inside)
    assert len(grounds) == 1 and "waiting period" in grounds[0]


# ---------------------------------------------- Excl14: a line, not the claim


def test_excl14_removes_the_line_and_cites_the_policy_clause():
    """Dietary supplements are disallowed line by line; the rest of the claim
    stands. 100,000 billed, 3,500 of supplements -> 96,500 payable."""
    spec = with_exclusions(make_spec(), ALL_CODES)
    claim = make_claim([
        line("Room 4 days", ChargeHead.ROOM, "16000"),
        line("Surgeon fee", ChargeHead.DOCTOR, "60000"),
        line("Pharmacy", ChargeHead.PHARMACY, "20500"),
        line("Protein supplement", ChargeHead.PHARMACY, "3500",
             is_non_payable=True, non_payable_reason="Excl14"),
    ], diagnosis="Laparoscopic cholecystectomy", room_rate_charged=Decimal("4000"))
    result = adjudicate(spec, claim)
    assert result.payable_amount == Decimal("96500.00")
    [step] = result.steps
    assert step.rule_id == "policy_exclusion:Excl14"
    assert step.amount == Decimal("3500.00")
    assert step.clause_id == "Excl14"
    assert step.page == 20 + ALL_CODES.index("Excl14")


def test_excl14_on_a_line_is_still_deducted_but_flagged_when_the_policy_is_silent():
    spec = with_exclusions(make_spec(), ["Excl04"])
    claim = make_claim([
        line("Surgeon fee", ChargeHead.DOCTOR, "60000"),
        line("Vitamin tonic", ChargeHead.PHARMACY, "500",
             is_non_payable=True, non_payable_reason="Excl14"),
    ], diagnosis="Hernia repair")
    result = adjudicate(spec, claim)
    assert result.payable_amount == Decimal("60000.00")
    assert any("Excl14" in w and "does not list" in w for w in result.warnings)


def test_ordinary_non_payable_lines_still_cite_the_irdai_circular():
    """The trail for the existing non-payable step must not change."""
    spec = with_exclusions(make_spec(), ALL_CODES)
    claim = make_claim([
        line("Surgeon fee", ChargeHead.DOCTOR, "60000"),
        line("Gloves", ChargeHead.CONSUMABLES, "400",
             is_non_payable=True, non_payable_reason="irdai_annexure_i"),
    ], diagnosis="Hernia repair")
    [step] = adjudicate(spec, claim).steps
    assert step.rule_id == "non_payable_items"
    # The 2020 list, marked as superseded (owner decision L8(d), 26 Nov 2026;
    # docs/REGULATORY_FINDINGS.md): the 2024 Master Circular on Health
    # Insurance Business carries no list of its own.
    assert step.clause_id == "IRDAI/HLT/REG/CIR/193/07/2020 Annexure I (2020; superseded 2024, no list in the 2024 circular)"


# -------------------------------------------- product-specific exclusions


def test_a_permanent_specific_exclusion_matches_on_its_title():
    spec = with_exclusions(make_spec(), [], specific=[("Dental treatment", True)])
    result = adjudicate(spec, claim_for("Dental treatment, root canal"))
    assert result.outcome is Outcome.REPUDIATED
    assert "Dental treatment" in result.repudiation_grounds[0]
    assert "clause 7.3, page 40" in result.repudiation_grounds[0]
    assert adjudicate(spec, claim_for("Hernia repair")).outcome is Outcome.PAYABLE


def test_a_time_bound_specific_exclusion_is_not_applied_and_says_so():
    """The schema has no duration for a non-permanent specific exclusion, so
    the engine cannot tell whether it has expired. It pays and warns rather
    than repudiate on a term it cannot evaluate."""
    spec = with_exclusions(make_spec(), [], specific=[("Dental treatment", False)])
    result = adjudicate(spec, claim_for("Dental treatment, root canal"))
    assert result.payable_amount == Decimal("100000.00")
    assert any("Dental treatment" in w and "time-bound" in w for w in result.warnings)


# ------------------------------------------------------------ helper contract


def test_find_exclusions_reports_code_title_clause_and_trigger():
    spec = with_exclusions(make_spec(), ALL_CODES)
    hits, notes = find_exclusions(spec, claim_for("IVF cycle"))
    assert notes == []
    [hit] = hits
    assert (hit.code, hit.clause_id, hit.page) == ("Excl17", "Excl17", 36)
    assert hit.matched == "ivf"


def test_keywords_match_whole_words_only():
    """'spa' must not fire on 'spasm', nor 'ivf' on a longer token."""
    spec = with_exclusions(make_spec(), ALL_CODES)
    for diagnosis in ("Oesophageal spasm", "Hemifacial spasm, botulinum",
                      "Pneumonia in a patient with obesity"):
        hits, _ = find_exclusions(spec, claim_for(diagnosis))
        assert hits == [], diagnosis
