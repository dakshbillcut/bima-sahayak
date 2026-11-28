"""The A4 evaluation can fail, and its truth shares no code with the product.

Run on the 60 development cases, text reading (no OCR engine needed). Each
planted fault must show up in the measure built to catch it.
"""
from __future__ import annotations

import importlib.util
import random
from decimal import Decimal
from pathlib import Path

from bima.bills import lines as bill_lines
from bima.claims import audit as claim_audit
from bima.claims import settlement

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "eval_a4_claims", ROOT / "scripts" / "eval_a4_claims.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)

_CASES = None


def summary() -> dict:
    global _CASES
    if _CASES is None:
        _CASES = ev.make_cases(random.Random(ev.SEED))[: ev.N_DEV]
    return ev.summarise([ev.run_case(c, "text") for c in _CASES])


def test_the_development_set_is_clean_on_the_text_reading():
    s = summary()
    assert s["cases"] == 60
    assert s["policy_should_pay_exact"]["k"] == 60
    assert s["reconciliation_pass"]["k"] == 60
    assert s["wrongful_detection_recall"]["rate"] == 1.0
    assert s["wrongful_detection_precision"]["rate"] == 1.0
    assert s["correct_deductions_called_not_supported"]["k"] == 0
    assert s["amount_owed"]["max_abs_error"] == 0.0


def test_the_cases_carry_every_kind_of_fault():
    s = summary()
    assert s["wrongful_detection_recall"]["n"] >= 30
    assert set(s["wrongful_recall_by_kind"]) >= {
        "W_copay_rate", "W_deductible_no_basis", "W_np_medical_line",
        "W_prop_no_basis", "W_room_no_basis", "W_room_overstated"}
    assert s["unverifiable_called_unclear"]["n"] >= 8
    assert s["repudiated_by_truth"] >= 5


def test_the_truth_calculator_shares_no_code_with_the_product():
    source = (ROOT / "scripts" / "eval_a4_claims.py").read_text(encoding="utf-8")
    body = source[source.index("def settle("):source.index("def make_letter(")]
    for name in ("bima.", "adjudicate", "dispatch"):
        assert name not in body, name
    for module in ("bima.engine", "bima.personal", "bima.claims"):
        assert f"from {module}" not in source and f"import {module}" not in source


def test_it_notices_a_bill_line_under_the_wrong_head(monkeypatch):
    real = bill_lines.classify_head
    monkeypatch.setattr(bill_lines, "classify_head",
                        lambda d: "pharmacy" if "surgeon" in d.lower() else real(d))
    s = summary()
    assert s["head_accuracy_on_found_payable_lines"]["rate"] < 1.0
    assert s["policy_should_pay_exact"]["k"] < 60


def test_it_notices_a_total_line_read_as_a_charge(monkeypatch):
    monkeypatch.setattr(bill_lines, "TOTAL", bill_lines.SUBTOTAL)
    s = summary()
    assert s["reconciliation_pass"]["k"] == 0
    assert s["policy_should_pay_exact"]["k"] < 30


def test_it_notices_co_pay_deductions_going_unrecognised(monkeypatch):
    real = settlement.categorise
    monkeypatch.setattr("bima.api.claim.categorise",
                        lambda text: "other" if real(text) == "co_pay" else real(text))
    s = summary()
    assert s["wrongful_recall_by_kind"]["W_copay_rate"]["rate"] == 0.0
    assert s["wrongful_called_unclear"] > 0


def test_it_notices_an_audit_that_calls_everything_consistent(monkeypatch):
    monkeypatch.setattr(claim_audit, "TOL", Decimal("10000000"))
    s = summary()
    assert s["wrongful_detection_recall"]["rate"] < 0.5


def test_it_notices_an_audit_that_cries_wolf(monkeypatch):
    """Precision must fall when correct deductions are flagged."""
    real = claim_audit._engine_by_category

    def nothing_allowed(adj):
        out = real(adj)
        for slot in out.values():
            slot["amount"] = Decimal(0)
        return out

    monkeypatch.setattr(claim_audit, "_engine_by_category", nothing_allowed)
    s = summary()
    assert s["wrongful_detection_precision"]["rate"] < 0.8
    assert s["correct_deductions_called_not_supported"]["k"] > 0


def test_the_truth_reads_listed_conditions_medically():
    """Owner decision 28 Nov 2026: a listed condition covers its cited ICD-10
    disease group. The truth calculator matches on its own (word boundary,
    optional plural, literal substring kept), reading the published table."""
    assert ev.listed_covers("gallstone", "Cholelithiasis")
    assert ev.listed_covers("calculus", "Renal calculus")          # literal, as before
    assert ev.listed_covers("haemorrhoids", "Bleeding piles")
    assert ev.listed_covers("kidney stone", "Kidney stones")
    assert not ev.listed_covers("calculus", "Cholelithiasisx")     # word boundary
    assert not ev.listed_covers("hysterectomy", "Fibroid uterus")  # a procedure: literal only
    assert not ev.listed_covers("", "Cataract")


def test_c098_known_answer_star_net_plus_gallstones_in_the_wait():
    """C098: Star Net Plus lists 'gallstone' in its 24-month specified-disease
    wait; the claim is Cholelithiasis inside it, so the truth repudiates, 0.00."""
    case = next(c for c in ev.make_cases(random.Random(ev.SEED)) if c["id"] == "C098")
    assert case["sj"]["uin"] == "SHAHLGP21267V022021"
    assert case["t"]["diagnosis"] == "Cholelithiasis"
    wait = next(w for w in case["sj"]["waiting_periods"]["value"] if w["kind"] == "specific_disease")
    assert wait["months"] == 24 and "gallstone" in wait["applies_to"]
    assert ev.months_between(case["t"]["inception"], case["t"]["admission"]) < 24
    assert case["truth"]["repudiated"] == "specified disease"
    assert case["truth"]["pays"] == Decimal("0")
    assert case["letter"] is None
