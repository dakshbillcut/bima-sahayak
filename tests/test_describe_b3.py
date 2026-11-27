"""The A1 prompts state every term the engine uses, and October prompts do not move."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from bima.models.deduction_a1 import describe_claim, describe_policy
from bima.synth.bills import generate_corpus
from bima.synth.cases import generate_cases

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from demo_synthetic_bills import spec_for  # noqa: E402

#: Prompts for the first 40 seed-11 claims, as every October experiment saw them.
OCTOBER_PROMPTS_SHA256 = "f341c2018577cfe81c66bd4c32e0b614af4a779900a97db08ea38e344106fcc4"


def test_october_prompts_are_byte_identical():
    h = hashlib.sha256()
    for b in generate_corpus(40, seed=11, version=1):
        s = spec_for(b.sum_insured, exempt=["pharmacy", "consumables", "implant"])
        h.update((describe_policy(s) + "\n---\n" + describe_claim(b.claim)).encode())
    assert h.hexdigest() == OCTOBER_PROMPTS_SHA256


def test_every_engine_term_present_in_a_case_is_stated():
    for c in generate_cases(300, seed=2):
        text = describe_policy(c.spec) + "\n" + describe_claim(c.claim)
        for sub in c.spec.sub_limits.value:
            assert f"Sub-limit for {sub.name}" in text
        if not c.spec.cumulative_bonus_pct.is_missing:
            assert "Cumulative bonus" in text
        for e in c.spec.exclusions.value:
            assert e.code in text
        if c.claim.icu_days:
            assert f"ICU days: {c.claim.icu_days}" in text
        if c.claim.sum_insured_already_used:
            assert "already used" in text
        if c.claim.asserted_exclusions:
            assert "Excl04" in text
        cp = c.spec.co_pay
        if not cp.is_missing and cp.value.applies_when.startswith("age_above"):
            assert "only if the insured is older than 60" in text
        for w in c.spec.waiting_periods.value:
            if w.applies_to:
                assert ", ".join(w.applies_to) in text
