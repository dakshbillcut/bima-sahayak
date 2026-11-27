"""The API contract: live responses must keep the shape their fixtures have.

The owner redesigns the frontend with their own coding agent, against the
fixtures in `web/fixtures/`. Two failure modes follow, and this file catches
both:

- the **API drifts** and the redesigned UI breaks on data it has never seen;
- the **fixtures go stale** and the UI is built against a shape the backend no
  longer returns.

Shape, not value. A settlement figure changing is the engine's business and
`test_api_adjudicate.py` pins those; a *field* appearing, vanishing or changing
type is a contract break, and that is what is checked here.

If one fails legitimately: `python scripts/make_fixtures.py`, then read the diff
before committing it. Regenerating without reading is how a contract test stops
testing anything.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.router import ROUTES, dispatch  # noqa: E402

FIXTURES = ROOT / "web" / "fixtures"
SCENARIOS = json.loads(
    (ROOT / "prototype" / "scenarios.json").read_text(encoding="utf-8"))


def load(name: str) -> dict:
    path = FIXTURES / f"{name}.json"
    if not path.exists():
        pytest.skip(f"{path.name} not recorded; run scripts/make_fixtures.py")
    return json.loads(path.read_text(encoding="utf-8"))


def shape(value, path: str = "") -> dict[str, str]:
    """Flatten to {json path: type name}.

    Lists are described by their *first* element, because these responses are
    homogeneous lists (steps, lines, scenarios) and comparing every element
    would make the test fail on a scenario having one more bill line.
    """
    out: dict[str, str] = {}
    if isinstance(value, dict):
        for k, v in value.items():
            out.update(shape(v, f"{path}.{k}" if path else k))
    elif isinstance(value, list):
        out[path] = "list"
        if value:
            out.update(shape(value[0], f"{path}[]"))
    else:
        # int and float are interchangeable in JSON; None is its own case
        # because "a field that can be null" is part of the contract.
        name = {bool: "bool", int: "number", float: "number",
                str: "string", type(None): "null"}.get(type(value), "unknown")
        out[path] = name
    return out


def compare(live: dict, fixture: dict, label: str) -> None:
    live_shape, fix_shape = shape(live), shape(fixture)

    missing = sorted(set(fix_shape) - set(live_shape))
    added = sorted(set(live_shape) - set(fix_shape))
    changed = sorted(
        f"{k}: fixture {fix_shape[k]} -> live {live_shape[k]}"
        for k in set(fix_shape) & set(live_shape)
        # null is compatible with anything: a nullable field legitimately
        # carries a value in one recording and null in another.
        if fix_shape[k] != live_shape[k]
        and "null" not in (fix_shape[k], live_shape[k]))

    problems = []
    if missing:
        problems.append(f"fields the UI expects but the API no longer returns: {missing}")
    if changed:
        problems.append(f"fields whose type changed: {changed}")
    if added:
        problems.append(f"new fields not in the fixture: {added}")
    if problems:
        pytest.fail(
            f"{label} no longer matches its fixture.\n  "
            + "\n  ".join(problems)
            + "\n\nIf this is intended: python scripts/make_fixtures.py, then "
              "read the diff and update web/API_CONTRACT.md.")


def test_health_matches_its_fixture():
    status, live = dispatch("GET", "/api/health")
    assert status == 200
    compare(live, load("health"), "/api/health")


def test_scenarios_matches_its_fixture():
    status, live = dispatch("GET", "/api/scenarios")
    assert status == 200
    compare(live, load("scenarios"), "/api/scenarios")


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s["id"])
def test_adjudicate_matches_its_fixture(scenario):
    status, live = dispatch(
        "POST", "/api/adjudicate",
        {"policy": scenario["policy"], "claim": scenario["claim"]})
    assert status == 200
    compare(live, load(f"adjudicate_{scenario['id']}"),
            f"/api/adjudicate [{scenario['id']}]")


def _mypolicy_requests() -> dict:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "make_fixtures", ROOT / "scripts" / "make_fixtures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.mypolicy_requests()


@pytest.mark.parametrize("name", [
    "mypolicy_library", "mypolicy_schedule", "mypolicy_hospital_estimate",
    "mypolicy_estimate", "mypolicy_estimate_no_schedule", "mypolicy_preauth",
    "mypolicy_estimate_procedure"])
def test_mypolicy_matches_its_fixture(name):
    """A2. The requests are the ones the fixtures were recorded from."""
    path, request = _mypolicy_requests()[name]
    status, live = dispatch("POST", path, request)
    assert status == 200, live
    compare(live, load(name), f"{path} [{name}]")


def _claim_requests() -> dict:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "make_fixtures", ROOT / "scripts" / "make_fixtures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.claim_requests()


@pytest.mark.parametrize("name", [
    "claim_bill", "claim_settlement", "claim_audit_no_letter", "claim_audit",
    "claim_pack", "claim_audit_icu"])
def test_claim_matches_its_fixture(name):
    """A4. The requests are the ones the fixtures were recorded from."""
    path, request = _claim_requests()[name]
    status, live = dispatch("POST", path, request)
    assert status == 200, live
    compare(live, load(name), f"{path} [{name}]")


def _assistant_requests() -> dict:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "make_fixtures", ROOT / "scripts" / "make_fixtures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.assistant_requests()


@pytest.mark.parametrize("name", ["assistant_ask", "assistant_ask_hi", "assistant_ask_define",
                                  "assistant_ask_abstain", "assistant_scenario"])
def test_assistant_matches_its_fixture(name):
    """A1. The requests are the ones the fixtures were recorded from."""
    path, request = _assistant_requests()[name]
    status, live = dispatch("POST", path, request)
    assert status == 200, live
    compare(live, load(name), f"{path} [{name}]")


def _fixture_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "make_fixtures", ROOT / "scripts" / "make_fixtures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ulip_requests() -> dict:
    return _fixture_module().ulip_requests()


@pytest.mark.parametrize("name", ["ulip_example", "ulip_parse", "ulip_analyse",
                                  "ulip_analyse_term", "ulip_analyse_endowment",
                                  "ulip_products"])
def test_ulip_matches_its_fixture(name):
    """A7. The requests are the ones the fixtures were recorded from."""
    path, request = _ulip_requests()[name]
    status, live = dispatch("POST", path, request)
    assert status == 200, live
    compare(live, load(name), f"{path} [{name}]")


def _advisor_requests():
    return _fixture_module()


@pytest.mark.parametrize("name", ["advisor_fit", "assistant_turn", "assistant_turn_fit",
                                  "assistant_turn_hi", "assistant_turn_explain"])
def test_advisor_matches_its_fixture(name):
    """A1 steps 2 and 3. The fit report's lists are trimmed as in the fixture."""
    module = _advisor_requests()
    path, request = module.advisor_requests()[name]
    status, live = dispatch("POST", path, request)
    assert status == 200, live
    if name == "advisor_fit":
        live = module.trim_advisor(live)
    compare(live, load(name), f"{path} [{name}]")


