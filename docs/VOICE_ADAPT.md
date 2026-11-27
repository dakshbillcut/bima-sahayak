# Voice adaptation: pre-registration

**Status: pre-registered on 27 Nov 2026, before any paid call, any synthetic
audio and any training.** Owner decision L11 and lead prompt section 3. Cap
`A1_voice_adapt` = $20 (`src/bima/llm/budget.py`). Branch `lead/voice`.
Anything changed after this commit is recorded in the dated addenda at the
end, with the reason; nothing above the addenda is edited after the commit.

Paper phrasing: **"domain adaptation on synthetic speech of common insurance
questions, evaluated on held-out real recordings"**.

## 1. Question

Does fine-tuning an open speech-to-text model on *synthetic* speech of
commonly asked health-insurance questions (English, Hindi, Hinglish) make it
transcribe *real* recorded questions better, in word error rate and in
whether the transcript leads the explainer to the right answer? And which
voice path should the product ship?

## 2. Test set (held out; never trained or tuned on)

* The 30 real clips in `data/voice/daksh/` (15 en-IN, 15 hi-IN, 138 s, several
  speakers), hashes in `data/manifests/voice_clips_daksh.csv`, scripts in
  `data/voice/references.csv`. No more recordings will be made.
* They are used **once**, in the final scoring run (`scripts/eval_voice_adapt.py`),
  after the adapted model is frozen. They are never used for training,
  checkpoint selection, hyperparameters, augmentation choices or the
  similarity threshold. The scoring script checks each clip's sha256 against the
  manifest before it runs.
* **Disclosure.** Before this study, two systems' transcripts of these clips
  and their errors were already published (`reports/A1_voice.md`). The
  training text covers the 30 scripts' topics *by design* (section 3 of the
  lead prompt), and its vocabulary was written knowing those scripts and that
  error table (for example the words डिडक्शन, लोकपाल, खर्चा, कागज़ are topic words
  and will occur). The near-duplicate filter (section 4) removes sentences close
  to a test script; it does not remove shared vocabulary. The number-word
  normaliser (section 7) was written knowing that 5 test scripts spell numbers
  out. Both are general rules, not fitted to the clips, but they are
  test-informed, and the report says so.

**Quiet against noisy.** No clip was labelled for noise when recorded. The
split is a fixed rule on the waveform (`scripts/voice_clip_noise.py`, output
`data/voice/clip_noise.csv`, committed with this file): SNR estimate =
10 log10((P95 − P10) / P10) of 25 ms frame powers; **noisy = below the median of
the 30 clips (47.11 dB)**, 15 noisy and 15 quiet (en 8 noisy / 7 quiet; hi 7 / 8).
It reads only audio. Every clip's estimate is at least 31 dB, so "noisy" means
*the noisier half of fairly quiet recordings*, not street noise; the report
says so.

## 3. Training text

* Generator: `scripts/voice_adapt_text.py`, seed 0. **Templates written by the
  agent (Claude) with slot filling; no LLM call** ($0). Slots vary relations,
  first names, ages, amounts, durations, diseases and procedures, insurers,
  room types and wording.
* Three groups, all spoken by Sarvam in the group's language code:
  * **English** (en-IN).
  * **Hindi** (hi-IN, Devanagari, mostly native vocabulary: कमरे का किराया,
    बीमा राशि, प्रतीक्षा अवधि).
  * **Hinglish** (hi-IN, code-mixed: Hindi grammar with English insurance
    terms written in Devanagari, the convention the test scripts use: रूम रेंट,
    सम इंश्योर्ड, वेटिंग पीरियड). Latin-script Hinglish is not covered (a limitation).
* Topics: the 30 scripts' topics and the explainer's catalogue (room rent and
  room category, ICU, sub-limits and caps, waiting periods (initial, PED,
  specific disease, maternity), out-of-pocket, co-pay, deductible, ambulance,
  deductions on a bill, documents and reimbursement, cashless and pre-auth,
  emergency and planned intimation, porting, proportionate deduction,
  Ombudsman and grievances, maternity and newborn, sum insured left,
  restoration, cumulative bonus, pre/post hospitalisation, day care, AYUSH,
  domiciliary, exclusions, definitions, policy choice for a relative,
  comparing policies, complaint letters, claim rejection).
