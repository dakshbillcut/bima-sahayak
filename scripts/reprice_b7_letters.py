"""B7 letters v2 re-priced on the medical-match engine, and the arms re-scored.

    python scripts/reprice_b7_letters.py

Why: letters v2 (``data/benchmarks/b7/letters_v2.json``, hash-locked) were
priced by the keyword engine. Under the medical match (owner decision, 28 Nov)
7 of 200 letters disagree with B7's reference, which added 3 false flags per
arm (HEADLINE N-B7-7, ``results/b7_rescore_medical.json``).

What: the letters are re-priced with the build's own procedure
(``scripts/build_b7_letters_v2.py``: the engine on the claim after the audit's
line conversion, the same injection types in order, per-case random stream
seed 20261116 + case number) under the frozen ambulance semantics the B7
scoring uses (``scripts/rescore_b7_excluding.py``), with the medical match on.
The locked file is not touched; the new letters go to
``data/benchmarks/b7/letters_v2_medical.json``.

Check before use: the same procedure with the keyword match must reproduce
every locked letter exactly, or the script stops.

Then every arm is re-scored offline from the stored readings (``runs/b7``,
sha256 checked) with ``scripts/rescore_b7_medical.py``'s scorer under the
medical match (v2_both), stored and current heads, and set beside the same
scores on the old letters. Wrongful-deduction F1 from counts, 95% bootstrap
over bills (1,000). No model is called; synthetic bills and letters.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import random
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.claims.audit import _claim_lines  # noqa: E402
from bima.engine.claims import CAP_FIRST, stage_order  # noqa: E402
from bima.engine.disease_synonyms import matching  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.synth.settlement import letter_for  # noqa: E402

B7 = ROOT / "data" / "benchmarks" / "b7"
CASES = B7 / "cases.json"
LOCKED = B7 / "letters_v2.json"
NEW = B7 / "letters_v2_medical.json"
OUT = ROOT / "results" / "b7_letters_v2_medical.json"
OLD_SCORES = ROOT / "results" / "b7_rescore_medical.json"
SEED = 20261116          # the build's seed (scripts/build_b7_letters_v2.py)


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_EX = _load("rescore_b7_excluding")
_B7 = _EX._module()        # run_b7_readers with frozen-key PolicySpec


def _json(x):
    if isinstance(x, dict):
        return {k: _json(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_json(v) for v in x]
    return str(x) if not isinstance(x, (str, int, float, bool, type(None))) else x


def reprice(cases: list[dict], *, medical: bool, sub_limit: bool | None = None,
            order: str = CAP_FIRST) -> dict[str, dict]:
    """Letters for these cases, priced as build_b7_letters_v2.py prices them,
    with frozen ambulance semantics, keyword or medical match.

    ``sub_limit`` (default: as ``medical``) sets the sub-limit match on its own,
    for the v3 reading (waiting periods medical, sub-limits literal). ``order``
    is the engine's stage order; the default, cap first, is the order the
    locked letters and ``letters_v2_medical.json`` were priced in (the engine's
    default became the wording order on 28 Nov 2026;
    ``scripts/reprice_b7_letters_v3.py`` prices in it)."""
    letters = {}
    sub = medical if sub_limit is None else sub_limit
    with stage_order(order), matching(waiting_period=medical, sub_limit=sub):
        for case in cases:
            spec = _EX.FrozenKeySpec.model_validate(case["spec"])
            claim = ClaimInput.model_validate(case["claim"])
            converted = claim.model_copy(update={
                "lines": _claim_lines(_B7._bill(claim, _B7.true_lines(claim)))})
            inject = [x["type"] for x in case["letter"]["injected"]]
            rng = random.Random(SEED + int(case["claim_id"].rsplit("-", 1)[1]))
            letter = _json(letter_for(spec, converted, rng, inject))
            letters[case["claim_id"]] = json.loads(json.dumps(letter))
    return letters


def _summary(letters: dict[str, dict]) -> dict:
    return {"letters": len(letters),
            "clean": sum(not v["injected"] for v in letters.values()),
            "injections": dict(Counter(x["type"] for v in letters.values()
                                       for x in v["injected"])),
            "wrongful_deductions": sum(d["wrongful"] for v in letters.values()
                                       for d in v["deductions"])}


def main() -> None:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    locked = json.loads(LOCKED.read_text(encoding="utf-8"))
    keyword = reprice(cases, medical=False)
    differ = sorted(k for k in keyword if keyword[k] != locked["letters"][k])
    if differ:
        sys.exit(f"the keyword re-pricing does not reproduce {len(differ)} locked letters "
                 f"({differ[:5]}); stop")
    medical = reprice(cases, medical=True)
    changed = sorted(k for k in medical if medical[k] != locked["letters"][k])

    text = json.dumps({"seed": SEED, "letters": medical,
                       "made_from": "letters_v2.json re-priced with the medical match "
                                    "(scripts/reprice_b7_letters.py); frozen ambulance "
                                    "semantics; synthetic"},
                      indent=1, sort_keys=True)
    NEW.write_text(text, encoding="utf-8", newline="\n")
    sha_new = hashlib.sha256(text.encode("utf-8")).hexdigest()

    resc = _load("rescore_b7_medical")
    sums = resc.check_sums(ROOT / "runs" / "b7")
    heads = resc._load("rescore_b7_heads")
    b7 = heads.b7
    b7.PolicySpec = _EX.FrozenKeySpec
    frozen = _EX.FrozenKeySpec.model_validate
    by_id = {c["claim_id"]: c for c in cases}
    old = json.loads(OLD_SCORES.read_text(encoding="utf-8"))["arms"]

    with stage_order(CAP_FIRST), matching(waiting_period=True, sub_limit=True):
        consistent = []
        for k, case in by_id.items():
            claim = ClaimInput.model_validate(case["claim"])
            ref = b7.engine_on(frozen(case["spec"]), claim, b7.true_lines(claim))[1]
            if abs(Decimal(str(medical[k]["correct_payable"])) - ref.payable_amount) <= 1:
                consistent.append(k)

    arms: dict = {}
    for arm in resc.ARMS:
        for mode in ("stored", "current"):
            with stage_order(CAP_FIRST), matching(waiting_period=True, sub_limit=True):
                res = resc.score(b7, heads, by_id, medical, arm, mode, frozen)
            res.pop("refs")
            res.pop("_exact")
            before = old[arm][mode]["v2_both"]
            arms.setdefault(arm, {})[mode] = {
                "old_letters_v2_both": {"payable_exact": before["payable_exact"]["k"],
                                        "wrongful": before["wrongful"]},
                "v1_keyword_old_letters": {"payable_exact": old[arm][mode]["v1"]
                                           ["payable_exact"]["k"],
                                           "wrongful": old[arm][mode]["v1"]["wrongful"]},
                "new_letters_v2_both": {"payable_exact": res["payable_exact"]["k"],
                                        "n": res["payable_exact"]["n"],
                                        "wrongful": res["wrongful"]}}
            w = res["wrongful"]
            print(f"{arm:18} {mode:8} pay {res['payable_exact']['k']}/{res['payable_exact']['n']}"
                  f"  F1 {before['wrongful']['f1']} -> {w['f1']} "
                  f"({w['tp']}/{w['fp']}/{w['fn']})", flush=True)

    out = {"synthetic": True,
           "letters_file": str(NEW.relative_to(ROOT).as_posix()), "letters_sha256": sha_new,
           "locked_letters_sha256": hashlib.sha256(LOCKED.read_bytes()).hexdigest(),
           "keyword_reprice_reproduces_locked": f"{len(keyword) - len(differ)} / {len(keyword)}",
           "letters_changed_by_medical_match": changed,
           "letters_consistent_with_reference_v2_both": {"k": len(consistent), "n": len(by_id)},
           "summary_old": _summary(locked["letters"]), "summary_new": _summary(medical),
           "semantics": "frozen keys (ambulance as before L8(b)); medical match (v2_both)",
           "runs_sha256": sums, "arms": arms}
    write_json(OUT, out, script=__file__, seed=resc.SEED,
               inputs=[CASES, LOCKED, NEW, OLD_SCORES, ROOT / "runs" / "b7" / "SHA256SUMS"])
    print(f"  letters changed: {len(changed)}; consistent with reference: "
          f"{len(consistent)} / {len(by_id)} -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
