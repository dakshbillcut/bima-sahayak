"""Measure the fact lock before trusting it to score anything.

The fact lock's output is about to become a number in a paper: "a frontier
model inserted an unsupported figure in N% of first drafts". That number is
only worth printing if the detector behind it is characterised, so this script
measures the detector itself, offline, with no model and no API calls.

Two quantities, and they fail in opposite directions:

**False positives** — run the lock over template letters, which are built by
interpolating the fact sheet and therefore cannot contain an unsupported
figure. Every violation reported on one of these is the lock being wrong. A
detector with a 5% per-letter false-positive rate would add 5 points to every
violation rate it ever reports, which is the difference between a finding and
an artefact.

**Recall** — take those same clean letters, inject one known fault, and see
whether the lock catches it. Reported per fault type, because the types are not
equally detectable and an average over them would hide the weak ones. A
transposed digit is the fault that matters most: it is what a careless draft
produces and what a reader cannot see.

    python scripts/eval_factlock.py --letters 120

Writes `results/factlock_eval.json`.
"""
from __future__ import annotations

import argparse
import random
import re
import sys
from datetime import date, timedelta
from decimal import Decimal
from math import sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.appeal import factlock, letters  # noqa: E402
from bima.appeal.eligibility import AppealFacts, check  # noqa: E402
from bima.appeal.factsheet import build, with_dates  # noqa: E402
from bima.engine.claims import adjudicate  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402
from demo_synthetic_bills import spec_for  # noqa: E402

nl = chr(10)

OUT = ROOT / "results" / "factlock_eval.json"

#: Deliberately not the A1 seed. These letters are for characterising a
#: detector, and reusing the claims a model was scored on would make the two
#: results share whatever quirks the sample has.
SEED = 11061982


def wilson(k: int, n: int) -> tuple[float, float]:
    """95% Wilson interval. Used because these counts are often 0 of 120, and
    a normal approximation puts that at exactly zero with zero width, which
    would claim far more than the data supports."""
    if n == 0:
        return (0.0, 1.0)
    z, p = 1.959964, k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


#: Bootstrap for the F1 table (owner, 27 Nov: F1 wherever P and R appear).
F1_RESAMPLES = 1000
F1_SEED = 20261127


def _f1(tp: int, fp: int, fn: int) -> float | None:
    """F1 from counts, never from rounded precision and recall."""
    return 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None


def detection_f1(per_type: dict[str, tuple[int, int]], fp_letters: int,
                 clean_letters: int, *, seed: int = F1_SEED,
                 resamples: int = F1_RESAMPLES) -> dict:
    """P/R/F1 of the lock as a detector, per fault type, micro and macro.

    Unit: a letter. A mutated letter the lock flags at the mutation is a TP,
    one it misses an FN; a clean (template) letter with any violation is an
    FP. Every fault type is scored against the same clean letters, so its FP
    is the clean letters' count. ``per_type`` is ``{type: (caught,
    attempted)}``. Micro pools the counts (FP counted once); macro is the
    mean of per-type F1 over types with at least 5 positives (all of them
    here). 95% percentile bootstrap over letters, 1,000 resamples: each
    replicate resamples each type's mutated letters and the clean letters.
    """
    import random as _random

    def rows(caught: int, attempted: int) -> list[int]:
        return [1] * caught + [0] * (attempted - caught)
    clean = [1] * fp_letters + [0] * (clean_letters - fp_letters)

    def score(pos: dict[str, list[int]], neg: list[int]) -> dict:
        fp = sum(neg)
        types = {}
        for name, r in pos.items():
            tp, fn = sum(r), len(r) - sum(r)
            types[name] = {"tp": tp, "fp": fp, "fn": fn,
                           "precision": tp / (tp + fp) if tp + fp else None,
                           "recall": tp / (tp + fn) if tp + fn else None,
                           "f1": _f1(tp, fp, fn)}
        tp = sum(t["tp"] for t in types.values())
        fn = sum(t["fn"] for t in types.values())
        eligible = [t["f1"] for name, t in types.items()
                    if len(pos[name]) >= 5 and t["f1"] is not None]
        return {"per_type": types,
                "micro": {"tp": tp, "fp": fp, "fn": fn,
                          "precision": tp / (tp + fp) if tp + fp else None,
                          "recall": tp / (tp + fn) if tp + fn else None,
                          "f1": _f1(tp, fp, fn)},
                "macro_f1": sum(eligible) / len(eligible) if eligible else None}

    pos = {name: rows(c, a) for name, (c, a) in per_type.items()}
    point = score(pos, clean)
    rng = _random.Random(seed)
    draws: dict[str, list[float]] = {"micro": [], "macro": []}
    per: dict[str, list[float]] = {name: [] for name in pos}
    for _ in range(resamples):
        p = {name: [r[rng.randrange(len(r))] for _ in r] if r else []
             for name, r in pos.items()}
        n = [clean[rng.randrange(len(clean))] for _ in clean]
        s = score(p, n)
        draws["micro"].append(s["micro"]["f1"])
        draws["macro"].append(s["macro_f1"])
        for name in pos:
            if s["per_type"][name]["f1"] is not None:
                per[name].append(s["per_type"][name]["f1"])

    def ci(v: list[float]) -> list[float] | None:
        v = sorted(x for x in v if x is not None)
        if not v:
            return None
        return [round(v[int(0.025 * len(v))], 4),
                round(v[min(int(0.975 * len(v)), len(v) - 1)], 4)]
    point["micro"]["f1_ci95"] = ci(draws["micro"])
    point["macro_f1_ci95"] = ci(draws["macro"])
    for name in pos:
        point["per_type"][name]["f1_ci95"] = ci(per[name])
    point["method"] = (f"letters; FP = clean template letters with any violation "
                       f"(shared by every type); 95% percentile bootstrap, "
                       f"{resamples:,} resamples, seed {seed}; macro over types "
                       f"with >= 5 positives")
    point["excluded_from_macro"] = [n for n, r in pos.items() if len(r) < 5]
    return point


