"""The figures DEMO_SCRIPT.md reads aloud for the screens that had no demo test:
V0 "Before admission", V1 "Policy scores", W1 "Insurer scorecard", W4
"Switching and porting", A3 "Terms to watch" and A1 "Ask about a policy".

Each request is the one the screen sends on its first view (or after the one
click the script names), so a figure here is the figure on screen. Through the
server-less router, like ``tests/test_demo_portfolio.py``; the rendered pages
are checked by ``tests/test_demo_smoke.py``.

Hand check of the V0 headline: at the entitlement (₹5,000 a day, 1% of
₹5,00,000) the bill is 1,50,000 + 4 x 5,000 = 1,70,000 and the 10% co-pay is
17,000. One category up (₹10,000 a day) the bill is 1,90,000; the script's
"₹61,175 extra" is 78,175 - 17,000.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from bima.api.router import dispatch

ROOT = Path(__file__).resolve().parents[1]


def post(path: str, body: dict) -> dict:
    status, out = dispatch("POST", path, body)
    assert status == 200, out
    return out


# --------------------------------------------------- V0 · Before admission

#: EstimateScreen.tsx's initial state, exactly as it posts on load.
V0_REQUEST = {
    "policy": {"sum_insured": 500000, "room_cap_pct": 1, "copay_pct": 10, "deductible": 0,
               "proportionate": True, "exclude_pharmacy": True,
               "exclude_consumables": True, "exclude_implant": True},
    "procedure_cost": 150000, "procedure_name": "Planned procedure", "procedure_source": "",
    "procedure_year": "", "city_tier": "tier1", "days": 4,
}


def test_v0_before_admission_figures():
    body = post("/api/estimate", V0_REQUEST)
    rows = {o["room"]: (o["bill"], o["policy_pays"], o["you_pay"]) for o in body["options"]}
    assert rows["At your entitlement"] == (170000, 153000, 17000)
    assert rows["One category up"] == (190000, 111825, 78175)
    assert rows["General ward"] == (160000, 144000, 16000)
    assert body["upgrade_cost"] == 61175
    up = next(o for o in body["options"] if o["room"] == "One category up")
    assert round(up["proportionate_deduction"]) == 45750
    steps = {s["label"]: (s["amount"], s["clause_id"]) for s in up["steps"]}
    assert steps["Room rent excess"] == (20000, "CIS.5")
    assert steps["Proportionate deduction"] == (45750, "4.3")


# ----------------------------------------------------- V1 · Policy scores

def test_v1_policy_scores_on_the_110():
    status, s = dispatch("GET", "/api/policies/summary")
    assert status == 200
    s = s["summary"]
    assert (s["n_specs"], s["n_clarity_scored"], s["n_coverage_scored"], s["n_no_room_rule"]) \
        == (110, 110, 32, 78)
    assert s["distinct_coverage_scores"] == 11
    assert s["coverage_range"] == [37.4, 80.0]
    rows = post("/api/policies", {"sort": "coverage"})["policies"]
    care_plus = next(p for p in rows if p["uin"] == "CHIHLIP22047V012122")
    assert care_plus["coverage"] == 71.6


# ------------------------------------------------- W1 · Insurer scorecard

@pytest.fixture(scope="module")
def health_cards() -> dict:
    status, body = dispatch("POST", "/api/scorecard", {"sector": "health"})
    if status == 503:
        pytest.skip("results/w1_scorecard.json is not built")
    assert status == 200, body
    assert body["order"] == "alphabetical (no ranking)"
    return {c["entity"]: c for c in body["insurers"]}


def test_w1_the_screen_opens_on_seven_standalone_health_insurers(health_cards):
    assert list(health_cards) == ["Aditya Birla Health", "Apollo Munich", "Care Health",
                                  "ManipalCigna", "Niva Bupa", "Reliance Health", "Star Health"]


def test_w1_star_health_figures(health_cards):
    star = health_cards["Star Health"]
    corpus = star["ombudsman_awards"]["health"]
    assert (corpus["awards"], corpus["determined"], corpus["decided_for_policyholder"]) == \
        (68, 52, 41)
    cio = next(f for f in star["published"] if f["figure"] == "ombudsman_awards_for_complainant")
    assert cio["display"] == "63.5% (2,029 of 3,195)" and cio["page"] == 57
    # L7: Star's own NL forms were not fetched, so no repudiation figure is shown.
    assert not any(f["figure"].startswith("claims_repudiated") for f in star["published"])


def test_w1_aditya_birla_health_repudiation(health_cards):
    abh = health_cards["Aditya Birla Health"]
    shown = {f["display"] for f in abh["published"]}
    assert "4.1% (96,675 of 23,80,796)" in shown
    assert "63.1% (239 of 379)" in shown


# --------------------------------------------- W4 · Switching and porting

def _porting_defaults() -> tuple[str, str]:
    """PortingScreen.tsx's first view: the first two listed policies that state
    a portability window and have a coverage score."""
    rows = post("/api/porting/policies", {})["policies"]
    full = [p for p in rows if p["portability_clause_found"]
            and (p.get("scores") or {}).get("coverage") is not None]
    return full[0]["spec"], full[1]["spec"]


def test_w4_porting_care_heart_to_care_plus():
    current, target = _porting_defaults()
    assert current.endswith("c7129fd19a356f30.json")      # Care Heart
    assert target.endswith("a8d3fe2acd658891.json")       # Care Plus
    status, r = dispatch("POST", "/api/porting", {
        "current_spec": current, "target_spec": target, "continuous_months": 30,
        "old_sum_insured": 500000, "new_sum_insured": 500000,
        "renewal_date": "2026-12-31", "today": "2026-11-28"})
    assert status == 200, r
    w = r["window"]
    assert (w["opens"], w["closes"], w["page"]) == ("2026-11-01", "2026-12-01", 25)
    assert (w["rule"]["at_least_days"], w["rule"]["not_earlier_than_days"]) == (30, 60)
    ped = next(x for x in r["waiting_periods_on_new_policy"] if x["kind"] == "ped")
    assert (ped["new_policy_months"], ped["served_months"],
            ped["remaining_on_ported_sum_insured"]) == (36, 30, 6)
    assert ped["exclusion_code"] == "Excl01" and ped["clause"]["page"] == 17
    assert r["increase_restarts_waits"]["value"] is True
    assert "a recommendation" in r["not_shown"]


# ------------------------------------------------------ A3 · Terms to watch

def test_a3_star_net_plus_market_and_evidence():
    from bima.api.terms import LIBRARY
    if not LIBRARY.exists():
        pytest.skip("no term-flag library")
    body = post("/api/terms", {"policy": {"doc_id": "a8c45d23cf55f1c0"}})
    assert body["policy"]["product_name"] == "Star Net Plus"
    assert body["market"]["population"] == 110
    assert body["market"]["flags"] == []          # none in the worst quarter
    pe = body["evidence"]["grounds"]["policy_exclusion"]
    assert (pe["decided"], pe["for_policyholder"]) == (629, 305)
    assert all(e["names_removed"] for e in pe["examples"])
    for flag in body["wording"]["flags"].values():
        assert flag["provisional"] is True


# --------------------------------------------------- A1 · Ask about a policy

CARE_HEART = {"doc_id": "c7129fd19a356f30"}


@pytest.fixture(scope="module")
def _store():
    from bima.assistant import library
    if not library.STORE.exists():
        pytest.skip("clause store not built")


def test_a1_ask_the_three_questions(_store):
    a = post("/api/assistant/ask", {"policy": CARE_HEART,
                                    "question": "What is the room rent limit?"})["answer"]
    assert a["text"] == ("Room rent is covered up to 1% of the sum insured per day. "
                         "Room category: Single Private Room.")
    assert a["citations"][0]["page"] == 10
    hi = post("/api/assistant/ask", {"policy": CARE_HEART,
                                     "question": "प्रतीक्षा अवधि कितनी है?"})["answer"]
    assert "30 दिन" in hi["text"] and "24 महीने" in hi["text"]
    assert hi["text"].count("नहीं पढ़ पाए") == 2     # two periods unread, not absent
    space = post("/api/assistant/ask", {"policy": CARE_HEART,
                                        "question": "Does it cover space travel?"})["answer"]
    assert space["abstained"] is True


def test_a1_ask_what_would_i_pay(_store):
    # The form sends the total bill, room included (owner decision 28 Nov):
    # ₹2,32,000 is ₹2,00,000 of treatment and 4 days at ₹8,000.
    body = post("/api/assistant/scenario", {
        "policy": CARE_HEART, "bill_total": 232000, "sum_insured": 500000,
        "days": 4, "room_rate": 8000, "today": "2026-11-27"})
    assert body["answer"]["text"].startswith(
        "On a bill of ₹2,32,000 total, of which ₹32,000 room, the policy would pay ₹2,20,000 "
        "and you would pay ₹12,000.")
    assert body["result"]["bill_split"]["treatment"] == 200000


# ------------------------------------------- A5 · step 2, the Ombudsman letter

def test_a5_ombudsman_step_eligible_and_its_last_day():
    """The script's dates: wrote 10/09/2026, rejected, reply 25/09/2026. The
    screen sends no `filing_on` (the clock); it is pinned here so the test does
    not move with the date, and the last day does not depend on it."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_fixtures",
                                                  ROOT / "scripts" / "make_fixtures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _, req = module.claim_requests()["claim_appeal"]
    body = post("/api/claim/appeal", {
        **req, "kind": "ombudsman", "representation_sent": "2026-09-10",
        "insurer_reply": "rejected", "reply_received": "2026-09-25",
        "filing_on": "2026-11-28"})
    e = body["eligibility"]
    assert e["status"] == "eligible" and e["filing_deadline"] == "2027-09-25"
    assert all(f["passed"] for f in e["findings"])


# ------------------------------------------------ the script quotes only these

SECTIONS = {
    "## V0 ·": {"1,50,000", "5,00,000", "5,000", "10,000", "1,70,000", "17,000", "1,90,000",
                "78,175", "61,175", "45,750", "20,000"},
    "## V1 ·": set(),
    "## W1 ·": set(),
    "## W4 ·": {"5,00,000"},
    "## A3 ·": set(),
    "## A1 · Ask": {"2,00,000", "5,00,000", "8,000", "2,32,000", "2,20,000", "12,000",
                    "32,000"},
}


def test_every_figure_in_these_demo_script_sections_is_asserted_above():
    text = (ROOT / "DEMO_SCRIPT.md").read_text(encoding="utf-8")
    for head, allowed in SECTIONS.items():
        assert head in text, f"DEMO_SCRIPT.md has no section {head!r}"
        section = text[text.index(head):]
        section = section[:section.index("\n## ", 5)] if "\n## " in section[5:] else section
        quoted = {q.rstrip(",") for q in re.findall(r"₹(\d[\d,]*)", section)}
        assert quoted <= allowed, f"{head}: unasserted figures {quoted - allowed}"
