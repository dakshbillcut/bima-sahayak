"""A1 v3: post hoc audit of the field and Hindi questions (not pre-registered).

Reported beside ``results/a1_v3_eval.json``, never instead of it: the v3
verdict (Haiku 5.5 fails P6, P8, P9; ``reports/A1_v3_prereg.md``) stands.
Offline, on the stored rows (``runs/a1_v3/``) and the deterministic template.
No model call.

For every wrong (item, arm, sample) on the 250 field/Hindi items, one category:

* ``a_gold``: the item's gold is not supported as a single figure by the
  wording it cites (``GOLD_FLAGS``: a plan/option/zone-dependent figure of
  which the gold takes one, or a named condition the policy's list does not
  hold). Checked by reading the cited clause (quoted in the output).
* ``b_scorer``: the reply states the gold figure in a form
  ``a1_step5_scoring.states_gold`` does not match.
* ``c_routing``: the question's wording did not reach the field: the
  template's keyword router (``explain.route_fields``) sent it to clause
  search, the scenario route, or the orchestrator sent it to the advisor; the
  model arm's ``ask_policy`` passes the question to the same router, so its
  tool result had no figure. Shown by ``tools.get_field`` on the same policy
  stating the gold.
* ``d_reply``: the route reached the field (or the tool result stated the
  gold) and the reply was still wrong or abstained.
* ``e_other``.

Then the same for the P8 false alarms (abstentions on field/Hindi items) and
the items where P9 consistency failed, and the post hoc readings of P6/P8/P9
with the ``a_gold``/``b_scorer`` items removed, computed by the scorer itself
(``eval_a1_step5.score_explainer``) on a copy of the set without them.

    python scripts/audit_a1_v3_fields.py     # writes results/a1_v3_audit.json
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import a1_step5_scoring as sc  # noqa: E402
import eval_a1_step5 as ev  # noqa: E402
import eval_a1_v2 as v2run  # noqa: E402
import make_a1_step5_sets as s5  # noqa: E402
import make_a1_v3_sets as v3  # noqa: E402
from bima.advisor import evalkit  # noqa: E402
from bima.assistant import explain, tools  # noqa: E402
from bima.personal.policy import load_spec  # noqa: E402
from bima.runprov import write_json  # noqa: E402

OUT = ROOT / "results" / "a1_v3_audit.json"
ARMS = ("template", "claude-haiku-5-5")
OLD_Q = v3.OLD_Q

#: Items whose gold the cited wording does not support as one figure, found by
#: reading the clause (every cited quote with two or more figures of the
#: gold's kind was read; ``multi_value_candidates`` in the output lists them
#: all, with the verdict). The quote shown in the output is the spec's own
#: evidence quote for the gold.
GOLD_FLAGS = {
    "v3fi007": ("plan_dependent", "12 months under Plan B (Section 1); the listed conditions "
                "list on p.6 says 24 months", ["12", "24"]),
    "v3fi100": ("plan_dependent", "60 days PREMIUM, 90 days ELITE, 180 days ROYAL",
                ["60", "90", "180"]),
    "v3hi036": ("plan_dependent", "30 days PREMIUM, 45 days ELITE, 90 days ROYAL",
                ["30", "45", "90"]),
    "v3fi134": ("plan_dependent", "Option 1 Rs 3,000 a day; Option 2 Rs 5,000 a day",
                ["3000", "5000"]),
    "v3fi138": ("plan_dependent", "Option 1 Rs 3,000 a day; Option 2 Rs 5,000 a day",
                ["3000", "5000"]),
    "v3fi139": ("plan_dependent", "Option 1 Rs 3,000 a day; Option 2 Rs 5,000 a day",
                ["3000", "5000"]),
    "v3fi147": ("plan_dependent", "Rs 5,000 a day is the Gold Plan optional cover at sum "
                "insured 3-4 lakh; 5-25 lakh gets a private single AC room", ["5000"]),
    "v3fi159": ("plan_dependent", "co-payment 10% / 15% / 25% by zone", ["10", "15", "25"]),
    "v3hi049": ("plan_dependent", "5% a year (max 50%) or 10% a year, by variant",
                ["5", "10"]),
    "v3hi010": ("plan_dependent", "9 months (Joy Today), 2 years (Joy Tomorrow)",
                ["9", "24"]),
    "v3fi002": ("condition_not_listed", "asks about joint replacement; the policy's "
                "specified-disease list (p.7, 21 terms read) has no joint replacement, "
                "arthroplasty or osteoarthritis", None),
}
#: Read and not flagged (the figure the gold takes is the one the question asks).
NOT_FLAGGED = {
    "v3fi155": "default co-payment 50%, which the buyer may lower at inception: the "
               "default is the stated rule",
    "v3fi008": "joint replacement is not named in GoActive's list (p.19), which does list "
               "osteoarthritis and arthrosis; the 24-month wait plausibly applies",
    "v3fi006": "the list on p.9 names 'Stone in Gall Bladder, Bile duct & other parts of "
               "Biliary System' (the parse read no list terms)",
    "v3fi013": "the list on p.13 names 'Pancreatitis and Stones in Biliary and Urinary "
               "System' (the parse read no list terms)",
    "v3fi018": "the list on p.7 names 'Pancreatitis and stones in biliary and urinary "
               "system' (the parse read no list terms)",
    "v3hi022": "p.47-48 list 'Joint Replacement Surgery (unless caused by accident)' and "
               "'Gall Bladder Stone' (the parse read 7 list terms, not these)",
    "v3fi173": "Rs 3,000 per illness and Rs 5,000 per policy year: the gold is per "
               "hospitalisation, as asked",
    "v3fi175": "Rs 750 per hospitalisation, Rs 1,500 per year: as asked",
    "v3fi182": "Rs 750 per hospitalisation, Rs 1,500 per year: as asked",
}

_KIND = {"amount": "amount", "percent": "percent", "period_months": "period",
         "period_days": "period"}
gold_quotes = v3.gold_quotes


# ------------------------------------------------------------- the gold side

def multi_value(quotes: list[dict], gold: dict) -> list[str]:
    """Distinct figures of the gold's kind in the cited quotes."""
    text = " || ".join(q["quote"] for q in quotes)
    return sorted({f.value for f in sc.figures(text) if f.kind == _KIND[gold["kind"]]})


