# Bima Sahayak, explained

Written for someone who will explain this project to its owner, who is not an
ML specialist. Every technical term is explained the first time it appears and
again in the glossary (section 10). Every number names the file it comes from.
Where something was not recorded, this document says "not recorded" rather
than reconstructing it. Companion files: `docs/INVENTORY.md` (every library,
model and data file with sizes and hashes), `docs/PAPER_FACTS.md` (the
paper-facing detail) and `reports/HEADLINE_NUMBERS.md` (every quotable
number).

Status labels used throughout:

- **current**: the number the paper should use.
- **superseded**: replaced by a larger or corrected run; kept because the paper
  reports the change as a lesson.
- **withdrawn**: shown to be wrong or unsupported; must not be claimed.

Written 13–14 October 2026 from the repository at `main`, the reports
`reports/00` to `reports/08`, the files in `results/` and `runs/`, and
re-analyses that need no API calls.

> **Three things learned while writing this, which change what can be
> claimed.** (1) The A3 health test set overlaps its training set: one
> Ombudsman book was in the corpus twice under different filename casing
> (section 4, A3). (2) The B4 gate's improvement comes from replacing flagged
> answers with the engine's, which is also the answer key (section 4, B4).
> (3) Every LLM experiment used one nested sequence of synthetic claims, so
> there was never a separate set to tune prompts on (section 6).

---

## 1. The system in one page

Bima Sahayak ("insurance helper") helps an Indian health-insurance policyholder
understand what their policy will pay, why a claim was cut or denied, and what
to do about it.

**What goes in**

- A **policy**: the insurer's documents. The short summary every insurer must
  publish is the **CIS** (Customer Information Sheet); the full contract is the
  **policy wording**. The system turns either into a structured record called
  a **PolicySpec**: sum insured, room-rent cap, co-pay, waiting periods,
  exclusions and so on. Every field carries the clause and page it came from,
  or is marked "absent".
- A **claim**: the hospital bill as line items (room, doctor, pharmacy…),
  dates, diagnosis, and whether the condition was pre-existing.
- Optionally, the user's **question** or **dispute**.

**What comes out**

- The amount the policy should pay, with every deduction listed, its rupee
  amount and the clause that allows it (the **trace**).
- A **proven interval**: the range the payable amount must lie in, so an
  insurer's settlement, or an LLM's answer, can be checked.
- For disputes: similar past Ombudsman decisions (**precedents**), an
  estimate of how such disputes usually end, and whether the insurer's stated
  reason is supported by the facts (**entailment**).

**Three kinds of component, kept separate on purpose**

| Kind | What it is | Where it is used | Can it be wrong? |
|---|---|---|---|
| **Deterministic code** | Ordinary rules in Python. Same input, same output, every time | The claims engine (every rupee figure), the verification gate, the parsers, the wording detectors | Only through a bug, which the tests and metamorphic checks are there to catch |
| **Trained models** | Small neural networks and tree models trained on this project's data, running locally with no internet | A3 entailment, B2 outcome prediction, B1 precedent search | Yes, statistically; each has a measured accuracy with an interval |
| **LLM calls** | Large language models (Claude, Gemini) reached over the internet | A2 extraction of CIS fields; the experiments that test LLMs (A1, A3 prompted, B4); planned explanations and letters | Yes, often. The project's main finding is how often, and that they must not be trusted with arithmetic |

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
  Q --> R[B1 precedent search<br/>BM25]
  Q --> N[A3 entailment model<br/>InLegalBERT]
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

Source: `src/bima/engine/claims.py` (354 lines). The engine applies the
policy's rules **in the order an Indian TPA applies them**. A **TPA**
(Third-Party Administrator) is the company that processes claims for insurers.
The order matters: applying the co-pay before the sum-insured cap, for
example, changes the answer by thousands of rupees. Every amount is rounded to
the paisa, half-up, at each step, as insurers do. The engine reads 8 of the
PolicySpec's 23 fields (`docs/PAPER_FACTS.md` item 11).

### The worked example: "the room upgrade"

From `prototype/scenarios.json`, run through the real engine on 13 October 2026.

- **Policy:** sum insured ₹5,00,000; room rent capped at 1% of the sum insured
  per day (= ₹5,000/day); 10% co-pay on every claim; no deductible;
  proportionate deduction applies; pharmacy, consumables and implants are
  exempt from it.
