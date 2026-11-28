"""A6 evaluation: 100 synthetic households against an independent calculator.

    python scripts/eval_a6_portfolio.py

Each household (seeded, ``SEED``) has 1 to 5 members, 0 to 3 health policies
and 0 to 2 life policies. A health policy is either **typed in** (sum insured,
and maybe a room limit, a co-pay, a deductible, proportionate deduction yes or
no) or a **library** policy (one of the 110 standalone hospitalisation
wordings, at a sum insured, with a start of continuous cover). Every household
goes through ``POST /api/portfolio/check`` and every figure is compared with
``expected()`` below.

**What "expected" is.** A second implementation written for this script. It
imports nothing from ``bima.portfolio``, ``bima.advisor`` or
``bima.household``:

* the basket is rebuilt from the CGHS 2020 CSV and the rules table in
  ``docs/ADVISOR.md`` section 2 (with 7.1's "larger of all figures on the
  row"), and the bill split from the shares ADVISOR.md names (V0's
  ``BILL_SHAPE``, restated here as numbers);
* a **typed** policy is settled by this script's own arithmetic (room excess,
  proportionate deduction with the default exempt heads, sum insured,
  deductible, co-pay, in the order ``ORDER`` names), never by the engine;
* a **library** policy is settled by calling ``bima.engine.claims.adjudicate``
  on a claim this script builds itself (A2's ``effective_spec`` writes the sum
  insured over the wording), the way A1's independent script uses the engine;
* the range for several policies (para 18(a)), the floater drawn down in one
  year, the waiting-period gaps, the NSS-weighted expected shortfall (only the
  NSS table lookup ``bima.advisor_data.hospitalisation_rate`` is shared),
  renewals, premiums, gaps, overlaps and life cover are all recomputed here.

So a mismatch means the product and this calculator read the rules
differently, or one of them has a bug. **Checked by code, not by hand**; the
hand-checked cases are the known-answer tests in
``tests/test_portfolio_check.py``. Everything here is synthetic: people,
schedules, bills; the library wordings are real.
"""
from __future__ import annotations

import csv
import json
import random
import re
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.advisor_data import hospitalisation_rate  # noqa: E402
from bima.api.router import dispatch  # noqa: E402
from bima.engine.claims import adjudicate  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.library import is_standalone  # noqa: E402
from bima.personal.policy import PersonalPolicy, effective_spec, from_user, load_spec  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ChargeHead, ClaimInput, ClaimLine  # noqa: E402

SEED = 20261128
N = 100
TODAY = date(2026, 11, 28)
OUT = ROOT / "results" / "a6_portfolio_eval.json"
CGHS = ROOT / "data" / "reference" / "cghs__New_CGHS_rate_list_2020.csv"
SPECS = ROOT / "data" / "policy_specs" / "wordings"
D = Decimal
ZERO = Decimal(0)

# ADVISOR.md section 2: key, serial, days, diagnosis, min age, max age, female, maternity
RULES = [("hernia", 428, 3, "Inguinal hernia repair (hernioplasty)", 18, 120, False, False),
         ("appendix", 449, 3, "Appendicectomy", 0, 17, False, False),
         ("cataract", 156, 1, "Cataract surgery (phaco with foldable IOL), day care", 50, 120,
          False, False),
         ("angioplasty", 545, 4,
          "Heart attack treated by balloon coronary angioplasty (PTCA)", 45, 120, False, False),
         ("normal_delivery", 611, 3, "Normal delivery (maternity)", 18, 45, True, True),
         ("caesarean", 614, 4, "Caesarean delivery (maternity)", 18, 45, True, True)]
# V0's bill shape, as ADVISOR.md section 2 uses it.
SHARES = [("doctor", D("0.26")), ("ot", D("0.17")), ("investigation", D("0.11")),
          ("nursing", D("0.07")), ("pharmacy", D("0.19")), ("implant", D("0.14")),
          ("consumables", D("0.06"))]
DEFAULT_EXEMPT = {"pharmacy", "consumables", "implant", "ambulance"}
PER_YEAR = {"annual": 1, "half_yearly": 2, "quarterly": 4, "monthly": 12}
GRACE = {"monthly": 15, "quarterly": 30, "half_yearly": 30, "annual": 30}
DEPENDANT = ("child", "son", "daughter", "dependent child")


