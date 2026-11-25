"""Voice (A1 step 4): Sarvam speech to text and text to speech, against a fake Sarvam.

No test here touches the network. `urlopen` is replaced, so the request the
server would send is inspected, and every failure path is driven on purpose.
Settings are forced online with a dummy key; the real `.env` is not read.
"""
from __future__ import annotations

import base64
import dataclasses
import io
import json
import urllib.error

import pytest

from bima.api import voice
from bima.api.router import dispatch

KEY = "sk_test_DUMMY_KEY_never_shown_0123"


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def online(monkeypatch):
    s = dataclasses.replace(voice.SETTINGS, mode="online", sarvam_key=KEY)
    monkeypatch.setattr(voice, "SETTINGS", s)
    return s


@pytest.fixture
def sarvam(monkeypatch, online):
    """A fake Sarvam. Set `.reply` (dict) or `.error` (exception) before calling."""
    class Fake:
        reply: dict = {}
        error: Exception | None = None
        requests: list = []

    def urlopen(req, timeout=None):
        Fake.requests.append((req, timeout))
        if Fake.error:
            raise Fake.error
        return FakeResponse(json.dumps(Fake.reply).encode())

    Fake.requests = []
    monkeypatch.setattr(voice.urllib.request, "urlopen", urlopen)
    return Fake


def _fields(req) -> dict[str, str]:
    """Form fields of a multipart body (the file part excluded)."""
    out = {}
    for part in req.data.split(b"--")[1:]:
        if b'name="' not in part or b'name="file"' in part:
            continue
        head, _, value = part.partition(b"\r\n\r\n")
        name = head.split(b'name="')[1].split(b'"')[0].decode()
        out[name] = value.rstrip(b"\r\n").decode()
    return out


# ------------------------------------------------------------ speech to text

def test_transcribe_sends_the_verified_request(sarvam):
    sarvam.reply = {"request_id": "r1", "transcript": "What is the room rent limit?",
                    "language_code": "en-IN"}
    t = voice.transcribe(b"RIFFfakeaudio", "en-IN", "audio/webm;codecs=opus")
    assert t.available and t.text == "What is the room rent limit?"
    assert t.language == "en-IN"

    (req, timeout), = sarvam.requests
    assert req.full_url == "https://api.sarvam.ai/speech-to-text"
    assert req.get_method() == "POST"
    assert req.get_header("Api-subscription-key") == KEY
    assert timeout == voice.EXTERNAL_TIMEOUT_SECONDS
    assert _fields(req) == {"model": "saaras:v4", "mode": "transcribe",
                            "language_code": "en-IN"}
    assert b'filename="clip.webm"' in req.data
    assert b"Content-Type: audio/webm\r\n" in req.data
    assert b"RIFFfakeaudio" in req.data


def test_retired_model_is_not_sent():
    assert voice.SARVAM_MODEL == "saaras:v4"
    assert "saarika" not in voice.SARVAM_MODEL


@pytest.mark.parametrize("mime,filename", [("audio/mp4", "clip.m4a"),
                                           ("audio/ogg;codecs=opus", "clip.ogg"),
                                           ("video/x-nonsense", "clip.webm")])
def test_the_browsers_audio_format_is_passed_on(sarvam, mime, filename):
    sarvam.reply = {"transcript": "x"}
    voice.transcribe(b"a", "hi-IN", mime)
    req, _ = sarvam.requests[0]
    assert f'filename="{filename}"'.encode() in req.data


def test_unknown_language_asks_sarvam_to_detect(sarvam):
    sarvam.reply = {"transcript": "क्या मोतियाबिंद का ऑपरेशन कवर होता है?", "language_code": "hi-IN"}
    t = voice.transcribe(b"a", "xx-YY")
    assert _fields(sarvam.requests[0][0])["language_code"] == "unknown"
    assert t.language == "hi-IN"


def test_empty_transcript_is_a_reason_not_a_blank_question(sarvam):
    sarvam.reply = {"transcript": "   "}
    t = voice.transcribe(b"a")
    assert not t.available and "try recording again" in t.reason


@pytest.mark.parametrize("error,words", [
    (urllib.error.HTTPError("u", 403, "Forbidden", {}, io.BytesIO(KEY.encode())), "HTTP 403"),
    (urllib.error.URLError("down"), "could not reach Sarvam"),
    (TimeoutError(), "could not reach Sarvam"),
])
def test_failures_fall_back_to_typing_and_never_show_the_key(sarvam, error, words):
    sarvam.error = error
    t = voice.transcribe(b"a")
    assert not t.available
    assert words in t.reason and "type your question" in t.reason.lower()
    assert KEY not in t.reason


