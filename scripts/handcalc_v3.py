"""C3 hand calculation scored on the version-3 keys (owner decision, 28 Nov 2026).

    python scripts/handcalc_v3.py

No model is called and nothing is re-entered. The two authors' filled forms
(``tools/handcalc/results_daksh.csv``, ``results_amey.csv``) and their joint
adjudication (``tools/term_review/adjudication_notes.json``) are read with the
functions of ``scripts/import_handcalc.py`` (which writes
``results/b3_handcalc.json``; that file is not touched). **The adjudicated
figures are the reference.** The engine's answer under each reading of
``data/benchmarks/b3/keys_v3.json`` is compared with them, and so is each
person's own figure. The v1, v2_wait and v2_both rows must reproduce the
committed ``results/b3_handcalc.json``; the script stops otherwise.

The kit the two authors worked from (``scripts/build_handcalc_kit.py``, "Rule
order") listed the sum-insured cap before the deductible and the co-payment,
so on a claim whose key the wording order moves their figure is the cap-first
one; each such claim is listed with both notes' working.

Writes ``results/b3_handcalc_v3.json``. Synthetic bills.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402

KEYS = ROOT / "data" / "benchmarks" / "b3" / "keys_v3.json"
FORMS = [ROOT / "tools" / "handcalc" / "results_daksh.csv",
         ROOT / "tools" / "handcalc" / "results_amey.csv"]
ADJ = ROOT / "tools" / "term_review" / "adjudication_notes.json"
COMMITTED = ROOT / "results" / "b3_handcalc.json"
OUT = ROOT / "results" / "b3_handcalc_v3.json"
READINGS = ("v1", "v2_wait", "v2_both", "v3", "v3_both")


def _load():
    spec = importlib.util.spec_from_file_location("import_handcalc",
                                                  ROOT / "scripts" / "import_handcalc.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def answers_for(reading: str, adjudication: dict) -> dict[str, Decimal]:
    """The adjudicated answer per claim; a medical confirmation (``c3_medical``)
    replaces it for the reading it names, and for the wording-order version of
    that reading (v2_both -> v3_both, v2_wait -> v3), since it confirms the
    sub-limit rule, not the order."""
    ans = {i: Decimal(v) for i, v in adjudication["answers"].items() if v is not None}
    medical = {"v3": "v2_wait", "v3_both": "v2_both"}.get(reading, reading)
    for i, c in (adjudication.get("medical_confirmations") or {}).items():
        if c["reading"] == medical and i in ans:
            ans[i] = Decimal(c["payable"])
    return ans


def main() -> None:
    hc = _load()
    kit = json.loads((ROOT / "tools" / "handcalc" / "kit.json").read_text(encoding="utf-8"))
    ids = kit["claim_ids"]
    test = {c["claim_id"]: c for c in json.loads(
        (ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))}
    forms = {hc.name_of(f): hc.read(f) for f in FORMS}
    names = list(forms)
    adjudication = hc.adjudicate_c3(ADJ, ids, test, forms, names)
    keys = json.loads(KEYS.read_text(encoding="utf-8"))["keys"]["test"]
    committed = json.loads(COMMITTED.read_text(encoding="utf-8"))
    out: dict = {"synthetic": True, "reference": "the two authors' adjudicated figures",
                 "provenance": hc.PROVENANCE,
                 "kit_order": "sum-insured cap, then deductible, then co-payment "
                              "(scripts/build_handcalc_kit.py, 'Rule order')",
                 "keys": {"file": "data/benchmarks/b3/keys_v3.json",
                          "readings": json.loads(KEYS.read_text(encoding="utf-8"))["readings"]},
                 "claims": len(ids), "readings": {}, "reproduces": []}
    for reading in READINGS:
        key = {i: Decimal(keys[i][reading]) for i in ids}
        ans = answers_for(reading, adjudication)
        agree = [i for i in ans if abs(ans[i] - key[i]) <= hc.TOL]
        clean = [i for i in ans if i not in hc.AMBULANCE_AMBIGUITY]
        cell = {"engine_v_adjudicated": {"n": len(ans), "agree": len(agree),
                                         "ci": hc.ci(len(agree), len(ans)),
                                         "differ": sorted(set(ans) - set(agree))},
                "engine_v_adjudicated_without_flagged": {
                    "n": len(clean), "agree": sum(i in agree for i in clean),
                    "ci": hc.ci(sum(i in agree for i in clean), len(clean))},
                "checkers": {}}
        for n in names:
            answered = [i for i in ids if forms[n].get(i, {}).get("value") is not None]
            ok = [i for i in answered if abs(forms[n][i]["value"] - key[i]) <= hc.TOL]
            cell["checkers"][n] = {"n": len(answered), "agree": len(ok),
                                   "ci": hc.ci(len(ok), len(answered)),
                                   "differ": sorted(set(answered) - set(ok))}
        out["readings"][reading] = cell
        if reading in ("v2_wait", "v2_both"):
            old = committed["v2"][reading]
            mine = (cell["engine_v_adjudicated"]["agree"], cell["engine_v_adjudicated"]["n"],
                    {n: cell["checkers"][n]["agree"] for n in names})
            theirs = (old["engine_v_adjudicated"]["agree"], old["engine_v_adjudicated"]["n"],
                      {n: old["checkers"][n]["agree"] for n in names})
            if mine != theirs:
                sys.exit(f"{reading}: {mine} does not reproduce {COMMITTED.name} {theirs}; stop")
            out["reproduces"].append(reading)
        if reading == "v1":
            old = committed["adjudication"]["engine_v_adjudicated"]
            if (cell["engine_v_adjudicated"]["agree"], cell["engine_v_adjudicated"]["n"]) != (
                    old["agree"], old["n"]):
                sys.exit(f"v1 does not reproduce {COMMITTED.name}; stop")
            out["reproduces"].append("v1")
    moved = [i for i in ids if keys[i]["v3"] != keys[i]["v2_wait"]]
    out["order_moved_in_kit"] = [
        {"claim_id": i, "stratum": test[i]["stratum"], "v2_wait": keys[i]["v2_wait"],
         "v3": keys[i]["v3"], "adjudicated": adjudication["answers"][i],
         **{n: str(forms[n].get(i, {}).get("value")) for n in names},
         "notes": {n: forms[n].get(i, {}).get("notes", "") for n in names}} for i in moved]
    write_json(OUT, out, script=__file__, inputs=[*FORMS, ADJ, KEYS, COMMITTED])
    for r, c in out["readings"].items():
        e = c["engine_v_adjudicated"]
        print(f"{r:8} engine v adjudicated {e['agree']}/{e['n']} {e['ci']} differ {e['differ']}; "
              + ", ".join(f"{n} {v['agree']}/{v['n']}" for n, v in c["checkers"].items()))


if __name__ == "__main__":
    main()
