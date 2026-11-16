"""B7 steps 2-3: bill readers compared on the synthetic claim-understander benchmark.

Design (fixed before any reading): reports/B7_design.md, with its amendment of
16 Nov (letters v2; reading and scoring are separate steps).

Two steps:

1. ``--arm <arm>`` reads every image once and stores, per reading, the lines
   read, the reconciliation status and the time taken
   (``runs/b7/<arm>.rows.jsonl``, appended per reading; ``--resume`` skips
   what exists). Free arms here: ``truth`` (the generator's lines; the
   ceiling) and ``ocr_rules`` (RapidOCR from vendor/r7 -> rows after deskew ->
   ``bima.bills.lines``).
2. ``--summarise [--letters v1|v2]`` scores every stored reading against the
   true lines, then end to end: the engine on the lines read (everything else
   as the case states it, as the user confirms it on "My claim") and the
   audit against a letter set. Letters v1 are the benchmark's original
   letters; v2 are priced by the engine through the audit's own line
   conversion (``scripts/build_b7_letters_v2.py``).

Every result is synthetic.

    BIMA_DATA_ROOT=<data checkout> python scripts/run_b7_readers.py --arm truth
    BIMA_DATA_ROOT=<data checkout> python scripts/run_b7_readers.py --arm ocr_rules --resume
    python scripts/run_b7_readers.py --summarise --letters v2
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from decimal import Decimal
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("BIMA_OCR_VENDOR", str(ROOT / "vendor" / "r7"))

from bima.bills.lines import classify_head, parse_bill_text  # noqa: E402
from bima.bills.reader import read_document  # noqa: E402
from bima.claims.audit import Bill, NeedInput, _claim_lines, compare  # noqa: E402
from bima.claims.settlement import InsurerDeduction, Settlement, categorise  # noqa: E402
from bima.engine.claims import adjudicate  # noqa: E402
from bima.eval.stats import benjamini_hochberg, mcnemar_correctness  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
CASES = ROOT / "data" / "benchmarks" / "b7" / "cases.json"
LETTERS_V2 = ROOT / "data" / "benchmarks" / "b7" / "letters_v2.json"
IMAGES = DATA / "data" / "processed" / "b7" / "images"
RUNS = ROOT / "runs" / "b7"
QUALITIES = ("clean", "scan", "poor")
ARMS = ("truth", "truth_classified", "ocr_rules")
#: Scored by --summarise when their rows exist (scripts/run_b7_llm_readers.py).
LLM_ARMS = ("ocr_llm_haiku55", "ocr_llm_flashlite", "vision_haiku55", "vision_flashlite",
            "vision_sonnet55")
D = Decimal
TOL = D("1")


def score_lines(true_lines: list[tuple], read_lines: list[dict]) -> dict:
    """R7's rule: exact amount and description similarity >= 0.8."""
    used: set[int] = set()
    found = head_ok = payable_found = 0
    for desc, head, amount, np_ in true_lines:
        best, best_sim = None, 0.0
        for j, r in enumerate(read_lines):
            if j in used or abs(D(str(r["amount"])) - amount) > D("0.005"):
                continue
            sim = SequenceMatcher(None, desc.lower(), r["description"].lower()).ratio()
            if sim > best_sim:
                best, best_sim = j, sim
        if best is not None and best_sim >= 0.8:
            used.add(best)
            found += 1
            if not np_:
                payable_found += 1
                head_ok += read_lines[best]["head"] == head
    return {"true": len(true_lines), "found": found, "read": len(read_lines),
            "spurious": len(read_lines) - len(used),
            "payable_found": payable_found, "head_ok": head_ok}


def _bill(claim: ClaimInput, lines: list[dict]) -> Bill:
    return Bill(lines=tuple(lines), admission_date=claim.admission_date,
                discharge_date=claim.discharge_date, diagnosis=claim.diagnosis)


def engine_on(spec: PolicySpec, claim: ClaimInput, lines: list[dict]):
    """The engine on these lines, everything else as the case states it."""
    converted = _claim_lines(_bill(claim, lines))
    c = claim.model_copy(update={"lines": converted})
    return c, adjudicate(spec, c)


def settlement_of(letter: dict) -> Settlement:
    ds = [InsurerDeduction(description=d["reason"], amount=D(d["amount"]),
                           category=categorise(d["reason"]), reason=d["reason"],
                           source_line=i)
          for i, d in enumerate(letter["deductions"])]
    return Settlement(claimed=D(letter["gross"]), paid=D(letter["paid"]),
                      total_deducted=sum((d.amount for d in ds), D(0)), deductions=ds)


