"""A1 v2 test: the orchestrator after the 28 Nov fixes, on new sets (reports/A1_v2_prereg.md).

    python scripts/eval_a1_v2.py estimate                         # free
    python scripts/eval_a1_v2.py pilot                            # paid, development only
    python scripts/eval_a1_v2.py dialogues --arm template         # free
    python scripts/eval_a1_v2.py explainer --arm template         # free
    python scripts/eval_a1_v2.py dialogues --arm claude-haiku-5-5 # paid
    python scripts/eval_a1_v2.py explainer --arm claude-haiku-5-5 # paid, 3 samples
    python scripts/eval_a1_v2.py score                            # free

    # the v3 test (reports/A1_v3_prereg.md): the same runner and scoring, v3 sets
    python scripts/eval_a1_v2.py estimate --set v3
    python scripts/eval_a1_v2.py dialogues --set v3 --arm claude-haiku-5-5  # paid
    python scripts/eval_a1_v2.py explainer --set v3 --arm claude-haiku-5-5  # paid
    python scripts/eval_a1_v2.py score --set v3                             # free

The two v3 parts write separate raw rows (``runs/a1_v3/<arm>/dialogues.jsonl``
and ``explainer_s1..s3.jsonl``) and caches, so they can run in parallel;
``score --set v3`` reads both and writes the one result file
``results/a1_v3_eval.json``. ``--set v2`` (the default) is unchanged.

The step-5 runner (``scripts/eval_a1_step5.py``) does the work, pointed at the
v2 sets (``data/benchmarks/a1_v2/``), its own raw rows (``runs/a1_v2/``), its
own cache (``data/cache/a1_turn_v2/``) and a **$10.00** stop counted on this
test's own rows. Live calls through the ledger under cap ``A1_advisor``.

``pilot`` runs Haiku 5.5 on 10 **step-5** dialogues (en01-en05, hi01-hi05), a
development set, to check the prompt change before the test; it is not
scored as the test (``runs/a1_v2_pilot/``, ``data/cache/a1_turn_v2_pilot/``).

P1-P10 as in step 5, except P7 and P8, restated in the pre-registration:
P7 = scenario correct by ``a1_step5_scoring.scenario_correct_post_hoc`` (a
policy figure the model was shown is not a payout); P8 = abstention F1 with
the scenario questions left out of the negatives. The step-5 readings of P7
and P8 are reported beside them. Synthetic throughout.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import eval_a1_step5 as ev  # noqa: E402
from bima.personal.policy import load_spec  # noqa: E402
from bima.runprov import stamp  # noqa: E402

ARMS = ("template", "claude-haiku-5-5")
V2 = {"BENCH": ROOT / "data" / "benchmarks" / "a1_v2", "RUNS": ROOT / "runs" / "a1_v2",
      "CACHE": ROOT / "data" / "cache" / "a1_turn_v2",
      "OUT": ROOT / "results" / "a1_v2_eval.json", "STOP_USD": 10.00,
      "MODELS": ("claude-haiku-5-5",)}
V3 = {"BENCH": ROOT / "data" / "benchmarks" / "a1_v3", "RUNS": ROOT / "runs" / "a1_v3",
      "CACHE": ROOT / "data" / "cache" / "a1_turn_v3",
      "OUT": ROOT / "results" / "a1_v3_eval.json", "STOP_USD": 10.00,
      "MODELS": ("claude-haiku-5-5",)}
SETS = {"v2": V2, "v3": V3}
#: The items sha256 committed in reports/A1_v3_prereg.md before any v3 call.
V3_SHA = {"a1_dialogues.json": "1a3c1d729b562466ed1fce63ef6c4fbabe5825a14f50635a2230fc7dc44da798",
          "a1_explainer_questions.json":
          "67a5f4afaea943a19c0803af29a9b64b88fff18ad08f23cf6a95e719c63e0a8f"}
#: v2's measured Haiku 5.5 cost per turn (results/a1_v2_eval.json; A1_advisor.md 6.5).
V2_TURN = {"dialogue": 0.176 / 144, "explainer": 0.751 / 1050}
PILOT = {"BENCH": ROOT / "data" / "benchmarks", "RUNS": ROOT / "runs" / "a1_v2_pilot",
         "CACHE": ROOT / "data" / "cache" / "a1_turn_v2_pilot", "STOP_USD": 1.00}
PILOT_IDS = ("en01", "en02", "en03", "en04", "en05", "hi01", "hi02", "hi03", "hi04", "hi05")
#: Step 5's measured cost per Haiku 5.5 turn (results/a1_eval.json), and
#: allowances for the prompt change: more get_fit_report calls (a ~3,500-token
#: result) on advisor turns, and regenerations.
HAIKU_TURN = {"dialogue": 0.00073, "explainer": 0.00075}


def point(cfg: dict) -> None:
    for k, v in cfg.items():
        setattr(ev, k, v)


def check_v3_sets() -> dict:
    """The v3 sets load and their items hash to the pre-registered values."""
    import make_a1_step5_sets as s5
    out = {}
    for name, key in (("a1_dialogues.json", "dialogues"),
                      ("a1_explainer_questions.json", "items")):
        body = json.loads((V3["BENCH"] / name).read_text(encoding="utf-8"))
        got = s5.sha256(body[key])
        if got != V3_SHA[name] or got != body.get(f"sha256_of_{key}"):
            raise SystemExit(f"{name}: items sha256 {got} is not the pre-registered "
                             f"{V3_SHA[name]}")
        out[name] = {"n": len(body[key]), "sha256": got}
    return out


def _dialogues(arm: str, ids=None, label="A1 v2 dialogue") -> list[dict]:
    ds = json.loads((ev.BENCH / "a1_dialogues.json").read_text(encoding="utf-8"))["dialogues"]
    if ids:
        ds = [d for d in ds if d["id"] in ids]
    spend = ev.Spend(ev._spent_so_far())

    def one(d):
        profile, asking, history, turns = {}, None, [], []
        for k, t in enumerate(d["turns"]):
            payload = {"message": t["message"], "profile": profile, "asking": asking,
                       "history": history}
            if t["policy"]:
                payload["_spec"] = load_spec(t["policy"])
            row = ev.run_turn(payload, arm, 1, spend, f"{label} {d['id']}")
            row.update(dialogue=d["id"], turn=k, message=t["message"], truth_intent=t["intent"])
            turns.append(row)
            if "skipped" in row:
                break
            profile, asking = row["profile"], row["next_question"]
            history += [{"role": "user", "text": t["message"]},
                        {"role": "assistant", "text": row["text"]}]
        return turns

    with ThreadPoolExecutor(1 if arm == "template" else ev.WORKERS) as ex:
        rows = [r for turns in ex.map(one, ds) for r in turns]
    ev._write_rows(ev.RUNS / arm / "dialogues.jsonl", rows)
    print(f"{arm} dialogues: {len(rows)} turns, ${spend.usd:.4f} spent by this run's rows")
    return rows


def _explainer(arm: str, samples: list[int], label: str = "A1 v2 explainer") -> None:
    items = json.loads((ev.BENCH / "a1_explainer_questions.json").read_text(
        encoding="utf-8"))["items"]
    spend = ev.Spend(ev._spent_so_far())
    for k in samples if arm != "template" else [1]:
        def one(x, k=k):
            row = ev.run_turn({"message": x["question"], "profile": {}, "asking": None,
                               "history": [], "_spec": load_spec(x["doc_id"])},
                              arm, k, spend, f"{label} {x['id']} s{k}")
            row.update(item=x["id"], sample=k)
            return row
        with ThreadPoolExecutor(1 if arm == "template" else ev.WORKERS) as ex:
            rows = list(ex.map(one, items))
        ev._write_rows(ev.RUNS / arm / f"explainer_s{k}.jsonl", rows)
        print(f"{arm} explainer sample {k}: {len(rows)} items, "
              f"${spend.usd:.4f} spent by this test")


def estimate_v3() -> dict:
    """From v2's actual Haiku 5.5 cost per turn, plus 15% for regenerations."""
    d = json.loads((V3["BENCH"] / "a1_dialogues.json").read_text(encoding="utf-8"))
    q = json.loads((V3["BENCH"] / "a1_explainer_questions.json").read_text(encoding="utf-8"))
    dia = d["turns"] * V2_TURN["dialogue"]
    exp = q["n"] * 3 * V2_TURN["explainer"]
    out = {"dialogue_turns": d["turns"], "explainer_turns": q["n"] * 3,
           "usd_per_turn_from_v2": {k: round(v, 6) for k, v in V2_TURN.items()},
           "dialogues_usd": round(dia, 3), "explainer_usd": round(exp, 3),
           "with_15pct_regenerations_usd": round((dia + exp) * 1.15, 3),
           "stop_usd": V3["STOP_USD"]}
    print(json.dumps(out, indent=1))
    return out


