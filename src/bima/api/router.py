"""The HTTP surface: one router, standard library only.

A framework was considered and not adopted. The demo must start on a laptop
where the owner has just installed Python, and every dependency is one more way
for that to fail in a room with no internet. `http.server` plus the routing
table below is about sixty lines and has no install step. If this grows past a
dozen endpoints with real auth, revisit it and record why.

Every handler returns `(status, body)`; the server does the writing. That keeps
the handlers testable without sockets, which is what `tests/test_api_*.py` uses.
"""
from __future__ import annotations

import json
import traceback
from collections.abc import Callable
from pathlib import Path

from . import advisor as advisor_api
from . import assistant as assistant_api
from . import claim as claim_api
from . import mypolicy
from . import portfolio as portfolio_api
from . import site as site_api
from .adjudication import BadRequest
from .adjudication import run as run_adjudication
from .appeal import eligibility as appeal_eligibility
from .appeal import export_letter as appeal_export
from .appeal import letter as appeal_letter
from .estimate import estimate as run_estimate
from .estimate import search
from .models import PROVIDER
from .policies import detail as policy_detail_of
from .policies import listing as policy_listing
from .policies import summary as policy_summary_of
from .porting import policies as porting_policies
from .porting import porting
from .preauth import build_pack
from .scorecard import scorecard
from .settings import SETTINGS
from .site_policy import ROUTES as SITE_POLICY_ROUTES
from .terms import terms as terms_of
from .ulip import analyse_route as ulip_analyse
from .ulip import example as ulip_example
from .ulip import parse as ulip_parse
from .ulip import products_route as ulip_products
from .voice import LANGUAGES, speak, transcribe

ROOT = Path(__file__).resolve().parents[3]
SCENARIOS = ROOT / "prototype" / "scenarios.json"

Handler = Callable[[dict], tuple[int, dict]]

#: Bumped when a response shape changes in a way the frontend must follow.
#: `web/API_CONTRACT.md` records what changed.
API_VERSION = "1"


def health(_: dict) -> tuple[int, dict]:
    """Everything the UI needs to decide what to show, in one call.

    Deliberately includes *why* a capability is off. "Voice unavailable" with no
    reason sends someone hunting through code; "no SARVAM_API_KEY set" does not.
    """
    return 200, {
        "ok": True,
        "api_version": API_VERSION,
        "capabilities": SETTINGS.capabilities(),
        "models": PROVIDER.status(),
        "engine": "bima.engine.claims.adjudicate",
        "gate": "bima.eval.gate.gate",
    }


def scenarios(_: dict) -> tuple[int, dict]:
    if not SCENARIOS.exists():
        return 500, {"error": "scenarios.json is missing from prototype/"}
    return 200, {"scenarios": json.loads(SCENARIOS.read_text(encoding="utf-8"))}


def adjudicate(payload: dict) -> tuple[int, dict]:
    return 200, run_adjudication(payload)


def entailment(payload: dict) -> tuple[int, dict]:
    """Does this award's text support this hypothesis about the denial ground?

    Returns `available: false` with a reason rather than a guess when the model
    is not on the machine.
    """
    premise = str(payload.get("premise") or "").strip()
    hypothesis = str(payload.get("hypothesis") or "").strip()
    if not premise or not hypothesis:
        raise BadRequest("premise and hypothesis are both required")
    return 200, PROVIDER.entailment(premise, hypothesis).as_dict()


def outcome(payload: dict) -> tuple[int, dict]:
    """How often has the ombudsman allowed complaints that look like this one?

    This is a base rate from past awards, not a forecast about one case, and
    the response says so in `note`.
    """
    if not str(payload.get("facts") or "").strip():
        raise BadRequest("facts: a description of the dispute is required")
    return 200, PROVIDER.outcome(payload).as_dict()


def precedents(payload: dict) -> tuple[int, dict]:
    """Real award ids from the corpus, ranked by BM25. Never generated."""
    query = str(payload.get("query") or "").strip()
    if not query:
        raise BadRequest("query: must not be empty")
    k = payload.get("k", 5)
    if not isinstance(k, int) or not 1 <= k <= 25:
        raise BadRequest("k: must be a whole number between 1 and 25")
    return 200, PROVIDER.precedents(query, k).as_dict()