- **Claim:** appendicitis surgery, 4 days (10 to 14 June 2024), in a Deluxe
  Room at ₹10,000/day, twice the entitlement. Gross bill **₹2,61,000**.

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
| 1 | **Admissibility**: can the claim be paid at all? | `waiting_periods` (initial, pre-existing disease (PED), specific disease, maternity); from the claim: months since policy start, pre-existing flag, accident flag, diagnosis | If the admission falls inside an applicable waiting period, the claim is **repudiated** (refused in full), citing the IRDAI exclusion code (Excl01, 02, 03, 18). Accidents are exempt from the initial and specific-disease periods. (The policy's `exclusions` list is **not** read here, although the module docstring says it is) | Passes |
| 2 | **Non-payable items** | none from the policy; the authority is the IRDAI list of 145 items insurers may never pay (circular IRDAI/HLT/REG/CIR/193/07/2020, Annexure I), in `src/bima/reference/non_payable.py` | Subtract the lines the matcher marks non-payable | −₹4,500 → ₹2,56,500 |
| 3 | **Room rent cap** | `room_rent.normal_room` (or `.icu` for ICU stays), `sum_insured` when the cap is a percentage of it | excess = (charged rate − entitled rate) × days | (10,000 − 5,000) × 4 = −₹20,000 → ₹2,36,500 |
| 4 | **Proportionate deduction** | `room_rent.proportionate_deduction_applies`, `room_rent.proportionate_deduction_excluded_heads` | If the room exceeded its cap, every *associated* charge (not room or ICU, not an exempt head) is scaled by entitled ÷ charged room rate. cut = (associated heads) × (1 − ratio). If the policy does not say which heads are exempt, the engine uses a common default and **warns** | ratio 0.5; associated = 83,000 + 28,000 + 20,500 + 12,000 = 1,43,500; cut **−₹71,750** → ₹1,64,750 |
| 5 | **Sub-limits** | `sub_limits` | If the diagnosis names a sub-limited procedure, cap the running total | none |
| 6 | **Sum-insured cap** | `sum_insured`, `cumulative_bonus_pct`; from the claim, amount already used | available = SI × (1 + bonus%) − used | ₹5,00,000 available; no cut |
| 7 | **Deductible** | `deductible` | subtract the flat amount, at most the running total | ₹0 |
| 8 | **Co-pay** | `co_pay` (percent; always, above an age, or zone mismatch), `zone` | cut = running total × percent | 10% × 1,64,750 = −₹16,475 → **₹1,48,275 payable** |

The family loses ₹1,12,725 of a ₹2,61,000 bill. The largest single cut is the
**₹71,750 proportionate deduction**, 3.6 times the ₹20,000 room excess that
caused it. The same treatment in a ₹5,000/day room (`within_entitlement`
scenario) bills ₹2,41,000 and pays **₹2,12,850**: the room choice alone costs
₹64,575 in payable amount.

### The trace the example produces

```
Claim PROTO-0001: partially_payable
  Gross billed                261,000.00
  Non-payable items            -4,500.00   ->   256,500.00 [IRDAI/HLT/REG/CIR/193/07/2020 Annexure I]
  Room rent excess            -20,000.00   ->   236,500.00 [CIS.5]
  Proportionate deduction      -71,750.00   ->   164,750.00 [4.3]
  Co-pay (10%)                -16,475.00   ->   148,275.00 [CIS.6]
  Payable                     148,275.00
```

The bracketed codes are clause citations carried from the PolicySpec (`CIS.5`
= section 5 of the CIS; `4.3` = clause 4.3 of the wording). Each step also
carries a plain explanation, for example "Associated charges scaled by 0.5000
(entitled rate / charged rate) across doctor, investigation, nursing, ot;
exempt: consumables, implant, pharmacy".

Reproduce (from the repository root, `src` on `PYTHONPATH`):

```
python -c "import json,sys; sys.path.insert(0,'prototype'); import app; s=json.load(open('prototype/scenarios.json',encoding='utf-8'))[0]; print(app.run({'policy':s['policy'],'claim':s['claim']})['explain'])"
```

### Two design choices worth explaining to the owner

- **Unknown is not zero.** If a policy's sum insured is unknown, a "1% of sum
  insured" room cap cannot be worked out. An earlier version treated unknown
  as ₹0, which deducted the whole room charge and, through proportionate
  deduction, almost everything else; it under-paid on 66 of 76 real policies
  (silent bug 10). The engine now skips the cap and warns that its figure is an
  upper bound.
- **Defaults are announced.** When a policy imposes proportionate deduction
  but does not say which charges are exempt, the engine applies a common
  default and says so. In this corpus 29 of the 38 health wordings that impose
  proportionate deduction (76%) never name the exempt heads.

---

## 3. The verification gate

Source: `src/bima/eval/gate.py`. Study: `reports/03_verification.md`,
`results/gate_study.json`, `results/gate_soundness.json`.

### What it is for

The gate checks a proposed settlement (from an LLM, an insurer, anyone)
**without knowing the right answer**. It proves, from the policy and the bill
alone, that the payable amount P must lie in an interval, and flags any answer
outside it. No model calls; it costs nothing.

### How the interval is built

B is the gross bill. The gate walks the engine's eight stages twice:

- **D_lo**: the deductions that **must** happen: non-payable items, the room
  excess, the sum-insured cap, the deductible, and the co-pay if its condition
  is definitely met.
- **D_hi**: every deduction that **could** happen, each at its maximum: all of
  the above plus the proportionate deduction (using the policy's stated exempt
  heads if it states them, otherwise assuming nothing is exempt), the tightest
  sub-limit that could apply, and any conditional co-pay at its full rate.

Then **B − D_hi ≤ P ≤ B − D_lo**, widened by ₹0.50 because the engine rounds
to the paisa at each of eight steps and exact arithmetic does not.

On top of the interval the gate checks: P is not negative and not above the
bill; a repudiated claim pays exactly zero; an admissible claim with a covered
charge cannot pay ₹0; and, when the answer comes with per-head working,
**line-item reconciliation** (allowed + deducted = billed per head; heads sum
to the bill; allowed heads sum to the stated payable; non-payable heads are
allowed nothing).

### Why two-sided

The first gate checked only upper bounds. A settlement that was too **low**
passed every check: 0 of 704 under-payments caught (176 payable claims × 4
sizes), blind in exactly the direction that costs the policyholder money. The
rebuilt gate catches **704 of 704**. A **false alarm** (flagging a correct
answer) matters, because a flagged answer is replaced by the engine's; there
are **zero**: 0 of 200 in the study, 0 of 240 in the unit tests, and,
measured on 14 October, **0 of 560** over seven seeds and **0 of 4,000** over
twenty further seeds (`results/gate_soundness.json`; the reports had cited the
560 figure before any such test existed).

| Perturbation of the correct payable | Old gate | New gate |
|---|---|---|
| −100%, −50%, −10%, −1% | 0 / 176 each | **176 / 176 each** |
| +1% | 100 / 176 | 105 / 176 |
| +10% | 104 / 176 | 109 / 176 |
| +50% | 161 / 176 | 161 / 176 |
| +100% | 171 / 176 | 171 / 176 |

### What makes it wide: the 24.7% case

On the room-upgrade example the gate proves **₹1,48,274.50 ≤ P ≤
₹2,12,850.50**, an interval **24.7% of the bill** wide. The lower end is exact,
because D_hi includes the ₹71,750 proportionate deduction. The upper end is the
answer *without* it, (2,61,000 − 4,500 − 20,000) × 0.9 = ₹2,12,850, because
D_lo treats proportionate deduction as "could happen". So a settlement 10%
above the engine's passes. The prototype shows that width rather than hiding
it.

Across 176 claims the gate pins the payable **to within paise on 105 (60%)**.
Median width 0.0000 (0.0000118), interquartile range 0.140, mean 0.0716,
worst decile 0.31, maximum 0.428. The distribution is **bimodal**: the 104
claims with no room-cap breach are all pinned (widest 0.00003); the 72 breach
claims have a median width of 0.15, and every over-payment missed at +1% or
+10% is one of them. Hence **tight below, loose above**: under-payment is
always caught; modest over-payment on a room-breach claim usually is not.

(Observation, not acted on: when the policy states both that proportionate
deduction applies and which heads are exempt, the deduction is determined and
D_lo could include it, shrinking such cases to near zero width. The gate is
Track A's; this is in `PARKING_LOT.md`.)

### Metamorphic relations

A **metamorphic relation** says how the answer must change when the input
changes in a known way. It needs no correct answer. Source:
`src/bima/eval/metamorphic.py`; 200 synthetic claims (`results/gate_study.json`):

| ID | Relation, one line | Checked | Passed | Skipped |
|---|---|---|---|---|
| MR1 | Raising a payable charge by d raises the payable by between 0 and d | 200 | 200 | 0 |
| MR2 | More sum insured never pays less, and the payable stops rising once every SI-based cap is passed | 200 | 200 | 0 |
| MR3 | Removing a non-payable line changes nothing | 200 | 200 | 0 |
| MR6 | Multiplying every rupee by k multiplies the payable by exactly k | 200 | 200 | 0 |
| MR7 | Shuffling line items, or running twice, changes nothing | 200 | 200 | 0 |
| MR8 | One day inside the binding waiting period pays 0; one day past it pays more | 41 | 41 | 159 |
| MR10 | Changing co-pay c → c′ scales the payable by (1 − c′)/(1 − c) | 176 | 176 | 24 |
| MR11 | Charging the room at exactly the cap never pays less than above it | 81 | 81 | 119 |
| MR12 | A policy at least as generous on every term never pays less | 200 | 200 | 0 |

**Numbering:** the build plan asks for "MR1 to MR13". Until 11 Nov 2026 the
repository had nine (no MR4, 5, 9 or 13); Track A's A0 added the four, so there
are **thirteen**, each killing a planted mutant. MR4, 5, 9 and 13 pass 200/200
on the seed-11 claims and 300/300 on seed 7 (`reports/A0_engine_fixes.md` §2;
the table above lists the original nine). MR8 checks the 41 pre-existing claims
and skips the 159 that are not (`reports/03` §7 gives the reason the other way
round).

Each relation is also run against a deliberately broken engine and must fail.
Six kinds of defect are caught this way that pass every bound check in the
gate: a hard-coded threshold (MR6), an order-dependent total (MR7), a sign
error on the SI cap (MR12), an over-reacting payable (MR1), a non-payable line
leaking 10% (MR3), a co-pay on the wrong base (MR10). Two relations were first
stated wrongly and the engine corrected them: the sum insured is both a
ceiling and the base for room and sub-limit caps (MR2), and the binding
waiting period is often the 36-month PED one (MR8).

**Not covered by any of this:** every synthetic claim uses one policy
template, the ICU path is never generated, and policy `exclusions` are never
applied.

---

## 4. Every experiment

**A** experiments compare ways of doing a task; **B** experiments build a
capability. For each: question, data, methods, metric, result with its 95%
interval, and what it means. A **95% interval** is the range the true value
probably lies in; a difference whose interval includes zero is not
established.

Two statistical ideas recur. **Independent units:** A1 made 432 calls on 12
claims; the sample size is 12. **Clustering:** awards from one source document
resemble each other, so intervals resample whole documents or awards (a
**cluster bootstrap**).

### A1. Can an LLM compute a claim settlement? (current: n = 150)

- **Question:** given a policy and a bill, does an LLM get the payable exactly
  right, and which prompting method works best?
- **Data:** synthetic claims (section 6), 150 × 4 methods × 2 repeats × 2
  providers = 2,400 calls ($5.83); plus a paraphrase study, 150 × 4 methods ×
  5 rewordings on Google (2,992 calls, $1.25).
- **Methods:** the engine (control); **PAL** (the LLM writes Python that
  computes the answer); **CoT** (chain of thought: reasoning in prose);
  **structured JSON** (fill a fixed schema); **direct** (the number only).
  Claude Haiku 4.5 and Gemini 2.5 Flash-Lite through OpenRouter.
- **Metric:** exact rate (answer equals the engine's to the paisa).
- **Result (`results/paper_tables.json` → `A1_scaled`):**

| Arm | Exact | 95% CI (Wilson over claims) |
|---|---|---|
| engine | 100.0% | [97.5, 100.0] |
| PAL @ Claude | 82.3% | [75.8, 87.9] |
| CoT @ Gemini | 62.0% | [54.0, 69.4] |
| CoT @ Claude | 59.0% | [50.7, 66.2] |
| PAL @ Gemini | 39.0% | [31.2, 46.7] |
| structured @ Gemini | 6.0% | [3.2, 11.0] |
| direct @ Gemini | 2.7% | [1.0, 6.7] |
| direct @ Claude | 2.0% | [0.7, 5.7] |
| structured @ Claude | 0.0% | [0.0, 2.5] |

  PAL − CoT at Claude **+23.3 [+15.0, +31.3]**; CoT@Claude − structured@Gemini
  **+53.0 [+44.0, +61.7]**; CoT Gemini vs Claude +3.0 [−4.7, +10.3], not
  resolved. Paraphrasing moves "direct" 1.3–17.3% (16 points) but CoT only 4.
- **Means:** no LLM method matches the engine. Making a model fill a schema
  stops it computing. A single-prompt score for a fragile method describes the
  prompt.
- **Caveats:** the 150-claim run's per-claim records were destroyed (bug 15);
  its figures come from the preserved console log. The 12 claims used to debug
  prompts and token limits are claims 1–12 of these 150.
- **Superseded:** n = 12 (432 calls, $0.6969); every between-LLM claim was
  withdrawn at n = 12 (smallest detectable difference 70 points) and restored
  at n = 150. **Withdrawn:** "CoT at Google is the efficient frontier"; "144
  calls, $0.058" (bug 12).

### A2. Extracting policy fields from a CIS

- **Data:** 77 health CIS. **Methods:** regex/layout rules vs an LLM in JSON
  mode (Gemini 2.5 Flash-Lite according to the code default and docs; the run
  file does not record the model). **Metric:** **fill rate**, the share of
  fields that receive a value. Not accuracy: no answer key exists (task R6).
- **Result:** regex 18.0%, LLM **53.6%**, 77/77 schema-valid, $0.046 in total.
  Co-pay fill drops from 48% to 22% with the LLM, probably for the better (the
  regex picked up percentages that were not co-pays).
- **Follow-on:** 76 PolicySpecs; 10 executable at first (CIS documents state no
  sum insured); binding specimen schedules made 76/76 executable, with the
  assumed sum insured labelled `assumed:policy-schedule-not-available`.

### A3. Clause-denial entailment, health (current, with a leakage correction)

- **Question:** given the facts of an Ombudsman case (cut off before the
  Ombudsman's reasoning) and "the insurer validly denied this claim on ground
  X", did the Ombudsman uphold that ground (**ENTAILED**), reject it
  (**CONTRADICTED**), or never consider it (**NOT_MENTIONED**)? This is
  **entailment**: whether one text supports, contradicts or is silent on
  another. Labels come from scripts (outcome "dismissed" → ENTAILED, "allowed"
  → CONTRADICTED), not from people.
- **Data:** 3,419 examples from 1,022 health awards, split by source document:
  train 2,812 / dev 254 / test 353 (99 awards, 3 documents).
- **Methods:** five **encoders** (mid-sized networks that read text and output
  a label), **fine-tuned** (trained further on this task): bert-base,
  legal-bert, InLegalBERT (Indian legal text), InLegalBERT first trained on
  **ContractNLI** (public contract entailment data), ModernBERT-large; three
  **seeds** (training restarts) each. Against them, Claude Haiku and Gemini
  Flash-Lite **prompted** zero-shot and 3-shot.
- **Metric:** **macro-F1**, the average over the three classes of F1 (which
  balances wrong predictions against missed ones).
- **As reported (`reports/02` §4):** ModernBERT 0.839, InLegalBERT+CNLI 0.828,
  InLegalBERT 0.794, bert-base 0.774, legal-bert 0.774; prompted 0.557–0.683.
  "Even the weakest fine-tuned encoder beats the best prompted arm."
- **The leak (found 14 October):** one test document,
  `Mediclaim-Book14.pdf`, is the same book as the training document
  `MediClaim-Book14.pdf`, under different filename casing. Deduplication
  compared filenames case-insensitively in one folder, but the copy came back
  through another folder, and award ids are hashes of the filename, so every
  id-based leakage check passed. **212 of the 353 test examples (60 of 99
  awards) have a premise that is in the training set; 122 are exact copies.**
- **Re-scored on the 141 clean examples** (`scripts/audit_a3_leakage.py`,
  `results/a3_leakage_audit.json`; stored predictions, no retraining):

| Arm | Reported | Clean 141 [95% CI] |
|---|---|---|
| ModernBERT-large | 0.839 | 0.755 [0.672, 0.824] |
| InLegalBERT + ContractNLI | 0.828 | 0.727 [0.656, 0.788] |
| bert-base | 0.774 | 0.702 [0.620, 0.780] |
| legal-bert | 0.773 | 0.675 [0.587, 0.759] |
| InLegalBERT | 0.794 | 0.668 [0.594, 0.737] |
| zero-shot @ Claude | 0.670 | **0.705** [0.601, 0.801] |
| 3-shot @ Claude | 0.683 | 0.669 [0.557, 0.781] |
| zero-shot @ Gemini | 0.608 | 0.565 [0.469, 0.659] |
| 3-shot @ Gemini | 0.557 | 0.498 [0.420, 0.574] |

- **What holds now:** fine-tuned encoders beat **Gemini** prompting (9 of 10
  pairs exclude zero). The ContractNLI step helps InLegalBERT: **+0.059
  [+0.009, +0.109]** on the clean set. **What no longer holds:** "fine-tuning
  beats prompting decisively". Against **Claude** prompting, all 10 encoder
  differences include zero; zero-shot Claude is level with the encoders. The
  clean set is small (141 examples, 39 awards, 2 documents) and from different
  documents than the leaked ones, so some of the drop may be difficulty, not
  leakage; a clean re-split and retraining would settle it (a question for the
  owner: re-splitting a test set is on the plan's ask-first list).
- **Unchanged:** no comparison within the encoder ladder is established;
  ModernBERT vs InLegalBERT+CNLI is significant on 0 of 3 seeds. Speed: 4.5 ms
  per example for a 109M encoder vs ~1,100 ms for the API.
- **Withdrawn:** few-shot helps (+0.020, Claude) or hurts (−0.051, Gemini);
  "InLegalBERT beats bert-base, p = 0.0062" (seed 0 only).
- **Audit:** 3-shot examples came from train; dev was used for nothing; zero
  hyperparameter trials (`reports/01`).

### A3-life. The same task on life-insurance awards (Phase 7, current)

- **Data:** 2,314 examples from 3,308 distinct life awards; 1,870 / 29 / 415.
  **Checked: no train/test overlap** (0 test premises in train).
- **Result:** ModernBERT-large + ContractNLI best at **0.676** [0.622, 0.729]
  macro-F1. ContractNLI raises macro-F1 on 4 of 4 encoders (+0.021 to +0.043),
  but **no single interval clears zero**. The reported "significant on
  accuracy, adjusted p = 0.0062" pools the three seeds as if they were 1,245
  separate items (they are the same 415 three times), which overstates the
  evidence. ContractNLI lowers seed-to-seed variation on 3 of 4 encoders. The
  Indian-legal encoder buys nothing on life. CONTRADICTED is the hard class
  (best F1 0.411): those awards turn on long reasoning about whether a
  non-disclosure was material.
- **Withdrawn:** all four headlines of the first version (duplicate life rows,
  bugs 18 and 19).

### B1. Precedent retrieval

- **Data:** 200 queries from 4 held-out documents; corpus 1,236 health awards.
- **Methods:** random; **BM25** (keyword search); **BGE-M3** (a neural model
  that turns text into vectors; "dense retrieval"), untrained; both fused by
  **RRF** (reciprocal-rank fusion).
- **Metric:** **nDCG@10** (rewards relevant results near the top). Relevance
  is a **proxy**: 2 if two awards plead exactly the same grounds, 1 if the
  grounds overlap by Jaccard ≥ 0.5, else 0. Never checked by a person. 41.2% of
  the corpus is "relevant" to the average query, so random scores 0.29.
- **Result:** random 0.2875, BM25 0.3497, **BGE-M3 0.4585**, RRF 0.4353.
  BGE-M3 − random **+0.171 [+0.136, +0.206]**; BM25 − random +0.062 [+0.031,
  +0.094]; BGE-M3 − RRF +0.023 [−0.003, +0.050], not established. Intervals
  treat queries as independent though they come from 4 documents, so they are
  too narrow.
- **Means:** dense retrieval beats keyword search with no training. The lift
  over random is the result, not the absolute score.
- **Withdrawn:** nDCG 0.72 (bug 4); "hybrid worse than dense".

### B2. Predicting the outcome of a dispute, and how sure to be

- **Data:** 2,308 health awards, 20 "documents" (19 distinct PDFs: the
  duplicated book counts twice), grouped 5-fold cross-validation (each fold
  tested on documents it did not train on).
- **Methods:** majority baseline; logistic regression on metadata (insurer,
  centre, year, grounds, size); LightGBM (a tree-ensemble model) on metadata;
  LightGBM plus **TF-IDF** word features. **Isotonic calibration** remaps
  stated confidences to observed accuracy, fitted on separate documents.
- **Metric:** accuracy; **ECE** (expected calibration error: the average gap
  between stated confidence and actual accuracy).
- **Result (n = 2,308, regenerated in `results/phase2_tables.json`):**

| Arm | Accuracy | Clustered 95% CI |
|---|---|---|
| LightGBM + TF-IDF | 0.847 | [0.757, 0.911] |
| LightGBM | 0.834 | [0.739, 0.899] |
| logistic regression | 0.789 | [0.675, 0.866] |
| majority | 0.466 | [0.313, 0.588] |

  Models beat majority by 32–38 points; LightGBM beats logistic regression by
  4.5–5.8; TF-IDF over metadata +0.013 [−0.012, +0.046], not established.
  Effective sample size ≈ 111, not 2,308.
- **Calibration, the main finding:** raw ECE **0.1227 [0.075, 0.194]**, after
  isotonic **0.0719 [0.034, 0.136]**. In the 0.8–0.9 confidence bin, 82
  predictions at mean confidence 0.849 are **50.0%** correct: a coin flip
  announced with 85% confidence.
- **Duplicate effect:** both LightGBM arms are 99.6–100% right on the 276
  duplicated examples. Without them, LightGBM + TF-IDF 0.827 and LightGBM
  0.812 (point estimates); a deduplicated 5-fold re-run gives 0.819. The
  ordering and the calibration finding stand.
- **Means:** a model can be 82–85% accurate overall and badly overconfident
  on the cases a user cares about. Any "chance of winning" shown to a user must
  be calibrated and shown with its uncertainty.
- **Superseded / withdrawn:** n = 2,209 results; 0.917 (bug 1); ECE 0.0000
  (bug 2); majority 0.812 (bug 3); "TF-IDF beats metadata".

### B3. Reading a hospital bill: synthetic bills only (R7)

No real bills were obtained. The owner decided (D8) that B3 runs on synthetic
bills only, clearly labelled. R7 rendered 60 synthetic bills in three layouts
and four fonts at three scan qualities and read them back with RapidOCR
(`reports/R7_synthetic_bill_reading.md`). The pre-registered reader fully read
56, 36 and 17 of 60 (clean, scan, poor); every failure above 1.1° of tilt was
the row grouping, not the characters. A deskew step added afterwards, and
labelled post-hoc, read 56, 55 and 49. Nothing here describes real bills.

### B4. The verification ladder (current: n = 100)

- **Question:** an LLM drafts a settlement; a checker reviews it; if flagged,
  the answer is replaced by the engine's. Which checker helps?
- **Data:** 100 synthetic claims (claims 1–100 of the same seed-11 sequence),
  one draft per claim per generator (Claude, Gemini) shared by every checker.
  1,600 calls made, 1,500 counted (the Claude judge's 100 calls on Gemini's
  drafts were never added to the counter); $3.38 counted.
- **Checkers:** deterministic gate; line-item gate; **self-consistency** (take
  the most common of several answers); **chain-of-verification** (the LLM
  checks its own draft); **LLM judge** (a second LLM approves or corrects).
- **Result (`reports/05` §4; paired intervals in `docs/PAPER_FACTS.md` Q2):**

**The result is detection** (owner's decision, 14 Oct): of the wrong drafts,
how many does each checker flag, and how many right drafts does it flag by
mistake? Claude drafts; Gemini drafts. `results/b4_gate_detection.json`.

| Checker | Flags wrong drafts | Flags right drafts |
|---|---|---|
| **deterministic gate** | **38/53 (72%); 42/48 (88%)** | **0/47; 0/52** |
| chain-of-verification | 46/53 (87%); 39/48 (81%) | 26%; 37% |
| self-consistency | 22/53 (42%); 29/48 (60%) | 28%; 52% |
| judge @ Claude Haiku | 0/53; 1/48 | 0%; 0% |
| judge @ Gemini | 17/53 (32%); 16/48 (33%) | 60%; 58% |
| line-item gate | 42/53; 48/48 | 98%; 100% |

- **The +38/+42 is an upper bound, not the result.** When the gate flags a
  draft, the runner substitutes the **engine's answer, which is also the
  answer key**. "Δ exact +38 [+28, +48] (Claude drafts), +42 [+32, +52]
  (Gemini drafts)" is therefore an oracle-repair upper bound: what a perfect
  repair of every flagged draft would gain. That is the right property for a
  gate deployed in front of the engine; it is not evidence of a repair
  available without the engine.
- **Means:** the gate is the only checker that reliably helps and never flags
  a correct answer. Claude Haiku as judge approves everything; Gemini as judge
  rejects correct answers and makes things worse. **No LLM should be the main
  checker of another LLM's arithmetic.**
- **Must not be claimed:** "line-item reconciliation improves accuracy by 48
  points" (it flags nearly everything). What it does show: models mis-copy the
  bill (96 recorded cases, ₹10 to ₹4,89,840 off, median ₹1,000; a lower
  bound, because the runner kept only three violations per claim) and state
  totals that contradict their own working (stated ₹5,96,300.91 against heads
  summing to ₹1,09,090.91 on one claim; `results/failure_examples.md`). The
  report's "₹20–870" and "₹16,970" cannot be reproduced from the stored
  files. Claude's working reconciles on
  43 of 100 claims, Gemini's on 0 of 98.
- **Superseded:** n = 26, gate +11.5 [+0.0, +26.9].

### Phase 4. Has an LLM memorised the awards? (contamination)

**Contamination** means the test data was in the model's training data.

1. **Date split, impossible:** every award predates every evaluated model's
   cutoff; 0 of 6 candidate cutoffs give a usable split.
2. **Guided completion:** the model continues an award's first 1,200
   characters with and without its case identifier; memorisation shows as a
   **gap** (ROUGE-L, a word-overlap score). Claude Haiku **−0.0030 [−0.0074,
   +0.0013]** (n = 115, null); Gemini **+0.0073 [+0.0002, +0.0143]** (n = 200),
   about 3.7% of its 0.197 baseline. Neither completes older awards better
   than recent ones, so the Gemini gap looks like the identifier being
   informative, not recall. (The control prompt was sent with the same system
   message, which names the Ombudsman award series.)
3. **Exchangeability** (Oren et al., 2024), on the open model Qwen2.5-0.5B:
   uncontrolled it looked overwhelming (p = 2.2 × 10⁻²¹); with a control
   ordering that is equally coherent but never published, the excess is
   **t = +1.26, p = 0.21** (60 sequences): a well-powered null. The control is
   the finding, and applies to any corpus that groups related documents.

- **Withdrawn:** Gemini "recency gradient" (+0.0108 at n = 80 → −0.0030 at
  160); exchangeability excess p = 0.053 (25 sequences → p = 0.21 at 60).
- **Not run yet:** the Claude paraphrase study and guided completion at
  n = 200 on Claude (task R5).

### Phase 6. Room for disagreement in policy wordings

- **Data:** 93 health wordings, 5 insurers. **Detectors** (deterministic): D1
  terms used but never defined; D2 discretionary phrases ("in the opinion of
  the Company"); D3 cross-reference depth and references to clauses that do not
  exist; D4 IRDAI standard exclusions restated without their code.
- **Result:** 75 of 93 (81%) contain discretionary language ("in the opinion
  of the Company" 72 of 122 occurrences; "sole discretion" 2); **50.5% [40.6%,
  60.5%]** restate a standard exclusion without its code; 48 of 93 have a
  dangling cross-reference; median 276 numbered clauses.
- **Predictive test: not possible** (2 insurers link to enough awards). Task
  R8 retries through product names.
- **Means:** interpretive room, not unfairness. **Withdrawn:** median 0
  defined terms (bug 20).

---

## 5. Every trained model

Weights, hashes and sizes: `docs/INVENTORY.md` §3 and `models/MANIFEST.json`.

| Model | Base | Trained on | Evaluated how | Size | RAM at inference | Where the weights are |
|---|---|---|---|---|---|---|
| A3 health encoders (5 arms × 3 seeds) | bert-base, legal-bert, InLegalBERT, ModernBERT-large (HF) | A3 health train, 2,812 examples, 3 epochs | macro-F1 on test (353; 141 clean) | 418 MB (base); 1.5 GB (ModernBERT) | not measured (Track A, T2) | **not saved**; only predictions in `runs/a3/*.json` |
| A3 life encoders (8 arms × 3 seeds) | same four, ± ContractNLI | life train, 1,870 | macro-F1 on 415 | as above | not measured | **not saved** |
| ContractNLI stage checkpoints (18) | as above | ContractNLI train 7,191, 2 epochs | ContractNLI dev | 418 MB / 1.5 GB each | — | `runs/*/checkpoints/` (gitignored) |
| **Demo entailment** (14 Oct) | InLegalBERT + ContractNLI seed 0 | A3 health train | full test 0.8192 (reported 0.8232); clean 0.6818 | 418 MB | not measured; CPU reload verified | `models/entailment/` |
| B2 outcome models | LightGBM, logistic regression | 2,308 health awards, grouped 5-fold | accuracy, ECE (clustered) | — | — | **not saved**; predictions in `runs/b2/predictions.json` |
| **Demo outcome** (14 Oct) | LightGBM (metadata) + isotonic | 2,170 awards (duplicate book removed) | grouped 5-fold: 0.819 raw, 0.802 calibrated | 0.5 MB | small | `models/outcome/model.joblib` |
| B1 BGE-M3 | BAAI/bge-m3, not trained | — | nDCG@10 0.4585 | 2.2 GB | not measured | HF cache |
| **Demo BM25 index** (14 Oct) | rank_bm25 | 1,356 health awards | reproduces B1 BM25 at 0.3489 | 2.9 MB | small | `models/bm25/index.pkl` |
| Exchangeability model | Qwen/Qwen2.5-0.5B, unmodified | — | — | 942 MB | — | HF cache |

Hyperparameters, GPU and timings: `docs/PAPER_FACTS.md` item 8. GPU total
4.78 hours (item 9).

## 6. Every dataset

The full register of 67 datasets is `docs/data_catalogue.html` (24
September); sizes and hashes of what is on disk now are in
`docs/INVENTORY.md` §4, and per-source counts, dates and insurers in
`docs/PAPER_FACTS.md` item 1. **Permission:** the owner reports that their
professor obtained permission to use and release the corpus (D7);
`docs/PERMISSIONS.md` records it as reported, with written confirmation
pending. Nothing may be released until personal data is redacted (item 6 of
PAPER_FACTS).

Datasets whose status has changed since the register was built:

| Dataset | Change |
|---|---|
| `awards_recent.jsonl` (8,612 awards, 2018–2023) | Not in the register; added 24 Sep (bug 14 fix) |
| `a3_life_entailment/` | Not in the register; rebuilt 25 Sep after bugs 18–19 |
| `a3_entailment/` | **Test split overlaps train** (duplicate book); cannot be regenerated by current code |
| `awards.jsonl` | Contains 2,629 duplicate rows and 167 health awards under two ids each; no dedup step |
| `cio_awards/` | Holds 108 book PDFs besides the month-wise bundles; 70 are copies of `cio_books/` files |
| CGHS rate lists | 4 files, 3 distinct (two are the same PDF) |
| IRDAI reference tables | Described as hand-verified; every row `verified=False` |
| `health_wordings/` | 214 PDFs (205 distinct); 3 are life contracts |
| e-Jagriti | 30 of the 54 searched commissions are represented |
| Synthetic claims | One generator, hard-coded prices, one policy template, no ICU path; used nested across all experiments |
| Demo model data | New: `models/` (421.7 MB), built 14 Oct |

Where each is used: awards → A3, B1, B2, contamination, Phase 6 linking;
A3 splits → A3; life splits → Phase 7; CIS → A2 and the 76 PolicySpecs;
wordings → Phase 6 and V1; synthetic claims → A1, B4, gate; ContractNLI →
transfer stage; CGHS/PMJAY → not yet used (candidate source for V0's cost
ranges).

## 7. Every library

Generated from `pip freeze` of the environment that produced the results;
the full list of 115 packages with versions, and which are imported by what,
is in `docs/INVENTORY.md` §2. There is **no lock file**, and
`requirements.txt` lists only `>=` floors, includes 21 packages nothing
imports, and omits four that are imported (torch, scipy, playwright,
huggingface_hub).

| Library | Version | Used for | Laptop demo needs it |
|---|---|---|---|
| pydantic (+ pydantic-core, annotated-types, typing-extensions, typing-inspection) | 2.13.5 | schemas | **yes** (today, the only one) |
| torch (CPU wheel on the laptop) | 2.14.0+cu126 | A3 training; demo entailment | **yes, once models load** |
| transformers, tokenizers, safetensors | 5.16.1, 0.23.2, 0.8.0 | encoders | **yes** |
| lightgbm, scikit-learn, joblib, numpy | 4.7.0, 1.9.0, 1.6.0, 2.4.6 | B2; demo outcome model | **yes** |
| rank-bm25 | 0.2.2 | B1; demo BM25 | **yes** |
| scipy | 1.17.1 | statistics | no |
| sentence-transformers | 6.0.1 | BGE-M3 | only if BGE-M3 ships |
| httpx | 0.28.1 | LLM client, crawlers | yes for online LLM/voice |
| pdfplumber, pymupdf | 0.11.10, 1.28.2 | PDF parsing | yes for policy upload (W3) |
| duckdb | 1.5.5 | award database | no |
| datasets, huggingface-hub | 5.0.1, 1.29.0 | fetching corpora | no |
| playwright | 1.63.0 | insurer crawler; Track A's smoke test | dev only |
| pytest, ruff, pytest-cov | 9.1.1, 0.16.5, 7.1.0 | tests, lint | dev only |

`requirements-demo.txt` (Track A) pins these from the versions above.

---

## 8. Every bug found (1 to 27, and one open)

Every one was **silent**: a plausible wrong number, not an error. Each fixed
bug is pinned by a test shown to fail when the bug is put back
(`scripts/verify_silent_bugs.py`: **21 of 21 verified**). Bugs 22–27, found
on 14 October, are fixed and documented but not yet in that harness.

| # | What it was | How it was caught | What it would have done |
|---|---|---|---|
| 1 | B2 tested on one held-out split of 4 documents (base rates 64–100%) | accuracy 0.917 looked too good | overstated outcome accuracy |
| 2 | B2 calibration fitted on the predictions it was scored on | the majority baseline also reached ECE 0.0000, impossible | faked perfect calibration, hiding the main B2 finding |
| 3 | B2 majority baseline predicted the minority class | a constant predictor scored 0.812 | distorted the lift over baseline |
| 4 | B1 relevance proxy marked 52.7% of the corpus relevant | nDCG 0.72 for keyword search was implausible | a meaningless retrieval score |
| 5 | A3 ranking read from single runs inside ±0.09 seed noise | two runs of one model scored 0.746 and 0.838 | a false ranking of encoders |
| 6 | UIN regex defeated by `%20` in URLs | a whole column blank across 3,499 docs | no product linkage |
| 7 | CIS classifier defeated by `_` in filenames | 97 CIS found where 269 existed | two thirds of CIS missing |
| 8 | A 190-character filename aborted a download at file 2,387 of 2,528 | download stopped 94% through | 141 documents silently lost |
| 9 | Scanner-probe URLs broke the CSV round-trip | manifest shrank 44,162 → 28,308 | a third of the life manifest lost |
| 10 | Unknown sum insured treated as ₹0 | an unbound policy paid less than a capped one | under-paid on 66 of 76 real specs |
| 11 | 76 specs written to 71 files (truncated names collided) | 76 writes cannot leave 71 files | 5 specs overwritten |
| 12 | A1's cost counter kept only the last provider | 12 × 4 × 3 × 3 ≠ 144 | spend understated; no result changed |
| 13 | Gate checked only upper bounds | perturbation study | 0 of 704 under-payments caught |
| 14 | Award splitter knew only the old layout; 238 PDFs (2018–2023) → 1 award | why no recent awards? | 8,612 awards missing |
| 15 | A1 paraphrase run overwrote the 150-claim run's file | wrong run in the file | per-claim records of a $5.83 run lost |
| 16 | `run_contamination.py --recency` rewrote the whole file | a table with no file behind it | a paid probe's results deleted |
| 17 | A probe kept calling 30 min after credit ran out | n = 82 of 120 with a tidy interval | a dead run reporting an interval |
| 18 | Life entailment built per award *row*; 2,622 of 5,930 rows duplicates | within-split duplicate check | life test 738 rows, 294 distinct; Phase 7 headlines withdrawn |
| 19 | Negative sampler stepped by 7 through exactly 7 options | same | duplicate negatives |
| 20 | Definitions parser could not read "2.1" numbering | median 0 defined terms | D1 counts inflated |
| **21** | `merge_paper_tables.py` read Phase 2 from its own output, so a second run wrote the B2/A3/B1 tables as `{}` | empty sections in `results/paper_tables.json`, found 13 Oct | the file the paper is regenerated from silently lost three tables. **Fixed 14 Oct; tables regenerated with no API spend; revert-verified** |
| 22 | Runners wrote results only at the end; A1 never wrote per-claim rows at all | an interruption at 01:43 killed R3 (58 of 60 sequences) and R5 with no traceback | $7.83 of R5 calls survive only as console rates; R3 restarted from zero. **Fixed** (`d0f88c8`): A1 appends rows per cell; R3 checkpoints each sequence with the generator state and resumes to an identical result (checked) |
| 23 | Calls stopped by a run's `--budget` were scored as "unparsed" | R5 PAL v4 showed 39% exact, 54% unparsed; the rows said "stopped: budget reached" | a wording would have been reported as breaking PAL. **Fixed** (`71c1269`): the runner warns that the calls were not sent; v4 re-run |
| 24 | The disclosure extractor gave two blocks on one page the same period label | a test re-summing NL-39 buckets got 5,85,584 against a printed 1,26,776 | ManipalCigna's year-to-date and quarter figures indistinguishable. **Fixed**: such blocks are marked "ambiguous" and never used; blocks are numbered |
| 25 | The scorecard said cashless approval time is "not published by IRDAI or insurers" | the extractor's own scope note: no source says so | an unsupported claim on every card. **Fixed**: each gap states only what its source supports |
| 26 | **My own data loss.** The first version of `dedupe_awards.py` treated a missing stamp file as "a fresh parse" and moved the deduplicated `awards.jsonl` over the kept original; both originals (with duplicates) and the duplicate map were overwritten | the kept original's hash equalled the deduplicated file's right after the second run | the only copies of the original award files. **Recovered byte for byte** from the DuckDB databases built from them (hashes 34647c33…, 17ce2a78… and sizes match those recorded before the run). **Fixed**: a kept original is never overwritten; no stamp means refuse; a fresh parse keeps the old original under a timestamp; four tests, one of them the failing case |
| 27 | `run_a3_llm.py` splits `--budget` evenly across arms and stops an arm silently when its share runs out, then prints a macro-F1 on the examples it reached | A3 v2: 3-shot Claude reported n = 165 of 351 | a partial score (0.704) in place of the full one (**0.828**). **Fixed** (`db7adb2`): incomplete arms print a warning and the analysis refuses them; the arm was re-run in full. Phase 2's arms were all complete |
| 28 | The engine never read `PolicySpec.exclusions` (found by Track A, A0, 11 Nov) | a policy that excludes maternity paid a maternity claim in full | every parsed exclusion was ignored at settlement. **Fixed** (`ad480fa`): the engine applies the 18 IRDAI codes the policy lists; 44 known-answer tests; harness entry "28" |
| 29 | Literal backspace characters in a regex: `TRAVEL_TERMS` in `wording_spec.py` holds `travel` where `travel` was meant, so "travel" and "trip" never match (found 16 Nov, while my own edit of the same file made the same mistake twice; both of mine were caught by tests and fixed) | a count of control characters in the file; the fix would reclassify 5 documents | 3 travel and student-travel documents parsed as health specs. **Fixed** (16 Nov, after Track A's `NEEDS-B`): 133 → 130 specs; `tests/test_no_control_bytes.py` guards every source file |
| 30 | The scorecard read `denial_grounds` as a list, but `awards_recent.jsonl` stores it JSON-encoded as a string, so its characters were counted (found 16 Nov while extending W1) | Aditya Birla Health's card listed "[" and "]" as its top grounds; 52 of 66 insurer-lines were affected | the app's scorecard showed "Most-cited grounds: [ (1381), ] (1381), \" (1184) …" for LIC. Volumes, outcomes and favour rates were not affected. **Fixed**: `grounds_of()` decodes the string; test; harness entry "30"; fixture re-recorded. `b6_dispute_evidence.py` already decoded it; `run_dispute_signals.py` reads only `awards.jsonl` |
| *open* | A casing-variant duplicate book crossed the A3 health train/test split (and B2's folds); ids hash the filename, so every by-id check passed | 14 Oct data audit; `scripts/audit_a3_leakage.py` | 60% of the A3 health test set seen in training; headline A3 comparison changed (section 4). **Measured, not yet fixed**: fixing it means re-splitting a test set, which is on the plan's ask-first list |

Numbering follows the harness. (`docs/STATUS_REPORT.md` §3 calls the A1
"MAE ₹0 for empty outputs" problem "the eleventh silent bug"; the harness's #11
is the filename collision. The MAE problem was caught before it reached a
result and is not in the harness.)

---

## 9. What is not done, and why

| Item | Why not | Plan |
|---|---|---|
| A3 health clean re-split and retraining | Re-splitting a test set needs the owner's agreement (plan §7) | question in `REPORT_FOR_REVIEW.md` |
| Deduplicating `awards.jsonl` | Changes every downstream count; would be done with the re-split | same |
| Redaction of personal data | Never built; blocks release | proposed as a Track B task |
| B3 bill reading | No real bills (D8: synthetic only) | R7 |
| 211 (on disk: 205 distinct) health wordings → PolicySpecs | Not started before handoff | V1 step 1 (Track B) |
| Gold PolicySpecs (A2 accuracy) | Needs human time | R6, "silver, human-audited", after the demo |
| 8,249 recent life awards in Phase 7 | Not started | R2 |
| Claude paraphrase study; guided completion n = 200 on Claude | Budget (~$12.93) | R5 |
| Exchangeability on a larger model | Only Qwen2.5-0.5B run | R3 |
| 56 "uncertain" CIS | Not re-checked | R4 |
| Phase 6 predictive test | Only 2 insurers link | R8 |
| Line-item reconciliation as a usable checker | Flags ~100% | not scheduled |
| LIC policy documents | Wayback throttled every attempt | not scheduled |
| A3 hyperparameter tuning | Fixed defaults throughout | limitation |
| B1 human relevance judgements | None exist | limitation |
| Engine applies policy `exclusions` | Never implemented | Track A (engine owner), via `PARKING_LOT.md` |
| Publishing model weights as a GitHub Release | Plan §7: ask first | question for the owner |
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
| **Clean subset** | Test examples whose text does not appear in the training set |
| **Cluster bootstrap** | Estimating an interval by resampling whole groups (documents, awards, claims) rather than rows |
| **Co-pay** | Percentage of the remaining amount the insured pays |
| **Confidence interval (95% CI)** | Range the true value probably lies in; a difference whose interval includes zero is not established |
| **Contamination** | Test data having been in a model's training data |
| **ContractNLI** | Public dataset of contract entailment examples (607 NDAs, 10,319 examples) |
| **Cumulative bonus** | Extra sum insured earned for claim-free years |
| **D1–D4** | The wording detectors: undefined terms, discretionary language, cross-reference depth, exclusion conformance |
| **D_lo / D_hi** | The least and greatest total deduction the gate can prove possible |
| **Deductible** | Flat amount the insured bears before the insurer pays |
| **Design effect** | How much clustering inflates the variance; effective n = n ÷ design effect |
| **Deterministic** | Same input always gives the same output |
| **Dev split** | Data set aside for tuning; here, unused |
| **ECE** | Expected calibration error: average gap between confidence and accuracy |
| **Encoder** | A mid-sized neural network that reads text and outputs a label |
| **Entailment (NLI)** | Whether one text supports, contradicts or is silent on another |
| **ENTAILED / CONTRADICTED / NOT_MENTIONED** | The three A3 labels: ground upheld / rejected / never raised |
| **Exact rate** | Share of claims where an answer equals the engine's to the paisa |
| **Exchangeability test** | A contamination test: does a model prefer a dataset's published order over shuffles? |
| **False alarm** | A checker flagging a correct answer |
| **Fill rate** | Share of fields an extractor fills; not correctness |
| **Fine-tuning** | Further training a pretrained model on this task |
| **Gate** | The deterministic verifier that proves an interval for the payable |
| **Guided completion** | A contamination probe comparing continuations with and without the document's identifier |
| **InLegalBERT** | An encoder pretrained on Indian legal text |
| **IRDAI** | Insurance Regulatory and Development Authority of India |
| **Isotonic calibration** | Post-processing that remaps confidences to match observed accuracy |
| **Jaccard overlap** | Shared items ÷ all items across two sets |
| **Leakage** | Test data that the model saw in training, inflating its score |
| **LightGBM** | A fast gradient-boosted decision-tree model |
| **LLM** | Large language model (Claude, Gemini) |
| **Macro-F1** | F1 averaged across classes, so rare classes count equally |
| **McNemar test** | Paired test of whether two models differ in which items they get right |
| **MDE** | Minimum detectable effect: the smallest difference an experiment could reliably detect |
| **Metamorphic relation (MR)** | A rule for how the output must change when the input changes in a known way |
| **Miss rate** | Share of wrong answers a checker fails to flag |
| **ModernBERT-large** | A larger (396M-parameter) modern encoder |
| **nDCG@10** | Retrieval score over the top 10 results, rewarding relevant results ranked higher |
| **Non-payable items** | The 145 items IRDAI says insurers never pay |
| **OpenRouter** | A service that forwards API calls to many LLM providers under one key |
| **PAL** | Program-aided language model: the LLM writes code that computes the answer |
| **Paraphrase study** | Re-running with reworded but equivalent prompts |
| **PED** | Pre-existing disease; usually a 24–48 month waiting period |
| **PolicySpec** | The project's structured, clause-cited record of a policy's terms |
| **Proportionate deduction** | If the room exceeds its cap, associated charges are scaled down by the same ratio |
| **Repudiation** | Refusal of the whole claim |
| **ROUGE-L** | A word-overlap score between two texts |
| **RRF** | Reciprocal-rank fusion: merging two rankings |
| **Seed** | The random starting point of a training run |
| **Self-consistency** | Sampling several LLM answers and taking the most common |
| **Silent bug** | A bug that produces a plausible wrong number rather than an error |
| **Sub-limit** | A cap on a specific procedure |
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
