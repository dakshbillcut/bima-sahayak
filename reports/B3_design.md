# B3: fresh claim sets and the model-ladder re-run. Design, fixed before any call

Track B, 11 November 2026. Owner decision N5. Protocol: November plan §2.0.

## Why new claims

Every LLM settlement experiment so far ran on claims from the October
generator. That generator gives every claim the same policy, so the engine's
stages fire in one pattern: non-payable removal + co-pay, plus room cap +
proportionate deduction on about 36% of claims. It has no ICU, no sub-limit,
no deductible and no exclusion (B1 answers, Q2). The 22 Oct holdout put
Sonnet 5.5 and Opus 5.5 at 98–100% on those claims. The open question is
whether that survives policies whose rules interact.

## Generator (`src/bima/synth/cases.py`; tests `tests/test_synth_cases.py`)

**Bills:** from the unchanged October bill generator (`generate_bill`).

**Varied per case:**
* sum insured, ₹3 lakh to ₹25 lakh; cumulative bonus 0/10/25/50%;
* deductible 0 / ₹25k / ₹50k / ₹1 lakh;
* co-pay 0/10/20%, always or above age 60;
* room cap 1% or 2% of SI, ₹3k–7.5k, or none; ICU cap 2% of SI, ₹8k–15k, or none;
* proportionate deduction and its exempt heads (4 variants);
* up to 8 diagnosis-keyed sub-limits; waiting periods (initial, PED 24/36/48 months, specified diseases, maternity);
* listed exclusions (Excl04, 09, 12, 14, 18).

**Claim facts added:**
* **ICU-only stays.** Mixed ward + ICU stays are excluded on purpose, because the engine applies one limit to a whole stay (A0.3, a known limitation), so their answer key is open.
* Dietary-supplement lines (Excl14), ambulance lines, prior utilisation of the sum insured, and asserted investigation-only admissions (Excl04).

**Tags:** every case carries the stages the engine actually applied, its count of interacting money rules, and its stratum.

**Strata.** *Interacting rules* = distinct money rules that changed the payable amount after non-payable removal:
* room (cap and proportionate deduction count as one);
* sub-limit, sum-insured cap, deductible, co-pay, line-level policy exclusion.

**easy** ≤ 1 rule (or repudiated), **medium** = 2, **hard** ≥ 3. The hard stress set is ≥ 4.

**This is a stress distribution, not a realistic claim mix.** In a 2,000-case pool, 22% are repudiated, 30% carry a deductible and the median payable is 46% of gross. Results are reported per stratum, never as one pooled "accuracy on Indian claims".

## Sets (`scripts/build_b3_sets.py` → `data/benchmarks/b3/`, hashes in `results/b3_sets.json`)

| Set | Seed (pool) | n | Composition |
|---|---|---|---|
| dev | 20261112 | 60 | 20 easy, 20 medium, 20 hard; prompt and parser checks, cost pilot |
| test | 20261111 | 300 | 100 easy (at most 25 repudiated), 100 medium, 100 hard |
| hard stress | 20261113 | 100 | ≥ 4 interacting rules |

Within each pool, cases are taken in generation order until each quota fills,
which makes it deterministic. Fingerprints (sha256 of policy + claim) are
unique across the three sets. Hashes are committed before any model sees any set.
**dev is for tuning; test is touched once; hard is a stress set.**

## Sample size (decided now)

The headline question is per stratum: does a model reach 100% exact match?
* With n = 100 and 100/100 right, the Wilson 95% lower bound is 0.963, so one error in 100 is visible.
* Model v. model is a paired McNemar test on the same 100 claims. With 15% discordant pairs it detects a difference of about 10 points (power about 0.8).

Smaller differences are reported as unresolved.

## Runs on test (per the plan) and their cost

**Plan:**
* the three key models (claude-haiku-4-5, claude-sonnet-5-5, claude-opus-5-5) × 4 methods (direct, CoT, structured JSON, PAL) × **3 runs**;
* four other models × 4 methods × 1 run;
* **M2:** the newest 4 models, direct arm, default v. lowest effort;
* **M3:** an effort sweep at 3 levels.

