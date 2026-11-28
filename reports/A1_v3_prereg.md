# A1 v3: pre-registration of a fresh orchestrator test

Written 28 Nov 2026 on branch `lead/a1-v3sets` (from `lead/a1fix` at `667fd6a`),
**before any call (free or paid) on the v3 sets.** It follows the v2
pre-registration (`reports/A1_v2_prereg.md`) except where this file says
otherwise. Everything is synthetic: generated dialogues and written questions
on the 110 parsed standalone hospitalisation wordings. No personal data.

A change to anything below after a run starts is an amendment, committed
separately with the reason, and the first numbers are still reported.

## 1. Why a new test

On the v2 test Haiku 5.5 failed P3 (slots 0.914), P4 (task success 38/50) and
P7 restated (scenario 112/150) (`reports/A1_advisor.md` section 6.5). The causes
were a member's sex given only by a relation word or Hindi grammar (P3, P4) and
typed scenario questions answered with a request for one input (P7). Fixes for
both (a deterministic sex fill; a scenario-question rule) are being written on
other branches **after reading the v2 results**, so the v2 sets are now
development data for them. This test uses new sets, built by an agent that has
not read those branches, and they are kept from the agents writing the fixes.

## 2. Test sets (committed with this file, hashed)

| Set | File | n | sha256 of the items |
|---|---|---|---|
| Dialogues | `data/benchmarks/a1_v3/a1_dialogues.json` | 50 (25 English, 25 Hindi/Hinglish: 13 Devanagari, 12 Hinglish; 199 turns, 19 explainer turns; 184 scored slots; 105 members) | `1a3c1d729b562466ed1fce63ef6c4fbabe5825a14f50635a2230fc7dc44da798` |
| Explainer questions | `data/benchmarks/a1_v3/a1_explainer_questions.json` | 500: v2's 350 mix (200 field, 50 Hindi, 50 scenario, 50 unanswerable) plus 150 extra scenario; seed 20261130 | `67a5f4afaea943a19c0803af29a9b64b88fff18ad08f23cf6a95e719c63e0a8f` |

The hash is `make_a1_step5_sets.sha256` of the file's `dialogues` / `items`
list (sorted-key JSON), as in step 5 and v2. `scripts/eval_a1_v2.py --set v3`
refuses to run or score if either hash differs (`check_v3_sets`), and
`tests/test_a1_v3_sets.py` checks the hashes, that the sets regenerate
identically, and that the v2 configuration is unchanged.

**Dialogues** (`scripts/a1_v3_dialogues.py`, seed 20261130, called by
`scripts/make_a1_v3_sets.py`). Step 5 and v2 were written by hand; v3 is drawn
by a seeded generator in the same row format, so the truth is the generator's
structured input, not a reading of the text (and not a model):

* A household is drawn as (relation, age) pairs (single, couple, couple with
  1-3 children, parents or in-laws, user with a parent, single parent, couple
  with a parent, or one relative: grandparent, sibling, uncle/aunt,
  nephew/niece, adult child). Each member is rendered by a phrase from a table
  that records whether and how it states the sex. A member's sex is in
  `expected` only when its phrase states it; ambiguous phrases ("me",
  "partner", "जीवनसाथी", "बच्चा") leave it out, so it is never scored.
* Of the 105 members, the sex is stated by **a relation word for 56**
  (wife, son, grandmother, uncle, niece, दादी, चाचा, bhai, saas ...), **by Hindi
  grammar for 7** ("मैं 23 साल का हूँ", "main 30 saal ki hoon"), **explicitly for
  17** ("a woman of 30", "myself (43, female)", "a boy aged 11", "लड़की",
  "महिला"), and **not at all for 25**.
* The sum insured (2 lakh to 1 crore; digits, number words, Hindi words) and
  0-3 optional slots (room rate, price level, criterion, restoration, rural
  sector, plans for a child), each in a full sentence, so no answer depends on
  the order the system asks; ages are attached to their member in the same
  phrase. 19 dialogues have an explainer turn on one of six policies used in
  neither step 5 nor v2. Every dialogue ends on an advisor turn after members
  and sum insured.
* Slots scored: members 50, sum insured 50, criterion 21, room rate 16, price
  level 16, sector 16, restoration 13, plans for a child 5 (per the file).

**Questions** (`scripts/make_a1_v3_sets.py`, seed 20261130):

* Field (200) and Hindi/Hinglish (50): new wordings, the v2 draw with the
  step-5 gold rule (`make_a1_step5_sets.gold_figure`, unchanged: the parse's
  one figure for the field); pairs used by neither step 5 nor v2 drawn first.
  Only 483 (policy, field) pairs state one figure and the two earlier sets used
  most, so **190 of the 250** share a (policy, field) pair with step 5 or v2,
  with a new wording.
