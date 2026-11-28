"""Version-3 keys (owner decision, 28 Nov 2026): the wording order, beside v1 and v2."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rekey = _mod("b3_rekey_order")
B3 = ROOT / "data" / "benchmarks" / "b3"
B7 = ROOT / "data" / "benchmarks" / "b7"
KV2 = {"b3": json.loads((B3 / "keys_v2.json").read_text(encoding="utf-8")),
       "b7": json.loads((B7 / "keys_v2.json").read_text(encoding="utf-8"))}
KV3 = {"b3": json.loads((B3 / "keys_v3.json").read_text(encoding="utf-8")),
       "b7": json.loads((B7 / "keys_v3.json").read_text(encoding="utf-8"))}
RD = json.loads((ROOT / "results" / "review_rd.json").read_text(encoding="utf-8"))[
    "d1_order_sensitivity_b3_b7"]


def test_v1_and_v2_in_keys_v3_are_keys_v2_exactly():
    for fam in ("b3", "b7"):
        assert KV3[fam]["supersedes"]["keys_v2"]["sha256"] == hashlib.sha256(
            (B3 if fam == "b3" else B7).joinpath("keys_v2.json").read_bytes()).hexdigest()
        for part, keys in KV2[fam]["keys"].items():
            assert set(KV3[fam]["keys"][part]) == set(keys)
            for cid, k in keys.items():
                assert {r: KV3[fam]["keys"][part][cid][r] for r in k} == k


def _moved(fam, part, new, base):
    return sorted(c for c, k in KV3[fam]["keys"][part].items() if k[new] != k[base])


def test_moved_counts_are_18_test_5_dev_20_hard_5_b7():
    assert len(_moved("b3", "test", "v3", "v2_wait")) == 18
    assert len(_moved("b3", "dev", "v3", "v2_wait")) == 5
    assert len(_moved("b3", "hard", "v3", "v2_wait")) == 20
    assert len(_moved("b7", "cases", "v3", "v2_wait")) == 5


def test_moved_claims_and_amounts_match_rds_sensitivity():
    for name, (fam, part) in rekey.FAMILY.items():
        for new, base in (("v3", "v2_wait"), ("v3_both", "v2_both")):
            rows = RD[name][base]["rows"]
            assert _moved(fam, part, new, base) == sorted(r["claim_id"] for r in rows)
            for r in rows:
                assert KV3[fam]["keys"][part][r["claim_id"]][new] == r["deductible_and_co_pay_first"]


def test_v3_never_pays_less_than_v2_and_v1_is_still_the_locked_payable():
    for fam in ("b3", "b7"):
        for keys in KV3[fam]["keys"].values():
            for k in keys.values():
                assert Decimal(k["v3"]) >= Decimal(k["v2_wait"])
                assert Decimal(k["v3_both"]) >= Decimal(k["v2_both"])
    cases = json.loads((B3 / "test.json").read_text(encoding="utf-8"))
    assert all(f"{Decimal(c['payable']):.2f}" == KV3["b3"]["keys"]["test"][c["claim_id"]]["v1"]
               for c in cases)


def test_rekey_recomputes_one_moved_and_one_unmoved_claim():
    cases = json.loads((B3 / "test.json").read_text(encoding="utf-8"))
    pick = [c for c in cases if c["claim_id"] in ("B3-20261111-00038", "B3-20261111-00000")]
    keys, moved = rekey.rekey(pick)
    for cid, k in keys.items():
        assert k == KV3["b3"]["keys"]["test"][cid]
    assert [m["claim_id"] for m in moved] == ["B3-20261111-00038"]
    assert moved[0]["v3"] == "199330.00" and moved[0]["v2_wait"] == "183000.00"
