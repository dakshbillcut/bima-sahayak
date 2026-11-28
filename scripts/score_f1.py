"""F1 from stored results, with a unit bootstrap (owner's "F1 everywhere", 27 Nov 2026).

No reading, model call or engine run is repeated; every count comes from a
file already on disk. The computation is ``bima.eval.f1`` (F1 = 2TP/(2TP+FP+FN)
from counts, 95% percentile bootstrap over units, 1,000 resamples).

    python scripts/score_f1.py a4         # A4 wrongful-deduction detection (unit: letter)
    python scripts/score_f1.py b7         # B7 bill readers, line items (unit: bill)
    python scripts/score_f1.py b7wrongful # B7 readers, wrongful deductions end to end (unit: bill)
    python scripts/score_f1.py lifespec   # LifeSpec precision, recall and F1 (unit: document)

C1 / R6 is not here: its F1 is computed inside ``scripts/import_r6_review.py``,
which re-scores the stored comparison against the reviewed silver.

**A4** reads ``results/a4_claims_eval_text_postexcl02.json`` (the HEADLINE E5
run) and writes ``results/a4_wrongful_f1.json``. TP = a wrongful deduction
called "not supported"; FP = any other letter item called "not supported";
FN = a wrongful deduction called anything else. Per deduction category (the
audit's category) and per injected kind. Synthetic bills and letters.

**B7** reads the stored readings ``runs/b7/<arm>.rows.jsonl`` (checked against
``runs/b7/SHA256SUMS``) and the true lines in ``data/benchmarks/b7/cases.json``
and writes ``results/b7_line_f1.json``. A read line matches a true line when
the head is the same and the amounts differ by at most Rs 1, one to one, the
largest such matching per bill (an assignment). TP = matched lines, FP = read
lines left over, FN = true lines left over. Two rules: ``strict`` (the head
must match on every line, the owner's rule) and ``payable_heads`` (heads
compared on payable lines only, as B7's head accuracy is; the generator files
most non-payable items as "other" where the classifier names a head, which
caps strict F1 at 0.956 even on the true lines, arm ``truth_classified``).
Two head modes, as in
``scripts/rescore_b7_heads.py``: ``stored`` (heads as B7 recorded them) and
``current`` (OCR text re-parsed, LLM lines re-classified with today's code;
post hoc, see that script). Beside each: payable exact from
``results/b7_readers_v2.json`` (stored, HEADLINE N-B7-2) and
``results/b7_rescore_after_wordjoin_all.json`` (current, N-B7-4). Synthetic bills.

**LifeSpec** reads ``results/life_field_sample.json`` (precision sample) and
``results/lifespec_recall_sample.json`` (recall judgements on the same
documents) and writes ``results/lifespec_f1.json``. See ``reports/B4_lifespec.md``.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
from scipy.optimize import linear_sum_assignment  # noqa: E402

from bima.eval.f1 import f1_report  # noqa: E402
from bima.runprov import write_json  # noqa: E402

SEED = 20261127


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------------ A4

A4_IN = ROOT / "results" / "a4_claims_eval_text_postexcl02.json"
A4_OUT = ROOT / "results" / "a4_wrongful_f1.json"


def run_a4(a4_in: Path = A4_IN, a4_out: Path = A4_OUT) -> dict:
    a4 = _load_script("eval_a4_claims")
    data = json.loads(a4_in.read_text(encoding="utf-8"))
    out = {"synthetic": "bills, people and settlement letters are synthetic",
           "source": str(a4_in.relative_to(ROOT)).replace("\\", "/"), "reading": "text",
           "splits": {}}
    for split in ("test", "dev"):
        rows = [r for r in data["rows"] if r["split"] == split and r["reading"] == "text"]
        letters = [r for r in rows if r["items"]]
        out["splits"][split] = {
            "cases": len(rows), "letters": len(letters),
            "by_category": a4.wrongful_f1(rows, "category"),
            "by_kind": a4.wrongful_f1(rows, "kind")}
        # The pooled counts must be the ones the stored summary reports.
        s = data["summary"]["text"][split]
        m = out["splits"][split]["by_category"]["micro"]
        assert m["tp"] == s["wrongful_detection_recall"]["k"], (split, m, s)
        assert m["tp"] + m["fn"] == s["wrongful_detection_recall"]["n"]
        assert m["tp"] + m["fp"] == s["wrongful_detection_precision"]["n"]
    write_json(a4_out, out, script=__file__, seed=a4.SEED, inputs=[a4_in])
    t = out["splits"]["test"]["by_category"]["micro"]
    print(f"A4 test: TP {t['tp']} FP {t['fp']} FN {t['fn']}  F1 {t['f1']} {t['f1_ci']}")
    return out


# ------------------------------------------------------------------------ B7

B7_RUNS = ROOT / "runs" / "b7"
B7_CASES = ROOT / "data" / "benchmarks" / "b7" / "cases.json"
B7_STORED = ROOT / "results" / "b7_readers_v2.json"
B7_CURRENT = ROOT / "results" / "b7_rescore_after_wordjoin_all.json"
B7_OUT = ROOT / "results" / "b7_line_f1.json"
B7_ARMS = ("truth_classified", "ocr_rules", "ocr_llm_haiku55", "ocr_llm_flashlite", "vision_haiku55",
           "vision_flashlite", "vision_sonnet55")
TOL = 1.0


def match_lines(true: list[tuple], read: list[tuple[str, float]], *,
                heads_on_non_payable: bool = True) -> list[tuple[str, int, int, int]]:
    """``(class, tp, fp, fn)`` records for one bill.

    ``true`` holds ``(head, amount, is_non_payable)``, ``read`` holds ``(head, amount)``.
    A pair is compatible when the amounts differ by at most Rs 1 and the heads are
    equal; with ``heads_on_non_payable=False`` a non-payable true line needs the
    amount only (B7 scores heads on payable lines only, and the generator files
    most non-payable items as "other" where the classifier names a head). The
    matching is one to one and of maximum size (an assignment over the bill).
    Strict mode attributes TP and FN to the true head, FP to the read head;
    lenient mode reports one class, ``line``.
    """
    n_t, n_r = len(true), len(read)
    ok = np.zeros((n_t, n_r), dtype=bool)
    for i, (th, ta, np_) in enumerate(true):
        for j, (rh, ra) in enumerate(read):
            ok[i, j] = abs(round(ta - ra, 2)) <= TOL and (
                th == rh or (np_ and not heads_on_non_payable))
    matched_t, matched_r = set(), set()
    if n_t and n_r and ok.any():
        rows, cols = linear_sum_assignment(np.where(ok, 0, 1))
        for i, j in zip(rows, cols, strict=True):
            if ok[i, j]:
                matched_t.add(int(i))
                matched_r.add(int(j))
    if not heads_on_non_payable:
        m = len(matched_t)
        return [("line", m, n_r - m, n_t - m)]
    out: dict[str, list[int]] = {}
    for i, (th, _, _) in enumerate(true):
        c = out.setdefault(th, [0, 0, 0])
        c[0 if i in matched_t else 2] += 1
    for j, (rh, _) in enumerate(read):
        if j not in matched_r:
            out.setdefault(rh, [0, 0, 0])[1] += 1
    return [(h, *c) for h, c in out.items()]


def _check_sums() -> None:
    sums = B7_RUNS / "SHA256SUMS"
    for line in sums.read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.lstrip("*")
        got = hashlib.sha256((B7_RUNS / name).read_bytes()).hexdigest()
        if got != digest:
            sys.exit(f"{name}: SHA-256 {got} is not the stored {digest}")


def _payable(path: Path, arm: str, mode: str) -> dict | None:
    if not path.exists():
        return None
    a = json.loads(path.read_text(encoding="utf-8"))["arms"].get(arm)
    if not a or "missing" in a:
        return None
    a = a[mode] if mode in a and "all" not in a else a
    pick = {"all": a["all"]["payable_exact"]}
    pick.update({q: v["payable_exact"] for q, v in a["by_quality"].items()})
    return {q: {"k": v["k"], "n": v["n"]} for q, v in pick.items()}


def run_b7() -> dict:
    _check_sums()
    rescore = _load_script("rescore_b7_heads")
    from bima.schemas.claim import ClaimInput

    cases = {c["claim_id"]: c for c in json.loads(B7_CASES.read_text(encoding="utf-8"))}
    truth = {}
    for k, case in cases.items():
        claim = ClaimInput.model_validate(case["claim"])
        truth[k] = [(ln.head.value, float(ln.amount), bool(ln.is_non_payable))
                    for ln in claim.lines]
    out = {"synthetic": "every bill is synthetic",
           "match": "same head and |amount difference| <= Rs 1, one to one",
           "unit": "bill (the three qualities of one bill resample together in 'all')",
           "modes": {"stored": "heads as B7 recorded them (16 Nov readings)",
                     "current": "OCR text re-parsed, LLM lines re-classified with today's "
                                "code; post hoc (the word-join fix was written from B7 failures)"},
           "payable_exact_sources": {"stored": str(B7_STORED.relative_to(ROOT)),
                                     "current": str(B7_CURRENT.relative_to(ROOT))},
           "arms": {}}
    inputs = [B7_CASES, B7_RUNS / "SHA256SUMS"]
    for arm in B7_ARMS:
        path = B7_RUNS / f"{arm}.rows.jsonl"
        inputs.append(path)
        rows = rescore.load_rows(arm)
        res = {}
        for mode in ("stored", "current"):
            res[mode] = {"readings": len(rows),
                         "payable_exact": _payable(B7_STORED if mode == "stored" else B7_CURRENT,
                                                   arm, mode)}
            for rule, strict in (("strict", True), ("payable_heads", False)):
                recs: dict[str, list] = {}
                for r in rows:
                    lines = r["lines"] if mode == "stored" else rescore.current_lines(arm, r)[0]
                    read = [(ln["head"], float(ln["amount"])) for ln in lines]
                    for h, tp, fp, fn in match_lines(truth[r["case"]], read,
                                                     heads_on_non_payable=strict):
                        recs.setdefault(r["quality"], []).append((r["case"], h, tp, fp, fn))
                res[mode][rule] = {
                    "all": f1_report([x for v in recs.values() for x in v], seed=SEED,
                                     unit_name="bill"),
                    "by_quality": {q: f1_report(v, seed=SEED, unit_name="bill")
                                   for q, v in sorted(recs.items())}}
        out["arms"][arm] = res
        for rule in ("strict", "payable_heads"):
            s, c = res["stored"][rule]["all"]["micro"], res["current"][rule]["all"]["micro"]
            print(f"{arm:<18} {rule:<13} line F1 stored {s['f1']} {s['f1_ci']}  "
                  f"current {c['f1']} {c['f1_ci']}", flush=True)
    write_json(B7_OUT, out, script=__file__, seed=SEED, inputs=inputs)
    return out


B7W_OUT = ROOT / "results" / "b7_wrongful_f1.json"


def run_b7_wrongful(out_path: Path = B7W_OUT) -> dict:
    """B7 wrongful-deduction F1 per reader, re-run end to end on the stored readings.

    The engine and the audit run again on each stored reading (as
    ``scripts/rescore_b7_heads.py`` does; no reading repeated, $0). The pooled
    counts are checked against the published ones: where today's code gives
    other counts than the file the headline cites, the row says so and the
    headline's own counts stay the record.

    **The published counts reproduce only with the code they were made with.**
    Letters v2 were priced by the engine of 16 Nov; today's engine (L8(b)
    ambulance and later changes) prices some co-pay and room deductions
    differently, so on today's code even the true lines raise false flags. The
    record (``results/b7_wrongful_f1.json``) is therefore run on the tree of
    ``8a87c21`` (the commit of ``results/b7_rescore_after_wordjoin_all.json``),
    whose counts equal both published files for every arm::

        git archive 8a87c21 src scripts data/benchmarks/b7 results/b7_readers_v2.json | tar -x -C <dir>
        # copy into <dir>: runs/b7/, results/b7_rescore_after_wordjoin_all.json,
        # scripts/score_f1.py, src/bima/eval/f1.py; then, in <dir>:
        python scripts/score_f1.py b7wrongful --out results/b7_wrongful_f1.json

    Run here on today's code it writes ``--out results/b7_wrongful_f1_today.json``.
    """
    _check_sums()
    rescore = _load_script("rescore_b7_heads")
    b7 = rescore.b7
    from bima.schemas.claim import ClaimInput
    from bima.schemas.policy_spec import PolicySpec

    cases = {c["claim_id"]: c for c in json.loads(B7_CASES.read_text(encoding="utf-8"))}
    letters = json.loads(b7.LETTERS_V2.read_text(encoding="utf-8"))["letters"]
    refs = {}
    for k, case in cases.items():
        claim = ClaimInput.model_validate(case["claim"])
        refs[k] = b7.engine_on(PolicySpec.model_validate(case["spec"]), claim,
                               b7.true_lines(claim))[1].payable_amount
    out = {"synthetic": "every bill and letter is synthetic", "letters": "v2",
           "unit": "bill (letter); the three qualities of one bill resample together",
           "arms": {}}
    inputs = [B7_CASES, b7.LETTERS_V2, B7_RUNS / "SHA256SUMS"]
    for arm in B7_ARMS[1:]:
        inputs.append(B7_RUNS / f"{arm}.rows.jsonl")
        rows = rescore.load_rows(arm)
        res = {}
        for mode, pub_path in (("stored", B7_STORED), ("current", B7_CURRENT)):
            recs, pay = [], 0
            for r in rows:
                lines = r["lines"] if mode == "stored" else rescore.current_lines(arm, r)[0]
                e2e = b7.end_to_end(cases[r["case"]], lines, letters[r["case"]], refs[r["case"]])
                pay += bool(e2e["payable_exact"])
                for d in e2e["deductions"]:
                    flagged = d["verdict"] == "not_supported"
                    recs.append((r["case"], "deduction", int(flagged and d["wrongful"]),
                                 int(flagged and not d["wrongful"]),
                                 int(d["wrongful"] and not flagged)))
                if not e2e["deductions"]:
                    recs.append((r["case"], "deduction", 0, 0, 0))
            rep = f1_report(recs, seed=SEED, unit_name="bill")
            pub = json.loads(pub_path.read_text(encoding="utf-8"))["arms"].get(arm, {})
            pub = pub.get(mode, pub) if mode == "current" else pub
            pw = (pub.get("all") or {}).get("wrongful_deductions")
            m = rep["micro"]
            same = bool(pw) and (m["tp"], m["fp"], m["fn"]) == (
                pw["flagged_true"], pw["flagged_false"], pw["missed"])
            res[mode] = {"f1": rep, "payable_exact_now": {"k": pay, "n": len(rows)},
                         "published": ({"tp": pw["flagged_true"], "fp": pw["flagged_false"],
                                        "fn": pw["missed"], "source": str(pub_path.relative_to(ROOT))}
                                       if pw else None),
                         "reproduces_published_counts": same}
            print(f"{arm:<18} {mode:<8} TP {m['tp']} FP {m['fp']} FN {m['fn']} F1 {m['f1']} "
                  f"{m['f1_ci']}  published {res[mode]['published']}  same={same}", flush=True)
        out["arms"][arm] = res
    out["all_published_counts_reproduced"] = all(
        m["reproduces_published_counts"] for a in out["arms"].values() for m in a.values())
    write_json(out_path, out, script=__file__, seed=SEED, inputs=inputs)
    return out


# ------------------------------------------------------------------ LifeSpec

LIFE_P = ROOT / "results" / "life_field_sample.json"
LIFE_R = ROOT / "results" / "lifespec_recall_sample.json"
LIFE_OUT = ROOT / "results" / "lifespec_f1.json"


def run_lifespec() -> dict:
    rec = json.loads(LIFE_R.read_text(encoding="utf-8"))
    cells = rec["cells"]
    unjudged = [c for c in cells if c.get("verdict") is None]
    if unjudged:
        sys.exit(f"{len(unjudged)} cells are not judged yet, e.g. {unjudged[0]['doc']}:{unjudged[0]['field']}")
    # verdict: tp (filled, right), fp (filled, wrong), fn (empty, document states it),
    # tn (empty, document does not state it), fp_fn (filled wrongly where the
    # document states another value: one FP and one FN).
    table = {"tp": (1, 0, 0), "fp": (0, 1, 0), "fn": (0, 0, 1), "tn": (0, 0, 0),
             "fp_fn": (0, 1, 1)}
    recs = [(c["doc"], c["field"], *table[c["verdict"]]) for c in cells]
    out = {"what": "LifeSpec precision, recall and F1 on the documents of the precision "
                   "sample (results/life_field_sample.json, seed 20261116), every field of "
                   "each document judged against the PDF text",
           "judged_by": rec["judged_by"], "documents": len({c['doc'] for c in cells}),
           "cells": len(cells), "f1": f1_report(recs, seed=SEED, unit_name="document")}
    write_json(LIFE_OUT, out, script=__file__, seed=SEED, inputs=[LIFE_P, LIFE_R])
    m = out["f1"]["micro"]
    print(f"LifeSpec: TP {m['tp']} FP {m['fp']} FN {m['fn']}  P {m['precision']} R {m['recall']} "
          f"F1 {m['f1']} {m['f1_ci']}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("a4", "b7", "b7wrongful", "lifespec"))
    ap.add_argument("--out", help="b7wrongful and a4: output path (default "
                    "results/b7_wrongful_f1.json, results/a4_wrongful_f1.json)")
    ap.add_argument("--in", dest="inp", help="a4 only: the A4 run to score (default "
                    "results/a4_claims_eval_text_postexcl02.json)")
    args = ap.parse_args()
    if args.what == "b7wrongful":
        run_b7_wrongful(ROOT / args.out if args.out else B7W_OUT)
        return
    if args.what == "a4":
        run_a4(ROOT / args.inp if args.inp else A4_IN, ROOT / args.out if args.out else A4_OUT)
        return
    {"a4": run_a4, "b7": run_b7, "lifespec": run_lifespec}[args.what]()


if __name__ == "__main__":
    main()
