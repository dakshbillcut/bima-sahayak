# A3 encoders: Phase 2 health (leaky split) and A3-life

**Purpose.** Research only. The October A3 runs: health entailment on the original split (Phase 2) and life-insurance
entailment (Phase 7, and R2 with recent awards). Kept for the record of what was claimed and why it was withdrawn.

## Data and training

- Bases `google-bert/bert-base-uncased`, `nlpaueb/legal-bert-base-uncased`, `law-ai/InLegalBERT` (109,484,547
  parameters each) and `answerdotai/ModernBERT-large` (395,834,371); a ContractNLI stage (2 epochs) first for the "+CNLI"
  arms. 3 epochs, batch 8 x accumulation 2, lr 2e-5, AdamW weight decay 0.01, OneCycle 10% warm-up, fp16, gradient
  clip 1.0, class-weighted cross-entropy, max length 512; seeds 0, 1, 2; **no model selection**, final-epoch weights
  scored on test (`docs/PAPER_FACTS.md` §8). Four unseeded health runs exist and are excluded.
- Health Phase 2 split: train 2,812 examples; test 353 examples / 99 awards, of which **212 have premises in train**
  (HEADLINE `A3-0`; `results/a3_leakage_audit.json`). Life: 2,314 examples from 3,308 distinct life awards, split
  1,870 / 29 / 415 (HEADLINE `L1`; `data/processed/a3_life_entailment/manifest.json`).
- GPU hours: 4.78 recorded training loops in October, 3.56 h excluding the discarded pre-bug-18 life runs
  (`docs/PAPER_FACTS.md` §9).

## Evaluation

- Phase 2 health, full test (superseded, leaked): ModernBERT-large 0.839 [0.764, 0.878], InLegalBERT + CNLI 0.828
  (HEADLINE `A3-1`, `A3-2`). On the 141 clean test examples (39 awards): ModernBERT 0.755 [0.672, 0.824],
  InLegalBERT + CNLI 0.727 [0.656, 0.788] (HEADLINE `A3-1c`, current); 0 of 10 encoder - Claude differences exclude
  zero on clean (`A3-3c`). "Fine-tuning beats prompting decisively" is **withdrawn** (`A3-w`).
- Life: best arm ModernBERT-large + CNLI macro-F1 0.676 [0.622, 0.729] (award-clustered), seed sd 0.006 (HEADLINE `L2`);
  ContractNLI raises macro-F1 on 4 of 4 encoders, no single interval clears zero (`L3`).

## Known failures and limitations

The Phase 2 health test leaked (above). Labels are rule-made from outcomes (`docs/LIMITATIONS.md` item 21). Several
October result files were written from dirty trees (LIMITATIONS item 19). `scripts/analyse_a3_life.py` pools three
seeds in McNemar and resamples examples, not awards (`PARKING_LOT.md`, Track B item 5).

## Weights

Saved: **no** for any evaluated model ("before November no evaluated model was saved", `docs/LIMITATIONS.md` item 14).
Only ContractNLI-stage checkpoints survive, hashes in `docs/INVENTORY.md` §3b:
`C:\Users\dc163\Desktop\Minor Project_DakshAmey\runs\a3\checkpoints\law-ai__InLegalBERT-cnli-s{0,1,2}\` and
`...\runs\a3_life\checkpoints\` (four bases x three seeds). The app's demo entailment model is a fresh retrain of the
Phase 2 InLegalBERT + CNLI arm: [entailment_demo.md](entailment_demo.md).
