# Model identifiers, API versions and decoding settings (E10 / H16)

Review agent RA, 28 Nov 2026. Every row is read from the result file's `_provenance` and run
configuration, or from the code at the commit that produced it. Where a value was not recorded,
the row says so. No API call was made for this table.

**What "model ID" means here.** It is the string the code sent in the request. No result file
stores the model string the API returned: the B3 rows (`runs/b3/*/rows.jsonl`) write the
requested name (`scripts/run_b3.py`, `score()`), and OpenRouter's served string is not persisted
(`docs/PAPER_FACTS.md` §7). Two IDs carry a dated snapshot because the code sent one
(`claude-haiku-4-5-20251001`, `claude-opus-4-5-20251101`, 22 Oct ladder only).

**Transports.**
* Anthropic Messages API and Message Batches API, `https://api.anthropic.com/v1`, header
  `anthropic-version: 2023-06-01` (`src/bima/llm/anthropic_direct.py` and
  `src/bima/models/anthropic_client.py`, `VERSION`; unchanged since both files were added on
  22 Oct, `241dee8`, `9f0b986`). Batches are billed at 50%.
* OpenRouter chat completions, `https://openrouter.ai/api/v1` (`src/bima/models/llm.py`,
  `BASE_URL`). Never sent: `top_p`, `seed`, provider routing, reasoning settings. Timeout 180 s,
  3 retries.

## Settlement and verification experiments in the report

| Report item | Run (date, UTC) | Transport | Model ID as sent | Temperature | Thinking / effort | max_tokens | Other | Provenance (result file; commit; seed) |
|---|---|---|---|---|---|---|---|---|
| Fig 7.3 (150 claims) | A1 scaled, 24 Sep | OpenRouter | `anthropic/claude-haiku-4.5`, `google/gemini-2.5-flash-lite` | 0.0 | none sent | direct 1,000, CoT 4,000, structured 3,000, PAL 8,000 (current code; `docs/PAPER_FACTS.md` §7 records "as above") | JSON mode for structured; 2 repeats; 2,400 calls | `results/paper_tables.json` → `A1_scaled`, transcribed from `runs/a1_scaled/n150_r2_v1_anthropic-google.console.log`; per-claim rows lost (bug 15); no commit (repository had none) |
| Table 7.2, Fig 7.6 (B4, 100 claims): drafts | B4 scaled, 24 Sep 13:12 | OpenRouter | drafts: `anthropic/claude-haiku-4.5` ("Anthropic drafts"), `google/gemini-2.5-flash-lite` ("Google drafts") | 0.0 | none sent | 4,000 | | `runs/b4_scaled/results.json` (sha256 `b83a953699823f1a`, `providers`); git "uncommitted", source digest `3a301e86bfba07c2`; seed 11; argv `--claims 100 --providers anthropic,google --workers 8 --budget 4.5` |
| Table 7.2: checkers | same run | OpenRouter | judges and checkers: the same two IDs; "Judge: Claude Haiku" = `anthropic/claude-haiku-4.5`; "Judge: Gemini" = `google/gemini-2.5-flash-lite` | 0.0; self-consistency 0.7 (k = 3) | none sent | 4,000; line-item 8,000 | JSON mode for judge and line-item | same; detection counts in `results/b4_gate_detection.json` |
| 7.2 text: 60-claim ladder | Model ladder M1, 22 Oct 10:37 | Anthropic Messages (synchronous) | `claude-haiku-4-5-20251001`, `claude-haiku-5-5`, `claude-sonnet-4-6`, `claude-sonnet-5-5`, `claude-opus-4-5-20251101`, `claude-opus-5-5`, `claude-fable-5-1` | 0.0 for Haiku 4.5 and Opus 4.5; not sent (refused) for the others | effort `low` requested for all (`output_config.effort` with adaptive thinking). Accepted by Haiku 5.5, Sonnet 4.6, Sonnet 5.5, Opus 5.5, Fable 5.1; refused by Haiku 4.5 and Opus 4.5, which ran without thinking at temperature 0 (`thinking_mode` per cell) | per method, 1,000 / 4,000 / 3,000 / 8,000 | 1,708 calls; seed 20261022 | `results/model_ladder_m1.json`; commit `a5f9d8c4160f` (dirty), branch main |
| 7.2 text: holdout (300 claims, 9,000 calls) | Holdout v2, 22 Oct 12:20 | Anthropic Message Batches; Gemini via OpenRouter | `claude-haiku-4-5`, `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`, `claude-fable-5-1`; `google/gemini-2.5-flash-lite` | 0.0 for Haiku 4.5 and Gemini; not sent for the 5-generation models | none sent: each 5-generation model at its default (adaptive thinking, default effort) | Haiku 4.5 and Gemini: A1 limits, draft 4,000; 5-generation models 16,000 | 300 claims × 5 calls × 6 models; seed 20261231 | `results/holdout_v2.json`; commit `ca960091a7b9` (clean); design `reports/holdout_design.md` |
| Table 7.1, Fig 7.4 (B3 test, stress, hard repeats) | B3, 11 to 12 Nov | Anthropic Message Batches | `claude-haiku-4-5`, `claude-sonnet-4-6`, `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`, `claude-fable-5-2` | 0.0 for Haiku 4.5 and Sonnet 4.6 (`temperature_pinned` per row); not sent for the 5-generation models | Haiku 4.5, Sonnet 4.6: no thinking (none requested). 5-generation models: no `thinking` and no effort sent (model default) in `main`, `others`, `reserve_fable52`, `stress`, `hard_repeats`; effort sent only in M2/M3: `low` (Haiku 5.5, Sonnet 5.5, Opus 5.5), `high` (Opus 5.5), `medium` (Sonnet 5.5) | Haiku 4.5, Sonnet 4.6: per method 1,000 / 4,000 / 3,000 / 8,000; 5-generation models 16,000 | thinking tokens per arm in `reports/B3_results.md` (0 for Sonnet 5.5 at low and medium) | `results/b3_main.json` (`3c730646c9a7`, clean), `b3_hard_repeats.json` (`f5f01a4bbe39`), `b3_stress.json` (`a9f34a9ab98d`), `b3_others.json` (`275a11019416`, clean), `b3_m2_low.json` (`eb81d3dee338`), `b3_m3_high.json` (`7f86eaab00c7`), `b3_m3_medium.json` and `b3_others_sonnet46.json` (`84f55fef61c8`), `b3_reserve_fable52.json` (`3b15a9f46b53`); all on `trackB/nov-b1`, all but two dirty; no seed (Batches); rows' sha256 in `results/b3_rescore_medical.json` → `runs` |

