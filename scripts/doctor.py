"""Check this machine can run the demo, and say how to fix what cannot.

Written for someone who has never used a terminal. Every failure names the
cause and the fix, because "ModuleNotFoundError: No module named 'pydantic'" is
not actionable to the person who most needs this script.

    python scripts/doctor.py

Exit code 0 if the demo will run, 1 if something essential is broken. Optional
capabilities (keys, network, trained models) are reported but never fail the
check: the demo is designed to run without them.
"""
from __future__ import annotations

import importlib.util
import json
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OK, WARN, BAD = "  ok  ", " note ", " FAIL "

#: (import name, why the demo needs it)
REQUIRED = [("pydantic", "the policy and claim schemas the engine validates")]
OPTIONAL = [
    ("uharfbuzz", "the appeal-letter PDF with ₹ and Hindi; without it the PDF "
                  "uses Courier and the Word file is the one to send"),
    ("torch", "the entailment model; not needed for the engine or the gate"),
    ("lightgbm", "the outcome model; not needed for the engine or the gate"),
    ("numpy", "statistics and the research scripts"),
]

results: list[tuple[str, str, str]] = []


def check(level: str, what: str, detail: str) -> None:
    results.append((level, what, detail))


def python_version() -> None:
    v = sys.version_info
    if v < (3, 11):
        check(BAD, f"Python {v.major}.{v.minor}",
              "The demo needs Python 3.11 or newer.\n"
              "        Install it from python.org. On Windows, TICK "
              "'Add python.exe to PATH' on the first screen of the installer.")
    else:
        check(OK, f"Python {v.major}.{v.minor}.{v.micro}", sys.executable)


def packages() -> None:
    for name, why in REQUIRED:
        if importlib.util.find_spec(name) is None:
            check(BAD, f"{name} is missing", why
                  + "\n        Fix: pip install -r requirements-demo.txt")
        else:
            check(OK, name, why)
    for name, why in OPTIONAL:
        if importlib.util.find_spec(name) is None:
            check(WARN, f"{name} not installed", why)
        else:
            check(OK, name, why)


def engine_runs() -> None:
    """The only check that matters: does a real claim adjudicate?"""
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from bima.api.adjudication import run
        scenarios = json.loads(
            (ROOT / "prototype" / "scenarios.json").read_text(encoding="utf-8"))
        s = scenarios[0]
        r = run({"policy": s["policy"], "claim": s["claim"]})
        if abs(r["payable"] - 148275) < 1:
            check(OK, "the engine computes the demo claim",
                  f"{s['name']}: Rs {r['gross']:,.0f} billed -> "
                  f"Rs {r['payable']:,.0f} payable")
        else:
            check(WARN, "the engine runs but the demo figure moved",
                  f"expected 148,275, got {r['payable']:,.0f}. "
                  "DEMO_SCRIPT.md may be out of date.")
        if r["gate"]["flagged"]:
            check(BAD, "the gate flags the engine's own answer",
                  f"violations: {r['gate']['violations']}. This is a bug, not "
                  "a configuration problem; report it.")
        else:
            check(OK, "the verification gate agrees with the engine",
                  f"proven interval covers the settlement, "
                  f"{(r['gate']['relative_width'] or 0) * 100:.1f}% of the bill wide")
    except Exception as exc:                                     # noqa: BLE001
        check(BAD, "the engine could not run", f"{type(exc).__name__}: {exc}")


def frontend() -> None:
    built = ROOT / "web" / "dist" / "index.html"
    fallback = ROOT / "prototype" / "index.html"
    if built.exists():
        check(OK, "built frontend present", "web/dist — the full UI")
    elif fallback.exists():
        check(WARN, "using the single-file fallback UI",
              "web/dist is missing, so prototype/index.html will be served.\n"
              "        The demo works. To build the full UI you need Node: see "
              "docs/LAPTOP_SETUP.md.")
    else:
        check(BAD, "no frontend at all",
              "neither web/dist/index.html nor prototype/index.html exists.")


def models() -> None:
    from bima.api.models import PROVIDER
    st = PROVIDER.status()
    if st["missing"]:
        check(WARN, f"trained models not loaded ({', '.join(st['missing'])})",
              "The engine, the gate and every rupee figure are unaffected: they\n"
              "        are deterministic code, not models. Screens that need a\n"
              "        model will say so rather than guess.")
    else:
        check(OK, "trained models loaded", ", ".join(st["loaded"]))


def keys() -> None:
    """Report presence only. Never print a key, not even partially."""
    from bima.api.settings import SETTINGS
    present = [n for n, v in (("ANTHROPIC_API_KEY", SETTINGS.anthropic_key),
                              ("GEMINI_API_KEY", SETTINGS.gemini_key),
                              ("SARVAM_API_KEY", SETTINGS.sarvam_key)) if v]
    mode = SETTINGS.capabilities()["mode"]
    if present:
        check(OK, f"keys present: {', '.join(present)}", f"mode: {mode}")
    else:
        check(WARN, "no API keys set",
              "The demo runs offline: explanations come from templates and the\n"
              "        voice button becomes a text box. To enable them, put keys\n"
              "        in .env and set BIMA_MODE=online.")


def port(p: int = 8000) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        busy = s.connect_ex(("127.0.0.1", p)) == 0
    if busy:
        check(WARN, f"port {p} is already in use",
              f"Something is listening on {p}. Either stop it, or start the\n"
              f"        demo on another port: python prototype/app.py 8080")
    else:
        check(OK, f"port {p} is free", "the demo will start here")


def memory() -> None:
    try:
        import psutil
        free = psutil.virtual_memory().available / 1e9
        level = OK if free > 1.5 else WARN
        check(level, f"{free:.1f} GB RAM free",
              "the demo needs roughly 300 MB without the trained models")
    except ImportError:
        check(WARN, "cannot measure free RAM", "psutil is not installed (optional)")


def network() -> None:
    try:
        with socket.create_connection(("1.1.1.1", 443), timeout=2):
            check(OK, "network reachable", "online features can work if keys are set")
    except OSError:
        check(WARN, "no network",
              "Expected in a demo room. Everything on the claim screen still\n"
              "        works: the engine and the gate never call out.")


def main() -> int:
    print("\n  Bima Sahayak — checking this machine\n")
    print(f"  project: {ROOT}\n")

    python_version()
    packages()
    frontend()
    engine_runs()
    models()
    keys()
    port()
    memory()
    network()

    width = max(len(w) for _, w, _ in results) + 2
    for level, what, detail in results:
        print(f"  [{level}] {what.ljust(width)}{detail if level == OK else ''}")
        if level != OK and detail:
            print(f"        {detail}")

    failures = [r for r in results if r[0] == BAD]
    print()
    if failures:
        print(f"  {len(failures)} thing(s) must be fixed before the demo runs.")
        print("  Each is explained above. docs/LAPTOP_SETUP.md has more detail.\n")
        return 1
    notes = sum(1 for r in results if r[0] == WARN)
    print("  The demo will run." + (f" {notes} optional thing(s) noted above.\n"
                                    if notes else "\n"))
    print("  Start it with:  python prototype/app.py\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
