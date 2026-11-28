"""B7 letters v2 re-priced in the wording order with the v3 match, and every arm re-scored.

    python scripts/reprice_b7_letters_v3.py

Why: the locked letters (``data/benchmarks/b7/letters_v2.json``) were priced
cap first with the keyword match. On keys_v3 (owner decision of 28 Nov 2026:
deductible and co-payment on the admissible amount, then the sum-insured cap)
4 of 200 letters disagree with B7's reference, and the audit then calls their
correct cap-first deductions unsupported (``results/b7_rescore_v3.json``).

What: S1's procedure (``scripts/reprice_b7_letters.py``, which follows
``scripts/build_b7_letters_v2.py``: the engine on the claim after the audit's
line conversion, the same injections in order, per-case random stream seed
20261116 + case number, frozen ambulance semantics) in the wording order with
the v3 match (waiting periods by cited disease group, sub-limits literal).
Locked files are not touched; the letters go to
``data/benchmarks/b7/letters_v2_v3.json``.

Checks before use (the script stops otherwise): the procedure in the old modes
reproduces every locked letter (cap first, keyword match) and every letter of
``letters_v2_medical.json`` (cap first, medical match on both), exactly.

Then every arm is re-scored offline from the stored readings (``runs/b7``,
``SHA256SUMS`` checked) with B7's scorer (``scripts/rescore_b7_medical.py``)
in the v3 reading, stored and current heads, beside the v3 scores on the old
letters (``results/b7_rescore_v3.json``). Wrongful-deduction F1 from counts,
95% bootstrap over bills (1,000, seed 20261127). No model is called; synthetic
bills and letters.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.engine.claims import WORDING, stage_order  # noqa: E402
from bima.engine.disease_synonyms import matching  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402

B7 = ROOT / "data" / "benchmarks" / "b7"
CASES = B7 / "cases.json"
LOCKED = B7 / "letters_v2.json"
MEDICAL = B7 / "letters_v2_medical.json"
KEYS = B7 / "keys_v3.json"
NEW = B7 / "letters_v2_v3.json"
OUT = ROOT / "results" / "b7_letters_v3.json"
OLD_SCORES = ROOT / "results" / "b7_rescore_v3.json"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    rp = _load("reprice_b7_letters")
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    locked = json.loads(LOCKED.read_text(encoding="utf-8"))["letters"]
    medical_locked = json.loads(MEDICAL.read_text(encoding="utf-8"))["letters"]
    keyword = rp.reprice(cases, medical=False)
    bad = sorted(k for k in keyword if keyword[k] != locked[k])
    if bad:
        sys.exit(f"cap-first keyword re-pricing misses {len(bad)} locked letters ({bad[:5]}); stop")
    medical = rp.reprice(cases, medical=True)
    bad = sorted(k for k in medical if medical[k] != medical_locked[k])
    if bad:
        sys.exit(f"cap-first medical re-pricing misses {len(bad)} letters of "
                 f"{MEDICAL.name} ({bad[:5]}); stop")
    v3 = rp.reprice(cases, medical=True, sub_limit=False, order=WORDING)
    changed = sorted(k for k in v3 if v3[k] != locked[k])

    text = json.dumps({"seed": rp.SEED, "letters": v3,
                       "made_from": "letters_v2.json re-priced in the wording order (deductible, "
                                    "co-payment, then the sum-insured cap) with the v3 match "
                                    "(waiting periods by cited disease group, sub-limits literal) "
                                    "(scripts/reprice_b7_letters_v3.py); frozen ambulance "
                                    "semantics; synthetic"},
                      indent=1, sort_keys=True)
    NEW.write_bytes(text.encode("utf-8"))
    sha_new = hashlib.sha256(text.encode("utf-8")).hexdigest()

    resc = _load("rescore_b7_medical")
    sums = resc.check_sums(ROOT / "runs" / "b7")
    heads = resc._load("rescore_b7_heads")
    b7 = heads.b7
    ex = resc._load("rescore_b7_excluding")
    b7.PolicySpec = ex.FrozenKeySpec
    frozen = ex.FrozenKeySpec.model_validate
    by_id = {c["claim_id"]: c for c in cases}
    keys = json.loads(KEYS.read_text(encoding="utf-8"))["keys"]["cases"]
    old = json.loads(OLD_SCORES.read_text(encoding="utf-8"))["arms"]

    consistent, priced_at_key = [], []
    with stage_order(WORDING), matching(waiting_period=True, sub_limit=False):
        for k, case in by_id.items():
            claim = ClaimInput.model_validate(case["claim"])
            ref = b7.engine_on(frozen(case["spec"]), claim, b7.true_lines(claim))[1]
            if abs(Decimal(str(v3[k]["correct_payable"])) - ref.payable_amount) <= 1:
                consistent.append(k)
    for k in changed:
        if f"{float(v3[k]['correct_payable']):.2f}" == keys[k]["v3"]:
            priced_at_key.append(k)

    arms: dict = {}
    for arm in resc.ARMS:
        for mode in ("stored", "current"):
            with stage_order(WORDING), matching(waiting_period=True, sub_limit=False):
                res = resc.score(b7, heads, by_id, v3, arm, mode, frozen)
            res.pop("refs")
            res.pop("_exact")
            before = old[arm][mode]["v3"]
            arms.setdefault(arm, {})[mode] = {
                "v3_cap_first_letters": {"payable_exact": before["payable_exact"]["k"],
                                         "n": before["payable_exact"]["n"],
                                         "wrongful": before["wrongful"]},
                "v2_wait_locked_letters": {"payable_exact": old[arm][mode]["v2_wait"]
                                           ["payable_exact"]["k"],
                                           "wrongful": old[arm][mode]["v2_wait"]["wrongful"]},
                "v3_v3_letters": {"payable_exact": res["payable_exact"]["k"],
                                  "n": res["payable_exact"]["n"],
                                  "by_quality": res["payable_exact"]["by_quality"],
                                  "wrongful": res["wrongful"]}}
            w, b = res["wrongful"], before["wrongful"]
            print(f"{arm:18} {mode:8} pay {before['payable_exact']['k']} -> "
                  f"{res['payable_exact']['k']}/{res['payable_exact']['n']}  F1 {b['f1']} "
                  f"({b['tp']}/{b['fp']}/{b['fn']}) -> {w['f1']} ({w['tp']}/{w['fp']}/{w['fn']})",
                  flush=True)

    out = {"synthetic": True, "reading": "v3 (wording order; waiting periods by cited disease "
                                         "group, sub-limits literal)",
           "letters_file": NEW.relative_to(ROOT).as_posix(), "letters_sha256": sha_new,
           "locked_letters_sha256": hashlib.sha256(LOCKED.read_bytes()).hexdigest(),
           "medical_letters_sha256": hashlib.sha256(MEDICAL.read_bytes()).hexdigest(),
           "reproduces": {"letters_v2.json (cap first, keyword)": f"{len(keyword)} / {len(keyword)}",
                          "letters_v2_medical.json (cap first, medical both)":
                              f"{len(medical)} / {len(medical)}"},
           "letters_changed_by_v3": changed,
           "changed_letters_priced_at_v3_key": priced_at_key,
           "letters_consistent_with_reference_v3": {"k": len(consistent), "n": len(by_id),
                                                    "inconsistent": sorted(set(by_id) - set(consistent))},
           "summary_locked": rp._summary(locked), "summary_v3": rp._summary(v3),
           "semantics": "frozen keys (ambulance as before L8(b)); wording order; v3 match",
           "runs_sha256": sums, "arms": arms}
    write_json(OUT, out, script=__file__, seed=resc.SEED,
               inputs=[CASES, LOCKED, MEDICAL, KEYS, NEW, OLD_SCORES,
                       ROOT / "runs" / "b7" / "SHA256SUMS"])
    print(f"letters changed {changed}; consistent {len(consistent)}/{len(by_id)} -> "
          f"{OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
