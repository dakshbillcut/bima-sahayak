"""Move the A1 voice spend from the clone's own ledger into the shared one.

On 25 Nov 2026 Track A's checkout ``Desktop/bima-sahayak`` was a separate git
clone with no ``BIMA_SPEND_LEDGER`` in its ``.env``. ``Ledger()`` therefore
used the clone's own ``results/spend.jsonl``, and the A1 voice evaluation (30
Sarvam speech-to-text calls) and six live checks (four speech to text, two
read-aloud) were charged there: 36 calls, 72 events, $0.0197, task
``A1_advisor``. The shared ledger (``Minor Project_DakshAmey/results/spend.jsonl``)
never saw them.

This appends those events to the shared ledger through
``Ledger.import_events``: each event unchanged (ids included) plus
``imported_from``, ``import_note`` and ``imported_utc``, under the ledger's
lock, skipping any already there. A second run adds nothing, so nothing is
counted twice. The clone's file is only read and is left as it is; from the
import on, the shared ledger is the one total and the clone's file is a copy
of 72 of its lines.

    python scripts/import_clone_spend.py                 # dry run: counts only
    python scripts/import_clone_spend.py --apply

The result (counts, dollars, both files' sha256 before and after) goes to
``results/spend_import_a1_voice.json``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.llm.budget import Ledger, shared_ledger  # noqa: E402
from bima.runprov import write_json  # noqa: E402

CLONE = Path(r"C:/Users/dc163/Desktop/bima-sahayak/results/spend.jsonl")
OUT = ROOT / "results" / "spend_import_a1_voice.json"
NOTE = ("A1 voice spend charged to the clone's own ledger on 25 Nov 2026 "
        "(Desktop/bima-sahayak had no BIMA_SPEND_LEDGER); moved by "
        "scripts/import_clone_spend.py, lead/product, 27 Nov 2026")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe(path: Path) -> dict:
    events = Ledger(path)._events()
    settled = [e for e in events if e["event"] == "settle"]
    return {"path": str(path), "sha256": sha(path), "events": len(events),
            "calls_settled": len(settled),
            "settled_usd": str(sum((Decimal(e["cost_usd"]) for e in settled), Decimal(0))),
            "tasks": sorted({e["task"] for e in events if "task" in e}),
            "models": sorted({e["model"] for e in events if "model" in e})}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=str(CLONE))
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    source = Path(args.source)
    shared = shared_ledger()
    before = {"source": describe(source), "shared_sha256": sha(shared.path),
              "shared_a1_advisor_settled_usd": str(shared.summary().tasks["A1_advisor"].settled)}
    have = {(e.get("id"), e["event"]) for e in shared._events()}
    pending = [e for e in Ledger(source)._events() if (e.get("id"), e["event"]) not in have]
    print(f"source: {before['source']['events']} events, "
          f"{before['source']['calls_settled']} settled calls, "
          f"${before['source']['settled_usd']}; not yet in the shared ledger: {len(pending)}")
    if not args.apply:
        print("dry run: nothing written (pass --apply)")
        return
    report = shared.import_events(source, note=NOTE)
    after = {"source_sha256": sha(source), "shared_sha256": sha(shared.path),
             "shared_a1_advisor_settled_usd": str(shared.summary().tasks["A1_advisor"].settled)}
    assert after["source_sha256"] == before["source"]["sha256"], "the source must not change"
    out = {"what": "A1 voice spend moved from the clone's ledger into the shared ledger",
           "note": NOTE, "shared_ledger": str(shared.path),
           "import": {k: str(v) for k, v in report.items()},
           "before": before, "after": after}
    write_json(OUT, out, script=__file__)
    print(json.dumps(out["import"], indent=1))
    print(f"A1_advisor settled: ${before['shared_a1_advisor_settled_usd']} -> "
          f"${after['shared_a1_advisor_settled_usd']}")


if __name__ == "__main__":
    main()
