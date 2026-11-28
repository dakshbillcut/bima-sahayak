"""A2 evaluation: 30 synthetic users, end to end, against an independent calculator.

    python scripts/eval_a2_personal.py

For each user this builds a schedule (one of three layouts), a hospital's
written estimate, and the answers the user gives to the questions the
schedule leaves open. It then runs the product path:

    schedule text  ->  /api/mypolicy/schedule      (what was read)
    estimate text  ->  /api/mypolicy/hospital-estimate
    both           ->  /api/mypolicy/estimate      (three room rates)

and compares every room's "policy pays" with ``expected()`` below.

**What "expected" is, exactly.** ``expected()`` is a second implementation of
the settlement arithmetic, written for this script. It reads the raw policy
JSON and the user's *true* values (the ones the schedule was rendered from),
never the parsed ones, and imports nothing from ``bima.engine`` or
``bima.personal``. So a mismatch means one of: the schedule reader misread a
value, the bill reader misread a line, the personal wrapper mis-applied a
value, or the two calculators disagree. It is not a hand check. Three users
are worked by hand in ``reports/A2_personal_estimate.md``; the plan's "hand-
checked" for all 30 needs a person, and the per-user workings are written to
the results file for that purpose.

**Everything here is synthetic**: the people, the schedules and the hospital
estimates. The policies are the real parsed wordings.
"""
from __future__ import annotations

import json
import random
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.router import dispatch  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

SEED = 20261111
N_USERS = 30
SPECS = ROOT / "data" / "policy_specs" / "wordings"
OUT = ROOT / "results" / "a2_personal_eval.json"

D = Decimal
DEFAULT_EXEMPT = {"pharmacy", "consumables", "implant", "ambulance"}

NAMES = [("Rohan Mehta", "Anita Mehta"), ("Suresh Iyer", "Lakshmi Iyer"),
         ("Farah Khan", "Imran Khan"), ("Gurpreet Singh", "Harleen Kaur"),
         ("Meera Nair", "Arun Nair"), ("Joseph Dsouza", "Maria Dsouza")]

#: (procedure name, [(description, head, low, high)]). Descriptions avoid the
#: IRDAI non-payable list except "Surgical gloves", which is on it (List I).
PROCEDURES = [
    ("Laparoscopic cholecystectomy", "doctor"),
    ("Hernia repair", "doctor"),
    ("Cataract surgery", "implant"),
    ("Appendicectomy", "doctor"),
    ("Total knee replacement", "implant"),
    ("Hysterectomy", "doctor"),
    ("Coronary angioplasty", "implant"),
    ("Treatment of dengue fever", "pharmacy"),
]
ITEMS = [("Surgeon fees", "doctor", 25000, 90000),
         ("Anaesthetist fees", "doctor", 8000, 25000),
         ("Operation theatre charges", "ot", 12000, 45000),
         ("Laboratory and imaging", "investigation", 4000, 22000),
         ("Nursing charges", "nursing", 3000, 12000),
         ("Pharmacy and medicines", "pharmacy", 6000, 40000),
         ("Implant", "implant", 15000, 120000),
         ("Surgical gloves", "consumables", 300, 1500)]


# ------------------------------------------------- the independent calculator


#: Order of the last three stages in ``expected()``: ``"wording"`` (deductible,
#: then co-pay, then the sum-insured cap; the engine's default since the owner's
#: decision of 28 Nov 2026) or ``"cap_first"`` (the order before). This script's
#: own setting; ``scripts/eval_reference_order.py`` sets it with the product's.
ORDER = "wording"


