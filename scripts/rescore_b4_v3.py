"""Section 7.5 (B4 checkers on LLM drafts) re-scored in the wording order (owner, 28 Nov 2026).

    BIMA_DATA_ROOT="C:/Users/dc163/Desktop/Minor Project_DakshAmey" python scripts/rescore_b4_v3.py

No model is called. The stored September run (``runs/b4_scaled/results.json``:
100 synthetic claims from the first generator, seed 11; chain-of-thought
drafts by Haiku 4.5 and Gemini 2.5 Flash-Lite; every checker's flag and final
answer) is re-scored against a reference re-keyed by the stage order alone:
the stored truth plus the difference the wording order makes on that claim
(``adjudicate(order="wording") - adjudicate(order="cap_first")``), as
``data/benchmarks/*/keys_v3.json`` does for B3 and B7.

* LLM checkers (self-consistency, chain-of-verification, the two judges,
  the line-item gate): their flags and final answers are kept as stored; only
  the reference moves.
* The deterministic gate: its flags are recomputed with today's gate in the
  stage order of the reading, and a flagged draft is replaced by the engine's
  answer in that order (the stored pipeline replaced it by the stored truth).

The ``v1`` reading (stored truth, cap-first gate) must reproduce the stored
``summaries`` (drafts wrong, before, after, miss rate, false-alarm rate) for
every arm, or the script stops. Writes ``results/b4_rescore_v3.json``.
Synthetic claims and drafts.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import CAP_FIRST, WORDING, adjudicate, stage_order  # noqa: E402
from bima.eval.gate import gate  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

RUNS = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "runs" / "b4_scaled" / "results.json"
OUT = ROOT / "results" / "b4_rescore_v3.json"
TOL = 1.0


def _demo():
    spec = importlib.util.spec_from_file_location("demo_synthetic_bills",
                                                  ROOT / "scripts" / "demo_synthetic_bills.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def summarise(rows: list[dict], truth: list[float]) -> dict:
    n = len(rows)
    wrong = [r["draft"] is None or abs(r["draft"] - t) > TOL for r, t in zip(rows, truth, strict=True)]
    final_wrong = [r["final"] is None or abs(r["final"] - t) > TOL
                   for r, t in zip(rows, truth, strict=True)]
    nw = sum(wrong)
    miss = sum(1 for w, r in zip(wrong, rows, strict=True) if w and not r["flagged"])
    fa = sum(1 for w, r in zip(wrong, rows, strict=True) if not w and r["flagged"])
    det = wilson(nw - miss, nw) if nw else None
    fau = wilson(fa, n - nw) if n - nw else None
    return {"n": n, "n_draft_wrong": nw, "exact_before": round((n - nw) / n, 4),
            "exact_after": round(sum(not w for w in final_wrong) / n, 4),
            "flagged_wrong": nw - miss, "missed": miss,
            "miss_rate": round(miss / nw, 4) if nw else None,
            "detection_wilson_95": [round(det.lo, 4), round(det.hi, 4)] if det else None,
            "false_alarms": fa, "false_alarm_rate": round(fa / (n - nw), 4) if n - nw else None,
            "false_alarm_wilson_95": [round(fau.lo, 4), round(fau.hi, 4)] if fau else None}


def main() -> None:
    data = json.loads(RUNS.read_text(encoding="utf-8"))
    demo = _demo()
    exempt = ["pharmacy", "consumables", "implant"]
    cases = [(demo.spec_for(b.sum_insured, exempt=exempt), b.claim)
             for b in generate_corpus(data["n_claims"], seed=11, version=1)]
    pay = {o: [adjudicate(s, c, order=o).payable_amount for s, c in cases] for o in (CAP_FIRST, WORDING)}
    moved = [cases[i][1].claim_id for i in range(len(cases)) if pay[CAP_FIRST][i] != pay[WORDING][i]]
    stored = {s["arm"]: s for s in data["summaries"]}
    out: dict = {"synthetic": True, "source": "runs/b4_scaled/results.json (BIMA_DATA_ROOT)",
                 "reference_v3": "stored truth + (engine wording order - engine cap first)",
                 "claims_moved_by_order": moved, "arms": {}}
    for arm, rows in data["checks"].items():
        assert [r["claim_id"] for r in rows] == [c.claim_id for _, c in cases], arm
        cell = {}
        for reading, order in (("v1", CAP_FIRST), ("v3", WORDING)):
            truth = [r["truth"] for r in rows]
            if reading == "v3":
                truth = [float(Decimal(str(t)) + pay[WORDING][i] - pay[CAP_FIRST][i])
                         for i, t in enumerate(truth)]
            use = rows
            if arm.endswith("/deterministic_gate") and reading == "v3":
                use = []
                with stage_order(order):
                    for (spec, claim), r, t in zip(cases, rows, truth, strict=True):
                        draft = None if r["draft"] is None else Decimal(str(r["draft"]))
                        flagged = gate(spec, claim, draft).flagged
                        use.append({**r, "flagged": flagged, "final": t if flagged else r["draft"]})
            cell[reading] = summarise(use, truth)
        s = stored.get(arm)
        v1 = cell["v1"]
        if s is not None and (v1["n_draft_wrong"] != s["n_draft_wrong"]
                              or abs(v1["exact_before"] - s["exact_before"]) > 1e-9
                              or abs(v1["exact_after"] - s["exact_after"]) > 1e-9
                              or (s["miss_rate"] is not None
                                  and abs(v1["miss_rate"] - s["miss_rate"]) > 1e-4)
                              or (s["false_alarm_rate"] is not None
                                  and abs(v1["false_alarm_rate"] - s["false_alarm_rate"]) > 1e-4)):
            sys.exit(f"{arm}: v1 does not reproduce the stored summary ({v1} v. {s}); stop")
        cell["v1"]["reproduces_stored_summary"] = s is not None
        out["arms"][arm] = cell
        print(f"{arm:38} v1 wrong {v1['n_draft_wrong']} before {v1['exact_before']} after "
              f"{v1['exact_after']} miss {v1['miss_rate']} FA {v1['false_alarm_rate']} | v3 wrong "
              f"{cell['v3']['n_draft_wrong']} before {cell['v3']['exact_before']} after "
              f"{cell['v3']['exact_after']} miss {cell['v3']['miss_rate']} FA "
              f"{cell['v3']['false_alarm_rate']}")
    write_json(OUT, out, script=__file__, seed=11, inputs=[RUNS])


if __name__ == "__main__":
    main()
