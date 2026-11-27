# Model card: whisper-medium + LoRA, adapted to common insurance questions

**Status: research artefact, not shipped.** The product's voice path stays
Sarvam saaras:v4 (build plan D2: no voice model runs on the laptop). Study:
`docs/VOICE_ADAPT.md` (pre-registration), result: `reports/A1_voice_adapt.md`.

Paper phrasing: "domain adaptation on synthetic speech of common insurance
questions, evaluated on held-out real recordings".

## What it is

| | |
|---|---|
| Base | `openai/whisper-medium` (769M parameters), Hugging Face |
| Adapter | LoRA r 32, alpha 64, dropout 0.05 (PEFT) |
| Arms | **enc+dec** (primary): q/k/v/out projections of every encoder and decoder attention block; **dec** (secondary): decoder self- and cross-attention only |
| Languages | English (en) and Hindi (hi, Devanagari; Hinglish written in Devanagari) |
| Decoding | greedy, language forced, no timestamps |
| Weights | `models/voice_adapt/encdec/` and `models/voice_adapt/dec/` in the lead/voice worktree (git-ignored, not committed); training records `reports/A1_voice_adapt_training_<arm>.json` |

## Training data

Synthetic only. 2,109 questions written from hand-made templates (no LLM;
`scripts/voice_adapt_templates.py`), English 905, Hindi 619, Hinglish 585, over
30 topics; 49 candidates excluded as too close to a test script
(`data/voice/adapt/excluded.csv`); list hash in
`data/manifests/voice_adapt_sentences.sha256`. Spoken by Sarvam
`bulbul:v4-flash` with 34 training voices, pace 0.85–1.2, temperature
0.5–0.7; train clips augmented on the fly (coloured or babble noise, reverb,
gain, AAC round trip). Dev: 210 held-out sentences in 8 held-out voices.
No real speech was used for training or selection.

## Evaluation

Once, on the 30 real clips in `data/voice/daksh/` (held out; several
speakers). See `reports/A1_voice_adapt.md` for every number, with intervals.
With the product's number-word normaliser:

| | Right on every policy (of 30) | Script WER | Hindi script WER |
|---|---|---|---|
| whisper-medium, base | 24 | 0.191 | 0.348 |
| + LoRA enc+dec | 27 | 0.058 | 0.071 |
| + LoRA dec | 27 | 0.052 | 0.058 |
| Sarvam saaras:v4 (product path) | 28 | 0.029 | 0.013 |

Synthetic dev WER (210 clips, held-out voices): base 0.273, enc+dec 0.018,
dec 0.023 (step 450 of 537). Training: RTX A4000, 41 min (enc+dec), 20 min (dec).

## Limits

* Trained on synthetic voices only; 30 real test clips, so intervals are wide.
* The training text was written knowing the test scripts' topics and an earlier
  error table (disclosed in `docs/VOICE_ADAPT.md` §2).
* Latin-script Hinglish, other Indian languages, children's and elderly voices,
  and phone-line audio are not covered.
* Script WER uses the script the speakers read as the reference, not a verbatim
  transcript (about 5% of clips paraphrased).
