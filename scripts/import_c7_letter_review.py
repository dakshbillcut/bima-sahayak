"""C7: import the owner's reading of 30 model letters and the lock's 15 rejections.

    python scripts/import_c7_letter_review.py tools/letter_review_answers_daksh.csv

Joins the export of the record page ("Bima Sahayak Hand Checks", artifact
4pT9833wD9sJ1ZycruZdGJ) with ``tools/letter_review_key.json`` (which model
wrote which letter; never shown on the page) and the delivered texts in
``results/a5_letters_rows.jsonl``, and writes:

* **Part 1**: the 30 letters, fine / wrong argument / wrong fact, overall and
  per model and letter kind (Wilson 95%), with every per-letter note.
* **The two recurring faults**, tagged from the owner's notes (a keyword rule,
  stated below) and, separately, found by the deterministic check
  ``bima.appeal.argument`` run on the same 30 texts. The check was written
  from these notes, so its agreement with them is a consistency check, not a
  held-out measurement.
* **Part 2**: the 15 first-draft items the fact lock rejected, real error v.
  the lock's mistake, beside the session's own earlier reading
  (``reports/A5_appeal.md`` section 4.1: 2 model errors, 13 lock errors).

Writes ``results/c7_letter_review.json`` and ``reports/A5_letter_review.md``.
Synthetic claims only; the policies are real wordings as parsed.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from bima.eval.kits import guard_fake, results_dir  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

KEY = ROOT / "tools" / "letter_review_key.json"
ROWS = ROOT / "results" / "a5_letters_rows.jsonl"
SCENARIOS = ROOT / "results" / "a5_letters_scenarios.json"
MODELS = ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5")
VERDICTS = ("fine", "wrong_argument", "wrong_fact")

#: The session's reading of Part 2 before the owner's (reports/A5_appeal.md
#: section 4.1, rows 1 and 2): these two were called model errors, the other
#: 13 lock errors.
SESSION_MODEL_ERRORS = ("R01", "R03")

PROVENANCE = (
    "Read by hand by Daksh on the record page \"Bima Sahayak Hand Checks\" (artifact "
    "4pT9833wD9sJ1ZycruZdGJ); owner's statement of 26 Nov 2026 (lead prompt L2): \"All "
    "annotation, mine and Amey's, was done manually and then uploaded through a script.\" "
    "One reader for C7. Minutes were not recorded.")

#: How a note is tagged with each fault (only for letters not marked fine).
FAULT_RULES = {
    "copay_unexplained": "the note says 'unexplained' and names the co-pay, and does not say "
                         "the unexplained part is genuine",
    "engine_as_insurer": "the note mentions the engine or the trace",
}


def ci(k: int, n: int) -> dict:
    iv = wilson(k, n) if n else None
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None,
            "ci95": [round(iv.lo, 4), round(iv.hi, 4)] if iv else None}


def note_faults(verdict: str, note: str) -> list[str]:
    if verdict == "fine":
        return []
    low = note.lower()
    out = []
    if ("unexplained" in low and re.search(r"co-?pay", low)
            and not re.search(r"genuine|really is unexplained", low)):
        out.append("copay_unexplained")
    if re.search(r"\bengine\b|\btrace\b", low):
        out.append("engine_as_insurer")
    return out


def read(path: Path) -> dict[str, dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return {r["letter"].strip(): {"answer": (r.get("answer") or "").strip(),
                                      "note": (r.get("note") or "").strip()}
                for r in csv.DictReader(fh)}


def sheet_or_none(scenario: dict):
    """The scenario's fact sheet under the current specs, or None with the reason.

    Four of the 50 scenarios are now repudiated under Excl02 (specified-disease
    waiting period) since the specs gained those lists (1bce868); their claim
    path offers no appeal."""
    from bima.api.adjudication import BadRequest
    from bima.api.appeal import _claim_sheet_and_eligibility
    try:
        return _claim_sheet_and_eligibility(scenario["request"]), None
    except BadRequest as exc:
        return None, str(exc)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1])
    fake = guard_fake(ROOT, path)
    from bima.appeal import argument

    answers = read(path)
    key = {k["letter"]: k for k in json.loads(KEY.read_text(encoding="utf-8"))}
    rows = {(r["scenario"], r["model"], r["sample"]): r
            for r in map(json.loads, ROWS.read_text(encoding="utf-8").splitlines())}
    scenarios = {s["scenario"]: s for s in json.loads(SCENARIOS.read_text(encoding="utf-8"))}
    missing = sorted(set(key) - set(answers))
    if missing:
        sys.exit(f"no answer for {missing}")

    letters, flags = [], []
    for lid, k in sorted(key.items()):
        a = answers[lid]
        if lid.startswith("L"):
            row = rows[(k["scenario"], k["model"], k["sample"])]
            got, why = sheet_or_none(scenarios[k["scenario"]])
            sheet = got[0] if got else None
            found = argument.check(row["text"], sheet)
            letters.append({
                "letter": lid, "scenario": k["scenario"], "model": k["model"],
                "sample": k["sample"], "kind": k["kind"], "source": k["source"],
                "verdict": a["answer"], "note": a["note"],
                "faults_in_note": note_faults(a["answer"], a["note"]),
                "faults_found_by_check": sorted({v.kind for v in found}),
                "check_findings": [v.as_dict() for v in found],
                "sheet_now": "available" if sheet else f"unavailable: {why}"})
        else:
            flags.append({
                "item": lid, "scenario": k["scenario"], "model": k["model"],
                "sample": k["sample"], "kind": k["kind"], "flag": k["flag"],
                "verdict": a["answer"], "note": a["note"],
                "session_reading": ("model error" if lid in SESSION_MODEL_ERRORS
                                    else "lock error")})
    bad = [x for x in letters if x["verdict"] not in VERDICTS]
    if bad:
        sys.exit(f"unknown verdicts: {[(x['letter'], x['verdict']) for x in bad]}")

    n = len(letters)
    part1 = {v: ci(sum(x["verdict"] == v for x in letters), n) for v in VERDICTS}
    by_model = {m: {v: sum(x["verdict"] == v for x in letters if x["model"] == m)
                    for v in VERDICTS} | {"n": sum(x["model"] == m for x in letters)}
                for m in MODELS}
    by_kind = {kd: {v: sum(x["verdict"] == v for x in letters if x["kind"] == kd)
                    for v in VERDICTS} | {"n": sum(x["kind"] == kd for x in letters)}
               for kd in ("grievance", "ombudsman")}

    def fault_table(field: str) -> dict:
        out = {}
        for f in ("copay_unexplained", "engine_as_insurer"):
            kinds = {f} if f == "copay_unexplained" else {"engine_as_insurer", "engine_named"}
            hit = [x["letter"] for x in letters if kinds & set(x[field])]
            out[f] = {"letters": hit, **ci(len(hit), n)}
        both = [x["letter"] for x in letters
                if (set(x[field]) & {"copay_unexplained", "engine_as_insurer", "engine_named"})]
        out["either"] = {"letters": both, **ci(len(both), n)}
        return out

    in_notes = fault_table("faults_in_note")
    by_check = fault_table("faults_found_by_check")
    agreement = {}
    for f in ("copay_unexplained", "engine_as_insurer"):
        a, b = set(in_notes[f]["letters"]), set(by_check[f]["letters"])
        agreement[f] = {"both": sorted(a & b), "note_only": sorted(a - b),
                        "check_only": sorted(b - a)}

    real = [x for x in flags if x["verdict"] == "real_error"]
    part2 = {
        "n": len(flags),
        "real_error": ci(len(real), len(flags)),
        "check_wrong": ci(sum(x["verdict"] == "check_wrong" for x in flags), len(flags)),
        "real_error_items": [x["item"] for x in real],
        "session_reading": {"model_errors": list(SESSION_MODEL_ERRORS),
                            "lock_errors": len(flags) - len(SESSION_MODEL_ERRORS)},
        "owner_differs_from_session_on": [
            x["item"] for x in flags
            if (x["verdict"] == "real_error") != (x["item"] in SESSION_MODEL_ERRORS)],
        "per_model_real_errors_in_150_first_drafts": {
            m: sum(x["model"] == m for x in real) for m in MODELS},
        "by_flag_kind": dict(Counter((x["flag"]["kind"], x["verdict"]) for x in flags).most_common()),
    }
    part2["by_flag_kind"] = {f"{k[0]}:{k[1]}": v for k, v in part2["by_flag_kind"].items()}

    res = {"kit": "c7_letter_review", "provenance": PROVENANCE, "fake_input": fake,
           "answers_file": path.name, "part1": part1, "part1_by_model": by_model,
           "part1_by_kind": by_kind, "faults_in_notes": in_notes,
           "fault_rules_for_notes": FAULT_RULES, "faults_found_by_check": by_check,
           "note_v_check": agreement, "part2": part2, "letters": letters, "flags": flags}
    out = results_dir(ROOT) / "c7_letter_review.json"
    write_json(out, res, script=__file__, inputs=[path, KEY, ROWS, SCENARIOS])
    report = (results_dir(ROOT) if fake else ROOT / "reports") / "A5_letter_review.md"
    report.write_bytes(render(res).encode("utf-8"))
    print(json.dumps({"part1": {v: part1[v]["k"] for v in VERDICTS},
                      "part2": {"real_error": part2["real_error"]["k"],
                                "check_wrong": part2["check_wrong"]["k"]}}, indent=1))


def _short(m: str) -> str:
    return m.replace("claude-", "").replace("-5-5", " 5.5").capitalize()


def render(res: dict) -> str:
    p1, p2 = res["part1"], res["part2"]
    L = ["# A5 / C7: the owner's reading of 30 model letters", "",
         "Generated by `python scripts/import_c7_letter_review.py "
         f"tools/{res['answers_file']}`; numbers in `results/c7_letter_review.json`. "
         "Synthetic claims; real policy wordings as parsed. The letters were drafted in the "
         "450-letter run (`reports/A5_appeal.md` section 4) and picked for the page by "
         "`scripts/build_letter_review.py` (5 per model and letter kind, seed 20261116).", "",
         res["provenance"], "", "## Part 1: 30 delivered letters", "",
         "| Verdict | Letters | Wilson 95% |", "|---|---|---|"]
    for v in VERDICTS:
        L.append(f"| {v.replace('_', ' ')} | {p1[v]['k']} / {p1[v]['n']} | {p1[v]['ci95']} |")
    L += ["", "| Model | Fine | Wrong argument | Wrong fact | n |", "|---|---|---|---|---|"]
    for m, d in res["part1_by_model"].items():
        L.append(f"| {_short(m)} | {d['fine']} | {d['wrong_argument']} | {d['wrong_fact']} | {d['n']} |")
    L += ["", "| Letter kind | Fine | Wrong argument | Wrong fact | n |", "|---|---|---|---|---|"]
    for kd, d in res["part1_by_kind"].items():
        L.append(f"| {kd} | {d['fine']} | {d['wrong_argument']} | {d['wrong_fact']} | {d['n']} |")
    L += ["", "Every letter here passed the fact lock: the figures, dates and references are on "
          "the fact sheet. What the reading found is what the lock cannot see.", "",
          "## The two recurring faults", "",
          "Tagged from the owner's notes (" + "; ".join(f"`{k}`: {v}" for k, v in
                                                       res["fault_rules_for_notes"].items())
          + "), and found by the deterministic check `bima.appeal.argument` on the same texts "
          "(written from these notes: a consistency check, not a held-out measurement).", "",
          "| Fault | In the owner's notes | Found by the check |", "|---|---|---|"]
    for f, label in (("copay_unexplained", "10% co-pay share called unexplained"),
                     ("engine_as_insurer", "product's engine figure given to the insurer, or "
                                           "the engine/trace named"),
                     ("either", "either")):
        a, b = res["faults_in_notes"][f], res["faults_found_by_check"][f]
        L.append(f"| {label} | {a['k']} ({', '.join(a['letters'])}) | "
                 f"{b['k']} ({', '.join(b['letters'])}) |")
    for f, d in res["note_v_check"].items():
        if d["note_only"] or d["check_only"]:
            L.append(f"\n`{f}`: in the notes only {d['note_only'] or 'none'}; "
                     f"found by the check only {d['check_only'] or 'none'}.")
    L += ["", "## Per-letter notes", "",
          "| Letter | Model | Kind | Scenario | Verdict | Owner's note | Check finds |",
          "|---|---|---|---|---|---|---|"]
    for x in res["letters"]:
        note = x["note"].replace("|", "/")
        L.append(f"| {x['letter']} | {_short(x['model'])} | {x['kind']} | {x['scenario']} | "
                 f"{x['verdict'].replace('_', ' ')} | {note} | "
                 f"{', '.join(x['faults_found_by_check']) or '-'} |")
    L += ["", "## Part 2: the 15 items the lock rejected in the 450 first drafts", "",
          f"Owner: **{p2['real_error']['k']} real error, {p2['check_wrong']['k']} the lock's "
          f"mistakes** (real error {p2['real_error']['k']}/{p2['n']}, Wilson "
          f"{p2['real_error']['ci95']}). The session's own earlier reading "
          f"(`reports/A5_appeal.md` 4.1) was {len(p2['session_reading']['model_errors'])} model "
          f"errors v. {p2['session_reading']['lock_errors']} lock errors; the owner differs on "
          f"{', '.join(p2['owner_differs_from_session_on']) or 'none'}.", "",
          "Real errors per model in its 150 first drafts: "
          + ", ".join(f"{_short(m)} {k}" for m, k in
                      p2["per_model_real_errors_in_150_first_drafts"].items()) + ".", "",
          "| Item | Model | Flagged | Owner | Session | Owner's note |", "|---|---|---|---|---|---|"]
    for x in res["flags"]:
        raw = x["flag"]["raw"].replace("\n", "\\n")
        L.append(f"| {x['item']} | {_short(x['model'])} | {x['flag']['kind']} `{raw}` | "
                 f"{x['verdict'].replace('_', ' ')} | {x['session_reading']} | "
                 f"{x['note'].replace('|', '/')} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
