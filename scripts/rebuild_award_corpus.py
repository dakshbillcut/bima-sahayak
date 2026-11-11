"""Rebuild the Ombudsman awards corpus from its sources and compare with a release.

    python rebuild_award_corpus.py --sources award_sources.csv --release awards.jsonl --work ./rebuild

1. Downloads every PDF in ``award_sources.csv`` (the live URL first, then the
   Internet Archive URL), one request at a time with a pause, into ``--work``.
2. Checks each file's SHA-256 against the manifest; a mismatch is reported and
   the file is not used.
3. Re-parses the verified PDFs with ``bima.parsing.award_parser.parse_document``
   (needs this repository's ``src`` on PYTHONPATH).
4. Compares with the release by ``award_id``: present in both with identical
   text, present in both with different text, only in the release, only in the
   rebuild.

It does not promise byte-identical files: outcome labels in the release were
rewritten on 17 Sep 2026 by a reclassification whose exact code version was
not recorded (see the datasheet). The comparison says how much differs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import urllib.request
from pathlib import Path

UA = "bima-sahayak-rebuild/1.0 (research corpus verification)"


def fetch(url: str) -> bytes | None:
    if not url:
        return None
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except Exception as err:  # noqa: BLE001 - report and try the next source
        print(f"    failed {url[:90]}: {err}")
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", required=True)
    ap.add_argument("--release", required=True)
    ap.add_argument("--work", default="rebuild")
    ap.add_argument("--pause", type=float, default=2.0)
    a = ap.parse_args()
    work = Path(a.work)
    verified, bad, missing = [], [], []
    with open(a.sources, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        dest = work / r["folder"] / r["file"]
        if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == r["sha256"]:
            verified.append(dest)
            continue
        blob = fetch(r["url"]) or fetch(r["archive_url"])
        time.sleep(a.pause)
        if blob is None:
            missing.append(r["file"])
            continue
        if hashlib.sha256(blob).hexdigest() != r["sha256"]:
            bad.append(r["file"])
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blob)
        verified.append(dest)
    print(f"sources {len(rows)}: verified {len(verified)}, hash mismatch {len(bad)}, "
          f"unavailable {len(missing)}")

    from bima.parsing.award_parser import parse_document
    rebuilt = {}
    for pdf in verified:
        for award in parse_document(pdf):
            rebuilt[award.award_id] = award.full_text
    released = {}
    with open(a.release, encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            released[r["award_id"]] = r.get("full_text", "")
    both = released.keys() & rebuilt.keys()
    same = sum(released[i] == rebuilt[i] for i in both)
    report = {"sources": len(rows), "verified": len(verified), "hash_mismatch": bad,
              "unavailable": missing, "released": len(released), "rebuilt": len(rebuilt),
              "in_both_same_text": same, "in_both_different_text": len(both) - same,
              "only_in_release": len(released.keys() - rebuilt.keys()),
              "only_in_rebuild": len(rebuilt.keys() - released.keys())}
    (work / "rebuild_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if not isinstance(v, list)}, indent=1))


if __name__ == "__main__":
    main()