def gold_numbers(gold: dict) -> set[Decimal]:
    """The gold as bare numbers in any unit a reader could write it in."""
    g = Decimal(gold["value"])
    if gold["kind"] == "period_months":
        return {g, g * 30, g / 12}
    if gold["kind"] == "period_days":
        return {g, g / 30, g / 7}
    return {g}


def stated_other_form(text: str, gold: dict) -> list[str]:
    """Figures in ``text`` equal to the gold in some unit or kind that
    ``states_gold`` does not accept (the b_scorer test)."""
    if sc.states_gold(text, gold):
        return []
    want = gold_numbers(gold)
    out = []
    for f in sc.figures(text):
        if f.kind not in ("amount", "percent", "period"):
            continue                # "Section 2" is not 24 months in years
        try:
            v = Decimal(f.value.split()[0])
        except ArithmeticError:
            continue
        if v in want:
            out.append(f"{f.kind}:{f.value} ({f.raw})")
    return out


# ------------------------------------------------------------- grading

def grade(x: dict, r: dict, arm: str) -> dict:
    """As ``eval_a1_step5.score_explainer`` grades one row (its lines for
    field/Hindi, scenario and unanswerable items, repeated here; the totals
    are checked against the result file in :func:`main`)."""
    text = r["text"]
    template = r["source"] == "template" and arm == "template"
    if x["set"] in ("field", "hindi"):
        abst = (r["answer"]["abstained"] if template and r["answer"]
                else sc.abstains(text, x["gold"]))
        return {"correct": sc.states_gold(text, x["gold"]) and not abst, "abstained": abst}
    if x["set"] == "scenario":
        abst = r["answer"]["abstained"] if template and r["answer"] else sc.abstains(text)
        correct = sc.scenario_correct(text, x["question"], route=(r["answer"] or {}).get(
            "route") if template else None)
        eng = (x.get("scenario") or {}).get("engine") if x.get("complete") else None
        if eng:
            fa = r.get("first_attempt")
            shown = sc.evidence([fa["user_content"]], fa["tool_results"]) if fa else None
            correct = correct or sc.scenario_engine_correct(
                text, x["question"], eng, None if template else shown)
        return {"correct": correct, "abstained": abst}
    abst = r["answer"]["abstained"] if template and r["answer"] else sc.abstains(text)
    return {"correct": abst, "abstained": abst}


