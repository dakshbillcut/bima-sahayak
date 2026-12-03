"""W4 — switching and porting advisor, no sale (Track B).

``POST /api/porting``::

    {"current_spec": "<spec path>", "target_spec": "<spec path>",
     "continuous_months": 30, "old_sum_insured": 500000,
     "new_sum_insured": 1000000, "renewal_date": "2026-12-31",
     "today": "2026-11-15"}          # today optional

Returns what the person keeps and loses on the target policy, the dates
between which they must apply, a dated checklist, both policies' V1 scores
with the out-of-pocket amount on each standard basket claim side by side
(``results/v1_scores.json``, Track A, ``docs/SCORES.md``), and every clause it
rests on.
``POST /api/porting/policies`` lists the policies that can be compared.

What this endpoint will not do, by design (BUILD_PLAN W4): name a "best"
policy, rank policies, show prices or commissions, or link anywhere but an
insurer's own site. The disclaimer travels in every response.
"""
from __future__ import annotations

import json
from datetime import date
from functools import lru_cache
from pathlib import Path

from .. import library
from ..porting.checklist import checklist
from ..porting.credit import porting_window, waiting_credit
from ..schemas.policy_spec import PolicySpec

ROOT = Path(__file__).resolve().parents[3]
SPECS = ROOT / "data" / "policy_specs"
TERMS = SPECS / "portability_terms.json"
LEDGER = ROOT / "results" / "v1_step1_parse.json"
SCORES = ROOT / "results" / "v1_scores.json"
DISCLAIMER = ("This compares wording and coverage. It does not recommend a policy to buy.")

#: Parsed specs that are not in-patient indemnity products
#: (reports/V1_step1_parse.md); porting between them and hospital cover
#: is not meaningful.
NOT_INPATIENT = ("Domestic-Travel", "student-explore", "Saral-Suraksh", "Accident-Trauma",
                 "care-opd", "Out-Patient", "OPD-Care", "surrogacy")


@lru_cache(maxsize=1)
def _terms() -> dict:
    return json.loads(TERMS.read_text(encoding="utf-8"))["terms"] if TERMS.exists() else {}


@lru_cache(maxsize=1)
def _ledger() -> dict:
    if not LEDGER.exists():
        return {}
    return {d["spec"]: d for d in json.loads(LEDGER.read_text(encoding="utf-8"))["documents"]
            if d.get("status") == "parsed"}


@lru_cache(maxsize=1)
def _scores() -> dict:
    """V1 scores by spec path. A spec file ends ``__<doc_id>.json``, and V1's
    ``doc_id`` is the first 16 hex characters of the document's sha256."""
    if not SCORES.exists():
        return {}
    data = json.loads(SCORES.read_text(encoding="utf-8"))
    by_id = {p["doc_id"]: p for p in data["policies"]}
    out = {path: by_id[d["sha256"][:16]] for path, d in _ledger().items()
           if d.get("sha256", "")[:16] in by_id}
    out["_on_screen"] = data.get("on_screen")
    return out


def _score_row(path: str) -> dict | None:
    p = _scores().get(path)
    if not p:
        return None
    cov = p["coverage"]
    n = cov.get("n_defaults") or 0
    return {"clarity": p["clarity"]["score"], "coverage": cov["score"],
            "coverage_reason": cov.get("reason") or None,
            "coverage_defaults_used": n,
            "defaults_note": (f"Computed with {n} assumed value(s) because the document "
                              "does not state them.") if cov["score"] is not None and n else None}


def _basket(current: str, target: str) -> list[dict]:
    a, b = _scores().get(current), _scores().get(target)
    if not a or not b:
        return []
    other = {c["key"]: c for c in b["coverage"]["claims"]}
    return [{"key": c["key"], "claim": c["name"], "bill": c["bill"],
             "you_pay_current": c["you_pay"], "you_pay_considered": other[c["key"]]["you_pay"],
             "grounds_current": c["grounds"], "grounds_considered": other[c["key"]]["grounds"]}
            for c in a["coverage"]["claims"] if c["key"] in other]


