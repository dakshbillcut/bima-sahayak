"""Transcribe the A1 voice clips with Sarvam speech-to-text (paid; through the ledger).

API facts, read from docs.sarvam.ai on 26 Nov 2026
(https://docs.sarvam.ai/api-reference-docs/speech-to-text/transcribe):

  POST https://api.sarvam.ai/speech-to-text, multipart/form-data
  header  api-subscription-key
  fields  file (required), model (saaras:v4 default; saaras:v3 legacy),
          mode (transcribe default), language_code (en-IN, hi-IN, unknown, ...)
  formats include MP4/M4A and AAC; REST is meant for clips under 30 s
  response  {"request_id", "transcript", "language_code", ...}

Price (sarvam.ai/api-pricing, 26 Nov 2026): Rs 0.49 per minute pay-as-you-go,
billed per second, INR only. The ledger is in USD, so the cost is converted at
Rs 80 per USD. That is below the market rate, so it overstates the USD cost,
which is the safe side for a cap. The response carries no cost, so each call
settles at its computed cost.

Responses are cached in data/voice/sarvam_cache/ by (model, mode, language,
audio sha256). A rerun reads the cache and never pays twice.

Usage (key in .env as SARVAM_API_KEY):
    python scripts/voice_sarvam_transcribe.py [--limit N]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import urllib.error
import urllib.request
import uuid
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.settings import SETTINGS  # noqa: E402  (reads .env)
from bima.llm.budget import shared_ledger  # noqa: E402

URL = "https://api.sarvam.ai/speech-to-text"
MODEL = "saaras:v4"
MODE = "transcribe"
INR_PER_MIN = Decimal("0.49")
INR_PER_USD = Decimal("80")
TIMEOUT = 30

CLIPS = ROOT / "data" / "voice" / "daksh"
CACHE = ROOT / "data" / "voice" / "sarvam_cache"
OUT = ROOT / "data" / "voice" / "sarvam_saaras_v4.csv"
MANIFEST = ROOT / "data" / "manifests" / "voice_clips_daksh.csv"


def cost_usd(seconds: float) -> Decimal:
    billed = Decimal(math.ceil(seconds))                 # billed per second
    return (billed / 60 * INR_PER_MIN / INR_PER_USD).quantize(Decimal("0.000001"))


def multipart(fields: dict[str, str], audio: bytes, filename: str) -> tuple[bytes, str]:
    boundary = f"----bima{uuid.uuid4().hex}"
    parts = [f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
             for k, v in fields.items()]
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
                 f"filename=\"{filename}\"\r\nContent-Type: audio/mp4\r\n\r\n".encode())
    parts += [audio, f"\r\n--{boundary}--\r\n".encode()]
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def call(audio: bytes, filename: str, language: str) -> dict:
    body, ctype = multipart({"model": MODEL, "mode": MODE, "language_code": language},
                            audio, filename)
    req = urllib.request.Request(URL, data=body, method="POST", headers={
        "Content-Type": ctype, "api-subscription-key": SETTINGS.sarvam_key})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        # The body is Sarvam's error object; it does not echo the key.
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="pilot: first N clips")
    args = ap.parse_args()
    if not SETTINGS.sarvam_key:
        sys.exit("SARVAM_API_KEY is not set (.env)")

    with open(MANIFEST, encoding="utf-8") as fh:
        clips = list(csv.DictReader(fh))
    if args.limit:
        clips = clips[:args.limit]

    total = sum(cost_usd(float(c["seconds"])) for c in clips)
    print(f"{len(clips)} clips, {sum(float(c['seconds']) for c in clips):.1f} s, "
          f"projected ${total} (Rs {total * INR_PER_USD:.2f})")

    CACHE.mkdir(parents=True, exist_ok=True)
    # The shared ledger or nothing: in a clone without BIMA_SPEND_LEDGER,
    # the default ledger wrote this run's 30 calls to the clone's own file (25 Nov).
    ledger = shared_ledger()
    rows, paid = [], Decimal(0)
    for c in clips:
        audio = (CLIPS / c["file"]).read_bytes()
        sha = hashlib.sha256(audio).hexdigest()
        assert sha == c["sha256"], f"{c['file']} does not match the manifest"
        key = hashlib.sha256(f"{MODEL}|{MODE}|{c['language']}|{sha}".encode()).hexdigest()[:16]
        cached = CACHE / f"{Path(c['file']).stem}_{key}.json"
        if cached.exists():
            resp = json.loads(cached.read_text(encoding="utf-8"))
        else:
            est = cost_usd(float(c["seconds"]))
            with ledger.charge("A1_advisor", est, model=MODEL, track="A",
                               purpose=f"A1 voice eval STT {c['file']}") as charge:
                resp = call(audio, c["file"], c["language"])
                charge.settle(est, note=f"Rs {INR_PER_MIN}/min x {math.ceil(float(c['seconds']))} s "
                                        f"at Rs {INR_PER_USD}/USD; request_id {resp.get('request_id')}")
            paid += est
            cached.write_text(json.dumps(resp, ensure_ascii=False, indent=1), encoding="utf-8")
        rows.append({"file": c["file"], "language": c["language"], "model": MODEL,
                     "mode": MODE, "detected_language": resp.get("language_code") or "",
                     "transcript": (resp.get("transcript") or "").strip(),
                     "request_id": resp.get("request_id") or ""})
        print(f"{c['file']}\t{rows[-1]['transcript']}")

    if not args.limit:
        with open(OUT, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"-> {OUT.relative_to(ROOT)}")
    print(f"paid this run: ${paid}")


if __name__ == "__main__":
    main()
