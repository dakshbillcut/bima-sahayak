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
                # A multiset of (age, sex) pairs. The sort key puts an unset sex
                # ("" for None) beside a set one of the same age instead of
                # comparing None with a string, which raises.
                return sorted(((m["age"], m.get("sex") if with_sex else None) for m in ms or []),
                              key=lambda t: (t[0], t[1] or ""))
            with_sex = any(m.get("sex") for m in want)
            out[slot] = key(want, with_sex) == key(have, with_sex)
        elif isinstance(want, int | float) and have is not None:
            out[slot] = abs(float(have) - float(want)) < 0.01
        else:
            out[slot] = have == want
    return out


# --------------------------------------------- detections: P / R / F1 (owner, 27 Nov)
#
# Lead prompt section 5: every detection result is reported as precision,
# recall and F1 computed from counts (TP, FP, FN; never from rounded P and R),
# with a 95% percentile bootstrap interval over 1,000 resamples of the unit
# (a reply, a profile, a dialogue turn), micro (pooled counts) and macro
# (mean over classes with at least 5 positives; the others listed apart).

N_BOOT = 1000
MIN_POSITIVES_FOR_MACRO = 5


def prf(tp: int, fp: int, fn: int) -> dict:
    """Precision, recall and F1 from counts; None where undefined (0/0)."""
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f1}


def prf_bootstrap(units: list[tuple[int, int, int]], *, n_boot: int = N_BOOT,
                  seed: int = 0, alpha: float = 0.05) -> dict:
    """Pooled P/R/F1 over ``units`` (one (tp, fp, fn) per unit) with a
    percentile bootstrap interval that resamples units."""
    tot = [sum(u[i] for u in units) for i in range(3)]
    out = prf(*tot)
    rnd = random.Random(seed)
    draws: dict[str, list[float]] = {"precision": [], "recall": [], "f1": []}
    n = len(units)
    for _ in range(n_boot if n else 0):
        s = [units[rnd.randrange(n)] for _ in range(n)]
        m = prf(*(sum(u[i] for u in s) for i in range(3)))
        for k in draws:
            if m[k] is not None:
                draws[k].append(m[k])
    for k, xs in draws.items():
        xs.sort()
        out[f"{k}_ci95"] = ([xs[int(alpha / 2 * (len(xs) - 1))],
                             xs[int((1 - alpha / 2) * (len(xs) - 1))]] if xs else None)
    out.update(units=n, n_boot=n_boot if n else 0, seed=seed,
               method="percentile bootstrap over units; F1 from pooled counts")
    return out


def by_class(per_unit: list[dict[str, tuple[int, int, int]]], *, n_boot: int = N_BOOT,
             seed: int = 0) -> dict:
    """Per-class, micro and macro P/R/F1. ``per_unit`` holds, for each unit,
    {class: (tp, fp, fn)}."""
    classes = sorted({c for u in per_unit for c in u})
    per = {c: prf_bootstrap([u.get(c, (0, 0, 0)) for u in per_unit], n_boot=n_boot,
                            seed=seed) for c in classes}
    micro = prf_bootstrap([tuple(sum(v[i] for v in u.values()) for i in range(3))
                           for u in per_unit], n_boot=n_boot, seed=seed)
    kept = [c for c in classes if per[c]["tp"] + per[c]["fn"] >= MIN_POSITIVES_FOR_MACRO]
    f1s = [per[c]["f1"] for c in kept if per[c]["f1"] is not None]
    return {"per_class": per, "micro": micro,
            "macro_f1": sum(f1s) / len(f1s) if f1s else None,
            "macro_over": kept,
            "left_out_of_macro": [c for c in classes if c not in kept]}


def set_counts(predicted: set, truth: set) -> tuple[int, int, int]:
    return len(predicted & truth), len(predicted - truth), len(truth - predicted)


def lock_detection(replies: list[dict]) -> dict:
    """The fact lock as a detector, per fault type. Each reply:
    {"planted": [(kind, normalised)], "caught": [(kind, normalised)]}; a caught
    violation that was not planted is a false alarm (FP)."""
    per_unit = []
    for r in replies:
        planted, caught = set(map(tuple, r["planted"])), set(map(tuple, r["caught"]))
        kinds = {k for k, _ in planted | caught}
        per_unit.append({k: set_counts({x for x in caught if x[0] == k},
                                       {x for x in planted if x[0] == k}) for k in kinds})
    return by_class(per_unit)


def eligibility_detection(pairs: list[dict]) -> dict:
    """``filter_eligible`` as a detector of "not eligible", one unit per
    profile. Each pair: {"profile": id, "predicted": status, "truth": status}
    with statuses eligible | unconfirmed | not_eligible. "unconfirmed" is not a
    positive prediction; how often it occurs is reported beside P/R/F1."""
    units: dict[str, list[int]] = {}
    unconfirmed = 0
    for p in pairs:
        pred, true = p["predicted"] == "not_eligible", p["truth"] == "not_eligible"
        u = units.setdefault(p["profile"], [0, 0, 0])
        u[0] += pred and true
        u[1] += pred and not true
        u[2] += true and not pred
        unconfirmed += p["predicted"] == "unconfirmed"
    out = prf_bootstrap([tuple(u) for u in units.values()])
    out["unconfirmed"] = unconfirmed
    out["pairs"] = len(pairs)
    return out


def routing_detection(turns: list[dict]) -> dict:
    """Intent routing per class, one unit per dialogue. Each turn:
    {"dialogue": id, "predicted": intent, "truth": intent}."""
    per_dialogue: dict[str, dict[str, list[int]]] = {}
    for t in turns:
        d = per_dialogue.setdefault(t["dialogue"], {})
        for c in {t["predicted"], t["truth"]}:
            d.setdefault(c, [0, 0, 0])
        if t["predicted"] == t["truth"]:
            d[t["truth"]][0] += 1
        else:
            d[t["predicted"]][1] += 1
            d[t["truth"]][2] += 1
    return by_class([{c: tuple(v) for c, v in d.items()} for d in per_dialogue.values()])
