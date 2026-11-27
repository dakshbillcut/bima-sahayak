"""Hooks for the A1 step-5 evaluations (not run here; ADVISOR.md section 6).

* ``synthetic_profiles(n, seed)``: the fixed set of synthetic households the
  advisor is scored on. Deterministic: same seed, same profiles. Synthetic,
  and every file written from it says so.
* ``shortlist(report)``: what the independent script must reproduce exactly:
  the criterion, the ordered listed doc_ids, and the excluded doc_ids.
* ``slot_accuracy(expected, got)``: per-slot agreement of a dialogue's final
  profile with the profile the dialogue was written to convey (the 50
  scripted dialogues).
"""
from __future__ import annotations

import random
from datetime import date, timedelta

from ..household.profile import CRITERIA

SEED = 20261127
SUMS_INSURED = (300000, 500000, 700000, 1000000, 1500000, 2500000)


def synthetic_profiles(n: int = 100, seed: int = SEED, today: date = date(2026, 11, 27)
                       ) -> list[dict]:
    """``n`` synthetic needs profiles as ``/api/advisor/fit`` payloads."""
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        kind = rnd.choice(("single", "couple", "family", "parents", "senior"))
        members: list[dict] = []
        if kind == "senior":
            members.append({"age": rnd.randint(60, 80), "sex": rnd.choice(["male", "female"]),
                            "relation": "self"})
        else:
            a = rnd.randint(22, 55)
            members.append({"age": a, "sex": rnd.choice(["male", "female"]), "relation": "self"})
            if kind != "single":
                members.append({"age": max(18, a + rnd.randint(-6, 4)),
                                "sex": "female" if members[0]["sex"] == "male" else "male",
                                "relation": "spouse"})
            if kind == "family":
                for _ in range(rnd.randint(1, 3)):
                    members.append({"age": rnd.randint(0, 17), "sex": rnd.choice(
                        ["male", "female", None]), "relation": "child"})
            if kind == "parents":
                members.append({"age": rnd.randint(55, 80), "sex": "male", "relation": "father"})
                if rnd.random() < 0.7:
                    members.append({"age": rnd.randint(50, 78), "sex": "female",
                                    "relation": "mother"})
        has_woman = any(m["sex"] == "female" and 18 <= m["age"] <= 45 for m in members)
        p: dict = {"members": members, "sum_insured": rnd.choice(SUMS_INSURED),
                   "criterion": rnd.choice(CRITERIA)}
        if has_woman and rnd.random() < 0.35:
            p["plans_child"] = True
            if rnd.random() < 0.5:
                p["planned_delivery"] = (today + timedelta(days=rnd.randint(200, 1500))
                                         ).isoformat()
        else:
            p["plans_child"] = False
        if rnd.random() < 0.25:
            p["requires_restoration"] = True
        if rnd.random() < 0.5:
            p["price_level"] = rnd.choice([1, 1.5, 2, 2.5, 3])
        if rnd.random() < 0.5:
            p["room_rate"] = rnd.choice([2500, 4000, 5000, 6000, 8000, 12000])
        if rnd.random() < 0.15:
            p["sector"] = "rural"
        p["_id"] = f"p{i:03d}"
        out.append(p)
    return out


def shortlist(report: dict) -> dict:
    """The part of a fit report the independent script must match exactly."""
    if not report.get("ready"):
        return {"ready": False, "missing": report.get("missing", [])}
    return {"ready": True, "criterion": report["criterion"],
            "order": [e["doc_id"] for e in report["policies"]],
            "not_eligible": sorted(e["doc_id"] for e in report["not_eligible"]),
            "total_you_pay": {e["doc_id"]: e["total_you_pay"] for e in report["policies"]}}


SCORED_SLOTS = ("members", "sum_insured", "plans_child", "room_rate", "price_level",
                "criterion", "requires_restoration", "sector")


def slot_accuracy(expected: dict, got: dict) -> dict[str, bool]:
    """Per slot in ``expected``: does the dialogue's final profile hold it?
    Members compare as sorted (age, sex-if-expected) pairs."""
    out = {}
    for slot in SCORED_SLOTS:
        if slot not in expected:
            continue
        want = expected[slot]
        have = (got.get(slot) or {}).get("value")
        if slot == "members":
            def key(ms, with_sex):
                return sorted((m["age"], m.get("sex") if with_sex else None) for m in ms or [])
            with_sex = any(m.get("sex") for m in want)
            out[slot] = key(want, with_sex) == key(have, with_sex)
        elif isinstance(want, int | float) and have is not None:
            out[slot] = abs(float(have) - float(want)) < 0.01
        else:
            out[slot] = have == want
    return out
