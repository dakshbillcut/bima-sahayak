"""Turn filled hand-calculation forms into the engine-agreement report (B3 step 6, C3).

    python scripts/import_handcalc.py tools/handcalc/results_daksh.csv tools/handcalc/results_amey.csv \
        --adjudication tools/term_review/adjudication_notes.json

With ``--adjudication``, the two people's joint verdicts on the judgement notes
(the ``c3`` block exported from the adjudication page: ``confirm`` keeps the
engine's figure, ``differ`` gives the figure both their notes state) are
recorded, and agreement of the engine with the *adjudicated* answer is
reported beside the agreement of each person's submitted figure. The C3
waiting-period finding (``results/b3_waitlist_medical_impact.json``, from
``scripts/b3_waitlist_medical_impact.py``) is summarised when that file exists.

Reports, per checker, agreement with the engine (within Rs 1) with Wilson
intervals; with two checkers, their agreement with each other (Wilson); and
every disagreement, person v. engine and person v. person, with both figures
and the engine's stages, for the two people to settle together. Checker names
are the file names without ``results_``.

**Minutes** are reported only as recorded. A blank is "not recorded"; it is
never filled in from the kit's printed estimates (the hub converter of
``387f786`` did that, and its median minutes were estimates, not measurements).

**Keys.** Agreement is reported against the frozen key (``payable`` in
``data/benchmarks/b3/test.json``; v1, superseded 28 Nov 2026) and against the
medical keys of ``data/benchmarks/b3/keys_v2.json`` (owner decision, 28 Nov
2026: waiting-period list, and sub-limits too, matched by cited disease group).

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
#: Version-2 keys (owner decision, 28 Nov 2026), beside the frozen ``payable``
#: of ``data/benchmarks/b3/test.json``, which stays as v1 (superseded).
KEYS_V2 = ROOT / "data" / "benchmarks" / "b3" / "keys_v2.json"
DECISION = ("\"Match the waiting-period disease list (and sub-limits) medically, using a fixed, "
            "cited synonym table, no LLM. Re-key the 5 test claims, keep the old keys and scores "
            "as superseded, and report both.\"")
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


ADJ_DATE = "28 Nov 2026"
ADJ_PROVENANCE = "Daksh and Amey, adjudication page"
_SENTENCE = re.compile(r"(?<=[.!?])['\"]?\s+(?=[A-Z])")
_PAYABLE = re.compile(r"\bpayable(?: is)? (?:Rs\.? ?)?([\d,]+\.\d{2})")


def split_note(note: str, names: list[str]) -> dict[str, str]:
    """'Daksh: ... Amey: ...' -> {name: text}; names as the checkers' file names."""
    labels = "|".join(re.escape(n.capitalize()) for n in names)
    parts = re.split(rf"(?:^|\s)({labels}):\s", note.strip())
    return {parts[i].lower(): parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}


