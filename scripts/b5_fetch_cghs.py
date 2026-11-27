"""B5 (27 Nov 2026): look for CGHS's city-tier rate lists on the scheme's own site, politely.

The advisor's basket prices claims at CGHS 2020 NABH rates times a private
price level (``docs/ADVISOR.md`` section 2). CGHS revised its rates in
October 2025 with separate lists for X, Y and Z cities. This script looks for
those lists on cghs.mohfw.gov.in (the Ministry of Health and Family Welfare's
CGHS site: a primary government source, not irdai.gov.in), under the same
rules as the insurer crawls: robots.txt first, one request every 2 s, every
request in ``data/census/crawl_log_cghs.csv``, stop on a block. It only lists
and downloads; nothing is parsed here.

    python scripts/b5_fetch_cghs.py discover
    python scripts/b5_fetch_cghs.py fetch <url> [<url> ...]   # after reading the listing

Output: ``results/b5_cghs_fetch.json``; files in ``data/raw/reference/cghs_2025/``.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.acquisition.polite import BLOCK, HREF, TAG, USER_AGENT, PoliteCrawler  # noqa: E402
from bima.runprov import write_json  # noqa: E402

LOG = ROOT / "data" / "census" / "crawl_log_cghs.csv"
RESULT = ROOT / "results" / "b5_cghs_fetch.json"
OUT = ROOT / "data" / "raw" / "reference" / "cghs_2025"
HOST = "cghs.mohfw.gov.in"
SEEDS = ["https://cghs.mohfw.gov.in/", "https://cghs.mohfw.gov.in/faces/rate-list"]
RATE = re.compile(r"(?i)rate|tariff|package|x[\s_-]*city|y[\s_-]*city|z[\s_-]*city|tier")


def _load() -> dict:
    return json.loads(RESULT.read_text(encoding="utf-8")) if RESULT.exists() else {"pages": [], "files": []}


def discover() -> None:
    res = _load()
    c = PoliteCrawler(LOG)
    try:
        rp, why = c.robots("cghs", f"https://{HOST}/")
        res["robots"] = why
        if rp is None:
            res["status"] = "blocked at robots.txt"
            return
        queue, seen = list(SEEDS), set()
        while queue and len(seen) < 8:
            url = queue.pop(0)
            if url in seen:
                continue
            seen.add(url)
            if not rp.can_fetch(USER_AGENT, url):
                c._row("cghs", url, "page", "skipped", 0, "", "disallowed", "")
                res["pages"].append({"url": url, "status": "disallowed by robots.txt"})
                continue
            r = c._get("cghs", url, "page", "allowed")
            entry = {"url": url, "status": None if r is None else r.status_code}
            if r is not None and r.status_code in BLOCK:
                res["pages"].append(entry)
                res["status"] = f"blocked: HTTP {r.status_code}"
                break
            if r is not None and r.status_code == 200 and "html" in r.headers.get("content-type", ""):
                links = []
                for href, text in HREF.findall(r.text):
                    link = urljoin(str(r.url), href.strip().replace("&amp;", "&"))
                    label = " ".join(TAG.sub(" ", text).split())[:160]
                    if RATE.search(unquote(link) + " " + label):
                        links.append({"url": link, "text": label})
                        if urlparse(link).netloc.endswith(HOST) and "ftpFileDownload" not in link \
                                and len(queue) < 12:
                            queue.append(link)
                entry["links"] = links
            res["pages"].append(entry)
        res.setdefault("status", "ok")
    finally:
        c.close()
        write_json(RESULT, res, script=__file__)


def fetch(urls: list[str]) -> None:
    res = _load()
    c = PoliteCrawler(LOG)
    try:
        rp, why = c.robots("cghs", f"https://{HOST}/")
        for url in urls:
            if "irdai.gov.in" in url:
                sys.exit("refusing irdai.gov.in")
            rec = {"url": url, "robots": why}
            if rp is None or not rp.can_fetch(USER_AGENT, url):
                rec["status"] = "robots: blocked or disallowed"
                c._row("cghs", url, "pdf", "skipped", 0, "", "disallowed", "")
            else:
                r = c._get("cghs", url, "pdf", "allowed")
                if r is None or r.status_code != 200 or not r.content.startswith(b"%PDF"):
                    rec["status"] = "no PDF" if r is None else f"HTTP {r.status_code} {r.headers.get('content-type', '')}"
                else:
                    q = parse_qs(urlparse(url).query)
                    name = (q.get("fileName") or [Path(urlparse(url).path).name])[0]
                    name = re.sub(r"[^A-Za-z0-9._-]+", "_", unquote(name))[-120:]
                    OUT.mkdir(parents=True, exist_ok=True)
                    (OUT / name).write_bytes(r.content)
                    rec.update(status="saved", local=f"data/raw/reference/cghs_2025/{name}",
                               sha256=hashlib.sha256(r.content).hexdigest(), bytes=len(r.content))
            res["files"].append(rec)
            print(rec["status"], url[:120], flush=True)
    finally:
        c.close()
        write_json(RESULT, res, script=__file__)


if __name__ == "__main__":
    if sys.argv[1:2] == ["fetch"]:
        fetch(sys.argv[2:])
    else:
        discover()