def procedures_search(payload: dict) -> tuple[int, dict]:
    """Search the published CGHS and PMJAY schedules. No fuzzy matching: a
    near-miss here becomes a wrong cost estimate."""
    return 200, {"results": search(str(payload.get("query") or ""),
                                   int(payload.get("limit") or 20))}


def estimate_before_admission(payload: dict) -> tuple[int, dict]:
    """V0: what the policy pays and what you pay, for each room choice."""
    return 200, run_estimate(payload)


def preauth(payload: dict) -> tuple[int, dict]:
    """W2: the pre-authorisation pack for a planned admission."""
    return 200, build_pack(payload)


def appeal_eligibility_route(payload: dict) -> tuple[int, dict]:
    """V2: can this complaint go to the Ombudsman yet, and on what rule."""
    return 200, appeal_eligibility(payload)


def appeal_letter_route(payload: dict) -> tuple[int, dict]:
    """V2: the fact sheet, the eligibility result and one drafted letter."""
    return 200, appeal_letter(payload)


def mypolicy_library(payload: dict) -> tuple[int, dict]:
    """A2: find a parsed policy by UIN, insurer or product name."""
    return 200, mypolicy.library(payload)


def mypolicy_schedule(payload: dict) -> tuple[int, dict]:
    """A2: read a schedule, renewal notice or e-card. Nothing is stored."""
    return 200, mypolicy.schedule(payload)


def mypolicy_wording(payload: dict) -> tuple[int, dict]:
    """A2: parse the user's own wording PDF in memory."""
    return 200, mypolicy.wording(payload)


def mypolicy_hospital_estimate(payload: dict) -> tuple[int, dict]:
    """A2: the hospital's written estimate as lines for the user to confirm."""
    return 200, mypolicy.hospital_estimate(payload)


def mypolicy_estimate(payload: dict) -> tuple[int, dict]:
    """A2: the pre-hospitalisation estimate on the user's own policy."""
    return 200, mypolicy.estimate(payload)


def mypolicy_preauth(payload: dict) -> tuple[int, dict]:
    """A2: the pre-authorisation pack on the user's own policy."""
    return 200, mypolicy.preauth(payload)


def claim_bill(payload: dict) -> tuple[int, dict]:
    """A4: read the final hospital bill into lines for the user to confirm."""
    return 200, claim_api.bill(payload)


def claim_settlement(payload: dict) -> tuple[int, dict]:
    """A4: read the insurer's settlement letter into deductions to confirm."""
    return 200, claim_api.settlement(payload)


def claim_audit_route(payload: dict) -> tuple[int, dict]:
    """A4: what the policy should pay, and which insurer deductions hold."""
    return 200, claim_api.audit(payload)


def claim_pack(payload: dict) -> tuple[int, dict]:
    """A4: the IRDAI claim form filled from known data, a checklist, a letter."""
    return 200, claim_api.pack(payload)


def claim_appeal_route(payload: dict) -> tuple[int, dict]:
    """A5: the appeal letter from the claim understander's request (A4)."""
    if not isinstance(payload, dict) or "bill" not in payload:
        raise BadRequest("bill: the confirmed bill is required")
    return 200, appeal_letter(payload)


def appeal_export_route(payload: dict) -> tuple[int, dict]:
    """A5: the drafted letter as a .docx or .pdf, base64 in JSON."""
    return 200, appeal_export(payload)


def assistant_ask(payload: dict) -> tuple[int, dict]:
    """A1: a question about one policy, answered from tools with the clause."""
    return 200, assistant_api.ask(payload)


def assistant_scenario(payload: dict) -> tuple[int, dict]:
    """A1: what a policy would pay on a bill, at the user's own sum insured."""
    return 200, assistant_api.scenario(payload)


def assistant_turn(payload: dict) -> tuple[int, dict]:
    """A1: one advisor conversation turn: slots, tools, a fact-locked reply."""
    return 200, advisor_api.turn(payload)


