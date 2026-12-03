"""Crawl insurer sites for policy wordings and Customer Information Sheets.

The CIS is the priority target. IRDAI mandates it on every health policy with a
fixed tabular template covering sum insured, sub-limits, deductibles, waiting
periods, an exclusions summary and the claims procedure, which is most of what
PolicySpec needs. It parses far more reliably than a 66-page wording, so the
pipeline is: parse the CIS first, fall back to the wording only for the gaps.

Empirically (scripts/probe_insurers.py) the sites fall into three groups:

  open       one page lists everything. tataaig.com/downloads alone exposes
             812 PDFs including 77 CIS and 189 wordings.
  partial    product pages carry a handful of PDFs each; needs a shallow
             breadth-first crawl rather than a single index fetch.
  blocked    WAF returns 403 to non-browser clients (Care, ICICI Lombard) or
             times out (Star Health). Browser-like headers are not enough for
             these; they need a real browser session. They are kept in SEEDS
             with a note so the run reports them as blocked rather than
             silently omitting four of the fifteen insurers.
"""
from __future__ import annotations

import csv
import re
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

import httpx

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

PDF_HREF = re.compile(r'href\s*=\s*["\']([^"\']+?\.pdf[^"\']*)["\']', re.I)
ANY_HREF = re.compile(r'href\s*=\s*["\']([^"\']+)["\']', re.I)

# Document classification. Order matters: CIS is checked first because many
# CIS files also contain the word "policy".
#
# Letter boundaries are written as explicit lookarounds rather than \b. An
# underscore is a word character, so \bcis\b does NOT match the extremely
# common "Arogya-Sanjeevani_CIS.pdf" naming, and those files were silently
# filed as "other". The lookarounds treat underscores and digits as
# boundaries, which is what a filename actually means by them.
CIS_PAT = re.compile(
    r"(?<![A-Za-z])cis(?![A-Za-z])|customer[\s_%-]*information[\s_%-]*sheet", re.I
)
#: Life insurers do not say "policy wording". They say "policy document",
#: "terms and conditions" or just the product name — so a health-tuned pattern
#: found exactly **1 wording in 3,873** archived SBI Life PDFs. The life terms
#: below are what that corpus actually uses.
WORDING_PAT = re.compile(
    r"policy[\s_%-]*wording|(?<![A-Za-z])wordings?(?![A-Za-z])"
    r"|terms[\s_%-]*and[\s_%-]*condition"
    r"|policy[\s_%-]*document|policy[\s_%-]*contract"
    r"|policy[\s_%-]*bond|standard[\s_%-]*terms", re.I
)

#: Regulatory financial filings, which dominate a life insurer's archive and
#: are not policy documents at all. Of 3,873 archived SBI Life PDFs, ~3,600
#: were these: the IRDAI "L-form" public disclosure series (L3 balance sheet,
#: L4 premium, L5 commission, L-28 ULIP NAV), plus newsletters and tenders.
#: Without this they all land in "other" and hide whatever is really there.
FILING_PAT = re.compile(
    r"(?<![A-Za-z])L[-_ ]?\d{1,2}(?![0-9A-Za-z])"          # L-28, L3, L_16
    r"|balance[\s_%-]*sheet|revenue[\s_%-]*account|profit[\s_%-]*and[\s_%-]*loss"
    r"|newsletter|news[\s_%-]*letter|tender|vacanc|recruit"
    r"|valuation|reserves[\s_%-]*and[\s_%-]*surplus|borrowings"
    r"|fixed[\s_%-]*assets|commission[\s_%-]*expenses|debt[\s_%-]*securities"
    r"|investment[\s_%-]*(?:portfolio|report)|nav[\s_%-]*(?:report|history)"
    r"|annual[\s_%-]*report|quarterly|half[\s_%-]*year"
    r"|public[\s_%-]*disclosure|form[\s_%-]*L", re.I
)

#: Forms a customer fills in — claim forms, indemnity bonds, mandates. Also
#: not policy documents, and numerous.
FORM_PAT = re.compile(
    r"(?<![A-Za-z])form(?![A-Za-z])|indemnity[\s_%-]*bond|request[\s_%-]*form"
    r"|mandate|nomination|surrender[\s_%-]*form|declaration", re.I
)
BROCHURE_PAT = re.compile(r"brochure|prospectus|sales[\s_%-]*literature", re.I)
HEALTH_PAT = re.compile(
    r"health|medi[\s_-]*claim|mediclaim|hospital|arogya|swasth|care|optima|"
    r"activ|reassure|star|family[\s_%-]*floater|critical[\s_%-]*illness",
    re.I,
)
# IRDAI Unique Identification Number, e.g. HDFHLIP21024V032021
UIN_PAT = re.compile(r"\b([A-Z]{3,5}(?:HL|HI|PA|TI)[A-Z]{0,3}\d{5}V\d{6})\b")


