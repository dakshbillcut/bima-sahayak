"""B7 steps 2-3: bill readers compared on the synthetic claim-understander benchmark.

Design (fixed before any reading): reports/B7_design.md.

Arms run here at no cost:
  truth      the generator's own lines; the ceiling for the audit
  ocr_rules  RapidOCR (vendor/r7) -> rows after deskew -> bima.bills.lines

Every case's room rate, days, dates, age and diagnosis are taken from the case,
as the user confirms them on the "My claim" screen; only the bill lines are read.
Rows are appended per reading to runs/b7/<arm>.rows.jsonl, so a killed run
resumes where it stopped (--resume). Every result is synthetic.

    BIMA_DATA_ROOT=<data checkout> python scripts/run_b7_readers.py --arm truth
    BIMA_DATA_ROOT=<data checkout> python scripts/run_b7_readers.py --arm ocr_rules --resume
    python scripts/run_b7_readers.py --summarise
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

from bima.bills.lines import parse_bill_text  # noqa: E402
from bima.bills.reader import read_document  # noqa: E402
from bima.claims.audit import Bill, NeedInput, _claim_lines, compare  # noqa: E402
from bima.claims.settlement import InsurerDeduction, Settlement, categorise  # noqa: E402
from bima.engine.claims import adjudicate  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
CASES = ROOT / "data" / "benchmarks" / "b7" / "cases.json"
IMAGES = DATA / "data" / "processed" / "b7" / "images"
RUNS = ROOT / "runs" / "b7"
OUT = ROOT / "results" / "b7_readers.json"
QUALITIES = ("clean", "scan", "poor")
ARMS = ("truth", "ocr_rules")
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


def _engine(spec: PolicySpec, claim: ClaimInput, lines: list[dict]):
    """The engine on these lines, everything else as the case states it."""
    converted = _claim_lines(_bill(claim, lines))
    c = claim.model_copy(update={"lines": converted})
    return c, adjudicate(spec, c)


def _settlement(letter: dict) -> Settlement:
    ds = [InsurerDeduction(description=d["reason"], amount=D(d["amount"]),
                           category=categorise(d["reason"]), reason=d["reason"],
                           source_line=i)
          for i, d in enumerate(letter["deductions"])]
    return Settlement(claimed=D(letter["gross"]), paid=D(letter["paid"]),
                      total_deducted=sum((d.amount for d in ds), D(0)), deductions=ds)


def _true_lines(claim: ClaimInput) -> list[dict]:
    return [{"description": ln.description, "head": ln.head.value, "amount": float(ln.amount),
             "qty": float(ln.qty) if ln.qty is not None else None,
             "rate": float(ln.rate) if ln.rate is not None else None}
            for ln in claim.lines]


def run_one(case: dict, arm: str, quality: str, reference: dict) -> dict:
    spec = PolicySpec.model_validate(case["spec"])
    claim = ClaimInput.model_validate(case["claim"])
    truth = [(ln.description, ln.head.value, ln.amount, ln.is_non_payable) for ln in claim.lines]
    row = {"case": case["claim_id"], "arm": arm, "quality": quality,
           "stratum": case["stratum"]}
    t0 = time.perf_counter()
    if arm == "truth":
        lines, recon = _true_lines(claim), {"status": "ok"}
    else:
        img = IMAGES / case["images"][quality]["file"]
        reading = read_document(data=img.read_bytes())
        if not reading.ok:
            row.update(error=reading.reason, seconds=round(time.perf_counter() - t0, 2))
            return row
        parsed = parse_bill_text(reading.text)
        lines = [ln.as_dict() for ln in parsed.lines]
        recon = parsed.reconciliation()
        row["skew_degrees"] = [round(a, 2) for a in reading.skew_degrees]
    row["seconds"] = round(time.perf_counter() - t0, 2)
    row["lines"] = score_lines(truth, lines)
    row["reconciled"] = recon["status"] == "ok"
    row["reconciliation_status"] = recon["status"]

    try:
        c, adj = _engine(spec, claim, lines)
    except NeedInput as exc:
        row.update(payable=None, payable_exact=False, error=str(exc))
        return row
    row["payable"] = float(adj.payable_amount)
    row["payable_reference"] = reference["payable"]
    row["payable_exact"] = abs(adj.payable_amount - D(str(reference["payable"]))) <= TOL

    letter = case["letter"]
    cmp = compare(spec, c, adj, _settlement(letter))
    by_index = {i["letter_index"]: i for i in cmp["items"]}
    row["deductions"] = [
        {"rule": d["rule"], "wrongful": d["wrongful"], "amount": float(D(d["amount"])),
         "verdict": by_index[i]["verdict"] if i in by_index else "missing",
         "unsupported_amount": by_index[i]["unsupported_amount"] if i in by_index else None}
        for i, d in enumerate(letter["deductions"])]
    owed_true = D(letter["owed"])
    got = cmp["amount_you_may_be_owed"]
    row["owed_true"] = float(owed_true)
    row["owed_got"] = got
    row["owed_error"] = float(abs(D(str(got)) - owed_true)) if got is not None else None
    return row


def _references(cases: list[dict]) -> dict[str, dict]:
    """The engine's payable on the true lines, through the same conversion."""
    out = {}
    for case in cases:
        spec = PolicySpec.model_validate(case["spec"])
        claim = ClaimInput.model_validate(case["claim"])
        _, adj = _engine(spec, claim, _true_lines(claim))
        out[case["claim_id"]] = {"payable": float(adj.payable_amount)}
    return out


