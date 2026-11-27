# Voice clips for the A1 voice evaluation

`daksh/` holds 30 recorded questions: 15 English (`daksh_en_01`-`15`) and
15 Hindi (`daksh_hi_01`-`15`), 3.2-7.4 s each, 138 s in all. Hashes are in
`data/manifests/voice_clips_daksh.csv`.

**Speakers.** The clips were recorded by several people, not by the owner.
The `daksh_` prefix is the owner's folder name, not the speaker. Speakers are
not identified per clip. The owner asked for the audio to be committed
(26 Nov 2026).

> Correction: the commit messages of `cc68862` and `981be7f` call these "the
> owner's voice clips". That is wrong. They are clips from several speakers,
> as stated above.

**References.** `references.csv` is the script the speakers read, typed by
Claude from the owner's photo of it on 26 Nov 2026. The owner says about 95%
of clips follow the script word for word, so a few speakers paraphrased. The
script is the *intended question*. The evaluation asks whether the transcript
leads to the same answer as the intended question, which small paraphrases do
not change. It is not a verbatim reference, so **no word error rate is
computed or reported**.

| File | What it is |
|---|---|
| `references.csv` | the script (intended question per clip) |
| `daksh_draft_transcripts.csv` | local Whisper large-v3 drafts (`scripts/voice_draft_transcripts.py`); a second system for comparison, not a reference |
| `sarvam_saaras_v4.csv` | Sarvam speech-to-text output (`scripts/voice_sarvam_transcribe.py`) |
