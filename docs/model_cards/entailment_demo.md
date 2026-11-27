# Demo entailment model (InLegalBERT + ContractNLI, Phase 2 split)

**Purpose.** The app's entailment endpoint (`POST /api/entailment`, `bima.api.models`): given an award extract and a
statement about a denial ground, return ENTAILED / CONTRADICTED / NOT_MENTIONED with a distribution. Decision support
for reading precedents only; it never sets a number the user sees.

## Data and training

- Base `law-ai/InLegalBERT`, initialised from the project's ContractNLI-stage checkpoint
  `runs/a3/checkpoints/law-ai__InLegalBERT-cnli-s0` (sha256 in `docs/INVENTORY.md` §3b).
- Trained on `data/processed/a3_entailment/train.jsonl`, the **Phase 2 health train split** (2,812 examples), seed 0,
  3 epochs, 126.4 s on the RTX A4000; Phase 2 settings (`docs/PAPER_FACTS.md` §8). Built 13 Oct 2026 18:50 UTC at
  commit `44aaa1592a73` by `python scripts/build_demo_models.py entailment` (`models/build_records/entailment.json`).
- The Phase 2 split leaks: 212 of its 353 test examples have premises in train (HEADLINE `A3-0`). The model has not
  been retrained on the v2 or v3 split.

## Evaluation

From `models/build_records/entailment.json` (HEADLINE `A3-d`); no interval was computed for the demo model:

| Test | n | Macro-F1 | Accuracy |
|---|---|---|---|
| Phase 2 full test (leaked) | 353 | 0.8192 | 0.8669 |
| Phase 2 clean subset (premise not in train) | 141 | 0.6818 | 0.7943 |

Per-class F1 on the full test: ENTAILED 0.717, CONTRADICTED 0.806, NOT_MENTIONED 0.935. The reported seed-0 figure for
the original run was 0.8232 (seed range 0.8147-0.8473), so the retrain is within seed variation. CPU reload agreed on
32 of 32 examples.

## Known failures and limitations

- The honest figure is the clean-subset one (0.68 macro-F1 on 141 examples, 39 awards), not 0.82.
- On the better-built v3 split the same architecture scores 0.685 [0.653, 0.715] (HEADLINE `N-A3-2`), and a prompted
  model scores higher (3-shot Opus 5.5 0.793, `N-A3-8`). The demo has not been switched to a v3 model (the v3
  weights stay research-only).
- ENTAILED is the weakest class. Labels are rule-made from outcomes (`docs/LIMITATIONS.md` item 21).
- The label order is taken from the training code, not from the saved config (`tests/test_api_models.py`).

## Weights

Saved: **yes**. `C:\Users\dc163\Desktop\bima-sahayak\models\entailment\` (config.json, model.safetensors 437,961,724
bytes, tokenizer.json, tokenizer_config.json; 419 MB), junctioned into each worktree's `models/`. sha256 of
`model.safetensors`: `b02ce0eec167930f245e4203aef0f1365ac702c657ea2b7120d6cdb7ad0fcf09` (`models/MANIFEST.json`,
checked by the API before loading). Not in git or on Hugging Face.