#: Order of the last three stages in ``typed_pays()``: ``"wording"`` (deductible,
#: co-pay, then the sum-insured cap; the engine's default since 28 Nov 2026) or
#: ``"cap_first"``. This script's own setting for its own arithmetic;
#: ``scripts/eval_reference_order.py`` sets it with the engine's.
ORDER = "wording"


def r2(x: Decimal) -> Decimal:
    return x.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def nabh_rates() -> dict[int, Decimal]:
    want = {r[1] for r in RULES}
    out: dict[int, Decimal] = {}
    with CGHS.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            try:
                s = int(row["serial"])
            except (TypeError, ValueError):
                continue
            if s not in want:
                continue
            nums = [D(x) for x in (row["rate"], row["rate_secondary"]) if x]
            nums += [D(x) for x in re.findall(r"(?<![\w.])\d+(?:\.\d+)?$", row["procedure"].strip())]
            out[s] = max(nums)
    return out


NABH = nabh_rates()


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    try:
        return d.replace(year=d.year + y, month=m + 1)
    except ValueError:
        return (d.replace(year=d.year + y, month=m + 1, day=1) + timedelta(days=31)).replace(day=1)


def basket(members: list[dict], plans_child: bool, level: Decimal, room: Decimal) -> list[dict]:
    out = []
    for i, m in enumerate(members):
        for key, serial, days, diag, lo, hi, female, mat in RULES:
            if not lo <= m["age"] <= hi or (female and m.get("sex") != "female"):
                continue
            if mat and not plans_child:
                continue
            cost = (NABH[serial] * level).quantize(D("1"))
            lines = [("room", room * days)]
            lines += [(h, (cost * s).quantize(D("1"))) for h, s in SHARES]
            lines = [x for x in lines if x[1] > 0]
            out.append({"member": i, "key": key, "days": days, "diag": diag, "mat": mat,
                        "lines": lines, "room": room,
                        "bill": sum((a for _, a in lines), D(0))})
    return out


def typed_pays(p: dict, c: dict, used: Decimal = ZERO) -> Decimal:
    t = p["policy"]["typed"]
    si = D(str(t["sum_insured"]))
    total = c["bill"]
    rate, days = c["room"], c["days"]
    cap = None
    if t.get("room_limit_per_day") is not None:
        cap = D(str(t["room_limit_per_day"]))
    elif t.get("room_cap_pct") is not None:
        cap = (si * D(str(t["room_cap_pct"])) / 100).quantize(D("0.01"))
    if cap is not None and rate > cap:
        total = r2(total - r2((rate - cap) * days))
        if t.get("proportionate") is True:
            ratio = (cap / rate).quantize(D("0.000001"))
            base = sum((a for h, a in c["lines"] if h != "room" and h not in DEFAULT_EXEMPT),
                       D(0))
            total = r2(total - r2(base * (1 - ratio)))
    available = max(si - used, D(0))
    if ORDER == "cap_first":
        total = min(total, available)
    ded = D(str(t.get("deductible") or 0))
    if ded > 0:
        total = r2(total - min(ded, total))
    pct = D(str(t.get("co_pay_pct") or 0))
    if pct > 0:
        total = r2(total - r2(total * pct / 100))
    if ORDER == "wording":
        total = min(total, available)
    return max(total, D(0))


def library_pays(p: dict, c: dict, members: list[dict], *, inception: date,
                 used: Decimal = ZERO) -> tuple[Decimal, list[str]]:
    spec = load_spec(p["policy"]["doc_id"])
    eff = effective_spec(PersonalPolicy(spec=spec, sum_insured=from_user(
        D(str(p["personal"]["sum_insured"])))))
    lines = [ClaimLine(line_id=f"L{j:03d}", description=h, head=ChargeHead(h), amount=a)
             for j, (h, a) in enumerate(c["lines"])]
    adj = adjudicate(eff, ClaimInput(
        claim_id="x", policy_inception=inception, admission_date=TODAY,
        discharge_date=TODAY + timedelta(days=c["days"]), lines=lines,
        room_rate_charged=c["room"], room_category_occupied="Room",
        insured_age=members[c["member"]]["age"], diagnosis=c["diag"],
        is_pre_existing=False, is_accident=False, sum_insured_already_used=used))
    return adj.payable_amount, list(adj.repudiation_grounds)


