# RSLM: local open small language models on the B3 settlement test

Agent RSLM (GPU), 28 Nov 2026. Finding O1c item 1 (`REPORT_REVIEW_ADDENDUM.md` §1c). Design committed before any
generation: `reports/review/RSLM_design.md` (commit `9d5a0ce`). Runner `scripts/run_b3_local.py`, tests
`tests/test_b3_local.py`. Result `results/b3_local_slm.json`. Raw outputs `runs/b3_local_slm/` (gitignored).
No API call; cost $0.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| O1c (item 1) | RUN + CHANGE | Three open instruction-tuned models, run locally on the RTX A4000 in 4-bit, direct and PAL, greedy, on the same 300 B3 test claims with the prompts the API arms saw. Scored on v1, v2_wait and v2_both. Llama-3.1-8B-Instruct and gemma-2-9b-it refused (HF 403, gated); Mistral-7B-Instruct-v0.3 used instead. New paragraph for Section 7.2 and rows for the cost-and-benefit table. | `results/b3_local_slm.json`; design `9d5a0ce`; runner `109874e` | Done |

## Setup (as pre-specified)

* Models and revisions: `Qwen/Qwen2.5-7B-Instruct@a09a3545`, `mistralai/Mistral-7B-Instruct-v0.3@c170c708`,
  `microsoft/Phi-3.5-mini-instruct@2fe19245` (full hashes in the design and the result file).
  `meta-llama/Llama-3.1-8B-Instruct` and `google/gemma-2-9b-it` returned `403 GatedRepoError` with the project token
  (access not granted to that account), so Mistral-7B-Instruct-v0.3 (open, Apache-2.0, same size class, another
  family) replaced Llama.
* bitsandbytes 4-bit NF4, double quantisation, bf16 compute. **Package installed:** `bitsandbytes 0.50.2`
  (`pip install bitsandbytes-0.50.2-py3-none-win_amd64.whl` into the `bima` env, 28 Nov; torch 2.14.0+cu126,
  transformers 5.16.1, accelerate 1.14.0 were already there). Peak allocated GPU memory 7.4 GiB (Qwen), 8.7 GiB
  (Mistral), 8.3 GiB (Phi); process capped at 10 GB.
* Prompts: `SYSTEM` and variant-0 `prompt_for` of `deduction_a1.py` at commit `0f1b94f` (byte-identical to the file
  at `3c730646c9a7`, which ran `results/b3_main.json`), loaded from git; module sha256
  `7c7520b11a1d307a3fe94375534f504ba0ffda1e7ff63d2372da2847729c466d` on every row. So the local models saw the keyword
  wording the API models saw, not the 28 Nov medical-match sheet. Each model's own chat template.
* Greedy, `max_new_tokens` 1,000 (direct) and 8,000 (PAL), as the API arms. PAL stops at the closing code fence
  (cannot change the parse). Batched (8; 4 for Phi-3.5), length-sorted, left padding. Seed 0.
* PAL code executed by the repository's existing sandbox (`deduction_a1.run_pal`); parsing by `parse_for`; scoring by
  `rescore_b3_medical.rescore_row` and `analyse_b3.cell` (agreement within Rs 1; catastrophic = unparsed, or more than
  10% off, or more than Rs 1 off a zero key).
* Interruption: the session restart at about 14:30 killed the Phi-3.5 PAL run at 212 of 300 claims; it was resumed by
  claim id with the same settings (nothing redone) and then **stopped at 268 of 300 on the lead's deadline**. The
  Phi-3.5 PAL cell is PARTIAL. Runaway outputs to the 8,000-token cap took up to 66 minutes per batch for that model.

## Results (300 B3 test claims, agreement within Rs 1, Wilson 95%)