def true_lines(claim: ClaimInput) -> list[dict]:
    return [{"description": ln.description, "head": ln.head.value, "amount": float(ln.amount),
             "qty": float(ln.qty) if ln.qty is not None else None,
             "rate": float(ln.rate) if ln.rate is not None else None}
            for ln in claim.lines]


# ------------------------------------------------------------------ step 1


def read_one(case: dict, arm: str, quality: str) -> dict:
    row = {"case": case["claim_id"], "arm": arm, "quality": quality,
           "stratum": case["stratum"]}
    t0 = time.perf_counter()
    if arm == "truth":
        claim = ClaimInput.model_validate(case["claim"])
        row.update(lines=true_lines(claim), reconciliation_status="ok")
    elif arm == "truth_classified":
        # Control: perfect reading, heads from the same rule classifier every
        # reading arm uses, so reading errors and heading errors separate.
        claim = ClaimInput.model_validate(case["claim"])
        lines = [{**ln, "head": classify_head(ln["description"])} for ln in true_lines(claim)]
        row.update(lines=lines, reconciliation_status="ok")
    else:
        reading = read_document(data=(IMAGES / case["images"][quality]["file"]).read_bytes())
        if not reading.ok:
            row.update(error=reading.reason, lines=[], reconciliation_status="unread")
        else:
            parsed = parse_bill_text(reading.text)
            # The OCR text is kept so the OCR-then-LLM arms reuse this reading.
            row.update(text=reading.text, lines=[ln.as_dict() for ln in parsed.lines],
                       reconciliation_status=parsed.reconciliation()["status"],
                       skew_degrees=[round(a, 2) for a in reading.skew_degrees])
    row["seconds"] = round(time.perf_counter() - t0, 2)
    return row


def run(arm: str, resume: bool, limit: int | None) -> None:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{arm}.rows.jsonl"
    done = set()
    if resume and path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if "lines" in r and isinstance(r["lines"], list):
                done.add((r["case"], r["quality"]))
    elif path.exists():
        path.unlink()
    qualities = ("text",) if arm.startswith("truth") else QUALITIES
    todo = [(c, q) for c in cases for q in qualities if (c["claim_id"], q) not in done]
    if limit:
        todo = todo[:limit]
    print(f"{arm}: {len(done)} done, {len(todo)} to do", flush=True)
    with path.open("a", encoding="utf-8") as fh:
        for k, (case, q) in enumerate(todo, 1):
            row = read_one(case, arm, q)
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            if k % 10 == 0 or k == len(todo):
                print(f"  {k}/{len(todo)}  {case['claim_id']} {q}  {row['seconds']}s  "
                      f"{len(row['lines'])} lines", flush=True)


# ------------------------------------------------------------------ step 2


def end_to_end(case: dict, lines: list[dict], letter: dict, reference: Decimal) -> dict:
    spec = PolicySpec.model_validate(case["spec"])
    claim = ClaimInput.model_validate(case["claim"])
    try:
        c, adj = engine_on(spec, claim, lines)
    except NeedInput as exc:
        return {"payable": None, "payable_exact": False, "e2e_error": str(exc), "deductions": [],
                "owed_error": None}
    out = {"payable": float(adj.payable_amount),
           "payable_exact": abs(adj.payable_amount - reference) <= TOL}
    cmp = compare(spec, c, adj, settlement_of(letter))
    by_index = {i["letter_index"]: i for i in cmp["items"]}
    out["deductions"] = [
        {"rule": d["rule"], "wrongful": d["wrongful"],
         "verdict": by_index[i]["verdict"] if i in by_index else "missing"}
        for i, d in enumerate(letter["deductions"])]
    got = cmp["amount_you_may_be_owed"]
    owed_true = D(letter["owed"])
    out["owed_error"] = float(abs(D(str(got)) - owed_true)) if got is not None else None
    return out


def wilson(k: int, n: int) -> list[float] | None:
    if not n:
        return None
    z = 1.959964
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return [round(centre - half, 4), round(centre + half, 4)]


