"""Bima Sahayak — local interactive prototype.

Runs the *real* deterministic claims engine and the *real* verification gate.
Nothing here re-implements or approximates them: every number on the page comes
from `bima.engine.claims.adjudicate` and `bima.eval.gate.gate`, the same
functions the experiments use.

    python prototype/app.py          # then open http://127.0.0.1:8000

Standard library only, so it starts on any machine that can import the project.
"""
from __future__ import annotations

import contextlib
import json
import sys
import webbrowser
from datetime import date
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate, check_admissibility  # noqa: E402
from bima.eval.gate import gate  # noqa: E402
from bima.reference.non_payable import match as match_non_payable  # noqa: E402
from bima.schemas.build import absent, sourced  # noqa: E402
from bima.schemas.claim import ChargeHead, ClaimInput, ClaimLine  # noqa: E402
from bima.schemas.policy_spec import (  # noqa: E402
    ClaimsProcedure,
    CoPay,
    Limit,
    LimitBasis,
    Money,
    PolicySpec,
    RoomRentRule,
    WaitingPeriod,
)

HERE = Path(__file__).resolve().parent
DOC = "prototype_cis"

#: Charge heads offered in the UI, with the label the bill would print.
HEADS = {
    "room": ChargeHead.ROOM,
    "doctor": ChargeHead.DOCTOR,
    "ot": ChargeHead.OT,
    "investigation": ChargeHead.INVESTIGATION,
    "nursing": ChargeHead.NURSING,
    "pharmacy": ChargeHead.PHARMACY,
    "implant": ChargeHead.IMPLANT,
    "consumables": ChargeHead.CONSUMABLES,
    "other": ChargeHead.OTHER,
}


