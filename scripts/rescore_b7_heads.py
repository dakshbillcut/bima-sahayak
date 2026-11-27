"""Re-score B7's stored readings with the current line reader and head classifier.

No reading is repeated and nothing is paid for: every arm's readings are the
ones B7 stored (``runs/b7/<arm>.rows.jsonl``, 16 Nov 2026). What changes is
the code that turns a reading into lines with charge heads:

* ``ocr_rules``: the stored OCR text goes through today's
  ``bima.bills.lines.parse_bill_text`` (heads from today's ``classify_head``);
* LLM arms: each stored line keeps its description and amount; its head comes
  from today's ``classify_head``, as B7 scored them (amendment 2).

Two scores per arm: ``stored`` (heads as B7 recorded them) and ``current``
(re-parsed or re-classified now). Both go through the same end-to-end scorer
as B7 (``scripts/run_b7_readers.py``: engine on the lines read, audit against
letters v2), so the difference between them is the code change alone.

**These are not first looks.** B7's results were published, and the OCR
word-join fix in ``classify_head`` was written from B7's failure examples. A
gain here shows the fix works on the failures it was written for; it is not a
held-out estimate. Every bill is synthetic.

    BIMA_DATA_ROOT=<data checkout> python scripts/rescore_b7_heads.py --out results/b7_rescore_<label>.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.bills.lines import classify_head, parse_bill_text  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402

_spec = importlib.util.spec_from_file_location("run_b7_readers", ROOT / "scripts" / "run_b7_readers.py")
b7 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b7)

ARMS = ("ocr_rules", "ocr_llm_haiku55", "ocr_llm_flashlite", "vision_haiku55",
        "vision_flashlite", "vision_sonnet55")


def load_rows(arm: str) -> list[dict]:
    """One reading per (case, quality), the first kept, as B7's summariser does."""
    path = b7.RUNS / f"{arm}.rows.jsonl"
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    firsts: dict[tuple[str, str], dict] = {}
    for r in rows:
        if isinstance(r.get("lines"), list):
            firsts.setdefault((r["case"], r["quality"]), r)
    return list(firsts.values())


def current_lines(arm: str, row: dict) -> tuple[list[dict], str]:
    """(lines, reconciliation status) from the stored reading, with today's code."""
    if arm == "ocr_rules":
        if "text" not in row:
            return row["lines"], row["reconciliation_status"]
        parsed = parse_bill_text(row["text"])
        return [ln.as_dict() for ln in parsed.lines], parsed.reconciliation()["status"]
    lines = [{**ln, "head": classify_head(ln["description"])} for ln in row["lines"]]
    return lines, row["reconciliation_status"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="results/b7_rescore_<label>.json")
    ap.add_argument("--arms", nargs="*", default=list(ARMS))
    args = ap.parse_args()

    cases = {c["claim_id"]: c for c in json.loads(b7.CASES.read_text(encoding="utf-8"))}
    letters = json.loads(b7.LETTERS_V2.read_text(encoding="utf-8"))["letters"]
    refs = {}
    for k, case in cases.items():
        claim = ClaimInput.model_validate(case["claim"])
        refs[k] = b7.engine_on(PolicySpec.model_validate(case["spec"]), claim,
                               b7.true_lines(claim))[1].payable_amount

    out = {"synthetic": True, "letters": "v2",
           "what": "B7 stored readings re-scored; stored = heads as B7 recorded them, "
                   "current = re-parsed (ocr_rules) or re-classified (LLM arms) with today's code",
           "not_a_first_look": "B7 results were published before this re-score, and the "
                               "classify_head word-join fix was written from B7 failure examples",
           "arms": {}}
    inputs = [b7.CASES, b7.LETTERS_V2]
    for arm in args.arms:
        path = b7.RUNS / f"{arm}.rows.jsonl"
        if not path.exists():
            out["arms"][arm] = {"missing": str(path.relative_to(ROOT))}
            continue
        inputs.append(path)
        rows = load_rows(arm)
        scored = {}
        for mode in ("stored", "current"):
            mrows = []
            for r in rows:
                if mode == "stored":
                    lines, status = r["lines"], r["reconciliation_status"]
                else:
                    lines, status = current_lines(arm, r)
                case = cases[r["case"]]
                claim = ClaimInput.model_validate(case["claim"])
                truth = [(ln.description, ln.head.value, ln.amount, ln.is_non_payable)
                         for ln in claim.lines]
                mrows.append({**r, "lines": lines, "reconciliation_status": status,
                              "score": b7.score_lines(truth, lines),
                              "e2e": b7.end_to_end(case, lines, letters[r["case"]], refs[r["case"]])})
            by_q = {q: b7.summarise_rows([x for x in mrows if x["quality"] == q])
                    for q in sorted({x["quality"] for x in mrows})}
            scored[mode] = {"all": b7.summarise_rows(mrows), "by_quality": by_q}
        out["arms"][arm] = scored
        line = "  ".join(
            f"{q}: {scored['stored']['by_quality'][q]['payable_exact']['k']}"
            f"->{scored['current']['by_quality'][q]['payable_exact']['k']}"
            for q in scored["stored"]["by_quality"])
        print(f"{arm:<20} payable exact (stored->current)  {line}", flush=True)
    write_json(ROOT / args.out, out, script=__file__, inputs=inputs)
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