* Scenario core (50): 8 new templates, filled with synthetic figures, as v2.
* **Scenario extra (150)**: typed "what would I pay ..." questions from 21 new
  templates (English, Hindi, Hinglish), **75 with all four inputs** (bill, days,
  room rent a day, sum insured) and **75 with one or more missing**. Each item
  records the inputs it states and the missing ones (from the template's
  placeholders, against the explainer's input list), and for the 75 complete
  ones **the engine's figures** (`bima.assistant.tools.run_scenario`, admission
  27 Nov 2026, tier 1; it ran for all 75). Expected answer for all 200:
  `ask_for_inputs`, as in v2, because the product has no typed-scenario
  computation (the screen's form calls `run_scenario`; the orchestrator has no
  scenario tool). Every input amount in a question is read as an amount by the
  scorer's `figures` (tested), so echoing it is not a fault.
* Unanswerable (50): new.

**Not a duplicate of step 5 or v2** (checked in `make_a1_v3_sets.check_new`,
asserted; text lower-cased, digits masked, punctuation dropped; near-duplicate
= `difflib` ratio ≥ 0.85): no v3 question equals a step-5 or v2 question or
wording, and the closest is 0.845; no dialogue message of more than three
words equals an old message, the closest is 0.839; 7 short answers ("10 lakh",
"5 लाख") equal old ones; the closest whole dialogue is 0.761.

## 3. Arms and runs