def r2(x: Decimal) -> Decimal:
    return x.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def months_between(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + (end.month - start.month) - (
        1 if end.day < start.day else 0)


def _limit(lim: dict | None, si: Decimal, total: Decimal | None = None) -> Decimal | None:
    if not lim or lim["basis"] == "no_limit":
        return None
    if lim["basis"] == "absolute":
        return D(lim["amount"])
    if lim["basis"] == "pct_sum_insured" and lim.get("percent") is not None:
        return (si * D(lim["percent"]) / 100).quantize(D("0.01"))
    if lim["basis"] == "pct_claim" and lim.get("percent") is not None and total:
        return (total * D(lim["percent"]) / 100).quantize(D("0.01"))
    return None


def expected(sj: dict, t: dict, rate: Decimal) -> tuple[Decimal, list[str]]:
    """What the policy pays, and the working, from the true values only."""
    work: list[str] = []
    diag = t["procedure"].lower()
    months = months_between(t["inception"], t["admission"])
    for wp in sj["waiting_periods"]["value"] or []:
        m = wp["months"]
        if months >= m:
            continue
        if wp["kind"] == "initial":
            return D(0), [f"inside the {m}-month initial waiting period ({months} served)"]
        if wp["kind"] == "ped" and t["ped"]:
            return D(0), [f"pre-existing, {months} of {m} months served"]
        if wp["kind"] == "specific_disease" and any(
                c.lower() in diag for c in wp.get("applies_to") or []):
            return D(0), [f"specified disease, {months} of {m} months served"]

    si = t["si"]
    days = t["days"]
    room = rate * days
    payable_lines = [(h, a) for _, h, a, np_ in t["items"] if not np_]
    non_payable = sum((a for _, _, a, np_ in t["items"] if np_), D(0))
    total = room + sum((a for _, _, a, _ in t["items"]), D(0))
    work.append(f"bill {total:,.2f} (room {rate:,.0f} x {days})")
    if non_payable:
        total -= non_payable
        work.append(f"non-payable items -{non_payable:,.2f}")

    rr = sj["room_rent"]
    cap = t["room_limit"] if t["room_limit"] is not None else _limit(
        rr["normal_room"]["value"], si)
    ratio = None
    if cap is not None and rate > cap:
        excess = (rate - cap) * days
        total = r2(total - r2(excess))
        ratio = (cap / rate).quantize(D("0.000001"))
        work.append(f"room excess ({rate:,.0f} - {cap:,.2f}) x {days} = -{excess:,.2f}")
    if ratio is not None and rr["proportionate_deduction_applies"]["value"]:
        exempt = rr["proportionate_deduction_excluded_heads"]["value"]
        exempt = set(exempt) if exempt is not None else DEFAULT_EXEMPT
        base = sum((a for h, a in payable_lines if h not in exempt), D(0))
        cut = r2(base * (1 - ratio))
        total = r2(total - cut)
        work.append(f"proportionate: {base:,.2f} x (1 - {ratio}) = -{cut:,.2f}")

    for sub in sj["sub_limits"]["value"] or []:
        if sub["name"].lower() in diag:
            lim = _limit(sub["limit"], si, total)
            if lim is not None and total > lim:
                work.append(f"sub-limit {sub['name']}: capped at {lim:,.2f}")
                total = r2(lim)

    available = max(r2(si + t["bonus"] - t["paid"]), D(0))

    def si_cap(total: Decimal) -> Decimal:
        if total > available:
            work.append(f"sum insured: {available:,.2f} available")
            return available
        return total

    if ORDER == "cap_first":
        total = si_cap(total)

    if t["deductible"] is not None:
        ded = t["deductible"]
    else:
        ded = D(sj["deductible"]["value"]["amount"]) if sj["deductible"]["value"] else D(0)
    if ded > 0:
        cut = min(ded, total)
        total = r2(total - cut)
        work.append(f"deductible -{cut:,.2f}")

    pct = D(0)
    if t["copay"] is not None and t["copay"] > 0:
        pct = t["copay"]                 # the schedule's own, on every claim
    elif sj["co_pay"]["value"]:          # "Nil" leaves the wording's rule
        cp = sj["co_pay"]["value"]
        when = cp["applies_when"]
        if when in ("always", "voluntary"):
            pct = D(cp["percent"])
        elif when.startswith("age_above") and cp.get("age_threshold") is not None:
            pct = D(cp["percent"]) if t["age"] > cp["age_threshold"] else D(0)
    if pct > 0:
        cut = r2(total * pct / 100)
        total = r2(total - cut)
        work.append(f"co-pay {pct}% -{cut:,.2f}")
    if ORDER == "wording":
        total = si_cap(total)
    work.append(f"policy pays {max(total, D(0)):,.2f}")
    return max(total, D(0)), work


# ------------------------------------------------------- synthetic documents


def inr(x: Decimal) -> str:
    """Indian grouping: 7,50,000."""
    s = str(int(x))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts) + "," + tail