def build_policy(p: dict) -> PolicySpec:
    """The policy, from the dials on the page.

    Shaped like a real Customer Information Sheet: every field that an
    extractor would have to find carries its own provenance, and the ones a CIS
    routinely omits are `absent()` rather than silently zero. That distinction
    is load-bearing — treating an unknown sum insured as 0 over-deducted on 87%
    of real specs once (silent bug 10).
    """
    si = Decimal(str(p["sum_insured"]))
    excluded = [h for h in ("pharmacy", "consumables", "implant")
                if p.get(f"exclude_{h}", True)]
    return PolicySpec(
        insurer="Demo General Insurance",
        product_name="Demo Health Optima",
        uin="DEMOHLIP24001V012425",
        doc_id=DOC,
        source_kind="cis",
        sum_insured=sourced(Money(amount=si), doc_id=DOC, page=2,
                            clause_id="CIS.3",
                            quote=f"Sum Insured: Rs. {si:,.0f}"),
        cumulative_bonus_pct=absent(),
        restoration_available=sourced(True, doc_id=DOC, page=2,
                                      clause_id="CIS.9", quote="Restoration: Yes"),
        deductible=(
            sourced(Money(amount=Decimal(str(p["deductible"]))), doc_id=DOC,
                    page=2, clause_id="CIS.4",
                    quote=f"Deductible: Rs. {Decimal(str(p['deductible'])):,.0f}")
            if float(p.get("deductible") or 0) > 0 else absent()),
        co_pay=(
            sourced(CoPay(percent=Decimal(str(p["copay_pct"]))), doc_id=DOC,
                    page=2, clause_id="CIS.6",
                    quote=f"Co-payment: {p['copay_pct']}% on every claim")
            if float(p.get("copay_pct") or 0) > 0 else absent()),
        room_rent=RoomRentRule(
            normal_room=sourced(
                Limit(basis=LimitBasis.PCT_SUM_INSURED,
                      percent=Decimal(str(p["room_cap_pct"])), per="day"),
                doc_id=DOC, page=3, clause_id="CIS.5",
                quote=f"Room Rent: {p['room_cap_pct']}% of Sum Insured per day",
            ),
            icu=sourced(
                Limit(basis=LimitBasis.PCT_SUM_INSURED,
                      percent=Decimal(str(p["room_cap_pct"])) * 2, per="day"),
                doc_id=DOC, page=3, clause_id="CIS.5", quote="ICU: twice the above",
            ),
            room_category=sourced("Single Private AC Room", doc_id=DOC, page=3,
                                  clause_id="CIS.5", quote="Single Private AC Room"),
            proportionate_deduction_applies=sourced(
                bool(p.get("proportionate", True)), doc_id=DOC, page=3,
                clause_id="4.3",
                quote=("If the Insured occupies a room with rent higher than the "
                       "eligible limit, all associated medical expenses shall be "
                       "payable in the proportion of the eligible room rent to "
                       "the room rent actually charged."),
            ),
            proportionate_deduction_excluded_heads=sourced(
                excluded, doc_id=DOC, page=3, clause_id="4.3",
                quote=("Cost of " + ", ".join(excluded) + " shall be excluded "
                       "from proportionate deduction." if excluded
                       else "No head is excluded from proportionate deduction."),
            ),
        ),
        sub_limits=sourced([], doc_id=DOC, page=4, quote="No disease-wise sub-limits"),
        pre_hospitalisation_days=sourced(30, doc_id=DOC, page=2, quote="30 days"),
        post_hospitalisation_days=sourced(60, doc_id=DOC, page=2, quote="60 days"),
        day_care_covered=sourced(True, doc_id=DOC, page=2, quote="Covered"),
        ayush_covered=absent(),
        domiciliary_covered=absent(),
        waiting_periods=sourced(
            [
                WaitingPeriod(kind="initial", months=1, exclusion_code="Excl03"),
                WaitingPeriod(kind="ped", months=36, exclusion_code="Excl01"),
                WaitingPeriod(kind="specific_disease", months=24,
                              applies_to=["Cataract", "Hernia", "Hysterectomy"],
                              exclusion_code="Excl02"),
            ],
            doc_id=DOC, page=5, clause_id="CIS.7", quote="Waiting periods as stated",
        ),
        exclusions=sourced([], doc_id=DOC, page=6,
                           quote="Standard exclusions Excl01-Excl18"),
        claims_procedure=ClaimsProcedure(
            cashless_preauth_hours=sourced(48, doc_id=DOC, page=7, quote="48 hours"),
            emergency_intimation_hours=sourced(24, doc_id=DOC, page=7, quote="24 hours"),
            planned_intimation_hours=sourced(48, doc_id=DOC, page=7, quote="48 hours"),
            document_submission_days=sourced(15, doc_id=DOC, page=7, quote="15 days"),
        ),
    )


def build_claim(c: dict) -> ClaimInput:
    """The bill. Non-payable status is resolved from the IRDAI table, never
    hand-declared — the same path the annotation pipeline uses."""
    lines: list[ClaimLine] = []
    for i, row in enumerate(c["lines"]):
        amount = Decimal(str(row["amount"]))
        if amount <= 0:
            continue
        head = HEADS.get(row["head"], ChargeHead.OTHER)
        hit = match_non_payable(row["description"])
        lines.append(ClaimLine(
            line_id=f"L{i:03d}",
            description=row["description"],
            head=head,
            amount=amount,
            is_non_payable=bool(hit),
            non_payable_reason=(hit.reason if hit else None),
        ))
    admission = date.fromisoformat(c["admission_date"])
    discharge = date.fromisoformat(c["discharge_date"])
    stay = max((discharge - admission).days, 1)
    return ClaimInput(
        claim_id="PROTO-0001",
        # First-ever inception, not this renewal: the waiting periods are
        # measured from here, which is why the PED scenario repudiates.
        policy_inception=date.fromisoformat(
            c.get("policy_inception") or "2020-04-01"),
        admission_date=admission,
        discharge_date=discharge,
        diagnosis=c.get("diagnosis") or "Acute appendicitis",
        is_pre_existing=bool(c.get("is_pre_existing")),
        icu_days=(stay if c.get("is_icu") else 0),
        room_category_occupied=c.get("room_occupied") or "Deluxe Room",
        room_rate_charged=Decimal(str(c["room_charged_per_day"])),
        lines=lines,
    )


