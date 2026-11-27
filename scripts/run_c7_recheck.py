"""C7 re-check and L8(a) model choice (pre-registration: reports/A5_live_prereg.md).

    python scripts/run_c7_recheck.py --estimate          # no call; prints the cost estimate
    python scripts/run_c7_recheck.py --recheck           # the 30 C7 letters, regenerated
    python scripts/run_c7_recheck.py --select MODEL      # every qualifying scenario, one letter
    python scripts/run_c7_recheck.py --analyse           # results/a5_live_letters.json + report

**Re-check.** Each of the 30 letters the owner read (C7) is drafted again with
its own model and sample number, through the same pipeline as the 450-letter
run (`letters.draft` with `run_a5_letters.Client`: same cache folder, ledger
task A4A5_claims, track A, max_tokens 16,000, each model at its defaults),
now with the fixed fact sheet, prompt and argument check. A scenario whose
claim path no longer offers an appeal under the current specs (Excl02 lists,
1bce868) is reported, not drafted.

**Selection.** Every currently qualifying scenario of the 50, one letter each
(its own kind), drafted by the product's live client (`bima.appeal.live`) for
one model. The pre-registered criteria decide whether that model passes.

Deterministic checks only (the fact lock and `bima.appeal.argument`); no model
judges a letter. Synthetic claims; real policy wordings as parsed.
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

import run_a5_letters as a5  # noqa: E402

KEY = ROOT / "tools" / "letter_review_key.json"
RECHECK = ROOT / "results" / "c7_recheck_rows.jsonl"
SELECT = ROOT / "results" / "a5_live_select_{model}.jsonl"
OUT = ROOT / "results" / "a5_live_letters.json"
REPORT = ROOT / "reports" / "A5_live_letters.md"
C7 = ROOT / "results" / "c7_letter_review.json"
MODELS = a5.MODELS
ARG_KINDS = ("copay_unexplained", "engine_as_insurer", "engine_named")
#: Stop rule (pre-registration): this run spends at most this much (over the cap's
#: committed spend when the run starts).
SPEND_STOP_USD = 8.0

#: Pre-registered thresholds (reports/A5_live_prereg.md section 3).
MIN_MODEL_DELIVERED = 0.90
MAX_FIRST_DRAFT_FABRICATED = 0.05
MAX_COST_PER_LETTER = 0.01


def scenarios() -> dict[str, dict]:
    return {s["scenario"]: s for s in json.loads(a5.SCENARIOS.read_text(encoding="utf-8"))}


def sheet_or_reason(s: dict):
    from bima.api.adjudication import BadRequest
    try:
        return a5.sheet_for(s), None
    except BadRequest as exc:
        return None, str(exc)


def c7_slots() -> list[dict]:
    return [k for k in json.loads(KEY.read_text(encoding="utf-8")) if k["letter"].startswith("L")]


def qualifying() -> list[dict]:
    return [s for s in scenarios().values() if sheet_or_reason(s)[0] is not None]


def _row(s: dict, model: str, sample: int, client, letter: str | None = None) -> dict:
    from bima.appeal import argument, factlock, letters
    sheet, elig = a5.sheet_for(s)
    d = letters.draft(sheet, elig, s["kind"], client=client, model=model, max_tokens=a5.MAX_TOKENS)
    checked, extra = letters.lock_inputs(sheet, elig)
    lock = [v.as_dict() for v in factlock.verify(d.text, checked, extra_rules=extra)
            if v.severity != "approximation"]
    arg = [v.as_dict() for v in argument.check(d.text, sheet)]
    calls = getattr(client, "calls", None)
    return {"letter": letter, "scenario": s["scenario"], "kind": s["kind"], "model": model,
            "sample": sample, "source": d.source, "attempts": d.attempts,
            "violations_before": list(d.violations_before),
            "violations_after": list(d.violations_after),
            "delivered_lock_rechecked": lock, "delivered_argument_rechecked": arg,
            "missing_required": list(d.missing_required), "notes": list(d.notes),
            "calls": calls if calls is not None else client.log, "text": d.text}


class _Logged:
    """Wraps the live client to keep a per-letter call log (cost, cache)."""

    def __init__(self, inner):
        self.inner, self.model, self.log = inner, inner.model, []

    def complete(self, prompt, **kw):
        r = self.inner.complete(prompt, **kw)
        self.log.append({"cost_usd": r.cost_usd or 0.0, "prompt_tokens": r.prompt_tokens,
                         "completion_tokens": r.completion_tokens, "error": r.error,
                         "finish": r.finish_reason})
        return r


def _spent(ledger) -> float:
    return float(ledger.summary().tasks[a5.TASK].committed)


def _run(jobs, path: Path, workers: int) -> None:
    from bima.llm.budget import Ledger
    ledger = Ledger()
    start = _spent(ledger)
    print(f"ledger {ledger.path}; {a5.TASK} committed before: ${start:.4f}")
    done = set()
    if path.exists():
        done = {(r["scenario"], r["model"], r["sample"])
                for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}
    todo = [j for j in jobs if (j[0]["scenario"], j[1], j[2]) not in done]
    print(f"{len(todo)} to draft ({len(done)} done)")

    def work(job):
        s, model, sample, make, letter = job
        if _spent(ledger) - start > SPEND_STOP_USD:
            raise SystemExit(f"stop rule: this run committed more than ${SPEND_STOP_USD}")
        return _row(s, model, sample, make(ledger), letter)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for row in pool.map(work, todo):
            with a5._lock, path.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(row) + "\n")
            cost = sum(c["cost_usd"] for c in row["calls"])
            print(f"{row['letter'] or row['scenario']} {row['model']} s{row['sample']}: "
                  f"{row['source']}, {len(row['violations_before'])} before, ${cost:.4f}", flush=True)
    print(f"{a5.TASK} committed after: ${_spent(ledger):.4f}")


def recheck(workers: int) -> None:
    a5._load_env()
    sc = scenarios()
    jobs = []
    for k in c7_slots():
        s = sc[k["scenario"]]
        if sheet_or_reason(s)[0] is None:
            continue
        jobs.append((s, k["model"], k["sample"],
                     (lambda m, n, lid: lambda led: a5.Client(m, n, f"C7 recheck {lid}", led))(
                         k["model"], k["sample"], k["letter"]), k["letter"]))
    _run(jobs, RECHECK, workers)


def select(model: str, workers: int) -> None:
    from bima.appeal import live
    a5._load_env()
    import os
    jobs = [(s, model, 1,
             (lambda led, sid=s["scenario"]: _Logged(live.LetterClient(
                 model, ledger=led, api_key=os.environ["ANTHROPIC_API_KEY"],
                 purpose=f"L8a select {sid}"))), None)
            for s in qualifying()]
    _run(jobs, Path(str(SELECT).format(model=model)), workers)


def estimate() -> None:
    ev = json.loads((ROOT / "results" / "a5_letters_eval.json").read_text(encoding="utf-8"))
    per = {m: v["cost_per_letter_usd"] for m, v in ev["per_model"].items()}
    sc = scenarios()
    slots = [k for k in c7_slots() if sheet_or_reason(sc[k["scenario"]])[0] is not None]
    gone = [k["letter"] for k in c7_slots() if k not in slots]
    n_q = len(qualifying())
    re_cost = sum(per[k["model"]] for k in slots) * 1.1
    print(f"re-check: {len(slots)} letters ({', '.join(gone)} have no appeal now): "
          f"~${re_cost:.2f} (A5 cost per letter x 1.1)")
    for m in MODELS:
        print(f"select {m}: {n_q} letters ~${per[m] * n_q * 1.1:.2f}")
    worst = re_cost + sum(per[m] * n_q * 1.1 for m in MODELS)
    print(f"worst case (all three models selected in turn): ~${worst:.2f}")


# ------------------------------------------------------------------ analyse


def _kinds(vs):
    return {v["kind"] for v in vs}


def summarise(rows: list[dict]) -> dict:
    from bima.eval.stats import wilson

    def ci(k, n):
        w = wilson(k, n) if n else None
        return {"k": k, "n": n, "rate": round(k / n, 4) if n else None,
                "ci95": [round(w.lo, 4), round(w.hi, 4)] if w else None}

    n = len(rows)
    first_fab = [r for r in rows if any(v["kind"] not in ARG_KINDS
                                        and v.get("severity", "fabricated") != "approximation"
                                        for v in r["violations_before"])]
    first_arg = {k: [r.get("letter") or r["scenario"] for r in rows
                     if k in _kinds(r["violations_before"])] for k in ARG_KINDS}
    delivered_model = [r for r in rows if r["source"] == "model"]
    deliv_arg = {k: [r.get("letter") or r["scenario"] for r in rows
                     if k in _kinds(r["delivered_argument_rechecked"])] for k in ARG_KINDS}
    cost = sum(c["cost_usd"] for r in rows for c in r["calls"])
    omb = [r for r in rows if r["kind"] == "ombudsman"]
    return {
        "letters": n,
        "delivered_by_model": ci(len(delivered_model), n),
        "template_after_failure": sum(r["source"] == "template_after_failure" for r in rows),
        "regenerated": sum(r["source"] == "model" and r["attempts"] == 2 for r in rows),
        "first_draft_fabricated_lock": ci(len(first_fab), n),
        "first_draft_argument_faults": {k: {"letters": v, **ci(len(v), n)} for k, v in first_arg.items()},
        "delivered_lock_violations": sum(len(r["delivered_lock_rechecked"]) for r in rows),
        "delivered_argument_faults": {k: v for k, v in deliv_arg.items()},
        "ombudsman_missing_rule_14_2_item": ci(sum(bool(r["missing_required"]) for r in omb), len(omb)),
        "cost_usd": round(cost, 4),
        "cost_per_letter_usd": round(cost / n, 5) if n else None,
        "calls": sum(len(r["calls"]) for r in rows),
        "errors": sum(1 for r in rows for c in r["calls"] if c.get("error")),
    }


def passes(s: dict) -> dict:
    checks = {
        "P1 delivered letters re-check clean (lock)": s["delivered_lock_violations"] == 0,
        "P2 the two faults absent from delivered letters":
            not any(s["delivered_argument_faults"].values()),
        f"P3 model letter delivered in >= {MIN_MODEL_DELIVERED:.0%}":
            s["delivered_by_model"]["rate"] is not None
            and s["delivered_by_model"]["rate"] >= MIN_MODEL_DELIVERED,
        f"P4 first-draft fabricated lock violations <= {MAX_FIRST_DRAFT_FABRICATED:.0%}":
            s["first_draft_fabricated_lock"]["rate"] <= MAX_FIRST_DRAFT_FABRICATED,
        f"P5 cost per letter <= ${MAX_COST_PER_LETTER}": s["cost_per_letter_usd"] <= MAX_COST_PER_LETTER,
        "P6 no Ombudsman letter misses a rule 14(2) item": s["ombudsman_missing_rule_14_2_item"]["k"] == 0,
    }
    return {"checks": checks, "passes": all(checks.values())}


def analyse() -> None:
    from bima.runprov import write_json
    out: dict = {"prereg": "reports/A5_live_prereg.md"}
    inputs = []
    if RECHECK.exists():
        rows = [json.loads(x) for x in RECHECK.read_text(encoding="utf-8").splitlines()]
        inputs.append(RECHECK)
        c7 = json.loads(C7.read_text(encoding="utf-8"))
        before = {x["letter"]: x for x in c7["letters"]}
        redone = {r["letter"] for r in rows}
        out["recheck"] = {
            "regenerated": sorted(redone),
            "not_regenerated": {x["letter"]: x["sheet_now"] for x in c7["letters"]
                                if x["letter"] not in redone},
            "all": summarise(rows),
            "per_model": {m: summarise([r for r in rows if r["model"] == m]) for m in MODELS},
            "before_on_same_letters": {
                "owner_faults_in_notes": {
                    f: sorted(lid for lid in redone if f in before[lid]["faults_in_note"])
                    for f in ("copay_unexplained", "engine_as_insurer")},
                "check_on_original_text": {
                    f: sorted(lid for lid in redone if f in before[lid]["faults_found_by_check"])
                    for f in ARG_KINDS},
                "owner_verdicts": {v: sorted(lid for lid in redone if before[lid]["verdict"] == v)
                                   for v in ("fine", "wrong_argument", "wrong_fact")}},
            "per_letter": [{k: r[k] for k in ("letter", "scenario", "model", "kind", "source",
                                              "attempts")}
                           | {"first_draft_kinds": sorted(_kinds(r["violations_before"])),
                              "owner_verdict_before": before[r["letter"]]["verdict"]}
                           for r in sorted(rows, key=lambda r: r["letter"])]}
    out["selection"] = {}
    for m in MODELS:
        p = Path(str(SELECT).format(model=m))
        if p.exists():
            rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
            inputs.append(p)
            s = summarise(rows)
            out["selection"][m] = {"summary": s, **passes(s)}
    chosen = next((m for m in MODELS if out["selection"].get(m, {}).get("passes")), None)
    out["chosen_model"] = chosen
    write_json(OUT, out, script=__file__, inputs=inputs)
    REPORT.write_bytes(render(out).encode("utf-8"))
    print(json.dumps({"chosen": chosen, "recheck": out.get("recheck", {}).get("all")}, indent=1)[:3000])


def _ids(v):
    return ", ".join(v) if v else "none"


def render(o: dict) -> str:
    L = ["# A5: letters after the C7 fixes, and the live model (L8(a))", "",
         "Generated by `python scripts/run_c7_recheck.py --analyse`; numbers in "
         "`results/a5_live_letters.json`; pre-registration `reports/A5_live_prereg.md` "
         "(committed before any paid call). Synthetic claims; real policy wordings as parsed. "
         "Every check here is deterministic (the fact lock and `bima.appeal.argument`); no model "
         "judged a letter, and no person has read the regenerated letters yet.", ""]
    rc = o.get("recheck")
    if rc:
        a, b = rc["all"], rc["before_on_same_letters"]
        L += ["## The 30 C7 letters, regenerated", "",
              f"Regenerated {len(rc['regenerated'])}; not regenerated "
              f"{len(rc['not_regenerated'])} ("
              + ", ".join(rc["not_regenerated"]) + ": under the current specs the claim is repudiated "
              "on Excl02, the specified-disease waiting period (1bce868), so the claim path "
              "offers no appeal).", "",
              "| On the same letters | Before (as the owner read them) | After (regenerated) |",
              "|---|---|---|",
              f"| Co-pay share called unexplained | owner's notes: "
              f"{len(b['owner_faults_in_notes']['copay_unexplained'])}; check: "
              f"{len(b['check_on_original_text']['copay_unexplained'])} | delivered: "
              f"{len(a['delivered_argument_faults']['copay_unexplained'])}; in first drafts: "
              f"{a['first_draft_argument_faults']['copay_unexplained']['k']} |",
              f"| Engine figure given to the insurer | owner's notes: "
              f"{len(b['owner_faults_in_notes']['engine_as_insurer'])}; check: "
              f"{len(b['check_on_original_text']['engine_as_insurer'])} | delivered: "
              f"{len(a['delivered_argument_faults']['engine_as_insurer'])}; in first drafts: "
              f"{a['first_draft_argument_faults']['engine_as_insurer']['k']} |",
              f"| Engine or trace named | check: {len(b['check_on_original_text']['engine_named'])} "
              f"| delivered: {len(a['delivered_argument_faults']['engine_named'])}; in first drafts: "
              f"{a['first_draft_argument_faults']['engine_named']['k']} |",
              f"| Fact-lock violations in delivered letters | 0 | {a['delivered_lock_violations']} |",
              f"| Delivered as the model's letter | {len(rc['regenerated'])} | "
              f"{a['delivered_by_model']['k']} (regenerated once: {a['regenerated']}; template: "
              f"{a['template_after_failure']}) |",
              f"| Owner's verdicts before | fine {len(b['owner_verdicts']['fine'])}, wrong argument "
              f"{len(b['owner_verdicts']['wrong_argument'])}, wrong fact "
              f"{len(b['owner_verdicts']['wrong_fact'])} | not read yet |", "",
              f"Cost ${a['cost_usd']} for {a['calls']} calls ({a['errors']} errors).", "",
              "| Model | Letters | Model delivered | First drafts with a fault (co-pay / engine / "
              "named) | First drafts with a fabricated figure | $ |", "|---|---|---|---|---|---|"]
        for m, s in rc["per_model"].items():
            f = s["first_draft_argument_faults"]
            L.append(f"| {m} | {s['letters']} | {s['delivered_by_model']['k']} | "
                     f"{f['copay_unexplained']['k']} / {f['engine_as_insurer']['k']} / "
                     f"{f['engine_named']['k']} | {s['first_draft_fabricated_lock']['k']} | "
                     f"{s['cost_usd']} |")
        L += ["", "| Letter | Model | Kind | Before (owner) | Delivered | Attempts | First-draft "
              "findings |", "|---|---|---|---|---|---|---|"]
        for r in rc["per_letter"]:
            L.append(f"| {r['letter']} | {r['model']} | {r['kind']} | "
                     f"{r['owner_verdict_before'].replace('_', ' ')} | {r['source']} | "
                     f"{r['attempts']} | {', '.join(r['first_draft_kinds']) or '-'} |")
    L += ["", "## Live model choice (pre-registered criteria)", ""]
    if not o["selection"]:
        L.append("Not run.")
    for m, d in o["selection"].items():
        s = d["summary"]
        L += [f"### {m}: {'passes' if d['passes'] else 'does not pass'}", "",
              f"{s['letters']} letters (every qualifying scenario, one each); model delivered "
              f"{s['delivered_by_model']['k']} ({s['delivered_by_model']['ci95']}); regenerated "
              f"{s['regenerated']}; template {s['template_after_failure']}; first drafts with a "
              f"fabricated figure {s['first_draft_fabricated_lock']['k']} "
              f"({s['first_draft_fabricated_lock']['ci95']}); first drafts with a C7 fault: "
              + ", ".join(f"{k} {v['k']}" for k, v in s["first_draft_argument_faults"].items())
              + f"; Ombudsman letters missing a rule 14(2) item "
              f"{s['ombudsman_missing_rule_14_2_item']['k']}/{s['ombudsman_missing_rule_14_2_item']['n']}; "
              f"${s['cost_usd']} (${s['cost_per_letter_usd']} a letter, {s['calls']} calls, "
              f"{s['errors']} errors).", ""]
        L += [f"- {k}: {'yes' if v else 'no'}" for k, v in d["checks"].items()] + [""]
    L.append(f"**Chosen:** {o['chosen_model'] or 'none passed; the product stays template-only'}.")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--estimate", action="store_true")
    g.add_argument("--recheck", action="store_true")
    g.add_argument("--select", choices=MODELS)
    g.add_argument("--analyse", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.estimate:
        estimate()
    elif a.recheck:
        recheck(a.workers)
    elif a.select:
        select(a.select, a.workers)
    else:
        analyse()


if __name__ == "__main__":
    main()
