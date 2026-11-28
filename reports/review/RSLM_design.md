# RSLM: local open small language models on the B3 settlement test. Design, fixed before any generation

Examiner review, owner addendum `REPORT_REVIEW_ADDENDUM.md` §1c item 1. Written and committed on 28 Nov 2026
before any of these models generated a single token on a B3 prompt (dev or test). GPU only; no API call; cost 0.

## Question

Could an instruction-tuned open model that runs offline on one consumer GPU (a laptop-class setup) settle the
B3 claims? This is the cost-free end of the B3 comparison. It is not tuned for the task; it gets exactly the
prompts the API arms got.

## Models (Hugging Face, exact revisions)

| Order | Model | Revision (commit sha) | Params | Licence |
|---|---|---|---|---|
| 1 | `Qwen/Qwen2.5-7B-Instruct` | `a09a35458c702b33eeacc393d103063234e8bc28` | 7.6B | Apache-2.0 |
| 2 | `mistralai/Mistral-7B-Instruct-v0.3` | `c170c708c41dac9275d15a8fff4eca08d52bab71` | 7.2B | Apache-2.0 |
| 3 | `microsoft/Phi-3.5-mini-instruct` | `2fe192450127e6a83f7441aef6e3ca586c338b77` | 3.8B | MIT |

* **Llama-3.1-8B-Instruct was the intended second model and is not used:** with the project's HF token the hub
  returns `403 GatedRepoError` for `meta-llama/Llama-3.1-8B-Instruct` (revision `0e9e39f2...`); access has not been
  granted to that account. `google/gemma-2-9b-it` returns the same 403. Mistral-7B-Instruct-v0.3 is the open model of
  the same size class from a different family, so the comparison is still two 7-8B families.
* Phi-3.5-mini (3.8B) is a third, smaller point. It runs after models 1 and 2, if GPU time allows on 28 Nov; whether
  it ran is reported either way, and it is never chosen or dropped by its result.
* Weights are loaded from the `model-*.safetensors` shards at the pinned revision; no `trust_remote_code`
  (transformers has native Qwen2, Mistral and Phi3 classes).

## Quantisation and hardware

* bitsandbytes 0.50.2 (installed into the `bima` env with pip on 28 Nov; logged in RSLM.md), 4-bit NF4 with double
  quantisation, compute dtype bfloat16. This is what a laptop with an 8-12 GB GPU would run. Weights about 5 GB
  (models 1-2), 2.3 GB (model 3).
* One RTX A4000 (16 GB), shared with another agent. The process caps itself at 10 GB
  (`torch.cuda.set_per_process_memory_fraction(10/16)`) and records peak allocated memory per model.
* torch 2.14.0+cu126, transformers 5.16.1, accelerate 1.14.0 (recorded in the result's provenance).

## Prompts (identical to the API arms)

* `SYSTEM` and `prompt_for(method, spec, claim, variant=0)` from `src/bima/models/deduction_a1.py` **as of commit
  `0f1b94f6a71906ec1cd6fa339456bcd3bc92f539`**, the parent of `2d9d38c`. That file is byte-identical to the one at
  `3c730646c9a7`, the commit that ran `results/b3_main.json` (checked with `diff`, 28 Nov). Since `2d9d38c`
  (28 Nov) `describe_policy` prints the medical-match wording; the API models saw the keyword wording
  ("applies when the diagnosis mentions 'X'"), so the local models see that wording too. The runner loads that
  file from git at the pinned commit and records its sha256.
* Methods: `llm_direct` and `pal` (variant 0 of each). CoT and structured are not run.
* Chat format: each model's own chat template at the pinned revision, `[system: SYSTEM, user: prompt]`,
  `add_generation_prompt=True`. Where a template has no system slot, the template's own handling is used and
  recorded (Mistral v0.3 places the system text in the user turn).
* Claims: all 300 claims of `data/benchmarks/b3/test.json` (hash-locked; not modified).

## Decoding

* Greedy (`do_sample=False`; the models' sampling defaults are overridden; temperature 0 in API terms). Seed
  `torch.manual_seed(0)` set anyway.
* `max_new_tokens = max_tokens_for(method)`: 1,000 for direct, 8,000 for PAL, the same ceilings as the API arms.
* PAL only: a sequence stops once its generated text contains a second ```` ``` ```` (the closing fence). `run_pal`
  reads only the first complete fenced block, so this cannot change any parsed answer; it only saves GPU time.
* Batched generation, left padding, claims sorted by prompt length. Batch 8 for direct and PAL (4 for Phi-3.5,
  which has no grouped-query attention); on CUDA out-of-memory the batch is halved and retried. Batched greedy
  decoding can differ from batch-1 decoding by floating-point rounding; this is stated with the results.

## Parsing and execution

* `parse_for(method, response)` from the current `deduction_a1.py` (the parsers are unchanged since `0f1b94f`):
  direct = last number in the reply; PAL = `run_pal`, the repository's existing restricted executor (whitelisted
  standard-library imports, arithmetic builtins only, prints swallowed). No parser change after seeing outputs.

## Scoring (pre-specified)

* Keys: `data/benchmarks/b3/keys_v2.json` (sha256 recorded), readings **v1** (the original keyword keys, used in the
  report) and **v2_wait** (the owner's 28 Nov medical waiting-period reading, current). `v2_both` is also computed and
  reported only with the caveat that the sheets the models saw described keyword sub-limits.
* A row is right when its parsed answer is within Rs 1.00 of the key (`EXACT_TOLERANCE`), "agreement within Rs 1".
* Catastrophic, as in `scripts/run_b3.py`: unparsed, or relative error > 10% when the key is > 0, or error > Rs 1
  when the key is 0.
* Per model x method, overall and per stratum (easy / medium / hard, 100 each): agreement count and rate, Wilson
  95% interval, catastrophic count, unparsed count, MAE in rupees over parsed answers; also excluding the 36
  ambulance-rule-ambiguous test claims (`results/engine_rule_impact.json`), as `B3_results.md` does.
* Paired McNemar (exact, `bima.eval.stats.mcnemar_correctness`), PAL v. direct within each model, on each key set;
  Benjamini-Hochberg across that family.
* Seconds per claim: (a) wall-clock generation time for the 300 claims / 300 at the batch size used (throughput);
  (b) batch-1 latency, mean seconds per claim, measured on the dev smoke claims below (what a laptop running one
  claim at a time would see). Model load time is reported separately.
* Cost per claim: Rs 0 / $0 in API charges. Electricity is not measured.

## Dev smoke test (before test)

The first 4 dev claims of each stratum in file order (12 claims; the selection rule of `run_b3.load` with
`--limit 12`; keys from `keys_v2.json`, not recomputed with the current engine) per model x method at batch 1: checks that
the chat template, parser, sandbox and memory cap work, and gives the batch-1 latency. Allowed changes after it:
batch size and infrastructure fixes only. Prompts, decoding, parsers and scoring stay as written here. Dev results
are reported but never pooled with test.

## Outputs

* `results/b3_local_slm.json`, via `bima.runprov.write_json` (commit, argv, versions, input hashes).
* Raw outputs (full generated text, token counts, timing) in `runs/b3_local_slm/<model>/<set>_<method>.jsonl`
  (gitignored). Kept out of `runs/b3/` so `scripts/analyse_b3.py` and `scripts/rescore_b3_medical.py` are unaffected.
* Runner `scripts/run_b3_local.py`, tests `tests/test_b3_local.py` (scoring on a hand-made example, the early-stop
  rule, the prompt loader).
* Report `reports/review/RSLM.md`.