@dataclass
class Seed:
    """Where to start, and how deep to follow links on the same host."""

    insurer: str
    urls: list[str]
    depth: int = 1
    note: str = ""


# Seeds reflect what actually responded during probing, not what the sites
# claim to offer. Blocked hosts are kept with depth 0 and a note so the gap is
# visible in the manifest rather than silently absent.
SEEDS: list[Seed] = [
    Seed("tata_aig", ["https://www.tataaig.com/downloads"], depth=1,
         note="single index page, 812 PDFs / 77 CIS / 189 wordings"),
    Seed("new_india", ["https://www.newindia.co.in/",
                       "https://www.newindia.co.in/portal/productList/health"], depth=2),
    Seed("united_india", ["https://uiic.co.in/"], depth=2),
    Seed("sbi_general", ["https://www.sbigeneral.in/health-insurance",
                         "https://www.sbigeneral.in/"], depth=2),
    Seed("reliance_general", ["https://www.reliancegeneral.co.in/insurance/health-insurance.aspx",
                              "https://www.reliancegeneral.co.in/"], depth=2),
    Seed("hdfc_ergo", ["https://www.hdfcergo.com/health-insurance"], depth=2),
    Seed("bajaj_allianz", ["https://www.bajajallianz.com/health-insurance-plans.html"], depth=2),
    Seed("niva_bupa", ["https://www.nivabupa.com/health-insurance-plans.html"], depth=2),
    Seed("aditya_birla", ["https://www.adityabirlacapital.com/healthinsurance/downloads",
                          "https://www.adityabirlacapital.com/healthinsurance/product-brochures"], depth=2),
    Seed("national_insurance", ["https://nationalinsurance.nic.co.in/"], depth=2),
    Seed("oriental", ["https://orientalinsurance.org.in/en/web/guest/health"], depth=2,
         note="JS-rendered listing, expect zero from a plain fetch"),
    Seed("manipal_cigna", ["https://www.manipalcigna.com/"], depth=2),
    Seed("icici_lombard", ["https://www.icicilombard.com/"], depth=1,
         note="WAF 403 to non-browser clients; may need a real browser session"),
    Seed("care_health", ["https://www.careinsurance.com/"], depth=1,
         note="WAF 403 to non-browser clients; may need a real browser session"),
    Seed("star_health", ["https://www.starhealth.in/"], depth=1,
         note="times out on plain fetch; may need a real browser session"),
]


@dataclass
class DocLink:
    insurer: str
    url: str
    filename: str
    doc_type: str          # cis | wording | brochure | other
    is_health: bool
    uin: str | None = None
    found_on: str = ""


@dataclass
class CrawlReport:
    insurer: str
    pages_fetched: int = 0
    pdfs_found: int = 0
    blocked: list[str] = field(default_factory=list)
    note: str = ""


def doclink_for(insurer: str, page_url: str, href: str) -> DocLink:
    """Build one DocLink from one href, decoding before anything is matched.

    Insurer URLs encode spaces as %20, so a UIN written
    "( UIN UIIHLIP23214V012223 )" arrives as "%20UIIHLIP23214V012223". The
    '0' of '%20' is a word character, which kills the leading \\b in the UIN
    pattern — the column came out empty across 3,499 documents with nothing
    raised. Decoding is not a tidying step here, it is the whole extraction.

    Split out of the crawl loop so the decoding can be tested without a
    network: a regex test alone passes whether or not the caller decodes.
    """
    full = urljoin(page_url, href.strip())
    decoded = unquote(full)
    uin = UIN_PAT.search(decoded.upper())
    return DocLink(
        insurer=insurer,
        url=full,
        filename=unquote(urlparse(full).path.rsplit("/", 1)[-1]),
        doc_type=classify(decoded),
        is_health=bool(HEALTH_PAT.search(decoded)),
        uin=uin.group(1) if uin else None,
        found_on=page_url,
    )