def pays(p, c, members, *, real=False, used=ZERO):
    if "typed" in p["policy"]:
        return typed_pays(p, c, used)
    inception = (date.fromisoformat(p["personal"]["continuous_since"]) if real
                 else add_months(TODAY, -48))
    return library_pays(p, c, members, inception=inception, used=used)[0]


def expected(req: dict) -> dict:
    hh = req["household"]
    members = hh["members"]
    level = D(str(hh.get("price_level") or 1))
    room = D(str(hh.get("room_rate") or 5000))
    claims = basket(members, bool(hh.get("plans_child")), level, room)
    health = req.get("health") or []
    rows = {}
    alone_all = {}
    for ci, c in enumerate(claims):
        cov = [p for p in health if c["member"] in p["covers"]]
        alone = {p["id"]: pays(p, c, members) for p in cov}
        alone_all[ci] = alone
        lo = max(alone.values()) if alone else D(0)
        hi = min(c["bill"], sum(alone.values(), D(0))) if alone else D(0)
        rows[(c["member"], c["key"])] = {"bill": c["bill"], "you_pay_low": c["bill"] - hi,
                                         "you_pay_high": c["bill"] - lo, "covered": bool(alone),
                                         "pays_high": hi}
    exp_members = {}
    for i, m in enumerate(members):
        rate = hospitalisation_rate(m["age"], sex=m.get("sex") or "all").value / D(1000)
        mine = [(c, rows[(c["member"], c["key"])]) for c in claims if c["member"] == i]
        out = {}
        for which in ("you_pay_low", "you_pay_high"):
            plain = [r[which] for c, r in mine if not c["mat"]]
            births = [r[which] for c, r in mine if c["mat"]]
            t = D(0)
            if plain:
                t += rate * sum(plain, D(0)) / len(plain)
            if births:
                t += sum(births, D(0)) / len(births)
            out[which] = t.quantize(D("1"), rounding=ROUND_HALF_UP)
        exp_members[i] = out
    floaters = {}
    for p in health:
        if len(set(p["covers"])) < 2 or p.get("floater") is False:
            continue
        picks = []
        for m in sorted(set(p["covers"])):
            cands = [(ci, c) for ci, c in enumerate(claims) if c["member"] == m and not c["mat"]]
            if cands:
                picks.append(max(cands, key=lambda x: (x[1]["bill"], -x[0])))
        if len(picks) < 2:
            continue
        used, together = D(0), D(0)
        for _ci, c in picks:
            got = pays(p, c, members, used=used)
            together += c["bill"] - got
            used += got
        separate = sum((c["bill"] - alone_all[ci][p["id"]] for ci, c in picks), D(0))
        floaters[p["id"]] = (r2(together), r2(separate))
    waiting = set()
    for p in health:
        if "typed" in p["policy"]:
            continue
        for ci, c in enumerate(claims):
            if c["member"] not in p["covers"]:
                continue
            if pays(p, c, members, real=True) < alone_all[ci][p["id"]]:
                waiting.add((p["id"], c["member"], c["key"]))
    gaps = set()
    for i in range(len(members)):
        if not any(i in p["covers"] for p in health):
            gaps.add(("no_health_cover", i))
    for (i, key), r in rows.items():
        if r["covered"] and r["pays_high"] == 0:
            gaps.add(("claim_not_paid", i, key))
    for pid, i, key in waiting:
        gaps.add(("waiting_period", i, key, pid))
    life = req.get("life") or []
    earners = [i for i, m in enumerate(members) if m.get("annual_income")]
    for i in earners:
        if not any(p.get("life_assured") == i for p in life):
            gaps.add(("no_life_cover", i))
    deps = [m for m in members if m.get("dependant") or
            (m.get("dependant") is None and (m.get("relation") or "") in DEPENDANT)]
    if deps and earners and not any(p.get("life_assured") in earners for p in life):
        gaps.add(("dependants_without_life_cover",))
    overlaps = {(i, tuple(p["id"] for p in health if i in p["covers"]))
                for i in range(len(members))
                if sum(i in p["covers"] for p in health) >= 2}
    renew = {}
    for p in health:
        end = (p.get("personal") or {}).get("policy_end")
        if end:
            d = (date.fromisoformat(end) - TODAY).days
            renew[p["id"]] = (d, 0 <= d <= 30, GRACE.get(p.get("premium_frequency")))
    for p in life:
        if p.get("next_due"):
            d = (date.fromisoformat(p["next_due"]) - TODAY).days
            renew[p["id"]] = (d, 0 <= d <= 30, None)
    per_year = sum((D(str(p["premium"])) * PER_YEAR[p["premium_frequency"]]
                    for p in health + life
                    if p.get("premium") is not None and p.get("premium_frequency") in PER_YEAR),
                   D(0))
    mult = hh.get("life_multiple")
    lifec = {}
    for i, m in enumerate(members):
        mine = [p for p in life if p.get("life_assured") == i]
        if not m.get("annual_income") and not mine:
            continue
        cover = sum((D(str(p["sum_assured"])) for p in mine if p.get("sum_assured")), D(0))
        inc = D(str(m["annual_income"])) if m.get("annual_income") else None
        years = (cover / inc).quantize(D("0.01"), rounding=ROUND_HALF_UP) if inc else None
        short = max(inc * D(str(mult)) - cover, D(0)) if inc and mult else None
        lifec[i] = (cover, years, short)
    return {"rows": rows, "members": exp_members, "floaters": floaters, "gaps": gaps,
            "overlaps": overlaps, "renewals": renew, "per_year": per_year, "life": lifec}


