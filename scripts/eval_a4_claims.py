"""A4 evaluation: 200 synthetic claims, bill to "amount you may be owed".

    python scripts/eval_a4_claims.py                 # text reading only (seconds)
    python scripts/eval_a4_claims.py --images        # plus clean / scan / poor images (OCR)
    BIMA_MODE=online python scripts/eval_a4_claims.py --images --reader vision
                                                     # images read by the default reader,
                                                     # Flash-Lite (paid, cap B7_readers)

**Everything here is synthetic**: the bills (``bima.synth.bills``, Track B's
generator), the people, and the insurers' settlement letters. The policies are
the real parsed wordings. No number below says anything about a real bill or a
real insurer's letter.

Each case:

1. A bill from the generator (seed 20261112, used by no other experiment).
2. A policy from the parsed library (three strata, as in A2) with personal
   values the "user" gives.
3. The **true settlement**, from ``settle()`` below: a second calculator that
   reads the raw policy JSON and the generator's own lines. It imports nothing
   from ``bima.engine``, ``bima.personal`` or ``bima.claims``.
4. A synthetic **settlement letter** built from the true deductions, worded
   from a phrase bank, into which known faults are injected:

   ``wrongful``      a deduction the policy does not support (five kinds);
   ``unverifiable``  a "reasonable and customary" or "documents" cut, which no
                     reading of the policy can confirm or refute.

5. The product path: read the bill (as text, or as an image at one of R7's
   three scan qualities), then ``/api/claim/audit`` with the letter.

**What is and is not simulated.** The product makes the user confirm the lines
before anything is computed. Here nobody confirms: the lines go through *as
read*, so the image results are the product with its main safeguard removed.
The room rate and days are supplied, as the confirmation screen asks for them
when the bill does not print them per line (the generator's bills do not).

**Dev and test.** Cases 1 to 60 are a development set: the product's keyword
lists may be tuned on them. Cases 61 to 200 are the test set, reported once.
"""
from __future__ import annotations

import argparse
import base64
import importlib.util
import io
import json
import os
import random
import re
import sys
import time
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.router import dispatch  # noqa: E402
from bima.eval.f1 import f1_report  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

SEED = 20261112
N_CASES, N_DEV = 200, 60
SPECS = ROOT / "data" / "policy_specs" / "wordings"
OUT = ROOT / "results" / "a4_claims_eval.json"
#: The order of the last three stages in ``settle()``: ``"wording"`` (deductible,
#: then co-pay, then the sum-insured cap; the engine's default since the owner's
#: decision of 28 Nov 2026) or ``"cap_first"`` (the order before it). This is the
#: reference calculator's own setting, written here and not read from the
#: engine; ``scripts/eval_a4_claims_order.py`` sets it and the product's order
#: together to re-score in either order.
ORDER = "wording"
ORDERS = ("wording", "cap_first")
PARTIAL = ROOT / "results" / "a4_claims_rows.partial.jsonl"
D = Decimal
DEFAULT_EXEMPT = {"pharmacy", "consumables", "implant", "ambulance"}
MATERNITY = ("maternity", "delivery", "caesarean", "cesarean", "childbirth")
#: The owner's rule of 28 Nov 2026 ("Match the waiting-period disease list (and
#: sub-limits) medically, using a fixed, cited synonym table, no LLM"), read as
#: data: the published table is the rule's specification, as a wording is a
#: policy's. The matching below is this script's own (``listed_covers``); it
#: calls nothing in the engine.
SYNONYM_TABLE = json.loads((ROOT / "data" / "reference" / "disease_synonyms_table.json")
                           .read_text(encoding="utf-8"))

#: How insurers word each kind of deduction. Written before any run and not
#: edited after the test set was first scored.
PHRASES = {
    "non_payable": ["Non-medical expenses", "Non payable items as per policy",
                    "NME deduction", "Consumables not payable",
                    "Items not payable as per Annexure I"],
    "room": ["Room rent excess over eligibility", "Excess room charges",
             "Room rent difference as per eligible category",
             "Room category eligibility exceeded"],
    "proportionate": ["Proportionate deduction", "Proportionate deduction on associated expenses",
                      "Pro-rata deduction due to higher room category",
                      "Associated medical expenses deducted proportionately"],
    "sub_limit": ["Sub-limit applied", "Capping as per disease-wise sublimit"],
    "sum_insured": ["Sum insured exhausted", "Restricted to balance sum insured"],
    "deductible": ["Deductible as per policy", "Compulsory deductible", "Policy excess"],
    "co_pay": ["Co-payment", "Co-pay as per policy", "Copay deduction", "Co pay"],
    "customary": ["Reasonable and customary deduction", "Charges in excess of agreed tariff",
                  "Deduction as per PPN package rate"],
    "documents": ["Bills not submitted in original", "Prescription not enclosed"],
    "np_medical": ["non medical expenses", "not payable", "non payable item"],
}