def run(arm: str, resume: bool, limit: int | None) -> None:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    refs = _references(cases)
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{arm}.rows.jsonl"
    done = set()
    if resume and path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["case"], r["quality"]))
    elif path.exists():
        path.unlink()
    qualities = ("text",) if arm == "truth" else QUALITIES
    todo = [(c, q) for c in cases for q in qualities if (c["claim_id"], q) not in done]
    if limit:
        todo = todo[:limit]
    print(f"{arm}: {len(done)} done, {len(todo)} to do", flush=True)
    with path.open("a", encoding="utf-8") as fh:
        for k, (case, q) in enumerate(todo, 1):
            row = run_one(case, arm, q, refs[case["claim_id"]])
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            if k % 10 == 0 or k == len(todo):
                print(f"  {k}/{len(todo)}  {case['claim_id']} {q}  "
                      f"{row.get('seconds')}s  found {row.get('lines', {}).get('found')}"
                      f"/{row.get('lines', {}).get('true')}", flush=True)


# ------------------------------------------------------------------ summary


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
    errors = sum(1 for r in rows if "lines" not in r)
    ok = [r for r in rows if "lines" in r]
    true_lines = sum(r["lines"]["true"] for r in ok)
    found = sum(r["lines"]["found"] for r in ok)
    all_found = sum(r["lines"]["found"] == r["lines"]["true"] for r in ok)
    recall_by_case: dict[str, list[float]] = {}
    for r in ok:
        recall_by_case.setdefault(r["case"], []).append(r["lines"]["found"] / r["lines"]["true"])
    pf = sum(r["lines"]["payable_found"] for r in ok)
    head_ok = sum(r["lines"]["head_ok"] for r in ok)
    spurious = sum(r["lines"]["spurious"] for r in ok)
    reconciled = sum(r["reconciled"] for r in ok)
    pay_exact = sum(bool(r.get("payable_exact")) for r in rows)
    flags = [d for r in rows for d in r.get("deductions", [])]
    tp = sum(d["wrongful"] and d["verdict"] == "not_supported" for d in flags)
    fp = sum((not d["wrongful"]) and d["verdict"] == "not_supported" for d in flags)
    fn = sum(d["wrongful"] and d["verdict"] != "not_supported" for d in flags)
    unclear_wrongful = sum(d["wrongful"] and d["verdict"] == "unclear" for d in flags)
    owed = [r["owed_error"] for r in rows if r.get("owed_error") is not None]
    secs = sorted(r["seconds"] for r in rows if r.get("seconds") is not None)
    return {
        "readings": n, "reader_errors": errors,
        "line_recall": round(found / true_lines, 4) if true_lines else None,
        "line_recall_cluster95": cluster_ci(recall_by_case),
        "bills_all_lines_found": {"k": all_found, "n": len(ok), "wilson95": wilson(all_found, len(ok))},
        "head_accuracy_payable_found": round(head_ok / pf, 4) if pf else None,
        "spurious_lines_per_bill": round(spurious / len(ok), 3) if ok else None,
        "reconciled": {"k": reconciled, "n": len(ok), "wilson95": wilson(reconciled, len(ok))},
        "payable_exact": {"k": pay_exact, "n": n, "wilson95": wilson(pay_exact, n)},
        "wrongful_deductions": {
            "flagged_true": tp, "flagged_false": fp, "missed": fn,
            "missed_as_unclear": unclear_wrongful,
            "precision": round(tp / (tp + fp), 4) if tp + fp else None,
            "precision_wilson95": wilson(tp, tp + fp),
            "recall": round(tp / (tp + fn), 4) if tp + fn else None,
            "recall_wilson95": wilson(tp, tp + fn)},
        "owed_exact": {"k": sum(e <= 1 for e in owed), "n": len(owed),
                       "wilson95": wilson(sum(e <= 1 for e in owed), len(owed))},
        "owed_mean_abs_error_rs": round(sum(owed) / len(owed), 2) if owed else None,
        "seconds_median": secs[len(secs) // 2] if secs else None,
        "seconds_p95": secs[int(0.95 * (len(secs) - 1))] if secs else None,
    }


def summarise() -> None:
    out = {"synthetic": True, "design": "reports/B7_design.md", "arms": {}}
    inputs = [CASES]
    for arm in ARMS:
        path = RUNS / f"{arm}.rows.jsonl"
        if not path.exists():
            continue
        inputs.append(path)
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        by_q = {}
        for q in sorted({r["quality"] for r in rows}):
            by_q[q] = summarise_rows([r for r in rows if r["quality"] == q])
        out["arms"][arm] = {"all": summarise_rows(rows), "by_quality": by_q}
    out["machine"] = "lab PC, CPU only for OCR (RapidOCR 1.4.4, onnxruntime 1.20.1)"
    write_json(OUT, out, script=__file__, inputs=inputs)
    print(json.dumps(out, indent=1)[:6000])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=ARMS)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--summarise", action="store_true")
    args = ap.parse_args()
    if args.summarise:
        summarise()
    elif args.arm:
        run(args.arm, args.resume, args.limit)
    else:
        ap.error("give --arm or --summarise")


if __name__ == "__main__":
    main()
