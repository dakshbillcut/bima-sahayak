"""Re-score the fixed fact lock as a detector on the stored A1 step-5 first attempts.

    python scripts/a1_lock_rescore.py      # free, offline (runs/a1_eval/)

**Post hoc, on the same set.** The 28 Nov lock fixes (Hindi section words;
the figures in ``ask_policy``'s clause quotes, as passed to the model, in the
allow-list) were made after reading the step-5 disagreements, so this
re-score is not an independent test of them: it says how much of the
step-5 gap they close on the replies they were designed from.

For every first attempt a model wrote in step 5 (both models, dialogues and
explainer; ``runs/a1_eval/<arm>/*.jsonl``):

* **before**: what the step-5 lock reported on it (``lock_calls``), exactly as
  ``scripts/eval_a1_step5.py`` scores it;
* **after**: the current ``conversation.lock`` on the same text, with the
  same turn's allow-list plus what the fixed ``ask_policy`` now adds (the
  figures in each citation quote shown to the model, and its section);
* truth: the step-5 independent checker (``a1_step5_scoring.check``),
  unchanged.

Planted faults are re-run through the current lock on the same base replies.
Writes ``results/a1_lock_rescore.json``. Synthetic throughout.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import eval_a1_step5 as ev  # noqa: E402
from bima.advisor import evalkit  # noqa: E402
from bima.assistant import conversation as conv  # noqa: E402
from bima.assistant.lock import _section  # noqa: E402
from bima.runprov import stamp  # noqa: E402

OUT = ROOT / "results" / "a1_lock_rescore.json"


def ask_policy_results(tool_results: list) -> list[dict]:
    """The ask_policy outputs among a turn's tool results (by their shape)."""
    return [t for t in tool_results
            if isinstance(t, dict) and {"text", "abstained", "citations"} <= set(t)]


def new_facts(f: dict):
    facts = ev.facts_from(f["first_lock"]["facts"])
    for r in ask_policy_results(f["tool_results"]):
        for c in r["citations"]:
            facts = facts | conv.text_facts(c.get("quote") or "")
            if c.get("section"):
                facts.sections.add(_section(str(c["section"])))
    return facts


def units(fas: list[dict], which: str) -> tuple[list[dict], Counter]:
    per_unit, why = [], Counter()
    for f in fas:
        t = {v["kind"] for v in f["truth"]}
        p = {v["kind"] for v in f[which] if v["kind"] in ev.KINDS}
        per_unit.append({k: (int(k in t and k in p), int(k in p and k not in t),
                             int(k in t and k not in p)) for k in t | p})
        for k in t | p:
            if (k in t) != (k in p):
                why[("false alarm" if k in p else "miss", k)] += 1
    return per_unit, why


def slim(d: dict) -> dict:
    keep = ("tp", "fp", "fn", "precision", "recall", "f1", "f1_ci95")
    out = {"micro": {k: d["micro"][k] for k in keep if k in d["micro"]}}
    if "macro" in d:
        out["macro"] = d["macro"]
    out["per_class"] = {c: {k: v[k] for k in keep} for c, v in d["per_class"].items()}
    for k in d:
        if k not in ("micro", "macro", "per_class"):
            out[k] = d[k]
    return out


def main() -> None:
    fas = []
    for arm in ev.MODELS:
        rows = {}
        for path in sorted((ev.RUNS / arm).glob("*.jsonl")):
            for r in ev._read_rows(path):
                fa = r.get("first_attempt")
                if fa and fa.get("text"):
                    unit = (r.get("dialogue") or r.get("item"), r.get("turn", r.get("sample")))
                    rows[f"{path.stem}:{unit[0]}:{unit[1]}"] = fa
        for f in ev.first_attempts(arm):
            f["arm"] = arm
            f["tool_results"] = rows[f["unit"]]["tool_results"]
            fas.append(f)
    changed = []
    for f in fas:
        if f["first_lock"] is None:
            f["after"] = []
            continue
        out = conv.lock(f["text"], new_facts(f), f["lang"])
        f["after"] = out["violations"]
        b = sorted(v.get("raw") or "" for v in f["lock"])
        a = sorted(v.get("raw") or "" for v in f["after"])
        if a != b:
            changed.append({"arm": f["arm"], "unit": f["unit"], "before": b, "after": a,
                            "checker": sorted(v["raw"] for v in f["truth"])})
    before_u, before_why = units(fas, "lock")
    after_u, after_why = units(fas, "after")
    before = evalkit.by_class(before_u)
    after = evalkit.by_class(after_u)
    explainer = [f for f in fas if f["unit"].startswith("explainer")]
    body = {
        "synthetic": True,
        "post_hoc": "the fixes were made after reading these disagreements; same set",
        "first_attempts": len(fas),
        "by_arm": dict(Counter(f["arm"] for f in fas)),
        "before_step5_lock": slim(before),
        "after_fixed_lock": slim(after),
        "disagreements_before": {f"{a}: {k}": n for (a, k), n in sorted(before_why.items())},
        "disagreements_after": {f"{a}: {k}": n for (a, k), n in sorted(after_why.items())},
        "first_attempts_flagged": {
            "before": sum(bool(f["lock"]) for f in fas),
            "after": sum(bool(f["after"]) for f in fas)},
        "explainer_first_attempts_flagged": {
            "n": len(explainer),
            "before": sum(bool(f["lock"]) for f in explainer),
            "after": sum(bool(f["after"]) for f in explainer)},
        "planted_after": ev.planted(fas)["by_type"],
        "changed_replies": changed,
        "_provenance": stamp(script=__file__, seed=ev.SEED),
    }
    body["planted_after"] = slim(body["planted_after"])
    OUT.write_bytes((json.dumps(body, indent=1, ensure_ascii=False, default=str) + "\n")
                    .encode("utf-8"))
    show = {k: body[k] for k in ("first_attempts", "first_attempts_flagged",
                                 "explainer_first_attempts_flagged", "disagreements_before",
                                 "disagreements_after")}
    show["before"] = body["before_step5_lock"]["micro"]
    show["after"] = body["after_fixed_lock"]["micro"]
    show["macro_f1"] = (body["before_step5_lock"]["macro_f1"], body["after_fixed_lock"]["macro_f1"])
    print(json.dumps(show, indent=1, default=str))


if __name__ == "__main__":
    main()
