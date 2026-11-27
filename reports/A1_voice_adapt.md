# A1 voice adaptation: domain adaptation on synthetic speech of common insurance questions, evaluated on held-out real recordings

Pre-registration: `docs/VOICE_ADAPT.md` (committed `5b14bcf` before any paid call or
training; addenda A1–A3 before training). Numbers: `reports/A1_voice_adapt_summary.json`
and per clip `reports/A1_voice_adapt_results.csv`, from `python scripts/eval_voice_adapt.py`
at commit `2d1f9a0`, 28 Nov 2026 (decode stage `--decode` run once, transcripts in
`data/voice/whisper_medium_{base,encdec,dec}.csv`). Model card: `docs/MODEL_CARD_voice_adapt.md`.

## Answer

* **Adaptation helped whisper-medium, by the pre-registered rule.** With number-word
  normalisation, script WER fell from **0.191 to 0.058** (primary arm, encoder and decoder
  LoRA); the paired difference is **−0.133 [−0.207, −0.067]**, entirely below zero. Clips
  right on every policy rose from 24/30 to 27/30 (McNemar 3 v. 0, p = 0.25: not
  significant at n = 30).
* **The gain is all Hindi.** Hindi script WER 0.348 → 0.071, Hindi clips right 11/15 → 14/15.
  English did not improve: 13/15 both, script WER 0.032 → 0.045.
* **The adapted model still does not beat Sarvam.** Sarvam saaras:v4 with normalisation:
  28/30 and script WER 0.029. The adapted model is 27/30 and 0.058; its WER is higher by
  **+0.029 [+0.003, +0.055]**. **Recommended product path: Sarvam saaras:v4 plus the
  product's number-word normaliser** (already merged with the A1 advisor). The adapted
  model stays a research result. Build plan D2 also keeps voice models off the laptop.
* **Normalisation matters as much as the model.** Sarvam went from 24/30 to 28/30 with the
  product's normaliser (4 v. 0 discordant, p = 0.125), and Whisper large-v3 from 20/30 to 24/30.

All rates are on the same 30 real clips (15 en-IN, 15 hi-IN, several speakers, never used
for training or selection). The intervals are wide: a Wilson interval at 27/30 is
[0.74, 0.97].

## Design in one paragraph

2,109 questions written from hand-made templates (no LLM): English 905, Hindi 619,
Hinglish 585, over 30 topics. 49 candidates were excluded as too close to a test script
(character 4-gram Jaccard ≥ 0.45, token Jaccard ≥ 0.50, or a shared word 5-gram). The
list's hash was committed before synthesis. The questions were spoken by Sarvam
`bulbul:v4-flash`: 3,079 clips, 3.53 h of audio, 34 training voices and 8 held-out dev
voices, pace 0.85–1.2. Training clips were augmented on the fly with coloured or babble
noise, reverb, gain and an AAC round trip. LoRA (r 32, alpha 64) was trained on
`openai/whisper-medium` in two arms: **enc+dec** (primary; q/k/v/out of every attention
block) and **dec** (secondary; decoder only). Training was 3 epochs, lr 5e-4, effective
batch 16, and the checkpoint was chosen by WER on the synthetic dev split only (210 clips:
held-out sentences and voices). Decoding was greedy with the language forced. Then one
test.

| Arm | Dev WER, base | Dev WER, best (step) | Training time |
|---|---|---|---|
| enc+dec | 0.273 (hi 0.430, en 0.069) | **0.018** (450; hi 0.022, en 0.013) | 41 min |
| dec | 0.273 | **0.023** (450; hi 0.033, en 0.009) | 20 min |

The fallback (lr 1e-4) was not needed: the best dev WER beat the base model's in both arms.

## Results on the 30 real clips

M1 = clips where the transcript leads the offline explainer to the script's answer on all
130 parsed policies (the criterion of `scripts/eval_a1_voice.py`), with a Wilson 95%
interval. M2 = clip × policy pairs. Script WER = word errors over the script's words,
pooled, with a bootstrap 95% interval over clips (10,000 resamples). CER = character error
rate. "Product norm." means `bima.assistant.numwords.normalise` (the A1 advisor's
normaliser, git blob `e20d8cf`) applied to both the script and the transcript. "Raw" means
no normalisation.

