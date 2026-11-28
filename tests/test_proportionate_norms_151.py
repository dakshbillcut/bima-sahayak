"""IRDAI's June 2020 norms on proportionate deductions, now held (review AREG).

Source: "Modified Guidelines on Product filing in Health Insurance Business-
Norms on Proportionate Deductions", IRDAI/HLT/REG/CIR/151/06/2020, 11 June
2020, two pages, `data/manual/irdai/regulations/Norms_on_Proportionate_
Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf` (gitignored; SHA-256
8b786b22...e938ec). Page 1 holds clauses 1 to 7, page 2 clauses 8 to 10.

What these tests pin:

* clause 4 (pharmacy and consumables, implants and medical devices, and
  diagnostics may not be "associate medical expenses"): the engine default is
  unchanged, and the warning quotes the clause and states what the claim pays
  with diagnostics spared as well (review finding D2);
* clause 6 (no proportionate deduction where the hospital does not follow
  differential billing): the warning cites IRDAI's clause (D3);
* clause 7 (no proportionate deduction for ICU charges): the ICU charge is
  never scaled; an ICU stay above the ICU cap still triggers the deduction of
  the associated heads when the policy record is silent (the B3 and B7
  synthetic contracts say so, and no stored key moves), with a warning that
  quotes clause 7 and states the payable without it; a wording that carries
  the clause 7 carve-out is applied as written;
* the parser reads both from a wording: the spared heads of its "associated
  medical expenses" definition and its ICU carve-out.
"""
from __future__ import annotations

import hashlib
import re
from decimal import Decimal
from pathlib import Path

import pytest

from bima.engine import claims as engine
from bima.engine.claims import adjudicate
from bima.eval.gate import gate
from bima.parsing.wording_spec import Document, build_spec
from bima.schemas.build import sourced
from bima.schemas.claim import ChargeHead
from bima.schemas.policy_spec import Limit, LimitBasis

from .test_claims_engine import line, make_claim, make_spec
from .test_engine_icu import icu_claim, icu_spec

ROOT = Path(__file__).resolve().parents[1]
CIRCULAR = (ROOT / "data" / "manual" / "irdai" / "regulations"
            / "Norms_on_Proportionate_Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf")
SHA256 = "8b786b22ae9d0526a66a8748bb169240ad4eaf1dd6d7dd9279c146e0bbe938ec"


def _norm(text: str) -> str:
    text = text.replace("‘", "'").replace("’", "'")
    return re.sub(r"\s+", " ", text).strip()


# ------------------------------------------------------------ the circular


@pytest.fixture(scope="module")
def circular_pages() -> list[str]:
    if not CIRCULAR.exists():
        pytest.skip("circular not on disk (gitignored; see SOURCES.txt)")
    assert hashlib.sha256(CIRCULAR.read_bytes()).hexdigest() == SHA256
    pymupdf = pytest.importorskip("pymupdf")
    with pymupdf.open(CIRCULAR) as doc:
        return [_norm(p.get_text()) for p in doc]


def test_the_quotes_the_engine_uses_are_in_the_circular_on_the_pages_cited(circular_pages):
    assert len(circular_pages) == 2
    page1, page2 = circular_pages
    for quote in (engine.IRDAI_151_CLAUSE_4, engine.IRDAI_151_CLAUSE_6,
                  engine.IRDAI_151_CLAUSE_7):
        assert _norm(quote) in page1, quote
    assert "Ref: IRDAI/ HLT / REG / CIR/ 151 / 06 /2020" in page1
    # Clause 8, the dates the norms apply from (the text layer reads "01st"
    # as "O 1st"; the printed page says 01st).
    assert "products filed as per Guidelines on Product Filing in Health Insurance" in page2
    assert "October, 2020" in page2 and "April, 2021" in page2


# ------------------------------------------------------- clause 7: ICU


def _icu_carve_out(value: bool):
    """A policy record whose wording says whether an ICU stay is scaled."""
    spec = icu_spec()
    room = spec.room_rent.model_copy(update={
        "proportionate_deduction_on_icu_stay": sourced(value, page=4, clause_id="4.4")})
    return spec.model_copy(update={"room_rent": room})


