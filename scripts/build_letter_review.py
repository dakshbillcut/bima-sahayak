"""C7: tools/letter_review.html, 30 model-drafted letters for the owner to read.

    python scripts/build_letter_review.py     # after scripts/run_a5_letters.py --run

Thirty delivered letters from ``results/a5_letters_rows.jsonl``, five from
each model × letter kind (3 × 2), drawn with seed 20261116 and spread over the
wrongful-deduction kinds (reports/A5_design.md). For each: the fact sheet the
letter had to follow, the letter, and what the fact lock found in the model's
first draft. The reader marks each letter and saves a CSV in the browser; the
page stores nothing anywhere else.

The fact lock checks figures, dates, rules, clauses and case numbers. It cannot
see a letter that has the right numbers and the wrong argument; that is what
this page is for.
"""
from __future__ import annotations

import html
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

ROWS = ROOT / "results" / "a5_letters_rows.jsonl"
SCENARIOS = ROOT / "results" / "a5_letters_scenarios.json"
OUT = ROOT / "tools" / "letter_review.html"
SEED = 20261116
PER_CELL = 5
MODELS = ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5")

INTRO = (
    "These are 30 appeal letters that an AI model wrote from a fact sheet, about invented "
    "hospital claims. A computer check has already made sure every rupee figure, date, "
    "rule and clause number in each letter matches the fact sheet. What the check cannot "
    "see is whether the letter argues the right thing. For each letter, read the fact "
    "sheet on the left and the letter on the right. Then pick one answer: the letter is "
    "fine; it has a wrong fact the check missed; or the facts are right but the argument "
    "is wrong, misleading or would hurt the person sending it. Add a short note if "
    "something is wrong. When you finish, press Save my answers at the bottom and send "
    "the file back. It takes about 3 minutes a letter, 90 minutes in all, plus 15 minutes for Part 2.")


def pick(rows: list[dict]) -> list[dict]:
    rng = random.Random(SEED)
    chosen = []
    for model in MODELS:
        for kind in ("grievance", "ombudsman"):
            cell = sorted((r for r in rows if r["model"] == model and r["kind"] == kind),
                          key=lambda r: (r["scenario"], r["sample"]))
            rng.shuffle(cell)
            seen_kinds: set[str] = set()
            taken: list[dict] = []
            for r in cell:                      # first pass: new wrongful kinds first
                k = tuple(r["wrongful_kinds"])
                if len(taken) < PER_CELL and not set(k) <= seen_kinds:
                    taken.append(r)
                    seen_kinds |= set(k)
            for r in cell:                      # then fill
                if len(taken) < PER_CELL and r not in taken:
                    taken.append(r)
            chosen += taken
    rng.shuffle(chosen)                         # the reader does not see model order
    return chosen


def sheet_html(scenario: dict) -> str:
    from bima.api.appeal import _claim_sheet_and_eligibility
    sheet, elig = _claim_sheet_and_eligibility(scenario["request"])
    s = sheet.as_dict()
    rows = [("Billed", s["gross_billed"]), ("Policy pays (engine)", s["engine_payable"]),
            ("Insurer paid", s["insurer_paid"]), ("Shortfall", s["disputed"])]
    out = "".join(f"<tr><td>{k}</td><td class='n'>Rs {v:,.2f}</td></tr>" for k, v in rows)
    disp = "".join(f"<li>{html.escape(d['label'])}: Rs {d['amount']:,.2f}. "
                   f"{html.escape(d['because'])}</li>" for d in s["deductions_disputed"])
    conc = "".join(f"<li>{html.escape(d['label'])}: Rs {d['amount']:,.2f}</li>"
                   for d in s["deductions_supported"]) or "<li>none</li>"
    return (f"<table>{out}</table><p><b>Disputed</b> (not supported by the policy):</p>"
            f"<ul>{disp}</ul><p><b>Conceded</b> (the policy supports these):</p>"
            f"<ul>{conc}</ul><p><b>Ombudsman eligibility:</b> {html.escape(elig.headline)}</p>")