def advisor_fit(payload: dict) -> tuple[int, dict]:
    """A1: the fit report for a needs profile, ordered by the user's criterion."""
    return 200, advisor_api.fit(payload)


def portfolio_read(payload: dict) -> tuple[int, dict]:
    """A6: read an uploaded health or life schedule. Nothing is stored."""
    return 200, portfolio_api.read(payload)


def portfolio_check(payload: dict) -> tuple[int, dict]:
    """A6: the household's policies: renewals, premiums, overlaps, gaps, underinsurance."""
    return 200, portfolio_api.check(payload)


def portfolio_example(payload: dict) -> tuple[int, dict]:
    """A6: the synthetic demo household."""
    return 200, portfolio_api.example(payload)


def terms_route(payload: dict) -> tuple[int, dict]:
    """A3: terms to watch: market comparison, dicey wording, dispute evidence."""
    return 200, terms_of(payload)


def policies(payload: dict) -> tuple[int, dict]:
    """V1: every scored policy, with its clarity and coverage scores."""
    return 200, policy_listing(payload)


def policy_detail(payload: dict) -> tuple[int, dict]:
    return 200, policy_detail_of(payload)


def policy_summary(_: dict) -> tuple[int, dict]:
    return 200, policy_summary_of()


def voice(payload: dict) -> tuple[int, dict]:
    """Base64 audio in, transcript out. Degrades to a reason, never an error."""
    import base64
    import binascii

    raw = payload.get("audio_base64") or ""
    if not raw:
        raise BadRequest("audio_base64: no audio was sent")
    try:
        audio = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BadRequest("audio_base64: not valid base64") from exc
    return 200, transcribe(audio, str(payload.get("language") or "unknown"),
                           str(payload.get("mime") or "audio/webm")).as_dict()


def voice_speak(payload: dict) -> tuple[int, dict]:
    """Answer text in, WAV out. Degrades to a reason, never an error."""
    text = payload.get("text")
    if not isinstance(text, str) or not text.strip():
        raise BadRequest("text: no text to read aloud was sent")
    return 200, speak(text, str(payload.get("language") or "en")).as_dict()


def site_status(payload: dict) -> tuple[int, dict]:
    """Live site: what the AI agent can do now (model, cap left, limits)."""
    return 200, site_api.status(payload)


def site_ask(payload: dict) -> tuple[int, dict]:
    """Live site: Ask about a policy, the model path by default, guarded."""
    return 200, site_api.ask(payload)


def site_turn(payload: dict) -> tuple[int, dict]:
    """Live site: Find a policy, the model path by default, guarded."""
    return 200, site_api.turn(payload)


def site_upload(payload: dict) -> tuple[int, dict]:
    """Live site: an uploaded wording PDF, type and size checked, parsed in memory."""
    return 200, site_api.upload(payload)


def languages(_: dict) -> tuple[int, dict]:
    return 200, {"languages": LANGUAGES,
                 "available": SETTINGS.voice_available}