def test_the_icu_charge_itself_is_never_scaled():
    """A ward stay above its cap whose bill also carries an ICU line.

    ward cap      1% of 5,00,000              = 5,000 a day
    excess        (10,000 - 5,000) x 4        = 20,000
    ratio         5,000 / 10,000              = 0.5
    proportionate doctor 60,000 x 0.5         = 30,000 (the ICU's 20,000 is not scaled)
    payable       1,20,000 - 20,000 - 30,000  = 70,000
    """
    claim = make_claim([line("Ward 4 days", ChargeHead.ROOM, "40000"),
                        line("ICU 1 day", ChargeHead.ICU, "20000"),
                        line("Surgeon", ChargeHead.DOCTOR, "60000")],
                       room_rate_charged=Decimal("10000"))
    r = adjudicate(icu_spec(), claim)
    cut = next(s for s in r.steps if s.rule_id == "room_rent_proportionate")
    assert cut.amount == Decimal("30000.00")
    assert "icu" not in cut.explanation.split("exempt:")[0]
    assert r.payable_amount == Decimal("70000.00")


def test_an_icu_stay_on_a_silent_policy_keeps_the_deduction_and_quotes_clause_7():
    """The ICU-only stay of test_engine_icu: unchanged at 1,00,000.02. Without
    the proportionate deduction it would pay 1,35,000 - 15,000 = 1,20,000."""
    r = adjudicate(icu_spec(), icu_claim("15000"))
    assert r.payable_amount == Decimal("100000.02")
    warn = [w for w in r.warnings if "clause 7" in w]
    assert len(warn) == 1, r.warnings
    assert "p. 1" in warn[0] and "151/06/2020" in warn[0]
    assert "Rs 120,000.00 instead of Rs 100,000.02" in warn[0] and "Rs 19,999.98" in warn[0]
    assert "clause 8" in warn[0] and "superseded" in warn[0]


def test_a_wording_with_the_icu_carve_out_has_no_proportionate_deduction():
    r = adjudicate(_icu_carve_out(False), icu_claim("15000"))
    assert [s.rule_id for s in r.steps] == ["room_rent_cap"]
    assert r.payable_amount == Decimal("120000.00")
    assert [w for w in r.warnings if "clause 7" in w and "19,999.98" in w]


def test_a_wording_that_keeps_the_icu_deduction_is_applied_without_the_warning():
    r = adjudicate(_icu_carve_out(True), icu_claim("15000"))
    assert r.payable_amount == Decimal("100000.02")
    assert not [w for w in r.warnings if "clause 7" in w]


def test_the_icu_carve_out_does_not_touch_a_ward_stay():
    claim = make_claim([line("Ward 4 days", ChargeHead.ROOM, "40000"),
                        line("Surgeon", ChargeHead.DOCTOR, "60000")],
                       room_rate_charged=Decimal("10000"))
    assert (adjudicate(_icu_carve_out(False), claim).payable_amount
            == adjudicate(icu_spec(), claim).payable_amount == Decimal("50000.00"))


def test_gate_v2_follows_the_wording_on_an_icu_stay():
    spec = _icu_carve_out(False)
    claim = icu_claim("15000")
    assert not gate(spec, claim, Decimal("120000.00"), version=2).flagged
    assert gate(spec, claim, Decimal("100000.02"), version=2).flagged
    # A silent policy: v2 mirrors the engine, as before.
    assert not gate(icu_spec(), claim, Decimal("100000.02"), version=2).flagged


# ------------------------------------------- clause 4: the spared heads (D2)


def _d2_claim(with_investigation: bool = True):
    lines = [line("Room 4 days", ChargeHead.ROOM, "40000"),
             line("Surgeon", ChargeHead.DOCTOR, "60000"),
             line("Drugs", ChargeHead.PHARMACY, "20000")]
    if with_investigation:
        lines.append(line("MRI", ChargeHead.INVESTIGATION, "10000"))
    return make_claim(lines, room_rate_charged=Decimal("10000"), room_days=4)


def _d2_spec():
    return make_spec(room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("5000"),
                                      per="day"),
                     proportionate=True, exempt_heads=None)


