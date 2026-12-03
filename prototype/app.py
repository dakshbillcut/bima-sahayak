"""Bima Sahayak — the demo server.

A thin socket layer over `bima.api.router.dispatch`. All the logic, validation
and error shaping live there, so they can be tested without binding a port;
this file only reads bytes, calls dispatch, and writes bytes.

    python prototype/app.py              # http://127.0.0.1:8000
    python prototype/app.py 8080         # a different port
    python prototype/app.py --no-browser # don't open a tab
    python prototype/app.py --host 0.0.0.0 --no-browser   # a hosted site (or BIMA_HOST,
                                         # PORT); behind a proxy set BIMA_TRUST_FORWARDED_FOR=1

It serves, in order of preference:

1. `web/dist/` — the built React frontend, when it exists;
2. `prototype/index.html` — the single-file UI, as a fallback.

The fallback is deliberate. The demo must run on a machine with Python and
nothing else, and a missing `npm run build` should cost the owner a prettier UI,
not the demo.

Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import mimetypes
import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.router import API_VERSION, dispatch  # noqa: E402
from bima.api.settings import SETTINGS  # noqa: E402

HERE = ROOT / "prototype"
WEB_DIST = ROOT / "web" / "dist"
MAX_BODY = 4 * 1024 * 1024          # a bill is kilobytes; refuse anything absurd
#: Uploads of a policy wording: the same 4 MiB body (a 3 MB PDF in base64), and a
#: plain message when a file is over it.
UPLOAD_PATHS = frozenset({"/api/site/upload", "/api/mypolicy/wording"})
TOO_LARGE = "The file is too large: upload a PDF of at most 3 MB."
#: Behind a hosting proxy (a Hugging Face Space) every request comes from the
#: proxy; the visitor's address is the first X-Forwarded-For entry. Only
#: trusted when BIMA_TRUST_FORWARDED_FOR=1 (or BIMA_TRUST_PROXY=1), since a
#: client can send the header itself.
TRUST_PROXY = any(os.environ.get(k, "").strip() in ("1", "true", "yes")
                  for k in ("BIMA_TRUST_FORWARDED_FOR", "BIMA_TRUST_PROXY"))


def _static_root() -> tuple[Path, str]:
    if (WEB_DIST / "index.html").exists():
        return WEB_DIST, "web/dist (built React frontend)"
    return HERE, "prototype/index.html (single-file fallback)"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "BimaSahayak/" + API_VERSION
    #: Seconds a client may take to send its request (a stalled upload is cut).
    timeout = 60

    def _client_ip(self) -> str:
        if TRUST_PROXY:
            fwd = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            if fwd:
                return fwd
        return self.client_address[0]

    # ---- plumbing --------------------------------------------------------

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):
            self.wfile.write(body)

    def _json(self, code: int, obj: dict) -> None:
        self._send(code, json.dumps(obj).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _serve_file(self, path: Path) -> None:
        ctype, _ = mimetypes.guess_type(path.name)
        self._send(200, path.read_bytes(), ctype or "application/octet-stream")

    # ---- routing ---------------------------------------------------------

    def do_GET(self) -> None:                                    # noqa: N802
        path = self.path.split("?", 1)[0]
        if path.startswith("/api/"):
            status, body = dispatch("GET", path, client_ip=self._client_ip())
            self._json(status, body)
            return

        root, _ = _static_root()
        if path in ("/", "/index.html"):
            self._serve_file(root / "index.html")
            return

        # Any other path: serve it from the static root if it resolves inside,
        # else fall back to index.html so a client-side router can handle it.
        candidate = (root / path.lstrip("/")).resolve()
        try:
            inside = candidate.is_relative_to(root.resolve())
        except AttributeError:                         # pragma: no cover (<3.9)
            inside = str(candidate).startswith(str(root.resolve()))
        if inside and candidate.is_file():
            self._serve_file(candidate)
        else:
            self._serve_file(root / "index.html")

    def do_POST(self) -> None:                                   # noqa: N802
        path = self.path.split("?", 1)[0]
        if not path.startswith("/api/"):
            self._json(404, {"error": f"no route for POST {path}"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._json(400, {"error": "Content-Length is not a number"})
            return
        if length > MAX_BODY:
            self._json(413, {"error": TOO_LARGE if path in UPLOAD_PATHS
                             else f"body over {MAX_BODY} bytes", "kind": "too_large"})
            return
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw or b"{}")
        except json.JSONDecodeError as exc:
            self._json(400, {"error": f"body is not valid JSON: {exc}",
                             "kind": "bad_request"})
            return
        if not isinstance(payload, dict):
            self._json(400, {"error": "body must be a JSON object", "kind": "bad_request"})
            return
        status, body = dispatch("POST", path, payload, client_ip=self._client_ip())
        self._json(status, body)

    def log_message(self, fmt: str, *args) -> None:
        return  # the console stays readable during a demo


def main() -> None:
    ap = argparse.ArgumentParser(description="Bima Sahayak demo server")
    ap.add_argument("port", nargs="?", type=int, default=int(os.environ.get("PORT") or 8000))
    ap.add_argument("--host", default=os.environ.get("BIMA_HOST") or "127.0.0.1")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    root, which = _static_root()
    caps = SETTINGS.capabilities()
    url = f"http://127.0.0.1:{args.port}"

    print("  Bima Sahayak — demo server")
    print("  " + "-" * 58)
    print("  Engine   bima.engine.claims.adjudicate   (deterministic)")
    print("  Gate     bima.eval.gate.gate             (deterministic)")
    print(f"  Serving  {which}")
    print(f"  Mode     {caps['mode']}  "
          f"(explanations: {caps['explanations']}, voice: {caps['voice']})")
    if caps["reason"]:
        print(f"           {caps['reason']}")
    if root == WEB_DIST:
        from bima.api.frontend import stale
        why = stale()
        if why:
            print(f"\n  WARNING  {why}")
    print(f"\n  Open {url}")
    print("  Ctrl-C to stop.\n")

    if not args.no_browser:
        with contextlib.suppress(Exception):
            webbrowser.open(url)

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
