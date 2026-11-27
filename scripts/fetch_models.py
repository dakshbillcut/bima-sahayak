"""Download the demo models from the private GitHub Release and verify them.

The models (442 MB: the entailment model, the outcome predictor, the BM25
index) are published as release ``models-v1`` on the private repository
(owner's decision, 14 Oct 2026). Every file is checked against
``data/manifests/models_manifest.json``, which is **committed to git**: the
trust anchor is the repository, not the release. A file whose sha256 does not
match is deleted, never loaded. Two of the files are Python pickles, and a
pickle can run code when loaded, so this check is a safety measure, not only
an integrity one.

**Login.** The repository is private, so a GitHub token with read access is
needed. Any one of these works, tried in this order:

1. ``GITHUB_TOKEN`` or ``GH_TOKEN`` in the environment;
2. ``gh auth login`` once, after which ``gh auth token`` supplies it;
3. Git Credential Manager (``git credential fill``), which already holds a
   token if ``git clone`` / ``git push`` to the repository has worked.

The token is never printed or written anywhere.

If the download host is blocked, copy the ``models/`` folder from the USB
stick instead, then run ``python scripts/fetch_models.py --verify-only``.

    python scripts/fetch_models.py                 # download what is missing, verify all
    python scripts/fetch_models.py --verify-only   # verify models/ in place
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "manifests" / "models_manifest.json"
MODELS = ROOT / "models"
REPO = "dakshbillcut/bima-sahayak"
TAG = "models-v1"
API = "https://api.github.com"


def asset_name(path: str) -> str:
    """Release asset names are flat: ``entailment/config.json`` -> ``entailment__config.json``."""
    return path.replace("/", "__")


def token() -> str:
    for var in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(var):
            return os.environ[var]
    if shutil.which("gh"):
        out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    out = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
                         capture_output=True, text=True)
    for line in out.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    sys.exit("No GitHub token found. Set GITHUB_TOKEN, run 'gh auth login', or sign in to "
             "GitHub through git once (docs/LAPTOP_SETUP.md).")


def request(url: str, tok: str, *, accept: str = "application/vnd.github+json",
            method: str = "GET", data: bytes | None = None,
            content_type: str | None = None) -> urllib.request.Request:
    req = urllib.request.Request(url, method=method, data=data)
    req.add_header("Authorization", f"Bearer {tok}")
    req.add_header("Accept", accept)
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if content_type:
        req.add_header("Content-Type", content_type)
    return req


def api_json(url: str, tok: str, **kw) -> dict:
    with urllib.request.urlopen(request(url, tok, **kw), timeout=60) as r:
        return json.loads(r.read() or b"{}")


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def artefacts() -> list[dict]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["artefacts"]


def verify(models_dir: Path = MODELS) -> list[str]:
    """Paths that are missing or do not match the committed manifest."""
    bad = []
    for a in artefacts():
        p = models_dir / a["path"]
        if not p.exists() or p.stat().st_size != a["bytes"] or sha256_of(p) != a["sha256"]:
            bad.append(a["path"])
    return bad


def download(models_dir: Path = MODELS) -> None:
    tok = token()
    try:
        release = api_json(f"{API}/repos/{REPO}/releases/tags/{TAG}", tok)
    except urllib.error.HTTPError as e:
        sys.exit(f"cannot read release {TAG} (HTTP {e.code}); is the token allowed to read "
                 f"{REPO}?")
    assets = {a["name"]: a for a in release.get("assets", [])}
    for a in artefacts():
        dest = models_dir / a["path"]
        if dest.exists() and sha256_of(dest) == a["sha256"]:
            print(f"  ok       {a['path']}")
            continue
        remote = assets.get(asset_name(a["path"]))
        if remote is None:
            sys.exit(f"release {TAG} has no asset {asset_name(a['path'])}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_suffix(dest.suffix + ".part")
        req = request(remote["url"], tok, accept="application/octet-stream")
        with urllib.request.urlopen(req, timeout=600) as r, part.open("wb") as fh:
            shutil.copyfileobj(r, fh, 1 << 20)
        if sha256_of(part) != a["sha256"]:
            part.unlink()
            sys.exit(f"sha256 mismatch for {a['path']}: deleted, not used")
        part.replace(dest)
        print(f"  fetched  {a['path']} ({a['bytes']:,} bytes, sha256 ok)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--dest", type=Path, default=MODELS)
    args = ap.parse_args()
    if not args.verify_only:
        download(args.dest)
    bad = verify(args.dest)
    if bad:
        sys.exit(f"{len(bad)} file(s) missing or not matching the manifest: {bad}")
    # The app loads models only when models/MANIFEST.json is there
    # (bima.api.models.get_provider), so a verified folder gets the committed
    # manifest, byte for byte. Written only after every hash matched.
    (args.dest / "MANIFEST.json").write_bytes(MANIFEST.read_bytes())
    print(f"all {len(artefacts())} model files present and verified against {MANIFEST.name}; "
          f"{args.dest / 'MANIFEST.json'} written")


if __name__ == "__main__":
    main()
