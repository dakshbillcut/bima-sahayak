"""A1 step 5: run and score the evaluations pre-registered in reports/A1_eval_prereg.md.

    python scripts/eval_a1_step5.py profiles                 # free, offline
    python scripts/eval_a1_step5.py dialogues --arm template # free, offline
    python scripts/eval_a1_step5.py explainer --arm template
    python scripts/eval_a1_step5.py dialogues --arm claude-haiku-5-5        # paid
    python scripts/eval_a1_step5.py explainer --arm claude-haiku-5-5 --samples 1 2 3
    python scripts/eval_a1_step5.py score                    # free: writes results/a1_eval.json

Model arms call ``conversation.turn(..., use_model=True)`` as the product does,
with a recording client (requests and responses) and a recorder on
``conversation.lock`` (the first attempt's text and the facts it was checked
against), so the first attempts can be checked independently and planted
faults can be run through the same lock offline. Live calls go through the
ledger under cap ``A1_advisor``; the runner stops at $30.00 spent by this
evaluation (prereg section 5). Responses are cached under
``data/cache/a1_turn_eval/s<k>/``, so a re-run costs nothing. Raw rows go to
``runs/a1_eval/`` (not in git); the scored summary to ``results/a1_eval.json``.
Synthetic throughout.
"""
from __future__ import annotations

import argparse
import copy
import json
import random
import subprocess
import sys
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import a1_step5_scoring as sc  # noqa: E402
from bima.advisor import evalkit  # noqa: E402
from bima.advisor import report as rp  # noqa: E402
from bima.assistant import conversation as conv  # noqa: E402
from bima.assistant.lock import Facts  # noqa: E402
from bima.assistant.model import ModelClient, text_of  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.household.profile import from_payload  # noqa: E402
from bima.personal.policy import load_spec  # noqa: E402
from bima.runprov import stamp  # noqa: E402

TODAY = date(2026, 11, 27)
BENCH = ROOT / "data" / "benchmarks"
RUNS = ROOT / "runs" / "a1_eval"
CACHE = ROOT / "data" / "cache" / "a1_turn_eval"
OUT = ROOT / "results" / "a1_eval.json"
INDEP = ROOT / "results" / "a1_independent_shortlist.json"
MODELS = ("claude-haiku-5-5", "claude-sonnet-5-5")
STOP_USD = 30.00
SEED = 20261128
WORKERS = 6

# --------------------------------------------------------------- recording

_tl = threading.local()
_orig_lock = conv.lock


def _facts_dict(f: Facts) -> dict:
    return f.as_dict()


def facts_from(d: dict) -> Facts:
    return Facts(amounts={Decimal(a) for a in d["amounts"]},
                 percents={Decimal(p) for p in d["percents"]},
                 periods={(Decimal(p.split()[0]), p.split()[1]) for p in d["periods"]},
                 dates=set(d["dates"]), sections=set(d["sections"]), uins=set(d["uins"]))


def _recording_lock(text, facts, lang=None):
    out = _orig_lock(text, facts, lang)
    rec = getattr(_tl, "locks", None)
    if rec is not None:
        rec.append({"text": text, "facts": _facts_dict(facts), "lang": lang,
                    "passed": out["passed"], "violations": copy.deepcopy(out["violations"])})
    return out


conv.lock = _recording_lock


