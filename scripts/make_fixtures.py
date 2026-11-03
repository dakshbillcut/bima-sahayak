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
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(f"  {path.relative_to(ROOT)}  ({path.stat().st_size:,} bytes)")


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
            "room_rate_charged": 18000, "length_of_stay_days": 6,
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
                   indent=2, default=str) + "\n", encoding="utf-8")
    print(f"\n  {len(SCENARIOS) + 2} fixtures + provenance -> web/fixtures/")


if __name__ == "__main__":
    main()
