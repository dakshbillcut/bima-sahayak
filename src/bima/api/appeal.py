"""V2 — the appeal endpoints: eligibility, fact sheet, and the two letters.

Three things this module is careful about.

**It adjudicates rather than trusting figures.** The caller sends a policy and
a claim, not a payable amount. The engine computes what is payable and the
letter is built from that trace, so the figure in the letter is the engine's
and can be reproduced. A caller who could post `payable` directly could put any
number into a letter that looks authoritative.

**It never drafts with a model unless asked.** `use_model` defaults to false,
so the default response is the template — correct by construction, offline, and
free. The model is an enhancement to the prose, not a dependency of the
product, and the demo must work on a laptop with no internet.

**It returns the fact sheet next to the letter.** The screen shows them side by
side (V2 step 6), which is the whole argument made visible: every figure in the
prose is in the sheet beside it, and the violation list says what the check
found.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from bima.appeal import letters, rules
from bima.appeal.eligibility import AppealFacts, FactsError
from bima.appeal.eligibility import check as check_eligibility
from bima.appeal.factsheet import FactSheetError, build, with_dates

from .adjudication import BadRequest
from .adjudication import run as run_adjudication
from .models import PROVIDER
from .settings import SETTINGS

#: Dates the caller may supply, and whether the eligibility check needs them.
DATE_FIELDS = ("admission", "discharge", "settlement", "representation_sent",
               "reply_received")


def _date(value, label: str, *, required: bool = False) -> date | None:
    if value in (None, ""):
        if required:
            raise BadRequest(f"{label} is required (YYYY-MM-DD)")
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise BadRequest(
            f"{label} must be a date as YYYY-MM-DD, got {value!r}") from exc


def _decimal(value, label: str) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise BadRequest(f"{label} must be a number, got {value!r}") from exc


def _facts(payload: dict, disputed: Decimal) -> AppealFacts:
    """Build the eligibility facts, letting the checker's own validation speak.

    `FactsError` carries the rule the input offends ("rule 14(3)(b) runs the
    one-year window from the date the decision was received"), which is a far
    better message than a generic 400, so it is passed through rather than
    flattened.
    """
    try:
        return AppealFacts(
            ground=payload.get("ground", rules.SHORT_PAYMENT_GROUND),
            policy_capacity=payload.get("policy_capacity", "personal"),
            disputed_amount_inr=disputed,
            filing_on=_date(payload.get("filing_on"), "filing_on")
            or date.today(),
            representation_sent_on=_date(payload.get("representation_sent"),
                                         "representation_sent"),
            insurer_reply=payload.get("insurer_reply", "none"),
            reply_received_on=_date(payload.get("reply_received"),
                                    "reply_received"),
            elsewhere=payload.get("elsewhere", "none"))
    except FactsError as exc:
        raise BadRequest(str(exc)) from exc


def eligibility(payload: dict) -> dict:
    """Can this complaint go to the Ombudsman yet, and on what rule.

    Deterministic and free: no engine run and no model. Useful on its own,
    because a user who has not yet written to the insurer needs to be told
    that before anything else.
    """
    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")
    disputed = _decimal(payload.get("disputed_amount", 0), "disputed_amount")
    return check_eligibility(_facts(payload, disputed)).as_dict()


def letter(payload: dict, *, with_estimates: bool = True) -> dict:
    """The fact sheet, the eligibility result and one drafted letter.

    Beside them, ``model_estimates``: the win chance, past awards on the same
    ground and the entailment model's reading of the offered precedents
    (`bima.appeal.estimates`). Computed after the letter, from the sheet, and
    never passed back to it: no estimate can change a figure or a fact.
    """
    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")

    kind = payload.get("kind", "grievance")
    if kind not in letters.KINDS:
        raise BadRequest(f"kind must be one of {letters.KINDS}, got {kind!r}")

    sheet, elig = _sheet_and_eligibility(payload)

    # A model is used only when asked for and only when one is reachable.
    client = None
    model = ""
    if payload.get("use_model") and SETTINGS.online:
        client, model = _model_client()

    draft = letters.draft(sheet, elig, kind, client=client, model=model)
    out = {
        "kind": kind,
        "eligibility": elig.as_dict(),
        "fact_sheet": sheet.as_dict(),
        "letter": draft.as_dict(),
        "source_of_rules": dict(rules.SOURCE),
        "offline": client is None,
    }
    award_ids = None
    if "bill" in payload:
        out["precedent_suggestions"] = _suggest_precedents(payload, sheet)
        award_ids = [a["award_id"] for a in out["precedent_suggestions"]["awards"]]
    if with_estimates:
        from bima.appeal.estimates import model_estimates
        out["model_estimates"] = model_estimates(PROVIDER, sheet, award_ids)
    return out


#: How many retrieved awards are offered, and from how many hits.
SUGGEST, RETRIEVE = 3, 25


def _suggest_precedents(payload: dict, sheet) -> dict:
    """Ombudsman awards that may be comparable, **offered, not cited**.

    Retrieval is the offline BM25 index over the health award corpus
    (``models/bm25``, B1), queried with the disputed deductions' labels and
    reasons and the diagnosis. Only awards decided **for** the policyholder
    (``outcome == "allowed"``) and carrying a real case number are offered.
    BM25's relevance on this corpus is weak (B1: nDCG@10 about 0.35), so the
    letter cites an award only when the user adds it (``precedents``).
    """
    from .models import PROVIDER

    query = " ".join([*(f"{d.label} {d.because}" for d in sheet.deductions_disputed),
                      str((payload.get("bill") or {}).get("diagnosis") or "")])
    found = PROVIDER.precedents(query, RETRIEVE)
    if not found.available:
        return {"available": False, "reason": found.reason, "awards": []}
    awards = [{"case_no": h["case_no"], "insurer_normalised": h.get("insurer_normalised"),
               "centre": h.get("centre"), "award_year": h.get("award_year"),
               "outcome": h["outcome"], "denial_grounds": h.get("grounds") or [],
               "source_doc": h.get("source_doc"),
               "source_page_start": h.get("source_page_start"),
               "award_id": h.get("award_id")}
              for h in found.value
              if h.get("case_no") and h.get("outcome") == "allowed"][:SUGGEST]
    return {"available": True, "awards": awards,
            "method": (f"BM25 over {found.extra.get('indexed_awards')} health awards "
                       f"(models/bm25); top {RETRIEVE} hits, kept if decided for the "
                       f"policyholder and carrying a case number"),
            "caution": ("Possibly comparable decisions, found by word overlap. Read one "
                        "before citing it; the letter cites only those you add.")}


def _sheet_and_eligibility(payload: dict):
    """The fact sheet and the eligibility result for one letter request.

    Shared by `/api/appeal/letter` and `/api/appeal/export`, so the file a
    user downloads is built from exactly the facts the screen showed.

    A request carrying a confirmed ``bill`` is the claim understander's
    request (A4) and takes the claim path, so bill -> claim -> appeal needs
    nothing typed twice.
    """
    if "bill" in payload:
        return _claim_sheet_and_eligibility(payload)
    if "insurer_paid" not in payload:
        raise BadRequest(
            "insurer_paid is required: it is the one figure the engine cannot "
            "supply, and the shortfall is computed from it rather than asked "
            "for")
    paid = _decimal(payload["insurer_paid"], "insurer_paid")

    # The engine decides what is payable. The caller cannot post a figure.
    trace = run_adjudication({"policy": payload.get("policy") or {},
                              "claim": payload.get("claim") or {}})

    # The claim already carries admission and discharge for the engine, so
    # the caller is not asked to type them a second time. A date given at the
    # top level still wins, because that is the more specific statement.
    claim_in = payload.get("claim") or {}
    dates = {}
    for name, source in (("admission", "admission_date"),
                         ("discharge", "discharge_date")):
        if (d := _date(claim_in.get(source), f"claim.{source}")) is not None:
            dates[name] = d
    for name in DATE_FIELDS:
        if (d := _date(payload.get(name), name)) is not None:
            dates[name] = d

    sum_insured = (payload.get("policy") or {}).get("sum_insured")
    if sum_insured is None:
        raise BadRequest("policy.sum_insured is required")

    try:
        sheet = build(trace, insurer=payload.get("insurer", "your insurer"),
                      policy_no=payload.get("policy_no", "[policy number]"),
                      sum_insured=sum_insured, insurer_paid=paid,
                      dates=dates,
                      precedents=payload.get("precedents") or [],
                      rules_cited=("13(1)(b)", "14(3)(a)", "17(3)"),
                      disputed_items=payload.get("disputed_items"))
    except FactSheetError as exc:
        raise BadRequest(str(exc)) from exc

    elig = check_eligibility(_facts(payload, sheet.disputed))
    sheet = with_dates(sheet, filing_deadline=elig.filing_deadline,
                       ombudsman_open_from=elig.open_from)
    return sheet, elig


def _trace(claim, adj, claim_no: str | None = None) -> dict:
    """The parts of an `/api/adjudicate` trace the fact sheet reads, built
    from an adjudication the claim understander has already run."""
    return {
        # The claim path's internal id is "bill". The insurer's claim number
        # is the one read from the settlement letter and confirmed by the
        # user (A5); when the letter has none, the letter leaves a blank.
        "claim_id": claim_no or "[claim number]",
        "gross": float(adj.gross_amount),
        "admissible": float(adj.admissible_amount),
        "payable": float(adj.payable_amount),
        "total_deducted": float(adj.total_deducted),
        "steps": [{"label": s.label, "amount": float(s.amount),
                   "running_total": float(s.running_total),
                   "clause_id": s.clause_id, "rule": s.rule_id,
                   "because": s.explanation} for s in adj.steps],
        "room_charged_per_day": (float(claim.room_rate_charged)
                                 if claim.room_rate_charged is not None
                                 else None),
        "length_of_stay_days": claim.length_of_stay_days,
    }


def _claim_sheet_and_eligibility(payload: dict):
    """A5 step 2: the fact sheet from the claim understander's audit.

    The amount payable is the engine's on the user's own policy and the bill
    they confirmed; the amount paid is the settlement letter's; the disputed
    deductions are exactly the audit's ``not_supported`` items. The user is
    asked for nothing the audit already holds.
    """
    from bima.claims import audit as claim_audit

    from . import claim as claim_api
    from .mypolicy import build_personal

    if not payload.get("settlement"):
        raise BadRequest(
            "settlement is required: an appeal is against what the insurer "
            "paid. Read the settlement letter with /api/claim/settlement, "
            "check it, and send it with confirmed: true.")
    pp, _ = build_personal(payload)
    bill = claim_api.build_bill(payload.get("bill") or {})
    settlement = claim_api.build_settlement(payload.get("settlement"))
    try:
        audited = claim_audit.audit(pp, bill, settlement)
        r, claim, adj, _ = claim_audit._should_pay(pp, bill)
    except claim_audit.NeedInput as exc:
        raise BadRequest(str(exc)) from exc
    if not audited["disputed_items"]:
        raise BadRequest(
            "nothing to dispute: every deduction in the insurer's letter is "
            "consistent with the policy or needs a document first (see "
            "'unclear' in /api/claim/audit). An appeal letter would have no "
            "deduction to contest.")

    dates = {"admission": bill.admission_date,
             "discharge": bill.discharge_date}
    # Here `settlement` is the insurer's letter, so its date travels as
    # `settlement_date`.
    for name in DATE_FIELDS:
        key = "settlement_date" if name == "settlement" else name
        if (d := _date(payload.get(key), key)) is not None:
            dates[name] = d

    si = r.spec.sum_insured
    if si is None or si.is_missing:
        raise BadRequest("personal.sum_insured is required for an appeal")
    try:
        sheet = build(
            _trace(claim, adj, settlement.claim_number.value),
            insurer=r.spec.insurer.replace("_", " ").title(),
            policy_no=(pp.policy_number.value if pp.policy_number.given
                       else "[policy number]"),
            sum_insured=si.value.amount, insurer_paid=settlement.paid,
            dates=dates, precedents=payload.get("precedents") or [],
            rules_cited=("13(1)(b)", "14(3)(a)", "17(3)"),
            disputed_items=[{k: d[k] for k in ("label", "amount", "clause_id",
                                               "because")}
                            for d in audited["disputed_items"]])
    except FactSheetError as exc:
        raise BadRequest(str(exc)) from exc
    elig = check_eligibility(_facts(payload, sheet.disputed))
    sheet = with_dates(sheet, filing_deadline=elig.filing_deadline,
                       ombudsman_open_from=elig.open_from)
    return sheet, elig


def export_letter(payload: dict) -> dict:
    """The drafted letter as a .docx or .pdf file (A5 step 1).

    Takes the same request as `/api/appeal/letter` plus `format`. The server
    drafts the letter again from the engine trace rather than accepting letter
    text on trust, so the file carries the same checked figures as the screen.

    `edited_text` is the exception: the user may edit the draft, and it is
    their letter. Their text is exported as written, and the fact lock's
    findings on it are returned with the file, so a figure that is not in the
    fact sheet is named before the letter is sent.

    The file is returned base64-encoded in JSON and is not stored.
    """
    import base64

    from bima.appeal import export, factlock

    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")
    fmt = str(payload.get("format") or "").lower()
    if fmt not in export.FORMATS:
        raise BadRequest(
            f"format must be one of {sorted(export.FORMATS)}, got {fmt!r}")

    request = {k: v for k, v in payload.items()
               if k not in ("format", "edited_text")}
    drafted = letter(request, with_estimates=False)
    text = drafted["letter"]["text"]
    source = drafted["letter"]["source"]
    violations: list[dict] = list(drafted["letter"]["violations_after"])

    edited = payload.get("edited_text")
    if isinstance(edited, str) and edited.strip() and edited != text:
        sheet, elig = _sheet_and_eligibility(request)
        checked, extra = letters.lock_inputs(sheet, elig)
        found = factlock.verify(edited, checked, extra_rules=extra)
        text, source = edited, "edited by you"
        violations = [v.as_dict() for v in found]

    unsupported: list[str] = []
    font = None
    if fmt == "docx":
        data = export.to_docx(text)
    else:
        data, unsupported = export.to_pdf(text)
        font = export.pdf_font()

    stem = "".join(
        c if c.isalnum() else "-"
        for c in f"{drafted['kind']}-letter-{drafted['fact_sheet']['claim_id']}"
    ).strip("-").lower()
    return {
        "filename": f"{stem}.{fmt}",
        "mime": export.FORMATS[fmt],
        "content_base64": base64.b64encode(data).decode("ascii"),
        "bytes": len(data),
        "kind": drafted["kind"],
        "letter_source": source,
        "violations": violations,
        "unsupported_characters": unsupported,
        "pdf_font": font,
        "note": (("The PDF uses a built-in font that cannot print some "
                  "characters in this letter; use the Word file instead."
                  if not font["embedded"] else
                  "Some characters in this letter are in neither embedded "
                  "font and print as a replacement mark; use the Word file "
                  "instead.")
                 if unsupported else ""),
        "disclaimer": letters.DISCLAIMER,
    }


def _model_client() -> tuple[object | None, str]:
    """The drafting client, or None with the reason left to the caller.

    Kept separate so the endpoint stays readable and so a missing key is a
    template fallback rather than a 500: the letter still gets written.

    With an Anthropic key, the live letter client (L8(a), `bima.appeal.live`:
    the pre-registered cheapest passing model, ledgered under A4A5_claims and
    cached). Without one, a provider that can complete, if any; else none.
    """
    if SETTINGS.online and SETTINGS.anthropic_key:
        from bima.appeal.live import LetterClient
        client = LetterClient(api_key=SETTINGS.anthropic_key)
        return client, client.model
    provider = PROVIDER
    model = getattr(provider, "model", "") or ""
    if hasattr(provider, "complete"):
        return provider, model
    return None, ""