#: Items the generator bills as payable consumables although the IRDAI list
#: names them. "Oxygen mask" is line 63 of data/reference/irdai_non_payable_items.csv
#: (List I, not payable). Found on the development set: the product deducted
#: it, the generator's flag said payable, and the list sides with the product.
#: The truth is corrected here by name; the generator is Track B's to fix.
GENERATOR_UNFLAGGED = {"Oxygen mask adult"}


def r2(x: Decimal) -> Decimal:
    return x.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def inr(x: Decimal, paise: bool = True) -> str:
    whole = str(int(x))
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts) + "," + tail
    return f"{whole}.{int((x - int(x)) * 100):02d}" if paise else whole


# ------------------------------------------------- the independent calculator


def months_between(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + (end.month - start.month) - (
        1 if end.day < start.day else 0)


def _limit(lim, si, total=None):
    if not lim or lim["basis"] == "no_limit":
        return None
    if lim["basis"] == "absolute":
        return D(lim["amount"])
    if lim["basis"] == "pct_sum_insured" and lim.get("percent") is not None:
        return (si * D(lim["percent"]) / 100).quantize(D("0.01"))
    if lim["basis"] == "pct_claim" and lim.get("percent") is not None and total:
        return (total * D(lim["percent"]) / 100).quantize(D("0.01"))
    return None


def listed_covers(word: str, diagnosis: str) -> bool:
    """Does a listed condition (a waiting-period word or a sub-limit name) cover
    the diagnosis? The literal word as a substring, as before 28 Nov 2026; or a
    term of one of the word's cited groups, on word boundaries, either case,
    space or hyphen between words, an optional plural."""
    diag, w = (diagnosis or "").lower(), (word or "").lower()
    if not w:
        return False
    if w in diag:
        return True
    for gid in SYNONYM_TABLE["word_groups"].get(w.strip(), []):
        for term in SYNONYM_TABLE["groups"][gid]["terms"]:
            words = re.split(r"[\s\-]+", term["term"].lower().strip())
            pattern = (r"(?<![a-z0-9])" + r"[\s\-]+".join(re.escape(x) for x in words if x)
                       + r"(?:es|s)?(?![a-z0-9])")
            if re.search(pattern, diag):
                return True
    return False


def settle(sj: dict, t: dict, order: str | None = None) -> dict:
    """The true settlement: ``{"pays", "repudiated", "steps": [(category, amount)]}``.

    ``t`` holds the generator's own lines as ``(description, head, amount,
    non_payable)`` and the user's true values. ``order`` (default ``ORDER``)
    is ``"wording"`` or ``"cap_first"``.
    """
    diag = t["diagnosis"].lower()
    months = months_between(t["inception"], t["admission"])
    for wp in sj["waiting_periods"]["value"] or []:
        if months >= wp["months"]:
            continue
        if wp["kind"] == "initial" and not t["accident"]:
            return {"pays": D(0), "repudiated": "initial waiting period", "steps": []}
        if wp["kind"] == "ped" and t["ped"]:
            return {"pays": D(0), "repudiated": "pre-existing waiting period", "steps": []}
        if wp["kind"] == "specific_disease" and not t["accident"] and any(
                listed_covers(c, diag) for c in wp.get("applies_to") or []):
            return {"pays": D(0), "repudiated": "specified disease", "steps": []}
        if wp["kind"] == "maternity" and any(k in diag for k in MATERNITY[:5]):
            return {"pays": D(0), "repudiated": "maternity waiting period", "steps": []}
    codes = {e.get("code") for e in sj["exclusions"]["value"] or []}
    has_maternity_wait = any(w["kind"] == "maternity"
                             for w in sj["waiting_periods"]["value"] or [])
    if ("Excl18" in codes and not has_maternity_wait
            and any(k in diag for k in MATERNITY) and "ectopic" not in diag):
        return {"pays": D(0), "repudiated": "maternity exclusion", "steps": []}

    si, rate, days = t["si"], t["room_rate"], t["room_days"]
    total = sum((a for _, _, a, _ in t["lines"]), D(0))
    steps: list[tuple[str, Decimal]] = []
    non_payable = sum((a for _, _, a, np_ in t["lines"] if np_), D(0))
    if non_payable:
        total -= non_payable
        steps.append(("non_payable", non_payable))

    rr = sj["room_rent"]
    cap = _limit(rr["normal_room"]["value"], si)
    ratio = None
    if cap is not None and rate > cap:
        excess = r2((rate - cap) * days)
        total = r2(total - excess)
        steps.append(("room", excess))
        ratio = (cap / rate).quantize(D("0.000001"))
    if ratio is not None and rr["proportionate_deduction_applies"]["value"]:
        exempt = rr["proportionate_deduction_excluded_heads"]["value"]
        exempt = set(exempt) if exempt is not None else DEFAULT_EXEMPT
        base = sum((a for _, h, a, np_ in t["lines"]
                    if not np_ and h not in exempt and h not in ("room", "icu")), D(0))
        cut = r2(base * (1 - ratio))
        if cut:
            total = r2(total - cut)
            steps.append(("proportionate", cut))

    for sub in sj["sub_limits"]["value"] or []:
        if listed_covers(sub["name"], diag):
            lim = _limit(sub["limit"], si, total)
            if lim is not None and total > lim:
                steps.append(("sub_limit", r2(total - lim)))
                total = r2(lim)

    available = max(r2(si - t["paid"]), D(0))
    order = order or ORDER
    if order not in ORDERS:
        raise ValueError(f"unknown order {order!r}")

    def si_cap(total: Decimal) -> Decimal:
        if total > available:
            steps.append(("sum_insured", r2(total - available)))
            return available
        return total

    if order == "cap_first":
        total = si_cap(total)

    ded = t["deductible"]
    if ded is None:
        ded = D(sj["deductible"]["value"]["amount"]) if sj["deductible"]["value"] else D(0)
    if ded > 0 and total > 0:
        cut = min(ded, total)
        total = r2(total - cut)
        steps.append(("deductible", cut))

    pct = D(0)
    if t["copay"] > 0:
        pct = t["copay"]
    elif sj["co_pay"]["value"]:
        cp = sj["co_pay"]["value"]
        when = cp["applies_when"]
        if when in ("always", "voluntary"):
            pct = D(cp["percent"])
        elif when.startswith("age_above") and cp.get("age_threshold") is not None:
            pct = D(cp["percent"]) if t["age"] > cp["age_threshold"] else D(0)
    if pct > 0 and total > 0:
        cut = r2(total * pct / 100)
        total = r2(total - cut)
        steps.append(("co_pay", cut))
    if order == "wording":
        # Deductible and co-pay on the admissible amount, then the balance sum
        # insured caps what is left (the wordings' assessment order).
        total = si_cap(total)
    return {"pays": max(total, D(0)), "repudiated": None, "steps": steps, "copay_pct": pct}


# --------------------------------------------------- the insurer's letter


def make_letter(rng: random.Random, t: dict, truth: dict) -> tuple[str, list[dict], Decimal]:
    """A settlement letter with injected faults. Returns (text, items, paid).

    Each item: ``{description, amount, label, wrongful_amount, kind}`` where
    ``label`` is correct / wrongful / unverifiable.
    """
    claimed = sum((a for _, _, a, _ in t["lines"]), D(0))
    items: list[dict] = []
    np_lines = [(d, a) for d, _, a, np_ in t["lines"] if np_]
    by_cat = dict(truth["steps"])

    # non-payables: itemised for about half the cases, a lump for the rest
    if np_lines:
        if rng.random() < 0.5:
            for d, a in np_lines:
                items.append({"description": f"{d} ({rng.choice(PHRASES['np_medical'])})",
                              "amount": a, "label": "correct", "wrongful_amount": D(0),
                              "kind": "non_payable_item"})
        else:
            items.append({"description": rng.choice(PHRASES["non_payable"]),
                          "amount": by_cat["non_payable"], "label": "correct",
                          "wrongful_amount": D(0), "kind": "non_payable_lump"})
    for cat in ("room", "proportionate", "sub_limit", "sum_insured", "deductible"):
        if cat in by_cat:
            items.append({"description": rng.choice(PHRASES[cat]), "amount": by_cat[cat],
                          "label": "correct", "wrongful_amount": D(0), "kind": cat})

    faults = []
    roll = rng.random()
    n_faults = 0 if roll < 0.35 else (1 if roll < 0.8 else 2)
    medical = [(d, h, a) for d, h, a, np_ in t["lines"]
               if not np_ and h in ("doctor", "ot", "investigation") and a >= 1000]
    scalable = sum((a for _, h, a, np_ in t["lines"]
                    if not np_ and h in ("doctor", "ot", "nursing")), D(0))
    kinds = ["prop", "copay", "room", "np_medical", "deductible"]
    rng.shuffle(kinds)
    for kind in kinds:
        if len(faults) >= n_faults:
            break
        if kind == "prop":
            existing = next((i for i in items if i["kind"] == "proportionate"), None)
            if existing is not None:
                extra = r2(sum((a for _, h, a, np_ in t["lines"]
                                if not np_ and h in ("pharmacy", "investigation")), D(0))
                           * D("0.3"))
                if extra > 0:
                    existing["amount"] += extra
                    existing["label"], existing["wrongful_amount"] = "wrongful", extra
                    existing["kind"] = "W_prop_exempt_heads"
                    faults.append(kind)
            elif scalable > 0 and "sum_insured" not in by_cat:
                amount = r2(scalable * D(rng.choice(["0.15", "0.25"])))
                items.append({"description": rng.choice(PHRASES["proportionate"]),
                              "amount": amount, "label": "wrongful",
                              "wrongful_amount": amount, "kind": "W_prop_no_basis"})
                faults.append(kind)
        elif kind == "room":
            existing = next((i for i in items if i["kind"] == "room"), None)
            if existing is not None:
                extra = r2(existing["amount"] * D("0.5"))
                existing["amount"] += extra
                existing["label"], existing["wrongful_amount"] = "wrongful", extra
                existing["kind"] = "W_room_overstated"
            else:
                amount = r2(t["room_rate"] * t["room_days"] * D("0.3"))
                items.append({"description": rng.choice(PHRASES["room"]), "amount": amount,
                              "label": "wrongful", "wrongful_amount": amount,
                              "kind": "W_room_no_basis"})
            faults.append(kind)
        elif kind == "np_medical" and medical:
            d, _, a = rng.choice(medical)
            amount = a if rng.random() < 0.5 else r2(a * D("0.5"))
            items.append({"description": f"{d} - {rng.choice(PHRASES['np_medical'])}",
                          "amount": amount, "label": "wrongful", "wrongful_amount": amount,
                          "kind": "W_np_medical_line"})
            faults.append(kind)
        elif kind == "deductible" and "deductible" not in by_cat and "sum_insured" not in by_cat:
            items.append({"description": rng.choice(PHRASES["deductible"]),
                          "amount": D("10000"), "label": "wrongful",
                          "wrongful_amount": D("10000"), "kind": "W_deductible_no_basis"})
            faults.append(kind)
        elif kind == "copay":
            faults.append("copay")          # applied below, on the insurer's own base

    if rng.random() < 0.25:
        cat = rng.choice(["customary", "documents"])
        amount = r2(claimed * D(rng.choice(["0.03", "0.05"])))
        items.append({"description": rng.choice(PHRASES[cat]), "amount": amount,
                      "label": "unverifiable", "wrongful_amount": D(0), "kind": f"U_{cat}"})

    # The insurer's co-pay is taken on the insurer's own balance.
    balance = claimed - sum((i["amount"] for i in items), D(0))
    if balance < 0:                       # an over-injected case: drop the faults
        items = [i for i in items if i["label"] == "correct"]
        balance = claimed - sum((i["amount"] for i in items), D(0))
        faults = []
    true_pct = truth.get("copay_pct", D(0))
    pct = true_pct
    wrong_copay = "copay" in faults
    if wrong_copay:
        pct = true_pct + D(10)
    if pct > 0 and balance > 0:
        amount = r2(balance * pct / 100)
        fair = r2(balance * true_pct / 100)
        phrase = rng.choice(PHRASES["co_pay"])
        items.append({"description": f"{phrase} {int(pct)}%", "amount": amount,
                      "label": "wrongful" if wrong_copay else "correct",
                      "wrongful_amount": amount - fair if wrong_copay else D(0),
                      "kind": "W_copay_rate" if wrong_copay else "co_pay"})
        balance -= amount
    paid = max(r2(balance), D(0))

    rows = [f"{i + 1}. {it['description']}".ljust(64) + inr(it["amount"])
            for i, it in enumerate(items)]
    text = ("CLAIM SETTLEMENT ADVICE (synthetic)\nClaim No: " + t["claim_id"] + "\n"
            + "Amount claimed".ljust(64) + inr(claimed) + "\nDeductions\n"
            + "\n".join(rows) + "\n"
            + "Total deductions".ljust(64) + inr(sum((i["amount"] for i in items), D(0)))
            + "\n" + "Net amount paid".ljust(64) + inr(paid) + "\n")
    return text, items, paid


# ------------------------------------------------------------ the bill


def bill_text(bill) -> str:
    rows = [bill.hospital.upper(), "FINAL BILL (synthetic)",
            f"Admission: {bill.claim.admission_date}   Discharge: {bill.claim.discharge_date}", ""]
    # Two spaces at least between a description and its amount, however long
    # the description. The first version padded to a fixed width and glued
    # the longest IRDAI item names to their amounts ("bed charge1,720.00"),
    # which is a fault of this rendering, not of the reader.
    rows += [f"{i:>2}  {ln.description}  ".ljust(72) + inr(ln.amount)
             for i, ln in enumerate(bill.claim.lines, 1)]
    rows += ["", "GROSS TOTAL".ljust(70) + inr(bill.gross)]
    return "\n".join(rows)


def _r7():
    spec = importlib.util.spec_from_file_location(
        "r7", ROOT / "scripts" / "r7_synthetic_bill_reading.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def score_lines(true_lines, read_lines) -> dict:
    """Recall as R7 defined it (exact amount, description similarity 0.8), and
    head accuracy over the payable lines that were found."""
    used: set[int] = set()
    found = head_ok = payable_found = 0
    for desc, head, amount, np_ in true_lines:
        best, best_sim = None, 0.0
        for j, r in enumerate(read_lines):
            if j in used or abs(D(str(r["amount"])) - amount) > D("0.005"):
                continue
            sim = SequenceMatcher(None, desc.lower(), r["description"].lower()).ratio()
            if sim > best_sim:
                best, best_sim = j, sim
        if best is not None and best_sim >= 0.8:
            used.add(best)
            found += 1
            if not np_:
                payable_found += 1
                head_ok += read_lines[best]["head"] == head
    return {"true": len(true_lines), "found": found, "read": len(read_lines),
            "spurious": len(read_lines) - len(used),
            "payable_found": payable_found, "head_ok": head_ok}


# ---------------------------------------------------------------- one case


def make_cases(rng: random.Random) -> list[dict]:
    specs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(SPECS.glob("*.json"))]
    with_room = [s for s in specs if s["room_rent"]["normal_room"]["value"]]
    without = [s for s in specs if not s["room_rent"]["normal_room"]["value"]]
    proportionate = [s for s in with_room
                     if s["room_rent"]["proportionate_deduction_applies"]["value"]]
    cases = []
    for i, bill in enumerate(generate_corpus(N_CASES, seed=SEED, version=1)):
        sj = rng.choice((without, with_room, proportionate)[i % 3])
        c = bill.claim
        lines = [(ln.description, ln.head.value, ln.amount,
                  ln.is_non_payable or ln.description in GENERATOR_UNFLAGGED)
                 for ln in c.lines]
        si = bill.sum_insured
        t = {
            "claim_id": c.claim_id, "diagnosis": c.diagnosis, "lines": lines,
            "si": si, "room_rate": D(bill.room_rate), "room_days": bill.days,
            "inception": c.policy_inception, "admission": c.admission_date,
            "discharge": c.discharge_date, "ped": bool(c.is_pre_existing),
            "accident": bool(c.is_accident), "age": c.insured_age,
            "paid": si * rng.choice([0, 0, 0, 50]) / 100,
            "deductible": D(rng.choice([0, 0, 0, 10000])),
            "copay": D(rng.choice([0, 0, 10])),
        }
        truth = settle(sj, t)
        letter_rng = random.Random(SEED * 1000 + i)
        letter, items, paid = (None, [], None)
        if not truth["repudiated"]:
            letter, items, paid = make_letter(letter_rng, t, truth)
        cases.append({"id": f"C{i + 1:03d}", "split": "dev" if i < N_DEV else "test",
                      "bill": bill, "sj": sj, "t": t, "truth": truth,
                      "letter": letter, "items": items, "paid": paid})
    return cases


def run_case(case: dict, reading: str, r7=None) -> dict:
    bill, t, truth, sj = case["bill"], case["t"], case["truth"], case["sj"]
    if reading == "text":
        payload = {"text": bill_text(bill)}
    else:
        rng = random.Random(SEED + int(case["id"][1:]))
        layout = r7.LAYOUTS[int(case["id"][1:]) % 3]
        font = list(r7.FONTS)[int(case["id"][1:]) % 4]
        img = r7.degrade(r7.render(bill, layout, font), r7.LEVELS[reading], rng)
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="PNG")
        payload = {"file_base64": base64.b64encode(buf.getvalue()).decode()}
    status, read = dispatch("POST", "/api/claim/bill", payload)
    row = {"id": case["id"], "split": case["split"], "reading": reading,
           "uin": sj["uin"], "read_status": status, "true_pays": float(truth["pays"]),
           "true_repudiated": truth["repudiated"],
           "reader": (read.get("reading") or {}).get("reader") if status == 200 else None,
           "fallback_reason": (read.get("reading") or {}).get("fallback_reason")
           if status == 200 else None,
           "read_cost_usd": (read.get("reading") or {}).get("cost_usd") if status == 200 else None}
    if status != 200:
        row.update(error=read.get("error"), reconciled=False, lines=score_lines(t["lines"], []),
                   pays_exact=False, items=[], owed_error=None)
        return row
    row["reconciled"] = read["reconciliation"]["status"] == "ok"
    row["lines"] = score_lines(t["lines"], read["lines"])

    request = {
        "policy": {"doc_id": sj["doc_id"]},
        "personal": {"sum_insured": float(t["si"]), "cumulative_bonus": 0,
                     "deductible": float(t["deductible"]), "co_pay_pct": float(t["copay"]),
                     "claims_paid_this_year": float(t["paid"]),
                     "continuous_since": t["inception"].isoformat(),
                     "declared_conditions": ["a declared condition"] if t["ped"] else []},
        "bill": {"lines": read["lines"], "confirmed": True,       # nobody confirms here
                 "admission_date": t["admission"].isoformat(),
                 "discharge_date": t["discharge"].isoformat(),
                 "diagnosis": t["diagnosis"], "room_rate_per_day": float(t["room_rate"]),
                 "room_days": t["room_days"], "member_age": t["age"],
                 "for_declared_condition": t["ped"], "is_accident": t["accident"]},
    }
    parsed_ok = True
    if case["letter"]:
        _, s = dispatch("POST", "/api/claim/settlement", {"text": case["letter"]})
        parsed_ok = (len(s.get("deductions", [])) == len(case["items"])
                     and s.get("paid") == float(case["paid"]))
        s["confirmed"] = True
        request["settlement"] = s
    status, body = dispatch("POST", "/api/claim/audit", request)
    row["audit_status"] = status
    if status != 200:
        row.update(error=body.get("error"), pays_exact=False, items=[], owed_error=None)
        return row
    row["got_pays"] = body["policy_should_pay"]
    row["pays_exact"] = abs(D(str(body["policy_should_pay"])) - truth["pays"]) <= D("0.01")
    row["letter_parsed"] = parsed_ok
    row["items"] = []
    row["owed_error"] = None
    comparison = body.get("comparison")
    if case["letter"] and comparison:
        by_index = {g["letter_index"]: g for g in comparison["items"]}
        for n, it in enumerate(case["items"]):
            g = by_index.get(n)
            row["items"].append({
                "kind": it["kind"], "label": it["label"],
                "amount": float(it["amount"]),
                "wrongful_amount": float(it["wrongful_amount"]),
                "verdict": g["verdict"] if g else "missing",
                "unsupported_amount": g["unsupported_amount"] if g else None,
                "category": g["category"] if g else None})
        true_owed = max(truth["pays"] - case["paid"], D(0))
        row["true_owed"] = float(true_owed)
        row["got_owed"] = comparison["amount_you_may_be_owed"]
        row["owed_error"] = float(abs(D(str(comparison["amount_you_may_be_owed"])) - true_owed))
    return row


