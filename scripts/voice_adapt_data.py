"""Data, augmentation and decoding for the voice-adaptation study (docs/VOICE_ADAPT.md §6-8).

Shared by scripts/voice_adapt_train.py and scripts/eval_voice_adapt.py.
"""
from __future__ import annotations

import csv
import os
from pathlib import Path

import numpy as np

from voice_audio import SR, aac_roundtrip, read_wav16

ROOT = Path(__file__).resolve().parents[1]
ADAPT = ROOT / "data" / "voice" / "adapt"
#: VOICE_ADAPT_BASE and VOICE_ADAPT_DEVICE exist only for a CPU smoke test of the code.
BASE_MODEL = os.environ.get("VOICE_ADAPT_BASE", "openai/whisper-medium")
DEVICE = os.environ.get("VOICE_ADAPT_DEVICE", "cuda")
WHISPER_LANG = {"en-IN": "en", "hi-IN": "hi"}
MAX_SECONDS = 30.0


def items(split: str) -> list[dict]:
    """Finished synthesis requests of one split, with their target text."""
    with open(ADAPT / "tts_plan.csv", encoding="utf-8") as fh:
        plan = {r["key"]: r for r in csv.DictReader(fh)}
    with open(ADAPT / "tts_done.csv", encoding="utf-8") as fh:
        # Two synthesised clips came back 50-59 s long for 41-67 characters
        # (broken output, and over Whisper's 30 s window); clips over 30 s are
        # dropped (docs/VOICE_ADAPT.md, addendum A2).
        done = [r["key"] for r in csv.DictReader(fh) if float(r["seconds"]) <= MAX_SECONDS]
    out = []
    for k in sorted(set(done)):
        p = plan[k]
        if p["split"] == split and (ADAPT / "audio" / f"{k}.wav").exists():
            out.append({"key": k, "path": str(ADAPT / "audio" / f"{k}.wav"),
                        "lang": WHISPER_LANG[p["tts_lang"]], "group": p["group"],
                        "sentence_id": p["sentence_id"], "text": p["written"]})
    return out


# ----------------------------------------------------------- augmentation --

def _power(x: np.ndarray) -> float:
    return float(np.mean(x ** 2)) + 1e-10


def coloured_noise(n: int, colour: str, rng: np.random.Generator) -> np.ndarray:
    w = rng.standard_normal(n)
    if colour == "white":
        return w
    spec = np.fft.rfft(w)
    f = np.arange(len(spec), dtype=float)
    f[0] = 1.0
    spec = spec / (np.sqrt(f) if colour == "pink" else f)
    return np.fft.irfft(spec, n)


def add_at_snr(x: np.ndarray, noise: np.ndarray, snr_db: float) -> np.ndarray:
    noise = noise[:len(x)]
    scale = np.sqrt(_power(x) / (_power(noise) * 10 ** (snr_db / 10)))
    return x + scale * noise


def reverb(x: np.ndarray, rt60: float, rng: np.random.Generator) -> np.ndarray:
    from scipy.signal import fftconvolve

    t = np.arange(int(rt60 * SR)) / SR
    h = rng.standard_normal(len(t)) * np.exp(-6.9 * t / rt60) * 0.3
    h[0] = 1.0
    y = fftconvolve(x, h)[:len(x)]
    return y * (np.max(np.abs(x)) + 1e-9) / (np.max(np.abs(y)) + 1e-9)


def augment(x: np.ndarray, rng: np.random.Generator, babble_pool: list[str]) -> np.ndarray:
    """The pre-registered chain: reverb (p 0.3) -> noise (p 0.8) -> gain -> AAC (p 0.5)."""
    y = x.astype(np.float64)
    if rng.random() < 0.3:
        y = reverb(y, rng.uniform(0.2, 0.6), rng)
    if rng.random() < 0.8:
        if rng.random() < 0.5 and babble_pool:
            parts = []
            for p in rng.choice(babble_pool, size=int(rng.integers(3, 6)), replace=False):
                b = read_wav16(Path(p)).astype(np.float64)
                b = np.tile(b, int(np.ceil(len(y) / max(len(b), 1))) + 1)
                off = int(rng.integers(0, max(1, len(b) - len(y))))
                parts.append(b[off:off + len(y)])
            y = add_at_snr(y, np.sum(parts, axis=0), rng.uniform(5, 20))
        else:
            colour = str(rng.choice(["white", "pink", "brown"]))
            y = add_at_snr(y, coloured_noise(len(y), colour, rng), rng.uniform(5, 30))
    y = y * 10 ** (rng.uniform(-6, 6) / 20)
    peak = np.max(np.abs(y))
    if peak > 0.99:
        y = y * 0.99 / peak
    y = y.astype(np.float32)
    if rng.random() < 0.5:
        y = aac_roundtrip(y, int(rng.choice([24_000, 32_000, 48_000, 64_000])))
    return y


