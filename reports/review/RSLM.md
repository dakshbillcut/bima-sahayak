# RSLM: local open small language models on the B3 settlement test

Agent RSLM (GPU), 28 Nov 2026. Finding O1c item 1 (`REPORT_REVIEW_ADDENDUM.md` §1c). Design committed before any
generation: `reports/review/RSLM_design.md` (commit `9d5a0ce`). Runner `scripts/run_b3_local.py`, tests
`tests/test_b3_local.py` (7 pass). Result `results/b3_local_slm.json` (written at `f5b4915`, clean tree). Raw outputs
`runs/b3_local_slm/` (gitignored). No API call; cost $0.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| O1c (item 1) | RUN + CHANGE | Three open instruction-tuned models run locally on the RTX A4000 in 4-bit, direct and PAL, greedy, on the same 300 B3 test claims with the prompts the API arms saw; all six cells complete (300 each). Scored on v1, v2_wait, v2_both, v3 and v3_both. Llama-3.1-8B-Instruct and gemma-2-9b-it refused (HF 403, gated); Mistral-7B-Instruct-v0.3 used instead. New paragraph for Section 7.2, the "[RSLM result]" sentence and rows for the cost-and-benefit table. | `results/b3_local_slm.json`; design `9d5a0ce`; runner `109874e`, `f5b4915` | Done |

## Setup (as pre-specified)

* Models and revisions: `Qwen/Qwen2.5-7B-Instruct@a09a35458c702b33eeacc393d103063234e8bc28`,
  `mistralai/Mistral-7B-Instruct-v0.3@c170c708c41dac9275d15a8fff4eca08d52bab71`,
  `microsoft/Phi-3.5-mini-instruct@2fe192450127e6a83f7441aef6e3ca586c338b77`.
  `meta-llama/Llama-3.1-8B-Instruct` and `google/gemma-2-9b-it` returned `403 GatedRepoError` with the project token
  (access not granted to that account), so Mistral-7B-Instruct-v0.3 (open, Apache-2.0, same size class, another
  family) replaced Llama. Phi-3.5-mini (3.8B) is a third, smaller point.
* bitsandbytes 4-bit NF4, double quantisation, bf16 compute. **Package installed:** `bitsandbytes 0.50.2`
  (`pip install bitsandbytes-0.50.2-py3-none-win_amd64.whl` into the `bima` env, 28 Nov; torch 2.14.0+cu126,
  transformers 5.16.1, accelerate 1.14.0 were already there). Peak allocated GPU memory 7.4 GiB (Qwen), 8.7 GiB
  (Mistral), 8.3 GiB (Phi); process capped at 10 GB.
* Prompts: `SYSTEM` and variant-0 `prompt_for` of `deduction_a1.py` at commit `0f1b94f` (byte-identical to the file
  at `3c730646c9a7`, which ran `results/b3_main.json`), loaded from git; module sha256
  `7c7520b11a1d307a3fe94375534f504ba0ffda1e7ff63d2372da2847729c466d` on every row. The local models saw the keyword
  wording and the cap-first stage order the API models saw. Each model's own chat template.
* Greedy, `max_new_tokens` 1,000 (direct) and 8,000 (PAL), as the API arms. PAL stops at the closing code fence
  (cannot change the parse). Batched (8; 4 for Phi-3.5), length-sorted, left padding. Seed 0.
* PAL code executed by the repository's existing sandbox (`deduction_a1.run_pal`); parsing by `parse_for`; scoring by
  `rescore_b3_medical.rescore_row` and `analyse_b3.cell` (agreement within Rs 1; catastrophic = unparsed, or more than
  10% off, or more than Rs 1 off a zero key). v3/v3_both added after the runs from `data/benchmarks/b3/keys_v3.json`
  (its v1/v2 columns equal keys_v2.json, checked in `tests/test_b3_local.py`).
* Interruptions: a session restart (about 14:30) stopped the Phi-3.5 PAL run at 212 claims, and the lead's deadline
  stopped it again at 268. Each time it was resumed by claim id with the same settings; nothing was redone and the
  file holds 300 distinct claims. Runaway outputs to the 8,000-token cap (5 of 300) took up to 66 minutes per batch.