def classify(url: str) -> str:
    """Classify a document from its filename, falling back to the full URL.

    Filename first, because the directory lies. A brochure filed under
    ``/policy-wordings/`` is a brochure, but matching the whole URL sees
    "wordings" in the path and mislabels it. The directory is still worth
    consulting when the filename itself is uninformative (``download.pdf``).
    """
    name = urlparse(url).path.rsplit("/", 1)[-1] or url
    for haystack in (name, url):
        if CIS_PAT.search(haystack):
            return "cis"
        if WORDING_PAT.search(haystack):
            return "wording"
        if BROCHURE_PAT.search(haystack):
            return "brochure"
        # Checked after the document types, so a "Policy Document" naming a
        # quarterly period is still a wording. Checked before "other" so a
        # life insurer's thousands of regulatory filings are labelled rather
        # than pooled into an undifferentiated bucket.
        if FILING_PAT.search(haystack):
            return "filing"
        if FORM_PAT.search(haystack):
            return "form"
    return "other"


def crawl_insurer(seed: Seed, *, delay: float = 1.0, max_pages: int = 60) -> tuple[list[DocLink], CrawlReport]:
    """Breadth-first over same-host HTML, collecting PDF links."""
    report = CrawlReport(insurer=seed.insurer, note=seed.note)
    found: dict[str, DocLink] = {}
    seen_pages: set[str] = set()
    queue: deque[tuple[str, int]] = deque((u, 0) for u in seed.urls)
    hosts = {urlparse(u).netloc for u in seed.urls}

    with httpx.Client(headers=BROWSER_HEADERS, verify=False,
                      follow_redirects=True, timeout=45) as client:
        while queue and report.pages_fetched < max_pages:
            url, depth = queue.popleft()
            if url in seen_pages:
                continue
            seen_pages.add(url)

            try:
                resp = client.get(url)
            except httpx.HTTPError as err:
                report.blocked.append(f"{url} -> {type(err).__name__}")
                continue
            if resp.status_code != 200:
                report.blocked.append(f"{url} -> HTTP {resp.status_code}")
                continue

            report.pages_fetched += 1
            html = resp.text

            for href in PDF_HREF.findall(html):
                full = urljoin(url, href.strip())
                if full in found:
                    continue
                found[full] = doclink_for(seed.insurer, url, href)

            if depth < seed.depth:
                for href in ANY_HREF.findall(html):
                    full = urljoin(url, href.strip())
                    if full.lower().endswith(".pdf") or urlparse(full).netloc not in hosts:
                        continue
                    if full.split("#")[0] not in seen_pages:
                        queue.append((full.split("#")[0], depth + 1))

            time.sleep(delay)

    report.pdfs_found = len(found)
    return list(found.values()), report


def run(out_dir: Path | None = None, delay: float = 1.0) -> list[DocLink]:
    out_dir = out_dir or Path(__file__).resolve().parents[3] / "data" / "manifests"
    out_dir.mkdir(parents=True, exist_ok=True)

    all_links: list[DocLink] = []
    reports: list[CrawlReport] = []
    for seed in SEEDS:
        print(f"\n== {seed.insurer}")
        links, report = crawl_insurer(seed, delay=delay)
        all_links.extend(links)
        reports.append(report)
        by_type: dict[str, int] = {}
        for link in links:
            by_type[link.doc_type] = by_type.get(link.doc_type, 0) + 1
        health = sum(1 for link in links if link.is_health)
        print(f"   {report.pages_fetched} pages, {len(links)} PDFs, "
              f"{health} health-related, {by_type}")
        if report.blocked:
            print(f"   blocked: {len(report.blocked)} (first: {report.blocked[0][:90]})")

    manifest = out_dir / "insurer_docs_manifest.csv"
    with manifest.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["insurer", "url", "filename", "doc_type", "is_health", "uin", "found_on"])
        for link in sorted(all_links, key=lambda d: (d.insurer, d.doc_type, d.url)):
            w.writerow([link.insurer, link.url, link.filename, link.doc_type,
                        int(link.is_health), link.uin or "", link.found_on])

    cis = [d for d in all_links if d.doc_type == "cis"]
    wording = [d for d in all_links if d.doc_type == "wording"]
    health = [d for d in all_links if d.is_health]
    print("\n" + "=" * 60)
    print(f"  {len(all_links)} PDFs across {len({d.insurer for d in all_links})} insurers")
    print(f"  {len(cis)} CIS, {len(wording)} wordings, {len(health)} health-related")
    print(f"  {len({d.uin for d in all_links if d.uin})} distinct UINs seen")
    print(f"  manifest -> {manifest}")
    empty = [r.insurer for r in reports if r.pdfs_found == 0]
    if empty:
        print(f"  NO DOCUMENTS from: {', '.join(empty)} -- these need a browser session")
    return all_links


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")
    run()
