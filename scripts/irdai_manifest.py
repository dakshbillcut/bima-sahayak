"""Check the owner's IRDAI downloads against SOURCES.txt and hash every file.

The files were downloaded by hand through the owner's browser (agents do not
fetch from irdai.gov.in; its robots.txt disallows it). This script only reads
what is on disk:

* every file SOURCES.txt names must exist; every file on disk must be named;
* each file's SHA-256 and size go to data/manual/irdai/MANIFEST.sha256
  (``sha256  bytes  path``), written both in the data checkout and here.

    BIMA_DATA_ROOT=<data checkout> python scripts/irdai_manifest.py
"""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
IRDAI = DATA / "data" / "manual" / "irdai"


def listed(sources: Path) -> dict[str, str]:
    out = {}
    for line in sources.read_text(encoding="utf-8").splitlines():
        if " | " not in line or line.startswith("file |"):
            continue
        path, url = (p.strip() for p in line.split(" | ", 1))
        out[path] = url
    return out


def main() -> int:
    sources = IRDAI / "SOURCES.txt"
    if not sources.exists():
        print(f"no SOURCES.txt at {sources}")
        return 1
    named = listed(sources)
    on_disk = sorted(p.relative_to(IRDAI).as_posix() for p in IRDAI.rglob("*")
                     if p.is_file() and p.name not in ("SOURCES.txt", "MANIFEST.sha256"))
    missing = sorted(set(named) - set(on_disk))
    unlisted = sorted(set(on_disk) - set(named))
    lines = []
    for rel in on_disk:
        data = (IRDAI / rel).read_bytes()
        lines.append(f"{hashlib.sha256(data).hexdigest()}  {len(data):>10}  {rel}")
    text = ("# SHA-256, bytes, path (relative to data/manual/irdai/). Built by\n"
            "# scripts/irdai_manifest.py from the owner's downloads of 2026-11-15.\n"
            + "\n".join(lines) + "\n")
    for target in {IRDAI / "MANIFEST.sha256", ROOT / "data" / "manual" / "irdai" / "MANIFEST.sha256"}:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    print(f"named in SOURCES.txt: {len(named)}; on disk: {len(on_disk)}")
    print(f"missing (named, not on disk): {missing or 'none'}")
    print(f"unlisted (on disk, not named): {unlisted or 'none'}")
    return 0 if not missing else 2


if __name__ == "__main__":
    sys.exit(main())
