"""Draft transcripts of the owner's voice clips, for the owner to correct.

A1 step 5 scores Sarvam's speech-to-text by whether the transcript led to the
right answer. That needs a reference: the question the owner meant to ask.
The owner supplies the list of questions; this script only produces a first
draft of each clip with a local model so the list can be matched to clips and
checked. These drafts are NOT references and no score is computed from them.

Model: openai/whisper-large-v3 through transformers, run locally (GPU if
present), language forced from the file name (daksh_en_* -> English,
daksh_hi_* -> Hindi), greedy decoding, so the output is repeatable.
Audio is decoded with PyAV to 16 kHz mono.

Usage:
    python scripts/voice_draft_transcripts.py data/voice/daksh \
        data/voice/daksh_draft_transcripts.csv
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

MODEL = "openai/whisper-large-v3"
LANG = {"en": "english", "hi": "hindi"}
SR = 16_000


def load_audio(path: Path) -> np.ndarray:
    import av

    chunks = []
    with av.open(str(path)) as container:
        resampler = av.AudioResampler(format="flt", layout="mono", rate=SR)
        for frame in container.decode(audio=0):
            for out in resampler.resample(frame):
                chunks.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray().reshape(-1))
    return np.concatenate(chunks).astype(np.float32)


def main(clip_dir: str, out_csv: str) -> None:
    import torch
    from transformers import pipeline

    device = 0 if torch.cuda.is_available() else -1
    dtype = torch.float16 if device == 0 else torch.float32
    asr = pipeline("automatic-speech-recognition", model=MODEL,
                   device=device, dtype=dtype)

    rows = []
    for path in sorted(Path(clip_dir).glob("*.m4a")):
        lang = path.stem.split("_")[1]
        audio = load_audio(path)
        out = asr({"raw": audio, "sampling_rate": SR},
                  generate_kwargs={"language": LANG[lang], "task": "transcribe",
                                   "num_beams": 1, "do_sample": False})
        text = out["text"].strip()
        rows.append({"file": path.name, "language": f"{lang}-IN",
                     "draft_model": MODEL, "draft_text": text})
        print(f"{path.name}\t{text}")

    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} drafts -> {out_csv}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
