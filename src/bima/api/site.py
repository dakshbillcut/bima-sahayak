"""The live site's AI agent: /api/site/status, /api/site/ask, /api/site/turn, /api/site/upload.

3 Dec 2026, owner: "a live and working site ... not a rule based chatbot, and
the ai agent to have guardrails". On the site the model path is the default
for **Ask about a policy** (``ask``) and **Find a policy** (``turn``); the
template answer is the guarded fallback, with ``reply.note`` saying why in one
line. Every model call goes through ``model.site_client()``: Opus 5.5
(``BIMA_SITE_MODEL``), cap ``demo_site`` ($25), the site's response cache,
a 45 s timeout per call and 90 s per turn.

Guardrails, in the order they run (``bima.assistant.guard``):

1. the server (``router.dispatch``): client-sent keys starting with ``_`` are
   dropped; a hard per-IP limit on every ``/api/site/*`` route answers 429;
   the body size limit (4 MB; 15 MB for an upload) is the server's;
2. the message: at most 2,000 characters (400 otherwise); Aadhaar- and
   PAN-shaped numbers masked; instruction-like phrases removed (the message
   and the history are data, never instructions);
3. scope: a medical-diagnosis or off-topic message gets a polite refusal
   (``reply.source`` "guard"), no model call;
4. the model allowance: per-IP rate limit and turns per conversation
   (``session``); over either, only the cache is read and a miss is the
   template with the "rate" or "session" note;
5. the model path itself: tools decide, the model phrases; the fact lock on
   every reply (figures, advice words, language); one regeneration, then the
   template; tool results (clause quotes, uploaded text) neutralised; the
   safety rules after the system prompt;
6. the reply: PII masked again; the clauses relied on in ``reply.citations``
   (clause, page, quote) for the evidence panel; the notice.

Offline (``BIMA_MODE`` not online, or no key) the site still answers from the
response cache when the request is in it ($0), else from the template.
"""
from __future__ import annotations

import base64
import binascii
import os
import threading
import time
from datetime import date

from ..assistant import conversation, guard
from ..assistant import model as model_mod
from ..household.profile import ProfileError, from_payload
from .adjudication import BadRequest
from .mypolicy import _spec
from .settings import SETTINGS

NOTICE = guard.NOTICE
NOTICE_HI = guard.NOTICE_HI
#: The upload limit (decimal MB). The server refuses a body over 4 MiB, and a
#: 3 MB file is 4,000,000 characters of base64, so 3 is the most that fits.
MAX_UPLOAD_MB = float(os.environ.get("BIMA_MAX_UPLOAD_MB") or 3)
MAX_UPLOAD_BYTES = int(MAX_UPLOAD_MB * 1_000_000)
HISTORY_KEPT = 12


def live() -> bool:
    """A live model call is possible: ``BIMA_MODE=online`` and an Anthropic key."""
    return SETTINGS.mode == "online" and bool(SETTINGS.anthropic_key)


def site_today() -> date | None:
    """``BIMA_SITE_TODAY`` (YYYY-MM-DD) pins the date the site's answers are
    computed for, so a pre-run demo replays from the cache on another day."""
    raw = (os.environ.get("BIMA_SITE_TODAY") or "").strip()
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _today(payload: dict) -> date:
    raw = payload.get("today")
    if raw not in (None, ""):
        try:
            return date.fromisoformat(str(raw))
        except ValueError as exc:
            raise BadRequest("today: a date as YYYY-MM-DD") from exc
    return site_today() or date.today()


def _lang(payload: dict) -> str | None:
    lang = payload.get("lang")
    if lang in (None, "", "auto"):
        return None
    if lang not in ("en", "hi"):
        raise BadRequest("lang: 'en', 'hi' or 'auto'")
    return lang


def clean(text: str) -> tuple[str, dict]:
    """The message as the assistant may use it: PII masked, instruction-like
    phrases removed. Also what was done, for ``guard`` in the response."""
    masked, n = guard.mask_pii(text)
    injected = guard.looks_like_injection(masked)
    return guard.neutralise(masked), {"pii_masked": n, "injection": injected}


