"""A7 — ULIP and endowment true cost.

``POST /api/ulip/parse``::

    {"text": "<the illustration's text>"}   or   {"pdf_base64": "..."}

Returns a draft illustration for the user to check (``confirmed: false``),
what could not be read and why, and consistency warnings. Nothing is stored.

``POST /api/ulip/analyse``::

    {"illustration": {...}, "confirmed": true,
     "assumptions": {"term_premium": 10000, "expense_ratio_pct": 1.0,
                     "income": 800000, "told_guaranteed": true, ...}}

Returns the IRR in each illustrated scenario, the charges, term cover plus an
index fund, and the red flags with their sources (``bima.ulip.analyse``). A
parsed illustration must come back with ``confirmed: true``: the user checks
the table before anything is computed. A typed-in one (``source.kind ==
"manual"``) is confirmed by being typed.

``POST /api/ulip/products``: ``{"query": "wealth"}``, products LifeSpec has read.

``POST /api/ulip/example``: the synthetic demo illustrations (not real policies).
"""
from __future__ import annotations

import base64
import binascii

from pydantic import ValidationError

from ..ulip import parse as ulip_parse
from ..ulip import products, source, synthetic
from ..ulip.analyse import Assumptions, analyse
from ..ulip.illustration import Illustration
from .adjudication import BadRequest

NOT_STORED = "Nothing you enter or upload here is stored."

#: The demo's synthetic illustrations (DEMO_SCRIPT.md, A7). Made-up figures.
DEMO_ULIP = dict(premium=100000, premium_term=10, policy_term=15, age=35,
                 sum_assured=1000000)
DEMO_ENDOWMENT = dict(premium=50000, premium_term=10, policy_term=15, age=35,
                      sum_assured=500000, maturity=850000)


def _errors(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors()[:6])


def parse(payload: dict) -> tuple[int, dict]:
    text = payload.get("text")
    raw = payload.get("pdf_base64")
    if raw:
        try:
            data = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise BadRequest("pdf_base64: not valid base64") from exc
        if len(data) > 15 * 1024 * 1024:
            raise BadRequest("pdf_base64: the file is larger than 15 MB")
        text, reason = ulip_parse.pdf_text(data)
        if text is None:
            raise BadRequest(f"pdf_base64: {reason}")
    if not isinstance(text, str) or not text.strip():
        raise BadRequest("text: paste the illustration's text, or send pdf_base64")
    got = ulip_parse.parse_text(text, file=payload.get("file_name"))
    ill = got["illustration"]
    return 200, {"layout": got["layout"],
                 "illustration": ill.model_dump() if ill else None,
                 "unread": got["unread"], "warnings": got["warnings"],
                 "confirmed": False, "stored": False, "privacy": NOT_STORED,
                 "next": ("Check every row against your illustration, correct anything wrong, "
                          "then send it to /api/ulip/analyse with confirmed: true.") if ill else
                         "Enter the figures in the form."}


def analyse_route(payload: dict) -> tuple[int, dict]:
    raw = payload.get("illustration")
    if not isinstance(raw, dict):
        raise BadRequest("illustration: required")
    try:
        ill = Illustration.model_validate(raw)
    except ValidationError as exc:
        raise BadRequest(f"illustration: {_errors(exc)}") from exc
    if ill.source.kind == "parsed" and payload.get("confirmed") is not True:
        raise BadRequest("confirmed: check the parsed table and send confirmed: true")
    try:
        a = Assumptions.model_validate(payload.get("assumptions") or {})
    except ValidationError as exc:
        raise BadRequest(f"assumptions: {_errors(exc)}") from exc
    body = analyse(ill, a)
    body.update(stored=False, privacy=NOT_STORED)
    return 200, body


def products_route(payload: dict) -> tuple[int, dict]:
    limit = payload.get("limit", 20)
    if not isinstance(limit, int) or not 1 <= limit <= 50:
        raise BadRequest("limit: a whole number between 1 and 50")
    return 200, {"products": products.search(str(payload.get("query") or ""), limit),
                 "note": products.lifespec_note(),
                 "source": "data/ulip/lifespec.json (Track B LifeSpec) and IRDAI's list of "
                           "life products as downloaded on 15 Nov 2026"}


def example(_: dict) -> tuple[int, dict]:
    u = synthetic.ulip(**DEMO_ULIP)
    e = synthetic.endowment(**DEMO_ENDOWMENT)
    return 200, {"ulip_text": synthetic.render_annexure_1(u),
                 "endowment": e.model_dump(),
                 "endowment_text": synthetic.render_annexure_6(e),
                 "synthetic_note": ("Synthetic illustrations built for the demo in IRDAI's "
                                    "prescribed layouts. Not real policies' figures."),
                 "format_source": {"annexure_1": source.cite("annexure_1_risk"),
                                   "net_yield": source.cite("54.7.1")},
                 "disclaimer": source.DISCLAIMER}
