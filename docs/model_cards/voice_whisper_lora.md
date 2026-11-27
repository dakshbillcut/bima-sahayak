# Whisper LoRA for common insurance questions (A1 voice): pointer

**The full card is `docs/MODEL_CARD_voice_adapt.md`** (written by the voice stream, `lead/voice`, merged
28 Nov 2026). The experiment was pre-registered in `docs/VOICE_ADAPT.md` (lead prompt section 3, cap
`A1_voice_adapt` $20) and is reported in `reports/A1_voice_adapt.md`.

In short, from HEADLINE N-V-1 to N-V-6: whisper-medium with LoRA (r 32; encoder and decoder, and a decoder-only
arm), trained on synthetic Sarvam `bulbul:v4-flash` speech (3,079 clips, 3.53 h) of 2,109 template questions,
with a dev split from the synthetic set only, then tested once on the 30 real clips in `data/voice/daksh/`.
Script WER 0.191 → 0.058 (paired −0.133 [−0.207, −0.067]); right answers 24 → 27 of 30, the gain all on Hindi.
It does not beat Sarvam `saaras:v4` with the product's number-word normaliser (28 of 30, WER 0.029), which stays
the product path. Weights: `models/voice_adapt/encdec/` and `models/voice_adapt/dec/` in the lead/voice worktree
(git-ignored, not committed; see the full card). Spend $4.77 of $20.