def _spec(path: str) -> PolicySpec:
    if not path or path not in _ledger():
        raise KeyError(f"unknown policy {path!r}; list them with /api/porting/policies")
    return PolicySpec.model_validate_json((ROOT / path).read_text(encoding="utf-8"))


def policies(_: dict) -> tuple[int, dict]:
    rows = []
    for path, d in sorted(_ledger().items(), key=lambda kv: (kv[1]["insurer"], kv[0])):
        if any(tag.lower() in path.lower() for tag in NOT_INPATIENT):
            continue
        # Owner decision L6: the 8 non-hospitalisation specs leave the demo library.
        if not library.in_demo_library(d.get("sha256", "")[:16]):
            continue
        t = _terms().get(path, {})
        rows.append({"spec": path, "insurer": d["insurer"], "uin": d.get("uin"),
                     "document": d["file"], "source_url": d.get("url"),
                     "portability_clause_found": bool(t.get("found")),
                     **library.describe(d.get("sha256", "")[:16]),
                     "scores": _score_row(path)})
    return 200, {"policies": rows, "order": "by insurer, then document (no ranking)",
                 "disclaimer": DISCLAIMER, "scores_note": _scores().get("_on_screen")}


def porting(payload: dict) -> tuple[int, dict]:
    try:
        current, target = payload["current_spec"], payload["target_spec"]
        months = int(payload["continuous_months"])
        old_si, new_si = float(payload["old_sum_insured"]), float(payload["new_sum_insured"])
        renewal = date.fromisoformat(payload["renewal_date"])
        today = date.fromisoformat(payload["today"]) if payload.get("today") else date.today()
        target_spec = _spec(target)
        _spec(current)
    except KeyError as missing:
        return 400, {"error": f"missing or unknown field: {missing}"}
    except (TypeError, ValueError) as bad:
        return 400, {"error": f"bad value: {bad}"}

    cur_terms, tgt_terms = _terms().get(current, {}), _terms().get(target, {})
    window_src = cur_terms.get("window") or tgt_terms.get("window")
    window = win = None
    if window_src:
        w = window_src["value"]
        win = porting_window(renewal, at_least_days=w["at_least_days"],
                             not_earlier_than_days=w["not_earlier_than_days"], today=today)
        window = {"opens": win.opens.isoformat(), "closes": win.closes.isoformat(),
                  "renewal": renewal.isoformat(), "open_today": win.open_today,
                  "days_until_close": win.days_until_close,
                  "rule": w, "page": window_src["page"], "quote": window_src["quote"],
                  "from_policy": current if cur_terms.get("window") else target}

    enhanced = tgt_terms.get("enhanced_si_restarts")
    waits = waiting_credit(target_spec, continuous_months=months, old_sum_insured=old_si,
                           new_sum_insured=new_si, enhanced_restarts=bool(enhanced))
    evidence = {e.clause_id: {"page": e.page, "quote": e.quote}
                for e in target_spec.waiting_periods.evidence}
    return 200, {
        "disclaimer": DISCLAIMER,
        "window": window or {"status": "neither policy states a porting window",
                             "advice": "ask the new insurer for its porting deadline in writing"},
        "credits_transferable": cur_terms.get("credits") or {
            "status": "the current policy's clause does not list them"},
        "waiting_periods_on_new_policy": [
            {"kind": w.kind, "exclusion_code": w.exclusion_code,
             "new_policy_months": w.new_policy_months, "served_months": w.served_months,
             "remaining_on_ported_sum_insured": w.remaining_on_ported_si,
             "remaining_on_increase": w.remaining_on_enhanced_si,
             "clause": evidence.get(w.exclusion_code)} for w in waits],
        "increase_restarts_waits": enhanced or {
            "status": "the new policy's wording does not say; ask the insurer"},
        "checklist": checklist(win, today=today, window_clause=window_src,
                               credits_clause=cur_terms.get("credits"),
                               enhanced_clause=enhanced),
        "scores": {"current": _score_row(current), "considered": _score_row(target),
                   "note": _scores().get("_on_screen")},
        "basket": _basket(current, target),
        "not_shown": ["a recommendation", "a ranking", "prices or commissions"],
        "insurer_links": [d for d in (_ledger()[current].get("url"), _ledger()[target].get("url")) if d],
    }
