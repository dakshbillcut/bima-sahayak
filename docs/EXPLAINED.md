# Bima Sahayak, explained

Written for someone who will explain this project to its owner, who is not an
ML specialist. Every technical term is explained the first time it appears and
again in the glossary (section 10). Every number names the file it comes from.
Where something was not recorded, this document says "not recorded" rather
than reconstructing it.

Status labels used throughout:

- **current**: the number the paper should use.
- **superseded**: replaced by a larger or corrected run; kept because the paper
  reports the change as a lesson.
- **withdrawn**: shown to be wrong or unsupported; must not be claimed.

Draft date: 13 October 2026. Sources: `reports/00` to `reports/08`,
`results/*.json`, `runs/*`, `docs/*.md`, and the source tree as it stood at the
first commit.

---

## 1. The system in one page

Bima Sahayak ("insurance helper") helps an Indian health-insurance policyholder
understand what their policy will pay, why a claim was cut or denied, and what
to do about it.

**What goes in**

- A **policy**: the insurer's documents. The short summary every insurer must
  publish is the **CIS** (Customer Information Sheet); the full contract is the
  **policy wording**. The system turns either one into a structured record
  called a **PolicySpec**: sum insured, room-rent cap, co-pay, waiting periods,
  exclusions and so on. Every field carries the clause and page it came from,
  or is marked "absent".
- A **claim**: the hospital bill as line items (room, doctor, pharmacy and so
  on), dates, diagnosis, and whether the condition was pre-existing.
- Optionally, the user's **question** or **dispute**.

**What comes out**

- The amount the policy should pay, with every deduction listed, its rupee
  amount, and the clause that allows it (the **trace**).
- A **proven interval**: the range the payable amount must lie in, so an
  insurer's settlement, or an LLM's answer, can be checked.
- For disputes: similar past Ombudsman decisions (**precedents**), an estimate
  of how such disputes usually end, and whether the insurer's stated reason is
  supported by the facts (**entailment**).

**Three kinds of component, kept separate on purpose**

| Kind | What it is | Where it is used | Can it be wrong? |
|---|---|---|---|
| **Deterministic code** | Ordinary rules written in Python. Same input, same output, every time | The claims engine (every rupee figure), the verification gate, the parsers, the dispute-signal detectors | Only if the code has a bug, and the tests and metamorphic checks are there to catch that |
| **Trained models** | Small neural networks trained on this project's data, running locally with no internet | A3 entailment (does the award support the insurer's ground?), B2 outcome prediction, B1 precedent search | Yes, statistically. Each has a measured accuracy with an interval |
| **LLM calls** | Large language models (Claude, Gemini) reached over the internet through an API | A2 extraction of CIS fields; the experiments that test LLMs (A1, A3 prompted, B4); planned explanations and letters | Yes, often. The project's main finding is how often, and that they must not be trusted with arithmetic |

The rule that follows from the results: **tools decide, the model explains.**
Every rupee amount comes from the deterministic engine. An LLM may phrase the
result; it never produces a number the user sees.

```mermaid
flowchart LR
  subgraph Inputs
    P[Policy PDF<br/>CIS or wording]
    B[Hospital bill<br/>line items]
    Q[User question<br/>or dispute]
  end
  P -->|parsers: regex + layout,<br/>or LLM extraction A2| S[PolicySpec<br/>every field cites a clause]
  S --> E[Claims engine<br/>8 deterministic stages]
  B --> E
  E --> T[Payable amount<br/>+ deduction trace]
  S --> G[Verification gate<br/>proven interval]
  B --> G
  T --> G
  G --> O[Answer shown to user<br/>with clause citations]
  Q --> R[B1 precedent search<br/>BM25 / BGE-M3]
  Q --> N[A3 entailment model<br/>InLegalBERT / ModernBERT]
  Q --> W[B2 outcome model<br/>LightGBM, calibrated]
  R --> O
  N --> O
  W --> O
  L[LLM, optional<br/>phrasing only] -.explains.-> O
  classDef det fill:#e8f4ea,stroke:#2e7d32
  classDef ml fill:#e8eef8,stroke:#1f4e9c
  classDef llm fill:#fdf0e6,stroke:#b35c00
  class E,G,S det
  class R,N,W ml
  class L llm
```

Green: deterministic. Blue: trained models, local. Orange: LLM, optional,
never the source of a number.

---

## 2. The engine, stage by stage

Source: `src/bima/engine/claims.py` (355 lines). The engine applies the policy's
rules **in the order an Indian TPA applies them**. A **TPA** (Third-Party
Administrator) is the company that processes claims for many insurers. The order
matters: applying the co-pay before the sum-insured cap, for example, changes
the answer by thousands of rupees. Every amount is rounded to the paisa, half-up,
at each step, as insurers do.

### The worked example: "the room upgrade"

From `prototype/scenarios.json`, run through the real engine on 13 October 2026
(command at the end of this section).

- **Policy:** sum insured ₹5,00,000; room rent capped at 1% of the sum insured
  per day (= ₹5,000/day); 10% co-pay on every claim; no deductible;
  proportionate deduction applies; pharmacy, consumables and implants are
  exempt from it.
- **Claim:** appendicitis surgery, 4 days (10 to 14 June 2024), in a Deluxe Room
  at ₹10,000/day, which is twice the entitlement. Gross bill **₹2,61,000**.

| Head | Billed (₹) |
|---|---|
| Room, 4 days × 10,000 | 40,000 |
| Doctor (surgeon 65,000 + anaesthetist 18,000) | 83,000 |
| Operation theatre | 28,000 |
| Investigations (MRI 14,000 + pathology 6,500) | 20,500 |
| Nursing | 12,000 |
| Pharmacy | 31,000 |
| Implant (titanium mesh) | 42,000 |
| Gloves, admission, telephone, attendant, documentation | 4,500 |
| **Total** | **2,61,000** |

### The eight stages

