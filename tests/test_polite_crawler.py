"""The polite crawler (B4): robots.txt first, blocks stop it, and the optional health filter."""
from __future__ import annotations

import csv
import re

import httpx

from bima.acquisition.polite import PoliteCrawler

PDF = b"%PDF-1.4 test"


def _site(routes: dict[str, tuple[int, str, bytes]]):
    def handler(request: httpx.Request) -> httpx.Response:
        status, ctype, body = routes.get(request.url.path, (404, "text/html", b"<html>no</html>"))
        return httpx.Response(status, headers={"content-type": ctype}, content=body)
    return httpx.MockTransport(handler)


def _crawler(tmp_path, routes):
    c = PoliteCrawler(tmp_path / "log.csv", delay=0)
    c.client = httpx.Client(transport=_site(routes), follow_redirects=True)
    return c


HOME = (b'<html><a href="/docs/health-policy-wording.pdf">Health wording</a>'
        b'<a href="/docs/motor-policy-wording.pdf">Motor wording</a>'
        b'<a href="/docs/claim-form.pdf">Claim form wording</a></html>')
ROUTES = {
    "/robots.txt": (200, "text/plain", b"User-agent: *\nDisallow: /private/\n"),
    "/": (200, "text/html", HOME),
    "/docs/health-policy-wording.pdf": (200, "application/pdf", PDF + b"h"),
    "/docs/motor-policy-wording.pdf": (200, "application/pdf", PDF + b"m"),
    "/docs/claim-form.pdf": (200, "application/pdf", PDF + b"c"),
}


def test_without_filter_takes_every_wording_but_never_a_claim_form(tmp_path):
    c = _crawler(tmp_path, ROUTES)
    res = c.crawl("x", ["https://example.in/"], tmp_path / "out")
    c.close()
    assert res.status == "ok"
    assert sorted(res.files) == ["docs_health-policy-wording.pdf", "docs_motor-policy-wording.pdf"]


def test_want_filter_keeps_only_matching_documents(tmp_path):
    c = _crawler(tmp_path, ROUTES)
    res = c.crawl("x", ["https://example.in/"], tmp_path / "out", want=re.compile("health", re.I))
    c.close()
    assert res.files == ["docs_health-policy-wording.pdf"]


def test_robots_403_blocks_everything_and_is_logged(tmp_path):
    routes = dict(ROUTES)
    routes["/robots.txt"] = (403, "text/html", b"<html>Access denied</html>")
    c = _crawler(tmp_path, routes)
    res = c.crawl("x", ["https://example.in/"], tmp_path / "out")
    c.close()
    assert res.status == "blocked_firewall" and res.files == []
    rows = list(csv.DictReader((tmp_path / "log.csv").open(encoding="utf-8")))
    assert [r["kind"] for r in rows] == ["robots"]
    assert rows[0]["status"] == "403"


def test_disallowed_page_is_skipped_and_logged(tmp_path):
    c = _crawler(tmp_path, ROUTES)
    c.crawl("x", ["https://example.in/private/list"], tmp_path / "out")
    c.close()
    rows = list(csv.DictReader((tmp_path / "log.csv").open(encoding="utf-8")))
    assert any(r["status"] == "skipped" and r["robots"] == "disallowed" for r in rows)


def test_resumed_run_does_not_request_documents_already_fetched(tmp_path):
    c = _crawler(tmp_path, ROUTES)
    done = {"https://example.in/docs/health-policy-wording.pdf"}
    res = c.crawl("x", ["https://example.in/"], tmp_path / "out", skip_docs=done)
    c.close()
    assert res.files == ["docs_motor-policy-wording.pdf"]
    rows = list(csv.DictReader((tmp_path / "log.csv").open(encoding="utf-8")))
    assert not any(r["url"] in done for r in rows)
