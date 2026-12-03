"""The live site's Policy check: flags explained, the whole-policy summary, the library.

    POST /api/site/policy/flags-explained   each flag (decided by code) explained
    POST /api/site/policy/summary           "tell me everything in this policy"
    GET  /api/site/policy/library           the policies a visitor can pick

The contract is ``reports/site/SAI_POL.md``; the work is
``bima.site.policy_ai``. A request names a library policy (``policy_id``) or
sends the wording (``text`` or ``pdf_base64``), read in memory and never
stored. The visitor's address (``_client_ip``, set by ``router.dispatch``)
feeds SAI's per-IP model allowance (``guard.model_allowed``): over it, only
the caches are read and a miss is the template, with a note saying why.
"""
from __future__ import annotations

import base64
import binascii

from ..assistant import guard
from ..site import policy_ai as pa
from .adjudication import BadRequest

MAX_TEXT_CHARS = 300_000
MAX_PDF_BYTES = 3 * 1024 * 1024        # the server refuses bodies over 4 MB
MAX_PAGES = 150


def _lang(payload: dict) -> str:
    lang = payload.get("lang") or "en"
    if lang not in ("en", "hi"):
        raise BadRequest("lang: 'en' or 'hi'")
    return lang


def _pdf_pages(raw: str) -> list[str]:
    if not isinstance(raw, str):
        raise BadRequest("pdf_base64: a base64 string")
    if len(raw) > MAX_PDF_BYTES * 4 / 3 + 4:
        raise BadRequest("pdf_base64: the file is larger than 3 MB")
    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BadRequest("pdf_base64: not valid base64") from exc
    if len(data) > MAX_PDF_BYTES:
        raise BadRequest("pdf_base64: the file is larger than 3 MB")
    if not data.startswith(b"%PDF-"):
        raise BadRequest("pdf_base64: only PDF files are accepted")
    try:
        import pymupdf
    except ImportError as exc:
        raise BadRequest("pdf_base64: no PDF reader on this server; paste the text "
                         "instead") from exc
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
        pages = [doc[i].get_text("text") for i in range(min(doc.page_count, MAX_PAGES))]
        doc.close()
    except Exception as exc:                                      # noqa: BLE001
        raise BadRequest(
            f"pdf_base64: could not be read as a PDF ({type(exc).__name__})") from exc
    if not any(p.strip() for p in pages):
        raise BadRequest("pdf_base64: the PDF has no text layer (it is a scan); paste "
                         "the text instead")
    return pages


def load(payload: dict) -> pa.Loaded:
    """The policy a request names: exactly one of policy_id, text, pdf_base64."""
    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")
    given = [k for k in ("policy_id", "text", "pdf_base64") if payload.get(k)]
    if len(given) != 1:
        raise BadRequest("send exactly one of policy_id, text or pdf_base64")
    if given[0] == "policy_id":
        try:
            return pa.from_library(str(payload["policy_id"]).strip())
        except pa.PolicyNotFound as exc:
            raise BadRequest(str(exc)) from exc
    if given[0] == "text":
        text = payload["text"]
        if not isinstance(text, str):
            raise BadRequest("text: a string")
        if len(text) > MAX_TEXT_CHARS:
            raise BadRequest(f"text: at most {MAX_TEXT_CHARS:,} characters")
        pages = text.split("\f")[:MAX_PAGES]
    else:
        pages = _pdf_pages(payload["pdf_base64"])
    try:
        return pa.from_upload(pages, insurer=str(payload.get("insurer") or "")[:100] or None,
                              product_name=str(payload.get("product_name") or "")[:150] or None)
    except pa.UploadUnreadable as exc:
        raise BadRequest(f"the document could not be read as a health policy wording: "
                         f"{exc}") from exc


def settings_for(payload: dict) -> pa.Settings:
    """The model allowance for this request (SAI's per-IP rate limit)."""
    if payload.get("use_model") is False:
        return pa.Settings(use_model=False)
    kind = guard.model_allowed(payload.get("_client_ip"), payload.get("session"))
    return pa.Settings(offline_kind=kind)


def flags_explained(payload: dict) -> tuple[int, dict]:
    L = load(payload)
    include = payload.get("include_document", True) is not False
    return 200, pa.flags_explained(L, _lang(payload), include_document=include,
                                   cfg=settings_for(payload))


def summary(payload: dict) -> tuple[int, dict]:
    L = load(payload)
    return 200, pa.summary(L, _lang(payload), cfg=settings_for(payload))


def library(_: dict) -> tuple[int, dict]:
    return 200, pa.library_list()


ROUTES = {
    ("POST", "/api/site/policy/flags-explained"): flags_explained,
    ("POST", "/api/site/policy/summary"): summary,
    ("GET", "/api/site/policy/library"): library,
}