* Each sentence has a **spoken form** (numbers as words in the sentence's
  language; sent to text to speech) and a **written form** (numbers as digits;
  the training target). The written form is `normalise_numbers(spoken)`.
* Target size **1,500 to 3,000** sentences after filtering, roughly 40%
  English, 30% Hindi, 30% Hinglish. Exact duplicates (after `wer_text`) are
  dropped.

## 4. Excluding sentences close to the test scripts

Every candidate (spoken and written form) is compared with each of the 30
scripts after `wer_text` normalisation (numbers as digits, case, punctuation,
nukta). A candidate is **excluded** when, against **any** script:

| Measure | Threshold |
|---|---|
| character 4-gram Jaccard | **≥ 0.45** |
| word-token Jaccard | **≥ 0.50** |
| shared word 5-gram | **any** |

(`bima.speech.textnorm.too_close`; tests in `tests/test_speech_numwords.py`.)
The kept list `data/voice/adapt/sentences.csv`, the excluded list with each
one's worst scores (`data/voice/adapt/excluded.csv`), and the kept list's
sha256 (`data/manifests/voice_adapt_sentences.sha256`) are committed **before
any audio is synthesised**.

## 5. Splits

* **Dev** = 10% of kept sentences (stratified by group, seed 0), synthesised
  only with **held-out voices** that never occur in training (4 English,
  4 Hindi persona names; no shared first name with a training voice). Dev is
  used for checkpoint selection and nothing else.
* **Train** = the other 90%, training voices only.
* There is no real-speech dev set. The 30 clips are test only.

## 6. Synthetic speech

* Sarvam text to speech, `bulbul:v4-flash` (API facts from
  docs.sarvam.ai/api-reference-docs/text-to-speech/convert, read 27 Nov 2026,
  logged in `data/voice/adapt/urls_fetched.csv`): 16 kHz WAV
  (`speech_sample_rate=16000`, `output_audio_codec=wav`),
  `enable_preprocessing=false` (the spoken form already has number words).
* Voices: English uses `*_en_*` personas with `en-IN`; Hindi and Hinglish use
  `*_hi_*` and `*_enhi_*` personas with `hi-IN`. About 16 training voices per
  language, 4 held-out dev voices per language (listed in the script).
* Per request: pace drawn from {0.85, 0.95, 1.0, 1.1, 1.2}, temperature from
  {0.5, 0.6, 0.7}, voice drawn uniformly from the split's voices (seed 0).
* Each train sentence is synthesised once; a random half get a second
  rendition with a different voice and pace. Each dev sentence once.
* **Cost:** Rs 2.00 per 1,000 characters (repo docs, `src/bima/api/voice.py`),
  converted at Rs 80 per USD (as `scripts/voice_sarvam_transcribe.py`; below the
  market rate, so it overstates USD, the safe side). The estimate is computed
  from the committed list and recorded in an addendum **before** the first
  call. **Stop if the estimate exceeds $15** (margin under the $20 cap). Calls
  go one at a time through the ledger (`A1_voice_adapt`), reserved in batches of
  at most 100 requests, settled at the computed cost, cached by request hash so
  a rerun never pays twice. No other paid call is made in this study (Sarvam's
  speech-to-text transcripts of the test clips already exist and are reused).
* **Augmentation** (training: on the fly, per example; dev: half the clips
  augmented once with a fixed seed): with probability 0.8 additive noise at a
  random SNR, either coloured noise (white, pink or brown; 5–30 dB) or babble
  (3–5 other training clips summed; 5–20 dB); with probability 0.5 an AAC round
  trip at 24–64 kbit/s (the test clips are AAC in m4a); with probability 0.3
  a synthetic room reverb (exponentially decaying noise impulse, RT60
  0.2–0.6 s); gain −6 to +6 dB. No real noise recordings are used (none are in
  the repository, and none are downloaded).

