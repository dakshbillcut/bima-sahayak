# Figure data

Written by `scripts/make_paper_figures.py`. Every row is recomputed from the source named below; nothing is transcribed. Large inputs (`runs/`) are read from `BIMA_DATA_ROOT` (default: repo root).

## b2_reliability.csv

Source: `runs/b2/predictions.json` (out-of-fold predictions, n = 2308 examples from 20 source documents). Rows: 80 = 4 arms x 2 (raw, isotonic) x 10 bins.

Columns: `arm`; `calibrated` (0 raw `p_allowed`, 1 `p_allowed_calibrated`); `bin` (0-9, equal-mass, sorted by confidence, `np.array_split` exactly as `bima.eval.stats.ece_equal_mass`); `n`; `mean_confidence` (confidence in the predicted class, pred = p >= 0.5); `accuracy` (pred == y_true).

ECE (10 equal-mass bins) computed from these bins:

| Arm | Raw ECE | Isotonic ECE | mean conf | accuracy | overconfident in every raw bin |
|---|---:|---:|---:|---:|---|
| lightgbm (metadata + tfidf) | 0.1227 | 0.0719 | 0.9701 | 0.8475 | yes |
| lightgbm (metadata) | 0.0914 | 0.0715 | 0.9254 | 0.8341 | yes |
| logreg (metadata) | 0.0392 | 0.0838 | 0.8282 | 0.7890 | yes |
| majority | 0.5338 | 0.5338 | 1.0000 | 0.4662 | yes |

Check against `reports/02_statistics.md` (lightgbm (metadata + tfidf)): raw ECE 0.1227 vs reported 0.1227 -> **match**; isotonic ECE 0.0719 vs reported 0.0719 (10 bins) -> **match**; mean confidence 0.9701 and accuracy 0.8475 vs reported 0.9701 and 0.8475.
The report's "0.8-0.9 confidence bin" is an equal-width bin, not one of these equal-mass bins. Recomputed: confidence in [0.8, 0.9) holds 82 predictions at mean confidence 0.849 and accuracy 0.500 (reported: 82, 0.849, 0.500) -> **match**.

## gate_detection.csv

Source: recomputed. Claims `generate_corpus(200, seed=11)` + `spec_for(..., exempt=[pharmacy, consumables, implant])`; truth `bima.engine.claims.adjudicate`; new gate `bima.eval.gate.gate`; old gate `bima.models.verification_b4.deterministic_gate` (the same import `scripts/run_gate_study.py` uses). Payable claims only: n = 176 of 200; 72 room-breach, 104 no-breach. Rows: 72 = 12 perturbations x 2 gates x 3 subsets.

Candidate = truth x (100 + pct)/100, quantised to paise. Columns: `perturbation_pct`, `gate` (old/new), `subset` (all / room_breach / no_breach), `n`, `caught` (gate flagged the candidate), `rate`.

`room_breach` = the engine's trace contains a `room_rent_cap` step. It agrees with `SyntheticBill.breaches_typical_room_cap` on 176 of 176 payable claims.

Check against `results/gate_study.json` (caught counts, n = 176):

| pct | old (json) | new (json) | old (here) | new (here) | |
|---:|---:|---:|---:|---:|---|
| -100 | 0 | 176 | 0 | 176 | match |
| -50 | 0 | 176 | 0 | 176 | match |
| -10 | 0 | 176 | 0 | 176 | match |
| -1 | 0 | 176 | 0 | 176 | match |
| +1 | 100 | 105 | 100 | 105 | match |
| +10 | 104 | 109 | 104 | 109 | match |
| +50 | 161 | 161 | 161 | 161 | match |
| +100 | 171 | 171 | 171 | 171 | match |

## gate_interval_width.csv

Source: recomputed as above. One row per payable claim, n = 176. Columns: `claim_id`, `gross`, `p_lo`, `p_hi` (the interval `gate()` proves the payable lies in), `relative_width` = (p_hi - p_lo)/gross, `room_breach` (0/1).

relative_width: median 1.18e-05, IQR [7.74e-06, 0.14], max 0.4281, mean 0.0716. Median among room-breach claims 0.1525; among no-breach claims 8.17e-06.
Check against `results/gate_study.json` `interval_width`: median 1.18289e-05, max 0.428078, mean 0.0716048 -> **match**.

## a1_by_complexity.csv

Source: `runs/a1_scaled/n150_r1_v5_google.json`, variant v0 (original prompt) of each method at Google (`google/gemini-2.5-flash-lite`); n = 150 claims x 4 methods = 600 rows. Complexity is recomputed from `generate_corpus(150, seed=11)` + `spec_for` + `adjudicate`, joined on `claim_id` (every claim joined).

