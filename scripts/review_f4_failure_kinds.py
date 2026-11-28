"""Examiner finding F4: which claim-reader failures were visible on dev, and which only on test.

The A4 claim reader went from 26/140 to 140/140 on the test set after corrections made
using the 60-case development set (reports/A4_claim_understander.md 5.1 to 5.3). The
examiner asks whether the corrections came only from development-set failures.

Git history cannot settle that on its own: the untuned run
(``results/a4_claims_eval_v0_untuned.json``) scored all 200 cases, test rows included,
and was committed together with the evaluation script (which defines the split) and the
corrections, in one commit (bb0d1cd). What the stored rows *can* show is whether every
kind of failure seen on the test set was also present on the development set, so that
it could have been found there. This script counts, per split, every deduction item the
untuned reader got wrong (a wrongful deduction not called "not supported", or a correct
one called "not supported") and the bill-level failures (not reconciled, payout wrong),
and does the same for the first post-correction run (``results/a4_claims_eval.json``,
text readings only; its image rows are the separate OCR measurement).

    python scripts/review_f4_failure_kinds.py

No API call, no network. Synthetic bills and letters only.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

UNTUNED = ROOT / "results" / "a4_claims_eval_v0_untuned.json"
AFTER = ROOT / "results" / "a4_claims_eval.json"
OUT = ROOT / "results" / "review_f4_failure_kinds.json"

#: Commits read with `git log` on 28 Nov 2026 (see reports/review/RF.md, F4).
GIT_FACTS = {
    "untuned_run_commit": "bce03dc (dirty tree; 'A4: bill reader with deskew, claim endpoints, "
                          "and the claim pack')",
    "split_and_fixes_commit": "bb0d1cd ('A4 evaluation harness, and six reader and category "
                              "fixes it found on dev'): adds scripts/eval_a4_claims.py (the "
                              "1-60 dev / 61-200 test split), results/a4_claims_eval_v0_untuned.json "
                              "and the corrections, in one commit",
    "split_committed_before_first_test_scoring": False,
}


def item_failures(rows: list[dict]) -> Counter:
    """Count wrongly judged deduction items by (split, kind, label, verdict)."""
    out: Counter = Counter()
    for r in rows:
        for it in r.get("items") or []:
            wrongful_missed = it["label"] == "wrongful" and it["verdict"] != "not_supported"
            correct_flagged = it["label"] == "correct" and it["verdict"] == "not_supported"
            if wrongful_missed or correct_flagged:
                out[(r["split"], it["kind"], it["label"], it["verdict"])] += 1
    return out


def bill_failures(rows: list[dict]) -> Counter:
    """Count bills by (split, failure) for 'not reconciled' and 'payout wrong'."""
    out: Counter = Counter()
    for r in rows:
        if not r.get("reconciled"):
            out[(r["split"], "not_reconciled")] += 1
        if not r.get("pays_exact"):
            out[(r["split"], "payout_wrong")] += 1
    return out


def kinds_by_split(fails: Counter) -> dict[str, set[str]]:
    by: dict[str, set[str]] = {}
    for (split, kind, label, verdict) in fails:
        by.setdefault(split, set()).add(f"{kind}|{label}|{verdict}")
    return by


def text_rows(rows: list[dict]) -> list[dict]:
    """Rows read from text; the image rows (clean/scan/poor) are another measurement."""
    return [r for r in rows if r.get("reading", "text") == "text"]


def summarise(rows: list[dict]) -> dict:
    rows = text_rows(rows)
    items = item_failures(rows)
    bills = bill_failures(rows)
    by = kinds_by_split(items)
    dev, test = by.get("dev", set()), by.get("test", set())
    return {
        "item_failures": [{"split": s, "kind": k, "label": lab, "verdict": v, "n": n}
                          for (s, k, lab, v), n in sorted(items.items())],
        "bill_failures": [{"split": s, "failure": f, "n": n}
                          for (s, f), n in sorted(bills.items())],
        "failure_kinds_test_only": sorted(test - dev),
        "failure_kinds_dev_only": sorted(dev - test),
        "failure_kinds_both": sorted(dev & test),
    }


def main() -> None:
    from bima.runprov import write_json

    untuned = json.loads(UNTUNED.read_text(encoding="utf-8"))
    after = json.loads(AFTER.read_text(encoding="utf-8"))
    kind_cases = {}
    for r in text_rows(untuned["rows"]):
        for it in r.get("items") or []:
            kind_cases.setdefault(it["kind"], {"dev": 0, "test": 0})[r["split"]] += 1
    payload = {
        "question": "Were the A4 claim-reader corrections drawn only from development-set failures?",
        "git": GIT_FACTS,
        "untuned": summarise(untuned["rows"]),
        "after_corrections": summarise(after["rows"]),
        "injected_items_by_kind_and_split": kind_cases,
        "untuned_provenance": untuned["_provenance"]["git"] | {"utc": untuned["_provenance"]["utc"]},
        "after_provenance": after["_provenance"]["git"] | {"utc": after["_provenance"]["utc"]},
        "synthetic": "bills, settlement letters and people are synthetic",
    }
    write_json(OUT, payload, script=__file__, inputs=[UNTUNED, AFTER])
    u = payload["untuned"]
    print("test-only failure kinds (untuned):", u["failure_kinds_test_only"])
    print("dev-only failure kinds (untuned):", u["failure_kinds_dev_only"])
    print("after corrections, item failures:", payload["after_corrections"]["item_failures"])


if __name__ == "__main__":
    main()
