"""Synthetic speech for the voice-adaptation study: Sarvam bulbul:v4-flash (paid; ledger).

Pre-registered in docs/VOICE_ADAPT.md, section 6.

API facts (docs.sarvam.ai/api-reference-docs/text-to-speech/convert, read 27 Nov 2026):
POST https://api.sarvam.ai/text-to-speech, JSON, header api-subscription-key;
body text (<= 2,500 chars), language_code, model, speaker (must match the
model), pace 0.5-2.0, temperature 0.01-1.0, speech_sample_rate (16000 used),
output_audio_codec (wav), enable_preprocessing (false). Response: request_id,
audios (base64). Price: Rs 2.00 per 1,000 characters for v4-flash (repo docs,
src/bima/api/voice.py), at Rs 80 per USD (overstates USD, the safe side).

The plan (which sentence, voice, pace, temperature) is fixed by seed 0 and
written to data/voice/adapt/tts_plan.csv before any call. Audio goes to
data/voice/adapt/audio/<key>.wav (16 kHz mono, git-ignored); finished requests
are listed in data/voice/adapt/tts_done.csv. A rerun skips every finished key,
so nothing is paid twice. Calls are sequential, charged to A1_voice_adapt in
batches of at most 100.

    python scripts/voice_adapt_tts.py --plan-only      # write the plan, print the estimate
    python scripts/voice_adapt_tts.py --pilot-voices   # pilot: one request per voice
    python scripts/voice_adapt_tts.py                  # everything
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import random
import sys
import time
import urllib.error
import urllib.request
from decimal import Decimal
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.api.settings import SETTINGS  # noqa: E402  (reads .env)
from bima.llm.budget import Ledger  # noqa: E402
from voice_audio import load_audio_bytes, write_wav16  # noqa: E402

URL = "https://api.sarvam.ai/text-to-speech"
MODEL = "bulbul:v4-flash"
INR_PER_1000_CHARS = Decimal("2.00")
INR_PER_USD = Decimal("80")
STOP_ABOVE_USD = Decimal("15")
TASK = "A1_voice_adapt"
BATCH = 100
SEED = 0

ADAPT = ROOT / "data" / "voice" / "adapt"
SENTENCES = ADAPT / "sentences.csv"
SHA = ROOT / "data" / "manifests" / "voice_adapt_sentences.sha256"
PLAN = ADAPT / "tts_plan.csv"
DONE = ADAPT / "tts_done.csv"
AUDIO = ADAPT / "audio"

PACES = [0.85, 0.95, 1.0, 1.1, 1.2]
TEMPS = [0.5, 0.6, 0.7]

#: bulbul:v4-flash personas (docs, 27 Nov 2026). Dev voices share no first
#: name with any training voice in either language.
VOICES = {
    ("en-IN", "train"): [
        "aditi_en_stories", "aparna_en_companion", "ashwin_en_sports", "chandrika_en_stories",
        "dev_en_conversational", "deven_en_conversation", "ishita_en_customer",
        "kalpit_en_edtech", "neha_en_customer", "ritu_en_medical", "sanchita_en_insurance",
        "shalini_en_customer", "shubh_en_narration", "simran_en_conversation",
        "varun_en_ads", "girish_en_documentary"],
    ("en-IN", "dev"): ["rohan_en_recovery", "zarina_en_conversation", "payal_en_edtech",
                       "sarang_en_narration"],
    ("hi-IN", "train"): [
        "aayan_hi_conversational", "amit_hi_conversational", "ashutosh_hi_conversational",
        "kabir_hi_conversational", "kavya_hi_conversational", "manan_hi_conversational",
        "rahul_hi_conversational", "sumit_hi_conversational", "aditya_hi_conversational",
        "ritu_hi_conversation", "roopa_hi_conversational", "shreya_hi_conversational",
        "sarika_hi_conversation", "ishita_enhi_customer", "shubh_enhi_companion",
        "shalini_enhi_customer", "sanchita_enhi_companion", "sunny_enhi_customer"],
    ("hi-IN", "dev"): ["tarun_hi_conversational", "mohit_hi_conversational",
                       "mani_hi_conversational", "vandana_hi_ecomm"],
}


def first_names(split: str) -> set[str]:
    return {v.split("_")[0] for (_, s), vs in VOICES.items() if s == split for v in vs}


assert not first_names("train") & first_names("dev"), "a dev voice shares a name with training"


def cost_usd(chars: int) -> Decimal:
    return (Decimal(chars) / 1000 * INR_PER_1000_CHARS / INR_PER_USD).quantize(Decimal("0.000001"))


def make_plan() -> list[dict]:
    want = SHA.read_text(encoding="utf-8").split()[0]
    got = hashlib.sha256(SENTENCES.read_bytes()).hexdigest()
    assert got == want, "sentences.csv does not match its committed sha256"
    with open(SENTENCES, encoding="utf-8") as fh:
        sents = list(csv.DictReader(fh))
    rng = random.Random(SEED)
    plan = []
    for s in sents:
        pool = VOICES[(s["tts_lang"], s["split"])]
        n = 1 if s["split"] == "dev" else (2 if rng.random() < 0.5 else 1)
        voices = rng.sample(pool, n)
        for k, v in enumerate(voices):
            pace, temp = rng.choice(PACES), rng.choice(TEMPS)
            body = {"text": s["spoken"], "language_code": s["tts_lang"], "model": MODEL,
                    "speaker": v, "pace": pace, "temperature": temp,
                    "speech_sample_rate": 16000, "output_audio_codec": "wav",
                    "enable_preprocessing": False}
            key = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False)
                                 .encode()).hexdigest()[:16]
            plan.append({"key": key, "sentence_id": s["id"], "rendition": k,
                         "split": s["split"], "group": s["group"], "tts_lang": s["tts_lang"],
                         "speaker": v, "pace": pace, "temperature": temp,
                         "chars": len(s["spoken"]), "spoken": s["spoken"],
                         "written": s["written"]})
    return plan


def call(body: dict) -> dict:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    for attempt in range(6):
        req = urllib.request.Request(URL, data=data, method="POST", headers={
            "Content-Type": "application/json", "api-subscription-key": SETTINGS.sarvam_key})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310
                return json.loads(r.read())
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:400]   # Sarvam's error object; no key
            if exc.code in (429, 500, 502, 503, 504) and attempt < 5:
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {exc.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < 5:
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(f"network: {exc}") from None
    raise RuntimeError("unreachable")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--pilot-voices", action="store_true",
                    help="pilot: the first planned request of each speaker")
    args = ap.parse_args()

    plan = make_plan()
    cols = list(plan[0])
    with open(PLAN, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(plan)
    total_chars = sum(p["chars"] for p in plan)
    est = cost_usd(total_chars)
    n_train = sum(p["split"] == "train" for p in plan)
    print(f"{len(plan)} requests ({n_train} train, {len(plan) - n_train} dev), "
          f"{total_chars} characters, estimate ${est} (Rs {est * INR_PER_USD:.2f})")
    if est > STOP_ABOVE_USD:
        sys.exit(f"estimate ${est} exceeds the pre-registered stop of ${STOP_ABOVE_USD}")
    if args.plan_only:
        return
    if not SETTINGS.sarvam_key:
        sys.exit("SARVAM_API_KEY is not set (.env)")

    done = set()
    if DONE.exists():
        with open(DONE, encoding="utf-8") as fh:
            done = {r["key"] for r in csv.DictReader(fh)}
    todo = [p for p in plan if p["key"] not in done]
    if args.pilot_voices:
        firsts = {}
        for p in todo:
            firsts.setdefault(p["speaker"], p)
        todo = list(firsts.values())
    if args.limit:
        todo = todo[:args.limit]
    print(f"{len(done)} already done; {len(todo)} to do, estimate "
          f"${cost_usd(sum(p['chars'] for p in todo))}")

    AUDIO.mkdir(parents=True, exist_ok=True)
    new_file = not DONE.exists()
    ledger = Ledger()
    paid = Decimal(0)
    with open(DONE, "a", newline="", encoding="utf-8") as out:
        w = csv.DictWriter(out, fieldnames=["key", "sentence_id", "speaker", "seconds",
                                            "chars", "request_id"], lineterminator="\n")
        if new_file:
            w.writeheader()
        for b in range(0, len(todo), BATCH):
            batch = todo[b:b + BATCH]
            est_b = cost_usd(sum(p["chars"] for p in batch))
            spent_chars = 0
            with ledger.charge(TASK, est_b, model=MODEL, track="A",
                               purpose=f"voice adapt TTS, {len(batch)} requests "
                                       f"({batch[0]['key']}..)") as charge:
                try:
                    for p in batch:
                        body = {"text": p["spoken"], "language_code": p["tts_lang"],
                                "model": MODEL, "speaker": p["speaker"], "pace": p["pace"],
                                "temperature": p["temperature"], "speech_sample_rate": 16000,
                                "output_audio_codec": "wav", "enable_preprocessing": False}
                        resp = call(body)
                        spent_chars += p["chars"]
                        audio = load_audio_bytes(base64.b64decode(resp["audios"][0]))
                        if len(audio) == 0 or not np.isfinite(audio).all():
                            raise RuntimeError(f"{p['key']}: empty or bad audio")
                        write_wav16(AUDIO / f"{p['key']}.wav", audio)
                        w.writerow({"key": p["key"], "sentence_id": p["sentence_id"],
                                    "speaker": p["speaker"],
                                    "seconds": round(len(audio) / 16000, 3),
                                    "chars": p["chars"],
                                    "request_id": resp.get("request_id") or ""})
                        out.flush()
                except BaseException:
                    # Settle what was sent (a failed request may still be billed:
                    # count its characters too), then stop.
                    charge.settle(cost_usd(spent_chars + p["chars"]),
                                  note=f"partial batch; Rs {INR_PER_1000_CHARS}/1000 chars "
                                       f"at Rs {INR_PER_USD}/USD")
                    raise
                cost = cost_usd(spent_chars)
                charge.settle(cost, note=f"{spent_chars} chars x Rs {INR_PER_1000_CHARS}/1000 "
                                         f"at Rs {INR_PER_USD}/USD")
            paid += cost
            print(f"{b + len(batch)}/{len(todo)} done, paid this run ${paid}", flush=True)
    print(f"paid this run: ${paid}")


if __name__ == "__main__":
    main()
