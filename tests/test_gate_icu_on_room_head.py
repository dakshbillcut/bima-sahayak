"""An ICU stay billed on the room head: the gate's room excess must still count.

Found 28 Nov 2026 when the wording order became the engine's default: the demo
scenario ``icu_high_value`` (10 ICU days at Rs 11,000 against a Rs 10,000 ICU
limit, the stay billed as a "room" line) was flagged by gate v1 on the engine's
own answer. The engine deducts the Rs 10,000 excess whatever head the stay is
billed under; the gate capped the excess at the ICU head's total (Rs 0), so its
"least the policy can pay" was Rs 10,000 x 0.9 too high. Under the cap-first
order the sum-insured cap hid it.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.adjudication import build_claim, build_policy  # noqa: E402
from bima.engine.claims import STAGE_ORDERS, adjudicate, stage_order  # noqa: E402
from bima.eval.gate import _room_excess, gate  # noqa: E402

SCENARIO = {s["id"]: s for s in json.loads(
    (ROOT / "prototype" / "scenarios.json").read_text(encoding="utf-8"))}["icu_high_value"]


def test_the_icu_excess_billed_on_the_room_head_is_counted():
    spec, claim = build_policy(SCENARIO["policy"]), build_claim(SCENARIO["claim"])
    excess, ratio = _room_excess(spec, claim)
    assert excess == Decimal("10000")
    assert ratio < 1


@pytest.mark.parametrize("order", STAGE_ORDERS)
@pytest.mark.parametrize("version", (1, 2))
def test_the_gate_does_not_flag_the_engine_on_the_icu_scenario(order, version):
    spec, claim = build_policy(SCENARIO["policy"]), build_claim(SCENARIO["claim"])
    with stage_order(order):
        p = adjudicate(spec, claim).payable_amount
        res = gate(spec, claim, p, version=version)
    assert not res.flagged, res.violations