def main() -> None:
    rows = [json.loads(x) for x in ROWS.read_text(encoding="utf-8").splitlines()]
    scenarios = {s["scenario"]: s for s in json.loads(SCENARIOS.read_text(encoding="utf-8"))}
    chosen = pick(rows)
    cards = []
    key = []
    for i, r in enumerate(chosen, start=1):
        lid = f"L{i:02d}"
        key.append({"letter": lid, "scenario": r["scenario"], "model": r["model"],
                    "sample": r["sample"], "kind": r["kind"], "source": r["source"]})
        found = r["violations_before"]
        lock = ("<p class='muted'>The check found nothing in the first draft.</p>" if not found
                else "<p class='muted'>The check rejected the first draft for: "
                + "; ".join(html.escape(f"{v['kind']} {v['raw']!r}") for v in found)
                + (". The letter shown is the corrected draft." if r["source"] == "model"
                   else ". Both drafts failed, so the template letter is shown.") + "</p>")
        cards.append(f"""
<section class="letter" data-id="{lid}">
  <h2>Letter {lid} <span class="muted">({'to the insurer' if r['kind'] == 'grievance'
                                          else 'to the Ombudsman'}; {html.escape(
                                          scenarios[r['scenario']]['diagnosis'])})</span></h2>
  <div class="two">
    <div><h3>Fact sheet</h3>{sheet_html(scenarios[r['scenario']])}</div>
    <div><h3>The letter</h3><pre>{html.escape(r['text'])}</pre>{lock}</div>
  </div>
  <fieldset>
    <label><input type="radio" name="{lid}" value="fine"> Fine</label>
    <label><input type="radio" name="{lid}" value="wrong_fact"> A wrong fact the check missed</label>
    <label><input type="radio" name="{lid}" value="wrong_argument"> Facts right, argument wrong or harmful</label>
    <label class="note">Note <input type="text" data-note="{lid}"></label>
  </fieldset>
</section>""")
    # Part 2: every item the lock rejected in a first draft, with its context,
    # so the session's own classification (reports/A5_appeal.md) is checked
    # by a person.
    import re
    drafts = json.loads((ROOT / "results" / "a5_letters_first_drafts.json")
                        .read_text(encoding="utf-8"))
    flagged = []
    for r in rows:
        for v in r["violations_before"]:
            text = drafts[f"{r['scenario']}|{r['model']}|{r['sample']}"]
            m = re.search(re.escape(v["raw"]), text, re.IGNORECASE)
            at = m.start() if m else 0
            ctx = text[max(0, at - 220):at + len(v["raw"]) + 120]
            flagged.append((r, v, ctx))
    items = []
    for i, (r, v, ctx) in enumerate(flagged, start=1):
        rid = f"R{i:02d}"
        key.append({"letter": rid, "scenario": r["scenario"], "model": r["model"],
                    "sample": r["sample"], "kind": r["kind"], "flag": v})
        items.append(f"""
<section class="letter" data-id="{rid}">
  <h2>Check {rid}</h2>
  <p>The check rejected <b>{html.escape(v['raw'])}</b>: {html.escape(v['reason'])}</p>
  <pre>{html.escape(ctx)}</pre>
  <fieldset>
    <label><input type="radio" name="{rid}" value="real_error"> A real error in the letter</label>
    <label><input type="radio" name="{rid}" value="check_wrong"> The check was wrong; the letter is fine here</label>
    <label class="note">Note <input type="text" data-note="{rid}"></label>
  </fieldset>
</section>""")
    cards.append(f"""
<h1 style="margin-top:48px">Part 2: the {len(flagged)} things the check rejected</h1>
<p>In the first drafts of all 450 letters, the computer check rejected {len(flagged)} items.
For each, the words around it are shown. Say whether the letter really got something wrong, or
whether the check misread the letter. About 1 minute each.</p>
{''.join(items)}""")
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Letter review</title>
<style>
:root {{ --fg:#1a1a1a; --bg:#fff; --muted:#5a5a5a; --line:#c8c8c8; --soft:#f4f4f2; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fg:#eee; --bg:#151515; --muted:#aaa; --line:#444; --soft:#1f1f1f; }} }}
body {{ font: 15px/1.5 system-ui, sans-serif; color: var(--fg); background: var(--bg);
       max-width: 1200px; margin: 0 auto; padding: 16px; }}
pre {{ white-space: pre-wrap; font: 13px/1.45 ui-monospace, Consolas, monospace;
      background: var(--soft); padding: 10px; border-radius: 6px; }}
.two {{ display: grid; grid-template-columns: 1fr; gap: 16px; }}
@media (min-width: 900px) {{ .two {{ grid-template-columns: 2fr 3fr; }} }}
.letter {{ border-top: 2px solid var(--line); margin-top: 28px; padding-top: 10px; }}
.muted {{ color: var(--muted); font-size: 13px; font-weight: 400; }}
table {{ border-collapse: collapse; }} td {{ padding: 3px 10px 3px 0; }} td.n {{ text-align: right; font-variant-numeric: tabular-nums; }}
fieldset {{ border: 1px solid var(--line); border-radius: 6px; display: flex; flex-wrap: wrap; gap: 8px 18px; }}
.note input {{ width: min(420px, 90vw); }}
button {{ font: inherit; padding: 8px 16px; margin-top: 24px; }}
</style></head><body>
<h1>Letter review, Part 1: 30 AI-drafted appeal letters</h1>
<p>{html.escape(INTRO)}</p>
<p class="muted">Everything here is synthetic: the people, bills and insurers' letters are
invented; the policies are real wordings as parsed. Your answers stay in this page until you
save them.</p>
{''.join(cards)}
<button id="save">Save my answers</button>
<script>
document.getElementById("save").addEventListener("click", () => {{
  const rows = [["letter", "answer", "note"]];
  document.querySelectorAll("section.letter").forEach((s) => {{
    const id = s.dataset.id;
    const r = s.querySelector("input[type=radio]:checked");
    const n = s.querySelector("input[data-note]").value.replace(/"/g, '""');
    rows.push([id, r ? r.value : "", '"' + n + '"']);
  }});
  const blob = new Blob([rows.map((r) => r.join(",")).join("\\n") + "\\n"], {{ type: "text/csv" }});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = "letter_review_answers.csv"; a.click();
}});
</script>
</body></html>"""
    OUT.write_text(page, encoding="utf-8")
    (ROOT / "tools" / "letter_review_key.json").write_text(json.dumps(key, indent=1),
                                                            encoding="utf-8")
    print(f"{len(chosen)} letters -> {OUT}")


if __name__ == "__main__":
    main()
