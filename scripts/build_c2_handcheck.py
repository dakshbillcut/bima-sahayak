"""C2: the owner hand-checks 10 of A2's 30 synthetic "My policy" users.

    python scripts/build_c2_handcheck.py

Writes ``tools/handcheck_a2/`` (printable sheets and a results form). The
sheets carry **inputs only**: the policy's terms as parsed, the schedule and
the hospital estimate exactly as the product read them, and the answers the
user gave. Neither the product's figure nor the independent calculator's is
in the kit; ``scripts/import_c2_handcheck.py`` compares them afterwards.

**How the 10 are chosen.** The 30 users are rebuilt from A2's own seed
(``scripts/eval_a2_personal.py``), so these are the same users the evaluation
scored. Each user is tagged with the branches its three room options pass
through, read from the independent calculator's working. A greedy cover then
picks, in turn, the user that adds the most branches not yet covered (ties
broken by user id), until every branch the 30 reach is covered; the rest are
drawn with a fixed seed. Selection runs before anyone has checked anything.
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

import eval_a2_personal as a2  # noqa: E402
from bima.models.deduction_a1 import describe_policy  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402

OUT = ROOT / "tools" / "handcheck_a2"
N = 10
FILL_SEED = 20261116

#: Branch name -> how it shows in the independent calculator's working.
BRANCHES = {
    "room cap binds": "room excess",
    "proportionate deduction": "proportionate:",
    "co-pay": "co-pay",
    "deductible": "deductible",
    "waiting period": ("waiting period", "pre-existing", "specified disease"),
    "non-payable item": "non-payable",
    "sum insured runs out": "sum insured:",
    "sub-limit": "sub-limit",
}

SILENT_RULES = """A value on the schedule, or one the user told us, replaces the wording's.
The wording's "Sum insured" is a placeholder from parsing; use the schedule's.

When the schedule does not state a value and the user did not give it,
the product uses the policy wording, and so should you:
  - room limit: the wording's room rule (none if the wording states none)
  - deductible: the wording's deductible (0 if none)
  - co-pay: the wording's co-pay rule; a schedule saying "Nil" does NOT cancel
    a co-pay the wording itself imposes
  - cumulative bonus: 0 unless the schedule states an amount earned
  - waiting periods run from "continuous since" (date of first inception)"""

ORDER = """Order to apply (as the product does):
 1. waiting periods: initial, pre-existing (only if this admission is for a
    declared condition), specified diseases. If one has not been served, pays 0.
 2. remove non-payable lines (IRDAI List I, e.g. surgical gloves)
 3. room: (charged rate - eligible rate) x days, when the charged rate is higher
 4. proportionate deduction, only if the wording says so and step 3 applied:
    each non-exempt head except room x (1 - eligible / charged). Exempt heads,
    unless the wording names its own: pharmacy, consumables, implant, ambulance
 5. sub-limits that name this procedure
 6. sum insured + cumulative bonus - claims already paid this year
 7. deductible
 8. co-pay % on what remains (only above the stated age, if age-gated)
Round to paise (half up) at each step."""


def tags_of(row: dict) -> set[str]:
    text = " | ".join(" ".join(r["working"]) for r in row["rooms"])
    out = set()
    for name, needle in BRANCHES.items():
        needles = needle if isinstance(needle, tuple) else (needle,)
        if any(n in text for n in needles):
            out.add(name)
    if row["assumed"]:
        out.add("skipped field (assumption shown)")
    out.add(f"schedule layout {row['layout']}")
    return out


def choose(rows: list[dict]) -> list[dict]:
    tagged = {r["id"]: tags_of(r) for r in rows}
    reachable = set().union(*tagged.values())
    picked: list[str] = []
    covered: set[str] = set()
    while covered != reachable and len(picked) < N:
        best = max(sorted(tagged), key=lambda u: (len(tagged[u] - covered), -int(u[1:]))
                   if u not in picked else (-1, 0))
        if not tagged[best] - covered:
            break
        picked.append(best)
        covered |= tagged[best]
    rest = sorted(set(tagged) - set(picked))
    picked += random.Random(FILL_SEED).sample(rest, N - len(picked))
    by_id = {r["id"]: r for r in rows}
    return [dict(by_id[u], tags=sorted(tagged[u])) for u in sorted(picked)]


def answers_of(u: dict, row: dict) -> list[str]:
    told = [f"Claims already paid this policy year: Rs {a2.inr(u['paid'])}"]
    if "continuous_since" not in {f["field"] for f in row["schedule_fields"]}:
        told.append(f"Covered continuously since: {u['inception'].isoformat()}")
    rates = [u["quoted_rate"] / 2, u["quoted_rate"], u["quoted_rate"] * 2]
    told += [
        f"Planned admission: {u['admission'].isoformat()}, for {u['procedure']}",
        f"Expected stay: {u['days']} day(s)",
        f"Patient: the first insured person, age {u['ages'][0]}",
        "Is this admission for a declared pre-existing condition? "
        + ("yes" if u["ped"] else "no"),
        "Room options to price (rate per day): "
        + ", ".join(f"Rs {a2.inr(r)}" for r in rates),
    ]
    return told


def sheet(i: int, u: dict, row: dict, spec: PolicySpec) -> str:
    rates = [u["quoted_rate"] / 2, u["quoted_rate"], u["quoted_rate"] * 2]
    boxes = "".join(
        f"<tr><td>Rs {a2.inr(r)} a day</td><td class='blank'></td></tr>" for r in rates)
    return f"""