def run(payload: dict) -> dict:
    spec = build_policy(payload["policy"])
    claim = build_claim(payload["claim"])
    adj = adjudicate(spec, claim)

    # The gate runs on the interval and the per-head bounds only: `lines=None`.
    #
    # Line-item reconciliation is the stronger check, but it needs the
    # *generator's own* per-head working. The engine does not publish one, and
    # an earlier version of this file invented an allocation by splitting the
    # payable across heads in proportion to billed. That put 22,724 on the room
    # head against a 20,000 cap and made the gate flag the engine's own answer —
    # a false alarm manufactured entirely by the presentation layer. Feeding a
    # verifier invented working is precisely the error the gate exists to catch,
    # so it is not done here.
    grounds = check_admissibility(spec, claim)

    candidate = payload.get("candidate")
    checked = (Decimal(str(candidate)) if candidate not in (None, "")
               else adj.payable_amount)
    g = gate(spec, claim, checked)
    g_engine = gate(spec, claim, adj.payable_amount)

    return {
        "outcome": adj.outcome.value,
        "gross": float(adj.gross_amount),
        "admissible": float(adj.admissible_amount),
        "payable": float(adj.payable_amount),
        "total_deducted": float(adj.total_deducted),
        "steps": [
            {"label": s.label, "amount": float(s.amount),
             "running_total": float(s.running_total),
             "clause_id": s.clause_id, "rule": s.rule_id,
             "because": s.explanation}
            for s in adj.steps
        ],
        "repudiation_grounds": list(adj.repudiation_grounds),
        "warnings": list(adj.warnings),
        "lines": [
            {"description": line.description, "head": line.head.value,
             "amount": float(line.amount), "non_payable": line.is_non_payable,
             "reason": line.non_payable_reason}
            for line in claim.lines
        ],
        "explain": adj.explain(),
        "gate": {
            "checked": float(checked),
            "is_engine_answer": candidate in (None, ""),
            "flagged": g.flagged,
            "violations": list(g.violations),
            "p_lo": float(g.p_lo) if g.p_lo is not None else None,
            "p_hi": float(g.p_hi) if g.p_hi is not None else None,
            "relative_width": g.relative_width,
            "engine_answer_flagged": g_engine.flagged,
            "engine_violations": list(g_engine.violations),
            "repudiated": bool(grounds),
            "grounds": list(grounds),
        },
        "eligible_room_per_day": float(
            Decimal(str(payload["policy"]["sum_insured"]))
            * Decimal(str(payload["policy"]["room_cap_pct"])) / 100),
    }


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            self._send(200, (HERE / "index.html").read_bytes(),
                       "text/html; charset=utf-8")
        elif path == "/api/scenarios":
            self._send(200, (HERE / "scenarios.json").read_bytes(),
                       "application/json")
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/api/adjudicate":
            self._send(404, b"not found", "text/plain")
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
            body = json.dumps(run(payload)).encode()
            self._send(200, body, "application/json")
        except Exception as exc:  # surfaced in the UI, never swallowed
            import traceback
            body = json.dumps({
                "error": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc()[-2000:],
            }).encode()
            self._send(500, body, "application/json")

    def log_message(self, fmt: str, *args) -> None:
        return  # the console stays readable


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    url = f"http://127.0.0.1:{port}"
    print("  Bima Sahayak — interactive prototype")
    print("  " + "-" * 52)
    print("  Engine : bima.engine.claims.adjudicate  (real)")
    print("  Gate   : bima.eval.gate.gate            (real)")
    print(f"\n  Open {url}")
    print("  Ctrl-C to stop.\n")
    with contextlib.suppress(Exception):
        webbrowser.open(url)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
