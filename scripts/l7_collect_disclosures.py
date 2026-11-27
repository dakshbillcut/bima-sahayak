"""L7: collect insurers' NL public-disclosure forms from their own sites (owner's decision L7, 26 Nov 2026).

Same posture as the B4 crawl (``bima.acquisition.polite``): honest User-Agent,
robots.txt read first (a firewall page or 403 on robots.txt means blocked and
nothing more is fetched from that host), one request every 2 s on the whole
run, every request a row in the log, three blocked answers in a row stop the
insurer. Nothing is fetched from irdai.gov.in or from any aggregator.

Two steps, so a person sees what will be downloaded before it is:

    python scripts/l7_collect_disclosures.py discover [key ...]
        fetches each insurer's public-disclosure listing page(s) and writes
        every disclosure-looking link (href, link text, page it was on) to
        results/l7_disclosure_links.json

    python scripts/l7_collect_disclosures.py fetch
        downloads the documents named in data/census/l7_selection.csv
        (key, url, referrer, forms, period, how_found) into
        data/raw/disclosures/<key>/ and writes results/l7_disclosures_fetch.json

``how_found`` says whether the URL was read from the insurer's own listing
page (the referrer) or found by web search; both are on the insurer's own
domain. Log: data/census/crawl_log_l7.csv.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urldefrag, urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.acquisition.polite import BLOCK, HREF, TAG, USER_AGENT, PoliteCrawler  # noqa: E402
from bima.runprov import write_json  # noqa: E402

LOG = ROOT / "data" / "census" / "crawl_log_l7.csv"
LINKS = ROOT / "results" / "l7_disclosure_links.json"
SELECTION = ROOT / "data" / "census" / "l7_selection.csv"
FETCHED = ROOT / "results" / "l7_disclosures_fetch.json"
OUT = ROOT / "data" / "raw" / "disclosures"

#: Listing pages on each insurer's own site (best known address; a 404 is logged and harmless).
TARGETS: dict[str, dict] = {
    "acko_general": {"entity": "Acko General", "pages": ["https://www.acko.com/public-disclosures/"]},
    "bajaj_general": {"entity": "Bajaj Allianz General",
                      "pages": ["https://www.bajajgeneralinsurance.com/public-disclosure.html"]},
    "chola_ms": {"entity": "Cholamandalam MS", "pages": ["https://www.cholainsurance.com/public-disclosures"]},
    "zuno": {"entity": "Edelweiss General", "pages": ["https://www.hizuno.com/public-disclosures"]},
    "generali_central_gi": {"entity": "Future Generali General",
                            "pages": ["https://general.futuregenerali.in/public-disclosures"]},
    "go_digit": {"entity": "Go Digit", "pages": ["https://www.godigit.com/public-disclosures"]},
    "hdfc_ergo": {"entity": "HDFC ERGO", "pages": ["https://www.hdfcergo.com/public-disclosure"]},
    "icici_lombard": {"entity": "ICICI Lombard", "pages": ["https://www.icicilombard.com/about-us/public-disclosures"]},
    "iffco_tokio": {"entity": "IFFCO Tokio", "pages": ["https://www.iffcotokio.co.in/public-disclosure"]},
    "zurich_kotak": {"entity": "Kotak General", "pages": ["https://www.zurichkotak.com/public-disclosures"]},
    "liberty": {"entity": "Liberty General", "pages": ["https://www.libertyinsurance.in/public-disclosures"]},
    "magma": {"entity": "Magma HDI", "pages": ["https://www.magmainsurance.com/public-disclosures"]},
    "navi_general": {"entity": "Navi General", "pages": ["https://navi.com/insurance/public-disclosures"]},
    "kshema": {"entity": "Raheja QBE", "pages": ["https://kshema.co/public-disclosures"]},
    "reliance_general": {"entity": "Reliance General",
                         "pages": ["https://www.reliancegeneral.co.in/insurance/about-us/public-disclosures.aspx"]},
    "royal_sundaram": {"entity": "Royal Sundaram", "pages": ["https://www.royalsundaram.in/public-disclosures"]},
    "sbi_general": {"entity": "SBI General", "pages": ["https://www.sbigeneral.in/about-us/public-disclosure"]},
    "shriram_general": {"entity": "Shriram General", "pages": ["https://www.shriramgi.com/public-disclosures"]},
    "tata_aig": {"entity": "Tata AIG", "pages": ["https://www.tataaig.com/public-disclosures"]},
    "universal_sompo": {"entity": "Universal Sompo", "pages": ["https://www.universalsompo.com/public-disclosure"]},
    "oriental": {"entity": "Oriental Insurance", "pages": ["https://orientalinsurance.org.in/public-disclosures"]},
    "care_health": {"entity": "Care Health", "pages": ["https://www.careinsurance.com/public-disclosures.html"]},
    "star_health": {"entity": "Star Health", "pages": ["https://www.starhealth.in/public-disclosures/"]},
}

#: Second round (27 Nov): the first guess answered 404, so start from the home page and follow its
#: own "public disclosures" link (``home``). Generali Central moved to a new domain.
ROUND2: dict[str, list[str]] = {
    "acko_general": ["https://www.acko.com/gi/"],
    "bajaj_general": ["https://www.bajajgeneralinsurance.com/"],
    "chola_ms": ["https://www.cholainsurance.com/"],
    "zuno": ["https://www.hizuno.com/"],
    "generali_central_gi": ["https://www.generalicentralinsurance.com/"],
    "go_digit": ["https://www.godigit.com/"],
    "hdfc_ergo": ["https://www.hdfcergo.com/"],
    "navi_general": ["https://navi.com/insurance"],
    "kshema": ["https://kshema.co/"],
    "reliance_general": ["https://www.reliancegeneral.co.in/"],
    "shriram_general": ["https://www.shriramgi.com/"],
    "sbi_general": ["https://www.sbigeneral.in/"],
}
#: Reliance General now trades as IndusInd General Insurance; its home page links here.
ROUND2["reliance_general_r3"] = ["https://www.indusindinsurance.com/public-disclosure"]
TARGETS["reliance_general_r3"] = {"entity": "Reliance General", "pages": ["https://www.indusindinsurance.com/public-disclosure"]}
for _k, _home in ROUND2.items():
    if _k.endswith("_r3"):
        continue
    TARGETS[_k + "_r2"] = {"entity": TARGETS[_k]["entity"], "pages": list(_home), "home": list(_home)}

#: A link worth listing: a document, or a page whose address or text looks like a disclosure index.
DOC = re.compile(r"(?i)\.(pdf|zip|xlsx?)(?:[?#]|$)|/documents/d/|/docs/default-source/|/s3/|/uploads/")
DISCLOSURE = re.compile(r"(?i)public[\s_%-]*disclos|\bnl[\s_%-]*(?:3[79]|45)\b|claims?[\s_%-]*data|ageing|"
                        r"grievance|annexure[\s_%-]*iv|all[\s_%-]*forms|quarter|fy[\s_-]*20?2[45]|202[45]-2?[56]")


def links(html: str, base: str) -> list[dict]:
    out, seen = [], set()
    for href, text in HREF.findall(html):
        url = urldefrag(urljoin(base, href.strip()))[0]
        label = " ".join(TAG.sub(" ", text).split())[:160]
        if url in seen or not url.startswith("http"):
            continue
        seen.add(url)
        hay = unquote(url) + " " + label
        if DISCLOSURE.search(hay) or (DOC.search(url) and re.search(r"(?i)nl|disclos", hay)):
            out.append({"url": url, "text": label, "doc": bool(DOC.search(url))})
    return out


def discover(keys: list[str]) -> None:
    crawler = PoliteCrawler(LOG)
    prior = json.loads(LINKS.read_text(encoding="utf-8"))["insurers"] if LINKS.exists() else {}
    try:
        for key in keys:
            t = TARGETS[key]
            res = {"entity": t["entity"], "pages": [], "status": "ok"}
            robots: dict[str, object] = {}
            for page in t["pages"]:  # grows when a home page links to its disclosures
                host = urlparse(page).netloc
                if host not in robots:
                    robots[host] = crawler.robots(key, f"https://{host}/")
                rp, why = robots[host]
                entry = {"url": page, "robots": why}
                if rp is None:
                    entry["status"] = "blocked (robots.txt not readable)"
                    res["status"] = "blocked"
                elif not rp.can_fetch(USER_AGENT, page):
                    crawler._row(key, page, "page", "skipped", 0, "", "disallowed", "")
                    entry["status"] = "disallowed by robots.txt"
                else:
                    r = crawler._get(key, page, "page", "allowed")
                    if r is None:
                        entry["status"] = "network error"
                    else:
                        entry["status"] = r.status_code
                        entry["final_url"] = str(r.url)
                        if r.status_code in BLOCK:
                            res["status"] = "blocked"
                        if r.status_code == 200 and "html" in r.headers.get("content-type", ""):
                            entry["links"] = links(r.text, str(r.url))
                            entry["html_bytes"] = len(r.content)
                res["pages"].append(entry)
                # A home page: follow up to three same-site links that name the public disclosures.
                if page in t.get("home", []) and entry.get("links"):
                    follow = [lk["url"] for lk in entry["links"]
                              if not lk["doc"] and re.search(r"(?i)public[\s_%-]*disclos", lk["url"] + " " + lk["text"])
                              and urlparse(lk["url"]).netloc.split(".", 1)[-1] == host.split(".", 1)[-1]][:3]
                    t["pages"].extend(u for u in follow if u not in t["pages"])
            prior[key] = res
            n = sum(len(p.get("links", [])) for p in res["pages"])
            print(f"{key:20s} {res['status']:8s} {[p['status'] for p in res['pages']]} links={n}", flush=True)
            write_json(LINKS, {"insurers": prior, "log": str(LOG.relative_to(ROOT))}, script=__file__)
    finally:
        crawler.close()


def fetch() -> None:
    with SELECTION.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    crawler = PoliteCrawler(LOG)
    prior = json.loads(FETCHED.read_text(encoding="utf-8"))["files"] if FETCHED.exists() else []
    done = {(f["key"], f["url"]) for f in prior}  # each URL is tried once, whatever the answer
    robots: dict[str, object] = {}
    blocked_run: dict[str, int] = {}
    try:
        for row in rows:
            key, url = row["key"], row["url"]
            if (key, url) in done:
                continue
            if blocked_run.get(key, 0) >= 3:
                prior.append({**row, "status": "not tried: three blocked answers in a row from this insurer"})
                continue
            host = urlparse(url).netloc
            if "irdai.gov.in" in host:
                sys.exit("refusing irdai.gov.in")
            if host not in robots:
                robots[host] = crawler.robots(key, f"https://{host}/")
            rp, why = robots[host]
            rec = {**row, "robots": why}
            if rp is None or not rp.can_fetch(USER_AGENT, url):
                crawler._row(key, url, "pdf", "skipped", 0, "", "disallowed" if rp else "blocked", "")
                rec["status"] = "robots: blocked or disallowed"
                prior.append(rec)
                continue
            r = crawler._get(key, url, "pdf", "allowed")
            if r is None:
                rec["status"] = "network error"
            elif r.status_code in BLOCK:
                blocked_run[key] = blocked_run.get(key, 0) + 1
                rec["status"] = f"HTTP {r.status_code}"
            elif r.status_code != 200 or not (r.content.startswith(b"%PDF") or r.content.startswith(b"PK")):
                blocked_run[key] = 0
                rec["status"] = f"HTTP {r.status_code}, {r.headers.get('content-type', '')[:40]} (not a PDF/zip)"
            else:
                blocked_run[key] = 0
                name = re.sub(r"[^A-Za-z0-9._-]+", "_", unquote(urlparse(url).path).strip("/"))[-120:]
                if not re.search(r"\.(pdf|zip)$", name, re.I):
                    name += ".zip" if r.content.startswith(b"PK") else ".pdf"
                period_tag = re.sub(r"[^A-Za-z0-9]+", "", row.get("period", ""))[:12]
                path = OUT / key / f"{period_tag}__{name}"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(r.content)
                rec.update(status="saved", local=str(path.relative_to(OUT)).replace("\\", "/"),
                           sha256=hashlib.sha256(r.content).hexdigest(), bytes=len(r.content),
                           final_url=str(r.url))
            prior.append(rec)
            print(f"{key:20s} {rec['status'][:60]:60s} {url[:90]}", flush=True)
            write_json(FETCHED, {"files": prior, "log": str(LOG.relative_to(ROOT))}, script=__file__)
    finally:
        crawler.close()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "discover"
    if cmd == "discover":
        discover(sys.argv[2:] or list(TARGETS))
    elif cmd == "fetch":
        fetch()
    else:
        sys.exit(__doc__)
