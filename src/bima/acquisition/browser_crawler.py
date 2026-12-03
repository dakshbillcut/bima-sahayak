"""Crawl insurer sites with a real browser where plain HTTP fails.

Four health and general insurers defeat httpx entirely — Star Health times
out, Care and ICICI Lombard return WAF 403s, Oriental and Niva Bupa render
their document lists client-side so the HTML contains no links at all. Star
Health alone is the largest standalone health insurer in India, so "skip the
hard ones" is not an option.

Playwright solves all four causes at once: it presents a real TLS fingerprint
and user-agent stack to the WAF, and it runs the JavaScript that builds the
listing.

Deliberately polite. One browser context, sequential navigation, a delay
between pages, and a page budget per insurer. This is a research crawler
pulling public product documents, not a scraper trying to be invisible.
"""
from __future__ import annotations

import asyncio
import csv
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

from .insurer_crawler import HEALTH_PAT, UIN_PAT, classify
from .insurer_registry import Insurer

#: Links that look like documents but are navigation, and link text that
#: indicates a document listing worth following.
DOC_HINT = re.compile(
    r"(?i)download|policy[\s_-]*wording|wording|brochure|prospectus|"
    r"customer[\s_-]*information|\bcis\b|terms|document|product|plan")


@dataclass
class BrowserDoc:
    insurer: str
    line: str
    url: str
    filename: str
    doc_type: str
    is_health: bool
    uin: str | None
    found_on: str


@dataclass
class BrowserReport:
    insurer: str
    pages_visited: int = 0
    pdfs_found: int = 0
    errors: list[str] = field(default_factory=list)


async def _collect_pdf_links(page, current_url: str) -> tuple[list[str], list[str]]:
    """Every PDF href and every same-host page href on the rendered DOM."""
    hrefs = await page.eval_on_selector_all(
        "a[href]", "els => els.map(e => e.getAttribute('href'))")
    pdfs, pages = [], []
    host = urlparse(current_url).netloc
    for href in hrefs:
        if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        full = urljoin(current_url, href.strip())
        if ".pdf" in full.lower():
            pdfs.append(full.split("#")[0])
        elif urlparse(full).netloc == host and DOC_HINT.search(full):
            pages.append(full.split("#")[0])
    return pdfs, pages


async def crawl_one(browser, insurer: Insurer, *, delay: float = 1.2,
                    timeout_ms: int = 45_000) -> tuple[list[BrowserDoc], BrowserReport]:
    report = BrowserReport(insurer=insurer.key)
    found: dict[str, BrowserDoc] = {}

    context = await browser.new_context(
        user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"),
        viewport={"width": 1440, "height": 900},
        locale="en-IN",
        ignore_https_errors=True,
    )
    # Images and fonts are pure cost here; the DOM is all that matters.
    await context.route(
        re.compile(r"\.(png|jpe?g|gif|webp|svg|woff2?|ttf|mp4)(\?|$)", re.I),
        lambda route: asyncio.create_task(route.abort()),
    )

    page = await context.new_page()
    queue: list[tuple[str, int]] = [(u, 0) for u in insurer.seeds]
    seen: set[str] = set()

    while queue and report.pages_visited < insurer.max_pages:
        url, depth = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            # Client-rendered lists need a beat after DOMContentLoaded.
            await page.wait_for_timeout(1_500)
        except Exception as err:  # noqa: BLE001 - one bad page must not stop the crawl
            report.errors.append(f"{url[:70]} -> {type(err).__name__}")
            continue

        report.pages_visited += 1
        try:
            pdfs, links = await _collect_pdf_links(page, url)
        except Exception as err:  # noqa: BLE001
            report.errors.append(f"{url[:70]} -> extract {type(err).__name__}")
            continue

        for pdf in pdfs:
            if pdf in found:
                continue
            decoded = unquote(pdf)
            name = unquote(urlparse(pdf).path.rsplit("/", 1)[-1])
            uin = UIN_PAT.search(decoded.upper())
            found[pdf] = BrowserDoc(
                insurer=insurer.key, line=insurer.line, url=pdf, filename=name,
                doc_type=classify(decoded),
                is_health=bool(HEALTH_PAT.search(decoded)),
                uin=uin.group(1) if uin else None, found_on=url,
            )

        if depth < insurer.depth:
            for link in links[:40]:
                if link not in seen:
                    queue.append((link, depth + 1))

        await page.wait_for_timeout(int(delay * 1000))

    await context.close()
    report.pdfs_found = len(found)
    return list(found.values()), report


async def crawl(insurers: list[Insurer], *, headless: bool = True,
                delay: float = 1.2) -> tuple[list[BrowserDoc], list[BrowserReport]]:
    from playwright.async_api import async_playwright

    docs: list[BrowserDoc] = []
    reports: list[BrowserReport] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled",
                  "--disable-dev-shm-usage", "--no-sandbox"],
        )
        for insurer in insurers:
            print(f"\n== {insurer.key} ({insurer.line})"
                  + (f"  [{insurer.note}]" if insurer.note else ""))
            try:
                got, report = await crawl_one(browser, insurer, delay=delay)
            except Exception as err:  # noqa: BLE001
                print(f"   FAILED {type(err).__name__}: {str(err)[:90]}")
                reports.append(BrowserReport(insurer=insurer.key,
                                             errors=[f"{type(err).__name__}"]))
                continue
            docs.extend(got)
            reports.append(report)
            by_type: dict[str, int] = {}
            for d in got:
                by_type[d.doc_type] = by_type.get(d.doc_type, 0) + 1
            print(f"   {report.pages_visited} pages, {len(got)} PDFs, {by_type}")
            if report.errors:
                print(f"   {len(report.errors)} page error(s), "
                      f"first: {report.errors[0][:80]}")
        await browser.close()
    return docs, reports


def write_manifest(docs: list[BrowserDoc], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["insurer", "line", "url", "filename", "doc_type",
                            "is_health", "uin", "found_on"])
        writer.writeheader()
        for doc in sorted(docs, key=lambda d: (d.insurer, d.doc_type, d.url)):
            row = asdict(doc)
            row["is_health"] = int(row["is_health"])
            row["uin"] = row["uin"] or ""
            writer.writerow(row)
    return path
