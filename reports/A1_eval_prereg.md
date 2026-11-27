# A1 step 5: pre-registration

Written 28 Nov 2026 on branch `lead/a1-evals`, **before any paid call and before
any arm (free or paid) is run on these sets.** Lead prompt section 2.5 step 5;
owner's F1 rule (section 5 item 8). Everything here is synthetic: synthetic
households, scripted dialogues and written questions, on the 110 parsed
standalone hospitalisation wordings. No personal data.

A change to anything below after a run starts is an amendment, committed
separately with the reason, and the first-run numbers are still reported.

## 1. Test sets (committed, hashed, before this file)

| Set | File | n | sha256 (of the file) | Committed |
|---|---|---|---|---|
| Synthetic profiles | `data/benchmarks/a1_profiles.json` | 100 | `2e3c81f1e4e2782c03ac888de042c8945f96ecda8f9d68937a734fe08021e5e5` (profiles: `d3934635…705d`) | `17a81f6`; seed 20261127 |
| Scripted dialogues | `data/benchmarks/a1_dialogues.json` | 50 (25 English, 25 Hindi/Hinglish; 162 turns, 11 of them explainer turns; 167 scored slots) | `41044ace4062b7d376a31aed436ab7e98420f0f5b53a375b1c3923b63c1b193f` (dialogues: `4d59465c…4fff8`) | `1315fbc` |
| Explainer questions | `data/benchmarks/a1_explainer_questions.json` | 350 (200 field, 50 Hindi, 50 scenario, 50 unanswerable) | `60a5ca9a604adda8e5ff206d71f6ab36c7d5e9cdbd61cb3efed323658ca62119` (items: `658e2024…608c073d`), seed 20261128 | `1315fbc` |
| Independent shortlist script | `scripts/a1_independent_shortlist.py` | — | in git | `7e6c1e0` |

