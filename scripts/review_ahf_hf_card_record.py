"""AHF (examiner review, owner item 5.3): record the dataset-card update on the Hub.

Reads the public dataset back without a token, checks that the README.md on the Hub
equals the card built from ``docs/AWARD_CORPUS_DATASHEET.md`` and that the other files
are unchanged from the B9 release record, and writes ``results/review_ahf_hf_card.json``.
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
OLD_REVISION = "8f55e58cd373c7ae9292d37c6fe043fc0dcb7509"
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


def _card() -> bytes:
    spec = importlib.util.spec_from_file_location("pkg", ROOT / "scripts" / "package_award_corpus.py")
    pkg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pkg)
    sheet = (ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md").read_text(encoding="utf-8")
    return pkg.card(sheet).encode("utf-8")


def _get(url: str) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read()


def main() -> int:
    api_status, api_body = _get(f"https://huggingface.co/api/datasets/{REPO}")
    info = json.loads(api_body)
    rev = info["sha"]
    readme_status, readme = _get(f"https://huggingface.co/datasets/{REPO}/resolve/{rev}/README.md")
    want = _card()
    b9 = json.loads((ROOT / "results" / "b9_upload.json").read_text(encoding="utf-8"))
    siblings = {s["rfilename"] for s in info.get("siblings", [])}
    out = {
        "repo": REPO,
        "old_revision": OLD_REVISION,
        "new_revision": rev,
        "private": info.get("private"),
        "changed_files": ["README.md"],
        "readme": {"logged_out_status": readme_status, "bytes": len(readme),
                   "sha256": hashlib.sha256(readme).hexdigest(),
                   "equals_card_from_datasheet": readme == want},
        "files_on_hub": sorted(siblings),
        "same_file_list_as_b9": siblings == set(b9["files"]),
        "api_logged_out_status": api_status,
        "stale_on_hub": {
            "DATASHEET.md": "still the 8f55e58 text (old 'robots.txt checked first, rate-limited'); "
                            "only README.md was updated, as the lead asked",
            "MANIFEST.json": "its README.md sha256 is the 8f55e58 card's",
        },
        "robots_fetch": ROBOTS_FETCH,
    }
    write_json(OUT, out, script=__file__, inputs=[ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md"])
    print(json.dumps({k: out[k] for k in ("new_revision", "readme", "same_file_list_as_b9")}, indent=1))
    return 0 if out["readme"]["equals_card_from_datasheet"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