def test_unstated_spared_heads_keep_the_default_and_give_the_clause_4_figure():
    """Default spares pharmacy, consumables, implants, ambulance.
    scaled   doctor 60,000 + MRI 10,000 = 70,000 x 0.5 = 35,000
    payable  1,30,000 - 20,000 - 35,000                 = 75,000 (unchanged)
    clause 4 (diagnostics spared too): 60,000 x 0.5     = 30,000 -> 80,000
    """
    r = adjudicate(_d2_spec(), _d2_claim())
    assert r.payable_amount == Decimal("75000.00")
    warn = [w for w in r.warnings if "exempt from proportionate" in w]
    assert len(warn) == 1
    assert "clause 4, p. 1" in warn[0] and "Cost of diagnostics" in warn[0]
    assert "Rs 80,000.00 instead of Rs 75,000.00" in warn[0]
    assert "clause 8" in warn[0] and "superseded" in warn[0]


def test_without_diagnostics_on_the_bill_the_warning_gives_no_second_figure():
    r = adjudicate(_d2_spec(), _d2_claim(with_investigation=False))
    warn = [w for w in r.warnings if "exempt from proportionate" in w]
    assert len(warn) == 1 and "clause 4, p. 1" in warn[0]
    assert "would pay" not in warn[0]


def test_a_policy_that_names_its_spared_heads_gets_no_clause_4_warning():
    spec = make_spec(room_limit=Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal("5000"),
                                      per="day"),
                     proportionate=True,
                     exempt_heads=["pharmacy", "consumables", "implant", "investigation"])
    r = adjudicate(spec, _d2_claim())
    assert r.payable_amount == Decimal("80000.00")
    assert not [w for w in r.warnings if "clause 4" in w]


# ------------------------------------------- clause 6: differential billing (D3)


def test_the_differential_billing_warning_cites_irdai_clause_6():
    r = adjudicate(make_spec(room_limit=Limit(basis=LimitBasis.ABSOLUTE,
                                              amount=Decimal("5000"), per="day"),
                             proportionate=True, exempt_heads=["pharmacy"]),
                   _d2_claim())
    warn = [w for w in r.warnings if "differential billing" in w]
    assert len(warn) == 1
    assert "clause 6, p. 1" in warn[0] and "151/06/2020" in warn[0]
    assert "Oriental ART & Surrogacy Policy" in warn[0]


# ------------------------------------------------------------ the parser


HEALTH = (
    "In-patient hospitalisation expenses are covered. Pre-hospitalisation "
    "medical expenses incurred up to 60 days before admission and "
    "post-hospitalisation expenses up to 90 days after discharge are covered. "
    "Day care procedures are covered. AYUSH treatment is covered up to the sum "
    "insured. Cashless facility is available at network hospitals. "
    "Room rent, boarding and nursing expenses up to 1% of the sum insured per "
    "day. ICU charges up to 2% of the sum insured per day. "
    "If the insured is admitted in a room category higher than the one that is "
    "eligible, then the policy will pay only a proportionate deduction of the "
    "associated medical expenses. "
)
FILLER = "Claims are settled within thirty days of the last document. " * 30


def _spec(*pages: str):
    doc = Document(path=Path("Test-Policy-Wording.pdf"), doc_id="test0000", pages=list(pages))
    return build_spec(doc, insurer="test").spec


def test_parser_reads_the_spared_heads_of_the_2020_definition_and_the_icu_carve_out():
    """Aditya Birla Activ Health, p. 10, as worded."""
    spec = _spec(HEALTH, FILLER + (
        "“Associated Medical Expenses” does not include cost of pharmacy and "
        "consumables, cost of implants and medical devices and cost of diagnostics. "
        "• Proportionate deductions are not applicable for ICU charges. ") + FILLER)
    rr = spec.room_rent
    assert rr.proportionate_deduction_applies.value is True
    assert set(rr.proportionate_deduction_excluded_heads.value) == {
        "pharmacy", "consumables", "implant", "investigation"}
    ev = rr.proportionate_deduction_excluded_heads.evidence[0]
    assert ev.page == 2 and ev.clause_id == "associated_medical_expenses_definition"
    assert "cost of diagnostics" in ev.quote
    assert rr.proportionate_deduction_on_icu_stay.value is False
    assert rr.proportionate_deduction_on_icu_stay.evidence[0].page == 2


