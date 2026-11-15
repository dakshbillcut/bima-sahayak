"""A5 evaluation: 450 model-drafted appeal letters (design: reports/A5_design.md).

    python scripts/run_a5_letters.py --pilot      # 2 scenarios x 3 models x 1 sample
    python scripts/run_a5_letters.py --run        # 50 x 3 x 3, resumable
    python scripts/run_a5_letters.py --analyse    # results/a5_letters_eval.json

Paid calls go to the ledger task ``A4A5_claims`` (track A), reserved before
each call and settled with the cost the API reports. The ledger is the data
checkout's ``results/spend.jsonl`` (``BIMA_SPEND_LEDGER``); the API key is
read from that checkout's ``.env`` into this process only and never printed.

Every response is cached under ``data/cache/a5_letters/`` (gitignored) by
model, prompt hash and sample number, so a resumed run never pays twice, and
one row per first draft is appended to ``results/a5_letters_rows.jsonl`` as it
completes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import threading
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

DATA_CHECKOUT = Path(os.environ.get(
    "BIMA_DATA_CHECKOUT", r"C:\Users\dc163\Desktop\Minor Project_DakshAmey"))

MODELS = ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5")
SEED = 20261116
N_SCENARIOS = 50
SAMPLES = 3
MAX_TOKENS = 16000
TASK = "A4A5_claims"
CACHE = ROOT / "data" / "cache" / "a5_letters"
ROWS = ROOT / "results" / "a5_letters_rows.jsonl"
OUT = ROOT / "results" / "a5_letters_eval.json"
SCENARIOS = ROOT / "results" / "a5_letters_scenarios.json"


def _load_env() -> None:
    """The key and the shared ledger path, from the data checkout."""
    os.environ.setdefault("BIMA_SPEND_LEDGER",
                          str(DATA_CHECKOUT / "results" / "spend.jsonl"))
    if os.environ.get("ANTHROPIC_API_KEY"):
        return
    env = DATA_CHECKOUT / ".env"
    for line in env.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == "ANTHROPIC_API_KEY" and value.strip():
            os.environ["ANTHROPIC_API_KEY"] = value.strip().strip('"').strip("'")
            return
    raise SystemExit(f"ANTHROPIC_API_KEY not found in {env}")


# ----------------------------------------------------------------- scenarios


def build_scenarios() -> list[dict]:
    """The 50 scenarios, through the product's own claim -> appeal path."""
    import eval_a4_claims as a4
    from bima.api.adjudication import BadRequest
    from bima.api.appeal import _claim_sheet_and_eligibility
    from bima.api.router import dispatch

    qualifying = []
    for case in a4.make_cases(random.Random(a4.SEED)):
        if not case["letter"]:
            continue
        t, sj = case["t"], case["sj"]
        _, read = dispatch("POST", "/api/claim/bill", {"text": a4.bill_text(case["bill"])})
        _, s = dispatch("POST", "/api/claim/settlement", {"text": case["letter"]})
        s["confirmed"] = True
        settled = t["discharge"] + timedelta(days=10)
        request = {
            "policy": {"doc_id": sj["doc_id"]},
            "personal": {"sum_insured": float(t["si"]), "cumulative_bonus": 0,
                         "deductible": float(t["deductible"]),
                         "co_pay_pct": float(t["copay"]),
                         "claims_paid_this_year": float(t["paid"]),
                         "continuous_since": t["inception"].isoformat(),
                         "declared_conditions": (["a declared condition"]
                                                 if t["ped"] else []),
                         "policy_number": f"P/{case['id']}/2026"},
            "bill": {"lines": read["lines"], "confirmed": True,
                     "admission_date": t["admission"].isoformat(),
                     "discharge_date": t["discharge"].isoformat(),
                     "diagnosis": t["diagnosis"],
                     "room_rate_per_day": float(t["room_rate"]),
                     "room_days": t["room_days"], "member_age": t["age"],
                     "for_declared_condition": t["ped"],
                     "is_accident": t["accident"]},
            "settlement": s,
            "settlement_date": settled.isoformat(),
        }
        try:
            _claim_sheet_and_eligibility(request)
        except BadRequest:
            continue
        qualifying.append({"case": case["id"], "request": request,
                           "wrongful_kinds": sorted({i["kind"] for i in case["items"]
                                                     if i.get("wrongful_amount")}),
                           "diagnosis": t["diagnosis"], "settled": settled})
    rng = random.Random(SEED)
    chosen = rng.sample(qualifying, min(N_SCENARIOS, len(qualifying)))
    out = []
    for i, q in enumerate(chosen):
        kind = "grievance" if i % 2 == 0 else "ombudsman"
        req = dict(q["request"], kind=kind)
        if kind == "ombudsman":
            req.update(representation_sent=(q["settled"] + timedelta(days=7)).isoformat(),
                       insurer_reply="rejected",
                       reply_received=(q["settled"] + timedelta(days=27)).isoformat(),
                       filing_on=(q["settled"] + timedelta(days=40)).isoformat())
        else:
            req.update(filing_on=(q["settled"] + timedelta(days=5)).isoformat())
        out.append({"scenario": f"S{i + 1:02d}", "case": q["case"], "kind": kind,
                    "diagnosis": q["diagnosis"], "wrongful_kinds": q["wrongful_kinds"],
                    "request": req})
    print(f"{len(qualifying)} qualifying cases; {len(out)} chosen "
          f"({sum(s['kind'] == 'grievance' for s in out)} grievance)")
    return out


