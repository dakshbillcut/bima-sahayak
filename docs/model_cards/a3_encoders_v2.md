# A3 health entailment encoders, v2 split (superseded by v3)

**Purpose.** Research only: the second A3 health comparison, after the Phase 2 test set was found to overlap train
(212 of 353 test premises in train, HEADLINE `A3-0`). Same task as [a3_encoders_v3.md](a3_encoders_v3.md). Superseded
by v3, which has five test books and a near-duplicate check (HEADLINE `N-A3-4`; superseded row "A3 health v2 encoders
0.81-0.84").

## Data and splits

Split by source book (owner's decision; `scripts/build_a3_health_v2.py`, design `reports/A3_resplit_design.md`,
locked by `tests/test_locked_splits_v2.py`), hashes from `results/a3_v2_split.json`:

| Split | Rows | Awards | File sha256 | IDs sha256 |
|---|---|---|---|---|
| train | 2,670 | 787 | `f5155f66bed010e1cc87baa25b5b38b6f1d092de9e423ffe9dc71ff65c7cc37a` | `4f99d6b37671938aef964750113dffb4f3ebd07bb615b481c49d32cb50392532` |
| dev | 189 | 59 | `065f16b9049a56f5c8a92aaa6d1b9da35a4cf3aafc7fa242e1127ad4b772c2a9` | `d9d322710f35976af17e1e651a5d049cb6ae9531e7d107e0bfd438fc70f97e5f` |
| test | 351 | 107 | `e459ae7ff4999ab538564f53eab7dc94ddc12a873bf27d6dc5edaea7acfe1995` | `1ea9d54e04db15405aa773514f3e194911823adcc95ec8c286d1df2ea47169db` |

Test books 17 (282 examples) and 3 (69); dev book 8. No award or premise shared across splits; none of the 353 Phase 2
test examples is in the v2 test (`vs_phase1_test`). Labels rule-made from outcomes (`docs/LIMITATIONS.md` item 21).

## Base models and training

Bases as v3 (bert-base-uncased, legal-bert-base-uncased, InLegalBERT, ModernBERT-large, InLegalBERT + ContractNLI).
`bima.models.train_entailment` defaults, as Phase 2: 3 epochs, batch 8, lr 2e-5, max length 512, class-weighted
cross-entropy; seeds 0, 1, 2; **dev not used for model selection**, final-epoch weights scored on test
(`reports/A3_resplit_design.md`). 15 encoder runs, about 1.2 GPU hours on the RTX A4000 (`reports/A3_resplit_results.md`).
Per-run records (train seconds, predictions, confidences): `Desktop\bima-sahayak\runs\trackB_a3_v2\*.json` (moved from `bima-trackB`, 28 Nov).

## Evaluation (v2 test, 351 examples, 107 awards)

Seed-mean macro-F1, award-clustered bootstrap, 10,000 resamples; `results/a3_v2.json` via
`reports/A3_resplit_results.md` (HEADLINE `A3v2-1` to `A3v2-3`):

| Arm | Macro-F1 [95% CI] | Minus zero-shot Claude Haiku 4.5 (pre-registered) |
|---|---|---|
| InLegalBERT + ContractNLI | 0.837 [0.784, 0.884] | +0.135 [+0.056, +0.217] |
| InLegalBERT | 0.836 [0.776, 0.889] | +0.134 [+0.049, +0.222] |
| ModernBERT-large | 0.836 [0.773, 0.892] | +0.134 [+0.048, +0.223] |
| legal-bert-base-uncased | 0.831 [0.766, 0.888] | +0.129 [+0.036, +0.222] |
| bert-base-uncased | 0.814 [0.754, 0.868] | +0.112 [+0.030, +0.197] |

3-shot Claude Haiku 4.5 scored 0.828 [0.767, 0.878], level with the encoders (`A3v2-2`).

## Known failures and limitations

- Two test books that disagree: encoders 0.864-0.891 vs 3-shot Claude 0.772 on Book 17, but 0.649-0.691 vs 0.952 on
  Book 3 (`A3v2-3`). "Fine-tuning beats prompting" is not supported in general.
- Final-epoch weights, no dev selection; three seeds.
- Superseded by v3 for every headline use.

## Weights

Saved: **no** for the evaluated models. Only the three ContractNLI-stage checkpoints (the starting point of the
InLegalBERT + ContractNLI arm) were kept: `C:\Users\dc163\Desktop\bima-sahayak\runs\trackB_a3_v2\checkpoints\law-ai__InLegalBERT-cnli-s{0,1,2}\`
(1.3 GB with the run records). The numbers above can be checked from the stored predictions in the run records, not
re-run from weights.
