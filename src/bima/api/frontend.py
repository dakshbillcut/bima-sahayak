"""Is the built frontend (``web/dist``) built from the current ``web/src``?

29 Nov 2026, the chatbot diagnosis: the main checkout's ``web/dist`` was built
at 23:41 on 27 Nov, before the "Find a policy" screen and the 28 Nov "total
bill" form were merged, and ``prototype/app.py`` served it without a word. So
``npm run build`` now writes ``web/dist/build-stamp.json`` with a SHA-256 of the
sources (``web/vite.config.ts``, the same recipe as ``source_hash`` here), and
the server and ``scripts/doctor.py`` say plainly when the two differ.

The recipe: every file under ``web/src`` plus ``web/index.html``,
``web/package.json`` and ``web/vite.config.ts``, in sorted order of their path
relative to ``web/`` (forward slashes); for each, the path, a NUL byte, the
file's bytes and a NUL byte go into one SHA-256.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WEB = ROOT / "web"
EXTRA = ("index.html", "package.json", "vite.config.ts")
STAMP = "build-stamp.json"


def source_files(web: Path = WEB) -> list[Path]:
    files = [p for p in (web / "src").rglob("*") if p.is_file()]
    files += [web / name for name in EXTRA if (web / name).is_file()]
    return sorted(files, key=lambda p: p.relative_to(web).as_posix())


def source_hash(web: Path = WEB) -> str:
    h = hashlib.sha256()
    for p in source_files(web):
        h.update(p.relative_to(web).as_posix().encode("utf-8") + b"\0")
        h.update(p.read_bytes() + b"\0")
    return h.hexdigest()


def stale(web: Path = WEB) -> str | None:
    """None when ``web/dist`` matches ``web/src`` (or there is no source to
    compare, as in the laptop zip, or no build at all); otherwise one line
    saying what to do."""
    dist = web / "dist"
    if not (dist / "index.html").exists() or not (web / "src").is_dir():
        return None
    try:
        stamp = json.loads((dist / STAMP).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ("web/dist has no build stamp, so it may be older than web/src: "
                "rebuild it with  cd web && npm run build")
    if stamp.get("sha256") != source_hash(web):
        return ("web/dist was built from older web/src (screens may be missing or out of "
                "date): rebuild it with  cd web && npm run build")
    return None
