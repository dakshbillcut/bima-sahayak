"""RSLM runner (scripts/run_b3_local.py): prompts as the API arms saw them, early stop, scoring."""
from __future__ import annotations

import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("run_b3_local", ROOT / "scripts" / "run_b3_local.py")
rl = importlib.util.module_from_spec(_spec)
sys.modules["run_b3_local"] = rl
_spec.loader.exec_module(rl)


def test_prompt_module_is_the_keyword_sheet_the_api_arms_saw():
    from bima.models import deduction_a1 as now
    from bima.schemas.claim import ClaimInput
    from bima.schemas.policy_spec import PolicySpec

    pm, sha = rl.b3_prompt_module()
    assert len(sha) == 64
    assert pm.SYSTEM == now.SYSTEM and pm.PROMPT_VARIANTS == now.PROMPT_VARIANTS
    cases = rl.load_cases("test")
    with_sub = next(c for c in cases if c["spec"]["sub_limits"]["value"])
    spec = PolicySpec.model_validate(with_sub["spec"])
    claim = ClaimInput.model_validate(with_sub["claim"])
    old = pm.prompt_for("pal", spec, claim, 0)
    assert "the diagnosis mentions" in old and "cited disease group" not in old
    assert pm.describe_claim(claim) == now.describe_claim(claim)


def test_load_cases_limit_takes_first_of_each_stratum():
    cases = rl.load_cases("dev", 12)
    assert [c["stratum"] for c in cases] == ["easy"] * 4 + ["hard"] * 4 + ["medium"] * 4
    full = rl.load_cases("dev")
    assert cases[0] == next(c for c in full if c["stratum"] == "easy")


def test_fence_closed_matches_run_pal_reading():
    assert not rl.fence_closed("```python\ndef solve():\n    return 1.0\n")
    text = "```python\ndef solve():\n    return 12.5\n```"
    assert rl.fence_closed(text)
    # stopping at the closing fence gives the same parse as a reply that went on
    assert rl.parse("pal", text)[0] == rl.parse("pal", text + "\nExplanation: 99999")[0] == Decimal("12.5")


def test_score_row_hand_example():
    r = {"pred": 1000.5}
    assert rl.score_row(r, Decimal("1000.00"))["exact"] is True
    s = rl.score_row({"pred": 1002.0}, Decimal("1000.00"))
    assert s["exact"] is False and s["catastrophic"] is False and s["abs_err"] == 2.0
    assert rl.score_row({"pred": 1200.0}, Decimal("1000.00"))["catastrophic"] is True
    assert rl.score_row({"pred": 5.0}, Decimal("0.00"))["catastrophic"] is True
    assert rl.score_row({"pred": None}, Decimal("0.00"))["catastrophic"] is True


def test_parse_direct_takes_last_number():
    assert rl.parse("llm_direct", "Gross 50000. Payable: 41234.50")[0] == Decimal("41234.50")


def test_keys_cover_the_test_set_and_v1_equals_frozen_payable():
    keys = rl.load_keys()
    for c in json.loads((rl.SETS / "test.json").read_text(encoding="utf-8")):
        assert Decimal(keys[c["claim_id"]]["v1"]) == Decimal(c["payable"])


def test_v3_key_table_keeps_v1_and_v2_columns():
    v2, v3 = rl.load_keys(), rl._score_keys()
    assert v2.keys() == v3.keys()
    for cid, k in v2.items():
        assert all(v3[cid][r] == k[r] for r in rl.READINGS)
        assert {"v3", "v3_both"} <= v3[cid].keys()