# --------------------------------------------------------- the households

def make_households(rng: random.Random) -> list[dict]:
    lib = [d for d in sorted(p.stem for p in SPECS.glob("*.json"))]
    docs = []
    for stem in lib:
        spec = json.loads((SPECS / f"{stem}.json").read_text(encoding="utf-8"))
        if is_standalone(spec["doc_id"]):
            docs.append(spec["doc_id"])
    out = []
    for n in range(N):
        kind = rng.choice(["single", "couple", "family", "with_parent", "senior"])
        a = rng.randint(24, 58) if kind != "senior" else rng.randint(60, 78)
        members = [{"name": f"P{n}a", "age": a, "sex": rng.choice(["male", "female"]),
                    "relation": "self"}]
        if kind in ("couple", "family", "with_parent"):
            members.append({"name": f"P{n}b", "age": max(18, a + rng.randint(-6, 4)),
                            "sex": "female" if members[0]["sex"] == "male" else "male",
                            "relation": "spouse"})
        if kind == "family":
            for k in range(rng.randint(1, 2)):
                members.append({"name": f"P{n}c{k}", "age": rng.randint(0, 17),
                                "relation": rng.choice(["son", "daughter"])})
        if kind == "with_parent":
            members.append({"name": f"P{n}p", "age": rng.randint(58, 80), "sex": "male",
                            "relation": "father", "dependant": rng.random() < 0.7})
        for m in members[:2]:
            if m["age"] < 60 and rng.random() < 0.7:
                m["annual_income"] = rng.choice([300000, 600000, 900000, 1500000, 2400000])
        hh: dict = {"members": members}
        if rng.random() < 0.6:
            hh["price_level"] = rng.choice([1, 2, 3])
        if rng.random() < 0.6:
            hh["room_rate"] = rng.choice([3000, 5000, 8000])
        if any(m.get("sex") == "female" and 18 <= m["age"] <= 45 for m in members):
            hh["plans_child"] = rng.random() < 0.3
        if rng.random() < 0.5:
            hh["life_multiple"] = rng.choice([5, 8, 10, 12])
        health = []
        for k in range(rng.randint(0, 3)):
            covers = sorted(rng.sample(range(len(members)), rng.randint(1, len(members))))
            p: dict = {"id": f"H{k + 1}", "covers": covers}
            if rng.random() < 0.55:
                t: dict = {"sum_insured": rng.choice([50000, 100000, 200000, 300000, 500000])}
                if rng.random() < 0.6:
                    if rng.random() < 0.5:
                        t["room_limit_per_day"] = rng.choice([2000, 3000, 5000])
                    else:
                        t["room_cap_pct"] = rng.choice([1, 2])
                    t["proportionate"] = rng.random() < 0.5
                if rng.random() < 0.3:
                    t["co_pay_pct"] = rng.choice([10, 20])
                if rng.random() < 0.2:
                    t["deductible"] = rng.choice([10000, 25000])
                p["policy"] = {"typed": t}
                p["personal"] = {}
            else:
                p["policy"] = {"doc_id": rng.choice(docs)}
                p["personal"] = {"sum_insured": rng.choice([200000, 300000, 500000, 1000000]),
                                 "continuous_since": (TODAY - timedelta(
                                     days=rng.randint(20, 2000))).isoformat()}
            if len(covers) > 1:
                p["floater"] = rng.random() < 0.8
            if rng.random() < 0.7:
                p["personal"]["policy_end"] = (TODAY + timedelta(
                    days=rng.randint(-10, 365))).isoformat()
            if rng.random() < 0.7:
                p["premium"] = rng.randint(50, 600) * 100
                if rng.random() < 0.8:
                    p["premium_frequency"] = rng.choice(["annual", "annual", "monthly",
                                                         "quarterly"])
            health.append(p)
        life = []
        for k in range(rng.randint(0, 2)):
            p = {"id": f"L{k + 1}", "life_assured": rng.randrange(len(members)),
                 "plan_type": rng.choice(["term", "endowment", "ulip"])}
            if rng.random() < 0.9:
                p["sum_assured"] = rng.choice([500000, 2500000, 5000000, 10000000])
            if rng.random() < 0.8:
                p["premium"] = rng.randint(50, 900) * 100
                p["premium_frequency"] = rng.choice(["annual", "monthly", "single"])
            if rng.random() < 0.7:
                p["next_due"] = (TODAY + timedelta(days=rng.randint(0, 365))).isoformat()
            life.append(p)
        out.append({"today": TODAY.isoformat(), "household": hh, "health": health,
                    "life": life})
    return out


