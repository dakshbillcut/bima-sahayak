"""AHF (examiner review, owner item 5.3): record the dataset-card update on the Hub.

Reads the public dataset back without a token and checks that README.md and DATASHEET.md
on the Hub equal what ``scripts/package_award_corpus.py`` builds from
``docs/AWARD_CORPUS_DATASHEET.md``, that MANIFEST.json lists their hashes, and that every
data file is unchanged since revision fb15e68 and matches MANIFEST.json. Writes
``results/review_ahf_hf_card.json``.
The robots.txt fetch (one request, 28 Nov 2026) is recorded as given on the command line;
this script makes no request to cioins.co.in.

    python scripts/review_ahf_hf_card_record.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

REPO = "dakshchpra12/bima-sahayak-ombudsman-awards"
RELEASE_REVISION = "8f55e58cd373c7ae9292d37c6fe043fc0dcb7509"   # B9 public release (N-B9-2)
CARD_REVISION = "fb15e68daaf5eb6a01b5caeaf0c4751483b9232e"      # README.md corrected (AHF, 28 Nov)
TEXT_FILES = ("README.md", "DATASHEET.md", "MANIFEST.json")
OUT = ROOT / "results" / "review_ahf_hf_card.json"
ROBOTS_FETCH = {
    "url": "https://www.cioins.co.in/robots.txt",
    "request_utc": "2026-11-28T15:24:31Z",
    "server_date": "Sat, 28 Nov 2026 15:24:35 GMT",
    "client": "curl, user agent 'Mozilla/5.0 (compatible; research-client)', one GET, no redirects",
    "status": 404,
    "body_bytes": 0,
    "body_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "reading": "no robots.txt exists",
    "earlier_fetch": "RF, 2026-11-28T01:40:44Z, 404 (reports/review/RF.md)",
}


def local_build() -> dict[str, bytes]:
    """README.md and DATASHEET.md exactly as scripts/package_award_corpus.py builds them."""
    spec = importlib.util.spec_from_file_location("pkg", ROOT / "scripts" / "package_award_corpus.py")
    pkg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pkg)
    sheet = (ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md").read_bytes()   # package: shutil.copy
    return {"DATASHEET.md": sheet, "README.md": pkg.card(sheet.decode("utf-8")).encode("utf-8")}


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _get(url: str) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.status, r.read()


def _tree(rev: str) -> dict[str, dict]:
    """Logged-out file listing at a revision: git blob id and, for LFS files, the sha256."""
    from huggingface_hub import HfApi
    out = {}
    for t in HfApi(token=False).list_repo_tree(REPO, repo_type="dataset", revision=rev, expand=True):
        lfs = getattr(t, "lfs", None)
        out[t.path] = {"size": t.size, "blob_id": t.blob_id, "lfs_sha256": lfs.sha256 if lfs else None}
    return out


def main() -> int:
    api_status, api_body = _get(f"https://huggingface.co/api/datasets/{REPO}")
    info = json.loads(api_body)
    rev = info["sha"]
    want = local_build()
    texts, ok = {}, True
    for name in TEXT_FILES:
        status, body = _get(f"https://huggingface.co/datasets/{REPO}/resolve/{rev}/{name}")
        texts[name] = body
    manifest = json.loads(texts["MANIFEST.json"])
    files = {}
    for name in ("README.md", "DATASHEET.md"):
        hub = texts[name]
        entry = manifest["files"][name]
        files[name] = {"bytes": len(hub), "sha256": _sha(hub), "equals_local_build": hub == want[name],
                       "manifest_entry_matches": entry == {"bytes": len(hub), "sha256": _sha(hub),
                                                           "over_50MB": False}}
        ok &= files[name]["equals_local_build"] and files[name]["manifest_entry_matches"]
    files["MANIFEST.json"] = {"bytes": len(texts["MANIFEST.json"]), "sha256": _sha(texts["MANIFEST.json"])}
    now, card_rev = _tree(rev), _tree(CARD_REVISION)
    data = sorted(set(now) - set(TEXT_FILES) - {".gitattributes"})
    data_check = {}
    for name in data:
        unchanged = now[name] == card_rev.get(name)
        if now[name]["lfs_sha256"]:
            sha = now[name]["lfs_sha256"]
        else:
            sha = _sha(_get(f"https://huggingface.co/datasets/{REPO}/resolve/{rev}/{name}")[1])
        in_manifest = manifest["files"].get(name, {})
        data_check[name] = {"sha256": sha, "unchanged_since_fb15e68": unchanged,
                            "matches_manifest": in_manifest.get("sha256") == sha
                            and in_manifest.get("bytes") == now[name]["size"]}
        ok &= unchanged and data_check[name]["matches_manifest"]
    gitattributes_unchanged = now.get(".gitattributes") == card_rev.get(".gitattributes")
    ok &= gitattributes_unchanged and set(now) == set(card_rev)
    out = {
        "repo": REPO,
        "release_revision": RELEASE_REVISION,
        "card_revision": CARD_REVISION,
        "new_revision": rev,
        "private": info.get("private"),
        "commits": ["8f55e58: B9 release (squashed)", "fb15e68: README.md corrected",
                    "484d3b4: DATASHEET.md and MANIFEST.json refreshed (owner's approval, 28 Nov)"],
        "api_logged_out_status": api_status,
        "text_files": files,
        "data_files": data_check,
        "gitattributes_unchanged": gitattributes_unchanged,
        "same_file_list_as_fb15e68": set(now) == set(card_rev),
        "all_checks_pass": bool(ok),
        "robots_fetch": ROBOTS_FETCH,
    }
    write_json(OUT, out, script=__file__, inputs=[ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md"])
    print(json.dumps({k: out[k] for k in ("new_revision", "text_files", "data_files", "all_checks_pass")},
                     indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
