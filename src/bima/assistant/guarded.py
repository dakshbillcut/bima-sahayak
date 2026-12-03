"""One guarded model call: phrase facts the tools produced, fact-locked, or the template.

For live-site features that need the model to *explain* figures already
computed by code (the flags explained, the whole-policy summary), not to pick
tools. The caller computes everything first, passes it as ``content`` (the
data the model may use), with ``facts`` (the allow-list the fact lock checks)
and ``template`` (a deterministic text saying the same, used when the model
cannot be used). Then:

1. one request (no tools) through ``client`` (normally ``model.site_client()``:
   Opus 5.5, cap ``demo_site``, the site cache, the safety rules appended to
   ``system``);
2. the reply is checked by ``conversation.lock``: every amount, date, period,
   percentage, section and UIN in it must be in ``facts``; no advice words
   ("best policy", "you should buy"); the language asked for;
3. a failure is sent back once with the violations listed; a second failure,
   or no model (offline and not cached, no credit, cap used up, timeout,
   refusal), returns ``template`` with ``note`` saying why in one line.

The return value has the same keys as a conversation turn's ``reply``
(``source`` "model" or "template", ``note``, ``lock``, ``cost_usd`` ...), so the
screen handles both alike.

    from bima.assistant import guarded, model
    reply = guarded.explain(model.site_client(), system=MY_SYSTEM,
                            content=json_of_the_item, facts=item_facts, lang="en",
                            template=item_template_text)
"""
from __future__ import annotations

from . import conversation as conv
from .lock import Facts
from .model import NOTES, ModelClient, ModelUnavailable, text_of

LOCK_NOTE = ("The AI model's reply did not pass the fact check, so this is the template "
             "answer; every figure is the same.")


def _template(template: str, lang: str, client: ModelClient | None, facts: Facts,
              attempts: int, reason: str, note: str, violations=None) -> dict:
    return {"text": template, "lang": lang, "source": "template",
            "model": client.model if client else None, "cached": None,
            "attempts": attempts, "fell_back": client is not None,
            "fallback_reason": reason, "note": note,
            "model_violations": violations or [], "lock": conv.lock(template, facts),
            "cost_usd": round(client.spent_usd, 6) if client else 0.0}


def explain(client: ModelClient | None, *, system: str, content: str, facts: Facts,
            lang: str, template: str, template_facts: Facts | None = None,
            unavailable_note: str | None = None) -> dict:
    """The model's phrasing of ``content`` if it passes the lock (at most one
    regeneration), else ``template``. ``client`` None means "do not call the
    model" (``unavailable_note`` says why, e.g. the rate limit's note)."""
    tfacts = template_facts if template_facts is not None else facts
    if client is None:
        return _template(template, lang, None, tfacts, 0, "model not used",
                         unavailable_note or NOTES["offline"])
    messages: list[dict] = [{"role": "user", "content": content}]
    attempts = 0
    try:
        msg = client.send(system, [], messages)
        attempts = 1
        text = _final_text(msg)
        check = conv.lock(text, facts, lang)
        first = list(check["violations"])
        if not check["passed"]:
            messages += [{"role": "assistant", "content": msg["content"]},
                         {"role": "user", "content": _redo(check["violations"], lang)}]
            msg = client.send(system, [], messages)
            attempts = 2
            text = _final_text(msg)
            check = conv.lock(text, facts, lang)
            if not check["passed"]:
                return _template(template, lang, client, tfacts, attempts,
                                 "the model's reply failed the fact check twice", LOCK_NOTE,
                                 first + check["violations"])
        return {"text": text, "lang": lang, "source": "model", "model": client.model,
                "cached": all(c.cached for c in client.calls), "attempts": attempts,
                "fell_back": False, "fallback_reason": None, "note": None,
                "model_violations": first, "lock": check,
                "cost_usd": round(client.spent_usd, 6)}
    except ModelUnavailable as why:
        return _template(template, lang, client, tfacts, attempts, str(why), why.note)


def _final_text(msg: dict) -> str:
    stop = msg.get("stop_reason")
    if stop == "refusal":
        raise ModelUnavailable("the model declined to answer")
    if stop == "max_tokens":
        raise ModelUnavailable("the model's reply was cut off")
    text = text_of(msg)
    if not text:
        raise ModelUnavailable("the model returned no text")
    return text


def _redo(violations: list[dict], lang: str) -> str:
    return ("The fact checker rejected that reply: "
            + "; ".join(f"{v['raw']} ({v['reason']})" for v in violations)
            + ". Rewrite it using only figures that appear in the data above, without "
              "recommending or judging a policy, in "
            + ("Hindi (Devanagari)" if lang == "hi" else "English")
            + ". Reply with the rewritten text only.")