def cluster_ci(values_by_case: dict[str, list[float]], seed: int = 20261116,
               reps: int = 10_000) -> list[float] | None:
    keys = list(values_by_case)
    if not keys:
        return None
    rng = random.Random(seed)
    stats = []
    for _ in range(reps):
        sample = [rng.choice(keys) for _ in keys]
        vals = [v for k in sample for v in values_by_case[k]]
        stats.append(sum(vals) / len(vals))
    stats.sort()
    return [round(stats[int(0.025 * reps)], 4), round(stats[int(0.975 * reps) - 1], 4)]


def summarise_rows(rows: list[dict]) -> dict:
    n = len(rows)
    read = [r for r in rows if r["lines"]]
    tl = sum(r["score"]["true"] for r in rows)
    found = sum(r["score"]["found"] for r in rows)
    by_case: dict[str, list[float]] = {}
    for r in rows:
        by_case.setdefault(r["case"], []).append(r["score"]["found"] / r["score"]["true"])
    pf = sum(r["score"]["payable_found"] for r in rows)
    head_ok = sum(r["score"]["head_ok"] for r in rows)
    all_found = sum(r["score"]["found"] == r["score"]["true"] for r in rows)
    recon = sum(r["reconciliation_status"] == "ok" for r in rows)
    pay = sum(bool(r["e2e"]["payable_exact"]) for r in rows)
    flags = [d for r in rows for d in r["e2e"]["deductions"]]
    tp = sum(d["wrongful"] and d["verdict"] == "not_supported" for d in flags)
    fp = sum((not d["wrongful"]) and d["verdict"] == "not_supported" for d in flags)
    fn = sum(d["wrongful"] and d["verdict"] != "not_supported" for d in flags)
    unclear = sum(d["wrongful"] and d["verdict"] == "unclear" for d in flags)
    owed = [r["e2e"]["owed_error"] for r in rows if r["e2e"]["owed_error"] is not None]
    secs = sorted(r["seconds"] for r in rows)
    return {
        "readings": n, "unread": n - len(read),
        "line_recall": round(found / tl, 4) if tl else None,
        "line_recall_cluster95": cluster_ci(by_case),
        "bills_all_lines_found": {"k": all_found, "n": n, "wilson95": wilson(all_found, n)},
        "head_accuracy_payable_found": round(head_ok / pf, 4) if pf else None,
        "spurious_lines_per_bill": round(sum(r["score"]["spurious"] for r in rows) / n, 3) if n else None,
        "reconciled": {"k": recon, "n": n, "wilson95": wilson(recon, n)},
        "payable_exact": {"k": pay, "n": n, "wilson95": wilson(pay, n)},
        "wrongful_deductions": {
            "flagged_true": tp, "flagged_false": fp, "missed": fn, "missed_as_unclear": unclear,
            "precision": round(tp / (tp + fp), 4) if tp + fp else None,
            "precision_wilson95": wilson(tp, tp + fp),
            "recall": round(tp / (tp + fn), 4) if tp + fn else None,
            "recall_wilson95": wilson(tp, tp + fn)},
        "owed_exact": {"k": sum(e <= 1 for e in owed), "n": len(owed),
                       "wilson95": wilson(sum(e <= 1 for e in owed), len(owed))},
        "owed_mean_abs_error_rs": round(sum(owed) / len(owed), 2) if owed else None,
        "cost_usd_total": round(sum(float(r.get("cost") or 0) for r in rows), 4),
        "cost_usd_per_bill": round(sum(float(r.get("cost") or 0) for r in rows) / n, 5) if n else None,
        "seconds_median": secs[len(secs) // 2] if secs else None,
        "seconds_p95": secs[int(0.95 * (len(secs) - 1))] if secs else None,
    }


def primary_test(per_case: dict[str, dict[tuple[str, str], dict]]) -> dict:
    """The pre-registered primary comparison (reports/B7_design.md): on poor
    images, bills with every line found, ocr_rules v. each LLM arm, paired by
    case, McNemar, Benjamini-Hochberg across the LLM arms. End-to-end payable
    exact is compared the same way as the secondary (its own BH family)."""
    base = per_case.get("ocr_rules", {})
    out, p_lines, p_pay, labels = {}, [], [], []
    for arm in LLM_ARMS:
        rows = per_case.get(arm)
        if not rows:
            continue
        cases = sorted(c for (c, q) in rows if q == "poor" and (c, "poor") in base)
        if not cases:
            continue
        a = [base[(c, "poor")] for c in cases]
        b = [rows[(c, "poor")] for c in cases]
        all_a = [r["score"]["found"] == r["score"]["true"] for r in a]
        all_b = [r["score"]["found"] == r["score"]["true"] for r in b]
        pay_a = [bool(r["e2e"]["payable_exact"]) for r in a]
        pay_b = [bool(r["e2e"]["payable_exact"]) for r in b]
        m1, m2 = mcnemar_correctness(all_a, all_b), mcnemar_correctness(pay_a, pay_b)
        out[arm] = {
            "n_cases": len(cases),
            "all_lines_found": {"ocr_rules": sum(all_a), arm: sum(all_b),
                                "ocr_rules_only": m1.b, f"{arm}_only": m1.c, "p": m1.p_value},
            "payable_exact": {"ocr_rules": sum(pay_a), arm: sum(pay_b),
                              "ocr_rules_only": m2.b, f"{arm}_only": m2.c, "p": m2.p_value}}
        p_lines.append(m1.p_value)
        p_pay.append(m2.p_value)
        labels.append(arm)
    for fam, ps in (("all_lines_found", p_lines), ("payable_exact", p_pay)):
        for c in benjamini_hochberg(ps, labels):
            out[c.label][fam].update(p_bh=float(f"{c.p_adj:.3g}"), significant_bh=bool(c.significant))
    return {"test": "McNemar, poor images, paired by case; BH across LLM arms "
                    "(primary: all lines found; secondary: payable exact)", "arms": out}


def summarise(letters: str) -> None:
    cases = {c["claim_id"]: c for c in json.loads(CASES.read_text(encoding="utf-8"))}
    if letters == "v2":
        letter_set = json.loads(LETTERS_V2.read_text(encoding="utf-8"))["letters"]
    else:
        letter_set = {k: c["letter"] for k, c in cases.items()}
    refs = {}
    for k, case in cases.items():
        spec = PolicySpec.model_validate(case["spec"])
        claim = ClaimInput.model_validate(case["claim"])
        refs[k] = engine_on(spec, claim, true_lines(claim))[1].payable_amount
    out = {"synthetic": True, "design": "reports/B7_design.md", "letters": letters,
           "letters_consistent_with_engine": sum(
               abs(D(str(letter_set[k]["correct_payable"])) - refs[k]) <= TOL for k in cases),
           "arms": {}}
    per_case: dict[str, dict[tuple[str, str], dict]] = {}
    inputs = [CASES] + ([LETTERS_V2] if letters == "v2" else [])
    for arm in ARMS + LLM_ARMS:
        path = RUNS / f"{arm}.rows.jsonl"
        if not path.exists():
            continue
        inputs.append(path)
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        rows = [r for r in rows if isinstance(r.get("lines"), list)]
        # One reading per (case, quality): two runs once appended to the same
        # file (16 Nov); their readings were identical, the first is kept.
        firsts: dict[tuple[str, str], dict] = {}
        for r in rows:
            firsts.setdefault((r["case"], r["quality"]), r)
        out.setdefault("duplicate_readings_dropped", {})[arm] = len(rows) - len(firsts)
        rows = list(firsts.values())
        for r in rows:
            case = cases[r["case"]]
            claim = ClaimInput.model_validate(case["claim"])
            truth = [(ln.description, ln.head.value, ln.amount, ln.is_non_payable)
                     for ln in claim.lines]
            r["score"] = score_lines(truth, r["lines"])
            r["e2e"] = end_to_end(case, r["lines"], letter_set[r["case"]], refs[r["case"]])
        by_q = {q: summarise_rows([r for r in rows if r["quality"] == q])
                for q in sorted({r["quality"] for r in rows})}
        out["arms"][arm] = {"all": summarise_rows(rows), "by_quality": by_q}
        per_case[arm] = {(r["case"], r["quality"]): r for r in rows}
    out["primary"] = primary_test(per_case)
    out["machine"] = "lab PC, CPU only for OCR (RapidOCR 1.4.4, onnxruntime 1.20.1)"
    target = ROOT / "results" / f"b7_readers_{letters}.json"
    write_json(target, out, script=__file__, inputs=inputs)
    print(json.dumps({a: v["all"] for a, v in out["arms"].items()}, indent=1)[:5000])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=ARMS)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--summarise", action="store_true")
    ap.add_argument("--letters", choices=("v1", "v2"), default="v2")
    args = ap.parse_args()
    if args.summarise:
        summarise(args.letters)
    elif args.arm:
        run(args.arm, args.resume, args.limit)
    else:
        ap.error("give --arm or --summarise")


if __name__ == "__main__":
    main()
