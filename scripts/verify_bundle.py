"""Unpack `dist/bima-laptop.zip` somewhere clean and prove the demo runs there.

A zip that was never unpacked is a zip that does not work. This is the only
check that answers the question the owner actually has: *will this run on a
machine that is not this one?*

It unpacks to a temporary directory with no access to the project tree, starts
the server from the unpacked copy, and asserts the demo's headline figures.

    python scripts/verify_bundle.py
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / "dist" / "bima-laptop.zip"

EXPECTED = {"gross": 261000, "payable": 148275}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    if not ZIP.exists():
        print(f"  {ZIP} does not exist. Run scripts/make_bundle.py first.")
        return 1

    tmp = Path(tempfile.mkdtemp(prefix="bima_verify_"))
    try:
        print(f"  unpacking {ZIP.name} -> {tmp}")
        with zipfile.ZipFile(ZIP) as zf:
            zf.extractall(tmp)

        app = tmp / "prototype" / "app.py"
        if not app.exists():
            print("  FAIL: prototype/app.py is not in the zip")
            return 1

        port = free_port()
        env = dict(os.environ)
        env["BIMA_MODE"] = "offline"
        for key in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
                    "SARVAM_API_KEY"):
            env.pop(key, None)
        # Make sure it imports from the UNPACKED copy, not the project tree.
        env.pop("PYTHONPATH", None)

        print(f"  starting the unpacked server on port {port}")
        proc = subprocess.Popen(
            [sys.executable, str(app), str(port), "--no-browser"],
            cwd=tmp, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

        base = f"http://127.0.0.1:{port}"
        deadline = time.time() + 30
        ready = False
        while time.time() < deadline:
            if proc.poll() is not None:
                out = proc.stdout.read().decode(errors="ignore") if proc.stdout else ""
                print(f"  FAIL: the unpacked server exited early:\n{out}")
                return 1
            try:
                urllib.request.urlopen(f"{base}/api/health", timeout=1)  # noqa: S310
                ready = True
                break
            except (urllib.error.URLError, OSError, TimeoutError):
                time.sleep(0.3)
        if not ready:
            proc.kill()
            print("  FAIL: the unpacked server never became ready")
            return 1

        try:
            with urllib.request.urlopen(f"{base}/api/scenarios", timeout=10) as r:  # noqa: S310
                s = json.loads(r.read())["scenarios"][0]
            req = urllib.request.Request(
                f"{base}/api/adjudicate",
                data=json.dumps({"policy": s["policy"],
                                 "claim": s["claim"]}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=20) as r:          # noqa: S310
                body = json.loads(r.read())

            with urllib.request.urlopen(base, timeout=10) as r:          # noqa: S310
                page = r.read().decode("utf-8", errors="ignore")

            ok = True
            for key, want in EXPECTED.items():
                got = round(body[key])
                mark = "ok  " if got == want else "FAIL"
                ok &= got == want
                print(f"  [{mark}] {key}: {got:,} (expected {want:,})")

            flagged = body["gate"]["flagged"]
            print(f"  [{'ok  ' if not flagged else 'FAIL'}] gate passes the "
                  f"engine's own answer")
            ok &= not flagged

            served_react = "assets/index-" in page
            print(f"  [{'ok  ' if served_react else 'note'}] frontend: "
                  f"{'built React app' if served_react else 'single-file fallback'}")

            print("\n  The zip runs on a machine with no access to the project "
                  "tree.\n" if ok else "\n  The zip does NOT work.\n")
            return 0 if ok else 1
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