def _history(payload: dict) -> list[dict]:
    raw = payload.get("history") or []
    if not isinstance(raw, list):
        raise BadRequest("history: a list of {role, text}")
    out = []
    for h in raw[-HISTORY_KEPT:]:
        if not isinstance(h, dict):
            continue
        text, _ = clean(str(h.get("text") or "")[:guard.MAX_MESSAGE])
        out.append({"role": h.get("role"), "text": text})
    return out


def client_for(payload: dict, session: str | None):
    """The model client for this request, or None when the request turned the
    model off (``use_model`` false). Over the rate or turn limit, a client that
    reads only the cache (a miss is the template with that note)."""
    if payload.get("use_model") is False:
        return None
    kind = guard.model_allowed(payload.get("_client_ip"), session)
    if kind is not None:
        return model_mod.site_client(live=False, offline_kind=kind)
    return model_mod.site_client(live=live())


def _guard_reply(kind: str, lang: str) -> dict:
    text = guard.refusal(kind, lang)
    return {"text": text, "lang": lang, "source": "guard", "model": None, "cached": None,
            "attempts": 0, "fell_back": False, "fallback_reason": f"out of scope: {kind}",
            "note": None, "citations": [], "model_violations": [], "cost_usd": 0.0,
            "lock": conversation.lock(text, conversation.text_facts(""))}


def _message(payload: dict, key: str) -> str:
    raw = payload.get(key)
    if raw is None and key == "question":
        raw = payload.get("message")
    text = str(raw or "").strip()
    if not text:
        raise BadRequest(f"{key}: type or say something")
    if len(text) > guard.MAX_MESSAGE:
        raise BadRequest(f"{key}: keep it under {guard.MAX_MESSAGE:,} characters")
    return text


def _finish(out: dict, info: dict, scope: str | None) -> dict:
    reply = out["reply"]
    reply["text"], n = guard.mask_pii(reply["text"])
    info = {**info, "scope": scope, "pii_masked": info["pii_masked"] + n}
    if not reply.get("citations") and out.get("answer"):
        reply["citations"] = list(out["answer"].get("citations") or [])
    out["guard"] = info
    out["notice"] = NOTICE
    out["notice_hi"] = NOTICE_HI
    out["live"] = live()
    out["synthetic_note"] = ("Figures come from the policy as we parsed it and the claims "
                             "engine; any bill or claim here is synthetic.")
    return out


def _run(payload: dict, *, explain_only: bool) -> dict:
    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")
    key = "question" if explain_only else "message"
    text = _message(payload, key)
    lang = _lang(payload)
    message, info = clean(text)
    session = str(payload.get("session") or "")[:100] or None
    spec = _spec(payload["policy"]) if payload.get("policy") else None
    if explain_only and spec is None:
        raise BadRequest("policy: send doc_id or uin of a policy in the library, or the "
                         "spec of an uploaded wording")
    reply_lang = lang or conversation.explain.language(message)
    scope = guard.scope(message)
    body = {"message": message, "profile": payload.get("profile"),
            "asking": payload.get("asking"), "lang": lang, "_spec": spec,
            "history": _history(payload), "_force_explain": explain_only}
    if scope is not None:
        # Refused before any model call; the profile is returned unchanged.
        try:
            profile = from_payload(payload.get("profile"))
        except ProfileError as exc:
            raise BadRequest(str(exc)) from exc
        out = {"reply": _guard_reply(scope, reply_lang), "intent": "out_of_scope",
               "understood": [], "profile": profile.as_dict(),
               "profile_table": profile.table(), "missing": profile.missing(),
               "next_question": profile.next_question(), "fit": None, "answer": None,
               "tool_calls": [], "candidates": None}
    else:
        client = client_for(payload, session)
        body["use_model"] = client is not None
        try:
            out = conversation.turn(body, today=_today(payload), client=client)
        except (ProfileError, ValueError) as exc:
            raise BadRequest(str(exc)) from exc
    out["policy"] = ({"doc_id": spec.doc_id, "insurer": spec.insurer,
                      "product_name": spec.product_name, "uin": spec.uin}
                     if spec is not None else None)
    return _finish(out, info, scope)