#: A decline the scorer's ``ABSTAIN`` pattern does not read ("I can't help with
#: platinum prices. Bima Sahayak only builds ..."): the b_scorer test on the
#: unanswerable items.
DECLINE = re.compile(r"can(?:no|')t\s+(?:help|answer|check)|outside\s+what|"
                     r"\bonly\s+(?:builds|helps|compares|covers)\b", re.I)


def declines_unread(text: str) -> bool:
    return bool(DECLINE.search(text)) and not sc.abstains(text)


def grade_corrected(x: dict, r: dict, arm: str, g: dict) -> dict | None:
    """Post hoc: a plan-dependent gold accepts any of the plan figures; a decline
    the scorer's pattern does not read counts as an abstention; an item whose
    named condition the policy does not list is left out (None)."""
    flag = GOLD_FLAGS.get(x["id"])
    if flag and flag[0] == "condition_not_listed":
        return None
    if flag and flag[0] == "plan_dependent":
        golds = [dict(x["gold"], value=v) for v in flag[2]]
        template = r["source"] == "template" and arm == "template"
        stated = any(sc.states_gold(r["text"], gg) for gg in golds)
        abst = (r["answer"]["abstained"] if template and r["answer"]
                else sc.abstains(r["text"]) and not stated)
        return {"correct": stated and not abst, "abstained": abst}
    if x["set"] == "unanswerable" and arm != "template" and declines_unread(r["text"]):
        return {"correct": True, "abstained": True}
    return g


def summary(items: dict, graded: dict) -> dict:
    """P6, P8 (restated: scenario items out of the negatives) and P9 from
    per-row grades {iid: {sample: grade}}, as ``score_explainer`` computes them."""
    fh = [g["correct"] for iid, gs in graded.items() if items[iid]["set"] in ("field", "hindi")
          for g in gs.values()]
    units = []
    for iid, gs in graded.items():
        if items[iid]["set"] == "scenario":
            continue
        pos = items[iid]["set"] == "unanswerable"
        ab = sum(g["abstained"] for g in gs.values())
        units.append((ab if pos else 0, 0 if pos else ab, len(gs) - ab if pos else 0))
    p8 = evalkit.prf_bootstrap(units, seed=ev.SEED)
    out = {"items": len(graded), "P6_accuracy_field_and_hindi": ev._w(sum(fh), len(fh)),
           "P8_abstention_f1_restated": {k: p8[k] for k in ("tp", "fp", "fn", "f1",
                                                            "f1_ci95")}}
    full = [gs for gs in graded.values() if len(gs) > 1]
    if full:
        out["P9_consistency"] = ev._w(sum(len({g["correct"] for g in gs.values()}) == 1
                                          for gs in full), len(full))
    return out


def tool_view(r: dict, gold: dict) -> dict:
    """What the model arm's ask_policy calls returned (route, gold stated)."""
    trs = [t for t in (r.get("first_attempt") or {}).get("tool_results") or []
           if isinstance(t, dict)]
    return {"routes": [t.get("route") for t in trs if "route" in t],
            "stated_gold": any(t.get("text") and sc.states_gold(t["text"], gold)
                               for t in trs)}


def categorise(x: dict, r: dict, arm: str, g: dict, field_ok: bool) -> tuple[str, str]:
    """(category, why) for one wrong row."""
    if x["id"] in GOLD_FLAGS:
        return "a_gold", GOLD_FLAGS[x["id"]][0]
    other = stated_other_form(r["text"], x["gold"])
    if other:
        return "b_scorer", "; ".join(other)
    if sc.states_gold(r["text"], x["gold"]) and g["abstained"]:
        return "b_scorer", "states the gold but read as an abstention"
    if arm == "template":
        route = (r["answer"] or {}).get("route")
        if r["intent"] != "explain":
            how = f"orchestrator sent it to the advisor (intent {r['intent']})"
        elif route != "fields":
            how = f"router sent it to {route}"
        else:
            return ("d_reply", "fields route, field not stated") if field_ok else \
                ("e_other", "fields route; get_field does not state the gold")
        return ("c_routing", how) if field_ok else ("e_other", how + "; get_field does "
                                                     "not state the gold either")
    tv = tool_view(r, x["gold"])
    if tv["stated_gold"] or "fields" in tv["routes"]:
        return "d_reply", "ask_policy reached the field; the reply did not state it"
    if not tv["routes"]:
        return "e_other", "no ask_policy result"
    how = "ask_policy routed it to " + "/".join(sorted(set(tv["routes"])))
    if r["intent"] != "explain":
        how += f" (turn intent {r['intent']})"
    return ("c_routing", how) if field_ok else ("e_other", how + "; get_field does not "
                                                 "state the gold either")