| # | Stage | Policy fields it reads | Formula | In the example |
|---|---|---|---|---|
| 1 | **Admissibility gates**: can the claim be paid at all? | `waiting_periods` (initial, pre-existing disease (PED), specific disease, maternity), and from the claim: months since policy start, pre-existing flag, accident flag, diagnosis | If the admission falls inside an applicable waiting period, the claim is **repudiated** (refused in full) and the engine stops, citing the IRDAI exclusion code (Excl01, Excl02, Excl03, Excl18). Accidents are exempt from the initial and specific-disease periods | Passes. Not pre-existing, not inside any waiting period |
| 2 | **Non-payable items** | none from the policy. The authority is the IRDAI list of 145 items insurers may never pay (circular IRDAI/HLT/REG/CIR/193/07/2020, Annexure I), held in code in `src/bima/reference/non_payable.py` | Subtract the sum of the lines the matcher marks non-payable | −₹4,500 (gloves 1,800, admission 500, telephone 300, attendant 1,200, documentation 700) → ₹2,56,500 |
| 3 | **Room rent cap** | `room_rent.normal_room` (or `room_rent.icu` if any ICU days), `sum_insured` when the cap is a percentage of it | excess = (charged rate − entitled rate) × days | (10,000 − 5,000) × 4 = −₹20,000 → ₹2,36,500 |
| 4 | **Proportionate deduction** | `room_rent.proportionate_deduction_applies`, `room_rent.proportionate_deduction_excluded_heads` | If the room exceeded its cap, every *associated* charge (not room or ICU, not an exempt head) is scaled by entitled ÷ charged room rate. cut = (sum of associated heads) × (1 − ratio). If the policy does not say which heads are exempt, the engine uses a common default and **warns** | ratio = 5,000 ÷ 10,000 = 0.5. Associated = doctor 83,000 + OT 28,000 + investigations 20,500 + nursing 12,000 = 1,43,500. Cut = 1,43,500 × 0.5 = **−₹71,750** → ₹1,64,750 |
| 5 | **Sub-limits** | `sub_limits` (named per-procedure caps, e.g. cataract) | If the diagnosis names a sub-limited procedure, cap the running total at that limit | None applies |
| 6 | **Sum-insured cap** | `sum_insured`, `cumulative_bonus_pct`, and from the claim the amount already used this year | available = SI × (1 + bonus%) − already used; cap the running total at it | ₹5,00,000 available; ₹1,64,750 is below it, so no cut |
| 7 | **Deductible** | `deductible` | Subtract the flat amount the insured bears, at most the running total | ₹0 |
| 8 | **Co-pay** | `co_pay` (percentage, and the condition: always, above an age, or zone mismatch), `zone` | cut = running total × percent | 10% × 1,64,750 = −₹16,475 → **₹1,48,275 payable** |

The **admissible amount** (after stage 5) is ₹1,64,750; the **payable** is
₹1,48,275. The family loses ₹1,12,725 of a ₹2,61,000 bill. The largest single
cut is the **₹71,750 proportionate deduction**, 3.6 times the ₹20,000 room
excess that caused it. That is the clause the prototype was built to make
visible.

The counterfactual (`within_entitlement` scenario): the same treatment in a
₹5,000/day room bills ₹2,41,000 and pays **₹2,12,850**. The room choice alone
costs the family ₹64,575 in payable amount.

### The trace the example produces

Exact output of the engine's `explain` view:

```
Claim PROTO-0001: partially_payable
  Gross billed                261,000.00
  Non-payable items            -4,500.00   ->   256,500.00 [IRDAI/HLT/REG/CIR/193/07/2020 Annexure I]
  Room rent excess            -20,000.00   ->   236,500.00 [CIS.5]
  Proportionate deduction      -71,750.00   ->   164,750.00 [4.3]
  Co-pay (10%)                -16,475.00   ->   148,275.00 [CIS.6]
  Payable                     148,275.00
```

The bracketed codes are the clause citations carried from the PolicySpec
(`CIS.5` = section 5 of the CIS, `4.3` = clause 4.3 of the wording). Each step
also carries a plain explanation, for example "Associated charges scaled by
0.5000 (entitled rate / charged rate) across doctor, investigation, nursing,
ot; exempt: consumables, implant, pharmacy".

Reproduce:

```
set PYTHONPATH=src
python -c "import json,sys; sys.path.insert(0,'prototype'); import app; s=json.load(open('prototype/scenarios.json',encoding='utf-8'))[0]; print(app.run({'policy':s['policy'],'claim':s['claim']})['explain'])"
```

### Two design choices worth explaining to the owner

- **Unknown is not zero.** If a policy's sum insured is unknown, a "1% of sum
  insured" room cap cannot be worked out. An earlier version treated unknown as
  ₹0, which deducted the whole room charge and, through proportionate
  deduction, almost everything else. That under-paid on 66 of 76 real
  policies (silent bug 10, section 8). The engine now skips the cap and warns
  that its figure is an upper bound.
- **Defaults are announced.** When a policy imposes proportionate deduction but
  does not say which charges are exempt, the engine applies a common default and
  says so in a warning. In this corpus, 29 of 38 health wordings that impose
  proportionate deduction (76%) never name the exempt heads (`docs/MODELS.md`,
  "Policy terms").

---

## 3. The verification gate

Source: `src/bima/eval/gate.py`. Study: `reports/03_verification.md`,
`results/gate_study.json`.

### What it is for

The gate checks a proposed settlement (from an LLM, an insurer, or anyone else)
**without knowing the right answer**. It proves, from the policy and the bill
alone, that the payable amount P must lie in an interval, and flags any answer
outside it. It makes no model calls and costs nothing to run.

### How the interval is built

B is the gross bill. The gate computes two totals of deductions, walking the
engine's eight stages:

- **D_lo**: the deductions that **must** happen: non-payable items, the room
  excess, the sum-insured cap, the deductible, and the co-pay if its condition
  is definitely met.
- **D_hi**: every deduction that **could** happen, each at its maximum: all of
  the above, plus the proportionate deduction (using the policy's stated exempt
  heads if it states them, otherwise assuming nothing is exempt), the tightest
  sub-limit that could apply, and any conditional co-pay at its full rate.

Then **B − D_hi ≤ P ≤ B − D_lo**. Both ends are widened by ₹0.50 because the
engine rounds to the paisa at each of eight steps and exact arithmetic does not.
Without that allowance one claim in 80 fell 10 paise outside the interval.

On top of the interval the gate checks:

- P is not negative and not above the bill;
- a repudiated claim pays exactly zero;
- a **non-zero floor**: an admissible claim with a covered charge that no
  sub-limit zeroes cannot pay ₹0;
- **line-item reconciliation**, when the answer comes with per-head working:
  allowed + deducted = billed for every head, heads sum to the bill, allowed
  heads sum to the stated payable, non-payable heads are allowed nothing.