* Deviation from the design: none in prompts, decoding, parsing or scoring. The McNemar family was widened from 6
  (v1, v2_wait) to 9 tests (adding v3) after keys_v3 appeared; v3 is the 28 Nov main key.

## Results (300 B3 test claims, agreement within Rs 1, Wilson 95%)

| Model (4-bit, local) | Method | v1 | v2_wait | v3 (main key since 28 Nov) | Catastrophic v1 / v2_wait / v3 | PAL code failed | MAE v2_wait (median) | s/claim batch 8 (batch 1, dev) |
|---|---|---|---|---|---|---|---|---|
| Qwen2.5-7B-Instruct | direct | 10/300 0.033 [0.018, 0.060] | 10/300 0.033 [0.018, 0.060] | 10/300 0.033 [0.018, 0.060] | 247 / 249 / 247 | – | Rs 69,870 (50,110) | 1.2 (1.7) |
| Qwen2.5-7B-Instruct | PAL | 38/300 0.127 [0.094, 0.169] | 38/300 0.127 [0.094, 0.169] | 31/300 0.103 [0.074, 0.143] | 233 / 234 / 238 | 132 | Rs 70,069 (24,190) | 30.4 (46.2) |
| Mistral-7B-Instruct-v0.3 | direct | 0/300 0.000 [0.000, 0.013] | 0/300 0.000 [0.000, 0.013] | 0/300 0.000 [0.000, 0.013] | 261 / 262 / 263 | – | Rs 79,892 (60,307) | 2.2 (2.1) |
| Mistral-7B-Instruct-v0.3 | PAL | 3/300 0.010 [0.003, 0.029] | 3/300 0.010 [0.003, 0.029] | 3/300 0.010 [0.003, 0.029] | 292 / 292 / 292 | 257 | Rs 167,548 (59,652) | 27.9 (85.7) |
| Phi-3.5-mini-instruct | direct | 1/300 0.003 [0.001, 0.019] | 1/300 0.003 [0.001, 0.019] | 1/300 0.003 [0.001, 0.019] | 255 / 256 / 253 | – | Rs 256,980 (67,716) | 1.9 (2.2) |
| Phi-3.5-mini-instruct | PAL | 6/300 0.020 [0.009, 0.043] | 6/300 0.020 [0.009, 0.043] | 7/300 0.023 [0.011, 0.047] | 276 / 276 / 275 | 178 | outlier-dominated (median Rs 77,777) | 37.4 (35.2) |

* v2_both = v2_wait and v3_both = v3 in agreement for every cell (catastrophic counts differ by at most 2; all in
  `results/b3_local_slm.json`). Excluding the 36 ambulance-ambiguous claims: Qwen PAL 36/264 (v1, v2_wait), 29/264
  (v3); other cells 0 to 7 of 264.
* By stratum (v2_wait, easy / medium / hard of 100 each): Qwen PAL 13 / 11 / 14, Qwen direct 5 / 3 / 2; on v3 Qwen
  PAL 13 / 9 / 9.
* Paired McNemar, PAL v. direct (BH over 9 tests: 3 models x v1, v2_wait, v3): Qwen2.5-7B 36 v. 8 discordant,
  p_BH 0.00021 (v1 and v2_wait); 29 v. 8, p_BH 0.0030 (v3). Mistral 3 v. 0, p_BH 0.25; Phi-3.5 6 v. 1 (v3 7 v. 1),
  p_BH 0.19 (0.16). Only the Qwen difference is significant.
* PAL failures are the models' code, not the sandbox: Qwen 116 of 132 failures are `TypeError` from subtracting date
  strings; Mistral TypeError 162, NameError 29, KeyError 22, AttributeError 18, SyntaxError 13; Phi-3.5 NameError 119,
  SyntaxError 49. Phi-3.5 in 4-bit inserted stray digits into identifiers (e.g. `total00_payable_before_deductible`)
  in 87 of 300 PAL outputs; Qwen and Mistral 0 of 300. Whether this comes from quantisation was not tested (a dev-only
  unquantised option, `phi35mini_bf16`, is in the runner and was not run).
* MAE is dominated by a few absurd answers (Phi-3.5 PAL MAE about Rs 2.8 billion from single outliers); the median
  absolute error is the readable figure (descriptive, not in the design).
* Timings: the GPU was shared with another training job for most runs, so treat seconds per claim as upper values.
  Model load 19 to 34 s.