def sheet_for(scenario: dict):
    from bima.api.appeal import _claim_sheet_and_eligibility
    return _claim_sheet_and_eligibility(scenario["request"])


# -------------------------------------------------------------------- client

_lock = threading.Lock()


class Client:
    """``complete(prompt, system, max_tokens)`` for ``letters.draft``: cached,
    ledgered (track A), one sample slot per instance."""

    def __init__(self, model: str, sample: int, purpose: str, ledger):
        self.model, self.sample, self.purpose, self.ledger = model, sample, purpose, ledger
        self.calls: list[dict] = []

    def complete(self, prompt: str, *, system: str | None = None,
                 max_tokens: int = MAX_TOKENS):
        from bima.llm import anthropic_direct as ad
        from bima.models.llm import LlmResponse

        key = hashlib.sha256(json.dumps(
            [self.model, system or "", prompt, MAX_TOKENS, self.sample]).encode()).hexdigest()
        path = CACHE / f"{key}.json"
        if path.exists():
            msg = json.loads(path.read_text(encoding="utf-8"))
            resp = ad.to_response(self.model, msg)
            self.calls.append(_call_row(resp, cached=True))
            return resp
        body = ad.params_for(self.model, prompt, system, MAX_TOKENS)
        with _lock:
            rid = self.ledger.reserve(
                TASK, ad.estimate(self.model, len(prompt) + len(system or ""), MAX_TOKENS),
                model=self.model, purpose=self.purpose, track="A")
        for attempt in range(5):
            try:
                msg = ad._post("/messages", body)
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 529) and attempt < 4:
                    time.sleep(min(60, 5 * 2 ** attempt))
                    continue
                with _lock:
                    self.ledger.settle(rid, 0, note=f"HTTP {e.code}")
                resp = LlmResponse(text="", model=self.model, error=f"HTTP {e.code}")
                self.calls.append(_call_row(resp, cached=False))
                return resp
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < 4:
                    time.sleep(10)
                    continue
                with _lock:
                    self.ledger.settle(rid, ad.estimate(self.model, len(prompt), MAX_TOKENS),
                                       note=f"network: {e}"[:80])
                resp = LlmResponse(text="", model=self.model, error=str(e))
                self.calls.append(_call_row(resp, cached=False))
                return resp
        resp = ad.to_response(self.model, msg)
        with _lock:
            self.ledger.settle(rid, resp.cost_usd, prompt_tokens=resp.prompt_tokens,
                               completion_tokens=resp.completion_tokens)
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(msg), encoding="utf-8")
        self.calls.append(_call_row(resp, cached=False))
        return resp


