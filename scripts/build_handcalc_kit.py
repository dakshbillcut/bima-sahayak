"""B3 step 6: the engine validation kit, tools/handcalc/ (reports/B3_design.md).

Forty test claims, stratified (14 easy, 13 medium, 13 hard), chosen with seed
20261114. For each, a printable sheet with the policy terms and the bill
exactly as the models see them, and a blank working area. **The engine's
answer is not in the kit**; the importer (scripts/import_handcalc.py) reads
it from data/benchmarks/b3/test.json.

    python scripts/build_handcalc_kit.py
"""
from __future__ import annotations

import html
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.models.deduction_a1 import describe_claim, describe_policy  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402

OUT = ROOT / "tools" / "handcalc"
SEED, QUOTA = 20261114, {"easy": 14, "medium": 13, "hard": 13}
MINUTES = {"easy": 6, "medium": 10, "hard": 15}

ORDER = """Order the engine applies (Indian TPA practice):
 1. admissibility: waiting periods and listed exclusions (if one applies, payable = 0)
 2. remove non-payable lines (marked NON-PAYABLE)
 3. room rent: excess of the charged daily rate over the eligible rate, x days
    (ICU stays use the ICU limit)
 4. proportionate deduction, if the policy says so and the room limit was breached:
    every non-exempt head other than room/ICU x (1 - eligible rate / charged rate)
 5. sub-limits, on the amount left after steps 2-4
 6. sum-insured cap: sum insured x (1 + bonus%) - amount already used this year
 7. deductible
 8. co-pay % on what remains (only above the stated age, if age-gated)
Round to paise (half up) at each step."""


def choose() -> list[dict]:
    cases = json.loads((ROOT / "data" / "benchmarks" / "b3" / "test.json").read_text("utf-8"))
    rng = random.Random(SEED)
    picked = []
    for stratum, k in QUOTA.items():
        pool = [c for c in cases if c["stratum"] == stratum]
        picked += sorted(rng.sample(pool, k), key=lambda c: c["claim_id"])
    return picked


def sheet(i: int, c: dict) -> str:
    spec = PolicySpec.model_validate(c["spec"])
    claim = ClaimInput.model_validate(c["claim"])
    text = describe_policy(spec) + "\n\n" + describe_claim(claim)
    return f"""
<section class="sheet">
  <h2>Sheet {i:02d} &middot; {html.escape(c['claim_id'])}</h2>
  <p class="meta">Expected time: about {MINUTES[c['stratum']]} minutes. Work on your own;
  do not compare with the other checker until both forms are handed in.</p>
  <pre>{html.escape(text)}</pre>
  <details open><summary>Rule order</summary><pre>{html.escape(ORDER)}</pre></details>
  <div class="work">Working</div>
  <p class="answer">Final payable (Rs): ______________________ &nbsp;&nbsp; Minutes taken: ______
  &nbsp;&nbsp; Repudiated? yes / no &nbsp;&nbsp; Ground: ____________</p>
</section>"""


def main() -> None:
    cases = choose()
    OUT.mkdir(parents=True, exist_ok=True)
    total = sum(MINUTES[c["stratum"]] for c in cases)
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hand calculation kit</title>
<style>
:root {{ --fg:#1a1a1a; --bg:#ffffff; --muted:#555; --line:#bbb; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fg:#eee; --bg:#141414; --muted:#aaa; --line:#555; }} }}
body {{ font: 15px/1.45 system-ui, sans-serif; color: var(--fg); background: var(--bg);
       max-width: 900px; margin: 0 auto; padding: 16px; }}
pre {{ white-space: pre-wrap; font: 12.5px/1.35 ui-monospace, Consolas, monospace;
      border: 1px solid var(--line); padding: 8px; overflow-x: auto; }}
.meta {{ color: var(--muted); }}
.work {{ border: 1px dashed var(--line); min-height: 320px; padding: 6px; color: var(--muted); }}
.answer {{ font-weight: 600; margin-top: 10px; }}
.sheet {{ break-before: page; margin-top: 40px; }}
@media print {{ body {{ max-width: none; }} details > summary {{ display: none; }} }}
</style></head><body>
<h1>Hand calculation kit: 40 synthetic claims</h1>
<p>Purpose: check the claims engine against two people working by hand. Each sheet has
the policy terms and the itemised bill exactly as the language models see them. Compute
what the insurer pays. <strong>The engine's answer is not in this kit.</strong></p>
<ol>
<li>Two people work <strong>independently</strong>; do not discuss sheets until both are done.</li>
<li>Print this page (each sheet starts on a new page), or work on screen with a calculator.</li>
<li>Write each answer into <code>results_form.csv</code> (one copy per person, renamed
<code>results_&lt;yourname&gt;.csv</code>): claim id, final payable in rupees (0 if repudiated),
minutes taken, and notes on anything ambiguous.</li>
<li>Hand both files back; Track B runs <code>scripts/import_handcalc.py</code>, which reports
agreement with the engine and lists every disagreement for adjudication.</li>
</ol>
<p><strong>Time estimate:</strong> about {total} minutes per person (easy about 6, medium about 10,
hard about 15 minutes a claim). Splitting it over two sittings is fine.</p>
<p>These bills are <strong>synthetic</strong>; no real person or hospital bill is involved.</p>
{''.join(sheet(i, c) for i, c in enumerate(cases, start=1))}
</body></html>"""
    (OUT / "index.html").write_text(page, encoding="utf-8")
    (OUT / "results_form.csv").write_text(
        "claim_id,final_payable_rupees,minutes,repudiated,notes\n"
        + "".join(f"{c['claim_id']},,,,\n" for c in cases), encoding="utf-8")
    (OUT / "kit.json").write_text(json.dumps(
        {"seed": SEED, "quota": QUOTA, "claim_ids": [c["claim_id"] for c in cases],
         "minutes_estimate": total}, indent=1), encoding="utf-8")
    print(f"{len(cases)} sheets, about {total} minutes per person -> {OUT}")


if __name__ == "__main__":
    main()
