"""Harvest policy documents for every insurer through the Wayback CDX index.

Why this rather than crawling. Three of the largest insurers refuse automated
access outright — Star Health, Care Health and ICICI Lombard return 403
"Access Denied" to httpx *and* to headless Chromium, which is an enterprise
WAF detecting automation rather than a header problem. Escalating against that
would be both fragile and rude.

The CDX index sidesteps it entirely, and has already worked three times on
this project: it recovered the Ombudsman award archive (163 of 167 files came
from snapshots, only 4 were still live), the PMJAY HBP master and the CGHS
rate lists, all after direct fetching failed.

It is also simply a better harvest. CDX enumerates every PDF ever published on
a domain, including documents withdrawn when a product was retired — which for
a project matching 2004-2014 ombudsman awards to the policies they turned on
is the difference between finding the wording and not.

Covers all 53 registered insurers: health, general and **life**, the last of
which had no coverage at all despite the award corpus being 60% life.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.insurer_crawler import (  # noqa: E402
    HEALTH_PAT,
    UIN_PAT,
    classify,
)
from bima.acquisition.insurer_registry import ALL  # noqa: E402

CDX = "http://web.archive.org/cdx/search/cdx"
UA = "bima-sahayak-research/0.1 (academic research; polite)"
OUT = ROOT / "data" / "manifests" / "insurer_docs_wayback.csv"

#: Life-product vocabulary, so life wordings can be told from health ones
#: without relying on the filename saying so.
LIFE_PAT = re.compile(
    r"(?i)term\s*(?:plan|insurance|assurance)|endowment|money\s*back|whole\s*life"
    r"|ulip|unit\s*linked|annuit|pension|retirement|child\s*plan|jeevan"
    r"|guaranteed\s*(?:income|return)|savings\s*plan|maturity\s*benefit"
    r"|death\s*benefit|life\s*cover|sampoorn|smart\s*life|assured\s*income")


#: URLs that are not documents. Wayback archives whatever was requested,
#: including penetration-test traffic: kotaklife.com was probed with XSS
#: payloads (`'"><svg/onload=fetch`), Java deserialization strings
#: (`${(new java.lang.ProcessBuilder`) and SQL injection (`') from dual`), and
#: all of it is in the index as "URLs ending .pdf".
#:
#: They are junk, and they are actively harmful: the embedded quotes and
#: commas break CSV round-tripping, which silently corrupted a 44,162-row
#: manifest down to 28,308 rows on the next read.
JUNK_URL = re.compile(
    r"""[<>"'`{}|\\^]"""                      # characters no real URL path has
    r"|%3C|%3E|%22|%27|%60|%7B|%7D"           # their encoded forms
    r"|java\.lang|java\.io|ProcessBuilder"
    r"|from\s+dual|onload=|eval\(|compile\("
    r"|oastify|burpcollaborator|\.\./",
    re.I,
)


def is_plausible_document(url: str) -> bool:
    """Reject scanner artefacts and anything that cannot round-trip cleanly."""
    if len(url) > 500:
        return False
    return not JUNK_URL.search(url)


def domains_for(insurer) -> list[str]:
    """Registrable hosts to sweep, derived from the seed URLs."""
    hosts: list[str] = []
    for url in insurer.seeds:
        host = urlparse(url).netloc
        if not host:
            continue
        bare = host[4:] if host.startswith("www.") else host
        for candidate in (bare, f"www.{bare}"):
            if candidate not in hosts:
                hosts.append(candidate)
    return hosts


