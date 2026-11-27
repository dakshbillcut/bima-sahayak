# Model cards

One card per model trained (or fitted) in this project. Every number is copied from a result file or a row of
`reports/HEADLINE_NUMBERS.md` / `docs/PAPER_FACTS.md`, and the card names the row. Weights are not in git; each card
says where they are on the build machine and whether they were saved at all. Nothing here was moved or copied.

| Card | Model | Used by | Weights saved |
|---|---|---|---|
| [a3_encoders_v3.md](a3_encoders_v3.md) | A3 health entailment encoders on the v3 split (5 bases x 5 seeds) | research (B2/A3 v3, the paper's A3 result) | yes, 25 models, 15.6 GB, `Desktop\bima-sahayak\models\a3_v3\` (moved from `bima-trackB`, 28 Nov) |
| [a3_encoders_v2.md](a3_encoders_v2.md) | A3 health entailment encoders on the v2 (by-book) split | research (superseded by v3) | no (only the ContractNLI-stage checkpoints) |
| [a3_encoders_phase2_and_life.md](a3_encoders_phase2_and_life.md) | Phase 2 A3 health encoders (leaky split) and A3-life encoders | research (withdrawn / life result) | no (only the ContractNLI-stage checkpoints) |
| [entailment_demo.md](entailment_demo.md) | Demo entailment model (InLegalBERT + ContractNLI, Phase 2 split, seed 0) | app: `POST /api/entailment` | yes, 419 MB, `Desktop\bima-sahayak\models\entailment\` |
| [outcome_lightgbm.md](outcome_lightgbm.md) | Award outcome model (LightGBM on metadata, isotonic calibration) | app: `POST /api/outcome`; research B2 | yes, 0.5 MB, `Desktop\bima-sahayak\models\outcome\` |
| [bm25_index.md](bm25_index.md) | BM25 precedent index (fitted, not trained) | app: appeal precedents, `POST /api/precedents`; research B1 | yes, 2.9 MB, `Desktop\bima-sahayak\models\bm25\` |
| [b6_clause_classifier.md](b6_clause_classifier.md) | B6 dicey-terms clause classifier: first training (silver v1; InLegalBERT, ModernBERT-large; 5 seeds each) and the retrain after the guideline fix (silver v2; ModernBERT-large, 5 seeds) | A3 "terms to watch" (retrained ModernBERT seed mean; every flag "possible", no threshold supported); research B6 | yes: retrained 5 models, 7.4 GB, `Desktop\bima-sahayak\models\b6_v2\`; first training 10 models, 9.4 GB, `Desktop\bima-sahayak\models\b6\` |
| [voice_whisper_lora.md](voice_whisper_lora.md) | Whisper LoRA for common insurance questions (A1 voice) | A1 voice | pointer to `docs/MODEL_CARD_voice_adapt.md` (lead/voice, merged 28 Nov) |

The app's three demo artefacts are hashed in `models/MANIFEST.json` (each worktree's `models/` is a junction to
`Desktop\bima-sahayak\models\`); the API checks each file's hash before loading it (`bima.api.models`, reported under
`models` in `GET /api/health`), and `tests/test_api_models.py` checks that all three verify and that a tampered file
fails. The large research weights (A3 v3, B6) are hashed in `results/a3_v3_models.json`,
`results/b6_models_silver_dev.json` (B6 first training) and `results/b6_models_v2.json` (B6 retrain).

Prompted (API) models are not trained here; their prompts are in `docs/prompts/` and their settings in
`docs/PAPER_FACTS.md` §7.