## 7. Model and training

* Base: **`openai/whisper-medium`** (769M parameters; fits the 16 GB RTX A4000
  for LoRA in bf16). Larger models are out of scope (lead prompt: small or medium).
* **Primary arm (enc+dec):** LoRA r = 32, alpha = 64, dropout 0.05, on
  `q_proj`, `k_proj`, `v_proj`, `out_proj` of every encoder and decoder
  attention block. **Secondary arm (dec):** the same on the decoder only
  (self- and cross-attention), which isolates vocabulary and spelling
  convention from acoustics. The secondary arm is run if GPU time allows; if
  not, the report says so.
* AdamW, lr 5e-4, 50 warm-up steps, linear decay, effective batch 16, at most
  3 epochs, bf16 autocast, gradient checkpointing, seed 0. Language token forced
  (en or hi), task `transcribe`, no timestamps, labels = written form, at most
  128 label tokens.
* Dev WER (greedy, `wer_text`) every 150 steps; keep the best; stop after
  4 evaluations without improvement. Base whisper-medium's dev WER is
  measured too.
* **No hyperparameter search.** One fallback only: if the loss diverges, or the
  best dev WER is worse than the base model's dev WER, rerun once with lr 1e-4
  and keep whichever run has the lower dev WER. Any fallback is reported.
* Intermediate checkpoints are deleted; only the chosen LoRA adapter is kept,
  under `models/voice_adapt/` (git-ignored weights; model card
  `docs/MODEL_CARD_voice_adapt.md`). Total disk for audio, checkpoints and
  caches stays under 15 GB.

## 8. Scoring (once, on the 30 clips)

Systems, all decoded greedily with the clip's language forced (as
`scripts/voice_draft_transcripts.py`):

| System | Source |
|---|---|
| Whisper medium, base | run in the scoring script |
| Whisper medium + LoRA, enc+dec (primary) | run in the scoring script |
| Whisper medium + LoRA, dec (secondary, if trained) | run in the scoring script |
| Sarvam saaras:v4 | existing `data/voice/sarvam_saaras_v4.csv` (no new call) |
| Whisper large-v3 (reference row) | existing `data/voice/daksh_draft_transcripts.csv` |

Each system is scored **without** and **with** number-word normalisation.
"With" = `bima.speech.numwords.normalise_numbers` applied to both the script
and the transcript before the explainer (what a product that normalises every
question would do). This is a small, separate module for the study; it is
not wired into the product's clause search, which the A1 advisor work owns.

Metrics:

* **M1 (primary): right on every policy.** The criterion of
  `scripts/eval_a1_voice.py`: the offline explainer gives the transcript the
  same answer as the script (route, abstention, needs, tool calls, clauses cited
  and shown) on all 130 parsed policies. k/30 with a **Wilson 95% interval**.
  (130, not 110, so the numbers stay comparable with `reports/A1_voice.md`.)
* **M2:** clip × policy pairs right, k/3,900 (descriptive).
* **M3: script WER.** Word errors (substitutions + deletions + insertions) over
  reference words, pooled over clips, after `wer_text` on both sides. 95%
  interval by bootstrap over clips (10,000 resamples, seed 0); WER is not a
  binomial proportion, so no Wilson interval. **Caveat, stated with every WER:**
  the reference is the script the speakers read, not a verbatim transcript, and
  about 5% of clips were paraphrased (`data/voice/README.md`). This inflates
  every system's WER by the same paraphrases. `docs/BUILD_PLAN.md` says not to
  report a WER unless it is measured properly; the lead prompt asks for one, so
  it is reported as *script WER* with this caveat, never as plain WER.
* **M4:** character error rate on the same texts (secondary).
* Every metric overall, by language (15/15) and by quiet/noisy (15/15).
* Base against adapted (both normalised): paired. McNemar exact test on M1;
  paired bootstrap over clips of the WER difference (adapted − base), 95%.
  Minimum detectable effect for McNemar at n = 30 is reported.

