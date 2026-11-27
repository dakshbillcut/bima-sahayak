"""A6 evaluation: the upload reader's fields on 60 synthetic schedules, P/R/F1.

    python scripts/eval_a6_reader.py

30 health schedules and 30 life schedules (seeded), each rendered in one of
three layouts with different label wordings, and each field present or left
out at random. The reader (``bima.portfolio.documents``) reads them; a field
counts as a true positive when the value it returns without conflict equals
the value the schedule was rendered from; a value read wrongly is a false
positive and a false negative; a field read when the schedule does not print
it is a false positive; a printed field not read is a false negative.

P/R/F1 from counts (TP, FP, FN), per field and pooled (micro), macro over
fields with at least 5 positives, with a 1,000-resample percentile bootstrap
over schedules (``bima.advisor.evalkit.by_class``, lead prompt section 5).

**Limits, stated plainly:** the schedules are synthetic and the layouts were
written by the same person as the reader's patterns, so this measures that the
patterns do what they were written to do on these layouts. It says nothing
about real insurers' schedules, which the project does not hold (A2's report).
"""
from __future__ import annotations

import json
import random
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.advisor.evalkit import by_class  # noqa: E402
from bima.portfolio import documents as docs  # noqa: E402
from bima.runprov import write_json  # noqa: E402

SEED = 20261128
N_EACH = 30
OUT = ROOT / "results" / "a6_reader_eval.json"

FREQ_WORDS = {"annual": ["Annual", "Yearly"], "half_yearly": ["Half-Yearly", "Half Yearly"],
              "quarterly": ["Quarterly"], "monthly": ["Monthly"]}
#: A fourth wording per kind, written after the patterns and not used to
#: change them: labels a real schedule might print that the patterns were not
#: written for. Scored apart ("unseen"), 10 schedules each.
N_UNSEEN = 10
HEALTH_UNSEEN = {"premium": "Amount of Premium", "net": "Premium excluding GST",
                 "freq": "Payment Term", "type": "Basis of Cover"}
LIFE_UNSEEN = {"sa": "SA", "start": "Commencement", "end": "Expiry", "due": "Renewal Due On",
               "who": "Insured Life", "plan": "Plan", "freq": "Premium Frequency",
               "premium": "Premium Payable"}
HEALTH_LAYOUTS = [
    {"premium": "Total Premium (Rs.)", "net": "Net Premium (Rs.)", "freq": "Premium Payment Mode",
     "type": "Policy Type"},
    {"premium": "Gross Premium", "net": "Basic Premium", "freq": "Mode of Payment",
     "type": "Cover Type"},
    {"premium": "Premium Amount (incl. GST)", "net": "Base Premium",
     "freq": "Payment Frequency", "type": "Sum Insured Basis"},
]
LIFE_LAYOUTS = [
    {"sa": "Sum Assured", "start": "Date of Commencement of Risk", "end": "Maturity Date",
     "due": "Next Premium Due Date", "who": "Name of the Life Assured", "plan": "Plan Name",
     "freq": "Mode of Payment", "premium": "Total Premium"},
    {"sa": "Basic Sum Assured", "start": "Risk Commencement Date", "end": "Date of Maturity",
     "due": "Due Date of Next Premium", "who": "Life Assured", "plan": "Product Name",
     "freq": "Premium Payment Frequency", "premium": "Installment Premium"},
    {"sa": "Sum Assured on Death", "start": "Policy Start Date", "end": "Policy End Date",
     "due": "Next Due Date", "who": "Life Assured's Name", "plan": "Name of the Plan",
     "freq": "Premium Paying Mode", "premium": "Modal Premium"},
]
NAMES = ["Rohan Mehta", "Farah Khan", "Suresh Iyer", "Meera Nair", "Joseph Dsouza",
         "Gurpreet Singh"]
PLANS = ["Example Term Protect", "Example Endowment Plan", "Example Savings Plan"]


def inr(x: int) -> str:
    s = str(x)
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