def adjudicate_c3(path: Path, ids: list[str], test: dict, forms: dict, names: list[str]) -> dict:
    """The joint verdicts on the judgement notes, and the engine v. the adjudicated answer.

    ``confirm``: the adjudicated answer is the engine's (frozen key). ``differ``:
    the figure each person's note gives after "payable"; both must give the same
    one, or the import stops. Claims without a verdict take the two people's
    common figure (none is left unsettled if they agreed on every claim)."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    verdicts = {}
    for cid, v in doc["c3"].items():
        if cid not in test:
            sys.exit(f"adjudication names an unknown claim {cid}")
        per = split_note(v["note"], names)
        engine = Decimal(test[cid]["payable"])
        if v["verdict"] == "confirm":
            value = engine
        elif v["verdict"] == "differ":
            stated = {n: _PAYABLE.search(t) for n, t in per.items()}
            if not stated or any(m is None for m in stated.values()):
                sys.exit(f"{cid}: a 'differ' verdict needs each note to state the payable")
            figures = {Decimal(m.group(1).replace(",", "")) for m in stated.values()}
            if len(figures) != 1:
                sys.exit(f"{cid}: the two notes state different payables {sorted(figures)}")
            value = figures.pop()
        else:
            sys.exit(f"{cid}: unknown verdict {v['verdict']!r}")
        verdicts[cid] = {
            "verdict": v["verdict"], "stratum": test[cid]["stratum"], "engine": str(engine),
            "adjudicated": f"{value:.2f}",
            "quote": {n: _SENTENCE.split(t)[0] for n, t in per.items()}, "note": v["note"]}
    answer: dict[str, Decimal | None] = {}
    for i in ids:
        if i in verdicts:
            answer[i] = Decimal(verdicts[i]["adjudicated"])
            continue
        vals = [forms[n].get(i, {}).get("value") for n in names]
        same = all(x is not None for x in vals) and max(vals) - min(vals) <= TOL
        answer[i] = vals[0] if same else None
    settled = [i for i in ids if answer[i] is not None]
    agree = [i for i in settled if abs(answer[i] - Decimal(test[i]["payable"])) <= TOL]
    clean = [i for i in settled if i not in AMBULANCE_AMBIGUITY]
    clean_agree = [i for i in clean if i in agree]
    return {
        "date": ADJ_DATE, "provenance": ADJ_PROVENANCE, "source": doc.get("source"),
        "file": (path.resolve().relative_to(ROOT).as_posix() if path.resolve().is_relative_to(ROOT)
                 else path.name),
        "verdicts": verdicts,
        "counts": {k: sum(v["verdict"] == k for v in verdicts.values()) for k in ("confirm", "differ")},
        "settled": len(settled), "unsettled": [i for i in ids if answer[i] is None],
        "engine_v_adjudicated": {"n": len(settled), "agree": len(agree), "ci": ci(len(agree), len(settled)),
                                 "differ": [i for i in settled if i not in agree]},
        "engine_v_adjudicated_without_flagged": {"n": len(clean), "agree": len(clean_agree),
                                                 "ci": ci(len(clean_agree), len(clean))},
        "answers": {i: (f"{v:.2f}" if v is not None else None) for i, v in answer.items()},
        "medical_confirmations": medical_confirmations(doc, verdicts, names),
        "medical_confirmations_source": (doc.get("c3_medical") or {}).get("source")}


def medical_confirmations(doc: dict, verdicts: dict, names: list[str]) -> dict:
    """The owner's confirmations of a figure under one medical reading (``c3_medical``).

    RUN_NEXT_28NOV item 1: a claim the two people confirmed under the keyword
    sub-limit the sheet stated is confirmed at the medical figure, for that
    reading only, because both notes already give it. Each entry must name a
    v2 reading, equal the v2 key there, and be stated in every person's note;
    otherwise the import stops. The page verdict stays the answer for v1."""
    block = doc.get("c3_medical") or {}
    keys = json.loads(KEYS_V2.read_text(encoding="utf-8"))["keys"]["test"] if block else {}
    out = {}
    for cid, c in block.items():
        if cid == "source":
            continue
        if cid not in verdicts:
            sys.exit(f"c3_medical names {cid}, which has no adjudication verdict")
        if c.get("reading") not in ("v2_wait", "v2_both"):
            sys.exit(f"{cid}: c3_medical reading must be v2_wait or v2_both")
        value = Decimal(c["payable"])
        if abs(value - Decimal(keys[cid][c["reading"]])) > TOL:
            sys.exit(f"{cid}: confirmed {value} is not the {c['reading']} key {keys[cid][c['reading']]}")
        fig = f"{value:,.2f}"
        per = split_note(verdicts[cid]["note"], names)
        if set(per) != set(names) or not all(fig in t for t in per.values()):
            sys.exit(f"{cid}: every person's note must state {fig} to confirm it")
        out[cid] = {"reading": c["reading"], "payable": f"{value:.2f}", "basis": c.get("basis", ""),
                    "open": c.get("open", ""), "page_verdict": verdicts[cid]["verdict"],
                    "page_answer": verdicts[cid]["adjudicated"]}
    return out


def v2_scores(ids: list[str], forms: dict, names: list[str], adjudication: dict | None) -> dict:
    """Each person and the adjudicated answer against the version-2 keys.

    ``v2_wait``: the waiting-period list matched by cited disease group;
    ``v2_both``: sub-limits too (the engine since 28 Nov 2026). Where the
    adjudicated answer differs from a v2 key, the row says whether each
    person's note states the v2 figure (the note text is searched for it,
    written with thousands separators), so a verdict that confirmed the
    keyword reading the sheet stated is not mistaken for an arithmetic error."""
    doc = json.loads(KEYS_V2.read_text(encoding="utf-8"))
    keys = doc["keys"]["test"]
    out: dict = {"decision": DECISION, "date": "2026-11-28",
                 "keys": {"file": KEYS_V2.relative_to(ROOT).as_posix(),
                          "readings": doc["readings"]}}
    notes = (adjudication or {}).get("verdicts", {})
    for reading in ("v2_wait", "v2_both"):
        key = {i: Decimal(keys[i][reading]) for i in ids}
        cell: dict = {"moved_in_kit": [{"claim_id": i, "v1": keys[i]["v1"], reading: keys[i][reading]}
                                       for i in ids if keys[i][reading] != keys[i]["v1"]],
                      "checkers": {}}
        for n in names:
            answered = [i for i in ids if forms[n].get(i, {}).get("value") is not None]
            agree = [i for i in answered if abs(forms[n][i]["value"] - key[i]) <= TOL]
            cell["checkers"][n] = {"n": len(answered), "agree": len(agree),
                                   "ci": ci(len(agree), len(answered)),
                                   "differ": [i for i in answered if i not in agree]}
        if adjudication:
            ans = {i: Decimal(v) for i, v in adjudication["answers"].items() if v is not None}
            confirmed = []
            for i, c in (adjudication.get("medical_confirmations") or {}).items():
                if c["reading"] == reading and i in ans:
                    ans[i] = Decimal(c["payable"])
                    confirmed.append({"claim_id": i, "confirmed": c["payable"],
                                      "page_verdict": c["page_verdict"],
                                      "page_answer": c["page_answer"], "basis": c["basis"],
                                      "source": adjudication.get("medical_confirmations_source"),
                                      "open": c["open"]})
            agree = [i for i in ans if abs(ans[i] - key[i]) <= TOL]
            clean = [i for i in ans if i not in AMBULANCE_AMBIGUITY]
            differ = []
            for i in ans:
                if i in agree:
                    continue
                fig = f"{key[i]:,.2f}"
                per = split_note(notes[i]["note"], names) if i in notes else {}
                differ.append({"claim_id": i, "adjudicated": f"{ans[i]:.2f}",
                               "verdict": notes.get(i, {}).get("verdict"),
                               "engine_v1": keys[i]["v1"], f"engine_{reading}": keys[i][reading],
                               "notes_state_v2_figure": {n: fig in t for n, t in per.items()},
                               "status": ("listed for the owner and Amey to confirm (listed by the "
                                          "lead, 28 Nov 2026); the recorded verdict stands until "
                                          "they do")})
            cell["engine_v_adjudicated"] = {
                "n": len(ans), "agree": len(agree), "ci": ci(len(agree), len(ans)), "differ": differ,
                "confirmed": confirmed}
            cell["engine_v_adjudicated_without_flagged"] = {
                "n": len(clean), "agree": sum(i in agree for i in clean),
                "ci": ci(sum(i in agree for i in clean), len(clean))}
        out[reading] = cell
    return out


def render_v2(v2: dict, names: list[str]) -> list[str]:
    labels = {"v2_wait": "waiting-period list by cited disease group (sub-limits literal)",
              "v2_both": "waiting periods and sub-limits by cited disease group (the engine now)"}
    out = ["", "## Medical match (owner decision, 28 Nov 2026)", "",
           f"Owner: {v2['decision']} The engine now matches the specified-disease list and sub-limit "
           "names by a fixed table of ICD-10 (WHO 2019) disease groups "
           "(`src/bima/engine/disease_synonyms.py`). The frozen key (v1) and every figure above "
           f"against it are kept and marked **superseded**; the v2 keys are `{v2['keys']['file']}` "
           "(`scripts/b3_rekey_medical.py`). The sheets the two people worked from are unchanged: "
           "they stated the sub-limit as \"applies when the diagnosis mentions\" a word.", "",
           "| Reading | Kit claims whose key moves | "
           + " | ".join(f"{n.capitalize()} (submitted) v. engine" for n in names)
           + " | Adjudicated v. engine | Without the ambulance-rule claims |",
           "|---|---|" + "---|" * len(names) + "---|---|"]
    for r in ("v2_wait", "v2_both"):
        c = v2[r]
        moved = ", ".join(f"`{m['claim_id']}` {m['v1']} → {m[r]}" for m in c["moved_in_kit"]) or "none"
        row = [f"{r}: {labels[r]}", moved]
        row += [f"{c['checkers'][n]['agree']} / {c['checkers'][n]['n']} {c['checkers'][n]['ci']}"
                for n in names]
        e, w = c.get("engine_v_adjudicated"), c.get("engine_v_adjudicated_without_flagged")
        row += [f"**{e['agree']} / {e['n']}** {e['ci']}" if e else "n/a",
                f"{w['agree']} / {w['n']} {w['ci']}" if w else "n/a"]
        out.append("| " + " | ".join(row) + " |")
    out.append("")
    for r in ("v2_wait", "v2_both"):
        for d in (v2[r].get("engine_v_adjudicated") or {}).get("differ", []):
            said = ", ".join(f"{n.capitalize()} {'states' if v else 'does not state'} it"
                             for n, v in d["notes_state_v2_figure"].items())
            out.append(
                f"- {r}: `{d['claim_id']}`: adjudicated {d['adjudicated']} ({d['verdict']}, the "
                f"keyword reading the sheet stated) v. the engine's {d[f'engine_{r}']} (v1 "
                f"{d['engine_v1']}). The adjudicated verdict is kept as recorded. Each note's "
                f"figure under the medical reading: {said}. **Listed for the owner and Amey to "
                "confirm**: whether the claim, re-read under the medical sub-limit, is "
                f"{d[f'engine_{r}']}"
                + (" (both notes already give that figure)" if d["notes_state_v2_figure"]
                   and all(d["notes_state_v2_figure"].values()) else "") + ".")
        for c in (v2[r].get("engine_v_adjudicated") or {}).get("confirmed", []):
            out.append(
                f"- {r}: `{c['claim_id']}`: **confirmed at {Decimal(c['confirmed']):,.2f} under the "
                f"medical reading** ({c['source']}). {c['basis']} The adjudication page's verdict "
                f"({c['page_verdict']}, {Decimal(c['page_answer']):,.2f}) stays the answer under "
                f"the keyword reading the sheet stated. Open: {c['open']}")
    return out


def waitlist_finding() -> dict | None:
    """The C3 waiting-period finding, if ``scripts/b3_waitlist_medical_impact.py`` has run."""
    p = ROOT / "results" / "b3_waitlist_medical_impact.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def render_adjudication(a: dict) -> list[str]:
    c = a["counts"]
    out = ["", f"## Adjudication ({a['date']}; {a['provenance']})", "",
           f"Verdicts on the {len(a['verdicts'])} judgement notes: **{c['confirm']} confirm, "
           f"{c['differ']} differ**. Source: `{a['file']}` (\"{a['source']}\"). Each reason below is "
           "the first sentence of that person's note, verbatim; the full notes are in "
           "`results/b3_handcalc.json` → `adjudication.verdicts`.", ""]
    for cid, v in a["verdicts"].items():
        head = (f"engine {v['engine']} confirmed" if v["verdict"] == "confirm" else
                f"engine {v['engine']}, adjudicated **{v['adjudicated']}**")
        out.append(f"- `{cid}` ({v['stratum']}): **{v['verdict']}**; {head}.")
        for n, q in v["quote"].items():
            out.append(f"  - {n.capitalize()}: \"{q}\"")
    if a["unsettled"]:
        out += ["", "Unsettled (the two figures differ and no verdict): "
                + ", ".join(f"`{i}`" for i in a["unsettled"])]
    return out


def render_finding(f: dict) -> list[str]:
    """The waiting-period keyword finding, numbers from b3_waitlist_medical_impact.json."""
    hc = f["hand_check_00093"]
    s, wp = hc["steps_keyword_reading"], hc["waiting_period"]
    sets = f["sets"]
    out = ["", "## Finding (decided 28 Nov 2026): the specified-disease waiting period was matched by keyword", "",
           "Computed, before the owner's decision, by `scripts/b3_waitlist_medical_impact.py` → "
           "`results/b3_waitlist_medical_impact.json`, with the keyword engine and a draft synonym "
           "table; kept as the record of that count. The decision and the re-keying are in "
           "**Medical match** above.", "",
           "- **Engine:** `check_admissibility` (`src/bima/engine/claims.py`) applies Excl02 only when a "
           "word of the policy's `applies_to` list is a substring of the lower-cased diagnosis "
           "(`any(cond.lower() in diag for cond in wp.applies_to)`); sub-limits are matched the same way "
           "by name (step 5). **Sheet:** `describe_policy` (`src/bima/models/deduction_a1.py`) prints the "
           "list as \"specific_disease 24 months (cataract, hernia, haemorrhoids, calculus, fibroid, "
           "osteoarthritis)\", with no \"applies when the diagnosis mentions\" wording; the sub-limit "
           "lines carry that wording. So the sheet states a word test for sub-limits but not for the "
           "waiting period, and the two people read the waiting-period list as disease names.",
           f"- **`{hc['claim_id']}` both ways** (Decimal, from the stored bill and policy, not the engine; "
           f"`hand_check_00093`). Keyword reading: {s['gross']} - {s['non_payable']} non-payable = "
           f"{s['after_non_payable']}; room {s['room_rate_charged']} within the {s['room_limit_1pct_si']} "
           f"limit (no excess, no proportionate deduction); no sub-limit matches; sum insured available "
           f"{s['sum_insured_available']}; less deductible {s['deductible']} = **{s['payable']}**, the "
           f"frozen key. Medical reading: {wp['served']} of {wp['months']} months served "
           f"({wp['inception']} to {wp['admission']}); '{hc['diagnosis']}' is in the listed group "
           f"{wp['medical_match']} (synonym {wp['synonym_used']}), so Excl02 applies: **"
           f"{hc['medical_reading_payable']}**."
           + (f" ({hc['note_ambulance'][0].upper()}{hc['note_ambulance'][1:]}.)" if hc["note_ambulance"] else ""),
           "- **Synonym table** (explicit, in the script): "
           + "; ".join(f"{g}: {', '.join(v[1:])}" for g, v in f["synonyms"].items()) + ".",
           "", "| Set | Cases | Diagnosis medically in a listed group, missed by keyword: waiting-period "
           "list / sub-limit list / either | Keys that would move: waiting period only (all to "
           "repudiation) / sub-limit only / both |", "|---|---|---|---|"]
    for name, v in sets.items():
        g, m = v["diagnosis_medically_in_listed_group_not_keyword"], v["would_move"]
        out.append(f"| {name} | {v['cases']} | {g['waiting_period_list']} / {g['sub_limit_list']} / "
                   f"{g['either']} | {m['wait_only']} ({v['would_move_to_repudiation_by_wait']}) / "
                   f"{m['sub_only']} / {m['both']} |")
    diags = sorted({d for v in sets.values()
                    for d in v["diagnosis_medically_in_listed_group_not_keyword"]["by_diagnosis"]})
    wait_moved = {n: [x for x in v["moved"] if x["medical_wait_only"] != x["engine_now"]]
                  for n, v in sets.items()}
    flagged = all("calculus" in x["answer_key_audit_flags"] for n, v in sets.items() if n != "b7_cases"
                  for x in v["moved"])
    kit_w = [x["claim_id"] for v in wait_moved.values() for x in v if x["in_handcalc_kit"]]
    kit_s = [x["claim_id"] for v in sets.values() for x in v["moved"]
             if x["in_handcalc_kit"] and x["medical_sub_only"] != x["engine_now"]]
    out += ["",
            f"- Diagnoses affected: {', '.join(diags) or 'none'} (the generator's 15 diagnoses; the others "
            "already contain a listed word or are in no listed group).",
            "- Waiting period alone would re-key: "
            + "; ".join(f"{n} {', '.join(x['claim_id'] for x in v) or 'none'}" for n, v in wait_moved.items())
            + ".",
            f"- Every B3 case that would move already carries the answer-key audit's `calculus` flag "
            f"(`results/b3_answer_key_audit.json`): {'yes' if flagged else 'no'}. So the B3 headline "
            "scores reported *excluding flagged cases* would not change; the all-case scores would be "
            "re-keyed on the cases above (per-model effect, all three readings: "
            "`results/b3_rescore_medical.json`, `scripts/rescore_b3_medical.py`).",
            f"- Hand-calc kit: the waiting-period reading moves {', '.join(kit_w) or 'none'} (engine v. "
            "adjudicated answer would become 40 / 40); the sub-limit reading would move "
            f"{', '.join(kit_s) or 'none'}, which the two people confirmed under the keyword test because "
            "the sub-limit line states it.",
            "- Product path: real wordings record synonyms for the list (`SPECIFIED_VOCAB` in "
            "`src/bima/parsing/wording_spec.py`: 'gall bladder', 'gallstone', 'cholecyst', 'biliary'); "
            "until 28 Nov the engine tested them as substrings of the diagnosis, so a diagnosis written "
            "'Cholelithiasis' was not caught there either (since 28 Nov each of these words covers "
            "K80 Cholelithiasis by the cited table); the A2 estimate matches the procedure name "
            "(e.g. 'Laparoscopic cholecystectomy' contains 'cholecyst').",
            "- **Decided (owner, 28 Nov 2026):** match medically, waiting periods and sub-limits, with "
            "a fixed cited table (ICD-10 WHO 2019, `src/bima/engine/disease_synonyms.py`, which "
            "replaces the draft table above); the engine now does, the keys above are re-keyed in "
            "`data/benchmarks/b3/keys_v2.json`, and the sheet says both lines match by cited disease "
            "group."]
    return out


def main() -> None:
    args = sys.argv[1:]
    adj_path = None
    if "--adjudication" in args:
        k = args.index("--adjudication")
        if k + 1 >= len(args):
            sys.exit("--adjudication needs a file")
        adj_path = Path(args[k + 1])
        args = args[:k] + args[k + 2:]
    files = [Path(p) for p in args]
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
    res["adjudication"] = adjudicate_c3(adj_path, ids, test, forms, names) if adj_path else None
    res["v2"] = v2_scores(ids, forms, names, res["adjudication"]) if KEYS_V2.exists() else None
    finding = waitlist_finding() if adj_path else None
    res.update(kit="handcalc", replaces=REPLACES["handcalc"], fake_input=fake)
    write_json(results_dir(ROOT) / "b3_handcalc.json", res, script=__file__,
               inputs=[*files, ROOT / "data" / "benchmarks" / "b3" / "test.json",
                       *([adj_path] if adj_path else [])])

    title = {1: "one person", 2: "two people"}[len(names)]
    lines = [f"# B3 / C3: engine v. {title} working by hand", "",
             f"{len(ids)} synthetic test claims (kit seed {kit['seed']}). "
             "Agreement = within Rs 1 of the engine. Synthetic bills only.", "", PROVENANCE, "",
             "| Checker | Answered | Agree with engine (frozen key v1, superseded 28 Nov), all | Wilson 95% | "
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
    if res["adjudication"]:
        a = res["adjudication"]
        e, w = a["engine_v_adjudicated"], a["engine_v_adjudicated_without_flagged"]
        lines += ["", f"**After adjudication ({a['date']}; {a['provenance']}): the engine agrees with "
                  f"the adjudicated answer on {e['agree']} of {e['n']}** (Wilson 95% {e['ci']}); "
                  f"without the ambulance-rule claims {w['agree']} of {w['n']} (Wilson 95% {w['ci']}). "
                  f"Differs: {', '.join(f'`{i}`' for i in e['differ']) or 'none'}. The table above is "
                  "each person's submitted figure, before adjudication. These figures are against "
                  "the frozen key (v1, superseded 28 Nov 2026); against the medical keys see "
                  "**Medical match** below."]
    if res["v2"]:
        lines += render_v2(res["v2"], names)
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
    adj = res["adjudication"]
    lines += ["", "## Judgement calls the checkers noted (not disagreements)", "",
              "Both figures agree with the engine on these; a note records a reading the sheet "
              "left to judgement. "
              + (f"Settled together on {adj['date']}: see **Adjudication** below." if adj else
                 "Listed for the two people to confirm together."), ""]
    for d in res["judgement_notes"]:
        lines.append(f"- `{d['claim_id']}` ({d['stratum']}, engine {d['engine']}):")
        for n in names:
            note = d["notes"][n]
            j = note.lower().find("judgement")
            lines.append(f"  - {n.capitalize()}: {note[j:] if j >= 0 else '(no judgement note)'}")
    if not res["judgement_notes"]:
        lines.append("None.")
    if adj:
        lines += render_adjudication(adj)
    if finding:
        lines += render_finding(finding)
    out_md = (results_dir(ROOT) if fake else ROOT / "reports") / "B3_handcalc.md"
    with out_md.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[:16]))


if __name__ == "__main__":
    main()
