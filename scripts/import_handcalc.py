"""Turn filled hand-calculation forms into the engine-agreement report (B3 step 6, C3).

    python scripts/import_handcalc.py tools/handcalc/results_daksh.csv tools/handcalc/results_amey.csv

Reports, per checker, agreement with the engine (within Rs 1) with Wilson
intervals; with two checkers, their agreement with each other (Wilson); and
every disagreement, person v. engine and person v. person, with both figures
and the engine's stages, for the two people to settle together. Checker names
are the file names without ``results_``.

**Minutes** are reported only as recorded. A blank is "not recorded"; it is
never filled in from the kit's printed estimates (the hub converter of
``387f786`` did that, and its median minutes were estimates, not measurements).

Provenance (lead prompt L2, the owner's statement of 26 Nov 2026) is printed on
the report. Writes ``reports/B3_handcalc.md`` and ``results/b3_handcalc.json``.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.kits import REPLACES, guard_fake, results_dir  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

TOL = Decimal("1.00")
#: Claims whose engine payable would change under the ambulance rule of branch
#: `lead/engine` (L8b: IRDAI List I item 67, ambulance, is non-payable as a bill
#: line; a policy's own capped `ambulance_benefit` pays up to its cap). The
#: owner decided on 27 Nov 2026 to flag these, not re-key them: agreement is
#: reported against the frozen key on all 40 and on the claims without them.
AMBULANCE_AMBIGUITY = ("B3-20261111-00093", "B3-20261111-00199",
                       "B3-20261111-00214", "B3-20261111-00626")
AMBIGUITY_LABEL = "ambulance-rule ambiguity"
_NONPAY = re.compile(r"non-payable\s+(?:removed\s+)?(?:rs\.?\s*)?([\d,]+(?:\.\d+)?)", re.IGNORECASE)
PROVENANCE = (
    "Provenance (owner's statement, 26 Nov 2026, lead prompt L2): \"Amey (co-author) did his C3 "
    "and C4 annotations himself, while logged in to my (Daksh's) claude.ai account. There is no "
    "issue with this. All annotation, mine and Amey's, was done manually and then uploaded through "
    "a script.\" Source: the record page \"Bima Sahayak Hand Checks\" (artifact "
    "4pT9833wD9sJ1ZycruZdGJ) exports in `tools/handcalc/`; see `tools/AMEY_EXPORT_NOTE.md`.")


def name_of(path: Path) -> str:
    stem = path.stem
    return stem[len("results_"):] if stem.startswith("results_") else stem


def read(path: Path) -> dict[str, dict]:
    out = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            raw = (row.get("final_payable_rupees") or "").replace(",", "").strip()
            try:
                value = Decimal(raw) if raw else None
            except InvalidOperation:
                value = None
            minutes = (row.get("minutes") or "").strip()
            try:
                mins = float(minutes) if minutes else None
            except ValueError:
                mins = None
            out[row["claim_id"].strip()] = {
                "value": value, "minutes": mins,
                "repudiated": (row.get("repudiated") or "").strip().lower() or None,
                "notes": " ".join(x for x in (row.get("ground", ""), row.get("notes", "")) if x)}
    return out


def ambulance_entry(claim_id: str, claim: dict, answers: dict[str, dict]) -> dict:
    """One flagged claim: the ambulance line, and how each person treated it.

    Treatment is read from the figures, not guessed: the sheet's non-payable
    items exclude the ambulance line, so a person whose stated non-payable
    total equals that sum, and whose payable equals the frozen key (which pays
    the line), kept the ambulance line as payable."""
    lines = claim["claim"]["lines"]
    amb = [ln for ln in lines if ln["head"] == "ambulance" or "ambulance" in ln["description"].lower()]
    amb_amount = sum((Decimal(str(ln["amount"])) for ln in amb), Decimal(0))
    nonpay = sum((Decimal(str(ln["amount"])) for ln in lines if ln["is_non_payable"]), Decimal(0))
    engine = Decimal(claim["payable"])
    benefit = (claim.get("spec") or {}).get("ambulance_benefit")
    treatment = {}
    for name, a in answers.items():
        value, note = a.get("value"), a.get("notes", "")
        m = _NONPAY.search(note)
        stated = Decimal(m.group(1).replace(",", "")) if m else None
        if value is None:
            treatment[name] = "no answer"
        elif stated is not None and abs(stated - nonpay) <= TOL and abs(value - engine) <= TOL:
            treatment[name] = (f"kept the Rs {amb_amount:,.2f} ambulance line as payable: non-payable "
                               f"removed Rs {stated:,.2f} (the sheet's non-payable items, without the "
                               f"ambulance line); payable Rs {value:,.2f} = the frozen key")
        elif stated is not None and abs(stated - nonpay - amb_amount) <= TOL:
            treatment[name] = (f"removed the Rs {amb_amount:,.2f} ambulance line as non-payable "
                               f"(non-payable removed Rs {stated:,.2f}); payable Rs {value:,.2f}")
        elif abs(value - engine) <= TOL:
            treatment[name] = (f"payable Rs {value:,.2f} = the frozen key, which pays the Rs "
                               f"{amb_amount:,.2f} ambulance line; the note does not state the "
                               f"non-payable total")
        else:
            treatment[name] = f"payable Rs {value:,.2f}; ambulance treatment not determinable from the note"
    return {"claim_id": claim_id, "label": AMBIGUITY_LABEL, "stratum": claim["stratum"],
            "engine_frozen_key": claim["payable"], "stages": claim["stages"],
            "ambulance_line": [{"description": ln["description"], "amount": ln["amount"],
                                "non_payable_in_key": ln["is_non_payable"]} for ln in amb],
            "policy_ambulance_benefit": benefit,
            **{n: (str(a.get("value")) if a.get("value") is not None else None)
               for n, a in answers.items()},
            "treatment": treatment,
            "decision": "flagged, not re-keyed (owner, 27 Nov 2026)"}


def ci(k: int, n: int) -> list[float] | None:
    if not n:
        return None
    iv = wilson(k, n)
    return [round(iv.lo, 4), round(iv.hi, 4)]


def main() -> None:
    files = [Path(p) for p in sys.argv[1:]]
    if len(files) not in (1, 2):
        sys.exit("give one filled form (one checker) or two (one per checker)")
    fake = guard_fake(ROOT, *files)
    kit = json.loads((ROOT / "tools" / "handcalc" / "kit.json").read_text(encoding="utf-8"))
    test = {c["claim_id"]: c for c in json.loads(
        (ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text(encoding="utf-8"))}
    ids = kit["claim_ids"]
    forms = {name_of(f): read(f) for f in files}
    if len(forms) != len(files):
        sys.exit("two forms with the same checker name")
    names = list(forms)
    res: dict = {"provenance": PROVENANCE, "checkers": {}, "disagreements": [],
                 "person_v_person": []}
    for name, form in forms.items():
        answered = [i for i in ids if form.get(i, {}).get("value") is not None]
        agree = [i for i in answered if abs(form[i]["value"] - Decimal(test[i]["payable"])) <= TOL]
        mins: dict[str, list[float]] = {}
        for i in ids:
            m = form.get(i, {}).get("minutes")
            if m is not None:
                mins.setdefault(test[i]["stratum"], []).append(m)
        recorded = sum(len(v) for v in mins.values())
        clean = [i for i in answered if i not in AMBULANCE_AMBIGUITY]
        clean_agree = [i for i in clean if i in agree]
        res["checkers"][name] = {
            "file": next(str(f.relative_to(ROOT)) if f.is_relative_to(ROOT) else f.name
                         for f in files if name_of(f) == name),
            "answered": len(answered), "agree_with_engine": len(agree),
            "ci": ci(len(agree), len(answered)),
            "without_flagged": {"n": len(clean), "agree": len(clean_agree),
                                "ci": ci(len(clean_agree), len(clean)),
                                "excluded": [i for i in AMBULANCE_AMBIGUITY if i in ids]},
            "minutes_recorded": recorded,
            "minutes": "recorded" if recorded else "not recorded",
            "median_minutes": ({s: sorted(v)[len(v) // 2] for s, v in mins.items()}
                               if recorded else None)}
    res["checker_agreement"] = None                      # one checker: no between-checker figure
    if len(names) == 2:
        a, b = (forms[n] for n in names)
        both = [i for i in ids if a.get(i, {}).get("value") is not None
                and b.get(i, {}).get("value") is not None]
        same = [i for i in both if abs(a[i]["value"] - b[i]["value"]) <= TOL]
        rep_both = [i for i in ids if a.get(i, {}).get("repudiated") and b.get(i, {}).get("repudiated")]
        res["checker_agreement"] = {
            "n": len(both), "agree": len(same), "ci": ci(len(same), len(both)),
            "repudiation_n": len(rep_both),
            "repudiation_agree": sum(a[i]["repudiated"] == b[i]["repudiated"] for i in rep_both)}
        for i in ids:
            va, vb = a.get(i, {}).get("value"), b.get(i, {}).get("value")
            differ = (va is None) != (vb is None) or (va is not None and abs(va - vb) > TOL)
            if differ or a.get(i, {}).get("repudiated") != b.get(i, {}).get("repudiated"):
                res["person_v_person"].append({
                    "claim_id": i, "stratum": test[i]["stratum"], "engine": test[i]["payable"],
                    "stages": test[i]["stages"],
                    **{n: (str(forms[n].get(i, {}).get("value"))
                           if forms[n].get(i, {}).get("value") is not None else None) for n in names},
                    "notes": {n: forms[n].get(i, {}).get("notes", "") for n in names},
                    "adjudication": "TO SETTLE TOGETHER"})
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
    res["ambulance_rule_ambiguity"] = [
        ambulance_entry(i, test[i], {n: forms[n].get(i, {}) for n in names})
        for i in AMBULANCE_AMBIGUITY if i in ids]
    # Not disagreements: claims where a checker's note records a judgement
    # call or an alternative reading, listed so the two can look at them together.
    res["judgement_notes"] = [
        {"claim_id": i, "stratum": test[i]["stratum"], "engine": test[i]["payable"],
         "notes": {n: forms[n].get(i, {}).get("notes", "") for n in names}}
        for i in ids if any("judgement" in forms[n].get(i, {}).get("notes", "").lower()
                            for n in names)]
    res.update(kit="handcalc", replaces=REPLACES["handcalc"], fake_input=fake)
    write_json(results_dir(ROOT) / "b3_handcalc.json", res, script=__file__,
               inputs=[*files, ROOT / "data" / "benchmarks" / "b3" / "test.json"])

    title = {1: "one person", 2: "two people"}[len(names)]
    lines = [f"# B3 / C3: engine v. {title} working by hand", "",
             f"{len(ids)} synthetic test claims (kit seed {kit['seed']}). "
             "Agreement = within Rs 1 of the engine. Synthetic bills only.", "", PROVENANCE, "",
             "| Checker | Answered | Agree with engine (frozen key), all | Wilson 95% | "
             f"Without the {len(res['ambulance_rule_ambiguity'])} ambulance-rule claims | Wilson 95% | Minutes |",
             "|---|---|---|---|---|---|---|"]
    for n, c in res["checkers"].items():
        m = c["median_minutes"]
        mtxt = ("not recorded" if m is None else
                f"median {m.get('easy')}/{m.get('medium')}/{m.get('hard')} (easy/medium/hard), "
                f"{c['minutes_recorded']} recorded")
        w = c["without_flagged"]
        lines.append(f"| {n.capitalize()} | {c['answered']} | {c['agree_with_engine']} / {c['answered']} | "
                     f"{c['ci']} | {w['agree']} / {w['n']} | {w['ci']} | {mtxt} |")
    ca = res["checker_agreement"]
    if ca:
        lines += ["", f"The two agree with each other (within Rs 1) on **{ca['agree']} of {ca['n']}** "
                  f"(Wilson 95% {ca['ci']}); on repudiated or not, {ca['repudiation_agree']} of "
                  f"{ca['repudiation_n']}."]
    else:
        lines += ["", "One checker: no between-checker agreement."]
    lines += ["", "## Person v. person disagreements (to settle together)", ""]
    lines += [f"- `{d['claim_id']}` ({d['stratum']}): "
              + ", ".join(f"{n.capitalize()} {d[n]}" for n in names)
              + f"; engine {d['engine']}; stages {d['stages']}" for d in res["person_v_person"]] \
        or (["None."] if ca else ["Not applicable (one checker)."])
    lines += ["", "## Person v. engine disagreements (each needs an adjudication)", ""]
    lines += [f"- `{d['claim_id']}` ({d['stratum']}): engine {d['engine']}, "
              + ", ".join(f"{n.capitalize()} {d[n]}" for n in names) + f"; stages {d['stages']}"
              for d in res["disagreements"]] or ["None."]
    lines += ["", f"### Flagged: {AMBIGUITY_LABEL} (not re-keyed; owner, 27 Nov 2026)", "",
              "Under the ambulance rule on branch `lead/engine` (L8b: IRDAI List I item 67 is "
              "non-payable as a bill line; a policy's own capped `ambulance_benefit` pays up to its "
              "cap) the engine payable of these claims would change. The frozen key pays the "
              "ambulance line. Agreement above is reported on all claims against the frozen key "
              "and without these.", ""]
    for d in res["ambulance_rule_ambiguity"]:
        amb = "; ".join(f"{x['description']} Rs {x['amount']}" for x in d["ambulance_line"])
        lines.append(f"- `{d['claim_id']}` ({d['stratum']}): frozen key {d['engine_frozen_key']}; "
                     f"ambulance line {amb}; policy ambulance benefit "
                     f"{d['policy_ambulance_benefit'] or 'none in the spec'}; "
                     + ", ".join(f"{n.capitalize()} {d[n]}" for n in names) + ".")
        for n in names:
            lines.append(f"  - {n.capitalize()}: {d['treatment'][n]}")
    if not res["ambulance_rule_ambiguity"]:
        lines.append("None in this kit.")
    lines += ["", "## Judgement calls the checkers noted (not disagreements)", "",
              "Both figures agree with the engine on these; a note records a reading the sheet "
              "left to judgement. Listed for the two people to confirm together.", ""]
    for d in res["judgement_notes"]:
        lines.append(f"- `{d['claim_id']}` ({d['stratum']}, engine {d['engine']}):")
        for n in names:
            note = d["notes"][n]
            j = note.lower().find("judgement")
            lines.append(f"  - {n.capitalize()}: {note[j:] if j >= 0 else '(no judgement note)'}")
    if not res["judgement_notes"]:
        lines.append("None.")
    out_md = (results_dir(ROOT) if fake else ROOT / "reports") / "B3_handcalc.md"
    with out_md.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[:16]))


if __name__ == "__main__":
    main()