def cdx_pdfs(domain: str, *, retries: int = 7,
             limit: int = 40_000) -> tuple[list[dict], str]:
    """Query the CDX index, patiently. Returns (rows, status).

    ``status`` is "ok" or "throttled", and the distinction is the point.

    The archive rate-limits hard, answering 429, 503, 504 or a bare connection
    reset. An earlier run gave up after four tries at six-second intervals and
    recorded "0 PDFs archived" for four insurers. That was false: a direct test
    later returned 503 even for ``cioins.co.in``, a domain already harvested
    successfully the same day, while ``licindia.in`` succeeded in the middle of
    the same sequence. The archive was throttling, not empty.

    Writing 0 into the manifest for a throttled domain is worse than failing,
    because it looks like a finding. A throttled domain is now reported as
    unknown and left for a later pass.
    """
    params = {
        "url": f"{domain}/*",
        "fl": "original,timestamp,statuscode,length",
        "collapse": "urlkey",
        "filter": "original:.*\\.(pdf|PDF)$",
        "output": "text",
        "limit": str(limit),
    }
    url = f"{CDX}?{urllib.parse.urlencode(params)}"
    text: str | None = None

    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=300) as resp:
                text = resp.read().decode("utf-8", errors="replace")
            break
        except urllib.error.HTTPError as err:
            # 429/503/504 all mean "slow down", not "no data".
            throttle = err.code in (429, 503, 504)
            wait = 45 * (attempt + 1) if throttle else 12 * (attempt + 1)
            if attempt == retries - 1:
                print(f"      THROTTLED {domain}: HTTP {err.code} after {retries} tries")
                return [], "throttled"
            print(f"      {domain}: HTTP {err.code}, waiting {wait}s "
                  f"(try {attempt + 2}/{retries})")
            time.sleep(wait)
        except Exception as err:  # noqa: BLE001 - connection reset, timeout
            if attempt == retries - 1:
                print(f"      THROTTLED {domain}: {type(err).__name__}")
                return [], "throttled"
            wait = 20 * (attempt + 1)
            print(f"      {domain}: {type(err).__name__}, waiting {wait}s "
                  f"(try {attempt + 2}/{retries})")
            time.sleep(wait)

    if text is None:
        return [], "throttled"

    rows = []
    for line in text.splitlines():
        parts = line.split(" ")
        if len(parts) == 4:
            rows.append(dict(zip(
                ["original", "timestamp", "statuscode", "length"], parts, strict=True)))
    return rows, "ok"


