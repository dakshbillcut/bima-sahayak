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
* **F1 from counts** (``bima.eval.f1``; owner's rule of 27 Nov 2026) for the
  parser and both annotators: micro over all fields, macro over fields with at
  least 5 silver values, per field; policy bootstrap, 1,000 resamples. A wrong
  value on a cell with a silver value counts once as FP and once as FN; a value
  on a "not stated" cell is an FP; undecided cells are not scored.

Writes ``results/r6_review.json``, ``results/r6_silver_reviewed.csv`` (every
cell's reviewed silver value) and ``reports/R6_review.md`` (all three go to
``$BIMA_KIT_RESULTS`` for fake exports).

Provenance (lead prompt L2): the review was made by hand by Daksh on the record
page "Bima Sahayak Hand Checks" (artifact 4pT9833wD9sJ1ZycruZdGJ). The hub-based
import of ``387f786`` is superseded.
"""
from __future__ import annotations

import csv
import io
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.f1 import f1_report, fmt_f1  # noqa: E402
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
    records = []                          # (policy, field, tp, fp, fn) for F1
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
        records.append((c["policy"], f, int(right), int(pv is not None and not right),
                        int(kind == "value" and not right)))
    for d in per.values():
        d["precision"] = round(d["tp"] / d["pred"], 4) if d["pred"] else None
        d["precision_ci"] = ci(d["tp"], d["pred"])
        d["recall"] = round(d["tp"] / d["ref_values"], 4) if d["ref_values"] else None
        d["recall_ci"] = ci(d["tp"], d["ref_values"])
    return {"precision": boot(p_vals, p_cl), "recall": boot(r_vals, r_cl), "per_field": per,
            "f1": f1_report(records, seed=SEED, unit_name="policy")}


def _pr(d: dict | None) -> str:
    return f"{d['point']:.3f} [{d['ci'][0]:.3f}, {d['ci'][1]:.3f}] (n {d['n']})" if d else "n/a"


def render(res: dict, path: Path) -> str:
    """``reports/R6_review.md``: the C1 numbers in one page."""
    cov, au = res["coverage"], res["audit"]
    lines = [
        "# R6 / C1: parser and annotators against the reviewed silver", "",
        "Generated by `python scripts/import_r6_review.py "
        f"tools/r6/{path.name}`; numbers in `results/r6_review.json`, every cell's reviewed "
        "silver value in `results/r6_silver_reviewed.csv`. Scoring rule: `docs/R6_SCORING.md` "
        "section 7. Real policy wordings; no synthetic data in this check.", "",
        "**Provenance.** The review was made by hand by Daksh on the record page \"Bima Sahayak "
        "Hand Checks\" (artifact 4pT9833wD9sJ1ZycruZdGJ); owner's statement of 26 Nov 2026 "
        "(lead prompt L2): \"All annotation, mine and Amey's, was done manually and then uploaded "
        "through a script.\" Annotators A (Claude) and B (Gemini) are model annotators. Minutes "
        "were not recorded. Supersedes the hub-based import of `387f786`.", "",
        f"- Items on the page: {cov['items_on_page']}; answered {cov['answered']} "
        f"(hosp21 required {cov['required_answered']}/{cov['required_hosp21']}); answers "
        f"{cov['answers']}.",
        f"- **Audit** (agreed annotator values on the page, not confirmed by the review): "
        f"**{au['not_confirmed']} / {au['judged']}** = {au['error_rate']} (Wilson 95% {au['ci']}); "
        f"cells {', '.join(f'`{i}`' for i in au['ids']) or 'none'}.",
        f"- Silver after review (375 cells): {res['silver_after_review']}.", "",
        "## Precision and recall (policy-cluster bootstrap, 95%)", "",
        "F1 is computed from counts (`bima.eval.f1`), never from the rounded P and R: micro "
        "pools TP/FP/FN over the 15 fields; macro is the mean per-field F1 over fields with at "
        "least 5 silver values (fields with fewer are listed below the table). 95% intervals: "
        "policy bootstrap, 1,000 resamples (P and R keep their 10,000).", "",
        "| Set | Who | Precision | Recall | F1 micro (TP, FP, FN) | F1 macro |",
        "|---|---|---|---|---|---|"]
    for sname, s in res["sets"].items():
        for who, label in (("parser", "parser"), ("annotator_a", "annotator A (Claude)"),
                           ("annotator_b", "annotator B (Gemini)")):
            f1 = s[who]["f1"]
            mac = f1["macro"]
            mtxt = (f"{fmt_f1(mac)} ({mac['n_classes']} fields)" if mac else "n/a")
            lines.append(f"| {sname} | {label} | {_pr(s[who]['precision'])} | "
                         f"{_pr(s[who]['recall'])} | {fmt_f1(f1['micro'])} | {mtxt} |")
    ex = {sname: s["parser"]["f1"]["excluded_from_macro"] for sname, s in res["sets"].items()}
    lines += ["", "Fields left out of the macro (fewer than 5 silver values): "
              + "; ".join(f"{k}: {', '.join(f'{f} ({n})' for f, n in v.items()) or 'none'}"
                          for k, v in ex.items()) + "."]
    lines += ["", "## Per field, hosp21 (Wilson 95%)", "",
              "| Field | Silver: value / not stated / undecided | Parser precision | Parser recall |",
              "|---|---|---|---|"]
    h = res["sets"]["hosp21"]
    for f, d in h["parser"]["per_field"].items():
        sv = res["per_field_silver"]["hosp21"][f]
        p = f"{d['tp']}/{d['pred']} {d['precision_ci']}" if d["pred"] else "no predictions"
        r = f"{d['tp']}/{d['ref_values']} {d['recall_ci']}" if d["ref_values"] else "no silver values"
        lines.append(f"| {f} | {sv.get('value', 0)} / {sv.get('ns', 0)} / {sv.get('undecided', 0)} "
                     f"| {p} | {r} |")
    lines += ["", "## F1 per field, hosp21 (policy bootstrap, 1,000 resamples)", "",
              "| Field | Parser F1 (TP, FP, FN) | Annotator A (Claude) F1 | Annotator B (Gemini) F1 |",
              "|---|---|---|---|"]
    for f in h["parser"]["per_field"]:
        lines.append("| " + " | ".join([f] + [fmt_f1(h[who]["f1"]["per_class"].get(f))
                                               for who in ("parser", "annotator_a", "annotator_b")])
                     + " |")
    return "\n".join(lines) + "\n"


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
    res["per_field_silver"] = {
        sname: {f: dict(Counter(c["final"][0] for c in cells
                                if c["policy"] in members and c["field"] == f))
                for f in FIELDS}
        for sname, members in comp["sets"].items()}
    res["cells"] = [{"id": c["id"], "final": list(c["final"]), "parser": c["parser"]} for c in cells]
    out = results_dir(ROOT) / "r6_review.json"
    write_json(out, res, script=__file__, seed=SEED, inputs=[COMPARE, path])
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "policy", "insurer", "field", "silver", "value", "source", "parser"])
    for c in cells:
        kind, value, source = c["final"]
        w.writerow([c["id"], c["policy"], c.get("insurer", ""), c["field"], kind,
                    value if value is not None else "", source, c["parser"] or ""])
    (results_dir(ROOT) / "r6_silver_reviewed.csv").write_bytes(buf.getvalue().encode("utf-8"))
    report = results_dir(ROOT) / "R6_review.md" if fake else ROOT / "reports" / "R6_review.md"
    report.write_bytes(render(res, path).encode("utf-8"))
    h = res["sets"]["hosp21"]
    print(f"answered {len(answered)}/{len(on_page)} (hosp21 required {res['coverage']['required_answered']}"
          f"/{len(required)}); audit not confirmed {len(audit_wrong)}/{len(audit_judged)}")
    print(f"hosp21 parser P {h['parser']['precision']} R {h['parser']['recall']}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