**Cost check before any call.** The 22 Oct holdout's own ledger costs for 4 methods × 300 claims via Batches were Haiku 4.5 ≈ $2.65, Sonnet 5.5 ≈ $7.80 and Opus 5.5 ≈ $16.30 per run. The three key models at 3 runs alone are therefore ≈ $80, over the $70 B3 cap before the other models, M2 and M3. These claims have longer bills and policies, so the true figure is higher.

**So:** a cost pilot on 20 dev claims (all strata) measures tokens per call on the new prompts (about $2). Then the owner chooses among concrete options (Report 4). **Nothing on test runs before that answer.**

### Amendment, 11 Nov 2026, after the pilot and before any test call

**Pilot** (21 dev claims, 7 per stratum; `results/b3_pilot.json`; $1.90): per claim, 4 methods, 1 run, via Batches, Haiku 4.5 $0.009, Sonnet 5.5 $0.028, Opus 5.5 $0.053. Dev results are a parser and cost check only, never reported as findings.

**Owner's choice (11 Nov, in session): "go ahead with option 2, 99 dollars".** The runs, in this order, one batch settling before the next is reserved:

| Label | Set | Models | Methods | Runs | Effort | Ledger task | Est. |
|---|---|---|---|---|---|---|---|
| main | test (300) | Haiku 4.5, Sonnet 5.5, Opus 5.5 | all 4 | 1 (run 0) | default | B3_ladder | $27 |
| hard_repeats | test, hard stratum (100) | same 3 | all 4 | runs 1, 2 | default | B3_ladder | $18 |
| stress | hard stress (100) | same 3 | all 4 | 1 | default | B3_ladder | $9 |
| others | test (300) | Haiku 5.5, Sonnet 4.6 | all 4 | 1 | default | B3_ladder | $9 |
| m2_low | test (300) | Haiku 5.5, Sonnet 5.5, Opus 5.5 | direct | 1 | low | B3_ladder | $2 |
| reserve_opus45 | test (300) | Opus 4.5 | all 4 | 1 | default | reserve_nov | $14 |
| m3_high / m3_medium | test (300) | Opus 5.5 high, Sonnet 5.5 medium | direct | 1 | as named | reserve_nov | $4 |
| reserve_fable52 | test (300) | Fable 5.2 | direct, PAL | 1 | default | reserve_nov | $11 |
| m2_low_fable | test (300) | Fable 5.2 | direct | 1 | low | reserve_nov | $2 |

**What this changes against the plan:**
* **pass^3 is measured on the hard stratum only.** Easy and medium get one run.
* The "other four models" are Haiku 5.5, Sonnet 4.6 and Opus 4.5 (all 4 methods), plus **Fable 5.2** (direct and PAL only; it replaces Fable 5.1, the newest Fable at a lower price).
* **M3:** the effort sweep is low / medium / high on the direct arm for Opus 5.5 (default medium) and Sonnet 5.5 (default high), assembled from main, m2_low and m3.

If the ledger refuses a run (cap reached), it stops and the owner is asked; nothing is moved between caps without that.

## Metrics (per stratum)

