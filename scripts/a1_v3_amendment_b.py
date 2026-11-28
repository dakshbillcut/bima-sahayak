"""A1 v3 amendment B (reports/A1_v3_prereg.md section 5b): a typed bill is the total.

Recorded AFTER the v3 score (395fb73). The owner decided on 28 Nov 2026 that a typed
"bill" is the total, room included: room = days x room rent, the rest is treatment.
The v3 items' engine figures (``scenario.engine`` in the hash-locked
``a1_explainer_questions.json``) were computed under the old reading (the bill as the
treatment, the room added on top). This script:

1. recomputes, for the 75 complete scenario items, the engine figures under the new
   reading (``tools.run_scenario(bill_total=...)``, admission 27 Nov 2026, tier 1) and
   writes them to a NEW file, ``data/benchmarks/a1_v3/a1_scenario_engine_amendment_b.json``
   (the locked file is not touched);
2. re-runs the TEMPLATE arm only (offline, free) on those 75 under the current code and
   scores it beside the result, post hoc, with ``a1_step5_scoring.scenario_engine_correct``
   against the amendment-B figures; and the old template rows against the old figures,
   as the baseline;
3. writes ``results/a1_v3_amendment_b.json``.

The Haiku replies were generated under the old reading and are not re-scored. Nothing
here changes the pre-registered v3 decision.

    python scripts/a1_v3_amendment_b.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import a1_step5_scoring as sc  # noqa: E402
import make_a1_step5_sets as s5  # noqa: E402
from bima.assistant import conversation as conv  # noqa: E402
from bima.assistant import tools  # noqa: E402
from bima.assistant.scenario import is_scenario, read_inputs  # noqa: E402
from bima.personal.policy import load_spec  # noqa: E402
from bima.runprov import write_json  # noqa: E402

BENCH = ROOT / "data" / "benchmarks" / "a1_v3"
ITEMS = BENCH / "a1_explainer_questions.json"
OUT_ENGINE = BENCH / "a1_scenario_engine_amendment_b.json"
OUT_RESULT = ROOT / "results" / "a1_v3_amendment_b.json"
OLD_ROWS = ROOT / "runs" / "a1_v3" / "template" / "explainer_s1.jsonl"
#: As the v3 runner (eval_a1_step5.TODAY) and the items' own engine figures.
TODAY = date(2026, 11, 27)
LOCKED_SHA = "67a5f4afaea943a19c0803af29a9b64b88fff18ad08f23cf6a95e719c63e0a8f"
V3_SCORE_COMMIT = "395fb73"


def file_sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def engine_b(x: dict) -> dict:
    """The engine under the new reading, from the item's recorded inputs."""
    i = x["scenario"]["inputs"]
    r = tools.run_scenario(
        load_spec(x["doc_id"]), bill_total=Decimal(str(i["procedure_cost"])),
        sum_insured=Decimal(str(i["sum_insured"])), days=int(i["days"]),
        room_rate=None if i.get("room_rate") is None else Decimal(str(i["room_rate"])),
        admission_date=TODAY)
    if not r.ok:
        return {"ask": True, "room_exceeds_bill": bool(r.data.get("room_exceeds_bill")),
                "need": r.data["need"]}
    opt, split = r.data["options"][0], r.data["bill_split"]
    return {"ask": False, "bill": str(int(Decimal(str(opt["bill"])))),
            "policy_pays": str(int(Decimal(str(opt["policy_pays"])))),
            "you_pay": str(int(Decimal(str(opt["you_pay"])))),
            "repudiated": bool(opt["repudiated"]),
            "room_total": str(int(split["room_total"])),
            "treatment": str(int(split["treatment"])),
            "room_rate": str(int(split["room_rate"])),
            "room_rate_assumed": split["room_rate_assumed"]}


