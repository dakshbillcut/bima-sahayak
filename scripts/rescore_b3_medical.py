"""B3 re-scored offline on the version-2 keys (owner decision, 28 Nov 2026).

    python scripts/rescore_b3_medical.py

No model is called. Every stored B3 answer (``runs/b3/<label>/rows.jsonl``,
copied read-only from the lead's checkout) is scored three ways:

* ``v1``: the frozen keys (literal keyword; **superseded** 28 Nov 2026). Must
  reproduce the committed ``results/b3_analysis.json`` and every
  ``results/b3_<label>.json`` exactly; the script stops otherwise.
* ``v2_wait``: only the waiting-period list re-keyed by cited disease group
  (``data/benchmarks/b3/keys_v2.json``). The fair reading: the sheets the
  models saw printed that list without any keyword rule.
* ``v2_both``: waiting periods and sub-limits re-keyed. **Read with care:** the
  sheets the models saw said a sub-limit "applies when the diagnosis mentions
  '<name>'", so a model that followed its sheet on a gallstone claim with a
  "calculus" sub-limit is marked wrong here. This reading penalises models for
  following their instructions on the sub-limit-only claims.

A row is right when its parsed answer is within Rs 1.00 of the key
(``EXACT_TOLERANCE``), as in B3; catastrophic as in ``scripts/run_b3.py``.
Output: ``results/b3_rescore_medical.json``. Synthetic claims throughout.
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

from bima.runprov import write_json  # noqa: E402

KEYS = ROOT / "data" / "benchmarks" / "b3" / "keys_v2.json"
OUT = ROOT / "results" / "b3_rescore_medical.json"
RUNS = ROOT / "runs" / "b3"
READINGS = ("v1", "v2_wait", "v2_both")
TOL = Decimal("1.00")
STRATA = ("all", "easy", "medium", "hard")


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rescore_row(row: dict, truth: Decimal) -> dict:
    """The row scored against ``truth``, by run_b3's rules."""
    pred = None if row["pred"] is None else Decimal(str(row["pred"]))
    err = None if pred is None else abs(pred - truth)
    return {**row, "truth": float(truth), "exact": pred is not None and err <= TOL,
            "abs_err": None if err is None else float(err),
            "catastrophic": pred is None or (truth > 0 and err / truth > Decimal("0.10"))
            or (truth == 0 and err > TOL)}


def keyed(runs: dict[str, list[dict]], keys: dict[str, dict], reading: str) -> dict:
    return {lab: [rescore_row(r, Decimal(keys[r["claim_id"]][reading])) for r in rows]
            for lab, rows in runs.items()}


def headline(out: dict) -> dict:
    """The numbers the B3 report and HEADLINE_NUMBERS quote, per arm."""
    pick = {k: {s: {f: v[s][f] for f in ("n", "exact", "rate", "ci", "catastrophic")}
                for s in STRATA if v[s]}
            for k, v in out["test"].items()}
    return {"test": pick,
            "stress": {k: {f: v[f] for f in ("n", "exact", "rate", "ci")}
                       for k, v in out["stress"].items()},
            "pass3_hard": {k: {f: v[f] for f in ("claims", "right_all_3", "pass3", "ci")}
                           for k, v in out["pass3_hard"].items()},
            "m2": out["m2"], "m3": out["m3"],
            "mcnemar_significant_bh": sum(r["significant_bh"] for r in out["mcnemar"]),
            "mcnemar_family": len(out["mcnemar"])}


def answers_on_moved(runs: dict[str, list[dict]], keys: dict[str, dict]) -> dict:
    """What every arm answered (run 0, default effort; stress for the hard set)
    on each claim whose key moves: the old key, the new one, or neither."""
    out: dict = {}
    for rows in runs.values():
        for r in rows:
            k = keys[r["claim_id"]]
            if k["v2_both"] == k["v1"] and k["v2_wait"] == k["v1"]:
                continue
            if r["run"] != 0 or r["effort"] != "default":
                continue
            new = Decimal(k["v2_both"] if k["v2_both"] != k["v1"] else k["v2_wait"])
            pred = None if r["pred"] is None else Decimal(str(r["pred"]))
            tag = ("unparsed" if pred is None else
                   "old_key" if abs(pred - Decimal(k["v1"])) <= TOL else
                   "new_key" if abs(pred - new) <= TOL else "other")
            cell = out.setdefault(r["claim_id"], {"v1": k["v1"], "v2_wait": k["v2_wait"],
                                                  "v2_both": k["v2_both"], "answers": {},
                                                  "arms_new_key": []})
            cell["answers"][tag] = cell["answers"].get(tag, 0) + 1
            if tag == "new_key":
                cell["arms_new_key"].append(f"{r['model']}|{r['method']}")
    return out


