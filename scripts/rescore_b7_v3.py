"""B7 re-scored offline on the version-3 keys: the wording order (owner, 28 Nov 2026).

    python scripts/rescore_b7_v3.py

No reading is repeated and no model is called. The stored readings
``runs/b7/<arm>.rows.jsonl`` (checked against ``runs/b7/SHA256SUMS``) go
through B7's end-to-end scorer exactly as in ``scripts/rescore_b7_medical.py``
(frozen-key semantics, heads as stored and as re-classified today), in five
readings: ``v1``, ``v2_wait`` and ``v2_both`` in the cap-first order, which
must reproduce ``results/b7_rescore_medical.json`` cell by cell (the script
stops otherwise), and ``v3`` and ``v3_both`` in the wording order (deductible
and co-payment on the admissible amount, then the sum-insured cap). B7's
reference is the engine on the true lines, so a reading moves both sides; the
reference must move on exactly the cases ``data/benchmarks/b7/keys_v3.json``
moves, to the same amounts.

Letters v2 were priced by the keyword engine in the cap-first order and are not
re-priced: their deductions and wrongful labels stay as built, and the cases
whose letter no longer matches the reference are listed. Synthetic bills and
letters.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import CAP_FIRST, WORDING, stage_order  # noqa: E402
from bima.engine.disease_synonyms import matching  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402

OUT = ROOT / "results" / "b7_rescore_v3.json"
KEYS = ROOT / "data" / "benchmarks" / "b7" / "keys_v3.json"
COMMITTED = ROOT / "results" / "b7_rescore_medical.json"
READINGS = {"v1": (CAP_FIRST, False, False), "v2_wait": (CAP_FIRST, True, False),
            "v2_both": (CAP_FIRST, True, True), "v3": (WORDING, True, False),
            "v3_both": (WORDING, True, True)}

#: Each reading's comparison reading (what it changes relative to).
BASE = {"v2_wait": "v1", "v2_both": "v1", "v3": "v2_wait", "v3_both": "v2_both"}


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    med = _load("rescore_b7_medical")
    sums = med.check_sums(ROOT / "runs" / "b7")
    rescore = med._load("rescore_b7_heads")
    b7 = rescore.b7
    ex = med._load("rescore_b7_excluding")
    b7.PolicySpec = ex.FrozenKeySpec
    frozen = ex.FrozenKeySpec.model_validate
    cases = {c["claim_id"]: c for c in json.loads(b7.CASES.read_text(encoding="utf-8"))}
    letters = json.loads(b7.LETTERS_V2.read_text(encoding="utf-8"))["letters"]
    kv3 = json.loads(KEYS.read_text(encoding="utf-8"))["keys"]["cases"]
    committed = json.loads(COMMITTED.read_text(encoding="utf-8"))
    out: dict = {"synthetic": True, "letters": "v2 (priced by the keyword engine, cap first; "
                 "not re-priced)", "main_reading": "v3",
                 "semantics": "frozen keys (ambulance as before L8(b)); only the stage order "
                              "and the match change",
                 "readings": json.loads(KEYS.read_text(encoding="utf-8"))["readings"],
                 "runs_sha256": sums,
                 "moved_cases_v3": sorted(k for k, v in kv3.items() if v["v3"] != v["v2_wait"]),
                 "letters_consistent_with_reference": {}, "arms": {}, "reproduces": {}}
    for reading, (order, w, s) in READINGS.items():
        ok = []
        with stage_order(order), matching(waiting_period=w, sub_limit=s):
            for k, case in cases.items():
                claim = ClaimInput.model_validate(case["claim"])
                ref = b7.engine_on(frozen(case["spec"]), claim, b7.true_lines(claim))[1]
                if abs(Decimal(str(letters[k]["correct_payable"])) - ref.payable_amount) <= 1:
                    ok.append(k)
        out["letters_consistent_with_reference"][reading] = {
            "k": len(ok), "n": len(cases), "inconsistent": sorted(set(cases) - set(ok))}
    for arm in med.ARMS:
        for mode in ("stored", "current"):
            cell = {}
            for reading, (order, w, s) in READINGS.items():
                with stage_order(order), matching(waiting_period=w, sub_limit=s):
                    cell[reading] = med.score(b7, rescore, cases, letters, arm, mode, frozen)
            for reading, base in BASE.items():
                r0, r1 = cell[base]["refs"], cell[reading]["refs"]
                changed = sorted(k for k in r0 if r0[k] != r1[k])
                moved = sorted(k for k, v in kv3.items() if v[reading] != v[base])
                # Where B7's reference (the engine on the audit's conversion of
                # the true lines) already differs from the key in the base
                # reading, the order need not move it; everywhere else it must
                # move exactly with the key, to the same amount.
                want = [k for k in moved if r0[k] == kv3[k][base]]
                if (not set(want) <= set(changed) <= set(moved)
                        or any(r1[k] != kv3[k][reading] for k in want)):
                    sys.exit(f"{reading}: B7 reference moves on {changed}, keys_v3 on {moved}; stop")
                out.setdefault("reference_v_keys", {})[reading] = {
                    "keys_move": moved, "reference_moves": changed,
                    "reference_differs_from_key_already_in_base": sorted(set(moved) - set(want)),
                    "base": base}
            for reading in cell:
                cell[reading].pop("refs")
            for reading in ("v3", "v3_both"):
                base = BASE[reading]
                cell[reading]["readings_now_exact"] = sorted(
                    f"{c}/{q}" for c, q in cell[reading]["_exact"] - cell[base]["_exact"])
                cell[reading]["readings_no_longer_exact"] = sorted(
                    f"{c}/{q}" for c, q in cell[base]["_exact"] - cell[reading]["_exact"])
            for reading in cell:
                cell[reading].pop("_exact")
            old = committed["arms"][arm][mode]
            for reading in ("v1", "v2_wait", "v2_both"):
                mine = {k: v for k, v in cell[reading].items()
                        if k not in ("readings_now_exact", "readings_no_longer_exact")}
                theirs = {k: v for k, v in old[reading].items()
                          if k not in ("readings_now_exact", "readings_no_longer_exact",
                                       "reproduces")}
                if json.loads(json.dumps(mine)) != theirs:
                    sys.exit(f"{arm} {mode} {reading}: does not reproduce {COMMITTED.name}; stop")
            out["reproduces"][f"{arm}/{mode}"] = ["v1", "v2_wait", "v2_both"]
            out["arms"].setdefault(arm, {})[mode] = cell
            print(f"{arm:18} {mode:8} " + "  ".join(
                f"{r} pay {c['payable_exact']['k']}/{c['payable_exact']['n']} "
                f"F1 {c['wrongful']['f1']} ({c['wrongful']['tp']}/{c['wrongful']['fp']}/"
                f"{c['wrongful']['fn']})" for r, c in cell.items() if r in ("v2_wait", "v3")),
                flush=True)
    write_json(OUT, out, script=__file__, seed=med.SEED,
               inputs=[KEYS, COMMITTED, b7.CASES, b7.LETTERS_V2,
                       ROOT / "runs" / "b7" / "SHA256SUMS"])


if __name__ == "__main__":
    main()
