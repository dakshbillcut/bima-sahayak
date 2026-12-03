"""Insurer names in awards, mapped to one entity each (W1).

The mapping lives in ``data/reference/insurer_names.csv`` so a reviewer can
read and correct it without reading code. Two rules:

* **Spelling variants merge; companies do not.** "HDFC Standard Life Insurance
  Co. Ltd." and "HDFC Life Ins Co Ltd" are one entity. A life company and the
  general insurer that shares its brand are not: the parser's own alias table
  sends Reliance Nippon *Life* awards to Reliance General and Aditya Birla Sun
  *Life* to Aditya Birla Health, which this file exists to avoid.
* **Successors are shown, not merged.** An award against Apollo Munich stays
  with Apollo Munich; that it later merged into HDFC ERGO is a note, marked
  unverified until checked against the IRDAI register of insurers.

Patterns are tried in file order and the first match wins, so a life pattern
("SBI Life") is listed before any general one ("SBI General").
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

MAPPING = Path(__file__).resolve().parents[3] / "data" / "reference" / "insurer_names.csv"


@dataclass(frozen=True)
class Entity:
    name: str
    sector: str                  # life | general | health
    successor_note: str = ""
    successor_verified: str = ""


@lru_cache(maxsize=1)
def rules(path: Path = MAPPING) -> tuple[tuple[re.Pattern[str], Entity], ...]:
    with path.open(encoding="utf-8") as fh:
        return tuple(
            (re.compile(row["pattern"], re.I),
             Entity(row["entity"], row["sector"], row.get("successor_note") or "",
                    row.get("successor_verified") or ""))
            for row in csv.DictReader(fh))


def clean(raw: str) -> str:
    """Strip 'RESPONDENT:', 'M/s', punctuation and case, as awards print them."""
    text = re.sub(r"(?i)^\s*(?:respondent|m/s\.?|the)\s*[:\-]?\s*", "", raw or "")
    return " ".join(re.sub(r"[^A-Za-z& ]", " ", text).lower().split())


def match(raw: str | None) -> Entity | None:
    if not raw:
        return None
    text = clean(raw)
    for pattern, entity in rules():
        if pattern.search(text):
            return entity
    return None


def all_matches(raw: str) -> list[Entity]:
    """Every entity whose pattern matches: more than one means the order decides."""
    text = clean(raw)
    seen: dict[str, Entity] = {}
    for pattern, entity in rules():
        if pattern.search(text):
            seen.setdefault(entity.name, entity)
    return list(seen.values())