## 9. Decision rule

* **Adaptation helps** if, on all 30 clips with normalisation, the primary
  arm's script WER is lower than base whisper-medium's with the paired
  bootstrap 95% interval of the difference entirely below 0, **and** its M1 is
  not lower than base's.
* **Adaptation hurts** if that interval is entirely above 0, or its M1 is lower
  than base's with McNemar p < 0.05.
* Otherwise: **no detectable difference at n = 30**, said plainly.
* The secondary arm and Whisper large-v3 are descriptive; no claim rests on them.
* **Product path.** Build plan D2 says no voice model runs on the laptop, so the
  product keeps Sarvam saaras:v4 unless an adapted model beats Sarvam with
  normalisation on M1 **and** on script WER (normalised), and even then the
  switch is the owner's decision. Number-word normalisation is recommended for
  the product if it raises Sarvam's M1 (expected from the hand substitution in
  `reports/A1_voice.md`: 24 to 28 of 30).

## 10. Outputs

`reports/A1_voice_adapt.md` and `reports/A1_voice_adapt_results.csv`
(commit, command, data hashes, date in each), `docs/MODEL_CARD_voice_adapt.md`,
rows in `docs/PAPER_FACTS.md` and `reports/HEADLINE_NUMBERS.md`.

## Addenda

**A1, 27 Nov 2026, before the first paid call: the text and the estimate.**
`scripts/voice_adapt_text.py` produced 2,550 candidates, 2,158 after exact
duplicates, of which 49 were excluded as too close to a test script (en 37,
hi 2, Hinglish 10; `data/voice/adapt/excluded.csv`). All 2,109 left were kept
(the group quotas in the script, 1,050 / 775 / 775, were not reached): en 905,
hi 619, Hinglish 585; dev 210, train 1,899; 375 templates over 30 topics.
sha256 `d31d1274…5101` (`data/manifests/voice_adapt_sentences.sha256`).
The synthesis plan (`data/voice/adapt/tts_plan.csv`, seed 0) has 3,079 requests
(2,869 train, 210 dev) and 190,919 characters: **estimate $4.77** (Rs 381.84 at
Rs 2 per 1,000 characters and Rs 80 per USD), under the $15 stop. A pilot of
one request per voice (42 requests) runs first to check every speaker name.

**A2, 28 Nov 2026, after synthesis, before any training.** All 3,079 planned
requests were synthesised (3.53 h of audio, 396 MB). The first run stopped
when the lead's session ended (27 Nov, after 466 logged requests); its open
ledger reservation was settled by hand at the cost of the 25 requests that had
finished (one had written its audio but not its log row; that row was added,
request id "not recorded") plus the one possibly in flight, which the second
run sent again (worst case paid twice, $0.0016). **Spend: $4.7745 settled on
`A1_voice_adapt`, 33 ledger charges** (estimate was $4.77). Two clips came back
broken, 49.9 s and 59.3 s long for 41 and 67 characters (every other clip is
1.0–9.7 s); clips longer than 30 s (Whisper's input window) are dropped, which
removes exactly these two (both train). Training uses 2,867 train clips and
210 dev clips. No test clip was used for this rule.

**A3, 28 Nov 2026, before any training or test decoding: which normaliser.**
At the lead's request, the primary "with number-word normalisation" scores use
the **product's** normaliser, `bima.assistant.numwords.normalise` from the A1
advisor work (commit `f1781ae`, read from `lead/a1-advisor`, git blob
`e20d8cf…bbad12`, unchanged, until that branch is merged), not this study's
`bima.speech.numwords.normalise_numbers`. The study's normaliser is still
reported, as a sensitivity row. The decision rule in §9 is applied with the
product's normaliser. Script WER is computed as before (case, punctuation,
nukta, whitespace) after the mode's normaliser; "raw" applies none. The
explainer used for M1 is this branch's, which does not normalise internally;
after the A1 merge the product explainer normalises itself, so the product's
"raw" path no longer exists there.
