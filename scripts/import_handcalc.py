"""Turn filled hand-calculation forms into the engine-agreement report (B3 step 6).

    python scripts/import_handcalc.py tools/handcalc/results_alice.csv tools/handcalc/results_bob.csv

Reports, per checker and for the two together, agreement with the engine
(within Rs 1) with Wilson intervals, checker-checker agreement, minutes per
claim by stratum, and every disagreement for adjudication. Writes
``reports/B3_handcalc.md`` and ``results/b3_handcalc.json``.
"""
from __future__ import annotations

import contextlib
import csv
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.kits import REPLACES, guard_fake, results_dir  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

TOL = Decimal("1.00")


def read(path: Path) -> dict[str, dict]:
    out = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            raw = (row.get("final_payable_rupees") or "").replace(",", "").strip()
            try:
                value = Decimal(raw) if raw else None
            except InvalidOperation:
                value = None
            out[row["claim_id"].strip()] = {"value": value, "minutes": row.get("minutes", ""),
                                            "notes": row.get("notes", "")}
    return out


def main() -> None:
    files = [Path(p) for p in sys.argv[1:]]
    if len(files) not in (1, 2):
        sys.exit("give one filled form (one checker) or two (one per checker)")
    fake = guard_fake(ROOT, *files)
    kit = json.loads((ROOT / "tools" / "handcalc" / "kit.json").read_text(encoding="utf-8"))
    test = {c["claim_id"]: c for c in json.loads(
        (ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))}
    ids = kit["claim_ids"]
    forms = {f.stem: read(f) for f in files}
    names = list(forms)
    res: dict = {"checkers": {}, "disagreements": []}
    for name, form in forms.items():
        agree = [i for i in ids if form.get(i, {}).get("value") is not None
                 and abs(form[i]["value"] - Decimal(test[i]["payable"])) <= TOL]
        answered = [i for i in ids if form.get(i, {}).get("value") is not None]
        iv = wilson(len(agree), len(answered)) if answered else None
        mins: dict[str, list[float]] = {}
        for i in ids:
            with contextlib.suppress(KeyError, ValueError):
                mins.setdefault(test[i]["stratum"], []).append(float(form[i]["minutes"]))
        res["checkers"][name] = {
            "answered": len(answered), "agree_with_engine": len(agree),
            "ci": [round(iv.lo, 4), round(iv.hi, 4)] if iv else None,
            "median_minutes": {s: sorted(v)[len(v) // 2] for s, v in mins.items() if v}}
    res["checker_agreement"] = None                      # one checker: no between-checker figure
    if len(names) == 2:
        a, b = (forms[n] for n in names)
        both = [i for i in ids if a.get(i, {}).get("value") is not None
                and b.get(i, {}).get("value") is not None]
        res["checker_agreement"] = {"n": len(both), "agree": sum(
            abs(a[i]["value"] - b[i]["value"]) <= TOL for i in both)}
    for i in ids:
        engine = Decimal(test[i]["payable"])
        vals = {n: forms[n].get(i, {}).get("value") for n in names}
        if any(v is None or abs(v - engine) > TOL for v in vals.values()):
            res["disagreements"].append({
                "claim_id": i, "stratum": test[i]["stratum"], "engine": str(engine),
                "stages": test[i]["stages"], **{n: (str(v) if v is not None else None)
                                                for n, v in vals.items()},
                "notes": {n: forms[n].get(i, {}).get("notes", "") for n in names},
                "adjudication": "TO DO: engine right / checker right / ambiguous rule"})
    res.update(kit="handcalc", replaces=REPLACES["handcalc"], fake_input=fake)
    write_json(results_dir(ROOT) / "b3_handcalc.json", res, script=__file__,
               inputs=[*files, ROOT / "data" / "benchmarks" / "b3" / "test.json"])
    lines = [f"# B3: engine v. {'two people' if len(names) == 2 else 'one person'} working by hand", "",
             f"{len(ids)} synthetic test claims (kit seed {kit['seed']}). "
             "Agreement = within Rs 1 of the engine.", "",
             "| Checker | Answered | Agree with engine | 95% CI | Median minutes (easy/medium/hard) |",
             "|---|---|---|---|---|"]
    for n, c in res["checkers"].items():
        m = c["median_minutes"]
        lines.append(f"| {n} | {c['answered']} | {c['agree_with_engine']} | {c['ci']} | "
                     f"{m.get('easy')}/{m.get('medium')}/{m.get('hard')} |")
    ca = res["checker_agreement"]
    lines += ["", f"Checkers agree with each other on {ca['agree']} of {ca['n']}." if ca
              else "One checker: no between-checker agreement.", "",
              "## Disagreements (each needs an adjudication)", ""]
    lines += [f"- `{d['claim_id']}` ({d['stratum']}): engine {d['engine']}, "
              + ", ".join(f"{n} {d[n]}" for n in names) + f"; stages {d['stages']}"
              for d in res["disagreements"]] or ["None."]
    (results_dir(ROOT) if fake else ROOT / "reports").joinpath("B3_handcalc.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
