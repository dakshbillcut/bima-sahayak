# Whisper LoRA for common insurance questions (A1 voice): stub

**Owned by the voice stream (`lead/voice`), not written here.** The experiment is pre-registered in
`docs/VOICE_ADAPT.md` on that branch (lead prompt section 3, cap `A1_voice_adapt` $20): LoRA on Whisper trained on
synthetic speech (Sarvam `bulbul:v4-flash`) of about 2,100 template questions, dev split from the synthetic set only,
then one test on the 30 real clips in `data/voice/daksh/`.

When that stream finishes, this card needs, in the same layout as the others: base model and LoRA settings; the
training text and its filtered-list hash; TTS voices, speeds and noise augmentation; dev results; the one test on the
30 real clips with Wilson intervals (base against adapted Whisper; Sarvam with and without number-word
normalisation; by language and by quiet against noisy); known failures; where the adapter weights are saved and
whether they are.

Until then: not recorded here.