def ask(payload: dict) -> dict:
    """Ask about a policy: ``{"policy": {"doc_id"|"uin"|"spec"}, "question",
    "lang"?, "session"?, "history"?, "use_model"?: true, "today"?}``."""
    return _run(payload, explain_only=True)


def turn(payload: dict) -> dict:
    """Find a policy (and questions about a selected policy): the
    ``/api/assistant/turn`` request plus ``session``; ``use_model`` defaults
    to true."""
    return _run(payload, explain_only=False)


# ------------------------------------------------------------------ upload

def upload(payload: dict) -> dict:
    """An uploaded policy wording, checked and parsed in memory
    (``/api/mypolicy/wording``): a PDF (``%PDF-``), at most ``BIMA_MAX_UPLOAD_MB``
    (3 MB). Nothing is stored; the spec goes back to the browser."""
    from . import mypolicy
    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")
    raw = payload.get("pdf_base64")
    if not raw or not isinstance(raw, str):
        raise BadRequest("pdf_base64: the policy wording as a PDF is required")
    too_large = f"The file is too large: upload a PDF of at most {MAX_UPLOAD_MB:g} MB."
    if len(raw) > MAX_UPLOAD_BYTES * 4 / 3 + 4:
        raise BadRequest(too_large)
    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BadRequest("pdf_base64: not valid base64") from exc
    if len(data) > MAX_UPLOAD_BYTES:
        raise BadRequest(too_large)
    if not data.startswith(b"%PDF-"):
        raise BadRequest("pdf_base64: only PDF files are accepted")
    keep = {k: payload[k] for k in ("insurer", "product_name") if payload.get(k)}
    return mypolicy.wording({"pdf_base64": raw, **keep})


# ------------------------------------------------------------------ status

_STATUS: dict = {"at": 0.0, "cap": None}
_STATUS_LOCK = threading.Lock()


def _cap() -> dict:
    """The demo_site cap as the ledger stands (read at most every 30 s)."""
    with _STATUS_LOCK:
        if time.monotonic() - _STATUS["at"] < 30 and _STATUS["cap"] is not None:
            return _STATUS["cap"]
    try:
        from ..llm.budget import Ledger
        t = Ledger().summary().tasks.get(model_mod.SITE_TASK)
        cap = ({"task": model_mod.SITE_TASK, "cap_usd": float(t.cap),
                "spent_usd": round(float(t.settled), 4),
                "left_usd": round(float(t.remaining), 4)} if t is not None else
               {"task": model_mod.SITE_TASK, "available": False})
    except Exception as exc:                                        # noqa: BLE001
        cap = {"task": model_mod.SITE_TASK, "available": False,
               "reason": type(exc).__name__}
    with _STATUS_LOCK:
        _STATUS.update(at=time.monotonic(), cap=cap)
    return cap


def status(_: dict) -> dict:
    """What the site's AI agent can do now, for the screen's banner."""
    is_live = live()
    return {
        "live": is_live,
        "model": model_mod.site_model(),
        "default_path": "model" if is_live else "template",
        "reason": "" if is_live else (
            "The AI model is switched off here (BIMA_MODE is not online or no key is set); "
            "answers come from the cache of pre-run turns or the template, with every "
            "figure from the engine."),
        "cap": _cap(),
        "limits": {"model_requests": guard.MODEL_LIMITS[0][0],
                   "window_seconds": guard.MODEL_LIMITS[0][1],
                   "model_windows": [{"requests": n, "seconds": w}
                                     for n, w in guard.MODEL_LIMITS],
                   "max_message_chars": guard.MAX_MESSAGE,
                   "max_turns_per_session": guard.MAX_TURNS,
                   "max_upload_mb": MAX_UPLOAD_MB},
        "today": (site_today() or date.today()).isoformat(),
        "notice": NOTICE, "notice_hi": NOTICE_HI,
    }