# ------------------------------------------------------------------ summary


def rate(k: int, n: int) -> dict:
    if not n:
        return {"k": 0, "n": 0, "rate": None, "wilson95": None}
    iv = wilson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 4), "wilson95": [round(iv.lo, 4), round(iv.hi, 4)]}


def wrongful_f1(rows: list[dict], by: str = "category") -> dict:
    """F1 of wrongful-deduction detection from counts (owner's rule, 27 Nov 2026).

    One record per letter item: TP = a wrongful deduction called "not supported",
    FP = any other item called "not supported", FN = a wrongful deduction called
    anything else. Classes are the item's ``by`` field: ``category`` (the
    deduction category the audit filed it under) or ``kind`` (the injected
    fault). The unit resampled is the letter (one per case with a letter).
    """
    recs = []
    for r in rows:
        for i in r["items"]:
            flagged, wrong = i["verdict"] == "not_supported", i["label"] == "wrongful"
            recs.append((r["id"], i.get(by) or "none", int(flagged and wrong),
                         int(flagged and not wrong), int(wrong and not flagged)))
    return f1_report(recs, seed=SEED, unit_name="letter")


def summarise(rows: list[dict]) -> dict:
    items = [i for r in rows for i in r["items"]]
    wrongful = [i for i in items if i["label"] == "wrongful"]
    flagged = [i for i in items if i["verdict"] == "not_supported"]
    unverifiable = [i for i in items if i["label"] == "unverifiable"]
    correct = [i for i in items if i["label"] == "correct"]
    errors = [r["owed_error"] for r in rows if r["owed_error"] is not None]
    by_kind = {}
    for kind in sorted({i["kind"] for i in wrongful}):
        ks = [i for i in wrongful if i["kind"] == kind]
        by_kind[kind] = rate(sum(i["verdict"] == "not_supported" for i in ks), len(ks))
    lines_true = sum(r["lines"]["true"] for r in rows)
    payable_found = sum(r["lines"]["payable_found"] for r in rows)
    return {
        "cases": len(rows),
        "bills_read": rate(sum(r["read_status"] == 200 for r in rows), len(rows)),
        "line_recall": rate(sum(r["lines"]["found"] for r in rows), lines_true),
        "head_accuracy_on_found_payable_lines": rate(
            sum(r["lines"]["head_ok"] for r in rows), payable_found),
        "spurious_lines": sum(r["lines"]["spurious"] for r in rows),
        "reconciliation_pass": rate(sum(bool(r["reconciled"]) for r in rows), len(rows)),
        "policy_should_pay_exact": rate(sum(bool(r["pays_exact"]) for r in rows), len(rows)),
        "wrongful_detection_recall": rate(
            sum(i["verdict"] == "not_supported" for i in wrongful), len(wrongful)),
        "wrongful_detection_precision": rate(
            sum(i["label"] == "wrongful" for i in flagged), len(flagged)),
        "wrongful_recall_by_kind": by_kind,
        "wrongful_detection_f1": {"by_category": wrongful_f1(rows, "category"),
                                  "by_kind": wrongful_f1(rows, "kind")},
        "wrongful_called_unclear": sum(i["verdict"] == "unclear" for i in wrongful),
        "wrongful_called_consistent": sum(i["verdict"] == "consistent" for i in wrongful),
        "correct_deductions_called_not_supported": rate(
            sum(i["verdict"] == "not_supported" for i in correct), len(correct)),
        "unverifiable_called_unclear": rate(
            sum(i["verdict"] == "unclear" for i in unverifiable), len(unverifiable)),
        "amount_owed": {
            "n": len(errors),
            "exact": rate(sum(e <= 0.01 for e in errors), len(errors)),
            "within_100_rupees": rate(sum(e <= 100 for e in errors), len(errors)),
            "median_abs_error": round(median(errors), 2) if errors else None,
            "max_abs_error": round(max(errors), 2) if errors else None},
        "repudiated_by_truth": sum(bool(r["true_repudiated"]) for r in rows),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", action="store_true",
                    help="also read each bill as an image at clean / scan / poor quality")
    ap.add_argument("--limit", type=int, default=N_CASES)
    ap.add_argument("--minutes", type=float, default=0,
                    help="stop starting new image cases after this long; re-run to continue")
    ap.add_argument("--image-cases", type=int, default=20,
                    help="image readings use the first N test cases (OCR is slow)")
    ap.add_argument("--fresh", action="store_true",
                    help="discard checkpointed image rows first")
    ap.add_argument("--reader", choices=("ocr", "vision"), default="ocr",
                    help="image reader: ocr (OCR + rules, free; the October default) or "
                         "vision (Flash-Lite, the A4 default since 27 Nov; paid, charged "
                         "to B7_readers, replies cached in data/cache/a4_bill_vision)")
    args = ap.parse_args()
    global OUT, PARTIAL
    if args.reader == "vision":
        from bima.bills import vision
        os.environ["BIMA_BILL_READER_TASK"] = "B7_readers"
        os.environ.setdefault("BIMA_BILL_VISION_CACHE", str(ROOT / "data" / "cache" / "a4_bill_vision"))
        os.environ["BIMA_LEDGER_PURPOSE"] = "A4 image re-measure with the default reader (vision_flashlite)"
        ok, why = vision.status()
        if not ok:
            raise SystemExit(f"--reader vision needs the image reader: {why}")
        OUT = ROOT / "results" / "a4_claims_eval_vision.json"
        PARTIAL = ROOT / "results" / "a4_claims_rows_vision.partial.jsonl"
    else:
        os.environ["BIMA_BILL_READER"] = "ocr"

    cases = make_cases(random.Random(SEED))[: args.limit]
    readings = ["text"]
    r7 = None
    ocr_note = "images not requested"
    if args.images and args.reader == "vision":
        r7 = _r7()
        readings += ["clean", "scan", "poor"]
        ocr_note = (f"images read by {args.reader} (bima.bills.vision); OCR + rules only "
                    f"where it fell back (row 'reader')")
    elif args.images:
        from bima.bills.reader import _ocr_engine
        engine, reason = _ocr_engine()
        if engine is None:
            ocr_note = f"image readings skipped: {reason}"
        else:
            r7 = _r7()
            readings += ["clean", "scan", "poor"]
            ocr_note = ("RapidOCR via BIMA_OCR_VENDOR="
                        + os.environ.get("BIMA_OCR_VENDOR", "(installed)"))

    out = {"design": {"seed": SEED, "cases": len(cases), "dev": N_DEV, "image_reader": args.reader,
                      "test": len(cases) - N_DEV, "readings": readings, "ocr": ocr_note,
                      "confirmation_step": "not simulated: lines used as read",
                      "stage_order": ORDER,
                      "synthetic": "bills, people and settlement letters are synthetic"},
           "summary": {}, "rows": []}
    # OCR on 600 images takes longer than one uninterrupted run can be relied
    # on to last, so image rows are checkpointed as they finish and a re-run
    # picks up where the last one stopped. The checkpoint is keyed by the
    # commit of this script's inputs only loosely: delete it after any change
    # to the reader (``--fresh`` does that).
    if args.fresh and PARTIAL.exists():
        PARTIAL.unlink()
    done: dict[tuple[str, str], dict] = {}
    if PARTIAL.exists():
        for raw in PARTIAL.read_text(encoding="utf-8").splitlines():
            row = json.loads(raw)
            done[(row["id"], row["reading"])] = row
    deadline = time.monotonic() + args.minutes * 60 if args.minutes else None
    incomplete = False
    # OCR took about 37 seconds an image on the build machine, so 600 images
    # was some six hours. Image readings therefore use the first N test cases
    # (default 20, at each of three qualities: 60 images, R7's own size).
    image_cases = [c for c in cases if c["split"] == "test"][: args.image_cases]
    if args.images and image_cases:
        out["design"]["image_cases"] = (
            f"first {len(image_cases)} test cases ({image_cases[0]['id']} to "
            f"{image_cases[-1]['id']}) at each quality")
    for reading in readings:
        rows = []
        for c in (cases if reading == "text" else image_cases):
            key = (c["id"], reading)
            if reading == "text" or key not in done:
                if reading != "text" and deadline and time.monotonic() > deadline:
                    incomplete = True
                    break
                row = run_case(c, reading, r7)
                if reading != "text":
                    with PARTIAL.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(row) + "\n")
                    done[key] = row
            rows.append(done[key] if reading != "text" else row)
        if incomplete:
            wanted = {c["id"] for c in image_cases}
            n = sum(1 for k in done if k[0] in wanted)
            print(f"\nstopped at the time limit: {n} of {3 * len(image_cases)} image "
                  f"rows done; run again to continue")
            return
        out["rows"] += rows
        out["summary"][reading] = {
            split: summarise([r for r in rows if r["split"] == split])
            for split in ("dev", "test")}
        s = out["summary"][reading]["test"]
        print(f"\n[{reading}] test n={s['cases']}: recall {s['line_recall']['rate']}, "
              f"heads {s['head_accuracy_on_found_payable_lines']['rate']}, "
              f"reconciled {s['reconciliation_pass']['rate']}, "
              f"pays exact {s['policy_should_pay_exact']['rate']}, "
              f"wrongful recall {s['wrongful_detection_recall']['rate']} "
              f"precision {s['wrongful_detection_precision']['rate']}, "
              f"owed exact {s['amount_owed']['exact']['rate']}")
    write_json(OUT, out, script=__file__, seed=SEED, inputs=[SPECS])
    print(f"\n-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
