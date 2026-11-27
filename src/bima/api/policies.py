"""V1 — serving the policy scores computed by `scripts/run_policy_scores.py`.

Scores are not computed per request: scoring 130 policies means parsing 130
PDFs, which takes minutes. The runner writes `results/v1_scores.json` and this
reads it, so a stale file is visible as a stale `computed_at` rather than as a
slow screen.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .. import library
from .adjudication import BadRequest

ROOT = Path(__file__).resolve().parents[3]
SCORES = ROOT / "results" / "v1_scores.json"


@lru_cache(maxsize=1)
def _load() -> dict:
    if not SCORES.exists():
        return {}
    return json.loads(SCORES.read_text(encoding="utf-8"))


def summary() -> dict:
    body = _load()
    if not body:
        return {"available": False,
                "reason": ("scores have not been computed on this machine. "
                           "Run: python scripts/run_policy_scores.py")}
    s = dict(body["summary"])
    prov = body.get("_provenance", {})
    return {"available": True, "summary": s,
            "on_screen": body["on_screen"],
            "computed_at": prov.get("utc") or prov.get("timestamp"),
            "script": prov.get("script")}


def listing(payload: dict) -> dict:
    """Every scored policy in the demo library, sorted. Coverage-null policies
    sort last, never as if they had scored zero. The 8 specs that are not
    hospitalisation products are left out and riders are labelled (owner
    decision L6, ``bima.library``)."""
    body = _load()
    if not body:
        return {"available": False, "policies": [], **summary()}

    sort = str(payload.get("sort") or "clarity")
    if sort not in ("clarity", "coverage", "insurer"):
        raise BadRequest("sort: one of clarity, coverage, insurer")
    insurer = payload.get("insurer")

    rows = []
    for p in body["policies"]:
        if insurer and p["insurer"] != insurer:
            continue
        if not library.in_demo_library(p["doc_id"]):
            continue
        rows.append({
            "doc_id": p["doc_id"], "insurer": p["insurer"],
            "product": p["product"], "uin": p["uin"],
            "clarity": p["clarity"]["score"] if p["clarity"] else None,
            "coverage": p["coverage"]["score"],
            "coverage_reason": p["coverage"]["reason"],
            "n_defaults": p["coverage"]["n_defaults"],
            "findings": (p["clarity"]["findings"] if p["clarity"] else {}),
            **library.describe(p["doc_id"]),
        })

    def key(r: dict):
        if sort == "insurer":
            return (r["insurer"] or "", -(r["clarity"] or 0))
        v = r[sort]
        # None sorts last in both directions: a missing score is not a bad one.
        return (v is None, -(v or 0))

    rows.sort(key=key)
    return {"available": True, "policies": rows, "count": len(rows),
            "insurers": sorted({p["insurer"] for p in body["policies"]
                                if p["insurer"] and library.in_demo_library(p["doc_id"])}),
            "on_screen": body["on_screen"]}


def detail(payload: dict) -> dict:
    doc_id = str(payload.get("doc_id") or "")
    if not doc_id:
        raise BadRequest("doc_id is required")
    body = _load()
    for p in body.get("policies", []):
        if p["doc_id"] == doc_id and library.in_demo_library(doc_id):
            return {"available": True, **p, **library.describe(doc_id),
                    "on_screen": body["on_screen"]}
    raise BadRequest(f"doc_id: {doc_id!r} is not in the scored set")
