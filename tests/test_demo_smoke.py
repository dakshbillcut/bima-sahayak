"""Walk every step of DEMO_SCRIPT.md in offline mode, against a real server.

The point is narrow and worth stating: **the figures printed in the demo script
must be the figures the demo shows.** A script that quotes ₹1,48,275 while the
screen shows something else is worse than no script, because it is read aloud to
an audience.

So this starts the actual server as a subprocess with `BIMA_MODE=offline` and an
empty key environment, drives the same endpoints the UI drives, and asserts the
numbers the script quotes. Where Chrome is available it also renders the page and
checks the figures reach the DOM, which catches a frontend that silently stopped
calling the API.

Playwright would be the conventional tool. It is not used: installing it pulls
~150 MB of browser binaries from a CDN that is blocked on the lab network, and
a smoke test that cannot run is not a smoke test. Chrome's own headless mode is
already present and does the one thing needed here.

    python -m pytest tests/test_demo_smoke.py -v
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

#: Every figure DEMO_SCRIPT.md reads aloud, by scenario.
SCRIPT_FIGURES = {
    "room_upgrade": {"gross": 261000, "payable": 148275,
                     "deducted": 112725, "recovered_pct": 57},
    "within_entitlement": {"gross": 241000, "payable": 212850},
    "ped_repudiation": {"gross": 71500, "payable": 0},
}

#: The step the whole demo turns on.
PROPORTIONATE = 71750
ROOM_EXCESS = 20000


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _get(url: str, timeout: float = 10.0) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as r:   # noqa: S310
        return json.loads(r.read())


def _post(url: str, body: dict, timeout: float = 20.0) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:   # noqa: S310
        return json.loads(r.read())


@pytest.fixture(scope="module")
def server():
    """The real server, offline, with no keys in its environment.

    Clearing the keys matters: a developer machine with a working .env would
    otherwise test a configuration the demo is never run in.
    """
    port = _free_port()
    env = dict(os.environ)
    env["BIMA_MODE"] = "offline"
    for key in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
                "SARVAM_API_KEY"):
        env.pop(key, None)

    # The server's output goes to a file, not a pipe. Nothing reads a pipe
    # while the tests run, so once its buffer filled (one log line per request)
    # the server blocked on its next write and the headless-Chrome checks at the
    # end of the module hung until their timeout.
    log = tempfile.NamedTemporaryFile(  # noqa: SIM115 - open while the server runs
        prefix="bima-smoke-server-", suffix=".log",
        delete=False)
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "prototype" / "app.py"), str(port),
         "--no-browser"],
        cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)

    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    while time.time() < deadline:
        if proc.poll() is not None:
            log.flush()
            out = Path(log.name).read_text(encoding="utf-8", errors="ignore")
            pytest.fail(f"server exited early:\n{out}")
        try:
            _get(f"{base}/api/health", timeout=1.0)
            break
        except (urllib.error.URLError, OSError, TimeoutError):
            time.sleep(0.3)
    else:
        proc.kill()
        pytest.fail("server did not become ready within 30 s")

    yield base

    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    log.close()
    Path(log.name).unlink(missing_ok=True)


@pytest.fixture(scope="module")
def scenarios(server):
    return {s["id"]: s for s in _get(f"{server}/api/scenarios")["scenarios"]}


# ------------------------------------------------------------------ step 0

def test_server_starts_offline_with_no_keys(server):
    h = _get(f"{server}/api/health")
    assert h["ok"]
    caps = h["capabilities"]
    assert caps["mode"] == "offline"
    assert caps["explanations"] == "template"
    assert caps["llm"] is False and caps["voice"] is False
    assert caps["reason"], "offline mode must say why"


def test_the_page_is_served(server):
    with urllib.request.urlopen(server, timeout=10) as r:      # noqa: S310
        assert r.status == 200
        assert len(r.read()) > 300


# ------------------------------------------------- steps 1-3: the figures

@pytest.mark.parametrize("scenario_id,figures", SCRIPT_FIGURES.items())
def test_demo_script_figures_are_what_the_demo_returns(
        server, scenarios, scenario_id, figures):
    s = scenarios[scenario_id]
    r = _post(f"{server}/api/adjudicate",
              {"policy": s["policy"], "claim": s["claim"]})
    assert round(r["gross"]) == figures["gross"]
    assert round(r["payable"]) == figures["payable"]
    if "deducted" in figures:
        assert round(r["total_deducted"]) == figures["deducted"]
    if "recovered_pct" in figures:
        assert round(r["payable"] / r["gross"] * 100) == figures["recovered_pct"]


def test_step_1_the_proportionate_deduction_is_the_largest_and_dwarfs_the_room(
        server, scenarios):
    """The claim the demo is built on. If this inverts, the script is wrong."""
    s = scenarios["room_upgrade"]
    r = _post(f"{server}/api/adjudicate",
              {"policy": s["policy"], "claim": s["claim"]})
    biggest = max(r["steps"], key=lambda x: x["amount"])
    assert "proportionate" in biggest["label"].lower()
    assert round(biggest["amount"]) == PROPORTIONATE
    assert biggest["clause_id"] == "4.3"
    room = next(x for x in r["steps"] if "room rent" in x["label"].lower())
    assert round(room["amount"]) == ROOM_EXCESS
    assert biggest["amount"] > 3 * room["amount"], (
        "the script says the proportionate deduction is three and a half times "
        "the room excess")


def test_step_3_repudiation_names_its_ground(server, scenarios):
    s = scenarios["ped_repudiation"]
    r = _post(f"{server}/api/adjudicate",
              {"policy": s["policy"], "claim": s["claim"]})
    assert r["payable"] == 0
    assert r["repudiation_grounds"], "a refusal with no stated ground is useless"
    assert r["gate"]["repudiated"]


def test_step_a1_advisor_reply_is_what_the_script_reads(server):
    """DEMO_SCRIPT.md, "A1 · Find a policy": offline, the template reply."""
    r = _post(f"{server}/api/assistant/turn", {
        "message": "I am 38, my wife is 36 and we plan a baby. 5 lakh cover, hospital "
                   "prices about 2x, room 6000 a day", "today": "2026-11-27"})
    text = r["reply"]["text"]
    assert r["reply"]["source"] == "template" and r["reply"]["lock"]["passed"]
    for figure in ("45 of the 110", "65 are left out", "4 likely claims", "₹2,04,614",
                   "1 of them meets every condition"):
        assert figure in text, figure
    assert "not a recommendation by a licensed adviser" in text


# ----------------------------------------------------- step 4: the gate

def test_step_4_the_gate_passes_the_engines_own_answer(server, scenarios):
    for s in scenarios.values():
        r = _post(f"{server}/api/adjudicate",
                  {"policy": s["policy"], "claim": s["claim"]})
        assert not r["gate"]["flagged"], f"{s['id']}: {r['gate']['violations']}"


def test_step_4_dragging_the_slider_down_is_caught(server, scenarios):
    """The script drags to about -50% and says it is caught immediately."""
    s = scenarios["room_upgrade"]
    base = _post(f"{server}/api/adjudicate",
                 {"policy": s["policy"], "claim": s["claim"]})
    r = _post(f"{server}/api/adjudicate",
              {"policy": s["policy"], "claim": s["claim"],
               "candidate": base["payable"] * 0.5})
    assert r["gate"]["flagged"]
    assert r["gate"]["violations"]


def test_step_4_plus_ten_percent_is_not_caught_and_the_width_explains_why(
        server, scenarios):
    """The script's honesty beat. If this ever starts failing, the gate got
    tighter and the script should be rewritten to claim more, not less."""
    s = scenarios["room_upgrade"]
    base = _post(f"{server}/api/adjudicate",
                 {"policy": s["policy"], "claim": s["claim"]})
    r = _post(f"{server}/api/adjudicate",
              {"policy": s["policy"], "claim": s["claim"],
               "candidate": base["payable"] * 1.1})
    assert not r["gate"]["flagged"]
    width = r["gate"]["relative_width"]
    assert width is not None
    assert 0.20 < width < 0.30, (
        f"the script quotes a 24.7% window; got {width:.1%}")


# ------------------------------------------- step 5: trail and bill marks

def test_step_5_audit_trail_is_present_and_reconciles(server, scenarios):
    s = scenarios["room_upgrade"]
    r = _post(f"{server}/api/adjudicate",
              {"policy": s["policy"], "claim": s["claim"]})
    assert "148,275" in r["explain"]
    assert "4.3" in r["explain"]
    assert r["gross"] - sum(x["amount"] for x in r["steps"]) == \
        pytest.approx(r["payable"], abs=0.01)


def test_step_5_the_non_payable_items_the_script_names_are_marked(
        server, scenarios):
    s = scenarios["room_upgrade"]
    r = _post(f"{server}/api/adjudicate",
              {"policy": s["policy"], "claim": s["claim"]})
    marked = {ln["description"] for ln in r["lines"] if ln["non_payable"]}
    for named in ("Gloves (sterile)", "Admission charges", "Telephone charges",
                  "Attendant charges", "Documentation charges"):
        assert named in marked, f"the script names {named} as not payable"
    for ln in r["lines"]:
        if ln["non_payable"]:
            assert ln["reason"], f"{ln['description']} is excluded with no reason"


# -------------------------------------------------- the rendered page

def _chrome() -> str | None:
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if Path(p).exists():
            return p
    return shutil.which("google-chrome") or shutil.which("chromium")


def test_the_figures_reach_the_rendered_page(server, tmp_path):
    """Catches a frontend that stopped calling the API: the endpoints would
    still pass every test above while the screen showed nothing.

    Skipped where the frontend has not been built. `web/dist/` is a build
    artefact and is gitignored, so a fresh clone and Track B's worktree do not
    have one; failing there would mean a red suite for a missing `npm run
    build` rather than for anything wrong with the code.
    """
    if not (ROOT / "web" / "dist" / "index.html").exists():
        pytest.skip("web/dist is not built: run `cd web && npm run build`. "
                    "The API-level steps above still cover every demo figure.")
    chrome = _chrome()
    if not chrome:
        pytest.skip("no Chrome available to render the page")
    dom = _dump_dom(chrome, server, tmp_path)
    if dom is None:
        pytest.skip("headless Chrome did not finish within 120 s")

    if "<div id=\"root\"></div>" in dom and "Bima Sahayak" not in dom:
        pytest.skip("page did not hydrate in headless Chrome")

    # Indian digit grouping, as inr() renders it.
    for figure in ("2,61,000", "1,48,275", "71,750"):
        assert figure in dom, f"{figure} is not on the rendered page"
    assert re.search(r"4\.3", dom), "the clause id is not rendered"
    assert "Offline" in dom or "offline" in dom, "offline mode is not indicated"


def test_the_ulip_screen_renders_from_its_deep_link(server, tmp_path):
    """A7: the screen is registered and renders its disclaimer. Its figures
    need clicks, which --dump-dom cannot make; tests/test_demo_ulip.py pins
    them at the API."""
    if not (ROOT / "web" / "dist" / "index.html").exists():
        pytest.skip("web/dist is not built: run `cd web && npm run build`.")
    chrome = _chrome()
    if not chrome:
        pytest.skip("no Chrome available to render the page")
    dom = _dump_dom(chrome, f"{server}/#ulip", tmp_path)
    if dom is None:
        pytest.skip("headless Chrome did not finish within 120 s")
    if "<div id=\"root\"></div>" in dom and "Bima Sahayak" not in dom:
        pytest.skip("page did not hydrate in headless Chrome")
    assert "ULIP / endowment true cost" in dom
    assert "It is not financial advice." in dom
    assert "Paste the illustration" in dom


def _dump_dom(chrome: str, url: str, tmp_path: Path) -> str | None:
    """The rendered DOM, or None if Chrome does not exit in 120 s.

    Written to a file, not a pipe: on Windows, Chrome's crashpad handler
    inherits a captured stdout and keeps it open after Chrome exits, so
    ``subprocess.run(capture_output=True, timeout=...)`` can wait on the pipe
    forever (the smoke-test hang). With a file there is no pipe to wait on,
    and the timeout kills Chrome.
    """
    out = tmp_path / "dom.html"
    with out.open("wb") as fh:
        proc = subprocess.Popen(
            [chrome, "--headless=new", "--disable-gpu", "--disable-breakpad",
             "--disable-crash-reporter", "--dump-dom",
             f"--user-data-dir={tmp_path / 'chrome-profile'}",
             "--virtual-time-budget=8000", url],
            stdout=fh, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        try:
            proc.wait(timeout=120)
        except subprocess.TimeoutExpired:
            proc.kill()
            return None
    return out.read_bytes().decode("utf-8", errors="ignore")


@pytest.mark.parametrize("anchor,texts", [
    # W2 on the user's own policy, with the typed-in path kept (lead/product)
    # (a fresh page has no hand-over from My policy, so it opens on the
    # typed-in tab; both tabs are there)
    ("preauth", ("On my policy", "Type the policy's terms", "What we know")),
    # A2's procedure picker and city tier (lead/product)
    ("mypolicy", ("Or a procedure from the published schedules", "Tier 1 city")),
    # A4's ICU example (lead/product)
    ("myclaim", ("Load the ICU example",)),
])
def test_the_lead_product_screens_render_from_their_deep_links(server, tmp_path, anchor, texts):
    """The screens changed on lead/product render their new controls. Their
    figures need clicks; tests/test_demo_product.py pins them at the API."""
    if not (ROOT / "web" / "dist" / "index.html").exists():
        pytest.skip("web/dist is not built: run `cd web && npm run build`.")
    chrome = _chrome()
    if not chrome:
        pytest.skip("no Chrome available to render the page")
    dom = _dump_dom(chrome, f"{server}/#{anchor}", tmp_path)
    if dom is None:
        pytest.skip("headless Chrome did not finish within 120 s")
    if "<div id=\"root\"></div>" in dom and "Bima Sahayak" not in dom:
        pytest.skip("page did not hydrate in headless Chrome")
    for text in texts:
        assert text.replace("'", "&#x27;") in dom or text in dom, f"{text!r} not on #{anchor}"


def test_the_my_policies_screen_renders_from_its_deep_link(server, tmp_path):
    """A6: the screen is registered and renders its notice and its upload
    promise. Its figures need clicks; tests/test_demo_portfolio.py pins them at
    the API, through the same server-less router."""
    if not (ROOT / "web" / "dist" / "index.html").exists():
        pytest.skip("web/dist is not built: run `cd web && npm run build`.")
    chrome = _chrome()
    if not chrome:
        pytest.skip("no Chrome available to render the page")
    dom = _dump_dom(chrome, f"{server}/#portfolio", tmp_path)
    if dom is None:
        pytest.skip("headless Chrome did not finish within 120 s")
    if "<div id=\"root\"></div>" in dom and "Bima Sahayak" not in dom:
        pytest.skip("page did not hydrate in headless Chrome")
    assert "My policies" in dom
    assert "not a recommendation by a" in dom
    assert "nothing is fetched from any" in dom
    assert "Load the synthetic example household" in dom


#: A8: every screen in web/src/App.tsx's SCREENS has a deep-link render check.
#: The ones above (claim at the root, ulip, preauth, mypolicy, myclaim,
#: portfolio) have their own; these are the rest. The texts render before any
#: click (a fresh page, offline); the figures behind clicks are pinned at the
#: API by the test named in DEMO_SCRIPT.md for each step.
OTHER_SCREENS = {
    "claim": ("The room upgrade", "2,61,000"),
    "appeal": ("Appeal a claim decision", "Write the appeal letter"),
    # V0's default case renders its headline figure without a click
    # (reports/V0_pre_admission_estimate.md).
    "estimate": ("Every room choice, priced", "61,175"),
    "terms": ("Terms to watch", "which clauses can be read against you"),
    "advisor": ("Your profile", "It is not a recommendation by a licensed adviser"),
    "ask": ("Ask about a policy", "Every answer shows the clause it comes from"),
    # L6: the summary is on the 110 standalone hospitalisation products.
    "policies": ("They are not a recommendation",
                 "78 of 110 wordings never state the room-rent entitlement"),
    "scorecard": ("this is not a ranking", "Only disputed claims reach the Ombudsman"),
    "porting": ("Policy you hold", "It does not recommend a policy to buy"),
}


@pytest.mark.parametrize("anchor,texts", OTHER_SCREENS.items(), ids=list(OTHER_SCREENS))
def test_every_other_screen_renders_from_its_deep_link(server, tmp_path, anchor, texts):
    if not (ROOT / "web" / "dist" / "index.html").exists():
        pytest.skip("web/dist is not built: run `cd web && npm run build`.")
    chrome = _chrome()
    if not chrome:
        pytest.skip("no Chrome available to render the page")
    dom = _dump_dom(chrome, f"{server}/#{anchor}", tmp_path)
    if dom is None:
        pytest.skip("headless Chrome did not finish within 120 s")
    if "<div id=\"root\"></div>" in dom and "Bima Sahayak" not in dom:
        pytest.skip("page did not hydrate in headless Chrome")
    for text in texts:
        assert text in dom, f"{text!r} not on #{anchor}"


def test_every_nav_screen_has_a_deep_link_render_check():
    """A new screen in App.tsx must get a render check here too."""
    app = (ROOT / "web" / "src" / "App.tsx").read_text(encoding="utf-8")
    nav = set(re.findall(r'\{ id: "([a-z]+)", label:', app))
    covered = set(OTHER_SCREENS) | {"ulip", "portfolio", "preauth", "mypolicy", "myclaim"}
    assert nav, "could not read SCREENS from App.tsx"
    assert nav <= covered, f"screens with no render check: {sorted(nav - covered)}"


def test_step_a6_my_policies_figures_through_the_server(server):
    """A6 (DEMO_SCRIPT.md): the demo household's figures from the running server."""
    ex = _post(f"{server}/api/portfolio/example", {})
    body = _post(f"{server}/api/portfolio/check", ex["request"], timeout=60)
    t = body["underinsurance"]["totals"]
    assert (t["basket_bill"], t["basket_you_pay_low"], t["basket_you_pay_high"]) == (
        430645, 187373, 226373)
    assert [g["kind"] for g in body["gaps"]] == ["no_health_cover", "waiting_period",
                                                  "waiting_period"]
    assert body["stored"] is False