| System | Norm. | M1 right on every policy | M2 pairs | Script WER | CER |
|---|---|---|---|---|---|
| whisper-medium, base | raw | 23/30 [0.59, 0.88] | 3,422/3,900 | 0.213 [0.142, 0.288] | 0.136 |
| whisper-medium, base | product | 24/30 [0.63, 0.90] | 3,397/3,900 | 0.191 [0.122, 0.266] | 0.116 |
| **+ LoRA enc+dec (primary)** | raw | 25/30 [0.66, 0.93] | 3,717/3,900 | 0.092 [0.052, 0.134] | 0.060 |
| **+ LoRA enc+dec (primary)** | product | **27/30 [0.74, 0.97]** | 3,766/3,900 | **0.058 [0.031, 0.088]** | 0.024 |
| + LoRA dec (secondary) | raw | 25/30 [0.66, 0.93] | 3,717/3,900 | 0.086 [0.049, 0.125] | 0.058 |
| + LoRA dec (secondary) | product | 27/30 [0.74, 0.97] | 3,766/3,900 | 0.052 [0.026, 0.081] | 0.023 |
| Sarvam saaras:v4 | raw | 24/30 [0.63, 0.90] | 3,690/3,900 | 0.064 [0.026, 0.105] | 0.050 |
| **Sarvam saaras:v4** | product | **28/30 [0.79, 0.98]** | 3,769/3,900 | **0.029 [0.009, 0.053]** | 0.016 |
| Whisper large-v3 (reference) | raw | 20/30 [0.49, 0.81] | 3,205/3,900 | 0.169 [0.106, 0.237] | 0.116 |
| Whisper large-v3 (reference) | product | 24/30 [0.63, 0.90] | 3,287/3,900 | 0.139 [0.086, 0.199] | 0.086 |

The study's own normaliser (`bima.speech.numwords.normalise_numbers`, pre-registered and
kept as a sensitivity row) gives **identical** M1, WER and CER for every system.

### By language and by quiet against noisy (product normaliser)

| System | English M1 | English WER | Hindi M1 | Hindi WER | Quiet M1 | Quiet WER | Noisy M1 | Noisy WER |
|---|---|---|---|---|---|---|---|---|
| whisper-medium, base | 13/15 | 0.032 | 11/15 | 0.348 | 13/15 | 0.234 | 11/15 | 0.152 |
| + LoRA enc+dec | 13/15 | 0.045 | **14/15** | **0.071** | 14/15 | 0.041 | 13/15 | 0.073 |
| + LoRA dec | 13/15 | 0.045 | 14/15 | 0.058 | 14/15 | 0.041 | 13/15 | 0.061 |
| Sarvam saaras:v4 | 14/15 | 0.045 | 14/15 | 0.013 | 14/15 | 0.034 | 14/15 | 0.024 |
| Whisper large-v3 | 14/15 | 0.039 | 10/15 | 0.239 | 10/15 | 0.179 | 14/15 | 0.104 |

Every group has n = 15. A Wilson interval at 14/15 is [0.70, 0.99], at 11/15 [0.48, 0.89].
Per-group WER intervals are in the JSON. **Quiet and noisy are relative:** the split is the
median of an SNR estimate from the audio (47.1 dB), and every clip is at least 31 dB, so
"noisy" is the noisier half of fairly quiet recordings. The noisy half has more English
clips (8 of 15), which is why base whisper-medium's WER is lower there. No noise effect can
be read from this split.

### Paired comparisons (product normaliser; pre-registered: primary arm against base)

| Comparison | M1 discordant (first right only / second right only), McNemar p | Script WER difference [95%] |
|---|---|---|
| **enc+dec − base** | 3 / 0, p = 0.25 | **−0.133 [−0.207, −0.067]** |
| dec − base | 3 / 0, p = 0.25 | −0.139 [−0.213, −0.072] |
| dec − enc+dec | — | −0.006 [−0.022, +0.009] |
| enc+dec − Sarvam | 0 / 1, p = 1.0 | **+0.029 [+0.003, +0.055]** |
| dec − Sarvam | 0 / 1, p = 1.0 | +0.023 [−0.003, +0.048] |
| Sarvam: product norm. − raw | 4 / 0, p = 0.125 | — |
| large-v3: product norm. − raw | 4 / 0, p = 0.125 | — |