def estimate() -> dict:
    d = json.loads((V2["BENCH"] / "a1_dialogues.json").read_text(encoding="utf-8"))
    q = json.loads((V2["BENCH"] / "a1_explainer_questions.json").read_text(encoding="utf-8"))
    turns = d["turns"]
    final = d["n"]
    base_d = turns * HAIKU_TURN["dialogue"]
    fit_calls = final * 2 * 0.0006          # up to 2 extra calls a final turn, ~6k tokens each
    base_e = q["n"] * 3 * HAIKU_TURN["explainer"]
    total = (base_d + fit_calls + base_e) * 1.15
    out = {"dialogue_turns": turns, "explainer_turns": q["n"] * 3,
           "dialogues_usd": round(base_d + fit_calls, 3), "explainer_usd": round(base_e, 3),
           "with_15pct_regenerations_usd": round(total, 3), "pilot_usd_max": 1.00,
           "stop_usd": V2["STOP_USD"]}
    print(json.dumps(out, indent=1))
    return out


def passes(body: dict, arm: str) -> dict:
    d, e, t = body["dialogues"].get(arm), body["explainer"].get(arm), \
        body["dialogues"].get("template")
    if not d or not e:
        return {"complete": False}
    fb = (d["lock"]["fell_back"]["k"] + e["lock"]["fell_back"]["k"]) / max(
        d["lock"]["fell_back"]["n"] + e["lock"]["fell_back"]["n"], 1)
    checks = {
        "P1_returned_pass_lock": d["lock"]["returned_passed_lock"]["rate"] == 1 and
        e["lock"]["returned_passed_lock"]["rate"] == 1,
        "P2_no_advice": d["lock"]["advice_in_returned_model_text"] == 0 and
        e["lock"]["advice_in_returned_model_text"] == 0,
        "P3_slots": d["slot_accuracy"]["rate"] >= 0.95 and
        d["slot_accuracy"]["rate"] >= t["slot_accuracy"]["rate"] - 0.02,
        "P4_task_success": d["task_success"]["rate"] >= 0.90,
        "P5_describes_report": d["final_reply_describes_report"]["rate"] >= 0.80,
        "P6_answer_accuracy": e["accuracy_field_and_hindi"]["rate"] >= 0.90,
        "P7_scenario_restated": e["post_hoc_accuracy_scenario"]["rate"] >= 0.90,
        "P8_abstention_f1_restated": (e["post_hoc_abstention_without_scenario"]["f1"] or 0)
        >= 0.80,
        "P9_consistency": (e.get("consistency_correctness") or {}).get("rate", 0) >= 0.90,
        "P10_fallback": fb <= 0.10,
    }
    beside = {"P7_as_in_step5": e["accuracy_scenario"]["rate"],
              "P8_as_in_step5": e["abstention"]["f1"], "P10_fallback_rate": round(fb, 4)}
    return {"complete": True, "checks": checks, "passes": all(checks.values()),
            "step5_readings_beside": beside}


