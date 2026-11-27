# Data behind the working paper's figures and tables

Written by `python scripts/make_paper_data.py` from the result JSONs; do not edit by hand. `MANIFEST.json` gives, per CSV, each source file's SHA-256 and the commit that source file says produced it. Rates and F1 are rounded to 4 decimals; counts are exact. Empty cell = not in the source file. Results on synthetic bills carry `synthetic_bills = 1`.

## fig1_b3_ladder.csv

Figure 1. B3 exact-rupee match on the 300 synthetic test claims, run 0, default effort; Wilson 95%. `rate_excl_flagged` drops the claims the post-hoc answer-key audit flagged.

Rows: 22. Columns: `model`, `model_id`, `method`, `n`, `exact`, `rate`, `ci_lo`, `ci_hi`, `catastrophic`, `unparsed`, `errors_api`, `hard_rate`, `n_excl_flagged`, `rate_excl_flagged`, `ci_excl_lo`, `ci_excl_hi`, `thinking_tokens`, `visible_out_tokens`, `cost_usd`, `synthetic_bills`.

Source: `results/b3_analysis.json`.

## fig2_a3_by_test_set.csv

Figure 2. Best fine-tuned encoder against the best prompted arm on each A3 health test set (macro-F1, award-clustered bootstrap 95%; empty interval = not in the source file). The last row is 3-shot Haiku 5.5, the best prompted arm before the L10 Sonnet/Opus arms.

Rows: 5. Columns: `test_set`, `examples`, `awards`, `best_encoder`, `encoder_macro_f1`, `encoder_ci_lo`, `encoder_ci_hi`, `best_prompted`, `prompted_macro_f1`, `prompted_ci_lo`, `prompted_ci_hi`, `source`.

Source: `results/a3_leakage_audit.json`, `results/a3_v2.json`, `results/a3_v3.json`.

## tab1_corpus.csv

Table 1. Award corpus before and after deduplication (one record per whitespace- and case-normalised full_text; first by (file, source_doc, source_page_start, award_id); originals kept as *.with_duplicates.jsonl). The outcome-known shares in the paper's Table 1 come from `scripts/b1_facts/counts.py`, not from a result file, and are not here.

Rows: 5. Columns: `file`, `label`, `stage`, `rows`, `ids`, `distinct_texts`, `health`, `life`, `other`.

Source: `results/award_dedup.json`.

## tab2_b3_hard_stress.csv

Table 2. Hard stratum (100 claims, 3 runs; pass^3 = right on all three, Wilson 95%) and stress set (100).

Rows: 12. Columns: `model`, `method`, `test_rate`, `test_catastrophic`, `hard_claims`, `hard_right_all_3`, `hard_pass3`, `hard_pass3_ci_lo`, `hard_pass3_ci_hi`, `hard_pass3_excl_flagged`, `hard_any_run_right`, `run_to_run_disagreements`, `stress_n`, `stress_exact`, `stress_rate`, `stress_ci_lo`, `stress_ci_hi`, `synthetic_bills`.

Source: `results/b3_analysis.json`.

## tab3_b3_effort.csv

Table 3. Direct method by reasoning effort; `m2` = low vs default, `m3` = medium/high vs default (the stages of reports/B3_design.md); 300 test claims.

Rows: 20. Columns: `stage`, `model`, `effort`, `n`, `rate`, `ci_lo`, `ci_hi`, `hard_rate`, `thinking_tokens`, `visible_out_tokens`, `cost_usd`, `synthetic_bills`.

Source: `results/b3_analysis.json`.

## tab4_a3_v3_arms.csv

Table 4. A3 health v3 test (794 examples, 229 awards, 5 books), every arm; seed-mean macro-F1; award-clustered percentile bootstrap, 10,000 resamples, seed 20261111; seeds averaged within each resample; unparsed answers wrong.

Rows: 15. Columns: `arm`, `kind`, `runs`, `macro_f1`, `ci_lo`, `ci_hi`, `f1_entailed`, `f1_contradicted`, `f1_not_mentioned`, `run_or_seed_sd`, `item_sd`, `pass_k`, `v2_macro_f1`, `book_13`, `book_15`, `book_5`, `book_6`, `book_9`.

Source: `results/a3_v3.json`.

## tab4b_a3_v3_comparisons.csv

A3 v3 paired differences (award-clustered bootstrap, 10,000), Benjamini-Hochberg within each family.

Rows: 16. Columns: `family`, `a`, `b`, `diff`, `ci_lo`, `ci_hi`, `p_boot`, `p_bh`, `significant_bh`, `family_size`.

Source: `results/a3_v3.json`.

## tab5_b6_dispute_grounds.csv

