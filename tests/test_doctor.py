"""scripts/doctor.py and the laptop zip agree on the data the screens read.

The doctor reports each runtime data file a screen needs; the laptop zip must
carry every one, or the owner's laptop shows "not on this machine" on screens
that work in the checkout. A8 found the zip carried only data/precedents and
data/term_flags, so My policy, Ask, the scores, the scorecard, porting and the
ULIP screen would all have failed after a clean unpack.
"""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_laptop_zip_carries_every_runtime_file_the_doctor_checks():
    doctor, bundle = _load("doctor"), _load("make_bundle")
    trees, files = bundle.LAPTOP_TREES, set(bundle.LAPTOP_FILES)
    uncovered = [rel for rel, _ in doctor.RUNTIME_DATA
                 if rel not in files and not any(rel == t or rel.startswith(t + "/")
                                                 for t in trees)]
    assert not uncovered, f"the laptop zip would not carry: {uncovered}"


def test_every_runtime_file_is_committed():
    """A file the laptop needs must come from git, not from this machine."""
    doctor = _load("doctor")
    for rel, _ in doctor.RUNTIME_DATA:
        tracked = subprocess.run(["git", "ls-files", "--", rel], cwd=ROOT,
                                 capture_output=True, text=True).stdout.strip()
        assert tracked, f"{rel} is not tracked in git"


def test_the_model_download_travels_with_the_zip():
    bundle = _load("make_bundle")
    assert {"scripts/fetch_models.py", "data/manifests/models_manifest.json"} <= set(
        bundle.LAPTOP_FILES)


def test_the_doctor_survives_a_console_that_cannot_print_the_rupee_sign():
    """A8: on a cp1252 console (a redirected Windows shell) the doctor
    crashed with UnicodeEncodeError on the ₹ in its own uharfbuzz line, so the
    one script meant to explain problems became one."""
    import os
    import sys
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "BIMA_MODE": "offline"}
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "doctor.py")], cwd=ROOT,
                         env=env, capture_output=True, timeout=300)
    assert b"Traceback" not in out.stderr, out.stderr.decode("cp1252", "replace")[-800:]
    assert out.returncode in (0, 1)
    assert b"the engine computes the demo claim" in out.stdout


def test_the_openrouter_key_check_does_not_need_httpx(monkeypatch):
    """A8 part 2 (clean unpack, 28 Nov): in a fresh venv with only
    requirements-demo.txt, the doctor crashed with ModuleNotFoundError: httpx.
    Its key check imported bima.models.llm, which imports the HTTP client at
    module level, only to read one environment variable."""
    import sys
    monkeypatch.setitem(sys.modules, "httpx", None)
    monkeypatch.delitem(sys.modules, "bima.models.llm", raising=False)
    from bima.bills import vision
    monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
    assert vision.has_key() is True


def test_the_doctor_runs_with_only_the_demo_requirements():
    """The same crash end to end: the doctor run with httpx unimportable."""
    import os
    import sys
    doctor = ROOT / "scripts" / "doctor.py"
    code = ("import runpy, sys; sys.modules['httpx'] = None; "
            f"sys.argv = [{str(doctor)!r}]; runpy.run_path({str(doctor)!r}, run_name='__main__')")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "BIMA_MODE": "offline"}
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                         capture_output=True, timeout=300)
    assert b"Traceback" not in out.stderr, out.stderr.decode("utf-8", "replace")[-800:]
    assert out.returncode in (0, 1)
    assert b"the engine computes the demo claim" in out.stdout