def test_not_json_is_a_reason(monkeypatch, online):
    monkeypatch.setattr(voice.urllib.request, "urlopen",
                        lambda req, timeout=None: FakeResponse(b"<html>"))
    t = voice.transcribe(b"a")
    assert not t.available and "not JSON" in t.reason


def test_oversized_clip_is_refused_before_any_call(sarvam):
    t = voice.transcribe(b"\0" * (voice.MAX_AUDIO_BYTES + 1))
    assert not t.available and "MB" in t.reason
    assert sarvam.requests == []


def test_route_passes_mime_and_language(sarvam):
    sarvam.reply = {"transcript": "hello", "language_code": "en-IN"}
    status, body = dispatch("POST", "/api/voice", {
        "audio_base64": base64.b64encode(b"abc").decode(),
        "language": "en-IN", "mime": "audio/mp4"})
    assert status == 200 and body["available"] and body["text"] == "hello"
    assert b'filename="clip.m4a"' in sarvam.requests[0][0].data


# ------------------------------------------------------------ text to speech

def test_speak_sends_the_verified_request(sarvam):
    wav = base64.b64encode(b"RIFF....WAVEfmt ").decode()
    sarvam.reply = {"request_id": "r2", "audios": [wav]}
    s = voice.speak("The room rent limit is 1% of the sum insured per day.", "en")
    assert s.available and s.audio_base64 == wav and s.mime == "audio/wav"
    assert s.language == "en-IN" and not s.truncated

    (req, timeout), = sarvam.requests
    assert req.full_url == "https://api.sarvam.ai/text-to-speech"
    assert req.get_header("Api-subscription-key") == KEY
    assert req.get_header("Content-type") == "application/json"
    assert timeout == voice.EXTERNAL_TIMEOUT_SECONDS
    body = json.loads(req.data)
    assert body == {"text": "The room rent limit is 1% of the sum insured per day.",
                    "language_code": "en-IN", "model": "bulbul:v4-flash"}


def test_speak_hindi_maps_to_hi_IN(sarvam):
    sarvam.reply = {"audios": ["UklGRg=="]}
    voice.speak("कमरे का किराया बीमा राशि का 1% प्रति दिन है।", "hi")
    assert json.loads(sarvam.requests[0][0].data)["language_code"] == "hi-IN"


def test_long_text_is_cut_at_a_sentence_end_within_the_limit(sarvam):
    sarvam.reply = {"audios": ["UklGRg=="]}
    text = "This sentence is forty characters long. " * 100      # 4,000 chars
    s = voice.speak(text, "en")
    sent = json.loads(sarvam.requests[0][0].data)["text"]
    assert len(sent) <= voice.MAX_TTS_CHARS and sent.endswith(".")
    assert s.truncated and s.chars == len(sent)


@pytest.mark.parametrize("reply,words", [({"audios": []}, "no audio"), ({}, "no audio")])
def test_speak_without_audio_is_a_reason(sarvam, reply, words):
    sarvam.reply = reply
    s = voice.speak("hello", "en")
    assert not s.available and words in s.reason


def test_speak_failure_keeps_the_text_answer_and_hides_the_key(sarvam):
    sarvam.error = urllib.error.HTTPError("u", 400, "Bad", {}, io.BytesIO(KEY.encode()))
    s = voice.speak("hello", "en")
    assert not s.available and "shown as text" in s.reason and KEY not in s.reason


def test_speak_offline_explains_itself(monkeypatch):
    monkeypatch.setattr(voice, "SETTINGS",
                        dataclasses.replace(voice.SETTINGS, mode="offline", sarvam_key=""))
    s = voice.speak("hello", "en")
    assert not s.available and "offline" in s.reason


def test_speak_route_needs_text():
    status, body = dispatch("POST", "/api/voice/speak", {"text": "  "})
    assert status == 400 and "text" in body["error"]


def test_speak_route_returns_audio(sarvam):
    sarvam.reply = {"audios": ["UklGRg=="]}
    status, body = dispatch("POST", "/api/voice/speak", {"text": "hello", "language": "en"})
    assert status == 200 and body["available"] and body["audio_base64"] == "UklGRg=="