### Why two-sided

The first gate checked only upper bounds ("not more than the bill", "not more
than the sum insured"). A settlement that was too **low** passed every check.
Measured on 176 payable synthetic claims, it caught **0 of 704** under-payments
(4 sizes × 176 claims) and was blind in exactly the direction that costs the
policyholder money. The rebuilt gate catches **704 of 704**, with **zero false
alarms** on the engine's own answers across 200 claims in the study and 560
claims over seven seeds in the test suite (`reports/03_verification.md` §3.1).
A **false alarm** here means flagging a correct answer; it matters because a
flagged answer is replaced by the engine's.

| Perturbation of the correct payable | Old gate caught | New gate caught |
|---|---|---|
| −100%, −50%, −10%, −1% | 0 / 176 each | **176 / 176 each** |
| +1% | 100 / 176 | 105 / 176 |
| +10% | 104 / 176 | 109 / 176 |
| +50% | 161 / 176 | 161 / 176 |
| +100% | 171 / 176 | 171 / 176 |

### What makes it wide: the 24.7% case

On the room-upgrade example the gate proves **₹1,48,274.50 ≤ P ≤ ₹2,12,850.50**,
an interval **24.7% of the bill** wide. The engine's ₹1,48,275 sits at the
bottom.

- D_hi includes the ₹71,750 proportionate deduction, so the lower end is
  exactly right.
- D_lo leaves the proportionate deduction out entirely, because the gate
  treats it as "could happen", not "must happen". So the upper end is the
  answer without it: (2,61,000 − 4,500 − 20,000) × 0.9 = ₹2,12,850.

So a settlement 10% above the engine's passes. That is the gate being honest
about what it can prove, and the prototype shows the width rather than hiding
it. Across the 176-claim study the gate pins the payable **to within paise on
105 claims (60%)**. The median width is **0.0000** of the bill, the mean
0.0716, the worst decile 0.31 and the maximum 0.428. Every wide case is a
room-cap breach with proportionate deduction. This is why the gate is **tight
below, loose above**: under-payment is always caught, modest over-payment often
is not.

(Observation for the build plan, not yet acted on: when the policy states
both that proportionate deduction applies and which heads are exempt, the
deduction is determined, and D_lo could include it. That would shrink this
case's width to near zero. The gate belongs to Track A; this is logged in
`PARKING_LOT.md`.)

### Metamorphic relations

A **metamorphic relation** says how the answer must change when the input
changes in a known way. It needs no correct answer: "double every rupee and
the payable must double" holds whether or not anyone knows the right
settlement. Source: `src/bima/eval/metamorphic.py`. Results over 200 synthetic
claims (`results/gate_study.json`, `reports/03_verification.md` §4):

| ID | Relation, one line | Checked | Passed | Skipped |
|---|---|---|---|---|
| MR1 | Raising a payable charge by d raises the payable by between 0 and d | 200 | 200 | 0 |
| MR2 | More sum insured never pays less, and the payable stops rising once every SI-based cap is passed | 200 | 200 | 0 |
| MR3 | Removing a non-payable line changes nothing | 200 | 200 | 0 |
| MR6 | Multiplying every rupee by k multiplies the payable by exactly k | 200 | 200 | 0 |
| MR7 | Shuffling line items, or running twice, changes nothing | 200 | 200 | 0 |
| MR8 | One day inside the binding waiting period pays 0; one day past it pays more than 0 | 41 | 41 | 159 |
| MR10 | Changing co-pay from c to c′ scales the payable by (1 − c′)/(1 − c) | 176 | 176 | 24 |
| MR11 | Charging the room at exactly the cap never pays less than charging above it | 81 | 81 | 119 |
| MR12 | A policy at least as generous on every term never pays less | 200 | 200 | 0 |

**Note on numbering.** The build plan asks for "MR1 to MR13". The repository has
**nine** relations, numbered with gaps: **MR4, MR5, MR9 and MR13 do not
exist** in the code, tests or reports. This disagreement is recorded in
`PROGRESS.md`. The repository wins.

Each relation is also run against a deliberately broken engine and must fail.
Six kinds of defect are caught this way that pass every bound check in the gate
(`reports/03` §4.2): a hard-coded threshold (MR6), an order-dependent total
(MR7), a sign error on the SI cap (MR12), an over-reacting payable (MR1), a
non-payable line leaking 10% (MR3), and a co-pay on the wrong base (MR10).

Two relations were first stated wrongly and the engine corrected them: the sum
insured does double duty in Indian policies, as a ceiling **and** as the base
for room and sub-limit caps (MR2), and the binding waiting period is often the
36-month pre-existing one rather than the 30-day initial one (MR8).

---

## 4. Every experiment

The project's experiments are named by the original plan: **A** experiments
compare ways of doing a task, **B** experiments build a capability. For each:
the question, the data, the methods, the metric, the result with its 95%
interval, and what it means. A **95% interval** (confidence interval) is the
range the true value probably lies in; if it includes zero for a difference,
the difference is not established.

Two statistical ideas recur:

- **Independent units.** A1 made 432 calls but on only 12 claims; the sample
  size is 12. Results are reported per independent unit, not per call.
- **Clustering.** Awards from the same source document resemble each other, so
  2,308 awards from 20 documents carry less information than 2,308 independent
  awards. Intervals are computed by resampling whole documents (a **cluster
  bootstrap**).

### A1. Can an LLM compute a claim settlement? (current: n = 150)

- **Question:** given a policy and a bill, does an LLM get the payable amount
  exactly right, and which prompting method works best?
- **Data:** synthetic claims (section 6). Superseded run: 12 claims. Current
  run: 150 claims × 4 methods × 2 repeats × 2 providers = 2,400 calls, $5.83;
  plus a paraphrase study of 150 claims × 4 methods × 5 rewordings on Google.
- **Methods:** the deterministic engine (control); **PAL** (program-aided: the
  LLM writes Python that computes the answer); **CoT** (chain of thought: the
  LLM reasons in prose); **structured JSON** (the LLM must fill a fixed
  schema); **direct** (the LLM gives only the number). Providers: Anthropic
  (Claude Haiku) and Google (Gemini Flash-Lite). The exact model IDs are in
  `PAPER_FACTS.md` item 7.
- **Metric:** exact rate, the share of claims where the answer equals the
  engine's to the paisa.
- **Result (current, `results/paper_tables.json` → `A1_scaled`):**

| Arm | Exact | 95% CI (Wilson over claims) |
|---|---|---|
| deterministic engine | 100.0% | [97.5, 100.0] |
| PAL @ Anthropic | 82.3% | [75.8, 87.9] |
| CoT @ Google | 62.0% | [54.0, 69.4] |
| CoT @ Anthropic | 59.0% | [50.7, 66.2] |
| PAL @ Google | 39.0% | [31.2, 46.7] |
| structured JSON @ Google | 6.0% | [3.2, 11.0] |
| direct @ Google | 2.7% | [1.0, 6.7] |
| direct @ Anthropic | 2.0% | [0.7, 5.7] |
| structured JSON @ Anthropic | 0.0% | [0.0, 2.5] |

  Paired differences: PAL − CoT at Anthropic **+23.3 points [+15.0, +31.3]**;
  CoT@Anthropic − structured@Google **+53.0 [+44.0, +61.7]**; CoT Google vs
  Anthropic +3.0 [−4.7, +10.3], **not resolved**.
- **Paraphrase study (current):** rewording the prompt moves "direct" from
  1.3% to 17.3% (a 16-point range) but CoT only 4 points (58.0 to 62.0%).
- **Means:** no LLM method matches the engine. Making a model fill a schema
  stops it computing. Single-prompt evaluations of fragile methods report
  the prompt, not the method.
- **Caveat:** the 150-claim run's per-claim records were destroyed by silent
  bug 15. The figures above are transcribed from its preserved console log
  (`runs/a1_scaled/n150_r2_v1_anthropic-google.console.log`).
- **Superseded (n = 12, 432 calls, $0.70):** PAL@Anthropic 91.7%, CoT@Google
  80.6% and so on. At n = 12 the smallest detectable difference was 70 points,
  so every between-LLM claim was withdrawn in Phase 2 (`reports/02` §2) and
  restored at n = 150.
- **Withdrawn:** "chain-of-thought at Google's price is the efficient
  frontier" (never re-established); the n = 12 call count of 144 / $0.058
  (bug 12; true figures 432 / $0.6969).

### A2. Extracting policy fields from a CIS

- **Question:** how much of a CIS can be turned into PolicySpec fields
  automatically?
- **Data:** 77 health CIS documents.
- **Methods:** regex and layout rules, against an LLM (gemini-2.5-flash-lite
  through OpenRouter, JSON mode).
- **Metric:** **fill rate**, the share of rule fields that receive a value.
  This is not accuracy: no hand-checked answer key exists yet (that is task
  R6).
- **Result (current, `docs/MODELS.md` "A2"):** regex 18.0%, LLM **53.6%**,
  schema-valid 77 of 77, total cost **$0.046**. By field, LLM: PED waiting 75%,
  day care 73%, pre/post-hospitalisation 68%, room-rent basis 60%, co-pay 22%
  (down from the regex's 48%, which is probably better, because the regex was
  picking up percentages that were not co-pays).
- **Means:** an LLM roughly triples coverage for a tenth of a paisa per
  document, but whether its values are *correct* is unmeasured. No interval is
  given because fill rate on 77 documents is descriptive.
- **Follow-on:** 76 PolicySpecs exist from this extraction. Only 10 (13%) were
  executable at first, because CIS documents never state a sum insured.
  Binding specimen policy schedules (`scripts/bind_policy_schedules.py`) made
  76 of 76 executable. The bound sum insured is labelled
  `assumed:policy-schedule-not-available` with confidence 0.0, never passed
  off as extracted.

### A3. Clause-denial entailment, health (current)

- **Question:** given the facts of an Ombudsman case (cut off before the
  Ombudsman's reasoning) and a statement "the insurer validly denied this claim
  on ground X", can a model tell whether the Ombudsman upheld that ground
  (**ENTAILED**), rejected it (**CONTRADICTED**), or never considered it
  (**NOT_MENTIONED**)? This is **entailment** (natural-language inference):
  deciding whether one text supports, contradicts or is silent on another.
- **Data:** 3,419 examples from 1,022 health awards; split by source document
  into train 2,812 / dev 254 / test 353. The test set has 353 examples from
  99 awards in 3 documents.
- **Methods:** five **encoders** fine-tuned on the training set. An encoder is
  a mid-sized neural network that reads text and outputs a label; **fine-tuning**
  means training it further on this task. They are: bert-base-uncased (general
  English), legal-bert-base (legal English), InLegalBERT (Indian legal text),
  InLegalBERT first trained on **ContractNLI** (a public contract-entailment
  dataset), and ModernBERT-large (a larger, newer encoder). Three random
  **seeds** (training restarts) each. Against these: Claude Haiku and Gemini
  Flash-Lite **prompted** zero-shot (instructions only) and 3-shot
  (instructions plus 3 worked examples).
- **Metric:** **macro-F1**, the average of the per-class F1 scores. F1
  combines how many of the predicted labels are right with how many of the true
  labels are found. Averaging per class means the rare classes count as much as
  the common one.
- **Result (current, `reports/02` §4, clustered by award):**

| Arm | macro-F1 | 95% CI |
|---|---|---|
| ModernBERT-large | 0.839 | [0.764, 0.878] |
| InLegalBERT + ContractNLI | 0.828 | [0.755, 0.884] |
| InLegalBERT | 0.794 | [0.744, 0.870] |
| bert-base-uncased | 0.774 | [0.681, 0.812] |
| legal-bert-base | 0.774 | [0.701, 0.833] |
| 3-shot @ Anthropic | 0.683 | [0.609, 0.754] |
| zero-shot @ Anthropic | 0.670 | [0.602, 0.737] |
| zero-shot @ Google | 0.608 | [0.545, 0.673] |
| 3-shot @ Google | 0.557 | [0.496, 0.617] |

- **What holds:** fine-tuning beats prompting decisively. The *weakest*
  fine-tuned encoder (0.774) is ahead of the *best* prompted arm (3-shot
  Anthropic, 0.683) by 0.091 on point estimates. Paired intervals that are
  recorded: ModernBERT − 3-shot Anthropic **+0.110 [+0.064, +0.156]**;
  ModernBERT − 3-shot Google +0.180 [+0.129, +0.230]; legal-bert − 3-shot
  Google +0.145 [+0.087, +0.203]. (`reports/02` §7 describes the last of these
  as "weakest encoder vs best prompted arm"; it is actually against the
  *worst* prompted arm. The interval for weakest-vs-best was not recorded in
  any surviving file.) A 109M-parameter model runs at 4.5 ms per example
  against ~1,100 ms for the API.
- **What does not hold:** every comparison *within* the encoder ladder.
  ModernBERT-large vs InLegalBERT+ContractNLI is significant on **0 of 3
  seeds**. A model 3.6 times larger buys nothing measurable here.
- **Withdrawn:** that few-shot prompting helps (Anthropic +0.020) or hurts
  (Google −0.051); both intervals cross zero. The early claim "InLegalBERT
  beats bert-base, p = 0.0062" was seed 0 only; at seed 2 p = 1.0 (bug 5
  pattern).
- **Audit (`reports/01` §1.2, §1.4):** the 3-shot examples came from train only;
  the dev split was used for nothing (no tuning, no early stopping); zero
  hyperparameter trials for every arm. So the test numbers are not
  contaminated by tuning, but no arm was tuned either.

### A3-life. The same task on life-insurance awards (Phase 7, current)

- **Data:** 2,314 examples from 3,308 distinct life awards; train 1,870 / dev 29
  / test 415 (`reports/07`).
- **Methods:** four encoders, each with and without ContractNLI pretraining,
  three seeds each. Identical settings to A3.
- **Result:** ModernBERT-large + ContractNLI is best at **0.676 macro-F1**.
  ContractNLI raises macro-F1 on 4 of 4 encoders (+0.021 to +0.043), but no
  single macro-F1 interval clears zero. On **accuracy** it helps significantly
  on 3 of 4 after correction (Benjamini-Hochberg adjusted p = 0.0062).
  ContractNLI also cuts seed-to-seed variation on 3 of 4 encoders (ModernBERT
  sd 0.021 → 0.006). The Indian-legal encoder buys nothing on life (McNemar
  p = 0.63 and 0.42).
- **Means:** the useful transfer step is ContractNLI, not Indian legal
  pretraining. CONTRADICTED is the hard class on life (best F1 0.411), because
  those awards turn on long reasoning about whether a non-disclosure was
  material. That is not good enough for a claimant-facing tool.
- **Withdrawn (all four headlines of the first version):** the first run used a
  dataset in which 2,622 of 5,930 life rows were duplicates (bug 18) and
  negatives repeated (bug 19). "InLegalBERT + ContractNLI is best" (0.719) fell
  to 0.634 once duplicates were removed; "the 109M chain beats the 396M model by
  0.050" reversed; dataset sizes 3,450 / 38 / 738 are wrong.
- **Open (task R2):** 8,249 more life awards sit unused in
  `awards_recent.jsonl`.

### B1. Precedent retrieval

- **Question:** given a case, find past awards that turned on the same grounds.
- **Data:** 200 queries drawn from 4 held-out source documents.
- **Methods:** random baseline; **BM25** (classic keyword search); **BGE-M3**
  (a neural model that turns text into vectors and finds near neighbours: "dense
  retrieval"), used as downloaded with no training; and the two combined by
  reciprocal-rank fusion (**RRF**).
- **Metric:** **nDCG@10**, which scores the top 10 results, giving more credit
  to relevant results ranked higher. Relevance is a **proxy**, not human
  judgement: 2 if two awards plead exactly the same set of denial grounds, 1 if
  the grounds overlap by Jaccard ≥ 0.5, 0 otherwise. 41.2% of the corpus is
  "relevant" to the average query under this proxy, because 70% of awards plead
  one ground, so random scores 0.29.
- **Result (`docs/STATUS_REPORT.md` §3; differences from `reports/02` §6):**
  random 0.2875, BM25 0.3497, **BGE-M3 0.4585**, RRF 0.4353. BGE-M3 − random
  **+0.171 [+0.136, +0.206]**; BM25 − random +0.062 [+0.031, +0.094]; BGE-M3 −
  RRF +0.023 [−0.003, +0.050], not established.
- **Means:** dense retrieval works better than keyword search, with no training.
  The lift over random is the result, not the absolute score.
- **Caveat:** the 200 queries come from only 4 documents. Intervals treat
  queries as independent, which they are not, so the true intervals are wider.
  The relevance proxy has never been checked against human judgement.
- **Withdrawn:** "the hybrid is worse than dense alone" (interval includes zero);
  the first nDCG of 0.72 (bug 4: a proxy marking 52.7% of the corpus relevant).

### B2. Predicting the outcome of a dispute, and how sure to be

- **Question:** from an award's facts (before the decision), predict whether
  the complaint is allowed; and is the model's stated confidence honest?
- **Data:** 2,308 health awards from 20 source documents. Five-fold
  cross-validation, grouped by document: the data is split five ways, each fold
  tested on documents the model never trained on.
- **Methods:** majority-class baseline; logistic regression on metadata
  (insurer, centre, year, amount, grounds); LightGBM (a gradient-boosted tree
  model) on metadata; LightGBM on metadata plus **TF-IDF** word features.
  **Isotonic calibration** is a post-processing step that maps stated
  confidences onto observed accuracy. It is fitted on separate documents from
  both the training and the test fold.
- **Metric:** accuracy; **ECE** (expected calibration error, the average gap
  between stated confidence and actual accuracy).
- **Result (current, n = 2,308, `reports/02` §3):**

| Arm | Accuracy | Clustered 95% CI |
|---|---|---|
| LightGBM + TF-IDF | 0.847 | [0.757, 0.911] |
| LightGBM | 0.834 | [0.739, 0.899] |
| logistic regression | 0.789 | [0.675, 0.866] |
| majority | 0.466 | [0.313, 0.588] |

  All three models beat majority by 32 to 38 points. LightGBM beats logistic
  regression (+4.5 to +5.8). TF-IDF over metadata: +0.013 [−0.012, +0.046],
  **not established**. Clustering makes the interval 5.2 times wider than the
  naive one; the effective sample size is about 111, not 2,308.
- **Calibration, the main finding:** raw ECE **0.1227 [0.075, 0.194]**, after
  isotonic **0.0719 [0.034, 0.136]** (10 equal-mass bins). In the 0.8 to 0.9
  confidence bin, 82 predictions at mean confidence 0.849 are **50.0%**
  correct: a coin flip announced with 85% confidence. The model is
  overconfident in every bin, which is why ECE does not change with the number
  of bins.
- **Means:** a model can be 85% accurate overall and badly overconfident on
  exactly the cases a user would care about. Any "chance of winning" shown to
  a user must be calibrated and shown with its uncertainty.
- **Superseded:** n = 2,209 results (accuracy 0.852 etc.), computed on a corpus
  state that no longer exists (`reports/01` §5).
- **Withdrawn:** first accuracy 0.917 (bug 1), ECE 0.0000 (bug 2), majority
  0.812 (bug 3); "TF-IDF beats metadata".

### B3. Reading a hospital bill: not run

Blocked on real bills; none were obtained. The owner decided (D8) that B3 runs on
**synthetic bills only**, clearly labelled, as task R7. No number exists.

### B4. The verification ladder: which checker improves an LLM's answer? (current: n = 100)

- **Question:** an LLM drafts a settlement; a checker reviews it; if the checker
  flags it, the answer is replaced. Which checker improves accuracy?
- **Data:** 100 synthetic claims; one draft per claim per generator (Anthropic,
  Google), shared by every checker, so the checkers are compared on identical
  drafts. 1,500 calls, $3.38.
- **Checkers ("rungs"):** the deterministic gate; a line-item gate (requires
  per-head working); **self-consistency** (sample several answers and take the
  majority); **chain-of-verification** (the LLM writes and answers questions
  about its own draft); an **LLM judge** (a second LLM approves or corrects).
- **Metric:** exact rate before and after checking; miss rate (wrong drafts not
  flagged); false-alarm rate (correct drafts flagged).
- **Result (current, `reports/05` §4):**

| Rung | Δ exact | 95% CI | False alarms |
|---|---|---|---|
| deterministic gate, Google drafts | **+42.0** | [+32, +52] | **0%** |
| deterministic gate, Anthropic drafts | **+38.0** | [+29, +47] | **0%** |
| line-item gate, Google / Anthropic | +48 / +41 | | **100% / 98%** |
| self-consistency | +6, +10 | span zero | 28–52% |
| chain-of-verification | +8, −9 | span zero | 26–37% |
| judge @ Claude Haiku | 0.0 | [0, 0] | 0%; misses 100% [93, 100] and 98% [89, 100] |
| judge @ Gemini | **−27, −29** | [−36, −18], [−38, −20] | 58–60% |

- **Means:** the deterministic gate is the only checker that reliably helps,
  and it never flags a correct answer. Claude Haiku as judge approves
  everything (a rubber stamp); Gemini as judge rejects correct answers and makes
  things worse. **No LLM should be the main checker of another LLM's
  arithmetic.**
- **Must not be claimed:** "line-item reconciliation improves accuracy by 48
  points". It flags nearly every answer, so its gain is just falling back to the
  engine. What it does show: models mis-copy the bill they are given (by ₹20 to
  ₹870 on nearly every claim), and their stated totals contradict their own
  working (by up to ₹16,970). Anthropic's working reconciles on 43 of 100
  claims, Google's on 0 of 98.
- **Superseded (n = 26):** gate +11.5 [+0.0, +26.9], adjusted p = 0.625,
  withdrawn in Phase 2 and restored at n = 100.

### Phase 4. Has an LLM memorised the awards? (contamination)

**Contamination** means the test data was in the model's training data, which
would inflate its scores. Three probes (`reports/04`):

1. **Date split, impossible.** Compare awards published before and after a
   model's training cutoff. Every award predates every evaluated model's cutoff
   (the corpus ends in 2023); 0 of 6 candidate cutoffs give a usable split.
2. **Guided completion.** Give the model the first 1,200 characters of an award,
   with and without its case identifier, and measure how closely it continues
   the real text (ROUGE-L, a word-overlap score). Memorisation shows as a
   **gap** in favour of the identifier. Current: Claude Haiku **−0.0030
   [−0.0074, +0.0013]**, n = 115, null; Gemini Flash-Lite **+0.0073 [+0.0002,
   +0.0143]**, n = 200, a small positive gap, about 3.7% of its 0.197 baseline.
   Neither model completes older awards better than recent ones (Gemini old −
   recent −0.0030 at n = 160 per group). So the Gemini gap looks like the
   identifier being informative (it names the year, centre and insurer), not
   recall.
3. **Exchangeability test** (Oren et al., 2024), on the open model Qwen2.5-0.5B
   because the API models give no word probabilities. A model trained on a
   dataset prefers its published order. Uncontrolled, it looked overwhelming
   (Fisher p = 2.2 × 10⁻²¹). With a control ordering that is equally coherent
   but never published (awards sorted by insurer), the excess is **t = +1.26,
   p = 0.21 at 60 sequences**: a well-powered null. The control is the
   finding, and it applies to any corpus that groups related documents.

- **Means:** no evidence of contamination large enough to explain any result,
  but it cannot be ruled out by date, and the exchangeability result is about
  a small open model, not Claude or Gemini.
- **Withdrawn:** the Gemini "recency gradient" (+0.0108 at n = 80, reversed to
  −0.0030 at n = 160); the exchangeability excess p = 0.053 (25 sequences),
  which became p = 0.21 at 60.
- **Not run:** the Anthropic prompt-paraphrase study (~$12.93, task R5).

### Phase 6. Measuring room for disagreement in policy wordings

- **Question:** how much room does a wording leave for two honest readers to
  disagree? And does that predict disputes?
- **Data:** 93 health wordings from 5 insurers.
- **Detectors (deterministic):** D1 terms used but never defined; D2
  discretionary phrases ("in the opinion of the Company"); D3 cross-reference
  depth and references to clauses that do not exist; D4 IRDAI standard
  exclusions restated without their code.
- **Result (`reports/06`, current after the bug 20 fix):** 75 of 93 wordings
  (81%) contain discretionary language; "in the opinion of the Company" accounts
  for 72 of 122 occurrences, "at the sole discretion" for 2. **50.5% [40.6%,
  60.5%]** restate a standard exclusion without its code. 48 of 93 have at
  least one dangling cross-reference. Median 276 numbered clauses. Median 30
  undefined repeated terms (an upper bound on 9 scanned documents).
- **Predictive test: not possible.** Only 2 insurers have both a wording here
  and 20 or more decided health awards. Two points are not a correlation, and
  none is claimed. (Task R8 retries the link through product names.)
- **Means:** these detectors measure interpretive room, not unfairness. Nothing
  here licenses calling a wording "unfair".
- **Withdrawn:** "median defined terms is 0" (bug 20).

---

## 5. Every trained model

*Pending the measured inventory (`docs/INVENTORY.md`). Filled in B3.*

## 6. Every dataset

*Pending; refers to the 67-dataset register `docs/data_catalogue.html` and flags
changes. Filled in B3.*

## 7. Every library

*Pending; generated from the lock file / `pip freeze`. Filled in B3.*

---

## 8. Every bug found (1 to 20)

Every one of these was **silent**: no error message, just a plausible wrong
number or file. Each is now pinned by a test that is shown to fail when the bug
is put back (`scripts/verify_silent_bugs.py`, 20 of 20 verified).

| # | What it was | How it was caught | What it would have done |
|---|---|---|---|
| 1 | B2 tested on one held-out split of 4 documents whose base rates ranged 64% to 100% | Accuracy 0.917 looked too good; the test documents' class balance was checked | Overstated outcome-prediction accuracy (0.917 against ~0.85 honestly) |
| 2 | B2's calibration was fitted on the same predictions it was scored on | The *majority baseline* also reached ECE 0.0000, impossible for a constant predictor | Claimed perfect calibration; hid the project's main B2 finding (overconfidence) |
| 3 | B2's majority baseline predicted the minority class | A constant predictor scored 0.812 against a ~47% base rate | Made the models' lift over baseline look far smaller and wrong |
| 4 | B1's relevance proxy marked 52.7% of the corpus relevant to every query | nDCG 0.72 for keyword search was implausible; checked what random scored | A meaningless retrieval score of 0.72 |
| 5 | A3's ladder ranking was read from single runs whose seed-to-seed spread (±0.09) exceeded the gaps | Two runs of the same model on the same data scored 0.746 and 0.838 | A false ranking of encoders (e.g. bert-base above legal-bert) |
| 6 | The product code (UIN) was empty across 3,499 documents: a word-boundary in the regex failed on `%20` in URLs | A whole column was blank | No way to link policies to products |
| 7 | CIS documents classified as "other": a word-boundary failed on `_` in filenames | 97 CIS found where 269 existed | Two thirds of the CIS corpus missing |
| 8 | A 190-character filename aborted a 2,528-file download at file 2,387 | A download that stopped 94% through | Silent loss of 141 documents |
| 9 | Scanner-probe URLs with embedded quotes broke the CSV round-trip | The manifest shrank from 44,162 rows to 28,308 | Lost a third of the life-policy manifest |
| 10 | Unknown sum insured treated as ₹0 | An *unbound* policy paid less than a capped one | Engine under-paid on 66 of 76 real specs; ₹12,320 too low on the probe claim |
| 11 | 76 PolicySpecs written to 71 files: truncated filenames collided | 76 writes cannot leave 71 files | 5 specs silently overwritten |
| 12 | A1's cost counter kept only the last provider's total | Asked what 12 × 4 × 3 × 3 must equal | Reported 144 calls / $0.058 for a run of 432 / $0.697. No result changed; spend understated |
| 13 | The gate checked only upper bounds | Perturbation study | Caught 0 of 704 under-payments, the claimant-adverse direction |
| 14 | The award splitter only knew the old layout; 238 PDFs from 2018–2023 (5 GB) parsed to one award | Checking why no recent awards existed | 8,612 awards (3,527 dated 2018+) missing from the corpus |
| 15 | A1's paraphrase run overwrote the 150-claim run's results file | The main run's file contained the wrong run | Per-claim records of a $5.83 run lost; only its console log survives |
| 16 | `run_contamination.py --recency` rewrote the whole results file | The guided-completion table had no file behind it | A paid probe's results deleted |
| 17 | A probe kept calling for 30 minutes after the account ran out of credit, recording failures without reasons | n = 82 of 120 with a tidy interval; credit check reported money remaining | A dead run reporting a confidence interval; budget guards trusting a figure that tracks the key's cap, not the balance |
| 18 | Life entailment set built one example set per award *row*; 2,622 of 5,930 life rows were duplicates | Within-split duplicate check | Life test set 738 examples where 294 were distinct; all Phase 7 headlines withdrawn |
| 19 | Negative sampler stepped by 7 through exactly 7 options, repeating the same negative | Same check | Duplicate negatives on every award pleading one ground |
| 20 | Definitions parser could not read "2.1"-style numbering | Median of **zero** defined terms across 93 wordings, implausible | D1 undefined-term counts inflated on 12 wordings |

Numbering follows `scripts/verify_silent_bugs.py`. (One inconsistency in the
handoff: `docs/STATUS_REPORT.md` §3 calls the A1 "MAE ₹0 for empty outputs"
problem "the eleventh silent bug", but the harness's #11 is the filename
collision. The MAE problem was caught before it reached a result and is not
in the harness.)

**Found during this drafting, not yet numbered:** `results/paper_tables.json`
has **empty** `phase2_underpowered` and `phase2_current` sections. The script
`scripts/merge_paper_tables.py` moves the Phase 2 tables into those keys; run a
second time, it finds nothing to move and writes empty dicts. The B2, A3 and B1
Phase 2 tables (clustered intervals) are therefore missing from the file the
paper is meant to be regenerated from. The numbers survive in `reports/02`, and
`scripts/analyse_phase2.py` can regenerate them from stored predictions with no
API spend. Same pattern as bugs 15 and 16. To be fixed and revert-verified as
bug 21 (Track B, research scripts).

---

## 9. What is not done, and why

| Item | Why not | Plan |
|---|---|---|
| B3 bill reading | No real bills; the owner chose synthetic only (D8) | R7, low priority |
| 211 health wordings → PolicySpecs | Not started before handoff | V1 step 1 (Track B, B4) |
| Gold PolicySpecs (A2 accuracy) | Needs human time; fill rate is not accuracy | R6 "silver, human-audited", after the demo |
| 8,249 recent life awards in Phase 7 | Not started | R2 |
| Anthropic paraphrase study; guided completion n = 200 on Anthropic | Unaffordable before the top-up (~$12.93) | R5, cap $14 |
| Exchangeability on a larger model | Only Qwen2.5-0.5B run | R3 |
| 56 "uncertain" CIS | Not re-checked | R4 |
| Phase 6 predictive test | Only 2 insurers link | R8 via product names |
| Line-item reconciliation as a usable checker | Too strict: flags ~100% | Separate "wrong" from "does not reconcile" (not scheduled) |
| LIC policy documents | Wayback throttled every attempt; recorded as throttled, not empty | not scheduled |
| A3 hyperparameter tuning; dev split unused | Fair comparison at one arbitrary setting | Limitation in the paper |
| B1 human relevance judgements | None exist | Limitation |
| Licence clearance | Professor reports permission (D7); written confirmation pending | `docs/PERMISSIONS.md` |
| Product features V0–V4, W1–W5 | This build plan | Tracks A and B |

---

## 10. Glossary

| Term | Meaning |
|---|---|
| **Accuracy** | Share of items the model gets right |
| **Admissible amount** | What remains after non-payables, room cap, proportionate deduction and sub-limits, before the SI cap, deductible and co-pay |
| **Award** | A written decision of the Insurance Ombudsman on a complaint |
| **Benjamini-Hochberg (BH)** | A correction applied when many comparisons are tested at once, so some do not look significant by chance |
| **BGE-M3** | A public neural text-embedding model used for dense retrieval |
| **BM25** | Classic keyword-based search scoring |
| **Calibration** | Whether a model's stated confidence matches how often it is right |
| **Chain of thought (CoT)** | Prompting an LLM to reason step by step in prose |
| **Chain-of-verification (CoVe)** | The LLM writes and answers checking questions about its own draft |
| **CIO** | Council for Insurance Ombudsmen; publishes the awards |
| **CIS** | Customer Information Sheet: the insurer's mandated short summary of a policy |
| **Cluster bootstrap** | Estimating an interval by resampling whole groups (documents, claims) rather than individual rows |
| **Co-pay** | Percentage of the remaining amount the insured pays |
| **Confidence interval (95% CI)** | Range the true value probably lies in; a difference whose interval includes zero is not established |
| **Contamination** | Test data having been in a model's training data |
| **ContractNLI** | Public dataset of contract entailment examples (607 NDAs, 10,319 examples) |
| **Cumulative bonus** | Extra sum insured earned for claim-free years |
| **D1–D4** | The four wording detectors: undefined terms, discretionary language, cross-reference depth, exclusion conformance |
| **D_lo / D_hi** | The least and greatest total deduction the gate can prove possible |
| **Deductible** | Flat amount the insured bears before the insurer pays |
| **Design effect** | How much clustering inflates the variance; effective n = n ÷ design effect |
| **Deterministic** | Same input always gives the same output; no randomness or model |
| **Dev split** | Data set aside for tuning; here, unused |
| **ECE** | Expected calibration error: average gap between confidence and accuracy |
| **Encoder** | A mid-sized neural network that reads text and outputs a label |
| **Entailment (NLI)** | Deciding whether one text supports, contradicts or is silent on another |
| **ENTAILED / CONTRADICTED / NOT_MENTIONED** | The three A3 labels: ground upheld / rejected / never raised |
| **Exact rate** | Share of claims where an answer equals the engine's to the paisa |
| **Exchangeability test** | A contamination test: does a model prefer a dataset's published order over shuffles? |
| **False alarm** | A checker flagging a correct answer |
| **Fill rate** | Share of fields an extractor fills; not the same as correctness |
| **Fine-tuning** | Further training a pretrained model on this task |
| **Gate** | The deterministic verifier that proves an interval for the payable |
| **Guided completion** | A contamination probe comparing continuations with and without the document's identifier |
| **InLegalBERT** | An encoder pretrained on Indian legal text |
| **IRDAI** | Insurance Regulatory and Development Authority of India |
| **Isotonic calibration** | A post-processing step that remaps confidences to match observed accuracy |
| **Jaccard overlap** | Shared items ÷ all items across two sets |
| **LightGBM** | A fast gradient-boosted decision-tree model |
| **LLM** | Large language model (Claude, Gemini) |
| **Macro-F1** | F1 averaged across classes, so rare classes count equally |
| **McNemar test** | Paired test of whether two models differ in which items they get right |
| **MDE** | Minimum detectable effect: the smallest difference an experiment could reliably detect |
| **Metamorphic relation (MR)** | A rule for how the output must change when the input changes in a known way |
| **Miss rate** | Share of wrong answers a checker fails to flag |
| **ModernBERT-large** | A larger (396M-parameter) modern encoder |
| **nDCG@10** | Retrieval score over the top 10 results, rewarding relevant results ranked higher |
| **Non-payable items** | The 145 items IRDAI says insurers never pay (gloves, admission charges, etc.) |
| **PAL** | Program-aided language model: the LLM writes code that computes the answer |
| **Paraphrase study** | Re-running with reworded but equivalent prompts to see how much the score depends on wording |
| **PED** | Pre-existing disease; usually a 24–48 month waiting period |
| **PolicySpec** | The project's structured, clause-cited record of a policy's terms |
| **Proportionate deduction** | If the room exceeds its cap, associated charges are scaled down by the same ratio |
| **Repudiation** | Refusal of the whole claim |
| **ROUGE-L** | A word-overlap score between two texts |
| **RRF** | Reciprocal-rank fusion: merging two rankings |
| **Seed** | The random starting point of a training run; different seeds give different models |
| **Self-consistency** | Sampling several LLM answers and taking the most common |
| **Silent bug** | A bug that produces a plausible wrong number rather than an error |
| **Sub-limit** | A cap on a specific procedure (e.g. cataract) |
| **Sum insured (SI)** | The maximum the policy pays in a year; also the base for percentage caps |
| **Synthetic claim / bill** | Generated by code, not from a real patient |
| **TF-IDF** | Word-frequency features for text |
| **TPA** | Third-Party Administrator: processes claims for insurers |
| **Trace** | The engine's step-by-step record of every deduction with its clause |
| **UIN** | Unique Identification Number IRDAI assigns to each insurance product |
| **Waiting period** | Time after policy start before certain conditions are covered |
| **Wilson interval** | A standard interval for a proportion that behaves well with small samples |
| **Wording** | The full policy contract text |
| **Zero-shot / few-shot** | Prompting with instructions only / with a few worked examples |