| Model (4-bit, local) | Method | v1 | v2_wait (current) | v3 (lead/integ keys) | Catastrophic v1 / v2_wait | Unparsed | MAE v2_wait (median) | s/claim batch 8 (batch 1, dev) |
|---|---|---|---|---|---|---|---|---|
| Qwen2.5-7B-Instruct | direct | 10/300 0.033 [0.018, 0.060] | 10/300 0.033 [0.018, 0.060] | 10/300 0.033 | 247 / 249 | 0 | Rs 69,870 (50,110) | 1.2 (1.7) |
| Qwen2.5-7B-Instruct | PAL | 38/300 0.127 [0.094, 0.169] | 38/300 0.127 [0.094, 0.169] | 31/300 0.103 [0.074, 0.143] | 233 / 234 | 132 | Rs 70,069 (24,190) | 30.4 (46.2) |
| Mistral-7B-Instruct-v0.3 | direct | 0/300 0.000 [0.000, 0.013] | 0/300 0.000 [0.000, 0.013] | 0/300 | 261 / 262 | 0 | Rs 79,892 (60,307) | 2.2 (2.1) |
| Mistral-7B-Instruct-v0.3 | PAL | 3/300 0.010 [0.003, 0.029] | 3/300 0.010 [0.003, 0.029] | 3/300 0.010 | 292 / 292 | 257 | Rs 167,548 (59,652) | 27.9 (85.7) |
| Phi-3.5-mini-instruct | direct | 1/300 0.003 [0.001, 0.019] | 1/300 0.003 [0.001, 0.019] | 1/300 0.003 | 255 / 256 | 0 | Rs 256,980 (67,716) | 1.9 (2.2) |
| Phi-3.5-mini-instruct | PAL, **PARTIAL n = 268** | 5/268 0.019 [0.008, 0.043] | 5/268 0.019 [0.008, 0.043] | 6/268 0.022 [0.010, 0.048] | 246 / 246 | 161 | outlier-dominated (median Rs 78,794) | 37.3 (35.2) |

* Phi-3.5 PAL on all 300 with the 32 missing claims counted as not answered: 5/300 = 0.017 [0.007, 0.038] (v1 and v2_wait).
* v2_both equals v2_wait for every cell (`results/b3_local_slm.json`). v3 and v3_both were computed inline from
  `lead/integ:data/benchmarks/b3/keys_v3.json` (not merged; not in the result file); v3_both = v3 for every cell.
* Paired McNemar, PAL v. direct (BH over 6 tests): Qwen2.5-7B PAL right/direct wrong 36, reverse 8, p_BH 0.00014
  (both key sets); Mistral 3 v. 0, p_BH 0.375; Phi-3.5 (n = 268) 4 v. 1, p_BH 0.375.
* PAL failures are the model's code, not the sandbox: Qwen 116 of 132 failures are `TypeError` from subtracting date
  strings; Mistral 257 of 300 raise (TypeError 162, NameError 29, KeyError 22, ...). Phi-3.5 4-bit PAL inserted stray
  digits into identifiers (e.g. `total00_payable_before_deductible`) in 72 of its first 244 outputs; Qwen and Mistral 0.
  Whether that comes from 4-bit quantisation was not tested (an unquantised dev check was prepared in the runner,
  `phi35mini_bf16`, and not run).
* Timings are with the GPU shared with another training job for most of the run; treat them as upper values.
* Comparison (same claims, same prompts; `results/b3_rescore_medical.json`, v2_wait): Haiku 4.5 direct 0.080 [0.054,
  0.116], Haiku 4.5 PAL 0.700, Opus 5.5 PAL 0.980, Fable 5.2 direct 0.997. The best local cell (Qwen2.5-7B PAL 0.127)
  is below every API arm except Haiku 4.5 direct.

## Paper edits