@pytest.mark.parametrize("name", ["portfolio_example", "portfolio_read",
                                  "portfolio_read_life", "portfolio_check"])
def test_portfolio_matches_its_fixture(name):
    """A6. The requests are the ones the fixtures were recorded from."""
    path, request = _fixture_module().portfolio_requests()[name]
    status, live = dispatch("POST", path, request)
    assert status == 200, live
    compare(live, load(name), f"{path} [{name}]")


def test_every_route_has_a_fixture_or_is_deliberately_exempt():
    """A new endpoint with no fixture is a screen the owner cannot redesign."""
    recorded = {p.stem for p in FIXTURES.glob("*.json")} if FIXTURES.exists() else set()
    if not recorded:
        pytest.skip("no fixtures recorded yet")
    expected = ({"health", "scenarios", "languages", "procedures", "estimate",
                 "preauth", "policies", "policies_summary",
                 "scorecard", "porting_policies",
                 "mypolicy_library", "mypolicy_schedule",
                 "mypolicy_hospital_estimate", "mypolicy_estimate",
                 "mypolicy_estimate_no_schedule", "mypolicy_preauth",
                 "claim_bill", "claim_settlement", "claim_audit_no_letter",
                 "claim_audit", "claim_pack", "assistant_ask", "assistant_ask_hi",
                 "assistant_ask_define", "assistant_ask_abstain", "assistant_scenario",
                 "ulip_example", "ulip_parse", "ulip_analyse", "ulip_analyse_term",
                 "ulip_analyse_endowment", "ulip_products",
                 "advisor_fit", "assistant_turn", "assistant_turn_fit", "assistant_turn_hi",
                 "assistant_turn_explain", "portfolio_example", "portfolio_read",
                 "portfolio_read_life", "portfolio_check"}
                | {f"adjudicate_{s['id']}" for s in SCENARIOS})
    known_routes = {p for _, p in ROUTES}
    # Endpoints whose response depends on a trained model are deliberately
    # not fixtured: their shape changes with whether the artefacts are on the
    # machine, and pinning one of those states would make the test lie on the
    # other. tests/test_api_models.py covers them directly.
    MODEL_BACKED = {"/api/entailment", "/api/outcome", "/api/precedents",
                    "/api/voice", "/api/voice/speak", "/api/porting", "/api/policy",
                    # Needs the pymupdf package, which the laptop demo does
                    # not install; tests/test_api_mypolicy.py covers it.
                    "/api/mypolicy/wording"}
    fixtured_routes = known_routes - MODEL_BACKED
    # 13 until November; A2 added five /api/mypolicy routes, A4 four
    # /api/claim routes; A5 /api/appeal/export and /api/claim/appeal; A3 /api/terms;
    # A1 /api/assistant/ask and /api/assistant/scenario; A7 four /api/ulip routes;
    # A1 /api/assistant/turn and /api/advisor/fit; A6 three /api/portfolio routes.
    assert len(fixtured_routes) == 36, (
        f"fixtured routes changed to {sorted(fixtured_routes)}; add fixtures "
        f"in scripts/make_fixtures.py and update this count")
    assert expected <= recorded, f"missing fixtures: {sorted(expected - recorded)}"