def _call_row(resp, *, cached: bool) -> dict:
    return {"cost_usd": resp.cost_usd or 0.0, "prompt_tokens": resp.prompt_tokens,
            "completion_tokens": resp.completion_tokens,
            "finish": getattr(resp, "finish_reason", None), "error": resp.error,
            "cached": cached}


# ----------------------------------------------------------------------- run


def one(scenario: dict, model: str, sample: int, ledger) -> dict:
    from bima.appeal import factlock, letters
    from bima.appeal.factsheet import with_dates

    sheet, elig = sheet_for(scenario)
    client = Client(model, sample, f"A5 letter {scenario['scenario']} s{sample}", ledger)
    draft = letters.draft(sheet, elig, scenario["kind"], client=client, model=model,
                          max_tokens=MAX_TOKENS)
    extra = tuple(f.rule for f in elig.findings)
    checked_sheet = with_dates(sheet, filing_deadline=elig.filing_deadline,
                                       ombudsman_open_from=elig.open_from)
    rechecked = factlock.verify(draft.text, checked_sheet, extra_rules=extra)
    mentions = factlock.extract(draft.text)
    return {
        "scenario": scenario["scenario"], "case": scenario["case"],
        "kind": scenario["kind"], "diagnosis": scenario["diagnosis"],
        "wrongful_kinds": scenario["wrongful_kinds"], "model": model, "sample": sample,
        "source": draft.source, "attempts": draft.attempts,
        "violations_before": list(draft.violations_before),
        "violations_after": list(draft.violations_after),
        "delivered_violations_rechecked": [v.as_dict() for v in rechecked],
        "delivered_mentions": len(mentions),
        "missing_required": list(draft.missing_required),
        "calls": client.calls, "text": draft.text,
    }


def run(scenarios: list[dict], samples: int, workers: int) -> None:
    from bima.llm.budget import Ledger

    ledger = Ledger()
    print(f"ledger: {ledger.path}")
    done = set()
    if ROWS.exists():
        for line in ROWS.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["scenario"], r["model"], r["sample"]))
    jobs = [(s, m, k) for s in scenarios for m in MODELS for k in range(1, samples + 1)
            if (s["scenario"], m, k) not in done]
    print(f"{len(jobs)} letters to draft ({len(done)} already done)")
    ROWS.parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(one, s, m, k, ledger): (s["scenario"], m, k)
                   for s, m, k in jobs}
        for n, f in enumerate(as_completed(futures), start=1):
            row = f.result()
            with _lock, ROWS.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
            cost = sum(c["cost_usd"] for c in row["calls"])
            print(f"[{n}/{len(jobs)}] {row['scenario']} {row['model']} s{row['sample']}: "
                  f"{row['source']}, {len(row['violations_before'])} before, ${cost:.4f}",
                  flush=True)


# ------------------------------------------------------------------- analyse