# ----------------------------------------------------------- comparison

def close(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(D(str(a)) - D(str(b))) <= D("0.01")


def compare(req: dict, body: dict, exp: dict) -> dict:
    bad: list[str] = []
    u = body["underinsurance"]
    got_rows = {(c["member_index"], c["key"]): c for c in u["claims"]}
    if set(got_rows) != set(exp["rows"]):
        bad.append(f"basket claims differ: {sorted(set(got_rows) ^ set(exp['rows']))}")
    claims_ok = 0
    for k, e in exp["rows"].items():
        g = got_rows.get(k)
        ok = g is not None and all(close(g[f], e[f]) for f in ("bill", "you_pay_low",
                                                               "you_pay_high"))
        claims_ok += ok
        if not ok:
            bad.append(f"claim {k}: expected {[str(e[f]) for f in ('bill', 'you_pay_low', 'you_pay_high')]}"
                       f" got {[g[f] for f in ('bill', 'you_pay_low', 'you_pay_high')] if g else None}")
    for m in u["members"]:
        e = exp["members"][m["member_index"]]
        if not (close(m["expected_you_pay_per_year_low"], e["you_pay_low"])
                and close(m["expected_you_pay_per_year_high"], e["you_pay_high"])):
            bad.append(f"expected a year, member {m['member_index']}: {e} got "
                       f"{m['expected_you_pay_per_year_low']}, {m['expected_you_pay_per_year_high']}")
    got_f = {f["policy"]: (f["you_pay_same_year"], f["you_pay_separate_years"])
             for f in u["floaters"]}
    if set(got_f) != set(exp["floaters"]) or not all(
            close(got_f[k][0], exp["floaters"][k][0]) and close(got_f[k][1], exp["floaters"][k][1])
            for k in got_f):
        bad.append(f"floaters: expected {exp['floaters']} got {got_f}")
    got_gaps = set()
    for g in body["gaps"]:
        if g["kind"] in ("no_health_cover", "no_life_cover"):
            got_gaps.add((g["kind"], g["member_index"]))
        elif g["kind"] == "claim_not_paid":
            got_gaps.add((g["kind"], g["member_index"], g["claim"]))
        elif g["kind"] == "waiting_period":
            got_gaps.add((g["kind"], g["member_index"], g["claim"], g["policies"][0]))
        else:
            got_gaps.add((g["kind"],))
    if got_gaps != exp["gaps"]:
        bad.append(f"gaps: missing {exp['gaps'] - got_gaps}, extra {got_gaps - exp['gaps']}")
    got_ov = {(o["member_index"], tuple(o["policies"])) for o in body["overlaps"]
              if o["risk"].startswith("hospitalisation")}
    if got_ov != exp["overlaps"]:
        bad.append(f"overlaps: expected {exp['overlaps']} got {got_ov}")
    got_r = {r["policy"]: (r["days_left"], r["within_window"], r.get("grace_days"))
             for r in body["renewals"] if r["date"]}
    if got_r != exp["renewals"]:
        bad.append(f"renewals: expected {exp['renewals']} got {got_r}")
    if not close(body["premiums"]["per_year_known"], exp["per_year"]):
        bad.append(f"premiums a year: expected {exp['per_year']} got "
                   f"{body['premiums']['per_year_known']}")
    got_l = {m["member_index"]: (m["cover"], m["cover_years_of_income"], m["shortfall"])
             for m in body["life_cover"]["members"]}
    if set(got_l) != set(exp["life"]) or not all(
            close(got_l[k][0], exp["life"][k][0]) and close(got_l[k][1], exp["life"][k][1])
            and close(got_l[k][2], exp["life"][k][2]) for k in got_l):
        bad.append(f"life: expected {exp['life']} got {got_l}")
    return {"exact": not bad, "claims": len(exp["rows"]), "claims_ok": claims_ok,
            "mismatches": bad}


def main() -> None:
    rng = random.Random(SEED)
    rows = []
    for n, req in enumerate(make_households(rng)):
        status, body = dispatch("POST", "/api/portfolio/check", req)
        if status != 200:
            rows.append({"id": n, "exact": False, "claims": 0, "claims_ok": 0,
                         "mismatches": [f"HTTP {status}: {body.get('error')}"]})
            continue
        res = compare(req, body, expected(req))
        res.update(id=n, members=len(req["household"]["members"]),
                   health=len(req["health"]), life=len(req["life"]),
                   typed=sum("typed" in p["policy"] for p in req["health"]),
                   library=sum("doc_id" in p["policy"] for p in req["health"]),
                   ranges=sum(not c["exact"] for c in body["underinsurance"]["claims"]),
                   gaps=len(body["gaps"]), floaters=len(body["underinsurance"]["floaters"]))
        rows.append(res)

    def rate(k: int, n: int) -> dict:
        iv = wilson(k, n)
        return {"k": k, "n": n, "rate": round(k / n, 4) if n else None,
                "wilson95": [round(iv.lo, 4), round(iv.hi, 4)]}

    claims = sum(r["claims"] for r in rows)
    summary = {
        "households_exact_match": rate(sum(r["exact"] for r in rows), len(rows)),
        "basket_claims_exact_match": rate(sum(r["claims_ok"] for r in rows), claims),
        "households_with_a_library_policy": sum(r.get("library", 0) > 0 for r in rows),
        "households_with_a_typed_policy": sum(r.get("typed", 0) > 0 for r in rows),
        "claims_shown_as_a_range": sum(r.get("ranges", 0) for r in rows),
        "floaters_drawn_down": sum(r.get("floaters", 0) for r in rows),
        "gaps_listed": sum(r.get("gaps", 0) for r in rows),
        "checked_by": "code (an independent calculator in this script), not by hand",
        "note": ("Synthetic households, typed-in policies and bills; real parsed wordings for "
                 "the library policies. Expected values come from a second calculator in this "
                 "script; library policies are settled by the engine on claims this script "
                 "builds."),
    }
    write_json(OUT, {"summary": summary, "households": rows}, script=__file__, seed=SEED,
               inputs=[CGHS, SPECS])
    print(json.dumps(summary, indent=2))
    for r in rows:
        if not r["exact"]:
            print(f"\nMISMATCH household {r['id']}")
            for m in r["mismatches"][:8]:
                print("  ", m)
    print(f"\n-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