def split_evidence(eng: dict) -> sc.Evidence:
    """Post hoc allowance for the new reply's "of which ₹Y room": the room for the
    days (days x the question's rate) and the rate, both from the question."""
    ev = sc.Evidence(set(), set(), set(), set(), set(), set(), set())
    for k in ("room_total", "room_rate"):
        if eng.get(k):
            ev.amounts.add(str(Decimal(eng[k])))
    return ev


def changed(old: dict, new: dict) -> bool:
    if new.get("ask"):
        return True
    return any(str(old[k]) != str(new[k]) for k in ("bill", "policy_pays", "you_pay"))


def template_row(x: dict) -> dict:
    r = conv.turn({"message": x["question"], "profile": {}, "asking": None, "history": [],
                   "_spec": load_spec(x["doc_id"])}, today=TODAY)
    a = r["answer"] or {}
    return {"item": x["id"], "intent": r["intent"], "text": r["reply"]["text"],
            "route": a.get("route"), "lock_passed": r["reply"]["lock"]["passed"]}


def score(text: str, question: str, route: str | None, eng: dict, shown) -> dict:
    """The amendment-A reading (ask or the engine's figures), with ``eng`` as the
    engine. A room-exceeds-bill item has no figures: only asking is correct."""
    asked = sc.scenario_correct(text, question, route=route)
    by_engine = (not eng.get("ask")) and sc.scenario_engine_correct(text, question, eng, shown)
    return {"asks": asked, "by_engine": by_engine, "correct": asked or by_engine}


def why_missed(x: dict, eng: dict) -> str:
    """Why the template did not compute an item whose inputs are all stated."""
    q = x["question"]
    if eng.get("ask"):
        return "the room comes to the whole bill or more (asked, as the new rule says)"
    if not is_scenario(q):
        return "not detected as a scenario question (routed to the fields)"
    got, want = read_inputs(q).as_dict(), x["scenario"]["inputs"]
    wrong = [k for k in want if str(got[k]) != str(want[k])]
    return "inputs not read: " + ", ".join(wrong) if wrong else "other"


