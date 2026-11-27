"""A1 step 3, development pilot: a few live orchestrator turns, under the ledger.

Not the step-5 evaluation (50 dialogues, two models, pre-registered). This
checks that the tool loop, the lock and the fallback work against the real
API, and measures what a turn costs, so step 5 can be projected. The cost
projection was written in reports/A1_advisor.md section 5 before this ran.

Every response is cached under data/cache/a1_turn/, so a re-run costs nothing
and the demo can replay these turns offline. Charged to cap A1_advisor.

    python scripts/pilot_a1_turn.py [--models claude-haiku-5-5 claude-sonnet-5-5]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.assistant import conversation  # noqa: E402
from bima.assistant.model import ModelClient  # noqa: E402
from bima.personal.policy import load_spec  # noqa: E402
from bima.runprov import stamp  # noqa: E402

TODAY = date(2026, 11, 27)
OUT = ROOT / "results" / "a1_turn_pilot.json"
#: Stop the pilot if it has spent this much (the projection is ~$0.25).
STOP_USD = 1.00

#: Dialogues: (name, [(message, extra payload)]). Synthetic, written for the pilot.
DIALOGUES = [
    ("en_family", [("Which health policy should we look at? I am 38, my wife is 36 and we "
                    "plan a baby.", {}),
                   ("5 lakh cover, hospital prices about 2x", {}),
                   ("skip", {}),
                   ("Why is the first one first? What would we pay for the delivery?", {})]),
    ("hi_father", [("मेरे पापा की उम्र चौंसठ साल है, उनके लिए कौन सी हेल्थ पॉलिसी ठीक रहेगी?", {}),
                   ("दस लाख", {}), ("नहीं", {})]),
    ("en_explain", [("Does this policy cover ambulance charges?",
                     {"policy": "c7129fd19a356f30"}),
                    ("What does co-payment mean?", {"policy": "c7129fd19a356f30"})]),
]


def run_dialogue(name, turns, model, spent) -> tuple[list[dict], float]:
    profile, asking, history, rows = {}, None, [], []
    for message, extra in turns:
        if spent >= STOP_USD:
            rows.append({"message": message, "skipped": f"pilot stop at ${STOP_USD}"})
            continue
        payload = {"message": message, "profile": profile, "asking": asking,
                   "use_model": True, "history": history}
        if extra.get("policy"):
            payload["_spec"] = load_spec(extra["policy"])
        client = ModelClient(model, live=True, purpose=f"A1 turn pilot {name}")
        r = conversation.turn(payload, today=TODAY, client=client)
        spent += client.spent_usd
        rep = r["reply"]
        rows.append({"message": message, "source": rep["source"], "attempts": rep["attempts"],
                     "fell_back": rep["fell_back"], "fallback_reason": rep["fallback_reason"],
                     "model_violations": rep["model_violations"],
                     "lock_passed": rep["lock"]["passed"], "text": rep["text"],
                     "calls": len(client.calls),
                     "cached_calls": sum(c.cached for c in client.calls),
                     "tools": [c["tool"] for c in r["tool_calls"] if c.get("by") == "model"],
                     "cost_usd": round(client.spent_usd, 6),
                     "input_tokens": sum(c.response.get("usage", {}).get("input_tokens", 0)
                                         for c in client.calls if not c.cached),
                     "output_tokens": sum(c.response.get("usage", {}).get("output_tokens", 0)
                                          for c in client.calls if not c.cached),
                     "next_question": r["next_question"]})
        profile, asking = r["profile"], r["next_question"]
        history += [{"role": "user", "text": message}, {"role": "assistant", "text": rep["text"]}]
    return rows, spent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["claude-haiku-5-5"])
    ap.add_argument("--out", default=str(OUT.relative_to(ROOT)))
    args = ap.parse_args()
    spent, out = 0.0, {}
    for model in args.models:
        out[model] = {}
        for name, turns in DIALOGUES:
            rows, spent = run_dialogue(name, turns, model, spent)
            out[model][name] = rows
    summary = {}
    for model, ds in out.items():
        rows = [r for d in ds.values() for r in d if "skipped" not in r]
        summary[model] = {
            "turns": len(rows), "model_replies": sum(r["source"] == "model" for r in rows),
            "regenerated": sum(r["attempts"] == 2 for r in rows),
            "fell_back": sum(r["fell_back"] for r in rows),
            "lock_passed_on_returned_text": sum(r["lock_passed"] for r in rows),
            "cost_usd": round(sum(r["cost_usd"] for r in rows), 6),
            "cost_per_turn_usd": round(sum(r["cost_usd"] for r in rows) / max(len(rows), 1), 6)}
    body = {"summary": summary, "dialogues": out, "synthetic": True,
            "note": "Synthetic development dialogues; not the step-5 evaluation.",
            "_provenance": stamp(script=__file__, seed=None, inputs=[])}
    (ROOT / args.out).write_bytes((json.dumps(body, indent=1, ensure_ascii=False, default=str) + "\n")
                    .encode("utf-8"))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