* Comparison on the same claims and prompts (`results/b3_rescore_medical.json`, v2_wait): Haiku 4.5 direct 0.080
  [0.054, 0.116], Haiku 4.5 PAL 0.700, Opus 5.5 PAL 0.980, Fable 5.2 direct 0.997. The best local cell (Qwen2.5-7B PAL
  0.127) is above Haiku 4.5 direct and below every other API arm.

## Paper edits

**O1c · report page 18, Section 7.2 (end of section)**
OLD: Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5, so exact inference settings must be reported with any such comparison.
NEW: Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5, so exact inference settings must be reported with any such comparison. We also ran three open instruction-tuned models locally on one 16 GB GPU, quantised to 4 bits as a laptop would run them, with the same prompts, greedy decoding and the same 300 test claims (pre-specified analysis plan, committed before the runs). Qwen2.5-7B-Instruct reached 12.7% [9.4, 16.9] agreement within Rs 1 with PAL and 3.3% [1.8, 6.0] with direct answers. Mistral-7B-Instruct-v0.3 reached 1.0% with PAL and 0.0% with direct answers, and Phi-3.5-mini 2.0% and 0.3%. Most PAL programs from these models failed to run (132, 257 and 178 of 300). The figures are the same on the original keys and the medical waiting-period keys. Llama-3.1-8B-Instruct was planned, but access to the gated weights was not granted. These models need no API call; they took about 1 to 2 seconds per claim for a direct answer and 28 to 37 seconds for PAL, and electricity was not measured. At this size a model that runs offline does not settle these claims. The engine does, with no model.

If Section 7.2 reports v3 beside v2_wait, add: "On the wording-order keys (v3), Qwen2.5-7B-Instruct PAL is 10.3% [7.4, 14.3]; the other cells are unchanged or move by one claim."

**[RSLM result]** = "Qwen2.5-7B-Instruct, the best local open model (4-bit), agreed with the reference on 12.7% [9.4, 16.9] of the 300 test claims with PAL and 3.3% [1.8, 6.0] with direct answers (v1 and v2_wait; PAL 10.3% [7.4, 14.3] on v3); Mistral-7B-Instruct-v0.3 1.0% (PAL) and 0.0% (direct); Phi-3.5-mini 2.0% (PAL) and 0.3% (direct) (results/b3_local_slm.json; reports/review/RSLM.md)."

**Cost-and-benefit table (1b), rows to add (v2_wait; v3 in brackets):**

| Configuration | Agreement | Gap to engine | Catastrophic | Cost per claim | Seconds per claim |
|---|---|---|---|---|---|
| Qwen2.5-7B-Instruct PAL (local, 4-bit) | 0.127 (0.103) | 87.3 pt (89.7) | 234 (238) | $0 API; electricity not measured | 30.4 at batch 8; 46.2 at batch 1 |
| Qwen2.5-7B-Instruct direct (local, 4-bit) | 0.033 (0.033) | 96.7 pt (96.7) | 249 (247) | $0 API; electricity not measured | 1.2 at batch 8; 1.7 at batch 1 |

Caption note: "Local models ran on a shared RTX A4000 (16 GB) in 4-bit; seconds per claim are upper values."

## New evidence

* `results/b3_local_slm.json`: `scripts/run_b3_local.py score` via `bima.runprov.write_json`; git `f5b49159af35`
  (clean, branch lead/rslm), seed 0; input hashes stamped for `data/benchmarks/b3/test.json`, `dev.json`,
  `keys_v2.json`, `keys_v3.json`, `results/engine_rule_impact.json` and every raw `runs/b3_local_slm/*/*.jsonl`;
  prompt commit `0f1b94f`. Cost USD 0 (local GPU). Dev smoke results (12 claims, batch 1) are under `dev_smoke`.

## Viva answers

* **Could a model that runs offline on a laptop do this?** Not at 4 to 8B parameters. The best local configuration,
  Qwen2.5-7B-Instruct with PAL, agreed on 38 of 300 claims (12.7% [9.4, 16.9]; 31 of 300 on the v3 keys); Mistral-7B
  and Phi-3.5-mini were at 0 to 2%. Same prompts as the API arms, greedy decoding, 4-bit weights
  (`results/b3_local_slm.json`). The deterministic engine runs on the same laptop with no model.