def template_check() -> dict:
    """The lock on the product's own templates, every scenario, both kinds.

    A template is never re-checked when served, so a template that fails its
    own lock would be invisible in the rows. This is the instrument's false-
    positive rate on the claim path (the A5 pilot found such a case)."""
    from bima.appeal import factlock, letters
    from bima.appeal.factsheet import with_dates

    scenarios = json.loads(SCENARIOS.read_text(encoding="utf-8"))
    checked, failing = 0, []
    for s in scenarios:
        for kind in ("grievance", "ombudsman"):
            req = dict(s["request"], kind=kind)
            if kind == "ombudsman" and "representation_sent" not in req:
                settled = req["settlement_date"]
                from datetime import date
                d = date.fromisoformat(settled)
                req.update(representation_sent=(d + timedelta(days=7)).isoformat(),
                           insurer_reply="rejected",
                           reply_received=(d + timedelta(days=27)).isoformat(),
                           filing_on=(d + timedelta(days=40)).isoformat())
            sheet, elig = sheet_for({"request": req})
            sheet = with_dates(sheet, filing_deadline=elig.filing_deadline,
                               ombudsman_open_from=elig.open_from)
            text = (letters.grievance_template(sheet) if kind == "grievance"
                    else letters.ombudsman_template(sheet, elig))
            extra = tuple(f.rule for f in elig.findings) + ("13(1)(b)", "14(3)(a)", "17(7)")
            found = factlock.verify(text, sheet, extra_rules=extra)
            checked += 1
            if found:
                failing.append({"scenario": s["scenario"], "kind": kind,
                                "violations": [v.as_dict() for v in found]})
    return {"templates_checked": checked, "templates_failing": len(failing),
            "failing": failing}


FIRST_DRAFTS = ROOT / "results" / "a5_letters_first_drafts.json"


def rescore() -> dict:
    """The same 450 first drafts under the current lock (amendment 3).

    ``results/a5_letters_first_drafts.json`` holds each row's first draft,
    recovered from the response cache with the as-run code's prompts; the
    as-run lock on it reproduces every row's recorded violations (450/450).
    No call is made."""
    from bima.appeal import factlock, letters
    from bima.eval.stats import wilson

    if not FIRST_DRAFTS.exists():
        return {"available": False}
    drafts = json.loads(FIRST_DRAFTS.read_text(encoding="utf-8"))
    scenarios = {s["scenario"]: s for s in json.loads(SCENARIOS.read_text(encoding="utf-8"))}
    rows = [json.loads(x) for x in ROWS.read_text(encoding="utf-8").splitlines()]
    per_model: dict[str, dict] = {}
    remaining = []
    for r in rows:
        sheet, elig = sheet_for(scenarios[r["scenario"]])
        checked, extra = letters.lock_inputs(sheet, elig)
        text = drafts[f"{r['scenario']}|{r['model']}|{r['sample']}"]
        found = [v for v in factlock.verify(text, checked, extra_rules=extra)
                 if v.severity != "approximation"]
        m = per_model.setdefault(r["model"], {"n": 0, "k": 0, "kinds": {}})
        m["n"] += 1
        if found:
            m["k"] += 1
            for v in found:
                m["kinds"][v.kind] = m["kinds"].get(v.kind, 0) + 1
            remaining.append({"scenario": r["scenario"], "model": r["model"],
                              "sample": r["sample"], "violations": [v.as_dict() for v in found]})
    for m in per_model.values():
        w = wilson(m["k"], m["n"])
        m["rate"] = round(m["k"] / m["n"], 4)
        m["ci95"] = [round(w.lo, 4), round(w.hi, 4)]
    return {"available": True, "per_model": per_model, "remaining": remaining}