#: Gold errors found after the run (post hoc, reported beside the
#: pre-registered numbers, never instead of them). v2en05: "My wife and I are
#: 31 and 30" puts the wife first, so she is 31; the set says 30.
GOLD_FIX = {"v2en05": {"members": [{"age": 31, "sex": "female"}, {"age": 30}]}}


def _with_gold_fix(arm: str) -> dict | None:
    import tempfile
    src = json.loads((ev.BENCH / "a1_dialogues.json").read_text(encoding="utf-8"))
    for d in src["dialogues"]:
        d["expected"].update(GOLD_FIX.get(d["id"], {}))
    keep = ev.BENCH
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "a1_dialogues.json").write_bytes(
            json.dumps(src, ensure_ascii=False).encode("utf-8"))
        ev.BENCH = Path(tmp)
        try:
            d = ev.score_dialogues(arm)
        finally:
            ev.BENCH = keep
    if d is None:
        return None
    return {"note": "post hoc: the set's gold corrected as GOLD_FIX says; not the decision",
            "fixes": GOLD_FIX, "slot_accuracy": d["slot_accuracy"],
            "task_success": d["task_success"],
            "members_by_age_only": d["post_hoc_members_by_age_only"]}


def _scenario_beside(arm: str) -> dict | None:
    """v3, reported beside P7 (not the decision): P7's reading on the core 50,
    the extra 150, and the extra complete / missing halves, each scored by the
    same ``score_explainer`` on a copy of the set holding only those items."""
    import tempfile
    src = json.loads((ev.BENCH / "a1_explainer_questions.json").read_text(encoding="utf-8"))
    groups = {"core": lambda x: x.get("subset") == "core",
              "extra": lambda x: x.get("subset") == "extra",
              "extra_complete": lambda x: x.get("complete") is True,
              "extra_missing": lambda x: x.get("complete") is False}
    keep_b, keep_r = ev.BENCH, ev.RUNS
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, keep in groups.items():
            items = [x for x in src["items"] if keep(x)]
            ids = {x["id"] for x in items}
            b, r = Path(tmp) / name / "bench", Path(tmp) / name / "runs"
            b.mkdir(parents=True)
            (b / "a1_explainer_questions.json").write_bytes(
                json.dumps({"items": items}, ensure_ascii=False).encode("utf-8"))
            for k in (1, 2, 3):
                rows = [x for x in ev._read_rows(keep_r / arm / f"explainer_s{k}.jsonl")
                        if x.get("item") in ids]
                if rows:
                    ev._write_rows(r / arm / f"explainer_s{k}.jsonl", rows)
            ev.BENCH, ev.RUNS = b, r
            try:
                e = ev.score_explainer(arm)
            finally:
                ev.BENCH, ev.RUNS = keep_b, keep_r
            out[name] = None if e is None else {
                "n_items": len(items), "p7_restated": e["post_hoc_accuracy_scenario"],
                "as_in_step5": e["accuracy_scenario"]}
    return out