The minimum detectable M1 difference for McNemar at n = 30 (80% power, at the observed
discordant rate) is about 0.16, about 5 clips. Every M1 difference here is smaller than
that, so **no M1 difference is significant; the WER differences carry the result.**

**Verdict, by the rule fixed in §9 before the test: adaptation helps** (the WER interval is
entirely below 0, and M1 is not lower). **Product rule: Sarvam stays.** The adapted model
does not beat Sarvam with normalisation on either M1 or WER.

## Where the gain comes from, and the clips still wrong

* **Hindi spelling and vocabulary.** Base whisper-medium misspells common words:
  "कित्ढ़ी" for कितनी, "दाइबितीस" for डायबिटीज़, "खडचा" for खर्चा, "पौलिसी" for पॉलिसी. It writes
  English loanwords in Latin script ("proportionate discussion"). On daksh_hi_11 it drops
  the first half of the sentence. The adapted arms write the test scripts' convention, with
  English insurance words in Devanagari (रूम रेंट, सम इंश्योर्ड), and get 14/15 Hindi clips
  right. The decoder-only arm does as well as the full arm (difference −0.006
  [−0.022, +0.009]). Most of the gain is therefore in vocabulary and spelling convention,
  which the decoder learns, rather than in acoustics. Part of it is simply learning the
  test scripts' convention of writing English loanwords in Devanagari, which the training
  text uses by design.
* **Still wrong, adapted (both arms):** daksh_hi_10 ("प्रपोर्शनेट डिसक्शन" for डिडक्शन; Sarvam and
  large-v3 fail it too, 0/130 policies); daksh_en_08 (129/130; "cut 42000 from a bill", the
  speaker's wording); daksh_en_15 (127/130; "Write a complaint related to the insurer").
  daksh_en_12 got worse in WER (1 → 3 errors: "nondisclosure" joined) but kept the same
  answer.
* **Number words:** with no normalisation, every system loses daksh_en_05 and
  daksh_hi_05 ("sixty four" / चौंसठ in the script, "64" in the transcript). The adapted model
  writes digits, as it was trained to, so it needs the normaliser as much as Sarvam does.

## Caveats

* **Script WER, not WER.** The reference is the script the speakers read, not a verbatim
  transcript, and about 5% of clips were paraphrased (`data/voice/README.md`). The same
  paraphrases count against every system. `docs/BUILD_PLAN.md` says not to report a WER
  unless it is measured properly. The lead prompt asks for one, so it is reported as
  script WER and never as plain WER. **The repository and the prompt disagree here.**
* **Test-informed design** (`docs/VOICE_ADAPT.md` §2). The training text covers the 30
  scripts' topics by design and was written knowing an earlier error table. The filter
  removes near-duplicate sentences, not shared vocabulary: for example डिडक्शन, लोकपाल and
  खर्चा occur in training. This is domain adaptation to these topics, and the result should
  be read as that. It is not a claim about unseen domains.
* **One run per arm, seed 0;** n = 30; synthetic voices only.
* **Selection detail.** The epoch-end step (537) was not evaluated: 359 batches per epoch
  with accumulation 2 give 179 optimiser steps, and the script expected 540. The selected
  checkpoint is the best of steps 150, 300 and 450 (450 in both arms).
* **Explainer used for M1:** this branch's, which does not normalise numbers itself. After
  the A1 advisor merge, the product's explainer normalises internally, so on `main` the
  "raw" rows can no longer occur in the product.

## Cost and compute

* Sarvam text to speech: **$4.7745** on `A1_voice_adapt` (33 ledger charges; Rs 2 per
  1,000 characters at Rs 80/USD). That covers 3,079 clips and 190,919 characters, plus at
  most one request (62 characters, $0.0016) sent twice after the first run was stopped.
  No other paid call was made: the training text came from templates, and the Sarvam
  speech-to-text transcripts already existed.
* GPU (RTX A4000): training 41 min (enc+dec) + 20 min (dec), dev evaluations included,
  plus about 2 min for the test decode.
* Disk: synthetic audio 396 MB (`data/voice/adapt/audio/`, git-ignored), adapters 73 MB +
  49 MB (`models/voice_adapt/`, git-ignored), whisper-medium cache 2.9 GB. Intermediate
  checkpoints were deleted.
