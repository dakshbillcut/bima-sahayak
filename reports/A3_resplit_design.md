# A3 health re-split: design fixed before any result

Track B, 14 October 2026. The owner decided (14 Oct): re-split the A3 health
set by document, grouping by source book after merging the duplicate PDFs,
retrain all arms, re-run the prompted arms (~$1.30), and report the new split
as the main result, with the clean-141 subset as a robustness check.

## The split (built and locked before training)

`scripts/build_a3_health_v2.py` → `data/processed/a3_entailment_v2/`, manifest
`results/a3_v2_split.json`, pinned by `tests/test_locked_splits_v2.py`.

* **Input:** the deduplicated award corpus (`scripts/dedupe_awards.py`).
* **Group:** source book, case-insensitive, so the two copies of Book 14 are
  one book. 19 health books.
* **Rule:** Phase 1's rule, unchanged. Books are ordered by sha1 of the group
  key; the first 15% go to test and the next 10% to dev. Examples are built by
  the unchanged `bima.eval.entailment.build`.
* **Result:** train 2,670 examples (787 awards), dev 189 (59), **test 351
  (107 awards, from 2 books: MediClaim Book 3 and Book 17)**. No award id and
  no premise appears in two splits (checked by the builder and the test).
  None of the old 353 test examples is in the new test set: the old test came
  from the Book 14 copy, which is now in train with its duplicate.
* **Known weakness, stated in advance:** the test set comes from only two
  books, so results are clustered by book as well as by award. Intervals are
  award-clustered as in Phase 2, and book-level results are reported beside
  them.

## Arms (as Phase 2, nothing tuned)

| Arm | Runs | Settings |
|---|---|---|
| bert-base-uncased, legal-bert-base-uncased, InLegalBERT, ModernBERT-large | 3 seeds each (0, 1, 2) | `bima.models.train_entailment` defaults, as Phase 2: 3 epochs, batch 8, lr 2e-5, 512 tokens |
| InLegalBERT + ContractNLI | 3 seeds | ContractNLI stage then this split's train set, as Phase 2 |
| zero-shot and 3-shot, Claude Haiku 4.5 and Gemini 2.5 Flash-Lite | once | `scripts/run_a3_llm.py --shots 3`, via `scripts/run_a3_v2_prompted.py` (ledger: reserve, owner-approved) |

Dev is not used for model selection. Every arm is trained once per seed and
scored once on test.

## Analysis

1. **Primary:** per arm, seed-mean macro-F1 on the v2 test set, with an
   award-clustered bootstrap interval (10,000 resamples, seeds averaged within
   each resample).
2. **The Phase 2 comparison re-tested:** the paired difference between each
   fine-tuned arm and zero-shot Claude, award-clustered. The question is
   whether "fine-tuning beats prompting" holds once the split is clean.
3. **Book-level check:** each arm's macro-F1 on each of the two test books.
4. **Robustness:** the clean-141 subset of the old test set
   (`results/a3_leakage_audit.json`), already scored, reported beside the main
   result.

Reported whatever the direction.

## Addition, 22 October (before any call): the current Claude models

With the owner's Anthropic credit, the zero-shot and 3-shot arms are also run
on Claude Haiku 5.5, Sonnet 5.5, Opus 5.5 and Fable 5.1. Prompt, task text,
system prompt, shots and parser are identical to Phase 2's; models run at
their defaults (adaptive thinking, default sampling: the API rejects
temperature 0 on them). One run per arm, scored on the locked v2 test set
with the same analysis (`scripts/run_a3_v2_claude_models.py`, then
`scripts/analyse_a3_v2.py`). Not like-for-like with the temperature-0 arms;
reported as "each model at its defaults".