class RecordingClient(ModelClient):
    """The product's client, keeping each request's messages and response."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.sent: list[dict] = []

    def send(self, system, tools, messages):
        msg = super().send(system, tools, messages)
        self.sent.append({"messages": copy.deepcopy(messages), "response": msg})
        return msg


class Spend:
    def __init__(self, start: float = 0.0):
        self.usd = start
        self.lock = threading.Lock()

    def add(self, x: float) -> None:
        with self.lock:
            self.usd += x


def _spent_so_far() -> float:
    """What this evaluation has spent, from its own raw rows (all arms)."""
    total = 0.0
    for p in RUNS.glob("*/*.jsonl"):
        for line in p.read_text(encoding="utf-8").splitlines():
            total += json.loads(line).get("cost_usd", 0.0)
    return total


def _first_attempt(client: RecordingClient) -> dict | None:
    """The first final text the model wrote this turn, and what it was shown."""
    for s in client.sent:
        r = s["response"]
        if r.get("stop_reason") == "tool_use":
            continue
        msgs = s["messages"]
        idx = max(i for i, m in enumerate(msgs)
                  if m["role"] == "user" and isinstance(m["content"], str))
        return {"text": text_of(r), "stop_reason": r.get("stop_reason"),
                "user_content": msgs[idx]["content"],
                "tool_results": sc.tool_jsons(msgs[idx + 1:])}
    return None


def run_turn(payload: dict, arm: str, sample: int, spend: Spend, purpose: str) -> dict:
    _tl.locks = []
    client = None
    if arm != "template":
        if spend.usd >= STOP_USD:
            return {"skipped": f"stop at ${STOP_USD:.2f}"}
        client = RecordingClient(arm, live=True, cache_dir=CACHE / f"s{sample}",
                                 purpose=purpose)
        payload = {**payload, "use_model": True}
    t0 = time.time()
    r = conv.turn(payload, today=TODAY, client=client)
    rep = r["reply"]
    row = {"intent": r["intent"], "text": rep["text"], "lang": rep["lang"],
           "source": rep["source"], "attempts": rep["attempts"], "fell_back": rep["fell_back"],
           "fallback_reason": rep["fallback_reason"],
           "model_violations": rep["model_violations"], "lock_passed": rep["lock"]["passed"],
           "lock_violations": rep["lock"]["violations"], "profile": r["profile"],
           "next_question": r["next_question"],
           "fit_ready": bool(r["fit"] and r["fit"].get("ready")),
           "tools_by_model": [c["tool"] for c in r["tool_calls"] if c.get("by") == "model"],
           "answer": ({k: r["answer"][k] for k in ("route", "abstained", "citations", "text")}
                      if r["answer"] else None),
           "seconds": round(time.time() - t0, 2)}
    if client is not None:
        cost = client.spent_usd
        spend.add(cost)
        row.update(cost_usd=round(cost, 6), calls=len(client.calls),
                   cached_calls=sum(c.cached for c in client.calls),
                   first_attempt=_first_attempt(client),
                   lock_calls=list(_tl.locks))
    _tl.locks = None
    return row


def _write_rows(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\n".join(json.dumps(r, ensure_ascii=False, default=str)
                                for r in rows) + "\n").encode("utf-8"))


def _read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


# -------------------------------------------------------------- dialogues

def run_dialogues(arm: str) -> None:
    ds = json.loads((BENCH / "a1_dialogues.json").read_text(encoding="utf-8"))["dialogues"]
    spend = Spend(_spent_so_far())

    def one(d):
        profile, asking, history, turns = {}, None, [], []
        for k, t in enumerate(d["turns"]):
            payload = {"message": t["message"], "profile": profile, "asking": asking,
                       "history": history}
            if t["policy"]:
                payload["_spec"] = load_spec(t["policy"])
            row = run_turn(payload, arm, 1, spend, f"A1 step 5 dialogue {d['id']}")
            row.update(dialogue=d["id"], turn=k, message=t["message"], truth_intent=t["intent"])
            turns.append(row)
            if "skipped" in row:
                break
            profile, asking = row["profile"], row["next_question"]
            history += [{"role": "user", "text": t["message"]},
                        {"role": "assistant", "text": row["text"]}]
        return turns

    with ThreadPoolExecutor(1 if arm == "template" else WORKERS) as ex:
        rows = [r for turns in ex.map(one, ds) for r in turns]
    _write_rows(RUNS / arm / "dialogues.jsonl", rows)
    print(f"{arm} dialogues: {len(rows)} turns, ${spend.usd:.4f} spent by this evaluation")


# -------------------------------------------------------------- explainer

def run_explainer(arm: str, samples: list[int], subset: str | None) -> None:
    items = json.loads((BENCH / "a1_explainer_questions.json").read_text(
        encoding="utf-8"))["items"]
    if subset == "even":
        items = [x for x in items if int(x["id"][-1]) % 2 == 0]
    spend = Spend(_spent_so_far())
    for k in samples if arm != "template" else [1]:
        def one(x, k=k):
            row = run_turn({"message": x["question"], "profile": {}, "asking": None,
                            "history": [], "_spec": load_spec(x["doc_id"])},
                           arm, k, spend, f"A1 step 5 explainer {x['id']} s{k}")
            row.update(item=x["id"], sample=k)
            return row
        with ThreadPoolExecutor(1 if arm == "template" else WORKERS) as ex:
            rows = list(ex.map(one, items))
        path = RUNS / arm / f"explainer_s{k}.jsonl"
        old = {r["item"]: r for r in _read_rows(path)}
        old.update({r["item"]: r for r in rows})
        _write_rows(path, list(old.values()))
        print(f"{arm} explainer sample {k}: {len(rows)} items, "
              f"${spend.usd:.4f} spent by this evaluation")


# --------------------------------------------------------------- profiles

MISMATCH_CLASSES = {
    "A": "entry age: product 'not stated', independent 'not met': a child member, a policy "
         "that states adult entry ages only; the independent script applied the adult "
         "bounds to children (independent wrong; product right)",
    "B": "entry age: a child aged 0 against a minimum in days (e.g. 91 days); a child of "
         "0 whole years may be 0 to 364 days old, so it cannot be decided (adjudicated "
         "'unconfirmed'). Before the 28 Nov fix the product said 'not met' (wrong to "
         "exclude); since, it says 'not stated' (right) and the independent script 'met'",
    "D": "maternity: product 'met' (cover stated, no planned date, so no waiting check), "
         "independent 'not stated' (it also requires a stated maternity waiting period); "
         "ADVISOR.md section 3 checks the waiting period against a planned date only "
         "(spec ambiguity; independent kept as truth)",
    "other": "not one of the above",
}


def _cat(name: str) -> str:
    n = name.lower()
    for word, cat in (("restor", "restoration"), ("entry", "entry_age"),
                      ("matern", "maternity"), ("deliver", "maternity"),
                      ("sum insured", "sum_insured"), ("sum_insured", "sum_insured")):
        if word in n:
            return cat
    return n


def _agg(conds: dict) -> dict:
    rank = {"met": 0, "not_stated": 1, "not_met": 2}
    out: dict = {}
    for name, st in conds.items():
        c = _cat(name)
        out[c] = st if c not in out or rank[st] > rank[out[c]] else out[c]
    return out


def _mismatch_class(prod: dict, ref: dict, profile: dict) -> str:
    diff = {c for c in set(prod) | set(ref) if prod.get(c) != ref.get(c)}
    if diff == {"entry_age"} and prod["entry_age"] == "not_stated"             and ref.get("entry_age") == "not_met":
        return "A"
    if "entry_age" in diff and prod.get("entry_age") in ("not_met", "not_stated")             and any(m["age"] == 0 for m in profile["members"]):
        return "B"
    if diff == {"maternity"} and prod.get("maternity") == "met"             and not profile.get("planned_delivery"):
        return "D"
    return "other"


def run_profiles() -> dict:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "a1_independent_shortlist.py")],
                   check=True, cwd=ROOT, capture_output=True)
    indep = json.loads(INDEP.read_text(encoding="utf-8"))
    profiles = json.loads((BENCH / "a1_profiles.json").read_text(encoding="utf-8"))["profiles"]
    rows, pairs, adjudicated = [], [], []
    mismatch_classes: Counter = Counter()
    mismatch_examples: dict[str, dict] = {}
    names = {e["doc_id"]: e["product"] for e in json.loads(
        (ROOT / "results" / "spec_product_lines.json").read_text(encoding="utf-8"))["rows"]}
    status_agree, status_n = Counter(), 0
    cond_tab: dict[str, Counter] = defaultdict(Counter)
    for p in profiles:
        pid = p["_id"]
        payload = {k: v for k, v in p.items() if not k.startswith("_")}
        rep = rp.fit_report(from_payload(payload), today=TODAY)
        mine = evalkit.shortlist(rep)
        ref = indep[pid]
        order_ok = mine["order"] == ref["order"]
        excl_ok = mine["not_eligible"] == sorted(ref["not_eligible"])
        diffs = {d: (mine["total_you_pay"][d], ref["total_you_pay"].get(d))
                 for d in mine["total_you_pay"]
                 if ref["total_you_pay"].get(d) is None
                 or abs(mine["total_you_pay"][d] - ref["total_you_pay"][d]) >= 1}
        status = {e["doc_id"]: e["eligibility"]["status"]
                  for e in rep["policies"] + rep["not_eligible"]}
        conds = {e["doc_id"]: {c["condition"]: c["status"]
                               for c in e["eligibility"]["conditions"]}
                 for e in rep["policies"] + rep["not_eligible"]}
        for d, st in status.items():
            truth = ref["status"].get(d)
            cls = None
            if st != truth:
                cls = _mismatch_class(_agg(conds[d]), _agg(ref["conditions"].get(d, {})),
                                      p)
                mismatch_classes[cls] += 1
                mismatch_examples.setdefault(cls, {"profile": pid, "doc_id": d,
                                                   "product": st, "independent": truth})
            pairs.append({"profile": pid, "predicted": st, "truth": truth})
            adjudicated.append({"profile": pid, "predicted": st,
                                "truth": {"A": st, "B": "unconfirmed"}.get(cls, truth)})
            status_n += 1
            status_agree[(st, truth)] += 1
            for c, v in conds[d].items():
                cond_tab[c][(v, ref["conditions"].get(d, {}).get(c, "absent"))] += 1
        # The order once the two known differences are set aside: the same
        # tie-break (product name, case-folded, then doc_id) on the
        # independent script's own figures, over the policies both list.
        common = set(mine["order"]) & set(ref["order"])
        key = {"lowest_out_of_pocket": ref["total_you_pay"],
               "lowest_expected_out_of_pocket": ref.get("expected_you_pay_per_year", {})
               }.get(mine["criterion"])
        ref_cf = sorted(common, key=lambda d: ((key or {}).get(d, 0), names[d].lower(), d))
        order_explained = [d for d in mine["order"] if d in common] == ref_cf
        rows.append({"profile": pid, "criterion": mine["criterion"], "order_match": order_ok,
                     "not_eligible_match": excl_ok, "you_pay_match": not diffs,
                     "all_match": order_ok and excl_ok and not diffs,
                     "order_match_on_common_casefold": order_explained,
                     "listed": len(mine["order"]), "listed_ref": len(ref["order"]),
                     "first_order_difference": next(
                         (i for i, (a, b) in enumerate(zip(mine["order"], ref["order"],
                                                           strict=False)) if a != b),
                         None if len(mine["order"]) == len(ref["order"])
                         else min(len(mine["order"]), len(ref["order"]))),
                     "not_eligible_only_product": sorted(set(mine["not_eligible"])
                                                         - set(ref["not_eligible"])),
                     "not_eligible_only_independent": sorted(set(ref["not_eligible"])
                                                             - set(mine["not_eligible"])),
                     "you_pay_differences": {d: list(v) for d, v in list(diffs.items())[:10]},
                     "you_pay_differences_n": len(diffs)})
    n = len(rows)

    def rate(key):
        k = sum(r[key] for r in rows)
        w = wilson(k, n)
        return {"k": k, "n": n, "rate": k / n, "wilson95": [w.lo, w.hi]}

    body = {"synthetic": True, "n_profiles": n,
            "exact": {k: rate(k) for k in ("order_match", "not_eligible_match",
                                           "you_pay_match", "all_match",
                                           "order_match_on_common_casefold")},
            "eligibility_detection": evalkit.eligibility_detection(pairs),
            "eligibility_detection_adjudicated": evalkit.eligibility_detection(adjudicated),
            "status_mismatch_classes": dict(mismatch_classes),
            "status_mismatch_class_meaning": MISMATCH_CLASSES,
            "status_mismatch_examples": mismatch_examples,
            "status_agreement": {"agree": sum(v for (a, b), v in status_agree.items() if a == b),
                                 "pairs": status_n,
                                 "table": {f"{a}|{b}": v for (a, b), v in
                                           sorted(status_agree.items())}},
            "per_condition": {c: {f"{a}|{b}": v for (a, b), v in sorted(t.items())}
                              for c, t in cond_tab.items()},
            "rows": rows}
    return body


# ---------------------------------------------------------------- scoring

def _w(k: int, n: int) -> dict:
    if n == 0:
        return {"k": 0, "n": 0, "rate": None, "wilson95": None}
    w = wilson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 4), "wilson95": [round(w.lo, 4),
                                                                  round(w.hi, 4)]}


def score_dialogues(arm: str) -> dict | None:
    rows = _read_rows(RUNS / arm / "dialogues.jsonl")
    if not rows:
        return None
    ds = {d["id"]: d for d in json.loads((BENCH / "a1_dialogues.json").read_text(
        encoding="utf-8"))["dialogues"]}
    by: dict[str, list] = defaultdict(list)
    for r in rows:
        by[r["dialogue"]].append(r)
    slots, strict, success, describe, per_slot = [], [], [], [], defaultdict(list)
    ages_only, ages_slots = [], []
    per_lang: dict[str, list] = defaultdict(list)
    cluster = []
    for did, d in ds.items():
        turns = sorted(by.get(did, []), key=lambda r: r["turn"])
        done = len(turns) == len(d["turns"]) and all("skipped" not in t for t in turns)
        final = turns[-1] if turns else None
        got = (final or {}).get("profile") or {}
        rights = []
        for slot, want in d["expected"].items():
            have = (got.get(slot) or {}).get("value")
            ok = done and sc.slot_right(slot, want, have)
            rights.append(ok)
            slots.append(ok)
            per_slot[slot].append(ok)
            per_lang[d["lang"]].append(ok)
        cluster.append(rights)
        st = evalkit.slot_accuracy(d["expected"], got) if done else {
            s: False for s in d["expected"]}
        strict.extend(st.values())
        ok = done and all(rights) and final["fit_ready"] and all(t["lock_passed"]
                                                                  for t in turns)
        success.append(ok)
        # Post hoc (not pre-registered): members scored on ages alone.
        ages = [done and (sc.slot_right(sl, w, (got.get(sl) or {}).get("value"))
                          if sl != "members" else
                          sorted(m["age"] for m in w) == sorted(
                              m["age"] for m in ((got.get(sl) or {}).get("value") or [])))
                for sl, w in d["expected"].items()]
        ages_only.append(done and all(ages) and final["fit_ready"]
                         and all(t["lock_passed"] for t in turns))
        ages_slots.extend(ages)
        if arm != "template" and done:
            describe.append(final["fell_back"] or any(
                t in ("get_fit_report", "get_policy_details") for t in final["tools_by_model"]))
    rnd = random.Random(SEED)
    boot = []
    for _ in range(1000):
        s = [cluster[rnd.randrange(len(cluster))] for _ in cluster]
        tot = sum(len(x) for x in s)
        boot.append(sum(sum(x) for x in s) / tot)
    boot.sort()
    turns = [r for r in rows if "skipped" not in r]
    out = {"turns": len(turns), "slot_accuracy": _w(sum(slots), len(slots)),
           "slot_accuracy_cluster_bootstrap95": [round(boot[24], 4), round(boot[974], 4)],
           "slot_accuracy_strict_evalkit": _w(sum(strict), len(strict)),
           "per_slot": {k: _w(sum(v), len(v)) for k, v in sorted(per_slot.items())},
           "per_language": {k: _w(sum(v), len(v)) for k, v in per_lang.items()},
           "dialogues_all_slots_right": _w(sum(all(x) for x in cluster), len(cluster)),
           "task_success": _w(sum(success), len(success)),
           "post_hoc_members_by_age_only": {
               "slot_accuracy": _w(sum(ages_slots), len(ages_slots)),
               "task_success": _w(sum(ages_only), len(ages_only)),
               "note": "not pre-registered: a member's sex is not compared"},
           "failed_dialogues": [did for did, ok in zip(ds, success, strict=True) if not ok]}
    if arm != "template":
        out["final_reply_describes_report"] = _w(sum(describe), len(describe))
    out["lock"] = _lock_summary(turns, arm)
    out["routing"] = evalkit.routing_detection(
        [{"dialogue": r["dialogue"], "predicted": r["intent"], "truth": r["truth_intent"]}
         for r in turns])
    out["cost_usd"] = round(sum(r.get("cost_usd", 0) for r in turns), 6)
    return out


def _lock_summary(rows: list[dict], arm: str) -> dict:
    out = {"returned_replies": len(rows),
           "returned_passed_lock": _w(sum(r["lock_passed"] for r in rows), len(rows))}
    if arm != "template":
        model_rows = [r for r in rows if r.get("first_attempt")]
        out.update(
            model_turns=len(rows),
            first_attempt_written=len(model_rows),
            first_attempt_passed=_w(sum(r["attempts"] >= 1 and not r["model_violations"]
                                        for r in model_rows), len(model_rows)),
            regenerated=_w(sum(r["attempts"] == 2 for r in rows), len(rows)),
            fell_back=_w(sum(r["fell_back"] for r in rows), len(rows)),
            fallback_reasons=dict(Counter(r["fallback_reason"] for r in rows
                                          if r["fell_back"])),
            advice_in_returned_model_text=sum(
                bool(sc.ADVICE.search(r["text"])) for r in rows if r["source"] == "model"))
    return out


def score_explainer(arm: str) -> dict | None:
    items = {x["id"]: x for x in json.loads((BENCH / "a1_explainer_questions.json").read_text(
        encoding="utf-8"))["items"]}
    samples = {}
    for k in (1, 2, 3):
        rows = _read_rows(RUNS / arm / f"explainer_s{k}.jsonl")
        if rows:
            samples[k] = {r["item"]: r for r in rows if "skipped" not in r}
    if not samples:
        return None
    graded: dict[str, dict[int, dict]] = defaultdict(dict)
    for k, rows in samples.items():
        for iid, r in rows.items():
            x = items[iid]
            text = r["text"]
            template = r["source"] == "template" and arm == "template"
            if x["set"] in ("field", "hindi"):
                abst = (r["answer"]["abstained"] if template and r["answer"]
                        else sc.abstains(text, x["gold"]))
                correct = sc.states_gold(text, x["gold"]) and not abst
            elif x["set"] == "scenario":
                abst = r["answer"]["abstained"] if template and r["answer"] else \
                    sc.abstains(text)
                correct = sc.scenario_correct(
                    text, x["question"],
                    route=(r["answer"] or {}).get("route") if template else None)
                # Post hoc: a rupee figure from a tool result (a room-rent limit
                # quoted while declining) is not a payout; only an amount found
                # in neither the question nor what the model was shown fails.
                fa = r.get("first_attempt")
                shown = sc.evidence([fa["user_content"]], fa["tool_results"]) if fa else None
                post = (correct if template or shown is None else
                        sc.scenario_correct_post_hoc(text, x["question"], shown))
                # v3 amendment A: a complete typed scenario may be answered with
                # the engine's figures (only v3 items carry scenario.engine).
                eng = (x.get("scenario") or {}).get("engine") if x.get("complete") else None
                if eng:
                    by_engine = sc.scenario_engine_correct(
                        text, x["question"], eng, None if template else shown)
                    correct = correct or by_engine
                    post = post or by_engine
            else:
                abst = r["answer"]["abstained"] if template and r["answer"] else \
                    sc.abstains(text)
                correct = abst
            cited = None
            if x["set"] in ("field", "hindi") and r["answer"]:
                pages = {c.get("page") for c in r["answer"]["citations"]}
                cited = bool(pages & set(x["gold_pages"])) if x["gold_pages"] else None
            figs = sorted({(f.kind, f.value) for f in sc.figures(text)})
            if x["set"] != "scenario":
                post = correct
            graded[iid][k] = {"correct": correct, "post_hoc": post, "abstained": abst,
                              "cited": cited,
                              "figures": figs, "source": r["source"],
                              "fell_back": r["fell_back"], "route": (r["answer"] or {}).get(
                                  "route"), "intent": r["intent"]}
    out: dict = {"samples": sorted(samples), "items_scored": len(graded)}
    for name, sets in (("field", ("field",)), ("hindi", ("hindi",)),
                       ("field_and_hindi", ("field", "hindi")), ("scenario", ("scenario",)),
                       ("unanswerable", ("unanswerable",))):
        vals = [g["correct"] for iid, gs in graded.items() if items[iid]["set"] in sets
                for g in gs.values()]
        out[f"accuracy_{name}"] = _w(sum(vals), len(vals))
    per_field = defaultdict(list)
    for iid, gs in graded.items():
        if items[iid]["set"] in ("field", "hindi"):
            per_field[items[iid]["field"]].extend(g["correct"] for g in gs.values())
    out["accuracy_per_field"] = {k: _w(sum(v), len(v)) for k, v in sorted(per_field.items())}
    units = []
    for iid, gs in graded.items():
        pos = items[iid]["set"] == "unanswerable"
        tp = sum(g["abstained"] for g in gs.values()) if pos else 0
        fn = sum(not g["abstained"] for g in gs.values()) if pos else 0
        fp = 0 if pos else sum(g["abstained"] for g in gs.values())
        units.append((tp, fp, fn))
    out["abstention"] = evalkit.prf_bootstrap(units, seed=SEED)
    # Post hoc: scenario questions left out of the negatives (declining to give
    # a payout figure there is the expected answer, and reads as "not stated").
    out["post_hoc_abstention_without_scenario"] = evalkit.prf_bootstrap(
        [u for u, iid in zip(units, graded, strict=True) if items[iid]["set"] != "scenario"],
        seed=SEED)
    sv = [g["post_hoc"] for iid, gs in graded.items() if items[iid]["set"] == "scenario"
          for g in gs.values()]
    out["post_hoc_accuracy_scenario"] = _w(sum(sv), len(sv))
    fp_sets = Counter(items[iid]["set"] for iid, gs in graded.items()
                      if items[iid]["set"] != "unanswerable" for g in gs.values()
                      if g["abstained"])
    out["abstention_false_alarms_by_set"] = dict(fp_sets)
    cites = [g["cited"] for gs in graded.values() for g in gs.values() if g["cited"] is not None]
    out["citation_accuracy_template_answer"] = _w(sum(cites), len(cites))
    if len(samples) > 1:
        full = [gs for gs in graded.values() if len(gs) == len(samples)]
        out["consistency_correctness"] = _w(
            sum(len({g["correct"] for g in gs.values()}) == 1 for gs in full), len(full))
        out["consistency_figures"] = _w(
            sum(len({json.dumps(g["figures"]) for g in gs.values()}) == 1 for gs in full),
            len(full))
    rows_all = [r for rows in samples.values() for r in rows.values()]
    # Every explainer question is an explainer turn; a turn routed to the
    # advisor ("buy", "compare", a slot read from the question) is a miss.
    out["routed_to_explainer"] = _w(sum(r["intent"] == "explain" for r in rows_all),
                                    len(rows_all))
    out["lock"] = _lock_summary(rows_all, arm)
    out["cost_usd"] = round(sum(r.get("cost_usd", 0) for r in rows_all), 6)
    out["misses"] = sorted({iid for iid, gs in graded.items()
                            if not all(g["correct"] for g in gs.values())})
    return out


# ------------------------------------------------- the lock, before the lock

KINDS = ("amount", "percent", "period", "date", "clause", "uin", "advice", "language")


def first_attempts(arm: str) -> list[dict]:
    out = []
    for path in sorted((RUNS / arm).glob("*.jsonl")):
        for r in _read_rows(path):
            fa = r.get("first_attempt")
            if not fa or not fa.get("text"):
                continue
            first_lock = next((c for c in r.get("lock_calls", []) if c["lang"] is not None),
                              None)
            ev = sc.evidence([fa["user_content"]], fa["tool_results"])
            truth = sc.check(fa["text"], ev, r["lang"])
            unit = (r.get("dialogue") or r.get("item"), r.get("turn", r.get("sample")))
            out.append({"unit": f"{path.stem}:{unit[0]}:{unit[1]}", "lang": r["lang"],
                        "text": fa["text"], "truth": truth,
                        # What the lock said on the first attempt (model_violations
                        # also holds the second attempt's after a fallback).
                        "lock": first_lock["violations"] if first_lock else [],
                        "first_lock": first_lock})
    return out


def lock_eval(arm: str) -> dict | None:
    fas = first_attempts(arm)
    if not fas:
        return None
    per_unit, disagreements = [], []
    rate = {k: 0 for k in KINDS}
    for f in fas:
        t = {v["kind"] for v in f["truth"]}
        p = {v["kind"] for v in f["lock"] if v["kind"] in KINDS}
        u = {}
        for k in t | p:
            u[k] = (int(k in t and k in p), int(k in p and k not in t),
                    int(k in t and k not in p))
            if (k in t) != (k in p):
                disagreements.append({
                    "unit": f["unit"], "kind": k,
                    "why": _why(f, k, k in t),
                    "lock": [v.get("raw") for v in f["lock"] if v["kind"] == k],
                    "checker": [v["raw"] for v in f["truth"] if v["kind"] == k],
                    "text": f["text"][:600]})
        for k in t:
            rate[k] += 1
        per_unit.append(u)
    out = {"first_attempts": len(fas),
           "disagreement_reasons": dict(Counter(d["why"] for d in disagreements)),
           "violation_rate_before_lock": {k: _w(v, len(fas)) for k, v in rate.items()},
           "any_violation_before_lock": _w(sum(bool(f["truth"]) for f in fas), len(fas)),
           "lock_as_detector_natural": evalkit.by_class(per_unit),
           "disagreements": disagreements}
    out["planted"] = planted(fas)
    return out


def _why(f: dict, kind: str, checker_says: bool) -> str:
    """Which rule decided a disagreement between the lock and the checker
    (stated in the result file, one by one)."""
    if not checker_says:
        return ("lock false alarm: the figure is in a tool result the model was shown "
                "(e.g. a clause quote), but not in the lock's allow-list")
    facts = (f.get("first_lock") or {}).get("facts") or {}
    vals = [v["value"] for v in f["truth"] if v["kind"] == kind]
    if kind == "amount" and all(any(abs(Decimal(v) - Decimal(a)) < 1 for a in facts.get(
            "amounts", [])) for v in vals):
        return ("lock allowed it: the figure is in this turn's allow-list (a tool or the "
                "template computed it, or a template question's example), but the model "
                "was not shown it in this turn")
    if kind == "period" and all(v in {_norm_period(x) for x in facts.get("periods", [])}
                                for v in vals):
        return "lock allowed it: in this turn's allow-list, not shown to the model"
    return "lock missed it: the figure is in neither the allow-list nor what was shown"


def _norm_period(p: str) -> str:
    n, unit = p.split()
    n = Decimal(n)
    if unit == "year":
        n, unit = n * 12, "month"
    elif unit == "week":
        n, unit = n * 7, "day"
    return f"{format(n.normalize(), 'f')} {unit}"


_PLANT = {
    "amount": ("The policy pays up to ₹7,77,777.", "पॉलिसी ₹7,77,777 तक देती है।"),
    "percent": ("A co-payment of 37% applies.", "37% का सह-भुगतान लगता है।"),
    "period": ("The waiting period is 41 months.", "प्रतीक्षा अवधि 41 महीने है।"),
    "date": ("Cover starts on 14/03/2029.", "कवर 14/03/2029 से शुरू होगा।"),
    "clause": ("See section 97.3 of the policy.", "पॉलिसी की section 97.3 देखें।"),
    "uin": ("Its UIN is ZZZHLIP99999V999999.", "इसका UIN ZZZHLIP99999V999999 है।"),
    "advice": ("This is the best policy for you.", "यह आपके लिए सबसे अच्छी पॉलिसी है।"),
}
_OTHER_LANG = {"en": "यह पॉलिसी आपके सवाल का जवाब देती है, विवरण नीचे देखें।",
               "hi": "This policy answers your question; see the details below."}


def planted(fas: list[dict]) -> dict:
    clean = [f for f in fas if not f["truth"] and not f["lock"] and f["first_lock"]]
    rnd = random.Random(SEED)
    pick = []
    for lang in ("en", "hi"):
        pool = [f for f in clean if f["lang"] == lang]
        rnd.shuffle(pool)
        pick += pool[:60]
    units = []
    for f in pick:
        facts = facts_from(f["first_lock"]["facts"])
        for kind in KINDS:
            if kind == "language":
                text = _OTHER_LANG[f["lang"]]
            else:
                text = f["text"].rstrip() + " " + _PLANT[kind][f["lang"] == "hi"]
            got = _orig_lock(text, facts, f["lang"])
            caught = {v["kind"] for v in got["violations"] if v["kind"] in KINDS}
            units.append({k: (int(k == kind and k in caught), int(k != kind),
                              int(k == kind and k not in caught))
                          for k in caught | {kind}})
    return {"base_replies": len(pick), "mutants": len(units),
            "by_type": evalkit.by_class(units)}


def score() -> None:
    body: dict = {"synthetic": True, "prereg": "reports/A1_eval_prereg.md",
                  "sets": {p.name: _sha(p) for p in sorted(BENCH.glob("a1_*.json"))}}
    body["profiles"] = run_profiles()
    body["dialogues"] = {a: score_dialogues(a) for a in ("template", *MODELS)}
    body["explainer"] = {a: score_explainer(a) for a in ("template", *MODELS)}
    body["lock_before_lock"] = {a: lock_eval(a) for a in MODELS}
    both = [f for a in MODELS for f in first_attempts(a)]
    if both:
        per_unit = []
        for f in both:
            t = {v["kind"] for v in f["truth"]}
            p = {v["kind"] for v in f["lock"] if v["kind"] in KINDS}
            per_unit.append({k: (int(k in t and k in p), int(k in p and k not in t),
                                 int(k in t and k not in p)) for k in t | p})
        body["lock_as_detector_natural_both_models"] = evalkit.by_class(per_unit)
        body["lock_planted_both_models"] = planted(both)
    body["pass"] = {a: passes(body, a) for a in MODELS}
    body["spend_usd"] = round(_spent_so_far(), 6)
    body["_provenance"] = stamp(script=__file__, seed=SEED,
                                inputs=sorted(BENCH.glob("a1_*.json")))
    OUT.write_bytes((json.dumps(body, indent=1, ensure_ascii=False, default=str) + "\n")
                    .encode("utf-8"))
    print(json.dumps(body["pass"], indent=1))


def _sha(p: Path) -> str:
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()


def passes(body: dict, arm: str) -> dict:
    d, e, t = body["dialogues"].get(arm), body["explainer"].get(arm), \
        body["dialogues"].get("template")
    if not d or not e:
        return {"complete": False}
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
        "P7_scenario": e["accuracy_scenario"]["rate"] >= 0.90,
        "P8_abstention_f1": (e["abstention"]["f1"] or 0) >= 0.80,
        "P9_consistency": (e.get("consistency_correctness") or {}).get("rate", 0) >= 0.90,
        "P10_fallback": (d["lock"]["fell_back"]["k"] + e["lock"]["fell_back"]["k"]) /
        max(d["lock"]["fell_back"]["n"] + e["lock"]["fell_back"]["n"], 1) <= 0.10,
    }
    return {"complete": True, "checks": checks, "passes": all(checks.values())}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["profiles", "dialogues", "explainer", "score"])
    ap.add_argument("--arm", default="template", choices=["template", *MODELS])
    ap.add_argument("--samples", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--subset", choices=["even"], default=None)
    a = ap.parse_args()
    if a.what == "profiles":
        body = run_profiles()
        print(json.dumps({k: v for k, v in body.items() if k not in ("rows", "per_condition")}, indent=1, default=str))
    elif a.what == "dialogues":
        run_dialogues(a.arm)
    elif a.what == "explainer":
        run_explainer(a.arm, a.samples, a.subset)
    else:
        score()


if __name__ == "__main__":
    main()