def merge_rows(existing: dict[str, dict], fresh: list[dict],
               target_keys: set[str]) -> dict[str, dict]:
    """Combine a previous manifest with this run's rows.

    Prior rows survive **unless** they belong to an insurer this run is
    re-harvesting, in which case the fresh data replaces them.

    Extracted and tested because getting it wrong destroys data silently. The
    checkpoint rewrites the whole file, so a naive version running
    ``--line general`` erased 44,162 life rows that a ``--line life`` run had
    just spent two hours collecting.
    """
    merged = {url: row for url, row in existing.items()
              if row.get("insurer") not in target_keys}
    for row in fresh:
        merged[row["url"]] = row
    return merged


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--line", default=None, choices=["health", "life", "general"])
    ap.add_argument("--only", default=None)
    ap.add_argument("--delay", type=float, default=2.5)
    args = ap.parse_args()

    targets = ALL
    if args.line:
        targets = [i for i in targets if i.line == args.line]
    if args.only:
        keys = {k.strip() for k in args.only.split(",")}
        targets = [i for i in targets if i.key in keys]

    print(f"sweeping {len(targets)} insurers through the Wayback CDX index\n")

    rows: list[dict] = []
    per_insurer = Counter()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = ["insurer", "line", "url", "wayback_url", "filename", "doc_type",
              "is_health", "is_life", "uin", "bytes", "timestamp", "is_pdf"]

    # Rows from previous runs, keyed by URL. The checkpoint rewrites the whole
    # file, so without this a `--line general` run would erase the 44,162 life
    # rows a `--line life` run had just spent two hours collecting. Merging
    # means any invocation is safe in any order.
    # Rows whose doc_type is not one of the six known values are the signature
    # of a broken CSV round-trip, not real data. Carrying them forward
    # propagates the corruption into every later run, so they are dropped on
    # read and the count is reported. See scripts/repair_wayback_manifest.py.
    valid_types = {"wording", "cis", "brochure", "filing", "form", "other"}
    existing: dict[str, dict] = {}
    if OUT.exists():
        corrupt = 0
        with OUT.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                url = (row.get("url") or "").strip()
                if not url or row.get("doc_type") not in valid_types:
                    corrupt += 1
                    continue
                existing[url] = row
        if existing:
            print(f"merging into {len(existing)} rows from previous runs")
        if corrupt:
            print(f"  dropped {corrupt} corrupted row(s) on read "
                  f"(doc_type not a known value)")
        print()

    # Only drop prior rows for insurers this run is actually re-harvesting.
    target_keys = {i.key for i in targets}

    def checkpoint() -> None:
        merged = merge_rows(existing, rows, target_keys)
        with OUT.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for row in merged.values():
                w.writerow({k: row.get(k, "") for k in fields})

    throttled: list[str] = []

    for n, insurer in enumerate(targets, 1):
        seen: dict[str, dict] = {}
        statuses: list[str] = []
        for domain in domains_for(insurer):
            got, status = cdx_pdfs(domain)
            statuses.append(status)
            for r in got:
                seen.setdefault(r["original"], r)
            time.sleep(args.delay)

        # Only believe "this insurer has no archived PDFs" when at least one
        # query actually succeeded.
        if not seen and "ok" not in statuses:
            throttled.append(insurer.key)
            print(f"  [{n:2d}/{len(targets)}] {insurer.key:<26} {insurer.line:<8} "
                  f"THROTTLED — retry later, not recorded as empty")
            continue

        for url, rec in seen.items():
            if not is_plausible_document(url):
                continue
            decoded = unquote(url)
            name = unquote(urlparse(url).path).rsplit("/", 1)[-1]
            uin = UIN_PAT.search(decoded.upper())
            doc_type = classify(decoded)
            rows.append({
                "insurer": insurer.key,
                "line": insurer.line,
                "url": url,
                "wayback_url": f"https://web.archive.org/web/{rec['timestamp']}id_/{url}",
                "filename": name,
                "doc_type": doc_type,
                "is_health": int(bool(HEALTH_PAT.search(decoded))),
                "is_life": int(bool(LIFE_PAT.search(decoded))),
                "uin": uin.group(1) if uin else "",
                "bytes": rec["length"] if rec["length"].isdigit() else "",
                "timestamp": rec["timestamp"],
                "is_pdf": 1,
            })
        per_insurer[insurer.key] = len(seen)
        checkpoint()
        print(f"  [{n:2d}/{len(targets)}] {insurer.key:<26} {insurer.line:<8} "
              f"{len(seen):6d} PDFs  (total {len(rows)})")

    print(f"\n{'=' * 72}")
    print(f"  {len(rows)} archived PDFs across {len(per_insurer)} insurers")
    by_line = Counter(r["line"] for r in rows)
    by_type = Counter(r["doc_type"] for r in rows)
    print(f"  by line : {dict(by_line)}")
    print(f"  by type : {dict(by_type)}")
    print(f"  wording+cis: {by_type['wording'] + by_type['cis']}")
    print(f"  health-flagged {sum(r['is_health'] for r in rows)}, "
          f"life-flagged {sum(r['is_life'] for r in rows)}")
    print(f"  distinct UINs: {len({r['uin'] for r in rows if r['uin']})}")

    print("\n  top insurers by archived PDFs")
    for key, c in per_insurer.most_common(15):
        print(f"    {key:<28} {c:6d}")
    empty = [k for k, c in per_insurer.items() if c == 0]
    if empty:
        print(f"\n  genuinely nothing archived for: {', '.join(empty)}")
    if throttled:
        print(f"\n  THROTTLED, retry later ({len(throttled)}): "
              f"{', '.join(throttled)}")
        print("  These were NOT recorded as empty. The archive answers 429/503")
        print("  under load and a zero here would be a false finding.")
    print(f"\n  -> {OUT}")


if __name__ == "__main__":
    main()
