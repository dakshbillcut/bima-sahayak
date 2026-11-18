"""R6 / C1: import the owner's review of tools/r6/review.html and write the final scores.

    python scripts/import_r6_review.py tools/r6/r6_review_<name>.csv

Reads the per-cell rows of ``results/r6_compare.json`` (run
``scripts/run_r6_compare.py`` first) and the owner's export. Following
docs/R6_SCORING.md section 7:

* **Silver after review:** every reviewed cell takes the owner's answer (A's
  value, B's value, both, a typed value, or "not stated"; "can't tell" leaves
  it undecided); every other cell keeps its pre-review silver value.
* **Audit error rate:** of the 20 agreed cells on the page, the share the
  owner did not confirm (Wilson).
* **Each annotator against the final silver** (accuracy per family).
* **Parser precision and recall against the final silver**, per field
  (Wilson) and overall (policy-cluster bootstrap), for all25, hosp21, hosp19.

Writes ``results/r6_review.json`` (or ``$BIMA_KIT_RESULTS`` for fake exports).
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.kits import REPLACES, guard_fake, results_dir  # noqa: E402
from bima.eval.r6 import FIELDS, agree, canon  # noqa: E402
from bima.eval.stats import cluster_bootstrap, wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

COMPARE = ROOT / "results" / "r6_compare.json"
SEED = 20261118


def ci(k: int, n: int):
    if not n:
        return None
    iv = wilson(k, n)
    return [round(iv.lo, 4), round(iv.hi, 4)]


def boot(vals: list[float], clusters: list[str]):
    if not vals:
        return None
    iv = cluster_bootstrap(np.array(vals, float), clusters, np.mean, seed=SEED)
    return {"point": round(iv.point, 4), "ci": [round(iv.lo, 4), round(iv.hi, 4)],
            "n": len(vals), "clusters": iv.n_clusters, "fragile": iv.fragile}


def read_review(path: Path) -> dict[str, dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return {r["item_id"]: {"answer": (r.get("answer") or "").strip(), "value": r.get("value", ""),
                               "note": r.get("note", "")} for r in csv.DictReader(fh)}


def pre_silver(c: dict) -> tuple[str, str | None]:
    """Pre-review silver (identical in both views for cells that were not reviewed)."""
    o = c["outcome_N"]
    if o == "agree-unknown":
        return "ns", None
    if o == "agree-value":
        a, b = c["a"]["N"], c["b"]["N"]
        return "value", (a if len(a) >= len(b) else b)
    return "undecided", None


def final_silver(c: dict, rev: dict | None) -> tuple[str, str | None, str]:
    if rev and rev["answer"] in ("a", "b", "both", "other"):
        v = canon(c["field"], rev["value"])
        return ("value", v, "owner") if v is not None else ("undecided", None, "owner: value not readable")
    if rev and rev["answer"] == "not_stated":
        return "ns", None, "owner"
    kind, v = pre_silver(c)
    return kind, v, ("owner: can't tell" if rev and rev["answer"] == "cant_tell" else "pre-review")


def score(cells: list[dict], pred_of) -> dict:
    """Precision / recall of ``pred_of(cell)`` against each cell's final silver."""
    p_vals, p_cl, r_vals, r_cl = [], [], [], []
    per = {f: {"tp": 0, "pred": 0, "ref_values": 0} for f in FIELDS}
    for c in cells:
        kind, ref = c["final"][0], c["final"][1]
        if kind == "undecided":
            continue
        f, pv = c["field"], pred_of(c)
        right = kind == "value" and pv is not None and agree(f, pv, ref)
        if pv is not None:
            per[f]["pred"] += 1
            per[f]["tp"] += right
            p_vals.append(float(right))
            p_cl.append(c["policy"])
        if kind == "value":
            per[f]["ref_values"] += 1
            r_vals.append(float(right))
            r_cl.append(c["policy"])
    for d in per.values():
        d["precision"] = round(d["tp"] / d["pred"], 4) if d["pred"] else None
        d["precision_ci"] = ci(d["tp"], d["pred"])
        d["recall"] = round(d["tp"] / d["ref_values"], 4) if d["ref_values"] else None
        d["recall_ci"] = ci(d["tp"], d["ref_values"])
    return {"precision": boot(p_vals, p_cl), "recall": boot(r_vals, r_cl), "per_field": per}


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1])
    fake = guard_fake(ROOT, path)
    comp = json.loads(COMPARE.read_text(encoding="utf-8"))
    cells = comp["cells"]
    review = read_review(path)
    on_page = {c["id"]: c for c in cells if c.get("review")}
    unknown = sorted(set(review) - set(on_page))
    if unknown:
        sys.exit(f"{len(unknown)} item ids are not on the review page, e.g. {unknown[:3]}")
    for c in cells:
        c["final"] = final_silver(c, review.get(c["id"]))

    answered = {k: v for k, v in review.items() if v["answer"]}
    required = [c for c in on_page.values() if c["policy"] in comp["sets"]["hosp21"]]
    audit = [c for c in on_page.values() if c["review"] == "audit"]
    audit_judged = [c for c in audit if review.get(c["id"], {}).get("answer") not in (None, "", "cant_tell")]
    audit_wrong = [c["id"] for c in audit_judged if review[c["id"]]["answer"] != "both"]
    res: dict = {
        "kit": "r6_review", "replaces": REPLACES["r6"], "fake_input": fake, "review_file": path.name,
        "coverage": {"items_on_page": len(on_page), "answered": len(answered),
                     "required_hosp21": len(required),
                     "required_answered": sum(c["id"] in answered for c in required),
                     "answers": dict(Counter(v["answer"] for v in answered.values()))},
        "audit": {"n": len(audit), "judged": len(audit_judged), "not_confirmed": len(audit_wrong),
                  "error_rate": round(len(audit_wrong) / len(audit_judged), 4) if audit_judged else None,
                  "ci": ci(len(audit_wrong), len(audit_judged)), "ids": audit_wrong},
        "silver_after_review": dict(Counter(c["final"][0] for c in cells)),
        "sets": {}}
    for sname, members in comp["sets"].items():
        sc = [c for c in cells if c["policy"] in members]
        res["sets"][sname] = {
            "silver": dict(Counter(c["final"][0] for c in sc)),
            "parser": score(sc, lambda c: c["parser"]),
            # each annotator as a predictor (its counted value in view N), per family
            "annotator_a": score(sc, lambda c: c["a"]["N"]),
            "annotator_b": score(sc, lambda c: c["b"]["N"]),
        }
    res["cells"] = [{"id": c["id"], "final": list(c["final"]), "parser": c["parser"]} for c in cells]
    out = results_dir(ROOT) / "r6_review.json"
    write_json(out, res, script=__file__, seed=SEED, inputs=[COMPARE, path])
    h = res["sets"]["hosp21"]
    print(f"answered {len(answered)}/{len(on_page)} (hosp21 required {res['coverage']['required_answered']}"
          f"/{len(required)}); audit not confirmed {len(audit_wrong)}/{len(audit_judged)}")
    print(f"hosp21 parser P {h['parser']['precision']} R {h['parser']['recall']}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
