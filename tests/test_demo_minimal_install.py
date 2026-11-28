"""Every recorded endpoint answers on a laptop with only requirements-demo.txt.

A8 part 2 (clean unpack of dist/bima-laptop.zip into a fresh venv, 28 Nov):
the core claim worked, but the doctor crashed (httpx) and the appeal letter
returned a server error (pymupdf, imported at module level by the award
parser only to open PDFs). LAPTOP_SETUP calls both packages optional.

The check runs scripts/make_fixtures.py and scripts/make_porting_fixtures.py,
which call every endpoint the UI fixtures record and assert each returns 200,
in a subprocess whose imports
are limited to the standard library, the demo requirements and bima itself.
The fixtures go to a temporary folder, never to web/fixtures.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: requirements-demo.txt and what pip pulls in with it (seen in a fresh venv).
DEMO_PACKAGES = ("pydantic", "pydantic_core", "typing_extensions", "annotated_types",
                 "typing_inspection", "uharfbuzz", "bima")

GUARD = r"""
import importlib.abc, json, runpy, sys
from pathlib import Path
ALLOWED = set(sys.stdlib_module_names) | set({packages!r}) | {{"_distutils_hack"}}
class OnlyDemo(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] not in ALLOWED:
            raise ModuleNotFoundError(f"No module named {{name!r}} (demo install)")
        return None
sys.meta_path.insert(0, OnlyDemo())
sys.path.insert(0, {src!r})
sys.argv = [{script!r}]
mod = runpy.run_path({script!r}, run_name="fixtures")
g = mod["main"].__globals__
g["OUT"] = Path({out!r})
def write(name, body):
    (g["OUT"] / (name + ".json")).write_text(json.dumps(body), encoding="utf-8")
g["write"] = write
mod["main"]()
porting = runpy.run_path({porting!r}, run_name="fixtures")
porting["main"].__globals__["FIXTURES"] = Path({out!r})
porting["main"]()
"""


def test_every_fixture_endpoint_answers_with_only_the_demo_requirements(tmp_path):
    code = GUARD.format(packages=DEMO_PACKAGES, src=str(ROOT / "src"),
                        script=str(ROOT / "scripts" / "make_fixtures.py"),
                        porting=str(ROOT / "scripts" / "make_porting_fixtures.py"),
                        out=str(tmp_path))
    env = {k: v for k, v in os.environ.items()
           if k not in {"ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
                        "SARVAM_API_KEY", "OPENROUTER_API_KEY", "PYTHONPATH"}}
    env.update(BIMA_MODE="offline", PYTHONIOENCODING="utf-8")
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env,
                         capture_output=True, timeout=600)
    err = out.stderr.decode("utf-8", "replace")
    assert out.returncode == 0, err[-1500:]
    written = {p.stem for p in tmp_path.glob("*.json")}
    recorded = {p.stem for p in (ROOT / "web" / "fixtures").glob("*.json")} - {"_PROVENANCE"}
    assert recorded <= written, f"not recorded: {sorted(recorded - written)}"
