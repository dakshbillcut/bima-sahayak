"""Version-2 keys (owner decision, 28 Nov 2026): the locked keys stay, v2 sits beside them."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

from bima.schemas.claim import ClaimInput
from bima.schemas.policy_spec import PolicySpec

ROOT = Path(__file__).resolve().parents[1]


def _mod(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rekey = _mod("b3_rekey_medical")
rescore = _mod("rescore_b3_medical")
KV2 = json.loads((ROOT / "data" / "benchmarks" / "b3" / "keys_v2.json").read_text(encoding="utf-8"))
SETS = json.loads((ROOT / "results" / "b3_sets.json").read_text(encoding="utf-8"))["sets"]


def test_locked_files_are_untouched_and_v1_is_their_key():
    for part in ("dev", "test", "hard"):
        path = ROOT / "data" / "benchmarks" / "b3" / f"{part}.json"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == SETS[part]["sha256"]
        assert KV2["supersedes"][f"b3_{part}"]["sha256"] == SETS[part]["sha256"]
        cases = json.loads(path.read_text(encoding="utf-8"))
        assert {c["claim_id"]: f"{Decimal(c['payable']):.2f}" for c in cases} == \
            {k: v["v1"] for k, v in KV2["keys"][part].items()}


def test_the_five_test_claims_move_by_the_waiting_period():
    moved = sorted(k for k, v in KV2["keys"]["test"].items() if v["v2_wait"] != v["v1"])
    assert moved == ["B3-20261111-00059", "B3-20261111-00093", "B3-20261111-00097",
                     "B3-20261111-00365", "B3-20261111-00597"]
    assert all(KV2["keys"]["test"][k]["v2_wait"] == "0.00" for k in moved)
    both = sorted(k for k, v in KV2["keys"]["test"].items() if v["v2_both"] != v["v1"])
    assert both == sorted(moved + ["B3-20261111-00003", "B3-20261111-00275", "B3-20261111-00352"])
    assert KV2["keys"]["test"]["B3-20261111-00003"]["v2_both"] == "45000.00"


def test_rekey_recomputes_a_moved_and_an_unmoved_claim():
    cases = json.loads((ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))
    pick = [c for c in cases if c["claim_id"] in ("B3-20261111-00093", "B3-20261111-00003",
                                                  "B3-20261111-00000")]
    keys, moved, mismatch = rekey.rekey(pick)
    assert mismatch == []
    for cid, k in keys.items():
        assert k == KV2["keys"]["test"][cid]
    assert {m["claim_id"]: m["moved_by"] for m in moved} == {
        "B3-20261111-00093": "wait_only", "B3-20261111-00003": "sub_only"}


def test_frozen_semantics_give_an_unlimited_ambulance_benefit_when_none_is_stated():
    c = json.loads((ROOT / "data" / "benchmarks" / "b3" / "dev.json").read_text(encoding="utf-8"))[0]
    spec = PolicySpec.model_validate(c["spec"])
    assert rekey.frozen(spec).ambulance_benefit.value.basis.value == "no_limit"
    ClaimInput.model_validate(c["claim"])


def test_rescore_row_by_hand():
    row = {"pred": 119760.0, "truth": 119760.0, "exact": True, "abs_err": 0.0,
           "catastrophic": False, "claim_id": "x"}
    assert rescore.rescore_row(row, Decimal("119760.00"))["exact"]
    zero = rescore.rescore_row(row, Decimal("0.00"))
    assert not zero["exact"] and zero["catastrophic"] and zero["abs_err"] == 119760.0
    near = rescore.rescore_row({**row, "pred": 0.99}, Decimal("0.00"))
    assert near["exact"] and not near["catastrophic"]
    none = rescore.rescore_row({**row, "pred": None}, Decimal("5.00"))
    assert not none["exact"] and none["catastrophic"] and none["abs_err"] is None


def test_b7_keys_and_rescore_agree():
    kv2 = json.loads((ROOT / "data" / "benchmarks" / "b7" / "keys_v2.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "results" / "b7_benchmark.json").read_text(encoding="utf-8"))["sha256"]
    path = ROOT / "data" / "benchmarks" / "b7" / "cases.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == lock == kv2["supersedes"]["b7_cases"]["sha256"]
    moved = sorted(k for k, v in kv2["keys"]["cases"].items() if v["v2_both"] != v["v1"])
    assert len(moved) == 7
    assert all(v["v2_wait"] == v["v1"] for v in kv2["keys"]["cases"].values())
    res = json.loads((ROOT / "results" / "b7_rescore_medical.json").read_text(encoding="utf-8"))
    assert res["moved_cases"] == moved
    for arm in res["arms"].values():
        for mode in arm.values():
            assert mode["v1"]["reproduces"].startswith("results/b7_rescore_after_wordjoin_all.json")
            assert mode["v2_wait"]["payable_exact"] == mode["v1"]["payable_exact"]
