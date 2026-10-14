"""Publish the demo models as GitHub Release ``models-v1`` on the private repo.

Owner's decision, 14 Oct 2026. Uses the GitHub REST API (``gh`` cannot be
installed on the lab PC) with the token from ``fetch_models.token()``; the
token is never printed. Safe to re-run: the release is created once, and only
assets not already uploaded with the right size are uploaded. Every local file
is checked against the committed manifest before upload.

    python scripts/publish_models_release.py
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from fetch_models import (  # noqa: E402
    API,
    MODELS,
    REPO,
    TAG,
    api_json,
    artefacts,
    asset_name,
    request,
    token,
    verify,
)

BODY = ("Offline demo models (entailment, outcome predictor, BM25 index), 442 MB. "
        "Private release. Fetch with `python scripts/fetch_models.py`, which verifies every "
        "file against data/manifests/models_manifest.json in the repository. "
        "Build records: models/build_records/ (also attached).")


def main() -> None:
    bad = verify(MODELS)
    if bad:
        sys.exit(f"local models do not match the committed manifest, not publishing: {bad}")
    tok = token()
    try:
        release = api_json(f"{API}/repos/{REPO}/releases/tags/{TAG}", tok)
        print(f"release {TAG} exists ({release['html_url']})")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        payload = json.dumps({"tag_name": TAG, "target_commitish": "main",
                              "name": "Demo models v1", "body": BODY,
                              "draft": False, "prerelease": False}).encode()
        release = api_json(f"{API}/repos/{REPO}/releases", tok, method="POST", data=payload,
                           content_type="application/json")
        print(f"created release {TAG} ({release['html_url']})")
    have = {a["name"]: a["size"] for a in release.get("assets", [])}
    upload_base = release["upload_url"].split("{")[0]
    files = [(a["path"], a["bytes"]) for a in artefacts()]
    files += [(f"build_records/{p.name}", p.stat().st_size)
              for p in sorted((MODELS / "build_records").glob("*.json"))]
    files.append(("MANIFEST.json", (MODELS / "MANIFEST.json").stat().st_size))
    for rel, size in files:
        name = asset_name(rel)
        if have.get(name) == size:
            print(f"  present  {name}")
            continue
        data = (MODELS / rel).read_bytes()
        url = f"{upload_base}?{urllib.parse.urlencode({'name': name})}"
        req = request(url, tok, method="POST", data=data, content_type="application/octet-stream")
        with urllib.request.urlopen(req, timeout=1800) as r:
            got = json.loads(r.read())
        if got.get("size") != size:
            sys.exit(f"upload of {name} reported {got.get('size')} bytes, expected {size}")
        print(f"  uploaded {name} ({size:,} bytes)")
    print("done")


if __name__ == "__main__":
    main()