**The Anthropic n = 150 per-claim records do not exist.** The headline A1 run (PAL at Anthropic, 82.3%) survives only as console output (`runs/a1_scaled/n150_r2_v1_anthropic-google.console.log`); its per-claim records were lost (silent bug 15). This figure is therefore Google-only and cannot show the Anthropic PAL/CoT comparison per claim.

Columns: `claim_id`; `n_lines` (bill line items, including non-payable lines); `n_steps` (`len(adjudicate(...).steps)`, zero-rupee steps are dropped by the engine); `proportionate` (0/1, the trace has a `room_rent_proportionate` step); `method` (pal, llm_cot, llm_direct, llm_structured); `provider`; `variant`; `repeat` (always 0 here); `correct` (the file's `exact`, |predicted - truth| <= Rs 1); `repudiated` (0/1, engine pays 0 on admissibility grounds, n_steps = 0).

Corpus complexity: n_steps distribution {0: 19, 2: 76, 3: 3, 4: 51, 5: 1}; proportionate fired on 52 of 150; repudiated 19; n_lines min/max/median (15, 36, 25.5).

Exact rate recomputed from the per-claim rows vs the file's own `exact_rate`: llm_direct@google#v0 0.0267/0.0267 match; llm_cot@google#v0 0.6000/0.6000 match; llm_structured@google#v0 0.0600/0.0600 match; pal@google#v0 0.4000/0.4000 match.

Accuracy by n_steps (correct/n). `steps=0` are exactly the repudiated claims (engine pays 0), so that column measures whether a method applies the waiting-period exclusion at all:

| method | steps=0 | steps=2 | steps=3 | steps=4 | steps=5 |
|---|---:|---:|---:|---:|---:|
| pal | 0/19 | 40/76 | 2/3 | 17/51 | 1/1 |
| llm_cot | 0/19 | 66/76 | 2/3 | 21/51 | 1/1 |
| llm_structured | 0/19 | 9/76 | 0/3 | 0/51 | 0/1 |
| llm_direct | 0/19 | 4/76 | 0/3 | 0/51 | 0/1 |

Accuracy by proportionate deduction (correct/n):

| method | proportionate=0 | proportionate=1 |
|---|---:|---:|
| pal | 42/98 (0.43) | 18/52 (0.35) |
| llm_cot | 68/98 (0.69) | 22/52 (0.42) |
| llm_structured | 9/98 (0.09) | 0/52 (0.00) |
| llm_direct | 4/98 (0.04) | 0/52 (0.00) |

## a1_n12_by_complexity.csv

Source: `runs/a1/results.json` (n = 12 claims, 3 repeats, providers anthropic, google, openai; 4 LLM methods). Rows: 432. Same columns; `variant` is always v0 and `repeat` is the 0-based order in which a claim's record appears in the file. Complexity from `generate_corpus(12, seed=11)` (every claim joined). Exact rates recomputed vs file: llm_direct@anthropic match; llm_cot@anthropic match; llm_structured@anthropic match; pal@anthropic match; llm_direct@openai match; llm_cot@openai match; llm_structured@openai match; pal@openai match; llm_direct@google match; llm_cot@google match; llm_structured@google match; pal@google match.

## b4_ladder.csv

Source: `runs/b4_scaled/results.json` `summaries` (n = 100 claims per arm; generators {'anthropic': 'anthropic/claude-haiku-4.5', 'google': 'google/gemini-2.5-flash-lite'}). Rows: 14 = 2 generators x 7 rungs (rung `none` is the unverified baseline; `llm_judge@X` means judged by provider X). Columns: `generator`, `rung`, `n`, `n_draft_wrong`, `exact_before`, `exact_after`, `delta` (after - before), `delta_ci_lo`/`delta_ci_hi` (paired bootstrap 95% CI, from the file's `delta_lo`/`delta_hi`), `miss_rate` (wrong drafts not flagged / wrong drafts), `false_alarm_rate` (right drafts flagged / right drafts), `flag_rate`, `reconciled_rate` (line-item rung only). Copied from the file's summaries; `exact_after` re-derived from `checks` below.

## b4_ladder_per_claim.csv

Source: `runs/b4_scaled/results.json` `checks`. Rows: 1400 = 14 arms x 100 claims. Columns: `claim_id`, `generator`, `rung`, `correct_before` (draft within Rs 1 of truth), `correct_after` (final within Rs 1), `flagged`.

exact_after recomputed from per-claim rows vs `summaries`: anthropic/none match; anthropic/deterministic_gate match; anthropic/lineitem_gate match; anthropic/self_consistency match; anthropic/chain_of_verification match; anthropic/llm_judge@anthropic match; anthropic/llm_judge@google match; google/none match; google/deterministic_gate match; google/lineitem_gate match; google/self_consistency match; google/chain_of_verification match; google/llm_judge@anthropic match; google/llm_judge@google match.
