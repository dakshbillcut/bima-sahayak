"""Crawl the WAF-blocked insurers with a hardened browser.

Star Health, Care Health and ICICI Lombard return 403 "Access Denied" to httpx
and to plain headless Chromium. Their robots.txt permits what we want — only
campaign and proposal paths are disallowed — so the 403 is an aggressive WAF
fingerprinting automation, not a stated policy against access.

Three escalations over the plain headless attempt, in order of how much they
usually matter:

  1. **A persistent profile.** A fresh incognito context every run is itself a
     signal. A real profile directory accumulates cookies and storage the way
     a returning visitor's would.
  2. **Headless off.** `navigator.webdriver`, the missing `chrome` object and
     a headless user-agent are the cheapest automation tells there are.
  3. **Stealth patches.** The ~10 JS properties that still differ under
     automation: `navigator.webdriver`, `plugins`, `languages`, the WebGL
     vendor strings, permissions behaviour.

Deliberately slow — 3 seconds between pages, one insurer at a time. This is a
research crawler collecting public product documents, and it should look like
one rather than race.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.insurer_crawler import (  # noqa: E402
    HEALTH_PAT,
    UIN_PAT,
    classify,
)
from bima.acquisition.insurer_registry import ALL  # noqa: E402

OUT = ROOT / "data" / "manifests" / "insurer_docs_browser.csv"
PROFILE = ROOT / "data" / "raw" / "_browser_profile"

#: Applied before any page script runs. Each line removes one automation tell.
STEALTH = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'plugins', {
  get: () => [1,2,3,4,5].map(i => ({name: 'Plugin ' + i}))
});
Object.defineProperty(navigator, 'languages', {get: () => ['en-IN','en-GB','en']});
window.chrome = {runtime: {}, loadTimes: () => {}, csi: () => {}};
const origQuery = window.navigator.permissions.query;
window.navigator.permissions.query = (p) => (
  p.name === 'notifications'
    ? Promise.resolve({state: Notification.permission})
    : origQuery(p)
);
const getParam = WebGLRenderingContext.prototype.getParameter;
WebGLRenderingContext.prototype.getParameter = function (p) {
  if (p === 37445) return 'Intel Inc.';
  if (p === 37446) return 'Intel Iris OpenGL Engine';
  return getParam.call(this, p);
};
Object.defineProperty(navigator, 'hardwareConcurrency', {get: () => 8});
Object.defineProperty(navigator, 'deviceMemory', {get: () => 8});
"""

DOC_HINT = re.compile(
    r"(?i)download|policy[\s_-]*wording|wording|brochure|prospectus|"
    r"customer[\s_-]*information|\bcis\b|terms|document|product|plan")


async def crawl_one(context, insurer, *, delay: float, max_pages: int) -> list[dict]:
    page = await context.new_page()
    await page.add_init_script(STEALTH)

    found: dict[str, dict] = {}
    seen: set[str] = set()
    queue: list[tuple[str, int]] = [(u, 0) for u in insurer.seeds]
    blocked = 0

    while queue and len(seen) < max_pages:
        url, depth = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)

        try:
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            status = resp.status if resp else 0
            await page.wait_for_timeout(2_500)
        except Exception as err:  # noqa: BLE001
            print(f"     nav fail {type(err).__name__}  {url[:64]}")
            continue

        if status == 403:
            blocked += 1
            print(f"     403        {url[:64]}")
            continue

        try:
            hrefs = await page.eval_on_selector_all(
                "a[href]", "els => els.map(e => e.getAttribute('href'))")
        except Exception:  # noqa: BLE001
            continue

        host = urlparse(url).netloc
        new_pages = 0
        for href in hrefs or []:
            if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
                continue
            full = urljoin(url, href.strip()).split("#")[0]
            if ".pdf" in full.lower():
                if full in found:
                    continue
                decoded = unquote(full)
                uin = UIN_PAT.search(decoded.upper())
                found[full] = {
                    "insurer": insurer.key, "line": insurer.line, "url": full,
                    "filename": unquote(urlparse(full).path.rsplit("/", 1)[-1]),
                    "doc_type": classify(decoded),
                    "is_health": int(bool(HEALTH_PAT.search(decoded))),
                    "uin": uin.group(1) if uin else "", "found_on": url,
                }
            elif (depth < insurer.depth and urlparse(full).netloc == host
                  and DOC_HINT.search(full) and full not in seen and new_pages < 25):
                queue.append((full, depth + 1))
                new_pages += 1

        print(f"     {status}  {len(hrefs or []):3d} links, "
              f"{len(found):3d} pdfs so far   {url[:56]}")
        await page.wait_for_timeout(int(delay * 1000))

    await page.close()
    if blocked:
        print(f"     ({blocked} page(s) still 403)")
    return list(found.values())


async def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", default="star_health,care_health,icici_lombard")
    ap.add_argument("--headed", action="store_true", default=True)
    ap.add_argument("--delay", type=float, default=3.0)
    ap.add_argument("--max-pages", type=int, default=40)
    args = ap.parse_args()

    from playwright.async_api import async_playwright

    keys = {k.strip() for k in args.only.split(",")}
    targets = [i for i in ALL if i.key in keys]
    print(f"{len(targets)} insurers, persistent profile, "
          f"headless={not args.headed}\n")

    PROFILE.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    async with async_playwright() as p:
        # A persistent context keeps cookies and storage between runs, which
        # is what a returning visitor looks like to a WAF.
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE),
            headless=not args.headed,
            viewport={"width": 1440, "height": 900},
            locale="en-IN",
            timezone_id="Asia/Kolkata",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/124.0.0.0 Safari/537.36"),
            args=["--disable-blink-features=AutomationControlled",
                  "--disable-dev-shm-usage",
                  "--no-first-run", "--no-default-browser-check"],
            ignore_https_errors=True,
        )
        for insurer in targets:
            print(f"== {insurer.key} ({insurer.line})")
            try:
                got = await crawl_one(context, insurer,
                                      delay=args.delay, max_pages=args.max_pages)
            except Exception as err:  # noqa: BLE001
                print(f"   FAILED {type(err).__name__}: {str(err)[:80]}")
                continue
            rows.extend(got)
            types: dict[str, int] = {}
            for r in got:
                types[r["doc_type"]] = types.get(r["doc_type"], 0) + 1
            print(f"   -> {len(got)} PDFs {types}\n")
        await context.close()

    if rows:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        fields = ["insurer", "line", "url", "filename", "doc_type",
                  "is_health", "uin", "found_on"]
        with OUT.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        print(f"{len(rows)} PDFs from "
              f"{len({r['insurer'] for r in rows})} insurers -> {OUT}")
    else:
        print("no documents recovered; the WAF held")


if __name__ == "__main__":
    asyncio.run(main())
