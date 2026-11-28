"""C3 finding (28 Nov 2026): specified-disease list matched by keyword v. medically.

The script computes what a medical reading would move; it changes no engine
behaviour. These tests pin the keyword/medical tests on hand-made diagnoses,
the 00093 arithmetic both ways, and that the engine itself is unchanged.
"""
from __future__ import annotations

import importlib.util
import json
from decimal import Decimal
from pathlib import Path

from bima.engine.claims import adjudicate
from bima.engine.disease_synonyms import matching
from bima.schemas.claim import ClaimInput
from bima.schemas.policy_spec import PolicySpec

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "b3_waitlist_medical_impact", ROOT / "scripts" / "b3_waitlist_medical_impact.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

LISTED = ["cataract", "hernia", "haemorrhoids", "calculus", "fibroid", "osteoarthritis"]


def _case(claim_id: str) -> dict:
    cases = json.loads((ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))
    return next(c for c in cases if c["claim_id"] == claim_id)


def test_keyword_and_medical_tests_on_hand_made_diagnoses():
    kw, med = mod.keyword_groups, mod.medical_groups
    assert kw("Cholelithiasis", LISTED) == [] and med("Cholelithiasis", LISTED) == ["calculus"]
    assert kw("Renal calculus", LISTED) == ["calculus"] == med("Renal calculus", LISTED)
    assert kw("Nephrolithiasis left", LISTED) == [] and med("Nephrolithiasis left", LISTED) == ["calculus"]
    assert med("Inguinal hernia", LISTED) == ["hernia"] == kw("Inguinal hernia", LISTED)
    assert kw("Bleeding piles", LISTED) == [] and med("Bleeding piles", LISTED) == ["haemorrhoids"]
    assert kw("Uterine leiomyoma", LISTED) == [] and med("Uterine leiomyoma", LISTED) == ["fibroid"]
    assert med("Acute appendicitis", LISTED) == [] and med("Coronary artery disease", LISTED) == []
    # only groups the policy lists count
    assert med("Cholelithiasis", ["cataract"]) == []


def test_00093_by_hand_both_readings():
    hc = mod.hand_check_00093(_case("B3-20261111-00093"))
    steps = hc["steps_keyword_reading"]
    assert steps["gross"] == "173250.00" and steps["non_payable"] == "3490.00"
    assert steps["after_non_payable"] == "169760.00" and steps["deductible"] == "50000.00"
    assert steps["payable"] == "119760.00" == hc["frozen_key"]
    assert hc["waiting_period"]["served"] == 8 and hc["waiting_period"]["months"] == 24
    assert hc["waiting_period"]["keyword_match"] == []
    assert hc["waiting_period"]["medical_match"] == ["calculus"]
    assert hc["medical_reading_payable"] == "0.00"


def test_medical_spec_is_a_copy_and_the_engine_is_unchanged():
    # Since 28 Nov 2026 (owner decision) the engine itself matches medically;
    # this script's draft count is reproduced in the superseded keyword mode.
    c = _case("B3-20261111-00093")
    spec, claim = PolicySpec.model_validate(c["spec"]), ClaimInput.model_validate(c["claim"])
    before = [list(w.applies_to) for w in spec.waiting_periods.value]
    med = mod.medical_spec(spec, claim, wait=True, sub=False)
    assert [list(w.applies_to) for w in spec.waiting_periods.value] == before
    with matching(waiting_period=False, sub_limit=False):
        assert adjudicate(spec, claim).payable_amount == Decimal("117060.00")  # L8b, keyword
        assert adjudicate(med, claim).payable_amount == 0
        assert adjudicate(med, claim).outcome.value == "repudiated"
    # The engine's own medical reading agrees with the draft's on this claim.
    assert adjudicate(spec, claim).payable_amount == 0
