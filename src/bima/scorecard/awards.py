"""Ombudsman award metrics per insurer, from the project's own corpus (W1).

What these numbers are, stated next to them on every screen:

    Only disputed claims reach the Ombudsman. This shows how disputes end,
    not how often claims are denied.

Rules:

* Awards are deduplicated by whitespace-normalised text before counting: the
  corpus holds books twice (``docs/PAPER_FACTS.md`` item 2), and counting
  copies would double some insurers' volumes.
* **Decided in the policyholder's favour** = allowed or partially allowed, out
  of awards with a determined outcome (allowed, partially allowed,
  dismissed). Settled (mediated recommendations), withdrawn and undetermined
  awards are counted and shown, never folded into either side.
* Every rate carries its volume and a Wilson 95% interval; an insurer with
  few awards shows a wide interval instead of a confident-looking rate.
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

from .names import match

WARNING = ("Only disputed claims reach the Ombudsman. This shows how disputes "
           "end, not how often claims are denied.")
FAVOUR = {"allowed", "partially_allowed"}
DETERMINED = FAVOUR | {"dismissed"}
LINES = ("health", "life")


def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def grounds_of(award: dict) -> list[str]:
    """The award's denial grounds as a list.

    ``awards.jsonl`` stores a list; ``awards_recent.jsonl`` stores the same list
    JSON-encoded as a string ('["pre_existing_disease"]'). Until 16 Nov 2026 the
    string was iterated character by character, so cards showed "[" and "]"
    as the most-cited grounds.
    """
    g = award.get("denial_grounds") or []
    if isinstance(g, str):
        g = json.loads(g) if g.strip().startswith("[") else [g]
    return [x for x in g if isinstance(x, str) and x]


def load_awards(paths: Iterable[Path]) -> tuple[list[dict], int]:
    """All awards from the files, first copy of each text only. (rows, dropped)."""
    seen, rows, dropped = set(), [], 0
    for path in paths:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                a = json.loads(line)
                key = " ".join((a.get("full_text") or "").split())
                if key in seen:
                    dropped += 1
                    continue
                seen.add(key)
                rows.append(a)
    return rows, dropped


def metrics(awards: list[dict]) -> dict:
    """Per entity and line: volume, outcomes, favour rate with Wilson CI, grounds."""
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    entities = {}
    unmatched = Counter()
    for a in awards:
        line = a.get("line")
        if line not in LINES:
            continue
        ent = match(a.get("insurer"))
        if ent is None:
            unmatched[line] += 1
            continue
        entities[ent.name] = ent
        groups[(ent.name, line)].append(a)

    out: dict = {}
    for (name, line), rows in sorted(groups.items()):
        outcomes = Counter(r.get("outcome") or "unknown" for r in rows)
        determined = sum(outcomes[o] for o in DETERMINED)
        favour = sum(outcomes[o] for o in FAVOUR)
        ci = wilson(favour, determined)
        years = sorted(r["award_year"] for r in rows
                       if isinstance(r.get("award_year"), int) and 2000 <= r["award_year"] <= 2030)
        grounds = Counter(g for r in rows for g in grounds_of(r))
        ent = entities[name]
        card = out.setdefault(name, {"entity": name, "sector": ent.sector,
                                     "successor_note": ent.successor_note,
                                     "successor_verified": ent.successor_verified,
                                     "lines": {}})
        card["lines"][line] = {
            "awards": len(rows),
            "outcomes": dict(outcomes),
            "determined": determined,
            "decided_for_policyholder": favour,
            "share_for_policyholder": round(favour / determined, 4) if determined else None,
            "wilson_95": [round(x, 4) for x in ci] if ci else None,
            "years": [years[0], years[-1]] if years else None,
            "dated": len(years),
            "top_grounds": grounds.most_common(5),
        }
    return {"insurers": out, "unmatched_by_line": dict(unmatched), "warning": WARNING}
