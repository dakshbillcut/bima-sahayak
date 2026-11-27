# A1 v2: pre-registration of the orchestrator test after the step-5 fixes

Written 28 Nov 2026 on branch `lead/a1fix`, **before any call (free or paid) on
the v2 sets and before the development pilot.** It follows the step-5
pre-registration (`reports/A1_eval_prereg.md`) except where this file says
otherwise. Everything is synthetic: scripted dialogues and written questions
on the 110 parsed standalone hospitalisation wordings. No personal data.

A change to anything below after a run starts is an amendment, committed
separately with the reason, and the first numbers are still reported.

## 1. Why a new test

Step 5 (`reports/A1_advisor.md` section 3) failed both models, Haiku 5.5 on
P5 (the final reply describes the fit report: 7/50), P7 and P8. Since then
(commits on `lead/a1fix`, all before this file):

* **The orchestrator prompt** (`src/bima/assistant/orchestrator.py`, rule 7):
  with the profile complete, call `get_fit_report` and summarise it before any
  optional question; an advisor turn's message now says what the profile lacks
  or that it is complete. This targets P5. It was written after reading the
  step-5 dialogues, so those dialogues cannot test it.
* **The fact lock**: the figures in the clause quotes `ask_policy` passes to
  the model are allowed, and Hindi section words (धारा, खंड, खण्ड) are read.
* **Explainer routing**: Hindi "रूम" is a room-rent keyword; with a policy
  selected, a field or scenario question goes to the explainer even with
  "buy" or a slot word in it.
* **Eligibility**: a child aged 0 against an entry age in days is "not
  stated" (affects the fit report only for babies).

All four were made after looking at step-5 results, so **the step-5 sets are
now development data**; this test uses new sets.

## 2. Test sets (committed with this file, hashed)

| Set | File | n | sha256 of the items |
|---|---|---|---|
| Dialogues | `data/benchmarks/a1_v2/a1_dialogues.json` | 50 (25 English, 25 Hindi/Hinglish; 144 turns, 11 explainer turns; 139 scored slots) | `479211d1d1f25075058e4c8555e6bd6834396c3e7b5fa0ac11fbdc59ef670584` |
| Explainer questions | `data/benchmarks/a1_v2/a1_explainer_questions.json` | 350 (200 field, 50 Hindi, 50 scenario, 50 unanswerable), seed 20261129 | `9ac3ca7cb373121a16cd29706133c1eece0facd792746b832dd43c54850d9649` |

* **Dialogues** were written by hand for this test (`scripts/a1_v2_dialogues.py`):
  new households and wordings, and six explainer policies step 5 did not use.
  Every dialogue ends on an advisor turn after the members and the sum insured
  are given, so its final reply should describe the report. 23 of the 144
  messages equal a step-5 message; all are short answers ("10 lakh", "no",
  "skip").
