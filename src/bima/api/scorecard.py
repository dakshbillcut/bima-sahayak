"""W1 — insurer scorecard endpoint (Track B).

``GET /api/scorecard`` returns one card per insurer from
``results/w1_scorecard.json`` (built by ``scripts/build_scorecard.py``; no
model, no network, works offline).

Two presentation rules are enforced here, not left to the screen:

* **No ranking.** Cards come back in alphabetical order, whatever the payload
  asks for. A scorecard sorted by "share decided for the policyholder" would
  read as a league table of insurers, which this data cannot support.
* **The warning travels with the numbers**: every response carries the
  sentence that only disputed claims reach the Ombudsman.

Optional payload: ``{"sector": "health" | "general" | "life"}`` to filter.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCORECARD = ROOT / "results" / "w1_scorecard.json"
SECTORS = {"health", "general", "life"}


def scorecard(payload: dict) -> tuple[int, dict]:
    if not SCORECARD.exists():
        return 503, {"error": "results/w1_scorecard.json is missing; run "
                              "python scripts/build_scorecard.py"}
    data = json.loads(SCORECARD.read_text(encoding="utf-8"))
    sector = (payload or {}).get("sector")
    if sector is not None and sector not in SECTORS:
        return 400, {"error": f"sector must be one of {sorted(SECTORS)}"}
    cards = [c for _, c in sorted(data["insurers"].items(), key=lambda kv: kv[0].lower())
             if sector is None or c["sector"] == sector]
    return 200, {
        "warning": data["warning"],
        "rules": data["rules"],
        "sources_available": data["sources_available"],
        "corpus": data["corpus"],
        "insurers": cards,
        "order": "alphabetical (no ranking)",
    }
