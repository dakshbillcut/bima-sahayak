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