* exact match (±₹1); **pass^3** (right on all 3 runs);
* catastrophic errors (more than 10% off the engine's payable);
* mean absolute rupee error;
* visible and hidden (thinking) tokens; cost.

Record per cell whether temperature was pinned, and the effort actually used. Paired McNemar between models with Benjamini-Hochberg within the family; Wilson intervals. Every per-claim row is saved as it is produced (`runs/b3/`).

**Plain statement required:** whether the newest models still reach 100% on the hard stratum and the stress set.

## Prompts

`bima.models.deduction_a1` prompts and its unchanged SYSTEM prompt (the deduction order; kept identical for comparability with the 22 Oct holdout), with `describe_policy` / `describe_claim`
extended to state every term the engine uses (sub-limits, bonus,
exclusions, ICU days, prior utilisation, co-pay age condition). The new lines
are written **only when the field is present**, so prompts for the October
claims are byte-identical (tested).

## Engine validation kit (B3 step 6)

Forty test claims, stratified (14 easy, 13 medium, 13 hard; seed 20261114
for the choice), go to `tools/handcalc/`:
* one printable sheet per claim (policy terms, bill, blank working area), **without** the engine's answer;
* a results form;
* instructions with a time estimate.

Two people fill them in independently. Agreement with the engine is reported and every disagreement adjudicated.

### Post-hoc finding, 11 Nov 2026, after the `main` run (labelled post hoc everywhere)

Strong models (Opus 5.5, Sonnet 5.5) agreeing with each other against the
engine on a few claims exposed two defects in how **the generator words a
policy**, not in the models:

* **"calculus":** the specified-disease wait and sub-limit list "calculus" (meant: renal); gallstones ("Cholelithiasis") are a biliary calculus, which a careful reader may count, but the engine matches the literal word;
* **accident carve-out:** the engine lifts initial and specified-disease waits for accidents, but the policy text the models see does not say so.

`scripts/audit_b3_answer_key.py` flags, **for every case** (not only failed
ones), whether either defect changes the engine's answer. Flagged: dev 2/60,
**test 11/300** (8 calculus, 3 accident; easy 5, medium 4, hard 2), stress
4/100 (`results/b3_answer_key_audit.json`).

**How it is reported:**
* every B3 number twice: on all cases (pre-registered), and excluding flagged cases (post hoc);
* the sets stay frozen;
* a generator fix (renal-only wording, and the accident carve-out stated in the policy text) goes into any future set, not this one.

*Addendum (11 Nov, later, post hoc).* Track A (A4) reported that the bill
generator charges "Oxygen mask adult" as payable although "Oxygen mask" is
on the IRDAI non-payable list. Flag `payable_irdai_item` is added to the
audit (test 65/300 claims). It is **not** used for exclusion: on those 65
claims, **0** of 780 model answers in `main` equal the payable with the mask
removed. Models follow the bill's explicit NON-PAYABLE markers, so the
defect does not move B3 scores. It does make the bills less realistic, and
it matters for A4, which judges non-payables itself; the generator fix
belongs with the other two.

### Addendum, 12 Nov 2026 (before the remaining runs): fitting the approved ~$99

After `main`, `hard_repeats` and `stress`, `B3_ladder` had $58.34 spent, and
the next pre-call reservation (Sonnet 4.6, 4 methods) was refused by the cap.
Reservations now use the **measured** tokens per call from `main` (x1.3; a
model not yet run borrows its nearest relative), not the pilot rule.

The remaining runs cost about $39 against about $37.70 left across both
caps. Caps are not moved. Instead, in priority order, a refused run is
skipped and reported:
1. Haiku 5.5, M2 low effort, M3 (`B3_ladder`);
2. Sonnet 4.6 (4 methods), Fable 5.2 (direct, PAL), Opus 4.5 (**direct and PAL only**, reduced from 4 methods), Fable 5.2 low effort (`reserve_nov`).

`runs/b3_chain2.sh` runs them in that order.

### Amendment, 28 Nov 2026 (examiner review, before any call): Fable 5.2 CoT and structured on test

Full text: `reports/review/RP_design_amendment.md`. Two new arms on the 300-claim test, one run
each, default effort, same requests as every other arm, charged to `R_review` ($25, the lead's stop
at $20): Fable 5.2 chain-of-thought (estimate $11.68 to $13.54) and structured JSON ($9.97 to
$11.49), from Opus 5.5's tokens on the same prompts times the Fable 5.2 / Opus 5.5 output ratio
measured on direct (1.150) and PAL (1.368). Together ($21.65 to $25.03) they exceed the $20 stop,
so CoT runs first and structured runs only if the committed spend plus its estimate, re-made with
the ratio measured on the CoT arm, stays within $20.

* **Sheet:** the keyword sheet the other arms saw (`prompt_for(..., sheet="keyword_b3")`,
  byte-identical to git `3b15a9f` over all 1,200 test prompts; pinned in `tests/test_describe_b3.py`).
* **Keys:** frozen. The runner (`scripts/run_b3_review.py`) checks that the frozen-key semantics of
  `scripts/b3_rekey_medical.py` reproduce all 300 keys in place of `run_b3.load`'s check against
  today's engine (which moves 39 test keys: 36 ambulance, 8 medical, 5 both). Scored on v1, v2_wait
  and v2_both by `scripts/b3_review_grid.py`.
* **Tests:** the published 50-pair McNemar family is reproduced unchanged; the family with the new
  arms is reported separately; PAL v. direct within each model (BH over six), Fable 5.2 PAL v.
  direct among them; all six method pairs within Fable 5.2 if both arms run.
