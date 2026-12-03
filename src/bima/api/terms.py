"""A3 — terms to watch: POST /api/terms.

Request: ``{"policy": {"doc_id": ...}}`` (or ``uin``, or a whole ``spec`` for a
wording the user uploaded). Response, three kinds of flag (docs/TERM_FLAGS.md):

* ``market``: unfavourable terms against the 110 parsed standalone hospitalisation
  policies (owner decision of 28 Nov; ``bima.terms.market.population_files``),
  computed now, deterministically, for any policy;
* ``wording``: B6's dicey-wording flags, precomputed for library documents
  (``data/term_flags/library.json``). Thresholds come from the two people's
  labels (C4) by cross-validation; a flag kind is ``provisional: false`` only
  where the bootstrap interval supports the precision target, and every other
  kind stays provisional and is shown only as "possible"
  (reports/B6_dicey_terms.md §2.2). Not available for an uploaded wording in
  the offline demo;
* ``evidence``: how often each kind of term is a ground in Ombudsman health
  complaints and how often the policyholder won, with redacted award
  excerpts (names removed).

No recommendation is made; the response says so.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from ..terms import market as mk
from .adjudication import BadRequest
from .mypolicy import _spec

LIBRARY = Path(__file__).resolve().parents[3] / "data" / "term_flags" / "library.json"
#: Clauses listed per flag kind, strongest first; the rest are counted. A
#: document has a median of 56 flagged clauses, too many to read as a list.
FLAGGED_SHOWN = 8
POSSIBLE_SHOWN = 4

DISCLAIMER = ("These flags compare this policy's terms with the policies we have "
              "parsed and point at wording that can be read against you. They are "
              "not a recommendation to buy or not buy a policy.")


@lru_cache(maxsize=1)
def library() -> dict | None:
    if not LIBRARY.exists():
        return None
    return json.loads(LIBRARY.read_text(encoding="utf-8"))


def _wording(doc_id: str, lib: dict | None) -> dict:
    if lib is None:
        return {"available": False,
                "reason": "the precomputed clause flags (data/term_flags/library.json) "
                          "are not on this machine"}
    rows = lib["documents"].get(doc_id)
    if rows is None:
        return {"available": False,
                "reason": "dicey-wording flags are precomputed for the parsed library "
                          "only; the model is not run on an uploaded wording offline"}
    by_flag: dict[str, dict] = {}
    for f in lib["flags_shown"]:
        hits = [r for r in rows if f in r["flags"]]
        hits.sort(key=lambda r: -r["flags"][f]["p"])
        flagged = [r for r in hits if r["flags"][f]["status"] == "flag"]
        possible = [r for r in hits if r["flags"][f]["status"] == "possible"]
        meta = lib["thresholds"][f]
        th = meta["chosen"]
        supported = bool(meta.get("supported")) and th is not None

        def view(r, f=f):
            return {"clause_id": r["clause_id"], "page": r["page"],
                    "heading": r["heading"], "text": lib["texts"][r["text_id"]],
                    "probability": r["flags"][f]["p"], "status": r["flags"][f]["status"]}
        by_flag[f] = {
            "why": lib["why"][f],
            "threshold": th["threshold"] if th else None,
            "precision": ({"out_of_fold": th["precision"], "ci95": th["precision_ci95"],
                           "weighted": th.get("precision_weighted"),
                           "weighted_ci95": th.get("precision_weighted_ci95")}
                          if supported else None),
            "threshold_basis": meta.get("basis", "silver_dev"),
            "provisional": not supported,
            "flagged": [view(r) for r in flagged[:FLAGGED_SHOWN]],
            "flagged_total": len(flagged),
            "possible": [view(r) for r in possible[:POSSIBLE_SHOWN]],
            "possible_not_listed": max(len(possible) - POSSIBLE_SHOWN, 0),
        }
    return {"available": True, "flags": by_flag,
            "threshold_status": lib["threshold_status"],
            "precision_target": lib["precision_target"]}


def _evidence(lib: dict | None, wanted_flags: set[str], wanted_grounds: set[str]) -> dict:
    if lib is None:
        return {"available": False, "grounds": {}}
    grounds = {g: v for g, v in lib["grounds"].items()
               if g in wanted_grounds or set(v["flags"]) & wanted_flags}
    return {"available": True, "grounds": grounds,
            "baseline": lib["evidence_baseline"], "caveats": lib["evidence_caveats"],
            "award_text_note": lib["award_text_note"]}


def terms(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")
    spec = _spec(payload.get("policy") or {})
    m = mk.default_market()
    flags = m.flags(spec)
    lib = library()
    wording = _wording(spec.doc_id, lib)
    shown = {f for f, v in (wording.get("flags") or {}).items()
             if v["flagged"] or v["possible"]}
    return {
        "policy": {"doc_id": spec.doc_id, "insurer": spec.insurer,
                   "product_name": spec.product_name, "uin": spec.uin},
        "market": {
            "flags": [f.as_dict() for f in flags],
            "not_stated": m.not_stated(spec),
            "population": len(mk.load_population()),
            "rule": (f"Flagged when worse than at least {m.worse_than_pct:.0f}% of the "
                     f"policies we have that state the same term."),
            "not_compared": ["consumables cover", "modern-treatment limits"],
        },
        "wording": wording,
        "evidence": _evidence(lib, shown, {f.ground for f in flags if f.ground}),
        "disclaimer": DISCLAIMER,
    }