def test_parser_reads_the_circular_form_of_the_definition():
    """Care Ultimate Care, p. 11, as worded (the list follows the circular's)."""
    spec = _spec(HEALTH + FILLER + (
        "1. The following expenses shall not be part of ‘associate medical "
        "expenses’: a. Cost of pharmacy and consumables; b. Cost of implants and "
        "medical devices c. Cost of diagnostics 2. Associate Medical Expenses are not "
        "applied in respect of the hospitals which do not follow differential billing. "))
    assert set(spec.room_rent.proportionate_deduction_excluded_heads.value) == {
        "pharmacy", "consumables", "implant", "investigation"}
    assert spec.room_rent.proportionate_deduction_on_icu_stay.is_missing


def test_an_inclusive_definition_names_no_spared_heads():
    """Niva Bupa Heartbeat, p. 13: the definition lists what IS scaled,
    diagnostics and ICU charges among them, so nothing is read as spared."""
    spec = _spec(HEALTH + FILLER + (
        "12.5 Associated Medical Expenses shall include Room Rent, nursing charges for "
        "Hospitalization as an Inpatient excluding private nursing charges, Medical "
        "Practitioners' fees excluding any charges or fees for Standby Services, "
        "investigation and diagnostics procedures directly related to the current "
        "admission, operation theatre charges and Intensive Care Unit charges. "))
    assert spec.room_rent.proportionate_deduction_excluded_heads.is_missing
    assert spec.room_rent.proportionate_deduction_on_icu_stay.is_missing


def test_the_definition_never_switches_the_deduction_on():
    spec = _spec(HEALTH.split("If the insured")[0] + FILLER + (
        "Associated Medical Expenses does not include cost of pharmacy and consumables, "
        "cost of implants and medical devices, and cost of diagnostics. "))
    assert spec.room_rent.proportionate_deduction_applies.is_missing
    assert set(spec.room_rent.proportionate_deduction_excluded_heads.value) == {
        "pharmacy", "consumables", "implant", "investigation"}


def test_a_stored_spec_without_the_icu_field_loads_as_not_stated():
    spec = make_spec(room_limit=None)
    data = spec.model_dump(mode="json")
    data["room_rent"].pop("proportionate_deduction_on_icu_stay", None)
    again = type(spec).model_validate(data)
    assert again.room_rent.proportionate_deduction_on_icu_stay.is_missing


def _icu_high_value():
    import json
    return next(x for x in json.loads((ROOT / "prototype" / "scenarios.json").read_text(
        encoding="utf-8")) if x["id"] == "icu_high_value")


def test_the_icu_worked_example_says_when_a_later_stage_absorbs_the_difference():
    """prototype/scenarios.json "icu_high_value" in the cap-first order: the
    sum-insured cap binds, so the Rs 26,818.16 deduction does not change the
    Rs 427,500 payable. (The wording order is the default since the owner's
    decision of 28 Nov; the next test covers it.)"""
    from bima.api.adjudication import run
    from bima.engine.claims import stage_order
    s = _icu_high_value()
    with stage_order("cap_first"):
        out = run({"policy": s["policy"], "claim": s["claim"]})
    assert out["payable"] == 427500.0
    warn = [w for w in out["warnings"] if "clause 7" in w]
    assert len(warn) == 1 and "26,818.16" in warn[0] and "would pay the same" in warn[0]


def test_the_icu_worked_example_in_the_wording_order_states_both_payables():
    """The same claim in the default wording order: the deduction now changes the
    payable, and the clause 7 warning gives the figure without it."""
    from bima.api.adjudication import run
    s = _icu_high_value()
    out = run({"policy": s["policy"], "claim": s["claim"]})
    assert out["payable"] == 481663.66
    warn = [w for w in out["warnings"] if "clause 7" in w]
    assert len(warn) == 1 and "26,818.16" in warn[0]
    assert "500,000.00 instead of Rs 481,663.66" in warn[0]
