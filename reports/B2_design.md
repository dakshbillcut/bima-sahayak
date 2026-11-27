# B2: A3 health v3 (re-split, retrain, re-run). Design, fixed before any result

Track B, 11 November 2026. Owner decision N5 (November plan): re-split A3
health by book and retrain. This note is committed with the split manifest
**before any model is trained or scored on the v3 split**. Protocol: November
plan, section 2.0.

## Why a v3 when v2 exists

v2 (14 Oct, `reports/A3_resplit_design.md`) already split by book after merging
the duplicated Book 14. It leaves three gaps the November protocol closes:

1. its test set came from **2 books** (results reverse between them);
2. dev was never used, so the training settings were not selected on anything,
   and the final-epoch weights were scored;
3. it deduplicated by id and exact text only, and saved no model.

v2's results stay as they are and are reported beside v3 ("old v. new").

## The split (built: `scripts/build_a3_health_v3.py` → `results/a3_v3_split.json`)

* **Pool:** health examples from the deduplicated corpus, built by the
  unchanged `bima.eval.entailment.build`; book = source PDF casefolded.
* **Near-duplicates:** 953 awards compared on word 5-shingle Jaccard (MinHash
  candidates, exact Jaccard decides, threshold 0.8; `bima.eval.neardup`).
  **16 pairs, 16 awards and 53 examples removed, all within the same book**
  (Book 19: 5, Book 9: 5, Book 6: 2, Book 18: 2, Books 12 and 17: 1 each). None crossed books.
* **Rule:** books over 10% of the pool (Books 18, 19) go to train. The rest are
  ordered by sha256("a3v3|"+book): test to ≥ 25%, dev to ≥ 12%, rest train.

| Split | Examples | Awards | Books | ENT / CON / NM |
|---|---|---|---|---|
| train | 1,850 | 556 | 9 (incl. Books 18, 19) | see manifest |
| dev | 513 | 152 | 5 (Books 2, 3, 8, 10, 12) | 71 / 138 / 304 |
| test | 794 | 229 | 5 (Books 5, 6, 9, 13, 15) | 133 / 203 / 458 |

No award id, normalised premise or near-duplicate pair crosses splits (the
builder refuses to write otherwise). File hashes are in the manifest.

**Known cost, stated in advance:** train is smaller than v2's (1,850 v. 2,670),
because v2 put 15% in test and did not use dev. Encoders may score lower than
on v2 for that reason alone.

## Sample size (decided now, from v2)

The primary comparison is a paired macro-F1 difference between two arms on the
same test examples, award-clustered. On v2 (107 awards), the bootstrap SE of
InLegalBERT+CNLI (seed 0) minus Opus 5.5 3-shot was 0.040. Scaled to 229 test
awards: **SE ≈ 0.027, 95% half-width ≈ ±0.053, smallest difference detectable
at 80% power ≈ 0.076.** The test set is all the health data there is, so n is
fixed by the corpus. Differences under ~0.08 will be reported as unresolved,
not as ties or wins.

## Arms

| Arm | Settings |
|---|---|
| bert-base-uncased, legal-bert-base-uncased, InLegalBERT, ModernBERT-large | `bima.models.train_entailment` settings as before (AdamW, wd 0.01, OneCycle 10% warm-up, batch 8 × accum 2, 512 tokens, class-weighted CE, fp16) except: **lr from {1e-5, 2e-5, 3e-5}**, **up to 5 epochs, dev macro-F1 after each, best epoch kept, stop after 2 epochs without improvement** |
| InLegalBERT + ContractNLI | ContractNLI stage as Phase 2 (2 epochs, lr 2e-5), then the health stage as above |
| Prompted, 3 runs each on the v3 test | zero-shot and 3-shot, Claude Haiku 4.5 (temperature 0) and Gemini 2.5 Flash-Lite, Phase 2's prompt, shots (from v3 train), parser. Also Claude Haiku 5.5 at its defaults (cheap). Sonnet 5.5 / Opus 5.5 only if the owner approves the cost |

**Selection, on dev only.**
* Phase 1 sweep: each encoder arm × 3 learning rates × seeds 0, 1, 2. Dev scores only; no test evaluation, no weights kept.
* Each arm's learning rate is the one with the highest mean best-epoch dev macro-F1.
* Phase 2: each arm at its chosen lr with **seeds 0–4**, early stopping on dev, best-epoch weights saved (safetensors) with sha256 in `results/a3_v3_models.json`.
* Then **one** scoring on test.

Seeds 0–2 are trained twice (once per phase) rather than keeping 45 sweep models: disk has 52 GB free.

## Analysis (primary metric: macro-F1 on v3 test)

1. Per arm, macro-F1 and per-class F1. Intervals:
   * award-clustered bootstrap, 10,000 resamples;
   * seeds averaged within each resample;
   * book-level results beside them.
2. **Seed variance** (sd over 5 seeds) and **item variance** (bootstrap) reported separately. For prompted arms, pass^3 (share right on all 3 runs) and run-to-run sd.
3. **Paired differences, Benjamini-Hochberg within this family:**
   * each fine-tuned arm minus the best prompted arm (by test mean, so the comparison is against the strongest baseline);
   * InLegalBERT+CNLI minus InLegalBERT;
   * effect with 95% interval; never a p-value alone.
