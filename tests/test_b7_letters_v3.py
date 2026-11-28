"""B7 letters v2 re-priced in the wording order with the v3 match (owner, 28 Nov 2026).

The locked letters (data/benchmarks/b7/letters_v2.json) were priced cap first
with the keyword match; 4 of them (00124, 00151, 00158, 00170) disagree with
B7's v3 reference. scripts/reprice_b7_letters_v3.py re-prices them with S1's
procedure (scripts/reprice_b7_letters.py) into letters_v2_v3.json, trusted
only if the same procedure in the old modes reproduces the locked letters and
letters_v2_medical.json exactly.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B7 = ROOT / "data" / "benchmarks" / "b7"
MOVED = ("B7-20261120-00124", "B7-20261120-00151", "B7-20261120-00158", "B7-20261120-00170")


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cases(ids):
    cases = json.loads((B7 / "cases.json").read_text(encoding="utf-8"))
    return [c for c in cases if c["claim_id"] in ids]


def test_the_old_modes_reproduce_the_locked_letters_on_the_moved_cases():
    m = _load("reprice_b7_letters")
    locked = json.loads((B7 / "letters_v2.json").read_text(encoding="utf-8"))["letters"]
    assert m.reprice(_cases(set(MOVED)), medical=False) == {k: locked[k] for k in MOVED}


def test_the_wording_order_prices_the_moved_cases_at_their_v3_key():
    m = _load("reprice_b7_letters")
    keys = json.loads((B7 / "keys_v3.json").read_text(encoding="utf-8"))["keys"]["cases"]
    got = m.reprice(_cases(set(MOVED)), medical=True, sub_limit=False, order="wording")
    for k in MOVED:
        assert f"{float(got[k]['correct_payable']):.2f}" == keys[k]["v3"]
        assert keys[k]["v3"] != keys[k]["v2_wait"]


def test_the_v3_letters_file_changes_only_the_moved_letters():
    locked = json.loads((B7 / "letters_v2.json").read_text(encoding="utf-8"))["letters"]
    new = json.loads((B7 / "letters_v2_v3.json").read_text(encoding="utf-8"))
    assert len(new["letters"]) == len(locked) == 200
    assert sorted(k for k in locked if new["letters"][k] != locked[k]) == list(MOVED)