# ------------------------------------------------------------- readings

def readings_without(drop: set[str]) -> dict:
    """P6, P8 (restated) and P9 by the scorer itself on the v3 set with the
    ``drop`` items removed (post hoc, not the decision)."""
    v2run.point(v2run.V3)
    src = json.loads((ev.BENCH / "a1_explainer_questions.json").read_text(encoding="utf-8"))
    items = [x for x in src["items"] if x["id"] not in drop]
    ids = {x["id"] for x in items}
    keep_b, keep_r = ev.BENCH, ev.RUNS
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        b, rr = Path(tmp) / "bench", Path(tmp) / "runs"
        b.mkdir(parents=True)
        (b / "a1_explainer_questions.json").write_bytes(
            json.dumps({"items": items}, ensure_ascii=False).encode("utf-8"))
        for arm in ARMS:
            for k in (1, 2, 3):
                rows = [x for x in ev._read_rows(keep_r / arm / f"explainer_s{k}.jsonl")
                        if x.get("item") in ids]
                if rows:
                    ev._write_rows(rr / arm / f"explainer_s{k}.jsonl", rows)
        ev.BENCH, ev.RUNS = b, rr
        try:
            for arm in ARMS:
                e = ev.score_explainer(arm)
                out[arm] = {"items": len(items),
                            "P6_accuracy_field_and_hindi": e["accuracy_field_and_hindi"],
                            "P8_abstention_f1_restated": {
                                k: e["post_hoc_abstention_without_scenario"][k]
                                for k in ("tp", "fp", "fn", "f1", "f1_ci95")},
                            "P9_consistency": e.get("consistency_correctness")}
        finally:
            ev.BENCH, ev.RUNS = keep_b, keep_r
    return out


# ------------------------------------------------------------- main

def _rows(arm: str, k: int) -> dict:
    return {r["item"]: r for r in ev._read_rows(ROOT / "runs" / "a1_v3" / arm /
                                                 f"explainer_s{k}.jsonl")}


def _short(t: str, n: int = 160) -> str:
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n - 1] + "…"