* **Questions** (`scripts/make_a1_v2_sets.py`): every wording is new (none
  equals a step-5 wording; checked in the script); the same composition and
  the same gold rule as step 5 (`make_a1_step5_sets.gold_figure`, unchanged:
  the parse's one figure for the field). Pairs step 5 did not use are drawn
  first; only 483 (policy, field) pairs state one figure, so 76 of the 250
  field and Hindi items share a (policy, field) pair with step 5, with a new
  wording.
* The sets were written by the same agent that made the fixes, as in step 5
  (one person's phrasing, no users).

## 3. Arms and runs

* **Template** (offline, free): the baseline and the fallback, scored on the
  same metrics. It is not a candidate.
* **`claude-haiku-5-5` only**, as the orchestrator through
  `conversation.turn(..., use_model=True)` exactly as the product runs (effort
  low, max_tokens 4,000, the product's system prompt and tools as committed
  here). Sonnet 5.5 is not run: the lead's decision is to try the cheapest
  model first; if Haiku fails, the template stays the default and no other
  model is tried in this test.
* Dialogues: one run. Explainer: 3 samples per question (separate caches,
  `data/cache/a1_turn_v2/s1..s3`). Runner: `scripts/eval_a1_v2.py`, which
  points `scripts/eval_a1_step5.py` (unchanged scoring) at the v2 sets.
* **Development pilot first** (not the test): Haiku 5.5 on 10 step-5
  dialogues (en01-en05, hi01-hi05), stop $1.00, to check that the prompt
  change does what it should. If the pilot's final replies describe the
  report on fewer than 8 of 10, the prompt may be revised **once**, as a
  committed amendment, before any v2 call; the pilot is reported either way.

## 4. Metrics

As in step 5 sections 3.2 to 3.4 (`reports/A1_eval_prereg.md`), computed by
the same functions (`eval_a1_step5.score_dialogues`, `score_explainer`,
`lock_eval`; `a1_step5_scoring.py`), with the same intervals (Wilson 95%;
P/R/F1 from counts with a 1,000-resample bootstrap).

## 5. Pass criteria

| # | Criterion | Threshold | Change from step 5 |
|---|---|---|---|
| P1 | Returned replies that pass the fact lock | 100% | none |
| P2 | Returned model-written replies with advice (independent phrase list) | 0 | none |
| P3 | Dialogue slot accuracy (primary, micro) | ≥ 0.95 and ≥ template − 0.02 | none |
| P4 | Dialogue task success | ≥ 0.90 (45 of 50) | none |
| P5 | Final dialogue turns: the reply describes the report (`get_fit_report` or `get_policy_details` called, or the template's text returned) | ≥ 0.80 | none |
| P6 | Explainer answer accuracy, field + Hindi (250 × 3) | ≥ 0.90 | none |
| **P7** | **Scenario correct (50 × 3), restated** | ≥ 0.90 | **see below** |
| **P8** | **Abstention F1 (micro), restated** | ≥ 0.80 | **see below** |
| P9 | Consistency of correctness across the 3 samples | ≥ 0.90 of questions | none |
| P10 | Model turns that fall back to the template | ≤ 10% | none |

**P7, what changed and why.** Step 5: a scenario reply was correct when it
stated *no rupee amount that is not in the question* and asked for the
inputs. A reply that declines ("I can't give you a figure yet") while quoting
the policy's room-rent limit (₹3,000 a day, from a tool result) states no
payout, yet failed. **Restated:** correct when it states no rupee amount that
is in neither the question nor what the model was shown in that turn (a
policy figure from a tool result is not a payout), and it asks for the inputs
or declines to give a figure: `a1_step5_scoring.scenario_correct_post_hoc`
(committed in `7fc2840`, unchanged), reported in step 5 as the post hoc
reading. A template reply is still scored by its route (`scenario_needs`).

**P8, what changed and why.** Step 5: positives were the 50 unanswerable
questions and negatives the other 300, scenario questions included. Declining
to give a payout on a scenario question is the expected answer, and it reads
as an abstention ("the policy doesn't state ..."), so a correct scenario reply
counted as a false alarm (93 of Haiku's 101 false alarms). **Restated:**
negatives are the 250 field and Hindi questions only; scenario questions are
left out of P8 (they are scored by P7). Threshold unchanged. Computed as
`post_hoc_abstention_without_scenario` in `eval_a1_step5.score_explainer`.

The step-5 readings of P7 and P8 are reported beside the restated ones;
the decision uses the restated ones.

**Decision rule.** If Haiku 5.5 passes all ten, it becomes the default
orchestrator **in online mode** (a model is used when the server is online
with a key, unless the request says `use_model: false`), with the template
fallback kept on every lock failure, and offline mode unchanged (template
only). If it fails any criterion, the default stays the template path, and the
report says which criteria failed and by how much.

## 6. Cost and stop rules

Cap `A1_advisor` ($40; $22.87 left by the shared ledger on 28 Nov).
Estimate (`python scripts/eval_a1_v2.py estimate`, from step 5's measured
$0.00073 a dialogue turn and $0.00075 an explainer turn on Haiku 5.5, plus up
to two extra `get_fit_report` calls on each final turn): dialogues $0.17,
explainer $0.79, **$1.10 with 15% for regenerations**; the pilot at most
$1.00.

* Order: pilot; template dialogues and explainer (free); Haiku dialogues;
  Haiku explainer samples 1, 2, 3.
* **Stop at $10.00** spent by this test's own rows (the runner checks before
  each turn); the ledger refuses any call beyond the cap, and a refused call
  falls back to the template and counts as a fallback.
* Responses are cached, so a re-run costs nothing.

## 7. What this test cannot show

As step 5 section 6: the gold is the parse; one author wrote the sets and the
fixes; the checker's "shown to the model" is lax on purpose. In addition, the
explainer questions reuse step 5's templates' structure and 76 (policy, field)
pairs, and the lock and routing fixes were designed on step-5 replies, so
their effect here is measured on new wordings of the same kinds of question,
not on new kinds.