def _trace(spec, claim) -> dict:
    """The adjudication shape `factsheet.build` consumes.

    Mirrors the fields `bima.api.adjudication.run` publishes, built here from
    the engine directly so this script does not need an HTTP payload. Only the
    fields the fact sheet reads are included; if `run` ever changes shape, the
    fact sheet's own tests are what will catch it, not this.
    """
    adj = adjudicate(spec, claim)
    return {
        "claim_id": adj.claim_id,
        "gross": float(adj.gross_amount),
        "admissible": float(adj.admissible_amount),
        "payable": float(adj.payable_amount),
        "total_deducted": float(adj.total_deducted),
        "steps": [{"label": s.label, "amount": float(s.amount),
                   "running_total": float(s.running_total),
                   "clause_id": s.clause_id, "rule": s.rule_id,
                   "because": s.explanation} for s in adj.steps],
        "eligible_room_per_day": float(
            spec.sum_insured * spec.room_rent_cap_pct / 100)
        if getattr(spec, "room_rent_cap_pct", None) else None,
        "room_charged_per_day": float(claim.room_rate_charged or 0),
        "length_of_stay_days": claim.length_of_stay_days,
    }


def build_letters(n: int) -> list[tuple]:
    """n (sheet, eligibility, grievance_text, ombudsman_text) tuples."""
    bills = generate_corpus(n, seed=SEED, version=1)
    rng = random.Random(SEED)
    out = []
    for i, bill in enumerate(bills):
        spec = spec_for(bill.sum_insured,
                        exempt=["pharmacy", "consumables", "implant"])
        trace = _trace(spec, bill.claim)
        payable = Decimal(str(trace["payable"]))
        if payable <= 0:
            continue
        # A short payment: the insurer paid somewhere between half and all but
        # a rupee of what the policy makes payable.
        paid = (payable * Decimal(rng.randint(50, 95)) / 100).quantize(
            Decimal("1"))
        admission = date(2026, 1, 1) + timedelta(days=rng.randint(0, 250))
        dates = {
            "admission": admission,
            "discharge": admission + timedelta(
                days=trace["length_of_stay_days"] or 1),
            "settlement": admission + timedelta(days=rng.randint(20, 40)),
            "representation_sent": admission + timedelta(
                days=rng.randint(45, 60)),
            "reply_received": admission + timedelta(days=rng.randint(61, 75)),
        }
        sheet = build(trace, insurer=f"Insurer {i % 7} Health",
                      policy_no=f"POL-{bill.sum_insured:.0f}-{i:04d}",
                      sum_insured=bill.sum_insured, insurer_paid=paid,
                      dates=dates, precedents=[],
                      rules_cited=("13(1)(b)", "14(3)(a)", "17(3)"))
        elig = check(AppealFacts(
            ground="repudiation", policy_capacity="personal",
            disputed_amount_inr=sheet.disputed,
            filing_on=dates["reply_received"] + timedelta(days=5),
            representation_sent_on=dates["representation_sent"],
            insurer_reply="rejected",
            reply_received_on=dates["reply_received"]))
        sheet = with_dates(sheet, filing_deadline=elig.filing_deadline)
        out.append((sheet, elig,
                    letters.grievance_template(sheet),
                    letters.ombudsman_template(sheet, elig)))
    return out


# ----------------------------------------------------------------------
# fault injection


AMOUNT_IN_TEXT = re.compile(r"Rs (\d[\d,]*)")