def render_schedule(layout: str, u: dict) -> tuple[str, set[str]]:
    """The schedule text and the set of fields it states."""
    start, end = u["policy_start"], u["policy_end"]
    born = [date(start.year - a, 6, 15) for a in u["ages"]]
    if layout == "A":
        text = (
            f"{u['insurer'].upper()}\nPOLICY SCHEDULE\n\n"
            f"Policy Number: {u['policy_number']}\n"
            f"Period of Insurance: From {start:%d/%m/%Y} to {end:%d/%m/%Y}\n"
            f"Date of First Inception: {u['inception']:%d/%m/%Y}\n\n"
            f"Sum Insured (Rs.): {inr(u['si'])}\n"
            f"Cumulative Bonus: " + (f"Rs. {inr(u['bonus'])}" if u["bonus"] else "Nil") + "\n"
            "Deductible: " + (f"Rs. {inr(u['deductible_true'])}" if u["deductible_true"] else "Nil") + "\n"
            "Co-payment: " + (f"{u['copay_true']}%" if u["copay_true"] else "Nil") + "\n"
            + (f"Room Rent Limit: Rs. {inr(u['room_limit'])} per day\n" if u["room_limit"] else "")
            + f"\nPremium (Rs.): {inr(D(u['premium']))}\n\f"
            "DETAILS OF INSURED PERSONS\nSr  Name   Relationship   Date of Birth\n"
            + "".join(f"{i + 1}   {n}        {rel}       {b:%d/%m/%Y}\n"
                      for i, (n, rel, b) in enumerate(zip(u["names"], ("Self", "Spouse"), born, strict=False)))
            + "\nPre-existing Diseases declared: "
            + (", ".join(u["conditions"]) if u["conditions"] else "None") + "\n")
        stated = {"sum_insured", "cumulative_bonus", "deductible", "co_pay_pct",
                  "continuous_since", "declared_conditions", "policy_start"}
        if u["room_limit"]:
            stated.add("room_limit_per_day")
        return text, stated
    if layout == "B":
        text = (
            f"{u['insurer']} - Certificate of Insurance\n"
            f"Policy No. {u['policy_number']}\n"
            f"Policy Period: {start.day} {start:%B %Y} to {end.day} {end:%B %Y}\n"
            f"Insured since: {u['inception'].day}-{u['inception']:%b-%Y}\n"
            f"Total Sum Insured  Rs {inr(u['si'])}/-\n"
            f"No Claim Bonus accrued  Rs {inr(u['bonus'])}\n"
            + (f"Aggregate Deductible  Rs {inr(u['deductible_true'])}\n" if u["deductible_true"] else "")
            + (f"Voluntary Co-pay  {u['copay_true']}%\n" if u["copay_true"] else "")
            + (f"Room rent  Rs {inr(u['room_limit'])} / day\n" if u["room_limit"] else "")
            + f"Total Premium  Rs {inr(D(u['premium']))}\n"
            "Insured members\n"
            + "".join(f"{n}  {rel}  {a} years\n"
                      for n, rel, a in zip(u["names"], ("Self", "Spouse"), u["ages"], strict=False)))
        stated = {"sum_insured", "cumulative_bonus", "continuous_since", "policy_start"}
        if u["deductible_true"]:
            stated.add("deductible")
        if u["copay_true"]:
            stated.add("co_pay_pct")
        if u["room_limit"]:
            stated.add("room_limit_per_day")
        return text, stated
    text = (                                              # C: an e-card
        f"{u['insurer']}\nHEALTH CARD\n"
        f"Policy Number: {u['policy_number']}\n"
        f"Sum Insured: {int(u['si'])}\n"
        f"Valid From: {start:%Y-%m-%d}\nValid Till: {end:%Y-%m-%d}\n"
        f"TPA helpline 1800 000 0000\n")
    return text, {"sum_insured", "policy_start"}


