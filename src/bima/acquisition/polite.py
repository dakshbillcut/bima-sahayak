"""A polite, logged crawler for insurers' own sites (B4 collection, 16 Nov 2026).

The owner's rules: robots.txt first, a rate limit, one insurer at a time, only
policy wordings, CIS, brochures and prospectuses, every URL logged, no
aggregators, no forms, and stop and report when a site blocks us.

* Honest User-Agent (no browser impersonation).
* robots.txt is fetched with that agent before anything else. 404 means no
  rules; any other failure to read it (403, firewall page, timeout) means the
  site is **blocked** for us and nothing more is fetched from it.
* One request every ``delay`` seconds (default 2) on the whole run.
* Same host only, breadth first, at most ``max_pages`` HTML pages and
  ``max_pdfs`` downloads; only PDFs whose URL or link text looks like a
  wording, CIS, brochure, prospectus, policy document or terms.
* Three blocked responses in a row (403, 429, 503) stop the insurer.
* Every request is a row in the log: time, url, kind, status, bytes, sha256,
  robots verdict, note.
"""
from __future__ import annotations

import csv
import hashlib
import re
import time
import urllib.robotparser
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urldefrag, urljoin, urlparse

import httpx

USER_AGENT = "BimaSahayakResearch/0.1 (academic research project; robots.txt respected)"
HREF = re.compile(r'<a\b[^>]*href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.I | re.S)
TAG = re.compile(r"<[^>]+>")
#: A document link: a .pdf, or a document-store address without an extension
#: (LIC serves /documents/d/guest/<name>); saved only if the bytes are a PDF.
DOC_LINK = re.compile(r"(?i)\.pdf|/documents/d/|/documents/\d+/\d+/")
IMAGE = re.compile(r"(?i)\.(?:png|jpe?g|gif|svg|webp|ico)(?:[/?]|$)")
WANTED_DOC = re.compile(
    r"(?i)(?<![a-z0-9])\d{3}[nlgb]\d{3}v\d{2}(?![0-9])|"   # a life UIN in the name
    r"(?<![a-z])cis(?![a-z])|customer[\s_%-]*information|wording|policy[\s_%-]*(?:document|doc|terms)|"
    r"terms[\s_%-]*(?:and|&|%26)[\s_%-]*conditions|t[\s_-]*&[\s_-]*c|brochure|prospectus|sales[\s_%-]*literature|"
    r"benefit[\s_%-]*illustration")
SKIP_DOC = re.compile(r"(?i)claim[\s_%-]*form|proposal[\s_%-]*form|annual[\s_%-]*report|"
                      r"earnings|investor|newsletter|csr|tender|recruit|career|press")
SKIP_PAGE = re.compile(r"(?i)/(login|signin|payment|pay|cart|buy|quote|careers?|investor|"
                       r"news|blog|media|press|tender)s?(/|$)|\?.*(?:redirect|token)=")
BLOCK = {403, 429, 503}
PRODUCT_PAGE = re.compile(r"(?i)plan|polic(?:y|ies)|product|term|endowment|pension|annuity|ulip|"
                          r"money[\s_-]*back|jeevan|health|mediclaim|optima|wording|download|brochure")


@dataclass
class CrawlResult:
    insurer: str
    host: str
    status: str = "ok"            # ok | blocked_robots | blocked_firewall | disallowed | error
    note: str = ""
    pages: int = 0
    pdfs_seen: int = 0
    pdfs_downloaded: int = 0
    pdfs_skipped_robots: int = 0
    files: list[str] = field(default_factory=list)


class PoliteCrawler:
    def __init__(self, log_path: Path, *, delay: float = 2.0, timeout: float = 30.0):
        self.delay = delay
        self.client = httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=timeout,
                                   follow_redirects=True)
        self.log_path = log_path
        self._last = 0.0
        new = not log_path.exists()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = log_path.open("a", encoding="utf-8", newline="")
        self._log = csv.writer(self._fh)
        if new:
            self._log.writerow(["utc", "insurer", "url", "kind", "status", "bytes", "sha256",
                                "robots", "note"])

    def close(self) -> None:
        self.client.close()
        self._fh.close()

    def _wait(self) -> None:
        gap = time.monotonic() - self._last
        if gap < self.delay:
            time.sleep(self.delay - gap)
        self._last = time.monotonic()

    def _get(self, insurer: str, url: str, kind: str, robots: str) -> httpx.Response | None:
        self._wait()
        try:
            r = self.client.get(url)
        except httpx.HTTPError as exc:
            self._row(insurer, url, kind, "error", 0, "", robots, type(exc).__name__)
            return None
        sha = hashlib.sha256(r.content).hexdigest() if kind == "pdf" else ""
        self._row(insurer, url, kind, r.status_code, len(r.content), sha, robots, "")
        return r

    def _row(self, *values) -> None:
        self._log.writerow([datetime.now(UTC).isoformat(timespec="seconds"), *values])
        self._fh.flush()

    def robots(self, insurer: str, base: str) -> tuple[urllib.robotparser.RobotFileParser | None, str]:
        url = urljoin(base, "/robots.txt")
        r = self._get(insurer, url, "robots", "n/a")
        rp = urllib.robotparser.RobotFileParser(url)
        if r is None:
            return None, "robots.txt could not be fetched (network error)"
        if r.status_code == 404:
            rp.parse([])
            return rp, "no robots.txt (404): no rules"
        ctype = r.headers.get("content-type", "")
        if r.status_code == 200 and ctype and not ctype.startswith("text/"):
            # An asset host answering with an image or a binary: it publishes no robots.txt.
            rp.parse([])
            return rp, f"no robots.txt ({ctype} returned): no rules"
        if r.status_code != 200 or "<html" in r.text[:200].lower():
            return None, f"robots.txt answered {r.status_code} with a firewall page"
        rp.parse(r.text.splitlines())
        return rp, "robots.txt read"

    def crawl(self, insurer: str, seeds: list[str], out_dir: Path, *, max_pages: int = 120,
              max_pdfs: int = 400, held_sha: set[str] | None = None,
              want: re.Pattern | None = None, prefer: re.Pattern | None = None,
              skip_docs: set[str] | None = None) -> CrawlResult:
        """Breadth-first crawl of one insurer's own site.

        ``want``, when given, narrows documents further: the link (address and
        text) must also match it (B4, 27 Nov: health documents at a general
        insurer). ``prefer`` replaces the default product-page pattern that
        decides which pages are visited first. ``skip_docs`` are document
        addresses an earlier, interrupted run already fetched (read from its
        log): they are not requested again.
        """
        host = urlparse(seeds[0]).netloc
        res = CrawlResult(insurer, host)
        rp, why = self.robots(insurer, seeds[0])
        if rp is None:
            res.status, res.note = "blocked_firewall", why
            return res
        res.note = why
        held_sha = held_sha or set()
        out_dir.mkdir(parents=True, exist_ok=True)
        # Two queues: pages whose address looks like a product go first, so the
        # page budget is spent on plans rather than on payment or help pages.
        queue = deque(s for s in seeds)
        later: deque[str] = deque()
        seen_pages, seen_pdfs = set(), set()
        other_robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        blocked_run = 0
        while (queue or later) and res.pages < max_pages and res.pdfs_downloaded < max_pdfs \
                and res.status == "ok":
            url = urldefrag((queue or later).popleft())[0]
            if url in seen_pages or urlparse(url).netloc != host or SKIP_PAGE.search(url):
                continue
            seen_pages.add(url)
            if not rp.can_fetch(USER_AGENT, url):
                self._row(insurer, url, "page", "skipped", 0, "", "disallowed", "")
                continue
            r = self._get(insurer, url, "page", "allowed")
            if r is None:
                continue
            if r.status_code in BLOCK:
                blocked_run += 1
                if blocked_run >= 3:
                    res.status, res.note = "blocked_firewall", f"three {r.status_code}s in a row; stopped"
                    break
                continue
            blocked_run = 0
            if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
                continue
            res.pages += 1
            for href, text in HREF.findall(r.text):
                link = urldefrag(urljoin(url, href.strip()))[0]
                label = TAG.sub(" ", text)
                if DOC_LINK.search(link) and not IMAGE.search(link):
                    if link in seen_pdfs:
                        continue
                    seen_pdfs.add(link)
                    res.pdfs_seen += 1
                    name = unquote(link) + " " + label
                    if not WANTED_DOC.search(name) or SKIP_DOC.search(name):
                        continue
                    if want is not None and not want.search(name):
                        continue
                    if urlparse(link).netloc != host and not urlparse(link).netloc.endswith(
                            host.split(".", 1)[-1]):
                        continue
                    if skip_docs and link in skip_docs:
                        continue
                    link_host = urlparse(link).netloc
                    if link_host != host and link_host not in other_robots:
                        other_robots[link_host] = self.robots(insurer, f"https://{link_host}/")[0]
                    link_rp = rp if link_host == host else other_robots[link_host]
                    if link_rp is None or not link_rp.can_fetch(USER_AGENT, link):
                        res.pdfs_skipped_robots += 1
                        self._row(insurer, link, "pdf", "skipped", 0, "", "disallowed", "")
                        continue
                    pr = self._get(insurer, link, "pdf", "allowed")
                    if pr is not None and pr.status_code in BLOCK:
                        blocked_run += 1
                        if blocked_run >= 3:
                            res.status = "blocked_firewall"
                            res.note = f"documents answered {pr.status_code} three times in a row; stopped"
                            break
                        continue
                    blocked_run = 0
                    if pr is None or pr.status_code != 200 or not pr.content.startswith(b"%PDF"):
                        continue
                    sha = hashlib.sha256(pr.content).hexdigest()
                    if sha in held_sha:
                        continue
                    held_sha.add(sha)
                    fname = re.sub(r"[^A-Za-z0-9._-]+", "_", unquote(urlparse(link).path).strip("/"))[-150:]
                    (out_dir / fname).write_bytes(pr.content)
                    res.files.append(fname)
                    res.pdfs_downloaded += 1
                    if res.pdfs_downloaded >= max_pdfs:
                        break
                elif urlparse(link).netloc == host and link not in seen_pages:
                    (queue if (prefer or PRODUCT_PAGE).search(link) else later).append(link)
        return res
