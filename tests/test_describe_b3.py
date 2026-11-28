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


def test_sheet_says_lists_and_sub_limits_match_by_cited_disease_group():
    """Owner decision 28 Nov 2026: the sheet states the medical match, with the
    ICD-10 citations, instead of "applies when the diagnosis mentions"."""
    seen_sub = seen_wait = False
    for c in generate_cases(300, seed=2):
        text = describe_policy(c.spec)
        assert "the diagnosis mentions" not in text
        for sub in c.spec.sub_limits.value:
            if sub.name == "calculus":
                seen_sub = True
                line = next(ln for ln in text.splitlines() if ln.startswith("Sub-limit for calculus"))
                assert "cited disease group, not only by the literal word" in line and "K80 Cholelithiasis" in line
                assert "cholelithiasis" in line
        if any(w.applies_to for w in c.spec.waiting_periods.value):
            seen_wait = True
            assert "not only by the literal word" in text and "N20 Calculus of kidney and ureter" in text
    assert seen_sub and seen_wait


#: SHA-256 over every B3 test prompt (300 claims x 4 methods, ``prompt_for``
#: with variant 0) as the B3 runs of 11-12 Nov 2026 rendered them: the
#: keyword sheet of ``deduction_a1.py`` at git 3b15a9f (identical to 2d9d38c^).
#: Computed from that git version on 28 Nov 2026 before any review call.
B3_RUN_PROMPTS_SHA256 = "ba93a4922a45c833417aca6a309d7a42bd5f84be994d906ff4b2aec042948412"


def test_keyword_sheet_reproduces_the_prompts_the_b3_runs_saw():
    """New B3 arms (examiner review, 28 Nov) must see the sheet the other
    arms saw, so the keyword sheet is kept beside the medical one."""
    import json

    from bima.models.deduction_a1 import prompt_for
    from bima.schemas.claim import ClaimInput
    from bima.schemas.policy_spec import PolicySpec

    root = Path(__file__).resolve().parents[1]
    cases = json.loads((root / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))
    h = hashlib.sha256()
    for c in cases:
        s = PolicySpec.model_validate(c["spec"])
        cl = ClaimInput.model_validate(c["claim"])
        for m in ["llm_direct", "llm_cot", "llm_structured", "pal"]:
            h.update((m + "\n" + prompt_for(m, s, cl, 0, sheet="keyword_b3") + "\n---\n").encode())
    assert h.hexdigest() == B3_RUN_PROMPTS_SHA256


def test_keyword_sheet_differs_only_on_lists_and_sub_limits():
    for c in generate_cases(300, seed=2):
        new = describe_policy(c.spec).splitlines()
        old = describe_policy(c.spec, sheet="keyword_b3").splitlines()
        for sub in c.spec.sub_limits.value:
            assert any(ln.endswith(f"(applies when the diagnosis mentions '{sub.name}')") for ln in old)
        assert "not only by the literal word" not in "\n".join(old)
        same = [ln for ln in new if not ln.startswith(("Sub-limit for", "Specified-disease list"))]
        assert same == [ln for ln in old if not ln.startswith("Sub-limit for")]
    try:
        describe_policy(c.spec, sheet="nope")
    except ValueError:
        pass
    else:
        raise AssertionError("an unknown sheet must be refused")