class SpeechSet:
    """Map-style dataset: (log-mel features, language, text)."""

    def __init__(self, rows: list[dict], feature_extractor, *, train: bool, seed: int = 0):
        self.rows = rows
        self.fe = feature_extractor
        self.train = train
        self.seed = seed
        self.pool = [r["path"] for r in rows]
        self.epoch = 0

    def __len__(self) -> int:
        return len(self.rows)

    def audio(self, i: int) -> np.ndarray:
        r = self.rows[i]
        x = read_wav16(Path(r["path"]))
        if self.train:
            rng = np.random.default_rng([self.seed, self.epoch, i])
            return augment(x, rng, self.pool)
        if i % 2 == 0:              # dev: half augmented, fixed per clip
            return augment(x, np.random.default_rng([self.seed, 99, i]), self.pool)
        return x

    def __getitem__(self, i: int) -> dict:
        x = self.audio(i)
        feats = self.fe(x, sampling_rate=SR, return_tensors="np").input_features[0]
        r = self.rows[i]
        return {"input_features": feats, "lang": r["lang"], "text": r["text"], "key": r["key"]}


class Collator:
    def __init__(self, tokenizer, max_label_tokens: int = 128):
        self.tok = tokenizer
        self.max = max_label_tokens
        self.sot = tokenizer.convert_tokens_to_ids("<|startoftranscript|>")
        self.task = tokenizer.convert_tokens_to_ids("<|transcribe|>")
        self.nots = tokenizer.convert_tokens_to_ids("<|notimestamps|>")
        self.eot = tokenizer.convert_tokens_to_ids("<|endoftext|>")
        self.lang = {lg: tokenizer.convert_tokens_to_ids(f"<|{lg}|>") for lg in ("en", "hi")}

    def __call__(self, batch: list[dict]) -> dict:
        import torch

        feats = torch.tensor(np.stack([b["input_features"] for b in batch]))
        dec, lab = [], []
        for b in batch:
            text_ids = self.tok.encode(" " + b["text"].strip(), add_special_tokens=False)
            text_ids = text_ids[:self.max - 5]
            prefix = [self.sot, self.lang[b["lang"]], self.task, self.nots]
            dec.append(prefix + text_ids)
            # Predict the text and the end; the forced prefix is not scored.
            lab.append([-100, -100, -100] + text_ids + [self.eot])
        n = max(len(d) for d in dec)
        dec_t = torch.full((len(batch), n), self.eot, dtype=torch.long)
        lab_t = torch.full((len(batch), n), -100, dtype=torch.long)
        for i, (d, la) in enumerate(zip(dec, lab, strict=True)):
            dec_t[i, :len(d)] = torch.tensor(d)
            lab_t[i, :len(la)] = torch.tensor(la)
        return {"input_features": feats, "decoder_input_ids": dec_t, "labels": lab_t}


def transcribe(model, processor, audios: list[np.ndarray], lang: str, *, batch_size: int = 16,
               device: str = DEVICE) -> list[str]:
    """Greedy decoding with the language forced, as scripts/voice_draft_transcripts.py."""
    import torch

    out = []
    for b in range(0, len(audios), batch_size):
        chunk = audios[b:b + batch_size]
        feats = processor.feature_extractor(chunk, sampling_rate=SR,
                                            return_tensors="pt").input_features
        feats = feats.to(device, dtype=next(model.parameters()).dtype)
        with torch.no_grad(), torch.autocast(device, dtype=torch.bfloat16):
            ids = model.generate(input_features=feats, language=lang, task="transcribe",
                                 num_beams=1, do_sample=False, max_new_tokens=128,
                                 use_cache=True)
        out += [t.strip() for t in processor.batch_decode(ids, skip_special_tokens=True)]
    return out