def analyse() -> None:
    from bima.eval.stats import wilson
    from bima.runprov import write_json

    rows = [json.loads(x) for x in ROWS.read_text(encoding="utf-8").splitlines()]
    rows = [r for r in rows if r["sample"] >= 1]

    def ci(k, n):
        w = wilson(k, n)
        return {"k": k, "n": n, "rate": round(k / n, 4) if n else None,
                "ci95": [round(w.lo, 4), round(w.hi, 4)]}

    def fabricated(r, kind=None):
        return [v for v in r["violations_before"]
                if v.get("severity", "fabricated") != "approximation"
                and (kind is None or v["kind"] == kind)]

    out = {"per_model": {}, "design": "reports/A5_design.md"}
    kinds = ("amount", "date", "clause", "rule", "case_no")
    for m in MODELS:
        rs = [r for r in rows if r["model"] == m]
        if not rs:
            continue
        n = len(rs)
        failed = [r for r in rs if fabricated(r)]
        calls = [c for r in rs for c in r["calls"]]
        mentions = sum(r["delivered_mentions"] for r in rs)
        untraced = sum(len(r["delivered_violations_rechecked"]) for r in rs)
        by_scenario: dict[str, list[bool]] = {}
        for r in rs:
            by_scenario.setdefault(r["scenario"], []).append(not fabricated(r))
        omb = [r for r in rs if r["kind"] == "ombudsman"]
        out["per_model"][m] = {
            "letters": n,
            "violation_before_lock": ci(len(failed), n),
            "per_fault_type": {k: ci(sum(1 for r in rs if fabricated(r, k)), n)
                               for k in kinds},
            "approximation_only": sum(1 for r in rs if r["violations_before"]
                                      and not fabricated(r)),
            "wrong_rule": ci(sum(1 for r in rs if fabricated(r, "rule")), n),
            "delivered": {
                "model_first_try": sum(1 for r in rs if r["source"] == "model"
                                       and r["attempts"] == 1),
                "model_after_regeneration": sum(1 for r in rs if r["source"] == "model"
                                                and r["attempts"] == 2),
                "template_after_failure": sum(1 for r in rs
                                              if r["source"] == "template_after_failure"),
                "violations_rechecked": untraced,
                "figures_in_delivered_letters": mentions,
                "figures_traced": mentions - untraced,
            },
            "regeneration_fixed": ci(sum(1 for r in failed if r["source"] == "model"),
                                     len(failed)) if failed else None,
            "all_three_samples_pass": ci(sum(1 for v in by_scenario.values()
                                             if len(v) == SAMPLES and all(v)),
                                         sum(1 for v in by_scenario.values()
                                             if len(v) == SAMPLES)),
            "ombudsman_missing_rule_14_2_item": ci(
                sum(1 for r in omb if r["missing_required"]), len(omb)),
            "cost_usd": round(sum(c["cost_usd"] for c in calls), 4),
            "cost_per_letter_usd": round(sum(c["cost_usd"] for c in calls) / n, 5),
            "mean_output_tokens_per_call": round(
                sum(c["completion_tokens"] for c in calls) / max(len(calls), 1), 1),
            "calls": len(calls),
            "stopped_on_max_tokens": sum(1 for c in calls if c["finish"] == "max_tokens"),
            "errors": sum(1 for c in calls if c["error"]),
        }
    out["total_cost_usd"] = round(sum(v["cost_usd"] for v in out["per_model"].values()), 4)
    out["lock_on_templates"] = template_check()
    out["rescored_under_fixed_lock"] = rescore()
    write_json(OUT, out, script=__file__, seed=SEED, inputs=[ROWS])
    print(json.dumps(out, indent=1)[:4000])


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--pilot", action="store_true")
    g.add_argument("--run", action="store_true")
    g.add_argument("--analyse", action="store_true")
    ap.add_argument("--samples", type=int, default=SAMPLES)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    if a.analyse:
        analyse()
        return
    _load_env()
    if SCENARIOS.exists():
        scenarios = json.loads(SCENARIOS.read_text(encoding="utf-8"))
        for s in scenarios:
            s["request"] = s["request"]
    else:
        scenarios = build_scenarios()
        SCENARIOS.write_text(json.dumps(scenarios, indent=1, default=str), encoding="utf-8")
    if a.pilot:
        global ROWS
        ROWS = ROOT / "results" / "a5_letters_pilot.jsonl"
        run(scenarios[:2], 1, a.workers)
        rows = [json.loads(x) for x in ROWS.read_text(encoding="utf-8").splitlines()]
        for m in MODELS:
            rs = [r for r in rows if r["model"] == m]
            cost = sum(c["cost_usd"] for r in rs for c in r["calls"])
            toks = [c["completion_tokens"] for r in rs for c in r["calls"]]
            print(f"{m}: {len(rs)} letters, ${cost:.4f}, output tokens per call {toks}")
        return
    run(scenarios, a.samples, a.workers)


if __name__ == "__main__":
    main()