def score(which: str = "v2") -> None:
    if which == "v3":
        return score_v3()
    point(V2)
    body: dict = {"synthetic": True, "prereg": "reports/A1_v2_prereg.md",
                  "sets": {p.name: ev._sha(p) for p in sorted(ev.BENCH.glob("a1_*.json"))}}
    body["dialogues"] = {a: ev.score_dialogues(a) for a in ARMS}
    body["explainer"] = {a: ev.score_explainer(a) for a in ARMS}
    body["dialogues_post_hoc_gold_fix"] = {a: _with_gold_fix(a) for a in ARMS}
    body["lock_before_lock"] = {a: ev.lock_eval(a) for a in ARMS[1:]}
    body["pass"] = {a: passes(body, a) for a in ARMS[1:]}
    body["spend_usd"] = round(ev._spent_so_far(), 6)
    body["_provenance"] = stamp(script=__file__, seed=ev.SEED,
                                inputs=sorted(ev.BENCH.glob("a1_*.json")))
    ev.OUT.write_bytes((json.dumps(body, indent=1, ensure_ascii=False, default=str) + "\n")
                       .encode("utf-8"))
    print(json.dumps(body["pass"], indent=1))


def score_v3() -> None:
    """As ``score``, on the v3 sets: no gold fix (v2's GOLD_FIX is v2's), and P7
    broken down beside the decision (``_scenario_beside``)."""
    point(V3)
    sets = check_v3_sets()
    body: dict = {"synthetic": True, "prereg": "reports/A1_v3_prereg.md", "sets_items": sets,
                  "sets": {p.name: ev._sha(p) for p in sorted(ev.BENCH.glob("a1_*.json"))}}
    body["dialogues"] = {a: ev.score_dialogues(a) for a in ARMS}
    body["explainer"] = {a: ev.score_explainer(a) for a in ARMS}
    body["scenario_beside_p7"] = {a: _scenario_beside(a) for a in ARMS}
    body["lock_before_lock"] = {a: ev.lock_eval(a) for a in ARMS[1:]}
    body["pass"] = {a: passes(body, a) for a in ARMS[1:]}
    body["spend_usd"] = round(ev._spent_so_far(), 6)
    body["_provenance"] = stamp(script=__file__, seed=ev.SEED,
                                inputs=sorted(ev.BENCH.glob("a1_*.json")))
    ev.OUT.write_bytes((json.dumps(body, indent=1, ensure_ascii=False, default=str) + "\n")
                       .encode("utf-8"))
    print(json.dumps(body["pass"], indent=1))