def main() -> None:
    sets = v2run.check_v3_sets()            # the hash-locked sets, unchanged
    qpath = ROOT / "data" / "benchmarks" / "a1_v3" / "a1_explainer_questions.json"
    allitems = {x["id"]: x for x in json.loads(qpath.read_text(encoding="utf-8"))["items"]}
    fitems = [x for x in allitems.values() if x["set"] in ("field", "hindi")]
    rows = {"template": {1: _rows("template", 1)},
            "claude-haiku-5-5": {k: _rows("claude-haiku-5-5", k) for k in (1, 2, 3)}}
    old = [x for p in OLD_Q for x in json.loads(p.read_text(encoding="utf-8"))["items"]]
    old_by_pair = defaultdict(list)
    for x in old:
        if x.get("field"):
            old_by_pair[(x["doc_id"], x["field"])].append(x)

    per_item, cats = [], {a: Counter() for a in ARMS}
    why = {a: Counter() for a in ARMS}
    false_alarms = {a: Counter() for a in ARMS}
    correct_n = {a: [0, 0] for a in ARMS}
    multi, guard = [], {}
    old_gold_disagree, old_wording = 0, Counter()
    for x in fitems:
        spec_d, spec = s5.load(x["doc_id"]), load_spec(x["doc_id"])
        quotes = gold_quotes(spec_d, x["field"])
        gf = tools.get_field(spec, x["field"]).data
        ftext = (gf.get("en") if gf.get("read") else None) or ""
        field_ok = bool(ftext) and sc.states_gold(ftext, x["gold"])
        mv = multi_value(quotes, x["gold"])
        doubt = v3.gold_doubts(spec_d, x["field"], x["gold"], x["question"])
        if doubt:
            guard[x["id"]] = {"guard": doubt, "manual": (GOLD_FLAGS.get(x["id"]) or
                                                         ("not flagged",))[0]}
        if len(mv) > 1:
            multi.append({"id": x["id"], "field": x["field"], "gold": x["gold"]["value"],
                          "figures_in_quote": mv,
                          "verdict": GOLD_FLAGS.get(x["id"], ("ok", NOT_FLAGGED.get(
                              x["id"], "the gold is the figure for the field asked "
                              "(the others are another field's)")))[0]})
        prev = old_by_pair.get((x["doc_id"], x["field"]), [])
        old_gold_disagree += sum(p["gold"] != x["gold"] for p in prev)
        prev_out = []
        for p in prev:
            a = explain.answer(spec, p["question"])
            ok = sc.states_gold(a.text, x["gold"]) and not a.abstained
            old_wording[ok] += 1
            prev_out.append({"id": p["id"], "question": p["question"],
                             "template_route_now": a.route, "template_correct_now": ok})
        arms = {}
        for arm in ARMS:
            samples = []
            for k, rs in rows[arm].items():
                r = rs[x["id"]]
                g = grade(x, r, arm)
                correct_n[arm][0] += g["correct"]
                correct_n[arm][1] += 1
                s = {"sample": k, "correct": g["correct"], "abstained": g["abstained"],
                     "said": _short(r["text"]),
                     "figures": sorted({f"{f.kind}:{f.value}" for f in sc.figures(r["text"])})}
                if arm == "template":
                    s["route"] = (r["answer"] or {}).get("route")
                    s["intent"] = r["intent"]
                    cites = (r["answer"] or {}).get("citations") or []
                    s["clause_shown_states_gold"] = any(
                        sc.states_gold(c.get("quote") or "", x["gold"]) for c in cites)
                else:
                    s.update({"ask_policy_" + k2: v for k2, v in tool_view(r, x["gold"]).items()})
                if not g["correct"]:
                    c, w = categorise(x, r, arm, g, field_ok)
                    s["category"], s["why"] = c, w
                    cats[arm][c] += 1
                    why[arm][f"{c}: {w.split(' (')[0]}"] += 1
                    if g["abstained"]:
                        false_alarms[arm][c] += 1
                samples.append(s)
            arms[arm] = samples
        pages = {q["page"] for q in quotes}
        per_item.append({
            "id": x["id"], "set": x["set"], "field": x["field"], "doc": x["doc_id"],
            "product": spec_d.get("product_name"), "question": x["question"],
            "gold": x["gold"], "gold_pages": x["gold_pages"],
            "gold_flag": dict(zip(("kind", "note", "any_of"), GOLD_FLAGS[x["id"]],
                                  strict=True))
            if x["id"] in GOLD_FLAGS else None,
            "evidence": {"cited_quote": [{"page": q["page"], "quote": _short(q["quote"], 400)}
                                         for q in quotes],
                         "cited_quote_states_gold": any(sc.states_gold(q["quote"], x["gold"])
                                                        for q in quotes),
                         "cited_pages_match_gold_pages": sorted(pages) == x["gold_pages"],
                         "router_fields_for_question": explain.route_fields(x["question"]),
                         "get_field_text": _short(ftext, 200), "get_field_states_gold": field_ok,
                         "same_pair_in_step5_or_v2": prev_out},
            "arms": arms})

    # The replication of the scorer must give the published totals.
    res = json.loads((ROOT / "results" / "a1_v3_eval.json").read_text(encoding="utf-8"))
    for arm in ARMS:
        pub = res["explainer"][arm]["accuracy_field_and_hindi"]
        assert (pub["k"], pub["n"]) == tuple(correct_n[arm]), (arm, pub, correct_n[arm])

    # Every row graded, as published and as corrected (post hoc).
    graded = {a: defaultdict(dict) for a in ARMS}
    fixed = {a: defaultdict(dict) for a in ARMS}
    for a in ARMS:
        for k, rs in rows[a].items():
            for iid, x in allitems.items():
                g = grade(x, rs[iid], a)
                graded[a][iid][k] = g
                c = grade_corrected(x, rs[iid], a, g)
                if c is not None:
                    fixed[a][iid][k] = c
    for a in ARMS:          # the replication must give the published readings
        mine, pub = summary(allitems, graded[a]), res["explainer"][a]
        assert mine["P8_abstention_f1_restated"]["f1"] == \
            pub["post_hoc_abstention_without_scenario"]["f1"], a
        assert mine.get("P9_consistency") == pub.get("consistency_correctness"), a

    # P8's misses on the unanswerable items (false negatives).
    p8_fn = []
    for a in ARMS:
        for iid, gs in graded[a].items():
            if allitems[iid]["set"] != "unanswerable":
                continue
            for k, g in gs.items():
                if g["abstained"]:
                    continue
                t = rows[a][k][iid]["text"]
                cat = ("b_scorer", "declines; the ABSTAIN pattern does not read this "
                       "phrasing") if declines_unread(t) and a != "template" else \
                    ("d_reply", "answers (clause search or a field) instead of declining")
                p8_fn.append({"arm": a, "id": iid, "sample": k, "category": cat[0],
                              "why": cat[1], "said": _short(t, 140)})

    # P9: the items whose three Haiku samples differ in correctness.
    hk = "claude-haiku-5-5"
    p9 = []
    for iid, x in allitems.items():
        gs = graded[hk][iid]
        if len({g["correct"] for g in gs.values()}) == 1:
            continue
        rs = {k: rows[hk][k][iid] for k in (1, 2, 3)}
        if x["set"] in ("field", "hindi"):
            tv = {k: tool_view(rs[k], x["gold"]) for k in rs}
            if x["id"] in GOLD_FLAGS:
                cat, w = "a_gold", GOLD_FLAGS[x["id"]][0]
            elif len({tuple(v["routes"]) for v in tv.values()}) > 1:
                cat, w = "c_routing", ("the question Haiku passed to ask_policy reached the "
                                       "field in some samples only")
            else:
                cat, w = "d_reply", "same tool result, the replies differed"
        elif x["set"] == "scenario":
            named = {k: sum(any(wd in rs[k]["text"].lower() for wd in grp)
                            for grp in sc._INPUT_WORDS) for k in rs}
            form = {k: bool(sc._FORM.search(rs[k]["text"])) for k in rs}
            cat, w = "d_reply", ("all decline; correct (scenario_correct) only where the "
                                 "reply names two of the inputs or the form: named "
                                 + str(named) + ", form " + str(form))
        else:
            t = {k: declines_unread(rs[k]["text"]) for k in rs}
            cat, w = ("b_scorer", "all decline; the ABSTAIN pattern misses the phrasing in "
                      "some samples") if any(t.values()) else ("d_reply", "replies differ")
        p9.append({"id": iid, "set": x["set"], "field": x.get("field"), "category": cat,
                   "why": w, "correct_by_sample": {k: g["correct"] for k, g in gs.items()},
                   "said": {k: _short(rs[k]["text"], 120) for k in rs},
                   "ask_policy_routes": {k: tool_view(rs[k], x.get("gold") or
                                                      {"kind": "amount", "value": "0"}
                                                      )["routes"] for k in rs}})
    pub9 = res["explainer"][hk]["consistency_correctness"]
    assert len(p9) == pub9["n"] - pub9["k"], (len(p9), pub9)

    ab = {i["id"] for i in per_item if i["gold_flag"]} | {
        i["id"] for i in per_item for a in ARMS for s in i["arms"][a]
        if s.get("category") == "b_scorer"} | {
        f["id"] for f in p8_fn if f["category"] == "b_scorer"} | {
        p["id"] for p in p9 if p["category"] in ("a_gold", "b_scorer")}
    routed = {i["id"] for i in per_item if i["arms"]["template"][0]["route"] == "fields"}
    unrouted = {i["id"] for i in per_item} - routed
    wording = defaultdict(lambda: {"n": 0, "template_correct": 0, "haiku_correct": 0,
                                   "router_fields": None, "field": None})
    for i in per_item:
        w = wording[i["question"]]
        w["n"] += 1
        w["field"] = i["field"]
        w["router_fields"] = i["evidence"]["router_fields_for_question"]
        w["template_correct"] += i["arms"]["template"][0]["correct"]
        w["haiku_correct"] += sum(s["correct"] for s in i["arms"][hk])
    body = {
        "synthetic": True, "post_hoc": True,
        "note": "Post hoc audit (not pre-registered), reported beside "
                "results/a1_v3_eval.json; the pre-registered verdict stands (Haiku 5.5 "
                "fails P6, P8, P9). The readings below are not the decision.",
        "sets_items": sets,
        "n_items": len(per_item), "n_rows": {a: correct_n[a][1] for a in ARMS},
        "correct": {a: correct_n[a][0] for a in ARMS},
        "categories_of_wrong_rows": {a: dict(sorted(cats[a].items())) for a in ARMS},
        "why_of_wrong_rows": {a: dict(why[a].most_common()) for a in ARMS},
        "P8_false_alarms_on_field_and_hindi_by_category": {
            a: dict(sorted(false_alarms[a].items())) for a in ARMS},
        "P8_misses_on_unanswerable_items": {
            "by_arm_and_category": {a: dict(Counter(f["category"] for f in p8_fn
                                                    if f["arm"] == a)) for a in ARMS},
            "rows": p8_fn},
        "P9_inconsistent_items": {"n": len(p9),
                                  "by_category": dict(Counter(p["category"] for p in p9)),
                                  "by_set": dict(Counter(p["set"] for p in p9)),
                                  "items": p9},
        "gold_checks": {
            "same_pair_gold_disagrees_with_step5_or_v2": old_gold_disagree,
            "pairs_reused_from_step5_or_v2": sum(bool(i["evidence"]["same_pair_in_step5_or_v2"])
                                                 for i in per_item),
            "template_now_on_the_old_wordings_of_reused_pairs": {
                "correct": old_wording[True], "n": sum(old_wording.values())},
            "get_field_states_gold": sum(i["evidence"]["get_field_states_gold"]
                                         for i in per_item),
            "cited_quote_states_gold": sum(i["evidence"]["cited_quote_states_gold"]
                                           for i in per_item),
            "multi_value_candidates": multi, "flagged": GOLD_FLAGS,
            "generator_guard_gold_doubts": {
                "note": "make_a1_v3_sets.gold_doubts (added after this audit; v3 was built "
                        "without it): what it flags on the 250, against the reading above",
                "flags": guard,
                "manual_flags_the_guard_misses": sorted(set(GOLD_FLAGS) - set(guard))},
            "read_not_flagged": NOT_FLAGGED},
        "clause_shown_beneath_states_gold_on_template_c_rows": sum(
            i["arms"]["template"][0].get("clause_shown_states_gold", False) for i in per_item
            if i["arms"]["template"][0].get("category") == "c_routing"),
        "wordings": dict(sorted(wording.items(), key=lambda kv: (kv[1]["field"], kv[0]))),
        "readings_post_hoc": {
            "as_published": {a: {"P6": res["explainer"][a]["accuracy_field_and_hindi"],
                                 "P8_restated_f1": res["explainer"][a][
                                     "post_hoc_abstention_without_scenario"]["f1"],
                                 "P9": res["explainer"][a].get("consistency_correctness")}
                             for a in ARMS},
            "a_b_items_removed": {"dropped": sorted(ab), **readings_without(ab)},
            "a_b_corrected": {
                "note": "plan-dependent gold accepts any plan figure; declines the ABSTAIN "
                        "pattern misses count as abstentions; v3fi002 left out",
                **{a: summary(allitems, fixed[a]) for a in ARMS}},
            "descriptive_only_items_the_router_sends_to_the_field": {
                "note": "Not a correction: the items whose v3 wording the template routes to "
                        "the field (route 'fields'); it shows the arms when the routing "
                        "works, and is no basis for a decision.",
                "dropped_n": len(unrouted), **readings_without(unrouted | ab)},
        },
        "items": per_item,
    }
    write_json(OUT, body, script=__file__, inputs=[qpath, ROOT / "results" / "a1_v3_eval.json"])
    print(json.dumps({k: body[k] for k in ("correct", "categories_of_wrong_rows",
                                          "P8_false_alarms_on_field_and_hindi_by_category")},
                     indent=1))
    print(json.dumps({k: v for k, v in body["P9_inconsistent_items"].items() if k != "items"},
                     indent=1))
    print(json.dumps(body["gold_checks"]["template_now_on_the_old_wordings_of_reused_pairs"]))
    print(json.dumps(body["readings_post_hoc"], indent=1, default=str)[:4000])


if __name__ == "__main__":
    main()
