"""B7 letters v2 re-priced on the medical-match engine (28 Nov, S1).

Letters v2 (data/benchmarks/b7/letters_v2.json, hash-locked) were priced by
the keyword engine; 7 of 200 now disagree with B7's reference under the
medical match (results/b7_rescore_medical.json). scripts/reprice_b7_letters.py
re-prices them, with the build's own procedure (scripts/build_b7_letters_v2.py),
into a new file beside the old one.

The re-pricing is trusted only if, run with the keyword match and the frozen
ambulance semantics the letters were built under, it reproduces the locked
letters exactly.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B7 = ROOT / "data" / "benchmarks" / "b7"


def _load():
    spec = importlib.util.spec_from_file_location(
        "reprice_b7_letters", ROOT / "scripts" / "reprice_b7_letters.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cases(ids):
    cases = json.loads((B7 / "cases.json").read_text(encoding="utf-8"))
    return [c for c in cases if c["claim_id"] in ids]


def test_the_keyword_reprice_reproduces_the_locked_letters():
    m = _load()
    locked = json.loads((B7 / "letters_v2.json").read_text(encoding="utf-8"))["letters"]
    ids = {"B7-20261120-00001", "B7-20261120-00034", "B7-20261120-00145"} & set(locked)
    assert ids
    got = m.reprice(_cases(ids), medical=False)
    assert got == {k: locked[k] for k in ids}


def test_the_medical_reprice_moves_a_calculus_case_to_its_v2_key():
    m = _load()
    keys = json.loads((B7 / "keys_v2.json").read_text(encoding="utf-8"))["keys"]["cases"]
    case = "B7-20261120-00034"
    got = m.reprice(_cases({case}), medical=True)[case]
    assert f"{float(got['correct_payable']):.2f}" == keys[case]["v2_both"]
    assert keys[case]["v2_both"] != keys[case]["v1"]
