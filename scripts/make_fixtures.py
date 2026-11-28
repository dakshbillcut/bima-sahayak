"""Record every endpoint's real response into `web/fixtures/`.

Two jobs:

1. **`npm run dev:fixtures`** serves these with no backend, so the owner can
   redesign the UI without Python running.
2. **The contract test** (`tests/test_api_contract.py`) checks that every live
   response still has the shape its fixture has, so a redesign cannot silently
   drift from the API, and an API change cannot silently break the redesign.

Run after any change to a response shape, and commit the result:

    python scripts/make_fixtures.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.router import dispatch  # noqa: E402
from bima.runprov import stamp  # noqa: E402

OUT = ROOT / "web" / "fixtures"
SCENARIOS = json.loads(
    (ROOT / "prototype" / "scenarios.json").read_text(encoding="utf-8"))


def write(name: str, body: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.json"
    # LF always: .gitattributes stores LF, and the platform default on Windows
    # made every fixture show as modified after each run.
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8",
                    newline="\n")
    print(f"  {path.relative_to(ROOT)}  ({path.stat().st_size:,} bytes)")


#: A1's demo policy: Care Heart, whose room rent, waiting periods and
#: pre-hospitalisation days are all read and cited (DEMO_SCRIPT.md, Ask).
ASSISTANT_POLICY = {"doc_id": "c7129fd19a356f30"}


def assistant_requests() -> dict[str, tuple[str, dict]]:
    """A1: the explainer requests the fixtures are recorded from."""
    ask = "/api/assistant/ask"
    return {
        "assistant_ask": (ask, {"policy": ASSISTANT_POLICY,
                                "question": "What is the room rent limit?"}),
        "assistant_ask_hi": (ask, {"policy": ASSISTANT_POLICY,
                                   "question": "प्रतीक्षा अवधि कितनी है?"}),
        "assistant_ask_define": (ask, {"policy": ASSISTANT_POLICY,
                                       "question": "What does co-payment mean?"}),
        "assistant_ask_abstain": (ask, {"policy": ASSISTANT_POLICY,
                                        "question": "Does it cover space travel?"}),
        # A typed scenario question with the bill, days and sum insured runs
        # the engine (28 Nov, after the A1 v2 test's P7); dated like the form.
        "assistant_ask_scenario": (ask, {
            "policy": ASSISTANT_POLICY, "today": ADVISOR_TODAY,
            "question": "My bill is ₹2,00,000 for 4 days in a ₹8,000 a day room and my sum "
                        "insured is ₹5,00,000. How much will I pay?"}),
        # The form sends the total bill, room included (owner decision 28 Nov):
        # ₹2,32,000 is ₹2,00,000 of treatment and 4 days at ₹8,000.
        "assistant_scenario": ("/api/assistant/scenario", {
            "policy": ASSISTANT_POLICY, "bill_total": 232000, "sum_insured": 500000,
            # Dated, or each run rewrites the fixture with the clock's date.
            "days": 4, "room_rate": 8000, "today": ADVISOR_TODAY}),
    }


#: A7's demo answers (DEMO_SCRIPT.md, A7). The illustration is synthetic; the
#: income and the term premium are example inputs a user would type, not
#: anyone's data and not a quote.
ULIP_DEMO_ASSUMPTIONS = {"income": 800000, "told_guaranteed": True, "told_deposit": False}


def ulip_requests() -> dict[str, tuple[str, dict]]:
    """{fixture name: (path, request)} for A7. The analyse requests are built
    from the parse response, as the screen does it."""
    status, ex = dispatch("POST", "/api/ulip/example", {})
    assert status == 200, ex
    status, parsed = dispatch("POST", "/api/ulip/parse", {"text": ex["ulip_text"]})
    assert status == 200, parsed
    ill = parsed["illustration"]
    return {
        "ulip_example": ("/api/ulip/example", {}),
        "ulip_parse": ("/api/ulip/parse", {"text": ex["ulip_text"]}),
        "ulip_analyse": ("/api/ulip/analyse", {"illustration": ill, "confirmed": True,
                                                "assumptions": ULIP_DEMO_ASSUMPTIONS}),
        "ulip_analyse_term": ("/api/ulip/analyse", {
            "illustration": ill, "confirmed": True,
            "assumptions": {**ULIP_DEMO_ASSUMPTIONS, "term_premium": 10000}}),
        "ulip_analyse_endowment": ("/api/ulip/analyse", {"illustration": ex["endowment"]}),
        "ulip_products": ("/api/ulip/products", {"query": "wealth", "limit": 5}),
    }


#: A1 advisor: the demo household (DEMO_SCRIPT.md, "Find a policy"). A fixed
#: date, so the waiting-period dates in the fixtures do not move.
ADVISOR_TODAY = "2026-11-27"
ADVISOR_PROFILE = {
    "members": [{"age": 38, "sex": "male", "relation": "self"},
                {"age": 36, "sex": "female", "relation": "spouse"}],
    "sum_insured": 500000, "plans_child": True,
    "current_policy": {"doc_id": "c7129fd19a356f30", "continuous_months": 30,
                       "sum_insured": 300000, "renewal_date": "2027-03-01"}}
#: The fixture keeps this many listed and excluded policies (the full report
#: lists all 110; the UI needs the shape, not the volume).
ADVISOR_FIXTURE_ROWS = 8


def advisor_requests() -> dict[str, tuple[str, dict]]:
    """A1 step 2 and 3: the fit report and four conversation turns, offline."""
    turn = "/api/assistant/turn"
    return {
        "advisor_fit": ("/api/advisor/fit", {"profile": ADVISOR_PROFILE,
                                             "today": ADVISOR_TODAY}),
        "assistant_turn": (turn, {"message": "Which health policy should we look at? "
                                             "I am 34 and my wife is 32.",
                                  "today": ADVISOR_TODAY}),
        "assistant_turn_fit": (turn, {"message": "show me the policies",
                                      "profile": ADVISOR_PROFILE, "today": ADVISOR_TODAY}),
        "assistant_turn_hi": (turn, {"message": "मेरे पापा की उम्र चौंसठ साल है, पाँच लाख का "
                                                "कवर चाहिए", "today": ADVISOR_TODAY}),
        "assistant_turn_explain": (turn, {"message": "What is the room rent limit?",
                                          "policy": ASSISTANT_POLICY,
                                          "today": ADVISOR_TODAY}),
    }


def trim_advisor(body: dict) -> dict:
    """The fit report with its policy lists cut to ADVISOR_FIXTURE_ROWS."""
    if body.get("policies"):
        body["policies"] = body["policies"][:ADVISOR_FIXTURE_ROWS]
    if body.get("not_eligible"):
        body["not_eligible"] = body["not_eligible"][:ADVISOR_FIXTURE_ROWS]
    return body


PORTFOLIO_DEMO = ROOT / "prototype" / "portfolio_demo.json"


def portfolio_requests() -> dict[str, tuple[str, dict]]:
    """A6 "My policies": the synthetic demo household (DEMO_SCRIPT.md, A6)."""
    demo = json.loads(PORTFOLIO_DEMO.read_text(encoding="utf-8"))
    return {
        "portfolio_example": ("/api/portfolio/example", {}),
        "portfolio_read": ("/api/portfolio/read",
                           {"text": demo["documents"]["health_schedule"]}),
        "portfolio_read_life": ("/api/portfolio/read",
                                {"text": demo["documents"]["life_schedule"]}),
        "portfolio_check": ("/api/portfolio/check", demo["request"]),
    }


MYPOLICY_DEMO = ROOT / "prototype" / "mypolicy_demo.json"


def mypolicy_requests() -> dict[str, tuple[str, dict]]:
    """{fixture name: (path, request)} for the A2 worked example.

    The estimate uses the hospital's written estimate, so its request is built
    from the hospital-estimate response, exactly as the screen does it.
    """
    demo = json.loads(MYPOLICY_DEMO.read_text(encoding="utf-8"))
    status, parsed = dispatch("POST", "/api/mypolicy/hospital-estimate",
                              {"text": demo["hospital_estimate_text"]})
    assert status == 200, parsed
    base = {"policy": demo["policy"], "schedule_text": demo["schedule_text"],
            "personal": demo["personal"],
            "admission": {**demo["admission"], "lines": parsed["lines"]}}
    pre = demo["preauth"]
    # The procedure picker: the first "hernia" row of the published schedules,
    # in place of the hospital's estimate, exactly as /api/procedures returns it.
    status, procs = dispatch("POST", "/api/procedures", {"query": "hernia", "limit": 5})
    assert status == 200 and procs["results"], procs
    hit = procs["results"][0]
    picked = {"policy": demo["policy"], "schedule_text": demo["schedule_text"],
              "personal": demo["personal"],
              "admission": {**demo["admission"], "procedure_name": hit["name"],
                            "procedure_code": hit["code"],
                            "procedure_source": hit["source"],
                            "procedure_cost": hit["cost"]}}
    return {
        "mypolicy_library": ("/api/mypolicy/library",
                             {"query": demo["library_query"]}),
        "mypolicy_schedule": ("/api/mypolicy/schedule",
                              {"text": demo["schedule_text"]}),
        "mypolicy_hospital_estimate": ("/api/mypolicy/hospital-estimate",
                                       {"text": demo["hospital_estimate_text"]}),
        "mypolicy_estimate": ("/api/mypolicy/estimate", base),
        # A second estimate with no schedule, so the fixtures show the
        # assumptions table populated: the UI has to render both states.
        "mypolicy_estimate_no_schedule": (
            "/api/mypolicy/estimate",
            {"policy": demo["policy"],
             "admission": {**demo["admission"], "lines": parsed["lines"],
                           "for_declared_condition": None, "member_age": None}}),
        "mypolicy_preauth": (
            "/api/mypolicy/preauth",
            {**base, "patient": pre["patient"],
             "admission": {**base["admission"],
                           "room_rate_per_day": pre["room_rate_per_day"],
                           "room_type": pre["room_type"]}}),
        "mypolicy_estimate_procedure": ("/api/mypolicy/estimate", picked),
    }


def mypolicy_fixtures() -> dict[str, dict]:
    out = {}
    for name, (path, request) in mypolicy_requests().items():
        status, body = dispatch("POST", path, request)
        assert status == 200, (name, body)
        out[name] = body
    return out


CLAIM_DEMO = ROOT / "prototype" / "claim_demo.json"


def claim_requests() -> dict[str, tuple[str, dict]]:
    """{fixture name: (path, request)} for the A4 worked example.

    The audit is built from what the two reading endpoints return, marked
    confirmed, which is the step the user performs on the screen.
    """
    demo = json.loads(CLAIM_DEMO.read_text(encoding="utf-8"))
    status, read = dispatch("POST", "/api/claim/bill", {"text": demo["bill_text"]})
    assert status == 200, read
    status, letter = dispatch("POST", "/api/claim/settlement",
                              {"text": demo["settlement_text"]})
    assert status == 200, letter
    base = {"policy": demo["policy"], "personal": demo["personal"],
            "bill": {**demo["bill"], "lines": read["lines"], "confirmed": True}}
    with_letter = {**base, "settlement": {**letter, "confirmed": True}}
    icu = demo["icu_example"]
    status, icu_read = dispatch("POST", "/api/claim/bill", {"text": icu["bill_text"]})
    assert status == 200, icu_read
    return {
        "claim_bill": ("/api/claim/bill", {"text": demo["bill_text"]}),
        "claim_settlement": ("/api/claim/settlement", {"text": demo["settlement_text"]}),
        # Two audits: the UI renders the screen before and after the insurer's
        # letter is added, and the two shapes differ (comparison is null).
        "claim_audit_no_letter": ("/api/claim/audit", base),
        "claim_audit": ("/api/claim/audit", with_letter),
        # An ICU-only stay, checked against the policy's ICU limit.
        "claim_audit_icu": ("/api/claim/audit",
                            {"policy": icu["policy"], "personal": icu["personal"],
                             "bill": {**icu["bill"], "lines": icu_read["lines"],
                                      "confirmed": True}}),
        # A5: the same request goes straight on to the appeal letter.
        "claim_appeal": ("/api/claim/appeal",
                         {**with_letter, "kind": "grievance",
                          "settlement_date": demo["today"]}),
        "claim_pack": ("/api/claim/pack",
                       {**with_letter, "who": demo["who"],
                        "documents_held": demo["documents_held"],
                        "today": demo["today"]}),
    }


def claim_fixtures() -> dict[str, dict]:
    out = {}
    for name, (path, request) in claim_requests().items():
        status, body = dispatch("POST", path, request)
        assert status == 200, (name, body)
        out[name] = body
    return out


def main() -> None:
    print("Recording fixtures from the live router\n")

    status, health = dispatch("GET", "/api/health")
    assert status == 200, health
    # The recorded capabilities are whatever this machine has. The UI must not
    # depend on them being any particular value, so fixture mode always reports
    # offline: that is the mode the demo is rehearsed in, and the harder case
    # for the UI to render.
    health["capabilities"]["mode"] = "offline"
    health["capabilities"]["llm"] = False
    health["capabilities"]["voice"] = False
    health["capabilities"]["explanations"] = "template"
    health["capabilities"]["reason"] = (
        "fixture mode: recorded responses, no backend running.")
    write("health", health)

    status, scen = dispatch("GET", "/api/scenarios")
    assert status == 200, scen
    write("scenarios", scen)

    status, langs = dispatch("GET", "/api/languages")
    assert status == 200, langs
    langs["available"] = False      # fixture mode is always offline
    write("languages", langs)

    for s in SCENARIOS:
        status, body = dispatch(
            "POST", "/api/adjudicate",
            {"policy": s["policy"], "claim": s["claim"]})
        assert status == 200, body
        write(f"adjudicate_{s['id']}", body)

    # V0: the pre-admission estimate.
    status, procs = dispatch("POST", "/api/procedures",
                             {"query": "cataract", "limit": 12})
    assert status == 200, procs
    write("procedures", procs)

    status, est = dispatch("POST", "/api/estimate", {
        "policy": {"sum_insured": 500000, "room_cap_pct": 1, "copay_pct": 10,
                   "deductible": 0, "proportionate": True,
                   "exclude_pharmacy": True, "exclude_consumables": True,
                   "exclude_implant": True},
        "procedure_cost": 150000, "procedure_name": "Appendicectomy",
        "city_tier": "tier1", "days": 4})
    assert status == 200, est
    write("estimate", est)

    # W2: the pre-authorisation pack.
    status, pre = dispatch("POST", "/api/preauth", {
        "policy": {"sum_insured": 500000, "room_cap_pct": 1, "copay_pct": 10,
                   "deductible": 0, "proportionate": True,
                   "exclude_pharmacy": True, "exclude_consumables": True,
                   "exclude_implant": True,
                   "insurer": "Demo General Insurance",
                   "policy_number": "DGI/2024/99887"},
        "patient": {"name": "A. Kumar", "card_id": "DGI-CARD-5521"},
        "admission": {"date": "2024-06-10", "days": 4,
                      "room_rate_per_day": 10000,
                      "room_type": "Above entitlement"},
        "procedure_cost": 150000, "procedure_name": "Appendicectomy"})
    assert status == 200, pre
    write("preauth", pre)

    # V2: the appeal screens. Two fixtures, because the eligibility panel is
    # useful on its own — a user who has not yet written to the insurer needs
    # that answer before any letter exists.
    appeal_request = {
        "policy": {"sum_insured": 500000, "room_cap_pct": 2, "copay_pct": 0,
                   "deductible": 0, "proportionate": True,
                   "exclude_consumables": True,
                   "insurer": "Demo General Insurance",
                   "policy_number": "DGI/2024/99887"},
        "claim": {"lines": [
            {"description": "Room rent, 6 days", "head": "room",
             "amount": 108000},
            {"description": "Surgery", "head": "procedure", "amount": 120000},
            {"description": "Consumables", "head": "consumables",
             "amount": 24000}],
            "room_charged_per_day": 18000,
            "admission_date": "2026-08-11",
            "discharge_date": "2026-08-17"},
        "insurer_paid": 96000,
        "insurer": "Demo General Insurance", "policy_no": "DGI/2024/99887",
        "settlement": "2026-09-02",
        "representation_sent": "2026-09-10", "insurer_reply": "rejected",
        "reply_received": "2026-09-20", "filing_on": "2026-10-22",
    }
    status, elig = dispatch("POST", "/api/appeal/eligibility",
                            {**appeal_request, "disputed_amount": 156000})
    assert status == 200, elig
    write("appeal_eligibility", elig)

    status, letter = dispatch("POST", "/api/appeal/letter",
                              {**appeal_request, "kind": "grievance"})
    assert status == 200, letter
    # The fixture must be a letter the fact lock passed, or the offline demo
    # would be showing the one thing this feature exists to prevent.
    assert not letter["letter"]["violations_before"], letter["letter"]
    write("appeal_letter", letter)

    # A5: the same letter as a Word file. The .docx bytes are reproducible
    # (fixed zip timestamps), so the fixture does not churn.
    status, exported = dispatch("POST", "/api/appeal/export",
                                {**appeal_request, "kind": "grievance",
                                 "format": "docx"})
    assert status == 200, exported
    assert not exported["violations"], exported["violations"]
    write("appeal_export", exported)

    # A3: terms to watch, on the claim example's policy (Star Net Plus).
    status, terms = dispatch("POST", "/api/terms",
                             {"policy": {"doc_id": "a8c45d23cf55f1c0"}})
    assert status == 200, terms
    write("terms", terms)

    # A1: the policy explainer, offline (template answers, every one locked).
    for name, (path, request) in assistant_requests().items():
        status, body = dispatch("POST", path, request)
        assert status == 200, body
        assert body["answer"]["lock"]["passed"], body["answer"]["lock"]
        write(name, body)

    # A7: ULIP and endowment true cost (synthetic illustrations).
    for name, (path, request) in ulip_requests().items():
        status, body = dispatch("POST", path, request)
        assert status == 200, (name, body)
        write(name, body)
    # A1: the advisor's fit report and conversation turns, offline.
    for name, (path, request) in advisor_requests().items():
        status, body = dispatch("POST", path, request)
        assert status == 200, body
        if "reply" in body:
            assert body["reply"]["lock"]["passed"], body["reply"]["lock"]
        write(name, trim_advisor(body) if name == "advisor_fit" else body)

    # A6: "My policies" on the synthetic demo household.
    for name, (path, request) in portfolio_requests().items():
        status, body = dispatch("POST", path, request)
        assert status == 200, (name, body)
        write(name, body)

    # V1: the policy scores.
    status, psum = dispatch("GET", "/api/policies/summary")
    assert status == 200, psum
    write("policies_summary", psum)

    status, plist = dispatch("POST", "/api/policies", {"sort": "clarity"})
    assert status == 200, plist
    # The full list is 133 rows; the fixture keeps a representative slice so
    # the UI can be redesigned without a 300 kB download.
    if plist.get("policies"):
        plist["policies"] = plist["policies"][:25]
        plist["count"] = len(plist["policies"])
    write("policies", plist)

    # A2: "My policy". One worked example, kept in prototype/ so the screen,
    # the contract tests and the demo script all use the same input.
    for name, body in mypolicy_fixtures().items():
        write(name, body)

    # A4: the claim understander and writer. Same arrangement.
    for name, body in claim_fixtures().items():
        write(name, body)

    # Track B's screens (W1, W4). Their handlers, registered by Track A.
    for name, path, body in (("scorecard", "/api/scorecard", {}),
                             ("porting_policies", "/api/porting/policies", {})):
        status, payload = dispatch("POST", path, body)
        if status == 200:
            write(name, payload)
        else:
            print(f"  (skipped {name}: HTTP {status})")

    (OUT / "_PROVENANCE.json").write_text(
        json.dumps({"_provenance": stamp(script=__file__, seed=None,
                                         inputs=[ROOT / "prototype" / "scenarios.json"]),
                    "note": "Regenerate with: python scripts/make_fixtures.py"},
                   indent=2, default=str) + "\n", encoding="utf-8", newline="\n")
    print(f"\n  {len(SCENARIOS) + 2} fixtures + provenance -> web/fixtures/")


if __name__ == "__main__":
    main()
