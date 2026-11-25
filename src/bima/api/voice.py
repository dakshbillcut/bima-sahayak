"""Voice through Sarvam: speech to text for questions, text to speech for replies.

The browser records audio and posts it here; the key never reaches the browser.
With no key, no network, or a failure of any kind, both directions return
`available=False` with a reason, and the UI keeps its text box and shows the
reason. Voice is a convenience on top of a text pipeline, never a dependency.
No voice model runs on the laptop (build plan decision D2).

**Sarvam API facts, read from docs.sarvam.ai on 26 November 2026.**

Speech to text (https://docs.sarvam.ai/api-reference-docs/speech-to-text/transcribe):

  - `POST https://api.sarvam.ai/speech-to-text`, multipart/form-data,
    header `api-subscription-key`.
  - Fields: `file` (required); `model`, where `saaras:v4` is "default,
    recommended, latest" and `saaras:v3` is legacy (`saarika:v2`, which this
    file sent until now, is no longer listed); `mode`, default `transcribe`;
    `language_code`, BCP-47, including `en-IN`, `hi-IN` and `unknown`
    (auto-detect).
  - Formats include WAV, MP3, AAC, OGG, OPUS, FLAC, MP4/M4A and WebM. The
    REST call is for audio "under 30 seconds"; longer audio goes to the
    batch API.
  - Response: `request_id`, `transcript`, `language_code`.
  - Price: Rs 0.49 per minute of audio (pay as you go), billed per second.

Text to speech (https://docs.sarvam.ai/api-reference-docs/text-to-speech/convert,
https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul):

  - `POST https://api.sarvam.ai/text-to-speech`, JSON, same header.
  - Body: `text` (required, up to 2,500 characters per request; code-mixed
    English and Indic text is supported), `language_code` (required; 11 codes
    including `en-IN` and `hi-IN`), `model` (`bulbul:v3`, the API default, or
    `bulbul:v4-flash`, "the latest model, recommended for new
    integrations"), `speaker` (optional; must match the model; v4-flash's
    default is `shubh_enhi_ads`, an English-Hindi voice, so none is sent).
  - Response: `request_id`, `audios` (base64 strings, WAV by default).
  - Price per 1,000 characters (pay as you go): Rs 2.00 for v4-flash,
    Rs 3.00 for v3. v4-flash is used.

The voice evaluation (`reports/A1_voice.md`) ran on 30 recorded clips with
`saaras:v4`, `mode=transcribe` and the clip's language.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass

from .settings import EXTERNAL_TIMEOUT_SECONDS, SETTINGS

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"

SARVAM_MODEL = "saaras:v4"
SARVAM_MODE = "transcribe"
SARVAM_TTS_MODEL = "bulbul:v4-flash"

#: Languages offered for speech to text. `unknown` asks Sarvam to detect.
LANGUAGES = {
    "unknown": "Detect automatically",
    "en-IN": "English (India)",
    "hi-IN": "Hindi",
    "bn-IN": "Bengali",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
    "mr-IN": "Marathi",
    "gu-IN": "Gujarati",
    "kn-IN": "Kannada",
    "ml-IN": "Malayalam",
    "pa-IN": "Punjabi",
}

#: Text to speech takes these 11 codes (docs, 26 Nov 2026). The answer's
#: two-letter language maps onto them.
TTS_LANGUAGES = {"bn-IN", "en-IN", "gu-IN", "hi-IN", "kn-IN", "ml-IN", "mr-IN",
                 "od-IN", "pa-IN", "ta-IN", "te-IN"}
SHORT_TO_BCP47 = {"en": "en-IN", "hi": "hi-IN"}

MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_TTS_CHARS = 2500

#: What the browser's MediaRecorder may send, and the file name Sarvam sees.
AUDIO_TYPES = {
    "audio/webm": "clip.webm",
    "audio/ogg": "clip.ogg",
    "audio/mp4": "clip.m4a",
    "audio/x-m4a": "clip.m4a",
    "audio/aac": "clip.aac",
    "audio/mpeg": "clip.mp3",
    "audio/wav": "clip.wav",
    "audio/x-wav": "clip.wav",
}


@dataclass(frozen=True)
class Transcript:
    available: bool
    text: str = ""
    language: str = ""
    reason: str = ""

    def as_dict(self) -> dict:
        return {"available": self.available, "text": self.text,
                "language": self.language, "reason": self.reason}


@dataclass(frozen=True)
class Speech:
    available: bool
    audio_base64: str = ""
    mime: str = ""
    language: str = ""
    #: Characters sent (what Sarvam bills); fewer than the text if it was cut.
    chars: int = 0
    truncated: bool = False
    reason: str = ""

    def as_dict(self) -> dict:
        return {"available": self.available, "audio_base64": self.audio_base64,
                "mime": self.mime, "language": self.language, "chars": self.chars,
                "truncated": self.truncated, "reason": self.reason}


def _unavailable_reason(what: str) -> str | None:
    if SETTINGS.voice_available:
        return None
    if SETTINGS.mode != "online":
        return (f"offline mode: {what}. Set BIMA_MODE=online and "
                f"SARVAM_API_KEY to turn voice on.")
    return f"no SARVAM_API_KEY is set: {what}."


def _send(req: urllib.request.Request, label: str) -> tuple[dict | None, str]:
    """POST and parse JSON. Returns (body, "") or (None, reason). Never raises."""
    try:
        with urllib.request.urlopen(                             # noqa: S310
                req, timeout=EXTERNAL_TIMEOUT_SECONDS) as r:
            return json.loads(r.read()), ""
    except urllib.error.HTTPError as exc:
        # Never echo the body verbatim: an error payload can contain the key.
        return None, (f"Sarvam {label} returned HTTP {exc.code}. Check the key "
                      f"and the model id at the top of src/bima/api/voice.py.")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None, (f"could not reach Sarvam within "
                      f"{EXTERNAL_TIMEOUT_SECONDS:.0f} seconds")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, f"Sarvam {label} returned something that is not JSON"


# -------------------------------------------------------- speech to text --

def _multipart(fields: dict[str, str], audio: bytes, filename: str,
               mime: str) -> tuple[bytes, str]:
    """Build a multipart body without pulling in `requests`.

    The demo's dependency list is one package, and keeping it that way is worth
    thirty lines here.
    """
    boundary = f"----bima{uuid.uuid4().hex}"
    parts: list[bytes] = []
    for key, value in fields.items():
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{key}"\r\n\r\n'
            f"{value}\r\n".encode())
    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {mime}\r\n\r\n".encode())
    parts.append(audio)
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def transcribe(audio: bytes, language: str = "en-IN",
               mime: str = "audio/webm") -> Transcript:
    """Audio in, text out. Never raises; every failure is a reason."""
    why = _unavailable_reason("type your question instead")
    if why:
        return Transcript(False, reason=why)
    if not audio:
        return Transcript(False, reason="no audio was received")
    if len(audio) > MAX_AUDIO_BYTES:
        return Transcript(
            False,
            reason=(f"the clip is {len(audio) / 1e6:.1f} MB, over the "
                    f"{MAX_AUDIO_BYTES / 1e6:.0f} MB limit. Record a shorter one."))
    if language not in LANGUAGES:
        language = "unknown"
    mime = (mime or "").split(";")[0].strip().lower()
    if mime not in AUDIO_TYPES:
        mime = "audio/webm"

    body, content_type = _multipart(
        {"model": SARVAM_MODEL, "mode": SARVAM_MODE, "language_code": language},
        audio, AUDIO_TYPES[mime], mime)
    req = urllib.request.Request(
        SARVAM_STT_URL, data=body, method="POST",
        headers={"Content-Type": content_type,
                 "api-subscription-key": SETTINGS.sarvam_key})
    parsed, reason = _send(req, "speech-to-text")
    if parsed is None:
        return Transcript(False, reason=f"{reason}. Type your question instead.")

    text = (parsed.get("transcript") or parsed.get("text") or "").strip()
    if not text:
        return Transcript(
            False, reason="nothing was transcribed; try recording again")
    return Transcript(True, text=text,
                      language=parsed.get("language_code") or language)


# -------------------------------------------------------- text to speech --

def _cut(text: str, limit: int = MAX_TTS_CHARS) -> tuple[str, bool]:
    """At most `limit` characters, ending at a sentence end where one exists."""
    if len(text) <= limit:
        return text, False
    head = text[:limit]
    ends = [m.end() for m in re.finditer(r"[.!?।](\s|$)", head)]
    return (head[:ends[-1]] if ends else head).rstrip(), True


def speak(text: str, language: str = "en-IN") -> Speech:
    """Text in, WAV out (base64). Never raises; every failure is a reason."""
    why = _unavailable_reason("the answer is shown as text")
    if why:
        return Speech(False, reason=why)
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return Speech(False, reason="there is no text to read aloud")
    language = SHORT_TO_BCP47.get(language, language)
    if language not in TTS_LANGUAGES:
        language = "en-IN"
    said, truncated = _cut(text)

    req = urllib.request.Request(
        SARVAM_TTS_URL, method="POST",
        data=json.dumps({"text": said, "language_code": language,
                         "model": SARVAM_TTS_MODEL}, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "api-subscription-key": SETTINGS.sarvam_key})
    parsed, reason = _send(req, "text-to-speech")
    if parsed is None:
        return Speech(False, reason=f"{reason}. The answer is shown as text.")
    audios = parsed.get("audios") or []
    if not audios or not audios[0]:
        return Speech(False, reason="Sarvam returned no audio")
    # One text, one audio. (Two base64 WAVs joined would not be a WAV.)
    return Speech(True, audio_base64=audios[0], mime="audio/wav",
                  language=language, chars=len(said), truncated=truncated)
