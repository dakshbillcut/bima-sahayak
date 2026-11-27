"""What the age-0 entry-age fix (28 Nov 2026) moved, on the 100 step-5 profiles.

    python scripts/a1_age0_fix_compare.py     # free, offline

Runs the fit report on every profile twice on the same data: once with the
entry-age rule as it was in A1 step 5 (a member's whole-year age compared
directly with a limit in days, so 0 < 91 days is "not met"), once as fixed
(``eligibility._below_min``/``_above_max``: undecidable without ``age_days``,
so "not stated"). Lists every (profile, policy) pair whose status moved and
every profile whose eligible or not-eligible set moved. Writes
``results/a1_age0_fix.json``. Synthetic profiles.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.advisor import eligibility as el  # noqa: E402
from bima.advisor import report as rp  # noqa: E402
from bima.household.profile import from_payload  # noqa: E402
from bima.runprov import stamp  # noqa: E402

TODAY = date(2026, 11, 27)
OUT = ROOT / "results" / "a1_age0_fix.json"


def _old_below(m, lo_y):
    """Step 5's rule: whole years against the bound, in years."""
    return m.age < lo_y


def _old_above(m, hi_y):
    return m.age > hi_y


def statuses(profiles: list[dict]) -> dict:
    out = {}
    for p in profiles:
        payload = {k: v for k, v in p.items() if not k.startswith("_")}
        rep = rp.fit_report(from_payload(payload), today=TODAY)
        out[p["_id"]] = {e["doc_id"]: e["eligibility"]["status"]
                         for e in rep["policies"] + rep["not_eligible"]}
    return out


def main() -> None:
    profiles = json.loads((ROOT / "data" / "benchmarks" / "a1_profiles.json").read_text(
        encoding="utf-8"))["profiles"]
    new = statuses(profiles)
    keep = el._below_min, el._above_max
    el._below_min, el._above_max = _old_below, _old_above
    try:
        old = statuses(profiles)
    finally:
        el._below_min, el._above_max = keep
    names = {e["doc_id"]: e["product"] for e in json.loads(
        (ROOT / "results" / "spec_product_lines.json").read_text(encoding="utf-8"))["rows"]}
    moved, profiles_moved = [], []
    for pid in new:
        pm = [{"profile": pid, "doc_id": d, "product": names.get(d), "before": old[pid][d],
               "after": s} for d, s in new[pid].items() if old[pid][d] != s]
        moved += pm
        if pm:
            el_b = sorted(d for d, s in old[pid].items() if s == "eligible")
            el_a = sorted(d for d, s in new[pid].items() if s == "eligible")
            profiles_moved.append({
                "profile": pid, "pairs_moved": len(pm),
                "members": next(p["members"] for p in profiles if p["_id"] == pid),
                "eligible_before": el_b, "eligible_after": el_a,
                "eligible_set_changed": el_b != el_a})
    from collections import Counter
    body = {"synthetic": True, "n_profiles": len(new),
            "pairs": sum(len(v) for v in new.values()),
            "pairs_moved": len(moved),
            "transitions": dict(Counter(f"{m['before']}->{m['after']}" for m in moved)),
            "policies_involved": dict(Counter(m["product"] for m in moved)),
            "profiles_with_a_pair_moved": len(profiles_moved),
            "profiles_whose_eligible_set_changed": sum(p["eligible_set_changed"]
                                                       for p in profiles_moved),
            "eligible_per_profile_before": sum(any(s == "eligible" for s in v.values())
                                               for v in old.values()),
            "eligible_per_profile_after": sum(any(s == "eligible" for s in v.values())
                                              for v in new.values()),
            "profiles": profiles_moved, "moved": moved,
            "_provenance": stamp(script=__file__, seed=None,
                                 inputs=[ROOT / "data" / "benchmarks" / "a1_profiles.json"])}
    OUT.write_bytes((json.dumps(body, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    print(json.dumps({k: v for k, v in body.items() if k not in ("moved", "profiles",
                                                                "_provenance")}, indent=1))


if __name__ == "__main__":
    main()