ROUTES: dict[tuple[str, str], Handler] = {
    ("GET", "/api/health"): health,
    ("GET", "/api/scenarios"): scenarios,
    ("GET", "/api/languages"): languages,
    ("POST", "/api/adjudicate"): adjudicate,
    ("POST", "/api/entailment"): entailment,
    ("POST", "/api/outcome"): outcome,
    ("POST", "/api/precedents"): precedents,
    ("POST", "/api/procedures"): procedures_search,
    ("POST", "/api/estimate"): estimate_before_admission,
    ("POST", "/api/preauth"): preauth,
    ("POST", "/api/mypolicy/library"): mypolicy_library,
    ("POST", "/api/mypolicy/schedule"): mypolicy_schedule,
    ("POST", "/api/mypolicy/wording"): mypolicy_wording,
    ("POST", "/api/mypolicy/hospital-estimate"): mypolicy_hospital_estimate,
    ("POST", "/api/mypolicy/estimate"): mypolicy_estimate,
    ("POST", "/api/mypolicy/preauth"): mypolicy_preauth,
    ("POST", "/api/claim/bill"): claim_bill,
    ("POST", "/api/claim/settlement"): claim_settlement,
    ("POST", "/api/claim/audit"): claim_audit_route,
    ("POST", "/api/claim/pack"): claim_pack,
    ("POST", "/api/appeal/eligibility"): appeal_eligibility_route,
    ("POST", "/api/appeal/letter"): appeal_letter_route,
    ("POST", "/api/claim/appeal"): claim_appeal_route,
    ("POST", "/api/appeal/export"): appeal_export_route,
    ("GET", "/api/policies/summary"): policy_summary,
    ("POST", "/api/policies"): policies,
    ("POST", "/api/policy"): policy_detail,
    ("POST", "/api/terms"): terms_route,
    ("POST", "/api/assistant/ask"): assistant_ask,
    ("POST", "/api/assistant/scenario"): assistant_scenario,
    ("POST", "/api/ulip/parse"): ulip_parse,
    ("POST", "/api/ulip/analyse"): ulip_analyse,
    ("POST", "/api/ulip/products"): ulip_products,
    ("POST", "/api/ulip/example"): ulip_example,
    ("POST", "/api/assistant/turn"): assistant_turn,
    ("POST", "/api/advisor/fit"): advisor_fit,
    ("POST", "/api/portfolio/read"): portfolio_read,
    ("POST", "/api/portfolio/check"): portfolio_check,
    ("POST", "/api/portfolio/example"): portfolio_example,
    # Track B's screens (W1, W4). Registered here because the router is
    # Track A-owned; the handlers are entirely Track B's.
    ("POST", "/api/scorecard"): scorecard,
    ("POST", "/api/porting"): porting,
    ("POST", "/api/porting/policies"): porting_policies,
    ("POST", "/api/voice"): voice,
    ("POST", "/api/voice/speak"): voice_speak,
    # The live site (3 Dec 2026): the AI agent with guardrails.
    ("GET", "/api/site/status"): site_status,
    ("POST", "/api/site/ask"): site_ask,
    ("POST", "/api/site/turn"): site_turn,
    ("POST", "/api/site/upload"): site_upload,
}


def register(method: str, path: str, handler: Handler) -> None:
    """Add a route (the live site's policy features register theirs here)."""
    ROUTES[(method, path)] = handler


for _route, _handler in SITE_POLICY_ROUTES.items():   # SAI-POL: /api/site/policy/*
    register(*_route, _handler)


def dispatch(method: str, path: str, payload: dict | None = None, *,
             client_ip: str | None = None) -> tuple[int, dict]:
    """Route one request. Never raises: every failure becomes a JSON body.

    The demo must not show a traceback to an audience, and must not die on one
    bad request either.

    Keys starting with ``_`` are the server's own (``_spec``, ``_client_ip``):
    any a client sends are dropped. On ``/api/site/*`` the per-IP hard limit
    (``guard.REQUESTS``) answers 429, and the handler gets ``_client_ip``.
    """
    handler = ROUTES.get((method, path))
    if handler is None:
        return 404, {"error": f"no route for {method} {path}",
                     "routes": sorted(f"{m} {p}" for m, p in ROUTES)}
    if isinstance(payload, dict):
        payload = {k: v for k, v in payload.items() if not str(k).startswith("_")}
    if path.startswith("/api/site/"):
        from ..assistant import guard
        if not guard.REQUESTS.hit(client_ip or "unknown"):
            return 429, {"error": "Too many requests from this address; wait a few minutes.",
                         "kind": "rate_limited"}
        payload = {**(payload or {}), "_client_ip": client_ip or "unknown"}
    try:
        return handler(payload or {})
    except BadRequest as exc:
        return 400, {"error": str(exc), "kind": "bad_request"}
    except Exception as exc:                                  # noqa: BLE001
        # Logged in full server-side, trimmed in the response: enough for the
        # owner to paste into a message, not a wall of text on screen.
        return 500, {"error": f"{type(exc).__name__}: {exc}",
                     "kind": "server_error",
                     "traceback": traceback.format_exc()[-1500:]}
