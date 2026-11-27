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

import contextlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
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

    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "prototype" / "app.py"), str(port),
         "--no-browser"],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    while time.time() < deadline:
        if proc.poll() is not None:
            out = proc.stdout.read().decode(errors="ignore") if proc.stdout else ""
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
    out = tmp_path / "dom.html"
    proc = subprocess.run(
        [chrome, "--headless=new", "--disable-gpu", "--dump-dom",
         f"--user-data-dir={tmp_path / 'chrome-profile'}",
         "--virtual-time-budget=8000", server],
        capture_output=True, timeout=120)
    out.write_bytes(proc.stdout)
    dom = proc.stdout.decode("utf-8", errors="ignore")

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
    proc = subprocess.run(
        [chrome, "--headless=new", "--disable-gpu", "--dump-dom",
         f"--user-data-dir={tmp_path / 'chrome-profile'}",
         "--virtual-time-budget=8000", f"{server}/#ulip"],
        capture_output=True, timeout=120)
    dom = proc.stdout.decode("utf-8", errors="ignore")
    if "<div id=\"root\"></div>" in dom and "Bima Sahayak" not in dom:
        pytest.skip("page did not hydrate in headless Chrome")
    assert "ULIP / endowment true cost" in dom
    assert "It is not financial advice." in dom
    assert "Paste the illustration" in dom


def test_the_my_policies_screen_renders_from_its_deep_link(server, tmp_path):
    """A6: the screen is registered and renders its notice and its upload
    promise. Its figures need clicks; tests/test_demo_portfolio.py pins them at
    the API, through the same server-less router."""
    if not (ROOT / "web" / "dist" / "index.html").exists():
        pytest.skip("web/dist is not built: run `cd web && npm run build`.")
    chrome = _chrome()
    if not chrome:
        pytest.skip("no Chrome available to render the page")
    # Output to a file, not a pipe, and no crash reporter: Chrome's crashpad
    # child can hold a pipe open after Chrome exits, and a pipe read then
    # never ends (the smoke-test hang on this machine).
    out = tmp_path / "dom.html"
    # Chrome can print the DOM and then fail to exit: read what it wrote.
    with out.open("wb") as fh, contextlib.suppress(subprocess.TimeoutExpired):
        subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--disable-breakpad",
             "--disable-crash-reporter", "--dump-dom",
             f"--user-data-dir={tmp_path / 'chrome-profile'}",
             "--virtual-time-budget=8000", f"{server}/#portfolio"],
            stdout=fh, stderr=subprocess.DEVNULL, timeout=60)
    dom = out.read_bytes().decode("utf-8", errors="ignore")
    if not dom.strip():
        pytest.skip("headless Chrome wrote no DOM within 60 s")
    if "<div id=\"root\"></div>" in dom and "Bima Sahayak" not in dom:
        pytest.skip("page did not hydrate in headless Chrome")
    assert "My policies" in dom
    assert "not a recommendation by a" in dom
    assert "nothing is fetched from any" in dom
    assert "Load the synthetic example household" in dom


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
