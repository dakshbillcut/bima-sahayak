"""A1 advisor: POST /api/advisor/fit and POST /api/assistant/turn.

``fit``: ``{"profile": {...}, "today"?: "YYYY-MM-DD"}``. The fit report of
``bima.advisor.report.fit_report`` plus ``profile_table`` (every slot with its
source, for the editable profile on screen). With members or the sum insured
missing, ``ready`` is false and ``missing`` names them.

``turn``: ``{"message", "profile"?, "asking"?, "lang"?: "en"|"hi"|"auto",
"policy"?: {"doc_id" | "uin"}, "use_model"?: bool, "model"?: str,
"history"?: [{"role", "text"}], "today"?: "YYYY-MM-DD"}``. One conversation
turn (``bima.assistant.conversation``). The reply is always fact-locked;
``reply.source`` is ``template`` offline and when a model reply fails the
lock twice, else ``model``. ``use_model`` is honoured only when a model is
reachable (online, with a key) or the request is in the model cache.

Both are decision support: no ranking by judgement, no commission, and the
not-a-licensed-adviser notice in every response.
"""
from __future__ import annotations

from datetime import date

from ..advisor.report import fit_report
from ..assistant import conversation
from ..assistant.model import MODELS
from ..household.profile import ProfileError, from_payload
from .adjudication import BadRequest
from .mypolicy import _spec


def model_task() -> str:
    """The cap the screen's model path charges: ``A1_advisor``, or ``demo_site``
    on the live site (``budget.product_task``)."""
    from ..assistant.model import TASK
    from ..llm.budget import product_task
    return product_task(TASK)


def _today(payload: dict) -> date | None:
    raw = payload.get("today")
    if raw in (None, ""):
        return None
    try:
        return date.fromisoformat(str(raw))
    except ValueError as exc:
        raise BadRequest("today: a date as YYYY-MM-DD") from exc


def fit(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")
    try:
        profile = from_payload(payload.get("profile"))
    except ProfileError as exc:
        raise BadRequest(str(exc)) from exc
    report = fit_report(profile, today=_today(payload))
    return {**report, "profile": profile.as_dict(), "profile_table": profile.table()}


def turn(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")
    body = dict(payload)
    if body.get("policy"):
        body["_spec"] = _spec(body["policy"])
    lang = body.get("lang")
    if lang not in (None, "", "auto", "en", "hi"):
        raise BadRequest("lang: 'en', 'hi' or 'auto'")
    body["lang"] = lang if lang in ("en", "hi") else None
    client = None
    if body.get("use_model"):
        model = body.get("model") or MODELS[0]
        if model not in MODELS:
            raise BadRequest(f"model: one of {list(MODELS)}")
        from ..assistant import model as model_mod
        # The screen's path: a short timeout, and a failure (no credit, no
        # network) is remembered for a while so later turns do not wait on it.
        client = model_mod.ModelClient(model, remember_failures=True,
                                       timeout=model_mod.INTERACTIVE_TIMEOUT,
                                       task=model_task())
    try:
        out = conversation.turn(body, today=_today(body), client=client)
    except ProfileError as exc:
        raise BadRequest(str(exc)) from exc
    except ValueError as exc:
        raise BadRequest(str(exc)) from exc
    if body.get("_spec") is not None:
        s = body["_spec"]
        out["policy"] = {"doc_id": s.doc_id, "insurer": s.insurer,
                         "product_name": s.product_name, "uin": s.uin}
    else:
        out["policy"] = None
    return out
