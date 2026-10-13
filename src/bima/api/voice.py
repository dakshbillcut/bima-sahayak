"""Speech to text through Sarvam, with an honest offline fallback.

The browser records audio and posts it here; the key never reaches the browser.
With no key, no network, or a failure of any kind, this returns
`available=False` with a reason and the UI shows a text box instead. Voice is a
convenience on top of a text pipeline, never a dependency of it.

**The API shape and model name below were not verified against Sarvam's live
documentation**, because this machine's network blocks the asset CDN their docs
are served from. They are taken from the request shape their SDK uses. Before
the demo, open <https://docs.sarvam.ai/> and confirm:

  - the endpoint path and the multipart field names
  - the current speech-to-text model id
  - the audio formats and the maximum clip length

and record what you find, with the date, in `docs/INVENTORY.md`. Rule 6 of the
build plan says legal and API facts come from the primary source, not memory,
and this file is the one place in the demo that is currently short of that.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass

from .settings import EXTERNAL_TIMEOUT_SECONDS, SETTINGS

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"

#: Unverified; see the module docstring.
SARVAM_MODEL = "saarika:v2"

#: Indian languages worth offering in the demo. Sarvam's own list is longer.
LANGUAGES = {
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

MAX_AUDIO_BYTES = 10 * 1024 * 1024


@dataclass(frozen=True)
class Transcript:
    available: bool
    text: str = ""
    language: str = ""
    reason: str = ""

    def as_dict(self) -> dict:
        return {"available": self.available, "text": self.text,
                "language": self.language, "reason": self.reason}


def _multipart(fields: dict[str, str], audio: bytes,
               filename: str = "clip.webm") -> tuple[bytes, str]:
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
        f"Content-Type: audio/webm\r\n\r\n".encode())
    parts.append(audio)
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def transcribe(audio: bytes, language: str = "en-IN") -> Transcript:
    """Audio in, text out. Never raises; every failure is a reason."""
    if not SETTINGS.voice_available:
        if SETTINGS.mode != "online":
            return Transcript(
                False, reason=("offline mode: type your question instead. "
                               "Set BIMA_MODE=online and SARVAM_API_KEY to "
                               "enable the microphone."))
        return Transcript(
            False, reason=("no SARVAM_API_KEY is set, so speech cannot be "
                           "transcribed. Type your question instead."))
    if not audio:
        return Transcript(False, reason="no audio was received")
    if len(audio) > MAX_AUDIO_BYTES:
        return Transcript(
            False,
            reason=(f"the clip is {len(audio) / 1e6:.1f} MB, over the "
                    f"{MAX_AUDIO_BYTES / 1e6:.0f} MB limit. Record a shorter one."))
    if language not in LANGUAGES:
        language = "en-IN"

    body, content_type = _multipart(
        {"model": SARVAM_MODEL, "language_code": language}, audio)
    req = urllib.request.Request(
        SARVAM_STT_URL, data=body, method="POST",
        headers={"Content-Type": content_type,
                 "api-subscription-key": SETTINGS.sarvam_key})
    try:
        with urllib.request.urlopen(                             # noqa: S310
                req, timeout=EXTERNAL_TIMEOUT_SECONDS) as r:
            parsed = json.loads(r.read())
    except urllib.error.HTTPError as exc:
        # Never echo the body verbatim: an error payload can contain the key.
        return Transcript(
            False, reason=(f"Sarvam returned HTTP {exc.code}. Check the key and "
                           f"the model id in docs/INVENTORY.md, or type your "
                           f"question instead."))
    except (urllib.error.URLError, TimeoutError, OSError):
        return Transcript(
            False, reason=(f"could not reach Sarvam within "
                           f"{EXTERNAL_TIMEOUT_SECONDS:.0f} seconds. Type your "
                           f"question instead."))
    except json.JSONDecodeError:
        return Transcript(False, reason="Sarvam returned something that is not JSON")

    text = (parsed.get("transcript") or parsed.get("text") or "").strip()
    if not text:
        return Transcript(
            False, reason="nothing was transcribed; try recording again")
    return Transcript(True, text=text,
                      language=parsed.get("language_code") or language)