def dmy(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def health(rng: random.Random, n: int, lay: dict | None = None) -> tuple[str, dict]:
    lay = lay or HEALTH_LAYOUTS[n % 3]
    truth: dict = {}
    lines = ["POLICY SCHEDULE (synthetic)", f"Sum Insured: Rs. {inr(500000)}"]
    if rng.random() < 0.9:
        total = rng.randint(80, 600) * 100
        truth["premium"] = Decimal(total)
        if rng.random() < 0.6:
            net = round(total / 1.18)
            truth["premium_before_tax"] = Decimal(net)
            lines.append(f"{lay['net']}: Rs. {inr(net)}")
            lines.append(f"GST on premium: Rs. {inr(total - net)}")
        lines.append(f"{lay['premium']}: Rs. {inr(total)}")
    if rng.random() < 0.8:
        f = rng.choice(list(FREQ_WORDS))
        truth["premium_frequency"] = f
        lines.append(f"{lay['freq']}: {rng.choice(FREQ_WORDS[f])}")
    if rng.random() < 0.8:
        fl = rng.random() < 0.6
        truth["floater"] = fl
        lines.append(f"{lay['type']}: {'Family Floater' if fl else 'Individual'}")
    if rng.random() < 0.7:
        uin = f"EXAHLIP{rng.randint(10000, 99999)}V0{rng.randint(10000, 99999)}"
        truth["uin"] = uin
        lines.append(f"Product UIN: {uin}")
    return "\n".join(lines) + "\n", truth


def life(rng: random.Random, n: int, lay: dict | None = None) -> tuple[str, dict]:
    lay = lay or LIFE_LAYOUTS[n % 3]
    truth: dict = {}
    lines = ["POLICY SCHEDULE (synthetic)"]
    if rng.random() < 0.9:
        who = rng.choice(NAMES)
        truth["life_assured"] = who
        lines.append(f"{lay['who']}: {who}")
    if rng.random() < 0.9:
        plan = rng.choice(PLANS)
        truth["product_name"] = plan
        lines.append(f"{lay['plan']}: {plan}")
    if rng.random() < 0.7:
        uin = f"9{rng.randint(10, 99)}{rng.choice('LN')}{rng.randint(100, 999)}V0{rng.randint(1, 9)}"
        truth["uin"] = uin
        lines.append(f"UIN: {uin}")
    start = date(2015, 1, 1) + timedelta(days=rng.randint(0, 3600))
    if rng.random() < 0.9:
        truth["start"] = start
        lines.append(f"{lay['start']}: {dmy(start)}")
    if rng.random() < 0.8:
        end = start.replace(year=start.year + rng.choice([10, 20, 30]))
        truth["end"] = end
        lines.append(f"{lay['end']}: {dmy(end)}")
    if rng.random() < 0.9:
        sa = rng.choice([500000, 2500000, 10000000])
        truth["sum_assured"] = Decimal(sa)
        lines.append(f"{lay['sa']}: Rs. {inr(sa)}")
    if rng.random() < 0.8:
        f = rng.choice(list(FREQ_WORDS))
        truth["premium_frequency"] = f
        lines.append(f"{lay['freq']}: {rng.choice(FREQ_WORDS[f])}")
    if rng.random() < 0.9:
        p = rng.randint(50, 900) * 100
        truth["premium"] = Decimal(p)
        lines.append(f"{lay['premium']}: Rs. {inr(p)}")
    if rng.random() < 0.7:
        due = date(2026, 12, 1) + timedelta(days=rng.randint(0, 300))
        truth["next_due"] = due
        lines.append(f"{lay['due']}: {dmy(due)}")
    return "\n".join(lines) + "\n", truth


def counts(res, truth: dict, fields: tuple[str, ...]) -> tuple[dict, list[str]]:
    per, errors = {}, []
    for f in fields:
        got = res.one(f)
        read = got.value if got is not None else None
        if f in res.conflicts:
            read = None
        want = truth.get(f)
        tp = int(want is not None and read == want)
        fp = int(read is not None and read != want)
        fn = int(want is not None and read != want)
        per[f] = (tp, fp, fn)
        if fp or fn:
            errors.append(f"{f}: want {want!r} read {read!r}")
    return per, errors


def main() -> None:
    rng = random.Random(SEED)
    hf = ("premium", "premium_before_tax", "premium_frequency", "floater", "uin")
    lf = ("life_assured", "product_name", "uin", "start", "end", "sum_assured",
          "premium_frequency", "premium", "next_due")
    units_h, units_l, wrong = [], [], []
    for n in range(N_EACH):
        text, truth = health(rng, n)
        per, err = counts(docs.read_health([text]), truth, hf)
        units_h.append(per)
        wrong += [f"health {n}: {e}" for e in err]
    for n in range(N_EACH):
        text, truth = life(rng, n)
        per, err = counts(docs.read_life([text]), truth, lf)
        units_l.append(per)
        wrong += [f"life {n}: {e}" for e in err]
    unseen_h, unseen_l, wrong_unseen = [], [], []
    for n in range(N_UNSEEN):
        text, truth = health(rng, n, HEALTH_UNSEEN)
        per, err = counts(docs.read_health([text]), truth, hf)
        unseen_h.append(per)
        wrong_unseen += [f"health unseen {n}: {e}" for e in err]
        text, truth = life(rng, n, LIFE_UNSEEN)
        per, err = counts(docs.read_life([text]), truth, lf)
        unseen_l.append(per)
        wrong_unseen += [f"life unseen {n}: {e}" for e in err]
    summary = {"health": by_class(units_h), "life": by_class(units_l),
               "unseen_health": by_class(unseen_h), "unseen_life": by_class(unseen_l),
               "errors_unseen": wrong_unseen,
               "unit": "schedule", "averaging": "micro (pooled counts) and macro (fields "
               "with >= 5 positives)", "errors": wrong,
               "note": ("Synthetic schedules in three layouts each, written by the author "
                        "of the patterns. Not a measurement on real schedules.")}
    write_json(OUT, summary, script=__file__, seed=SEED)
    for k in ("health", "life", "unseen_health", "unseen_life"):
        m = summary[k]["micro"]
        print(k, "micro", {x: m[x] for x in ("tp", "fp", "fn", "precision", "recall", "f1",
                                             "f1_ci95")}, "macro", summary[k]["macro_f1"])
    print(json.dumps(wrong + wrong_unseen, indent=1))
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