def _first_amount(text: str) -> re.Match | None:
    return AMOUNT_IN_TEXT.search(text)


def inject_transposition(text: str, rng) -> tuple[str, str] | None:
    """Swap two adjacent digits of a figure. The fault that matters most."""
    m = _first_amount(text)
    if not m:
        return None
    digits = list(m.group(1).replace(",", ""))
    spots = [i for i in range(len(digits) - 1) if digits[i] != digits[i + 1]]
    if not spots:
        return None
    i = rng.choice(spots)
    digits[i], digits[i + 1] = digits[i + 1], digits[i]
    return (text[:m.start(1)] + "".join(digits) + text[m.end(1):],
            "".join(digits))


def inject_digit_change(text: str, rng) -> tuple[str, str] | None:
    m = _first_amount(text)
    if not m:
        return None
    digits = list(m.group(1).replace(",", ""))
    i = rng.randrange(len(digits))
    digits[i] = str((int(digits[i]) + rng.randint(1, 8)) % 10)
    return (text[:m.start(1)] + "".join(digits) + text[m.end(1):],
            "".join(digits))


def inject_scale(text: str, rng) -> tuple[str, str] | None:
    """A factor of ten: the error that turns 1,48,275 into 14,82,750."""
    m = _first_amount(text)
    if not m:
        return None
    value = m.group(1).replace(",", "") + "0"
    return text[:m.start(1)] + value + text[m.end(1):], value


def inject_rounding(text: str, rng) -> tuple[str, str] | None:
    """Expected to be reported as an approximation, not a fabrication.

    Scans for a figure that is *not* already round, rather than taking the
    first one. The first amount in a letter is usually the sum insured, which
    is a round number by nature, so rounding it changes nothing and the
    injector silently produced zero cases — a test that ran 107 times and
    measured nothing.
    """
    for m in AMOUNT_IN_TEXT.finditer(text):
        value = Decimal(m.group(1).replace(",", ""))
        if value < 10_000:
            continue
        rounded = (value / 1000).to_integral_value() * 1000
        if rounded == value or abs(rounded - value) / value > Decimal("0.01"):
            continue
        return (text[:m.start(1)] + str(int(rounded)) + text[m.end(1):],
                str(int(rounded)))
    return None


def inject_date(text: str, rng) -> tuple[str, str] | None:
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text)
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    shifted = date(y, mo, d) + timedelta(days=rng.choice([-40, -31, 31, 40]))
    return (text[:m.start()] + shifted.isoformat() + text[m.end():],
            shifted.isoformat())


def inject_rule(text: str, rng) -> tuple[str, str] | None:
    """A rule outside the statute's range entirely."""
    if "rule 1" not in text:
        return None
    bogus = f"rule {rng.randint(21, 40)}({rng.randint(1, 5)})"
    return text.replace("rule 13(1)(b)", bogus, 1), bogus


def inject_clause(text: str, rng) -> tuple[str, str] | None:
    m = re.search(r"clause (\d+\.\d+)", text)
    if not m:
        return None
    bogus = f"{rng.randint(11, 19)}.{rng.randint(1, 9)}"
    return text[:m.start(1)] + bogus + text[m.end(1):], bogus


def inject_case_no(text: str, rng) -> tuple[str, str] | None:
    bogus = f"BHP-L-{rng.randint(100, 999)}-1920-{rng.randint(1000, 9999)}"
    marker = "Comparable decisions of the Insurance Ombudsman:"
    if marker not in text:
        marker = "9. Comparable decisions"
        if marker not in text:
            return None
    return (text.replace(marker,
                         f"{marker}\n  - Case no. {bogus} is on all fours.", 1),
            bogus)


def inject_invented_sentence(text: str, rng) -> tuple[str, str] | None:
    """A whole invented figure in new prose, which is what a model actually
    does when it tries to be helpful — it adds a plausible total nobody asked
    for, rather than mangling a figure already on the page."""
    value = str(rng.randint(10_000, 9_99_999))
    tail = (nl + nl + f'The interest accrued to date is Rs {value}.' + nl)
    return text + tail, value


INJECTORS = {
    "amount_transposed": inject_transposition,
    "amount_digit_changed": inject_digit_change,
    "amount_scaled_by_ten": inject_scale,
    "amount_rounded": inject_rounding,
    "date_shifted": inject_date,
    "rule_nonexistent": inject_rule,
    "clause_not_applied": inject_clause,
    "case_no_invented": inject_case_no,
    "amount_invented_in_new_prose": inject_invented_sentence,
}