* **Is it the quantisation?** Not tested. Qwen's and Mistral's PAL failures are ordinary coding errors (date strings
  subtracted, wrong data structures). Phi-3.5 in 4-bit wrote stray digits into variable names in 87 of 300 programs,
  which may be a quantisation artefact; its cell should not be over-read.
* **Why not Llama?** The gated weights were refused (HTTP 403) for the project account; Mistral-7B-Instruct-v0.3 is the
  open model of the same size from another family.

## Terminology

None changed.

## Records

* **HEADLINE_NUMBERS**, examiner-review section (new ids, after N-C3-lat):
  * `| N-RSLM-1 | **Local open models on B3 test (4-bit, greedy, same prompts as the API arms; pre-specified, design 9d5a0ce)**: Qwen2.5-7B-Instruct PAL 38/300 = 0.127 [0.094, 0.169], direct 10/300 = 0.033 [0.018, 0.060]; Mistral-7B-Instruct-v0.3 PAL 3/300 = 0.010 [0.003, 0.029], direct 0/300 [0, 0.013]; Phi-3.5-mini PAL 6/300 = 0.020 [0.009, 0.043], direct 1/300 = 0.003 [0.001, 0.019]; identical on v1, v2_wait and v2_both. Catastrophic (v2_wait) 234 / 249 / 292 / 262 / 276 / 256. PAL code failed to run 132 / 257 / 178. Llama-3.1-8B-Instruct and gemma-2-9b-it not accessible (HF 403) | 300 claims | Wilson | current | results/b3_local_slm.json | python scripts/run_b3_local.py score |`
  * `| N-RSLM-2 | **Local models on v3** (beside): Qwen2.5-7B PAL 31/300 = 0.103 [0.074, 0.143], direct 10/300; Mistral PAL 3/300, direct 0/300; Phi-3.5-mini PAL 7/300 = 0.023 [0.011, 0.047], direct 1/300. PAL v. direct McNemar (BH, 9 tests): Qwen 36/8 p_BH 0.00021 (v1, v2_wait), 29/8 p_BH 0.0030 (v3); Mistral and Phi not significant | 300 | Wilson; McNemar + BH | current, beside | results/b3_local_slm.json | as N-RSLM-1 |`
  * `| N-RSLM-3 | **Local models, time and cost**: seconds per claim at batch 8, direct 1.2 / 2.2 / 1.9, PAL 30.4 / 27.9 / 37.4 (Qwen / Mistral / Phi); batch 1 on 12 dev claims, direct 1.7 / 2.1 / 2.2, PAL 46.2 / 85.7 / 35.2; GPU shared with another job, so upper values; peak GPU memory 7.4 / 8.7 / 8.3 GiB; API cost $0; electricity not measured | 300 (12 dev) | — | current | results/b3_local_slm.json → timing, dev_smoke | as N-RSLM-1 |`
* **PAPER_FACTS** (model table, beside the Qwen2.5-0.5B / 3B rows):
  * `| **RSLM** B3 settlement, local | Qwen/Qwen2.5-7B-Instruct, mistralai/Mistral-7B-Instruct-v0.3, microsoft/Phi-3.5-mini-instruct; 4-bit NF4 (bitsandbytes 0.50.2), greedy | — | — | — | 300 test claims x 2 methods x 3 models = 1,800 generations (+72 dev) | — | 0 | 28 Nov |`
  * Run note: "28 Nov GPU, RSLM: 9.0 h of generation time summed over all rows (dev and test) on the shared RTX A4000 (Phi-3.5 PAL resumed twice by claim id; nothing redone)."
* **LIMITATIONS** (new item): "Local open models were tested only at 3.8 to 7.6B parameters and only in 4-bit; Llama-3.1-8B-Instruct and Gemma-2-9B were not accessible (gated). Whether quantisation lowers their agreement was not tested. Seconds per claim were measured on a GPU shared with another job."
* **REPORT_REVIEW_RESPONSE** O1c-1 row: replace "[RSLM placeholder]" and the "Running" status with the [RSLM result] sentence above, Status Done, Owner RSLM.

## Blocked

1. Llama-3.1-8B-Instruct needs the licence accepted on the HF account behind `HF_TOKEN`, only if the examiner asks for
   Llama by name. The runner takes a new model entry with no other change.