4. **Old v. new:** v2 and v3 scores side by side, per arm.
5. R2 (life, 8,249 recent awards) reported in full in the same report (`reports/R2_life_recent.md` numbers, re-checked).

**What would weaken the claim "fine-tuning beats prompting":** any fine-tuned − best-prompted interval that includes zero or is negative; or the sign reversing across test books, as on v2.

## Budget and compute

* **GPU:** about 5–6 h (A4000), written as a `RUNNING:` line in `PROGRESS.md`.
* **API:** prompted arms, 794 × 2 arms × 3 runs per model, about $5 in all (Haiku 4.5 via Anthropic batch about $4, Gemini about $0.4, Haiku 5.5 about $1).
  * Ledger task: **`B3_ladder`**. The plan gives B2 no API cap; N5 groups "re-run the main LLM comparisons" with B3. This is my decision, recorded in PROGRESS.

## Amendment 2, 27 Nov 2026: Sonnet 5.5 and Opus 5.5 prompted arms (owner decision L10). Fixed before any call to either model

The owner approved these two arms (lead prompt L10) with cap **`B2_frontier_arms` = $40** (ledger commit `44e0bf6`).
Nothing below changes the split, the encoder results or the earlier prompted rows.

**Data.** The frozen v3 split; file hashes re-checked on 27 Nov and equal to `results/a3_v3_split.json`
(test `c0012f1f…ab8a81`, dev `202e4324…fad0b6`, train `1ac80607…eba0cd2`).

**Arms.** `claude-sonnet-5-5` and `claude-opus-5-5`, zero-shot and 3-shot, with exactly the protocol of the Haiku 5.5 arm:
`scripts/run_a3_v3_prompted.py`, Phase 2's `PROMPT`, `TASK`, `SYSTEM`, the same 3 shots from v3 train (`build_shots`),
premise cut at `PREMISE_CHARS`, `parse_label` (last label token), `max_tokens` 16,000, Message Batches, and the
models' defaults: no temperature and no effort sent (adaptive thinking on; default effort is high for Sonnet 5.5 and
medium for Opus 5.5). Refused, errored or unparsed answers count as wrong, as before.

**Pilot (dev only, before any test call).** 30 dev examples (seeded sample, `pilot_sample`, seed 20261127), both arms,
1 run, both models, through batches, charged to `B2_frontier_arms`; rows in `runs/a3_v3_frontier_pilot/`. It's a parse
and cost check only. Its scores are never reported as findings, and **nothing in the prompt, shots, parser or settings
changes after it, whatever it shows.** If more than 10% of a model's pilot answers fail to parse, stop and report; the
parser is not changed.

**Projection and number of runs.**
* For each model, one test run's cost P = (794 test prompts' characters × pilot input tokens per character, at batch input price)
  + (794 × pilot mean output tokens per call, per arm, at batch output price), times a 1.25 safety factor.
* Runs R = the largest of 3, 2, 1 with R × (P_Sonnet + P_Opus) ≤ $40 − pilot spend. The design's protocol is 3 runs.
* If even R = 1 doesn't fit both models, run Sonnet 5.5 once if it fits, record Opus 5.5 as not run, and stop.
* Sonnet's batch (all R runs) settles before Opus's is reserved. The reservation per request is the pilot's measured
  mean × 1.5 (the runner's rule). If the ledger refuses a reservation, stop; no money is moved between caps.

**No second look.** Each model's test batch is submitted once. No arm is re-run after its numbers are seen.
If more than 2% of a model's test requests come back errored or expired for infrastructure reasons, stop and report
before doing anything else; below that, they count as wrong, with the count reported.

**Analysis (unchanged script, `scripts/analyse_a3_v3.py`; new arms enter automatically).**
1. Per arm: macro-F1 and per-class F1, award-clustered bootstrap (10,000, seed 20261111), runs averaged within each
   resample, per-book scores, run sd, and pass^R for R ≥ 2.
2. **Primary family, as fixed above:** each fine-tuned arm minus the best prompted arm by test mean (which may now be
   a new arm), plus InLegalBERT+CNLI minus InLegalBERT; BH over these 6.
3. **Continuity:** if the best prompted arm changes, the earlier family (fine-tuned minus 3-shot Haiku 5.5, plus the
   ContractNLI contrast; BH over 6) is reported beside it unchanged, so N-A3-6 stays checkable.
4. **Secondary family (new):** each of the four new arms minus 3-shot Haiku 5.5; BH over 4. It asks whether paying
   for a larger model buys anything on this task.
5. Effects with 95% intervals, never a p-value alone. Differences below the design's detectable size (~0.076) are
   reported as unresolved.

**What the result can and can't change.** "Fine-tuning beats prompting" is already unsupported on v3 (N-A3-6). A
stronger prompted arm can only widen that gap or leave it as it is. The new question is whether a frontier model
beats the best encoder and Haiku 5.5 by a margin the test set can resolve. If the best prompted arm changes, headline
rows N-A3-5 and N-A3-6 move, and the owner is asked before the merge (lead prompt §0).
