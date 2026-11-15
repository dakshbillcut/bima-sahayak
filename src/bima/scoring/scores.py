"""The two scores, computed exactly as `docs/SCORES.md` fixes them.

Clarity and coverage are kept separate and never merged. A wording can be
clearly drafted and stingy, or generous and unreadable; one number hides that.

Every weight, cap and default here is read from `docs/SCORES.md`, which was
committed before any score was computed. If a number in this file disagrees
with that document, the document is right and this file is a bug.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from ..api.adjudication import build_policy
from ..api.estimate import BILL_SHAPE, TIER_MULTIPLIER
from ..engine.claims import adjudicate
from ..parsing.dispute_signals import analyse
from ..schemas.claim import ChargeHead, ClaimInput, ClaimLine
from ..schemas.policy_spec import PolicySpec
from .basket import (
    BASKET,
    CITY_TIER,
    POLICY_INCEPTION,
    SUM_INSURED,
    BasketClaim,
)

ROOT = Path(__file__).resolve().parents[3]

# ---------------------------------------------------------------- clarity
# Weights from SCORES.md §1. Changing one here without changing the document
# is a bug; changing both is a commit that recomputes every score.

PENALTY = {
    "discretion_per_kind": 8.0, "discretion_cap": 24.0,
    "duplicated_standard": 10.0, "duplicated_cap": 10.0,
    "undefined_per_term": 0.25, "undefined_cap": 20.0,
    "dangling_each": 4.0, "dangling_cap": 16.0,
    "deep_chain_each": 2.0, "deep_chain_cap": 10.0,
    "no_definitions": 20.0,
}

#: A detector contributes only if its measured precision clears this.
PRECISION_FLOOR = 0.80


@dataclass
class ClarityScore:
    score: float
    penalties: dict[str, float] = field(default_factory=dict)
    excluded_detectors: list[str] = field(default_factory=list)
    findings: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"score": round(self.score, 1), "penalties": self.penalties,
                "excluded_detectors": self.excluded_detectors,
                "findings": self.findings}


def load_precision() -> dict[str, dict]:
    """Which detectors are eligible, read from the precision report's data.

    Read rather than hard-coded, so a detector cannot quietly start counting
    toward scores without a check having been run and recorded.
    """
    path = ROOT / "results" / "v1_detector_precision.json"
    if not path.exists():
        return {}
    body = json.loads(path.read_text(encoding="utf-8"))
    return {d["detector"]: d for d in body.get("detectors", [])}


def clarity(text: str, path: str, standard_titles: dict[str, str],
            precision: dict[str, dict] | None = None) -> ClarityScore:
    """Penalties from the validated detectors. Starts at 100."""
    precision = precision if precision is not None else load_precision()
    sig = analyse(text, path, standard_titles)

    def eligible(detector: str) -> bool:
        entry = precision.get(detector)
        return bool(entry and entry.get("precision", 0) >= PRECISION_FLOOR)

    penalties: dict[str, float] = {}
    excluded: list[str] = []
    words = max(len(text.split()), 1)

    # D2 — discretionary language, per distinct formulation.
    if eligible("D2"):
        kinds = len(sig.discretion_by_kind or {})
        penalties["D2 discretionary language"] = min(
            kinds * PENALTY["discretion_per_kind"], PENALTY["discretion_cap"])
    elif "D2" in (precision or {}):
        excluded.append("D2")

    # D4 — a standard exclusion restated without its code. Binary.
    if eligible("D4"):
        penalties["D4 standard exclusion without its code"] = (
            PENALTY["duplicated_standard"] if sig.duplicated_standard else 0.0)
    elif "D4" in (precision or {}):
        excluded.append("D4")

    # D1 — undefined terms, normalised per 10,000 words.
    if eligible("D1"):
        per_10k = sig.undefined_terms / (words / 10_000) if words else 0
        penalties["D1 undefined terms"] = min(
            per_10k * PENALTY["undefined_per_term"], PENALTY["undefined_cap"])
    elif "D1" in (precision or {}):
        excluded.append("D1")

    # D3 — dangling references and deep chains.
    if eligible("D3"):
        penalties["D3 dangling references"] = min(
            sig.dangling_references * PENALTY["dangling_each"],
            PENALTY["dangling_cap"])
        penalties["D3 deep reference chains"] = min(
            sig.deep_chains * PENALTY["deep_chain_each"],
            PENALTY["deep_chain_cap"])
    elif "D3" in (precision or {}):
        excluded.append("D3")

    # Structural, not a detector finding.
    penalties["no definitions section"] = (
        0.0 if sig.has_definitions_section else PENALTY["no_definitions"])

    score = max(0.0, 100.0 - sum(penalties.values()))
    return ClarityScore(
        score=score, penalties={k: round(v, 2) for k, v in penalties.items()},
        excluded_detectors=excluded,
        findings={
            "discretion_by_kind": sig.discretion_by_kind,
            "undefined_terms": sig.undefined_terms,
            "undefined_examples": sig.undefined_examples[:6],
            "dangling_references": sig.dangling_references,
            "deep_chains": sig.deep_chains,
            "standard_codes_cited": sig.standard_codes_cited,
            "duplicated_standard": sig.duplicated_standard[:6],
            "has_definitions_section": sig.has_definitions_section,
            "chars": sig.chars,
        })


# --------------------------------------------------------------- coverage

@dataclass
class CoverageScore:
    score: float | None
    reason: str = ""
    defaults_used: list[str] = field(default_factory=list)
    claims: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"score": None if self.score is None else round(self.score, 1),
                "reason": self.reason, "defaults_used": self.defaults_used,
                "n_defaults": len(self.defaults_used), "claims": self.claims}


def _states_room_rule(spec: PolicySpec) -> bool:
    """A room-rent rule is the gate. Without it the largest single driver of
    Indian health settlements is unknown, and any coverage score would be
    fiction rather than a measurement (SCORES.md §2)."""
    rr = spec.room_rent
    if rr is None:
        return False
    normal = getattr(rr, "normal_room", None)
    return bool(normal is not None and not normal.is_missing)


def _policy_dict(spec: PolicySpec) -> tuple[dict, list[str]]:
    """Spec → the engine's policy dict, applying SCORES.md §4 defaults and
    recording every default applied."""
    defaults: list[str] = []

    rr = spec.room_rent.normal_room
    cap_pct = Decimal("1")
    if rr is not None and not rr.is_missing:
        limit = rr.value
        pct = getattr(limit, "percent", None)
        if pct:
            cap_pct = Decimal(str(pct))
        else:
            amount = getattr(limit, "amount", None)
            if amount:
                cap_pct = (Decimal(str(amount)) / SUM_INSURED * 100)
            else:
                cap_pct = Decimal("1")
                defaults.append("room cap shape not usable; assumed 1% of SI")

    copay = Decimal(0)
    if spec.co_pay is not None and not spec.co_pay.is_missing:
        copay = Decimal(str(getattr(spec.co_pay.value, "percent", 0) or 0))
    else:
        defaults.append("co-pay not stated; assumed none")

    deductible = Decimal(0)
    if spec.deductible is None or spec.deductible.is_missing:
        defaults.append("deductible not stated; assumed none")

    prop = spec.room_rent.proportionate_deduction_applies
    if prop is not None and not prop.is_missing:
        proportionate = bool(prop.value)
    else:
        proportionate = True
        defaults.append("proportionate deduction not stated; assumed it applies")

    exempt = spec.room_rent.proportionate_deduction_excluded_heads
    if exempt is not None and not exempt.is_missing and exempt.value:
        heads = {str(h).lower() for h in exempt.value}
    else:
        heads = set()
        defaults.append("exempt heads not stated; assumed none exempt")

    return {
        "sum_insured": float(SUM_INSURED),
        "room_cap_pct": float(cap_pct),
        "copay_pct": float(copay),
        "deductible": float(deductible),
        "proportionate": proportionate,
        "exclude_pharmacy": "pharmacy" in heads,
        "exclude_consumables": "consumables" in heads,
        "exclude_implant": "implant" in heads,
    }, defaults


def _claim_for(policy: dict, c: BasketClaim) -> ClaimInput:
    cost = (c.cost * TIER_MULTIPLIER[CITY_TIER]).quantize(Decimal("1"))
    # The same room rate for every policy. Scaling it to each policy's own
    # entitlement meant a stingy policy was scored on a cheaper hospital stay,
    # so a tighter cap scored better. See docs/SCORES.md §3, amendment of
    # 14 October 2026.
    room_rate = c.room_rate

    inception = date.fromisoformat(POLICY_INCEPTION)
    months = c.months_in if c.months_in is not None else 48
    admission = inception + timedelta(days=int(months * 30.44))

    lines = [ClaimLine(line_id="L000",
                       description=f"Room rent ({c.days} day(s))",
                       head=ChargeHead.ROOM, amount=room_rate * c.days)]
    for i, (head, share, label) in enumerate(BILL_SHAPE, start=1):
        amount = (cost * share).quantize(Decimal("1"))
        if amount > 0:
            lines.append(ClaimLine(line_id=f"L{i:03d}", description=label,
                                   head=ChargeHead(head), amount=amount))

    return ClaimInput(
        claim_id=c.key, policy_inception=inception,
        admission_date=admission,
        discharge_date=admission + timedelta(days=c.days),
        diagnosis=c.name, is_pre_existing=c.is_pre_existing,
        is_accident=c.is_accident,
        icu_days=(c.days if c.is_icu else 0),
        room_category_occupied=("ICU" if c.is_icu else "Standard"),
        room_rate_charged=room_rate, lines=lines)


def coverage(spec: PolicySpec, basket: list[BasketClaim] | None = None
             ) -> CoverageScore:
    if not _states_room_rule(spec):
        return CoverageScore(
            None,
            reason=("coverage not available — the document does not state a "
                    "room rent rule, which is the largest single driver of "
                    "an Indian health settlement"))

    policy_dict, defaults = _policy_dict(spec)
    engine_spec = build_policy(policy_dict)
    # The policy's own exclusions (owner's decision, 16 November 2026; before
    # it every scored policy had an empty list, reports/A0_engine_fixes.md
    # §5). Its maternity waiting period goes with them: that is what lifts
    # Excl18 on a policy that covers maternity once the wait is served.
    if spec.exclusions is not None and not spec.exclusions.is_missing:
        engine_spec.exclusions = spec.exclusions.model_copy(deep=True)
    maternity = [w for w in (spec.waiting_periods.value or [])
                 if w.kind == "maternity"]
    if maternity:
        engine_spec.waiting_periods.value = [
            *engine_spec.waiting_periods.value,
            *(w.model_copy() for w in maternity)]

    rows, shares = [], []
    for c in (basket or BASKET):
        claim = _claim_for(policy_dict, c)
        adj = adjudicate(engine_spec, claim)
        gross = float(adj.gross_amount)
        payable = float(adj.payable_amount)
        share = (payable / gross) if gross else 0.0
        shares.append(share)
        rows.append({
            "key": c.key, "name": c.name, "tests": c.tests,
            "bill": round(gross, 2), "policy_pays": round(payable, 2),
            "you_pay": round(gross - payable, 2),
            "share_paid": round(share, 4),
            "outcome": adj.outcome.value,
            "repudiated": bool(adj.repudiation_grounds),
            "grounds": list(adj.repudiation_grounds),
        })

    return CoverageScore(
        score=100.0 * (sum(shares) / len(shares)) if shares else None,
        defaults_used=defaults, claims=rows)


ON_SCREEN = (
    "These scores describe the wording and the money paid on a standard set of "
    "claims. They are not a recommendation to buy or not buy a policy.")