Table 5. Health awards by denial ground mentioned (regex mention, not the ground relied on), share decided for the policyholder, Wilson 95%. Caveats: grounds are regex mentions over the whole award, not the ground relied on; outcomes are rule-derived, no human labels; an award can mention several grounds; rows overlap; ground -> term-flag mapping is a proposal, not a measurement.

Rows: 14. Columns: `ground`, `complaints`, `decided`, `for_policyholder`, `share_for_policyholder`, `ci_lo`, `ci_hi`, `settled`, `withdrawn`, `unknown`, `term_flags_proposed`.

Source: `results/b6_dispute_evidence.json`.

## a3_v2_arms.csv

A3 health v2 test (351 examples, 107 awards, books 17 and 3); seed-mean macro-F1; award-clustered percentile bootstrap, 10,000 resamples, seed 20261014; unparsed prompted answers count as wrong. Claude = Haiku 4.5.

Rows: 9. Columns: `arm`, `n_seeds_or_runs`, `macro_f1`, `ci_lo`, `ci_hi`, `minus_zero_shot_claude`, `minus_ci_lo`, `minus_ci_hi`, `book_17`, `book_3`.

Source: `results/a3_v2.json`.

## a3_phase2_full_and_clean.csv

A3 Phase 2 health test: full (353, of which 212 premises are in train) and the clean 141 (39 awards).

Rows: 9. Columns: `arm`, `full_n`, `full_macro_f1`, `clean_n`, `clean_macro_f1`, `clean_ci_lo`, `clean_ci_hi`, `leaked_macro_f1`.

Source: `results/a3_leakage_audit.json`.

## b6_human_test_per_flag.csv

B6 on the human test set (183 clauses; gold: interim primary (reports/B6_dicey_terms.md §1.1) and each annotator alone; annotators Daksh and Amey; cut 0.5). Per flag, with Wilson 95% intervals for precision and recall and a clause bootstrap for F1. Pre-registered macro-F1 over ambiguous, discretionary, hidden_limitation, undefined_term: shipped classifier 0.3024, Sonnet 5.5 zero-shot 0.3411. Superseded one-reader macro: 0.368.

Rows: 29. Columns: `set`, `arm`, `flag`, `clauses`, `positives`, `predicted`, `tp`, `fp`, `fn`, `precision`, `precision_ci_lo`, `precision_ci_hi`, `recall`, `recall_ci_lo`, `recall_ci_hi`, `f1`, `f1_ci_lo`, `f1_ci_hi`.

Source: `results/b6_gold_scores.json`.

## b6_silver_dev.csv

B6 classifiers on silver-dev (1,311 texts). Silver-dev = clauses where Claude Haiku 5.5 and Gemini 2.5 Flash-Lite agreed; 'conflicting' has no dev positives and is not scored. Not a human evaluation.

Rows: 2. Columns: `arm`, `seeds`, `macro_f1_mean`, `macro_f1_seed_sd`, `f1_ambiguous`, `sd_ambiguous`, `f1_discretionary`, `sd_discretionary`, `f1_undefined_term`, `sd_undefined_term`, `f1_hidden_limitation`, `sd_hidden_limitation`, `train_minutes_total`.

Source: `results/b6_models_silver_dev.json`.

## b7_readers.csv

B7 bill readers on 200 synthetic letters x 3 image qualities (letters v2); Wilson 95%. Before the 27 Nov OCR word-join fixes; the re-scores are in results/b7_rescore_after_wordjoin*.json.

Rows: 26. Columns: `arm`, `quality`, `readings`, `unread`, `payable_exact_k`, `payable_exact_n`, `payable_exact_ci_lo`, `payable_exact_ci_hi`, `all_lines_found_k`, `all_lines_found_n`, `all_lines_ci_lo`, `all_lines_ci_hi`, `line_recall`, `wrongful_flagged_true`, `wrongful_flagged_false`, `wrongful_missed`, `wrongful_precision`, `wrongful_recall`, `cost_usd_per_bill`, `synthetic_bills`.

Source: `results/b7_readers_v2.json`.

## Checks against the figures as drawn

The two figures in `docs/paper/build_paper.py` are drawn from hand-typed arrays. Compared with the CSVs:

- Figure 1 (`B3` in build_paper.py): 22 of 22 points match
- Figure 2 (`A3` in build_paper.py): differs: v3 by book prompted: figure 0.745, CSV 0.7932 (3_shot@claude-opus-5-5)

## Elsewhere

- `results/figures/` (`scripts/make_paper_figures.py`, needs `runs/`): B2 reliability bins, gate detection and interval widths, A1 accuracy by complexity, B4 ladder; see its README.
- `spend_by_task.csv` (Table 9 spend): written by `scripts/spend_reconciliation.py` from the shared ledger.
