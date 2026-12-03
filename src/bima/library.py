"""Which parsed specs the app shows, and how it labels them (owner decision L6, 27 Nov 2026).

All 130 parsed specs stay on disk in ``data/policy_specs/wordings``. Their
product line was judged by Track B on 18 Nov (agent-judged, not checked by a
person) and is in ``results/spec_product_lines.json``
(``scripts/check_spec_product_lines.py``):

    hospitalisation           110  standalone in-patient products: the headline
                                   denominator for V1 scores and coverage
    add_on                      8  riders to a base policy: shown, labelled "rider"
    narrow_hospitalisation      3  surrogacy (2) and PM-JAY: shown, not in the 110
    package_optional_health     1  a home-and-health package: shown, not in the 110
    not_hospitalisation         8  personal accident (4), out-patient only (3), a
                                   drone policy (1): **not** in the demo library

A spec missing from the classification (a newly parsed one) is shown, and
``product_line`` returns "unclassified" for it, so nothing is hidden silently.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRODUCT_LINES = ROOT / "results" / "spec_product_lines.json"

STANDALONE = "hospitalisation"
RIDER = "add_on"
HIDDEN = frozenset({"not_hospitalisation"})

#: The words the screen shows next to a policy's name.
LABELS = {
    "hospitalisation": "hospitalisation policy",
    "add_on": "rider (add-on to a base policy)",
    "narrow_hospitalisation": "narrow in-patient cover (one event or a government scheme)",
    "package_optional_health": "package policy with optional health sections",
    "unclassified": "not yet classified",
}


@lru_cache(maxsize=1)
def _lines() -> dict[str, dict]:
    if not PRODUCT_LINES.exists():
        return {}
    rows = json.loads(PRODUCT_LINES.read_text(encoding="utf-8"))["rows"]
    return {r["doc_id"]: r for r in rows}


def product_line(doc_id: str | None) -> str:
    row = _lines().get(doc_id or "")
    return row["category"] if row else "unclassified"


def kind(doc_id: str | None) -> str:
    """The finer kind recorded with the verdict ("personal accident", "add-on"), or ""."""
    row = _lines().get(doc_id or "")
    return (row or {}).get("kind") or ""


def in_demo_library(doc_id: str | None) -> bool:
    """False for the 8 specs that are not hospitalisation products."""
    return product_line(doc_id) not in HIDDEN


def is_rider(doc_id: str | None) -> bool:
    return product_line(doc_id) == RIDER


def is_standalone(doc_id: str | None) -> bool:
    """One of the 110 standalone hospitalisation products."""
    return product_line(doc_id) == STANDALONE


def label(doc_id: str | None) -> str:
    return LABELS.get(product_line(doc_id), product_line(doc_id))


def describe(doc_id: str | None) -> dict:
    """The fields every library row carries: product_line, rider, product_line_label."""
    return {"product_line": product_line(doc_id), "rider": is_rider(doc_id),
            "product_line_label": label(doc_id)}