Notes on the B3 row:
* The default effort of each 5-generation model is not sent and not recorded in a result file.
  The project's reports state it as high for Sonnet 5.5 and medium for Opus 5.5
  (`reports/B3_results.md`, M2/M3 table; `reports/B2_A3_v3_results.md`, arms table). Treat that as
  the reports' statement, not a measured setting.
* Three of the nine stamped B3 commits (`3c730646c9a7`, `f5f01a4bbe39`, `a9f34a9ab98d`) are not in
  the current object store (`git cat-file -t` fails); the other six resolve. The per-row outputs
  are intact and checked by SHA-256 (`scripts/review_b3_stats.py` stops on a mismatch).
* The prompts were `bima.models.deduction_a1` `SYSTEM` plus `prompt_for(method, spec, claim)`,
  with `describe_policy` as it stood before `2d9d38c` (28 Nov): the models saw the keyword wording
  of sub-limits ("applies when the diagnosis mentions '<name>'") and no matching rule for the
  waiting-period list.

## Supporting components (7.6), where a setting is recorded

| Report item | Model ID as sent | Settings recorded | Source |
|---|---|---|---|
| Bill reading (600 images) | Gemini 2.5 Flash-Lite (OpenRouter), Claude Haiku 5.5, Claude Sonnet 5.5 (poor scans only) | Flash-Lite temperature 0; Claude arms at default | `reports/B7_readers.md` (line 122); `results/b7_readers_v2.json` stores no model string or setting |
| Appeal letters (450 drafts) | `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5` | adaptive thinking, default sampling, max_tokens 16,000 | `reports/A5_appeal.md` §4; `results/a5_letters_eval.json` (commit `6f9324169c97`, seed 20261116) |
| Entailment, 3-shot prompted arms | Haiku 5.5 (defaults), Gemini 2.5 Flash-Lite (temperature 0, OpenRouter), Haiku 4.5 (temperature 0), Sonnet 5.5 and Opus 5.5 (defaults) | as stated per arm | `reports/B2_A3_v3_results.md` arms table; `results/a3_v3.json` |
| Earlier OpenRouter work (A2, A3 prompted, contamination, R5) | `anthropic/claude-haiku-4.5`, `google/gemini-2.5-flash-lite`, `openai/gpt-5-nano` (A1 n = 12 only) | per experiment | `docs/PAPER_FACTS.md` §7 table |

## What is still not recorded (keep in Limitations, reworded)

1. The model string the API returned (snapshot), for every run.
2. The effort level the 5-generation models used when none was sent (only the API's thinking-token
   counts are recorded).
3. The max_tokens values in force for the A1 n = 12 run (17 Sep).
4. A git commit for the September runs (Fig 7.3, Table 7.2): they carry a source digest instead,
   because the repository had no commits then.
5. Per-claim rows of the 150-claim study behind Fig 7.3 (bug 15; console log only).