def main() -> None:
    data = json.loads(ITEMS.read_text(encoding="utf-8"))
    # The pre-registered hash is of the items (make_a1_step5_sets.sha256), as
    # tests/test_a1_v3_sets.py checks it; the file bytes are recorded too.
    sha = s5.sha256(data["items"])
    assert sha == data["sha256_of_items"] == LOCKED_SHA, sha
    items = [x for x in data["items"] if x["set"] == "scenario" and x.get("complete")]
    assert len(items) == 75, len(items)

    engines = {x["id"]: engine_b(x) for x in items}
    n_changed = sum(changed(x["scenario"]["engine"], engines[x["id"]]) for x in items)
    n_ask = sum(e["ask"] for e in engines.values())
    write_json(OUT_ENGINE, {
        "synthetic": True,
        "amendment": "B (reports/A1_v3_prereg.md section 5b; recorded after the v3 score, "
                     f"{V3_SCORE_COMMIT})",
        "reading": "a typed bill is the total, room included: room = days x room rent, "
                   "treatment = bill - room (tools.run_scenario(bill_total=...))",
        "admission_date": TODAY.isoformat(), "city_tier": "tier1",
        "source_items": str(ITEMS.relative_to(ROOT)).replace("\\", "/"),
        "source_items_sha256_of_items": sha, "source_file_sha256": file_sha(ITEMS),
        "n": len(items), "n_changed": n_changed, "n_ask": n_ask,
        "engine": {x["id"]: {"old": x["scenario"]["engine"], "new": engines[x["id"]]}
                   for x in items},
    }, script=__file__, inputs=[ITEMS])

    old_rows = {}
    if OLD_ROWS.exists():
        for line in OLD_ROWS.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            old_rows[r["item"]] = r
    new_rows = {x["id"]: template_row(x) for x in items}

    per_item, tallies = [], Counter()
    for x in items:
        eid, q = x["id"], x["question"]
        new, eng = new_rows[eid], engines[eid]
        strict = score(new["text"], q, new["route"], eng, None)
        allowed = score(new["text"], q, new["route"], eng, split_evidence(eng))
        old = old_rows.get(eid)
        base = (score(old["text"], q, (old.get("answer") or {}).get("route"),
                      x["scenario"]["engine"], None) if old else None)
        computed = new["route"] == "scenario"
        miss = None if computed else why_missed(x, eng)
        tallies["computed"] += computed
        tallies["lock_passed"] += new["lock_passed"]
        tallies["by_engine_strict"] += strict["by_engine"]
        tallies["by_engine_split_allowed"] += allowed["by_engine"]
        tallies["correct_strict"] += strict["correct"]
        tallies["correct_split_allowed"] += allowed["correct"]
        if base:
            tallies["baseline_by_engine"] += base["by_engine"]
            tallies["baseline_correct"] += base["correct"]
            tallies["baseline_computed"] += (old.get("answer") or {}).get("route") == "scenario"
        per_item.append({"id": eid, "lang": x["lang"], "route": new["route"],
                         "lock_passed": new["lock_passed"], "miss": miss,
                         "strict": strict, "split_allowed": allowed,
                         "baseline": base, "text": new["text"]})
    misses = Counter(p["miss"] for p in per_item if p["miss"])
    n = len(items)

    def w(k: int) -> dict:
        return {"k": k, "n": n, "rate": round(k / n, 3)}

    write_json(OUT_RESULT, {
        "synthetic": True,
        "what": "A1 v3 amendment B (reports/A1_v3_prereg.md section 5b), post hoc, "
                f"recorded after the v3 score ({V3_SCORE_COMMIT}). Beside the result, not "
                "the decision.",
        "decision_unchanged": "The pre-registered v3 decision stands: Haiku 5.5 fails P6, "
                              "P8 and P9 (none involves scenarios); the template path stays "
                              "the default.",
        "haiku_not_rescored": "The Haiku 5.5 replies were generated under the old reading "
                              "(the bill as treatment, the room added) and are not re-scored.",
        "locked_items_sha256": sha, "locked_items_unchanged": sha == LOCKED_SHA,
        "engine_recompute": {"n": n, "changed": n_changed, "ask_room_exceeds_bill": n_ask,
                             "file": str(OUT_ENGINE.relative_to(ROOT)).replace("\\", "/")},
        "template_new_reading": {
            "computed": w(tallies["computed"]),
            "lock_passed": w(tallies["lock_passed"]),
            "states_engine_figure_strict": w(tallies["by_engine_strict"]),
            "states_engine_figure_room_allowed": w(tallies["by_engine_split_allowed"]),
            "correct_amendment_a_reading_strict": w(tallies["correct_strict"]),
            "correct_amendment_a_reading_room_allowed": w(tallies["correct_split_allowed"]),
            "notes": "strict: scenario_engine_correct as pre-registered (every rupee amount "
                     "in the question or among the engine's bill / policy pays / you pay). "
                     "room_allowed: the same, also allowing the room for the days and the "
                     "rate (days x the question's rate), which the new reply states as "
                     "'of which ₹Y room'. correct_*: asks for the inputs (scenario_needs) or "
                     "states the engine figure, as amendment A.",
        },
        "template_old_reading_baseline": {
            "rows": str(OLD_ROWS.relative_to(ROOT)).replace("\\", "/"),
            "computed": w(tallies["baseline_computed"]),
            "states_engine_figure": w(tallies["baseline_by_engine"]),
            "correct_amendment_a_reading": w(tallies["baseline_correct"]),
        },
        "not_computed_why": dict(misses),
        "items": per_item,
    }, script=__file__, inputs=[ITEMS, OUT_ENGINE, OLD_ROWS])
    print(json.dumps({"changed": n_changed, "ask": n_ask, **tallies, "misses": misses},
                     default=str, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
