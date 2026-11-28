"""B7 re-scored offline with the medical match (owner decision, 28 Nov 2026).

    python scripts/rescore_b7_medical.py

No reading is repeated and no model is called: the stored readings
``runs/b7/<arm>.rows.jsonl`` (checked against ``runs/b7/SHA256SUMS``) go
through B7's own end-to-end scorer (``scripts/run_b7_readers.py``: the engine
on the lines read, the audit against letters v2), with heads as stored
(N-B7-2) and as re-classified today (``scripts/rescore_b7_heads.py``, N-B7-4).

B7 differs from B3: the reference payable is the engine on the true lines and
the reader's payable is the engine on the lines it read, so a reading changes
both sides; no reader ever saw a policy sheet. Three readings:

* ``v1``: the literal keyword (superseded 28 Nov 2026). Must reproduce the
  committed payable-exact and wrongful-deduction counts of
  ``results/b7_rescore_after_wordjoin_all.json``, stored and current heads
  (N-B7-4, N-B7-6), exactly; the script stops otherwise. The 16 Nov figures
  of ``results/b7_readers_v2.json`` (N-B7-2) reproduce only on the 16 Nov
  code (the audit's IRDAI matcher changed since; ``scripts/score_f1.py``), so
  they are not the target here.
* ``v2_wait``: waiting periods by cited disease group, sub-limits literal.
* ``v2_both``: both by cited disease group (the engine now).

Frozen-key semantics throughout (ambulance as before L8(b): an unlimited
ambulance benefit where the synthetic policy states none,
``scripts/rescore_b7_excluding.py``), so only the match changes. Letters v2
were priced with the keyword engine and are not re-priced here: their
deductions and wrongful labels stay as built. Wrongful-deduction F1 from
counts with a 95% bootstrap over bills (1,000, ``bima.eval.f1``). Synthetic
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

from bima.engine.claims import CAP_FIRST, stage_order  # noqa: E402
from bima.engine.disease_synonyms import matching  # noqa: E402
from bima.eval.f1 import f1_report  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402

OUT = ROOT / "results" / "b7_rescore_medical.json"
KEYS = ROOT / "data" / "benchmarks" / "b7" / "keys_v2.json"
PUBLISHED = ROOT / "results" / "b7_rescore_after_wordjoin_all.json"
ARMS = ("ocr_rules", "ocr_llm_haiku55", "ocr_llm_flashlite", "vision_haiku55",
        "vision_flashlite", "vision_sonnet55")
READINGS = {"v1": (False, False), "v2_wait": (True, False), "v2_both": (True, True)}
SEED = 20261127


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_sums(runs: Path) -> dict:
    out = {}
    for line in (runs / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split()
        name = name.lstrip("*")
        got = hashlib.sha256((runs / name).read_bytes()).hexdigest()
        if got != digest:
            sys.exit(f"runs/b7/{name}: sha256 {got} is not the recorded {digest}; stop")
        out[name] = digest
    return out


def score(b7, rescore, cases, letters, arm: str, mode: str, frozen) -> dict:
    refs = {}
    for k, case in cases.items():
        claim = ClaimInput.model_validate(case["claim"])
        refs[k] = b7.engine_on(frozen(case["spec"]), claim, b7.true_lines(claim))[1].payable_amount
    rows = rescore.load_rows(arm)
    by_q: dict[str, int] = {}
    n_q: dict[str, int] = {}
    recs, exact_ids = [], set()
    for r in rows:
        lines = r["lines"] if mode == "stored" else rescore.current_lines(arm, r)[0]
        e2e = b7.end_to_end(cases[r["case"]], lines, letters[r["case"]], refs[r["case"]])
        q = r["quality"]
        n_q[q] = n_q.get(q, 0) + 1
        if e2e["payable_exact"]:
            by_q[q] = by_q.get(q, 0) + 1
            exact_ids.add((r["case"], q))
        for d in e2e["deductions"]:
            flagged = d["verdict"] == "not_supported"
            recs.append((r["case"], "deduction", int(flagged and d["wrongful"]),
                         int(flagged and not d["wrongful"]), int(d["wrongful"] and not flagged)))
        if not e2e["deductions"]:
            recs.append((r["case"], "deduction", 0, 0, 0))
    rep = f1_report(recs, seed=SEED, unit_name="bill")
    m = rep["micro"]
    return {"payable_exact": {"k": sum(by_q.values()), "n": sum(n_q.values()),
                              "by_quality": {q: {"k": by_q.get(q, 0), "n": n_q[q]}
                                             for q in sorted(n_q)}},
            "wrongful": {"tp": m["tp"], "fp": m["fp"], "fn": m["fn"], "f1": m["f1"],
                         "f1_ci": m["f1_ci"]},
            "refs": {k: f"{v:.2f}" for k, v in refs.items()}, "_exact": exact_ids}


def published(arm: str, mode: str) -> dict | None:
    a = json.loads(PUBLISHED.read_text(encoding="utf-8"))["arms"].get(arm)
    if a is None:
        return None
    a = a[mode]
    w = a["all"]["wrongful_deductions"]
    return {"payable_exact": a["all"]["payable_exact"]["k"],
            "by_quality": {q: v["payable_exact"]["k"] for q, v in a["by_quality"].items()},
            "tp": w["flagged_true"], "fp": w["flagged_false"], "fn": w["missed"]}


def main() -> None:
    sums = check_sums(ROOT / "runs" / "b7")
    rescore = _load("rescore_b7_heads")
    b7 = rescore.b7
    ex = _load("rescore_b7_excluding")
    b7.PolicySpec = ex.FrozenKeySpec           # frozen-key semantics inside end_to_end
    frozen = ex.FrozenKeySpec.model_validate
    cases = {c["claim_id"]: c for c in json.loads(b7.CASES.read_text(encoding="utf-8"))}
    letters = json.loads(b7.LETTERS_V2.read_text(encoding="utf-8"))["letters"]
    kv2 = json.loads(KEYS.read_text(encoding="utf-8"))["keys"]["cases"]
    moved = sorted(k for k, v in kv2.items() if v["v2_both"] != v["v1"])
    out: dict = {"synthetic": True, "letters": "v2 (priced by the keyword engine; not re-priced)",
                 "semantics": "frozen keys (ambulance as before L8(b)); only the match changes",
                 "runs_sha256": sums, "moved_cases": moved,
                 "letters_consistent_with_reference": {}, "arms": {}}
    for reading, (w, s) in READINGS.items():
        with matching(waiting_period=w, sub_limit=s):
            ok = []
            for k, case in cases.items():
                claim = ClaimInput.model_validate(case["claim"])
                ref = b7.engine_on(frozen(case["spec"]), claim, b7.true_lines(claim))[1]
                if abs(Decimal(str(letters[k]["correct_payable"])) - ref.payable_amount) <= 1:
                    ok.append(k)
        out["letters_consistent_with_reference"][reading] = {
            "k": len(ok), "n": len(cases), "inconsistent_moved": sorted(set(moved) - set(ok))}
    for arm in ARMS:
        for mode in ("stored", "current"):
            cell = {}
            for reading, (w, s) in READINGS.items():
                with matching(waiting_period=w, sub_limit=s):
                    res = score(b7, rescore, cases, letters, arm, mode, frozen)
                cell[reading] = res
            # B7's reference is the engine on the true lines after the audit's own
            # line conversion, not the generator's ``payable``; it must move on
            # exactly the cases keys_v2 moves, and to the same amount there.
            for reading in ("v2_wait", "v2_both"):
                r0, r1 = cell["v1"]["refs"], cell[reading]["refs"]
                changed = sorted(k for k in r0 if r0[k] != r1[k])
                want = sorted(k for k, v in kv2.items() if v[reading] != v["v1"])
                if changed != want or any(r1[k] != kv2[k][reading] for k in want):
                    sys.exit(f"{reading}: B7 reference moves on {changed}, keys_v2 on {want}; stop")
            for reading in cell:
                cell[reading].pop("refs")
            pub = published(arm, mode)
            v1 = cell["v1"]
            same = pub is not None and (
                v1["payable_exact"]["k"], {q: v["k"] for q, v in v1["payable_exact"]["by_quality"]
                                           .items()},
                v1["wrongful"]["tp"], v1["wrongful"]["fp"], v1["wrongful"]["fn"]) == (
                pub["payable_exact"], pub["by_quality"], pub["tp"], pub["fp"], pub["fn"])
            if not same:
                sys.exit(f"{arm} {mode}: v1 does not reproduce the published counts "
                         f"({v1['payable_exact']}, {v1['wrongful']} v. {pub}); stop")
            for reading in ("v2_wait", "v2_both"):
                gained = cell[reading]["_exact"] - v1["_exact"]
                lost = v1["_exact"] - cell[reading]["_exact"]
                cell[reading]["readings_now_exact"] = sorted(f"{c}/{q}" for c, q in gained)
                cell[reading]["readings_no_longer_exact"] = sorted(f"{c}/{q}" for c, q in lost)
            for reading in cell:
                cell[reading].pop("_exact")
            cell["v1"]["reproduces"] = f"results/{PUBLISHED.name} ({mode})"
            out["arms"].setdefault(arm, {})[mode] = cell
            print(f"{arm:18} {mode:8} " + "  ".join(
                f"{r} pay {c['payable_exact']['k']}/{c['payable_exact']['n']} "
                f"F1 {c['wrongful']['f1']} ({c['wrongful']['tp']}/{c['wrongful']['fp']}/"
                f"{c['wrongful']['fn']})" for r, c in cell.items()), flush=True)
    write_json(OUT, out, script=__file__, seed=SEED,
               inputs=[KEYS, PUBLISHED, b7.CASES, b7.LETTERS_V2,
                       ROOT / "runs" / "b7" / "SHA256SUMS"])


if __name__ == "__main__":
    # v1 and v2 are cap-first (the engine's order before 28 Nov 2026); the
    # wording-order re-score is scripts/rescore_b7_v3.py.
    with stage_order(CAP_FIRST):
        main()