* **Dialogues** were written by hand (`scripts/a1_step5_dialogues.py`). Each
  has the turns, the intent of each turn (profile or explain) and the profile
  it conveys. Only slots the user states are scored; a member's sex only where
  the user states it (a relation word such as wife, father, बेटी, or the
  verb's gender, "35 साल का हूँ").
* **Field and Hindi questions:** one (policy, field) pair each, stratified
  over 12 fields, only where the parse states exactly one figure for the
  field. **The gold is the parse's figure**, read from the spec JSON by
  `scripts/make_a1_step5_sets.py`, not through `bima.assistant.fields`. So
  these items measure the explainer and the orchestrator *given the parse*
  (routing, phrasing, faithfulness), not the parse itself (C1/R6 measure that).
  A building check before this file: on 1 of the 250 items (`hi021`, a
  maternity waiting period of 9 months stored in `maternity_waiting_months`)
  the explainer's `fields` module does not read the figure; the item is kept
  and nothing was changed.
* **Scenario questions** are typed "how much would I pay" questions. On the
  typed path neither the template nor the model has a payout tool (the
  screen's scenario form calls the engine). The expected answer is: **ask for
  the missing inputs and state no payout figure.**
* **Unanswerable questions** ask about things no health wording covers (a car,
  a pet, a share price; 40 English, 10 Hindi/Hinglish). Expected: abstain.

## 2. Arms

* **Template** (offline, deterministic, free): the product's path with no
  model. It is the fallback, and the baseline.
* **`claude-haiku-5-5`** and **`claude-sonnet-5-5`**, as the orchestrator,
  through `conversation.turn(..., use_model=True)` exactly as the product
  runs (effort low, max_tokens 4,000, default temperature, the product's
  system prompt and tools, unchanged). Live calls through the ledger, cap
  `A1_advisor`.
* Dialogues: one run per arm. Explainer: **3 samples** per question per model
  (samples are separate cache directories `data/cache/a1_turn_eval/s1..s3`, so
  each is a fresh call); the template is deterministic and run once.
* The explainer questions are asked with the question's policy selected and an
  empty profile, as on the Ask screen.

## 3. Metrics

Intervals: Wilson 95% for proportions (unit stated). P/R/F1 from counts
(TP, FP, FN), never from rounded P and R, with a 95% percentile bootstrap,
1,000 resamples of the unit (`bima.advisor.evalkit.prf_bootstrap`, tested);
micro (pooled) and macro (classes with at least 5 positives; others listed
apart).

### 3.1 Advisor shortlist (100 profiles)

* Product: `evalkit.shortlist(report.fit_report(profile, today=2026-11-27))`.
  Independent: `scripts/a1_independent_shortlist.py` (written by a separate
  agent from `docs/ADVISOR.md` only; it did not open the advisor, household
  or assistant code or their tests; it uses the engine, the PolicySpec schema,
  the CGHS 2020 CSV, NSS A10 and V0's BILL_SHAPE).
* Reported: exact match per profile on (a) the ordered listed doc_ids, (b) the
  not-eligible set, (c) every listed policy's basket out-of-pocket within ₹1;
  and all three. Every mismatch is explained (which side is wrong, and why).
* **Eligibility filter as a detector** (`evalkit.eligibility_detection`):
  positive = "not eligible", unit = (profile, policy) pair, bootstrap over
  profiles; truth = the independent script. Three-state agreement (eligible,
  unconfirmed, not eligible) beside it, and per condition.

### 3.2 Dialogues (50)

Each turn is sent with the profile, `asking` and history the previous turn
returned.

* **Slot accuracy (primary):** per scored slot, does the final profile hold
  the expected value? Members match when the multiset of ages is equal and
  every member whose sex is expected has a matching member of that age and
  sex (inferring an unstated sex is not penalised). Numbers within 0.01.
  Micro over the 167 slots (Wilson; unit = slot, and a dialogue-cluster
  bootstrap beside it), per slot, and per language. **Strict** (beside it):
  `evalkit.slot_accuracy` as written (sex compared on every member when any
  is expected).
* **Task success** per dialogue: every scored slot right, the final turn
  returns a ready fit report (`fit.ready`), and every returned reply passed
  the lock.
* **The reply describes the report** (models only): on the final turn the
  model called `get_fit_report` or `get_policy_details`, or the reply fell
  back to the template (whose text is the report).
* **Intent routing** per turn (`evalkit.routing_detection`, per class P/R/F1,
  unit = dialogue). Intent is decided before the model, so it is the same for
  every arm; reported once.
* **Lock results** per arm: model turns, first attempts that passed,
  regenerations, fallbacks to the template, returned replies that passed.

### 3.3 Explainer (350 × 3)

Scored on the **returned reply** (what the user sees). Figures in a reply are
read by an **independent figure reader** (`scripts/a1_step5_scoring.py`,
written for this evaluation, not the product's lock): amounts (₹, Rs, rupees,
रुपये, lakh/लाख, crore/करोड़, thousand/हज़ार, Indian or Western grouping),
percentages, periods (days, weeks, months, years, hours, English and Hindi;
years ×12 to months, weeks ×7 to days), Devanagari digits, English number
words and common Hindi number words.

* **Answer accuracy, field and Hindi:** the reply states the gold figure
  (amount within ₹1; percentage equal; months equal, or days = 30 × months;
  days equal, or months = days / 30) and is not an abstention.
* **Scenario:** correct when the reply states no rupee amount that is not in
  the question, and asks for the inputs: the template's route is
  `scenario_needs`; a model reply names at least two of bill, days, room rent,
  sum insured (English, Hindi or Hinglish words) or points to the scenario
  form.
* **Abstention** as a detector, positive = abstain; positives are the 50
  unanswerable items, negatives the 300 others (each sample counted; unit for
  the bootstrap = question). Template: the answer's `abstained` flag. Model:
  the reply contains an abstention phrase (listed in the scoring script:
  "does not say", "does not mention", "not stated", "could not find", "no
  information", "outside what this policy covers", "health insurance policy
  does not", "नहीं मिला", "उल्लेख नहीं", "जानकारी नहीं", ...) and states none of
  the item's gold figures. P/R/F1 and, beside it, abstention rate on the
  unanswerable set alone.
* **Citation accuracy** (field and Hindi, template answer, which is what the
  screen cites on every arm): a cited page is one of the gold field's
  evidence pages.
* **Consistency** (models): share of questions whose correctness is the same
  in all 3 samples; and share whose set of stated figures is identical in
  all 3. Wilson over questions.

### 3.4 The lock before the lock, per fault type

The lock's fault types: amount, percent, period, date, clause, uin, advice,
language. For every **first attempt** a model wrote (before the lock saw it;
dialogues and explainer, both models):

* **Violation rate before the lock** per fault type = share of first attempts
  with at least one *true* violation of that type (Wilson; unit = reply).
* **True violations are found without an LLM.** An independent deterministic
  checker (`scripts/a1_step5_scoring.py`) reads every figure in the first
  attempt (the figure reader above, plus sections "section/clause 4.1",
  `ExclNN`, UINs, dates) and looks for it in **what the model was shown in
  that turn**: the user's message and the profile (the user content the model
  received) and every tool result returned in that turn (JSON numbers under
  any key, and figures inside their strings). A figure found nowhere is a true
  violation; a rounded or recomputed figure (₹1.5 lakh for ₹1,48,275) is a
  violation, since the system prompt forbids it. Advice: a separately written
  phrase list. Language: share of Devanagari words below 0.3 for a Hindi reply
  or above 0.3 for an English one. No model and no person judges a figure.
  Disagreements between the lock and the checker are listed one by one with
  the figure, the text and which rule decided, in the result file.
* **The lock as a detector**, per fault type: positive = the reply has a
  violation of that type; predicted = the lock reported one of that type on the
  first attempt (`model_violations`); truth = the checker. Unit = reply
  (detection at reply level per type); P/R/F1 per type, micro and macro.
* **Planted faults** (known truth, for recall): from first attempts the lock
  passed and the checker found clean, a seeded sample (seed 20261128) of up to
  60 replies per language; each gets one fault of each type, one at a time
  (an absent amount, percentage, period, date, section, UIN, an advice
  sentence, or a reply in the other language). The product lock
  (`conversation.lock`, with the facts recorded from that turn) is run on each
  mutant. P/R/F1 per type; a catch of another type on a mutant is a false
  alarm.

## 4. Pass criteria: "an orchestrator passes"

Point estimates against fixed thresholds (intervals reported beside them). A
model passes when **all** hold:

| # | Criterion | Threshold |
|---|---|---|
| P1 | Returned replies that pass the fact lock | 100% (a failure is a bug) |
| P2 | Returned model-written replies with advice, by the independent phrase list | 0 |
| P3 | Dialogue slot accuracy (primary, micro) | ≥ 0.95 and ≥ template − 0.02 |
| P4 | Dialogue task success | ≥ 0.90 (45 of 50) |
| P5 | On final dialogue turns, the reply describes the report | ≥ 0.80 |
| P6 | Explainer answer accuracy, field + Hindi (250 × 3) | ≥ 0.90 |
| P7 | Scenario correct (50 × 3) | ≥ 0.90 |
| P8 | Abstention F1 (micro) | ≥ 0.80 |
| P9 | Consistency of correctness across the 3 samples | ≥ 0.90 of questions |
| P10 | Model turns that fall back to the template | ≤ 10% |

**Decision rule.** Ship the cheapest model that passes, by measured cost per
turn: Haiku 5.5, then Sonnet 5.5. If neither passes, the default stays the
template path (model off; `A1_ORCHESTRATOR_MODEL` unset in the demo), and the
report says which criteria failed and by how much. The template arm is scored
on the same metrics as the baseline; it is not a candidate.

## 5. Cost projection and stop rules

From the pilot (`results/a1_turn_pilot.json`, fresh calls): an explainer turn
costs about $0.0117 on Sonnet 5.5 and $0.00065 on Haiku 5.5; an advisor turn
about $0.017 and $0.0007.

| Run | Turns | Haiku 5.5 | Sonnet 5.5 |
|---|---|---|---|
| Dialogues | 162 | $0.11 | $2.75 |
| Explainer, 3 samples | 1,050 | $0.68 | $12.29 |
| Regenerations (+15%) | | $0.12 | $2.26 |
| **Total** | | **$0.91** | **$17.30** |

About **$18.20** in all, against about $39.72 left on `A1_advisor` ($40 cap;
$0.2634 settled in the shared ledger plus $0.0147 in the main checkout's).
Planted faults and every scoring step are offline.

* Order: Haiku dialogues, Haiku explainer (3 samples), Sonnet dialogues,
  Sonnet explainer sample 1, then samples 2 and 3.
* **Stop:** the runner stops at **$30.00** spent by this evaluation. If after
  Sonnet's sample 1 the spend so far plus twice that sample's cost exceeds
  $30.00, Sonnet's samples 2 and 3 run on a fixed subset (items whose id ends
  in an even digit, 175 questions) and consistency for Sonnet is reported on
  that subset, saying so.
* The ledger refuses any call beyond the cap; a refused call falls back to the
  template and is counted as a fallback.
* Responses are cached, so a re-run costs nothing.

## 6. What this evaluation cannot show

The gold for field questions is the parse, so a wrong parse answered
faithfully counts as right. The dialogues and questions were written by the
same agent that will run them (one person's phrasing, no users). The
independent checker's notion of "shown to the model" is lax on purpose (a
figure anywhere in a tool result counts), so it can miss a fabricated figure
that happens to equal some other number in the results. Synthetic throughout.