<section class="sheet">
  <h2>Sheet {i:02d} &middot; user {html.escape(u['id'])}</h2>
  <p class="meta">About 12 minutes. Branches this user passes through (so you know
  what to look for, not the answer): {html.escape('; '.join(row['tags']))}.</p>
  <h3>1. The policy wording, as parsed</h3>
  <pre>{html.escape(describe_policy(spec))}</pre>
  <h3>2. The user's schedule (as uploaded)</h3>
  <pre>{html.escape(row['schedule_text'])}</pre>
  <h3>3. What the user told us</h3>
  <ul>{''.join(f'<li>{html.escape(t)}</li>' for t in answers_of(u, row))}</ul>
  <h3>4. The hospital's written estimate (as uploaded)</h3>
  <pre>{html.escape(row['estimate_text'])}</pre>
  <p class="meta">The estimate's room line is at the hospital's quoted rate. For each
  room option, replace the room line with that rate x the days above; every other
  line stays as printed.</p>
  <h3>5. Your answer</h3>
  <table><tr><th>Room option</th><th>What the policy pays (Rs)</th></tr>{boxes}</table>
  <div class="work">Working</div>
  <p class="answer">Minutes taken: ______ &nbsp;&nbsp; Anything unclear: ____________________</p>
</section>"""


def main() -> None:
    users = a2.make_users(random.Random(a2.SEED))
    rows = {}
    for u, sj in users:
        rows[u["id"]] = (u, sj, a2.run_user(u, sj))
    chosen = choose([r for _, _, r in rows.values()])
    OUT.mkdir(parents=True, exist_ok=True)
    sheets = []
    for i, c in enumerate(chosen, start=1):
        u, sj, row = rows[c["id"]]
        sheets.append(sheet(i, u, c, PolicySpec.model_validate(sj)))
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>My policy hand check</title>
<style>
:root {{ --fg:#1a1a1a; --bg:#ffffff; --muted:#555; --line:#bbb; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fg:#eee; --bg:#141414; --muted:#aaa; --line:#555; }} }}
body {{ font: 15px/1.45 system-ui, sans-serif; color: var(--fg); background: var(--bg);
       max-width: 900px; margin: 0 auto; padding: 16px; }}
pre {{ white-space: pre-wrap; font: 12.5px/1.35 ui-monospace, Consolas, monospace;
      border: 1px solid var(--line); padding: 8px; overflow-x: auto; }}
table {{ border-collapse: collapse; }} td, th {{ border: 1px solid var(--line); padding: 6px 10px; }}
td.blank {{ min-width: 220px; }}
.meta {{ color: var(--muted); }}
.work {{ border: 1px dashed var(--line); min-height: 260px; padding: 6px; color: var(--muted); margin-top: 10px; }}
.answer {{ font-weight: 600; margin-top: 10px; }}
.sheet {{ break-before: page; margin-top: 40px; }}
@media print {{ body {{ max-width: none; }} }}
</style></head><body>
<h1>"My policy" hand check: 10 synthetic users</h1>
<p>Purpose: check the personalised pre-hospitalisation estimate (task A2) by hand.
Each sheet is one person: their policy wording as parsed, the schedule they uploaded,
what they told us, and the hospital's written estimate. Work out what the policy pays
for each of the three room options. <strong>Neither the product's answer nor the
second calculator's is in this kit.</strong></p>
<ol>
<li>Print this page (each sheet starts on a new page) or work on screen with a calculator.</li>
<li>Fill in <code>results_form.csv</code>: one row per user and room rate, the amount the
policy pays in rupees, minutes for the user (on its first row), and notes on anything
ambiguous.</li>
<li>Hand the file back. <code>scripts/import_c2_handcheck.py</code> compares it with the
product and lists every difference for discussion.</li>
</ol>
<p><strong>Time:</strong> about 12 minutes a user, about 2 hours in all; two sittings is fine.</p>
<p>Everything here is <strong>synthetic</strong>: the people, schedules and hospital
estimates. The policy wordings are real, as parsed.</p>
<pre>{html.escape(SILENT_RULES)}</pre>
<pre>{html.escape(ORDER)}</pre>
{''.join(sheets)}
</body></html>"""
    (OUT / "index.html").write_text(page, encoding="utf-8")
    form = "user_id,room_rate_per_day,policy_pays_rupees,minutes,notes\n"
    for c in chosen:
        u = rows[c["id"]][0]
        for r in (u["quoted_rate"] / 2, u["quoted_rate"], u["quoted_rate"] * 2):
            form += f"{c['id']},{int(r)},,,\n"
    (OUT / "results_form.csv").write_text(form, encoding="utf-8")
    (OUT / "kit.json").write_text(json.dumps(
        {"source_seed": a2.SEED, "fill_seed": FILL_SEED,
         "users": [{"id": c["id"], "branches": c["tags"]} for c in chosen],
         "minutes_estimate": 12 * len(chosen)}, indent=1), encoding="utf-8")
    covered = sorted(set().union(*(set(c["tags"]) for c in chosen)))
    print(f"{len(chosen)} sheets -> {OUT}\nbranches covered: {covered}")


if __name__ == "__main__":
    main()