def test_fixtures_report_offline_so_the_ui_renders_the_harder_case():
    """Fixture mode must not depend on whoever recorded it having keys set."""
    health = load("health")
    assert health["capabilities"]["mode"] == "offline"
    assert health["capabilities"]["explanations"] == "template"


def test_money_fields_are_numbers_not_preformatted_strings():
    """If the API ever returns "₹1,48,275" the frontend starts parsing money,
    and a parser is a place for the UI to disagree with the engine."""
    body = load("adjudicate_room_upgrade")
    for key in ("gross", "payable", "admissible", "total_deducted"):
        assert isinstance(body[key], (int, float)), f"{key} must stay numeric"
    for step in body["steps"]:
        assert isinstance(step["amount"], (int, float))
        assert isinstance(step["running_total"], (int, float))


def _contract_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "make_api_contract", ROOT / "scripts" / "make_api_contract.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_committed_contract_is_exactly_what_the_generator_writes():
    """A8. The contract was hand-edited for a month while the generator fell
    behind; running it then silently dropped five streams' text. Descriptions
    now live only in `DESCRIPTIONS` in the script, and this pins the two."""
    committed = (ROOT / "web" / "API_CONTRACT.md").read_bytes().decode("utf-8")
    generated = _contract_module().render()
    assert committed.replace("\r\n", "\n") == generated, (
        "web/API_CONTRACT.md differs from scripts/make_api_contract.py. Edit the "
        "description in the script's DESCRIPTIONS, then run "
        "python scripts/make_api_contract.py; never edit the .md by hand.")


def test_every_route_has_a_described_section_in_the_contract():
    import re
    text = (ROOT / "web" / "API_CONTRACT.md").read_text(encoding="utf-8")
    sections = set(re.findall(r"^## `(GET|POST) ([^`]+)`$", text, flags=re.M))
    missing = sorted(f"{m} {p}" for m, p in ROUTES if (m, p) not in sections)
    assert not missing, f"routes with no section in API_CONTRACT.md: {missing}"
    stale = sorted(f"{m} {p}" for m, p in sections if (m, p) not in ROUTES)
    assert not stale, f"sections for routes the router no longer has: {stale}"
    descriptions = _contract_module().DESCRIPTIONS
    undescribed = sorted(f"{m} {p}" for m, p in ROUTES
                         if not descriptions.get((m, p), "").strip())
    assert not undescribed, f"routes with an empty description: {undescribed}"


def test_assistant_scenario_fixture_does_not_depend_on_the_clock():
    """A8. The scenario request used to carry no date, so the engine dated the
    admission by the clock and every make_fixtures run rewrote the fixture. The
    request now pins `today`; re-recording must give the committed values."""
    path, request = _assistant_requests()["assistant_scenario"]
    assert request.get("today"), "the scenario fixture request must pin today"
    status, live = dispatch("POST", path, request)
    assert status == 200, live
    assert json.loads(json.dumps(live)) == load("assistant_scenario")
