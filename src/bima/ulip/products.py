"""A7 — what IRDAI's product list and Track B's LifeSpec say about a UIN.

* The UIN's own letters (Master Circular on Life Insurance Products, clause
  84): characters 1-3 the insurer's registration number, character 4 L
  (linked), N (non-linked), A or B (riders), G, Y; then the product's serial
  and its version.
* IRDAI's list of life products (the owner's download of 15 Nov 2026,
  ``data/manual/irdai/life_products/*.xlsx``, joined in Track B's census
  ``data/census/products.csv``): name, insurer, dates and whether IRDAI shows
  it as in operation or withdrawn.
* LifeSpec (Track B, ``117f2fd``): the policy document's own statements on
  charges, free look, surrender and loans, with page and quote
  (``data/ulip/lifespec.json``, built by ``scripts/build_ulip_lifespec.py``).
"""
from __future__ import annotations

import csv
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CENSUS = ROOT / "data" / "census" / "products.csv"
LIFESPEC = ROOT / "data" / "ulip" / "lifespec.json"
UIN = re.compile(r"^(\d{3})([LNABGY])(\d{3})V(\d{2})$")
NATURE = {"L": "linked product", "N": "non-linked product", "A": "rider (linked)",
          "B": "rider (non-linked)", "G": "social security or government scheme",
          "Y": "combi product (life insurer lead)"}


def decode(uin: str) -> dict | None:
    m = UIN.match((uin or "").strip().upper())
    if not m:
        return None
    return {"insurer_registration": m.group(1), "nature": NATURE[m.group(2)],
            "linked": m.group(2) in "LA", "product_serial": int(m.group(3)),
            "version": int(m.group(4)), "rule": "84_C2"}


@lru_cache(maxsize=1)
def _census() -> dict[str, dict]:
    if not CENSUS.exists():
        return {}
    with CENSUS.open(encoding="utf-8") as fh:
        return {r["uin"].upper(): r for r in csv.DictReader(fh) if r["line"] == "life"}


@lru_cache(maxsize=1)
def _lifespec() -> dict:
    if not LIFESPEC.exists():
        return {"documents": [], "meta": {}}
    return json.loads(LIFESPEC.read_text(encoding="utf-8"))


def listed(uin: str) -> dict | None:
    r = _census().get((uin or "").strip().upper())
    if not r:
        return None
    return {"product_name": r["product_name"], "insurer": r["insurer"],
            "approved": r["approved"] or None, "closed": r["closed"] or None,
            "status": r["status"], "source": r["source"], "source_date": r["source_date"]}


def lifespec(uin: str) -> list[dict]:
    u = (uin or "").strip().upper()
    return [d for d in _lifespec()["documents"] if d["uin"] == u]


def lifespec_note() -> str | None:
    return _lifespec().get("meta", {}).get("precision_note")


def search(query: str, limit: int = 20) -> list[dict]:
    """Products LifeSpec has read, by UIN or words of the name; for the form's picker."""
    q = (query or "").strip().lower()
    out, seen = [], set()
    for d in _lifespec()["documents"]:
        if d["uin"] in seen:
            continue
        name = d["product_name"].lower()
        if not q or q in d["uin"].lower() or all(w in name for w in q.split()):
            seen.add(d["uin"])
            row = listed(d["uin"]) or {}
            out.append({"uin": d["uin"], "product_name": row.get("product_name") or d["product_name"],
                        "insurer": row.get("insurer"), "status": row.get("status"),
                        "linked": d["linked"]["value"]})
        if len(out) >= limit:
            break
    return out