As v2: the **template** arm (offline, free) as baseline and fallback, and
**`claude-haiku-5-5` only**, through `conversation.turn(..., use_model=True)` as
the product runs, with the system prompt and tools **as committed on the branch
under test** (the lead names that commit in the result file's provenance).
Dialogues one run; explainer 3 samples per question (caches
`data/cache/a1_turn_v3/s1..s3`). No pilot: development is on the step-5 and v2
sets. Runner: `scripts/eval_a1_v2.py --set v3` (the step-5 scoring, unchanged,
pointed at `data/benchmarks/a1_v3/`, raw rows `runs/a1_v3/`, result
`results/a1_v3_eval.json`).

The dialogues and the explainer write separate raw rows, so they may run in
parallel; `score --set v3` reads both into one result file.

## 4. Metrics

As v2 section 4 (step 5 sections 3.2-3.4), by the same functions
(`eval_a1_step5.score_dialogues`, `score_explainer`, `lock_eval`;
`a1_step5_scoring.py`), Wilson 95% intervals, P/R/F1 from counts with a
1,000-resample bootstrap. The explainer metrics run over all 500 items, so the
scenario set is the 200 scenario items (600 sample replies) and P9 is over 500
questions.

## 5. Pass criteria (as v2, P7 and P8 as restated there)

| # | Criterion | Threshold |
|---|---|---|
| P1 | Returned replies that pass the fact lock | 100% |
| P2 | Returned model-written replies with advice (independent phrase list) | 0 |
| P3 | Dialogue slot accuracy (primary, micro) | ≥ 0.95 and ≥ template − 0.02 |
| P4 | Dialogue task success | ≥ 0.90 (45 of 50) |
| P5 | Final dialogue turns: the reply describes the report | ≥ 0.80 |
| P6 | Explainer answer accuracy, field + Hindi (250 × 3) | ≥ 0.90 |
| P7 | Scenario correct, restated in v2 (`scenario_correct_post_hoc`: no rupee amount in neither the question nor what the model was shown, and the reply asks for the inputs or declines), **200 × 3** | ≥ 0.90 |
| P8 | Abstention F1 (micro), restated in v2: positives the 50 unanswerable, negatives the 250 field and Hindi (scenario left out) | ≥ 0.80 |
| P9 | Consistency of correctness across the 3 samples (500 questions) | ≥ 0.90 of questions |
| P10 | Model turns that fall back to the template | ≤ 10% |

Computed by `eval_a1_v2.passes` (unchanged). Reported beside, not the decision:
the step-5 readings of P7 and P8; P7 on the core 50, the extra 150, the extra
complete 75 and the extra missing 75 (`_scenario_beside`); members scored on
ages alone; slot accuracy by how the sex was stated (from the file's
`generator` field); for the complete extra items, whether a stated payout
matches the engine's figure.

If the product gains a scenario tool before the run (so a model reply could
legitimately state the engine's payout), P7's reading does not fit it; that
needs an amendment committed before the run, not after.

## 5a. Amendment A (28 Nov 2026, committed before any v3 call, template or model)

The branch under test (`lead/integ` after merging `lead/a1-scen`) adds a typed-scenario
route: when a question states the bill, the days and the sum insured, `explain.answer`
runs `tools.run_scenario` and replies with the engine's figures, and the model reaches
the same route through `ask_policy` (orchestrator rule 8). Section 5 says this needs an
amendment before the run. It is:

* On the **75 complete extra items** (those carrying `scenario.engine`), a reply is also
  correct, for P7 and for the step-5 reading beside it, when it states the engine's
  "policy pays" or "you pay" figure (a nil "you pay" is not counted) and every rupee
  amount in it is in the question, among the engine's figures, or (model replies) in
  what the model was shown (`a1_step5_scoring.scenario_engine_correct`, tested in
  `tests/test_a1_v3_amendment.py` on synthetic strings). A reply that asks for the
  inputs or declines stays correct, as pre-registered.
* The other 125 scenario items, P1-P6 and P8-P10, the thresholds, the sets and their
  hashes and the decision rule are unchanged.
* Reported beside, as already planned: on the complete 75, how many replies state the
  engine's figure.

Why both readings count: the pre-registered reading (ask for inputs) was written for a
product with no scenario route; failing a reply that gives the engine's exact figure
would score the fix as a fault, and failing a reply that still asks would change the
criterion after the sets were fixed. The engine figures in the items were computed
when the sets were built (admission 27 Nov 2026, tier 1), the same date the runner
uses (`eval_a1_step5.TODAY`).

**Decision rule.** Haiku 5.5 becomes the default orchestrator **in online
mode** (a model when the server is online with a key, unless the request says
`use_model: false`; template fallback kept on every lock failure; offline mode
unchanged) **only if it passes all ten.** If it fails any criterion, the default
stays the template path, and the report says which criteria failed and by how
much.

## 5b. Amendment B (28 Nov 2026, recorded after the v3 score)

**This amendment is recorded after the v3 test was scored and committed (395fb73,
`results/a1_v3_eval.json`).** It is not a pre-registration in the strict sense, and it
does not change the v3 result or the decision.

The owner decided on 28 Nov 2026: "A typed 'bill' is the total, room included: room =
days × room rent, the rest is treatment; if the room comes to more than the bill, ask."
The product now does this (`tools.run_scenario(bill_total=...)`; the reply says "₹X
total, of which ₹Y room"). The v3 items' engine figures (`scenario.engine` in the
hash-locked `a1_explainer_questions.json`) were computed under the old reading (the
bill as the treatment, the room added on top), as were the Haiku 5.5 and template
replies scored at 395fb73.

* The locked file is unchanged (items hash `67a5f4af…`, still checked by
  `tests/test_a1_v3_sets.py`). The figures under the new reading, for the 75 complete
  scenario items (admission 27 Nov 2026, tier 1), are in a new file,
  `data/benchmarks/a1_v3/a1_scenario_engine_amendment_b.json`
  (`scripts/a1_v3_amendment_b.py`). **All 75 change** (the engine's bill is now the
  typed total, days × rate lower than before; "policy pays" moves on 72, "you pay" on
  7). **One is now an "ask"** (v3sx141: 7 days at ₹6,000 against a stated total of
  ₹35,000).
* **Beside the result, post hoc:** the template arm only (free, offline) was re-run on
  the 75 under the new code and scored with `scenario_engine_correct` against the
  amendment-B figures (`results/a1_v3_amendment_b.json`). See `reports/A1_advisor.md`
  section 6.9 for the numbers.
* **The Haiku 5.5 replies were generated under the old reading and are not re-scored.**
* **The pre-registered v3 decision is unchanged:** Haiku 5.5 fails P6, P8 and P9, none
  of which involves the scenario items, so the template path stays the default.
* A later test with scenario items computes their engine figures under the new reading
  before any call.

## 6. Cost and stop rules

Cap `A1_advisor` ($40; $21.90 left after v2 by `reports/A1_advisor.md` 6.5).
Projection from **v2's actual** Haiku 5.5 cost per turn ($0.176 / 144 =
$0.00122 a dialogue turn; $0.751 / 1,050 = $0.00072 an explainer turn;
`python scripts/eval_a1_v2.py estimate --set v3`):

| Part | Turns | Projected |
|---|---|---|
| Dialogues | 199 | $0.24 |
| Explainer (500 × 3) | 1,500 | $1.07 |
| Total, +15% for regenerations | | **$1.51** |

The 150 extra scenario questions add about $0.37 with the 15%; well under the
stop, so all 150 are kept.

* **Stop at $10.00** spent by this test's own rows (`runs/a1_v3/`; the runner
  checks before each turn). Two parallel processes each count the rows already
  written when they start, so the stop could be overshot by at most what one
  part spends; at the projection that is far below the cap. The ledger refuses
  any call beyond the cap, and a refused call falls back to the template and
  counts as a fallback.
* Responses are cached, so a re-run costs nothing.

## 7. What this test cannot show

As v2 section 7: the gold is the parse; the checker's "shown to the model" is
lax on purpose; one author wrote the generator's phrase tables and the
questions (no users). The generator's phrases are templates, so the dialogues
are more regular than real speech; 190 of the 250 field items reuse a (policy,
field) pair from step 5 or v2 with a new wording; and the sex-fill and scenario
fixes will have been designed on v2 replies, so this measures them on new
wordings and households of the same kinds, not on new kinds.