def render_estimate(u: dict) -> str:
    total = u["quoted_rate"] * u["days"] + sum((a for _, _, a, _ in u["items"]), D(0))
    rows = [f"1. Room rent   {u['days']} days   {inr(u['quoted_rate'])}        "
            f"{inr(u['quoted_rate'] * u['days'])}"]
    rows += [f"{i + 2}. {d}                    {inr(a)}"
             for i, (d, _, a, _) in enumerate(u["items"])]
    return (f"CITY CARE HOSPITAL - ESTIMATE\nProcedure: {u['procedure']}\n\n"
            + "\n".join(rows) + f"\n\nEstimated total            {inr(total)}\n"
            f"Advance payable            {inr(D(20000))}\n")


def make_users(rng: random.Random) -> list[dict]:
    files = sorted(SPECS.glob("*.json"))
    specs = [json.loads(p.read_text(encoding="utf-8")) for p in files]
    with_room = [s for s in specs if s["room_rent"]["normal_room"]["value"]]
    without = [s for s in specs if not s["room_rent"]["normal_room"]["value"]]
    proportionate = [s for s in with_room
                     if s["room_rent"]["proportionate_deduction_applies"]["value"]]
    users = []
    for i in range(N_USERS):
        # Three strata of ten. The third was added after the first run: with
        # users drawn only from "states a room rule" and "does not", none of
        # 90 room options triggered a proportionate deduction (11 of 133
        # wordings state one), so a bill line put under the wrong head could
        # not change any answer and the run could not have caught it.
        sj = rng.choice((without, with_room, proportionate)[i % 3])
        si = D(rng.choice([300000, 500000, 750000, 1000000, 1500000]))
        admission = date(2026, 12, 1) + timedelta(days=rng.randrange(0, 120))
        inception = admission - timedelta(days=rng.choice([20, 200, 500, 800, 1200, 1500, 2600]))
        start = inception
        while start + timedelta(days=365) <= admission:
            start = start.replace(year=start.year + 1) if not (
                start.month == 2 and start.day == 29) else start + timedelta(days=365)
        end = start + timedelta(days=364)
        proc, _ = rng.choice(PROCEDURES)
        n_items = rng.randrange(3, 7)
        chosen = rng.sample(ITEMS[:-1], n_items)
        if rng.random() < 0.4:
            chosen.append(ITEMS[-1])
        items = [(d, h, D(rng.randrange(lo, hi, 100)), d == "Surgical gloves")
                 for d, h, lo, hi in chosen]
        # Layout is rotated against the stratum, so every stratum sees all three.
        layout = "ABC"[(i // 3) % 3]
        names = rng.choice(NAMES)
        ages = [rng.randrange(28, 72), rng.randrange(26, 70)]
        u = {
            "id": f"U{i + 1:02d}", "layout": layout, "doc_id": sj["doc_id"],
            "insurer": sj["insurer"].replace("_", " ").title(),
            "policy_number": f"P/{rng.randrange(100000, 999999)}/2026/{rng.randrange(1000, 9999)}",
            "si": si, "bonus": si * rng.choice([0, 0, 10, 25, 50]) / 100,
            "deductible_true": D(rng.choice([0, 0, 0, 10000, 25000])),
            "copay_true": D(rng.choice([0, 0, 10, 20])),
            "room_limit": (D(rng.choice([3000, 5000, 7500]))
                           if rng.random() < 0.35 else None),
            "inception": inception, "policy_start": start, "policy_end": end,
            "admission": admission, "names": list(names), "ages": ages,
            "conditions": rng.choice([[], [], ["Hypertension"], ["Type 2 Diabetes"]]),
            "premium": rng.randrange(9000, 42000),
            "procedure": proc, "items": items, "days": rng.randrange(1, 8),
            "quoted_rate": D(rng.choice([2500, 4000, 6000, 9000, 14000])),
            "paid": si * rng.choice([0, 0, 0, 25, 60, 95]) / 100,
        }
        u["ped"] = bool(u["conditions"]) and rng.random() < 0.5
        users.append((u, sj))
    return users


def run_user(u: dict, sj: dict) -> dict:
    schedule_text, stated = render_schedule(u["layout"], u)
    estimate_text = render_estimate(u)

    # ---- what the schedule reader found, against what the schedule states
    _, read = dispatch("POST", "/api/mypolicy/schedule", {"text": schedule_text})
    got = {f["field"]: f["value"] for f in read["fields"] if not f["conflict"]}
    truth_fields = {
        "sum_insured": float(u["si"]), "cumulative_bonus": float(u["bonus"]),
        "deductible": float(u["deductible_true"]), "co_pay_pct": float(u["copay_true"]),
        "room_limit_per_day": float(u["room_limit"]) if u["room_limit"] else None,
        "continuous_since": u["inception"].isoformat(),
        "policy_start": u["policy_start"].isoformat(),
        "declared_conditions": u["conditions"]}
    field_rows = [{"field": f, "expected": truth_fields[f], "read": got.get(f),
                   "ok": got.get(f) == truth_fields[f]} for f in sorted(stated)]
    spurious = sorted(f for f in got if f in truth_fields and f not in stated)

    # ---- the user answers what the schedule left open. Layout C leaves most
    # open; the user answers some and skips the rest, so assumptions are used.
    personal: dict = {"claims_paid_this_year": float(u["paid"])}
    truth = {"si": u["si"], "procedure": u["procedure"], "days": u["days"],
             "items": u["items"], "admission": u["admission"], "paid": u["paid"],
             "age": u["ages"][0]}
    truth["bonus"] = u["bonus"] if "cumulative_bonus" in stated else D(0)
    truth["deductible"] = u["deductible_true"] if "deductible" in stated else None
    truth["copay"] = u["copay_true"] if "co_pay_pct" in stated else None
    truth["room_limit"] = u["room_limit"] if "room_limit_per_day" in stated else None
    if "continuous_since" in stated:
        truth["inception"] = u["inception"]
    else:
        personal["continuous_since"] = u["inception"].isoformat()   # the user tells us
        truth["inception"] = u["inception"]
    truth["ped"] = u["ped"]

    _, parsed = dispatch("POST", "/api/mypolicy/hospital-estimate", {"text": estimate_text})
    rates = [u["quoted_rate"] / 2, u["quoted_rate"], u["quoted_rate"] * 2]
    request = {
        "policy": {"doc_id": u["doc_id"]}, "schedule_text": schedule_text,
        "personal": personal,
        "admission": {"date": u["admission"].isoformat(), "procedure_name": u["procedure"],
                      "lines": parsed.get("lines"), "days": u["days"],
                      "member_age": u["ages"][0], "for_declared_condition": u["ped"],
                      "room_rates": [{"label": f"Rs {int(r)}", "rate": float(r)} for r in rates]}}
    status, body = dispatch("POST", "/api/mypolicy/estimate", request)

    rooms = []
    for i, rate in enumerate(rates):
        want, working = expected(sj, truth, rate)
        have = D(str(body["options"][i]["policy_pays"])) if status == 200 else None
        rooms.append({"rate": float(rate), "expected": float(want),
                      "got": float(have) if have is not None else None,
                      "ok": have is not None and abs(have - want) <= D("0.01"),
                      "working": working,
                      "engine_steps": ([f"{s['label']} -{s['amount']:,.2f}"
                                        for s in body["options"][i]["steps"]]
                                       + body["options"][i]["grounds"])
                      if status == 200 else [body.get("error")]})
    return {
        "id": u["id"], "layout": u["layout"], "doc_id": u["doc_id"],
        "insurer": sj["insurer"], "uin": sj["uin"], "procedure": u["procedure"],
        "status": status, "error": body.get("error"),
        "reconciliation": parsed.get("reconciliation", {}).get("status"),
        "lines_read": len(parsed.get("lines") or []), "lines_true": len(u["items"]) + 1,
        "schedule_fields": field_rows, "spurious_fields": spurious,
        "assumed": [a["field"] for a in body.get("assumptions", [])],
        "rooms": rooms, "exact": all(r["ok"] for r in rooms),
        "schedule_text": schedule_text, "estimate_text": estimate_text,
    }


def main() -> None:
    rng = random.Random(SEED)
    rows = [run_user(u, sj) for u, sj in make_users(rng)]

    exact = sum(r["exact"] for r in rows)
    rooms = [x for r in rows for x in r["rooms"]]
    rooms_ok = sum(x["ok"] for x in rooms)
    fields = [f for r in rows for f in r["schedule_fields"]]
    fields_ok = sum(f["ok"] for f in fields)
    recon_ok = sum(r["reconciliation"] == "ok" for r in rows)
    lines_ok = sum(r["lines_read"] == r["lines_true"] for r in rows)

    def rate(k: int, n: int) -> dict:
        iv = wilson(k, n)
        return {"k": k, "n": n, "rate": round(k / n, 4) if n else None,
                "wilson95": [round(iv.lo, 4), round(iv.hi, 4)]}

    summary = {
        "users_exact_match": rate(exact, len(rows)),
        "room_options_exact_match": rate(rooms_ok, len(rooms)),
        "schedule_fields_read_correctly": rate(fields_ok, len(fields)),
        "estimates_reconciled": rate(recon_ok, len(rows)),
        "estimates_with_every_line_read": rate(lines_ok, len(rows)),
        "users_with_a_spurious_schedule_field": sum(bool(r["spurious_fields"]) for r in rows),
        "repudiated_rooms": sum(1 for x in rooms if x["expected"] == 0),
        "by_layout": {lay: rate(sum(r["exact"] for r in rows if r["layout"] == lay),
                                sum(1 for r in rows if r["layout"] == lay))
                      for lay in "ABC"},
        "note": ("Synthetic users, schedules and hospital estimates; real "
                 "parsed wordings. Expected values come from a second "
                 "calculator in this script, not from a hand check."),
    }
    write_json(OUT, {"summary": summary, "users": rows}, script=__file__, seed=SEED,
               inputs=[SPECS])

    print(json.dumps(summary, indent=2))
    for r in rows:
        if not r["exact"]:
            print(f"\nMISMATCH {r['id']} layout {r['layout']} {r['insurer']} {r['procedure']} "
                  f"status {r['status']} {r['error'] or ''}")
            for x in r["rooms"]:
                if not x["ok"]:
                    print(f"  rate {x['rate']:.0f}: expected {x['expected']:,.2f} got {x['got']}")
                    print("    expected working:", "; ".join(x["working"]))
                    print("    engine:", "; ".join(str(s) for s in x["engine_steps"]))
            bad = [f for f in r["schedule_fields"] if not f["ok"]]
            if bad:
                print("  schedule misreads:", bad)
    print(f"\n-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