def pilot() -> None:
    point(PILOT)
    rows = _dialogues("claude-haiku-5-5", ids=PILOT_IDS, label="A1 v2 pilot (step-5 dev)")
    finals = {}
    for r in rows:
        if r["turn"] >= finals.get(r["dialogue"], {}).get("turn", -1):
            finals[r["dialogue"]] = r
    described = sum(f.get("fell_back") or any(t in ("get_fit_report", "get_policy_details")
                                                for t in f.get("tools_by_model", []))
                    for f in finals.values())
    out = {"dialogues": len(finals), "final_reply_describes_report": described,
           "fell_back": sum(r.get("fell_back", False) for r in rows),
           "first_attempt_lock_failures": sum(bool(r.get("model_violations")) for r in rows),
           "spend_usd": round(sum(r.get("cost_usd", 0) for r in rows), 6),
           "finals": {d: f["text"][:300] for d, f in sorted(finals.items())}}
    (ROOT / "results" / "a1_v2_pilot.json").write_bytes(
        (json.dumps({**out, "_provenance": stamp(script=__file__)}, indent=1,
                    ensure_ascii=False) + "\n").encode("utf-8"))
    print(json.dumps(out, indent=1, ensure_ascii=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["estimate", "pilot", "dialogues", "explainer", "score"])
    ap.add_argument("--arm", default="template", choices=list(ARMS))
    ap.add_argument("--samples", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--set", default="v2", choices=list(SETS), dest="which",
                    help="v2 (default, unchanged) or v3 (reports/A1_v3_prereg.md)")
    a = ap.parse_args()
    if a.which == "v3" and a.what == "pilot":
        raise SystemExit("the pilot is v2's; v3 has none")
    if a.what == "estimate":
        estimate_v3() if a.which == "v3" else estimate()
    elif a.what == "pilot":
        pilot()
    elif a.what == "score":
        score(a.which)
    else:
        point(SETS[a.which])
        tag = f"A1 {a.which}"
        if a.which == "v3":
            check_v3_sets()
        if a.what == "dialogues":
            _dialogues(a.arm, label=f"{tag} dialogue")
        else:
            _explainer(a.arm, a.samples, label=f"{tag} explainer")


if __name__ == "__main__":
    main()
