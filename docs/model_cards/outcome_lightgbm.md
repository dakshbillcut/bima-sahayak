# Award outcome model (B2): LightGBM with isotonic calibration

**Purpose.** Estimate the probability that the Insurance Ombudsman decides a health complaint for the policyholder,
from metadata. Research (B2, RQ4) and the app's `POST /api/outcome`. It is a base rate by kind of complaint, not a
prediction about a person's case; no rupee figure comes from it.

## Research model (B2, Phase 2)

- Code `bima.models.outcome_prediction` (CPU). Arms: logistic regression (max_iter 2,000, C 1.0, balanced, no
  scaling); LightGBM on metadata (400 trees, lr 0.05, 31 leaves, balanced, seed 0); LightGBM + TF-IDF (600 trees, 63
  leaves; TF-IDF 40k features, 1-2 grams, min_df 3, sublinear, SVD to 200). Features: one-hot regex grounds, insurer,
  centre; year (2010 if missing); number of grounds; log premise length; has / log sum insured. Isotonic calibration
  on the first quarter of each training fold's documents. No tuning (`docs/PAPER_FACTS.md` §8).
- Data: health awards with outcome allowed / dismissed, 2,308 awards from 20 documents (19 distinct PDFs), 5 folds
  grouped by document (HEADLINE `B2-1`).
- Results (cluster intervals; HEADLINE `B2-1` to `B2-6`): LightGBM + TF-IDF accuracy 0.847 [0.757, 0.911]; LightGBM
  0.834 [0.739, 0.899]; logistic regression 0.789 [0.675, 0.866]; majority 0.466 [0.313, 0.588]. Design effect 21 to
  30, effective n about 111. ECE (10 equal-mass bins) 0.1227 [0.075, 0.194] raw, 0.0719 [0.034, 0.136] isotonic.

## Demo artefact (`models/outcome/model.joblib`)

- LightGBM (metadata) + isotonic calibration on held-out documents, trained on 2,170 health examples from 19
  documents: `GIC__mediclaim__Mediclaim-Book14.pdf` excluded as a duplicate book; 1,874 fit, 296 calibration. Built
  13 Oct 2026 18:52 UTC at commit `ec1423fc6372` by `python scripts/build_demo_models.py outcome`
  (`models/build_records/outcome.json`).
- Deduplicated 5-fold grouped CV (n = 2,170, no interval computed): accuracy 0.8194 raw / 0.8023 calibrated; ECE
  (10 equal-width bins) 0.0999 / 0.0923; Brier 0.1409 / 0.1524 (`models/build_records/outcome.json`; HEADLINE
  `B2-dup`).

## Known failures and limitations

- A duplicated book (276 examples) sat in folds 3 and 4 of the research run; LightGBM arms are 99.6-100% on it.
  Without it, LightGBM + TF-IDF 0.827 and LightGBM 0.812, point estimates only (`B2-dup`).
- Over-confident: in the 0.8-0.9 confidence bin, 82 predictions at mean confidence 0.849 were right 50.0% of the time
  [39.4%, 60.6%] (`B2-7`). Calibration helps the TF-IDF arm but makes logistic regression worse (0.039 to 0.084,
  `results/figures/README.md`).
- Outcomes are rule-read from the award text and grounds are regex mentions, not reasons (`docs/LIMITATIONS.md`
  items 1, 2); outcome rates shift by year (item 5). Earlier figures 0.917, ECE 0.0000 and majority 0.812 are
  withdrawn (bugs 1-3, `B2-w`).

## Weights

Saved: **yes**. `C:\Users\dc163\Desktop\bima-sahayak\models\outcome\model.joblib` (555,852 bytes), sha256
`c16cc4c4580ec97d841296c1fe2ddbd44cfbffae3666d80d7d3663310621d344` (`models/MANIFEST.json`). The research-run models
were not saved; their out-of-fold predictions are in `runs/b2/predictions.json` (data checkout).