**O1c · report page 18, Section 7.2 (end of section)**
OLD: Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5, so exact inference settings must be reported with any such comparison.
NEW: Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5, so exact inference settings must be reported with any such comparison. We also ran three open instruction-tuned models locally on one 16 GB GPU, quantised to 4 bits as a laptop would run them, with the same prompts, greedy decoding and the same 300 test claims (design committed before the runs). Qwen2.5-7B-Instruct reached 12.7% [9.4, 16.9] agreement within Rs 1 with PAL and 3.3% [1.8, 6.0] with direct answers; Mistral-7B-Instruct-v0.3 reached 1.0% and 0.0%, and Phi-3.5-mini 0.3% direct and 1.9% PAL (268 of 300 claims completed). Most PAL programs from these models failed to run (132, 257 and 161 respectively). The figures are the same on the original and the medical waiting-period keys. Llama-3.1-8B-Instruct was planned but access to the gated weights was not granted. These models cost nothing per API call but took 1 to 2 seconds per claim for a direct answer and 28 to 37 seconds for PAL; electricity was not measured. A model that runs offline at this size does not settle these claims; the engine does, at no model cost.

**[RSLM result]** = "Qwen2.5-7B-Instruct, the best local open model (4-bit), agreed with the reference on 12.7% [9.4, 16.9] of the 300 test claims with PAL and 3.3% [1.8, 6.0] with direct answers (both key sets; 10.3% PAL on the v3 keys)."

**Cost-and-benefit table (1b), rows to add (v2_wait):**

| Configuration | Agreement | Gap to engine | Catastrophic | Cost per claim | Seconds per claim |
|---|---|---|---|---|---|
| Qwen2.5-7B-Instruct PAL (local, 4-bit) | 0.127 | 87.3 pt | 234 | $0 API (electricity not measured) | 30.4 (batch 8); 46.2 (batch 1) |
| Qwen2.5-7B-Instruct direct (local, 4-bit) | 0.033 | 96.7 pt | 249 | $0 API (electricity not measured) | 1.2 (batch 8); 1.7 (batch 1) |

## New evidence

* `results/b3_local_slm.json`: written by `scripts/run_b3_local.py score` via `bima.runprov.write_json` (commit, argv,
  versions, input hashes of the test/dev sets, keys_v2.json, engine_rule_impact.json and every raw jsonl), seed 0,
  prompt commit `0f1b94f`. Cost USD 0 (local GPU). Raw outputs `runs/b3_local_slm/<model>/test_<method>.jsonl`.

## Viva answers

* **Could a model that runs offline on a laptop do this?** Not at 4-8B parameters. The best local configuration,
  Qwen2.5-7B-Instruct with PAL, agreed on 38 of 300 claims (12.7% [9.4, 16.9]); Mistral-7B and Phi-3.5-mini were at
  0-2%. Same prompts, greedy decoding, 4-bit weights (`results/b3_local_slm.json`). The deterministic engine runs on
  the same laptop with no model at all.
* **Is it the quantisation?** Not tested for Qwen or Mistral; their PAL failures are ordinary coding errors (date
  strings subtracted, wrong data structures). Phi-3.5 4-bit showed stray digits in identifiers, which may be a
  quantisation artefact; its cell is reported as partial and should not be over-read.

## Terminology

None changed.

## Records

* HEADLINE_NUMBERS (new row): `RSLM-1 | B3 test, local open models 4-bit greedy, same prompts | Qwen2.5-7B-Instruct PAL 38/300 0.127 [0.094, 0.169], direct 10/300 0.033 [0.018, 0.060]; Mistral-7B-Instruct-v0.3 PAL 3/300, direct 0/300; Phi-3.5-mini direct 1/300, PAL 5/268 (partial); identical on v1 and v2_wait; Qwen PAL v3 31/300 | results/b3_local_slm.json | $0`
* LIMITATIONS: "Local open models were tested only at 3.8-7.6B parameters, 4-bit; Llama-3.1-8B and Gemma-2-9B were not accessible (gated); the Phi-3.5 PAL cell is partial (268/300)."

## Blocked

1. Llama-3.1-8B-Instruct access (accept the licence on the HF account behind `HF_TOKEN`) if the examiner asks for Llama specifically.
2. Phi-3.5 PAL: 32 claims not generated (deadline); the runner resumes by claim id (`generate --model phi35mini --set test --methods pal`).