def main() -> None:
    an = _module("analyse_b3")
    rb3 = _module("run_b3")
    kv2 = json.loads(KEYS.read_text(encoding="utf-8"))
    keys = {cid: k for part in kv2["keys"].values() for cid, k in part.items()}
    labels = sorted(d.name for d in RUNS.iterdir() if (d / "rows.jsonl").exists())
    runs_all = {lab: [json.loads(x) for x in (RUNS / lab / "rows.jsonl").read_text(
        encoding="utf-8").splitlines()] for lab in labels}
    digests = {lab: {"rows": len(runs_all[lab]), "sha256": hashlib.sha256(
        (RUNS / lab / "rows.jsonl").read_bytes()).hexdigest()} for lab in labels}

    # (a) v1 must reproduce what is committed, row by row and table by table.
    for lab, rows in runs_all.items():
        again = [rescore_row(r, Decimal(keys[r["claim_id"]]["v1"])) for r in rows]
        bad = [r["claim_id"] for r, a in zip(rows, again, strict=True)
               if (r["exact"], r["catastrophic"]) != (a["exact"], a["catastrophic"])
               or Decimal(str(r["truth"])) != Decimal(keys[r["claim_id"]]["v1"])]
        if bad:
            sys.exit(f"{lab}: v1 re-scoring differs from the stored rows on {len(bad)} rows "
                     f"(first {bad[:3]}); stop")
        committed = ROOT / "results" / f"b3_{lab}.json"
        if committed.exists():
            if rb3.summarise(again)["cells"] != json.loads(committed.read_text(
                    encoding="utf-8"))["cells"]:
                sys.exit(f"{lab}: v1 summary differs from {committed.name}; stop")
            digests[lab]["reproduces"] = committed.name
    flagged, ambulance = an.exclusions()
    runs = {k: v for k, v in runs_all.items() if k != "pilot"}
    v1, _ = an.analyse(keyed(runs, keys, "v1"), flagged, ambulance)
    published = json.loads((ROOT / "results" / "b3_analysis.json").read_text(encoding="utf-8"))
    published.pop("_provenance", None)
    if json.loads(json.dumps(v1)) != published:
        sys.exit("v1 analysis differs from the committed results/b3_analysis.json; stop")

    out: dict = {"synthetic": True, "owner_decision_28_nov": kv2["owner_decision_28_nov"],
                 "keys": {"file": "data/benchmarks/b3/keys_v2.json",
                          "sha256": hashlib.sha256(KEYS.read_bytes()).hexdigest()},
                 "readings": {"v1": kv2["readings"]["v1"],
                              "v2_wait": kv2["readings"]["v2_wait"] + " (fair: that sheet line "
                                         "never stated a keyword test)",
                              "v2_both": kv2["readings"]["v2_both"] + " (penalises a model "
                                         "that followed its sheet's 'mentions' sub-limit rule)"},
                 "v1_reproduces": ["results/b3_analysis.json"]
                 + sorted(f"results/{d['reproduces']}" for d in digests.values()
                          if "reproduces" in d),
                 "runs": digests,
                 "moved_claims": {r: sorted(c for c, k in keys.items() if k[r] != k["v1"])
                                  for r in ("v2_wait", "v2_both")},
                 "headline": {}, "pilot_dev": {}, "per_label": {}}
    for reading in READINGS:
        res = v1 if reading == "v1" else an.analyse(keyed(runs, keys, reading), flagged,
                                                    ambulance)[0]
        out["headline"][reading] = headline(res)
        pilot = keyed({"pilot": runs_all["pilot"]}, keys, reading)["pilot"]
        out["pilot_dev"][reading] = rb3.summarise(pilot)["cells"]
        for lab, rows in keyed(runs, keys, reading).items():
            out["per_label"].setdefault(lab, {})[reading] = [
                {"model": c["model"], "effort": c["effort"], "method": c["method"],
                 "all": c["strata"]["all"]["rate"], "exact": c["strata"]["all"]["exact"],
                 "n": c["strata"]["all"]["n_rows"],
                 "pass_all_runs": c["strata"]["all"]["pass_all_runs"]}
                for c in rb3.summarise(rows)["cells"]]
    moved = []
    for key in out["headline"]["v1"]["test"]:
        rates = [out["headline"][r]["test"][key]["all"]["exact"] for r in READINGS]
        if len(set(rates)) > 1:
            moved.append(key)
    out["arms_whose_test_count_moves"] = moved
    out["answers_on_moved_claims"] = answers_on_moved(runs, keys)
    write_json(OUT, out, script=__file__,
               inputs=[KEYS, ROOT / "results" / "b3_analysis.json",
                       *(RUNS / lab / "rows.jsonl" for lab in labels)])
    print(f"{'arm':38} {'v1':>12} {'v2_wait':>12} {'v2_both':>12}")
    for key in out["headline"]["v1"]["test"]:
        cells = [out["headline"][r]["test"][key]["all"] for r in READINGS]
        print(f"{key:38} " + " ".join(f"{c['exact']:>4}/{c['n']} {c['rate']:.3f}" for c in cells))
    for key in out["headline"]["v1"]["stress"]:
        cells = [out["headline"][r]["stress"][key] for r in READINGS]
        print(f"stress {key:31} " + " ".join(f"{c['exact']:>4}/{c['n']} {c['rate']:.3f}"
                                             for c in cells))
    for key in out["headline"]["v1"]["pass3_hard"]:
        cells = [out["headline"][r]["pass3_hard"][key] for r in READINGS]
        print(f"pass3 {key:32} " + " ".join(f"{c['right_all_3']:>4}/{c['claims']} {c['pass3']:.3f}"
                                            for c in cells))


if __name__ == "__main__":
    main()