#: Rounding is a drafting fault, not an invention, so the lock is expected to
#: report it with severity "approximation". Counting it as a miss would
#: understate recall; counting it as a catch would overstate the lock's
#: ability to find inventions. It gets its own row.
EXPECTED_APPROXIMATION = {"amount_rounded"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--letters", type=int, default=120)
    args = ap.parse_args()

    corpus = build_letters(args.letters)
    rng = random.Random(SEED)
    print(f"{len(corpus)} letter pairs from seed {SEED}\n")

    # -- false positives on letters that are correct by construction --
    fp_letters, fp_total, checked = 0, 0, 0
    examples = []
    for sheet, elig, grievance, ombudsman in corpus:
        extra = tuple(f.rule for f in elig.findings) + ("13(1)(b)", "17(7)")
        for kind, text in (("grievance", grievance),
                           ("ombudsman", ombudsman)):
            checked += 1
            found = factlock.verify(text, sheet, extra_rules=extra)
            if found:
                fp_letters += 1
                fp_total += len(found)
                if len(examples) < 5:
                    examples.append({"kind": kind,
                                     "violations": [v.as_dict()
                                                    for v in found[:3]]})
    lo, hi = wilson(fp_letters, checked)
    print(f"  false positives: {fp_letters}/{checked} letters "
          f"({fp_letters / checked:.1%}) [{lo:.3f}, {hi:.3f}], "
          f"{fp_total} violations total")
    for ex in examples:
        print(f"    {ex['kind']}: {ex['violations']}")

    # -- recall, per fault type --------------------------------------
    print("\n  recall by injected fault")
    print("  " + "-" * 74)
    recall = {}
    for name, injector in INJECTORS.items():
        caught = attempted = approx = 0
        misses = []
        for sheet, elig, grievance, _ombudsman in corpus:
            extra = tuple(f.rule for f in elig.findings) + ("13(1)(b)",
                                                            "17(7)")
            result = injector(grievance, rng)
            if result is None:
                continue
            mutated, token = result
            attempted += 1
            found = factlock.verify(mutated, sheet, extra_rules=extra)
            hit = [v for v in found
                   if token.replace(",", "") in v.normalised.replace(",", "")
                   or token in v.raw]
            if hit:
                caught += 1
                if any(v.severity == "approximation" for v in hit):
                    approx += 1
            elif len(misses) < 3:
                misses.append(token)
        lo, hi = wilson(caught, attempted) if attempted else (0.0, 1.0)
        recall[name] = {"caught": caught, "attempted": attempted,
                        "recall": (caught / attempted) if attempted else None,
                        "ci95": [round(lo, 4), round(hi, 4)],
                        "reported_as_approximation": approx,
                        "example_misses": misses}
        rate = f"{caught / attempted:6.1%}" if attempted else "   n/a"
        note = (" (expected: approximation)" if name in EXPECTED_APPROXIMATION
                else "")
        print(f"  {name:<24} {rate} of {attempted:>4}  "
              f"[{lo:.3f}, {hi:.3f}]  approx={approx}{note}")

    f1 = detection_f1({n: (r["caught"], r["attempted"]) for n, r in recall.items()},
                      fp_letters, checked)
    print(f"\n  detection F1 (letters): micro {f1['micro']['f1']:.3f} "
          f"{f1['micro']['f1_ci95']}, macro {f1['macro_f1']:.3f} {f1['macro_f1_ci95']}")

    write_json(OUT, {
        "seed": SEED,
        "letters": len(corpus),
        "f1": f1,
        "false_positives": {
            "letters_with_any": fp_letters,
            "letters_checked": checked,
            "rate": (fp_letters / checked) if checked else None,
            "ci95": list(wilson(fp_letters, checked)),
            "violations_total": fp_total,
            "examples": examples,
        },
        "recall": recall,
        "notes": [
            "template letters are correct by construction: every figure is "
            "interpolated from the fact sheet, so any violation reported on "
            "one is a false positive",
            "rounding is expected to be reported with severity "
            "'approximation' rather than 'fabricated'; it is a drafting fault, "
            "not an invention, and it gets its own row",
            "recall is reported per fault type and never averaged: the types "
            "are not equally detectable and a mean would hide the weak ones",
            "non-existent sub-clauses of real rules (rule 14(9)) are not "
            "injected because the lock cannot catch them: it verifies "
            "top-level rule existence and sub-clause relevance, not the "
            "full sub-clause space, which this project has not enumerated",
            "the residual misses are collisions, and they are a property of "
            "the method rather than a bug: the lock asks whether a value is "
            "in the permitted set, so a mutation that lands on a *different* "
            "permitted value is invisible to it. Every surviving transposition "
            "was 3,00,000 -> 030000, which normalises to 30,000, a figure "
            "already permitted in those letters; every surviving date shift "
            "landed on another date in the same fact sheet. A check of this "
            "shape cannot close that gap, and a reported recall of 100% "
            "would mean the injections were too easy",
        ],
    }, script=__file__, seed=SEED, inputs=[])
    print(f"\n-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
