"""W1 insurer scorecard: read claims and grievance figures out of insurers' own disclosures.

IRDAI requires every general and health insurer to publish quarterly "public
disclosures" (the NL-series forms) on its own website. Three of them carry
insurer-level service data:

  NL-37  Claims Data          claims outstanding at start, reported (booked +
                              reopened), settled, repudiated, outstanding at
                              end, and outstanding claims by age
  NL-39  Ageing of Claims     claims paid, by time taken to pay
  NL-45  Grievance Disposal   complaints opening / added / resolved (fully,
                              partially accepted, rejected) / pending, by type,
                              plus pending complaints by age

This script reads those forms from the files under data/raw/disclosures/ (put
there by hand, from the insurers' own sites, see SOURCES), together with the
Council for Insurance Ombudsmen annual report statement H3 (company-wise
health complaints) and the Lok Sabha reply that says insurer-wise repudiation
reasons are not collected. It writes

    results/w1_disclosures.json             every value, with page and checks
    data/manifests/insurer_disclosures.csv  one row per (file, form)

    python scripts/extract_disclosures.py

**No number in the output is typed by hand.** Every value is read from a
table cell (pdfplumber) or a text line (pymupdf), and is kept next to the raw
string it came from. Where a table prints a total, the components are summed
and compared with it; the result of every comparison is written out, pass or
fail. Where a label is missing in the PDF and a value is placed by position,
the record says so.

The hand-written part is SOURCES: where each file came from, when, and what
robots.txt said. It is copied into the manifest; the sha256 and size in the
manifest are recomputed from the file on every run.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import itertools
import json
import re
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pdfplumber
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

RAW = ROOT / "data" / "raw" / "disclosures"
OUT = ROOT / "results" / "w1_disclosures.json"
MANIFEST = ROOT / "data" / "manifests" / "insurer_disclosures.csv"

# --------------------------------------------------------------------------
# Provenance, recorded at download time (2026-10-13/14 UTC). One entry per
# downloaded file. ``member`` is set when the form is a file inside a zip.
# --------------------------------------------------------------------------
R_NIA = "yes; www.newindia.co.in/robots.txt HTTP 200; no rule matches /assets/docs/ (Disallow only /portal/ etc.)"
R_ABHI = ("yes; www.adityabirlacapital.com/robots.txt HTTP 200 (Disallow abcd.adityabirlacapital.com, *.woff2); "
          "redirect target www.adityabirlahealthinsurance.com/robots.txt HTTP 200 'Allow: /'")
R_MC = ("yes; www.manipalcigna.com/robots.txt HTTP 200; '*' group disallows /*? and /group/, so the "
        "document URL was fetched without its ?t= query string (allowed)")
R_NB = "yes; transactions.nivabupa.com/robots.txt HTTP 404 (no rules => allowed)"
R_UI = "yes; uiic.co.in/robots.txt HTTP 404 (no rules => allowed)"
R_NIC = "yes; nationalinsurance.nic.co.in/robots.txt HTTP 200; /sites/default/files/ not disallowed"
R_STAR = ("yes; d28c6jni2fmamz.cloudfront.net/robots.txt HTTP 403 (RFC 9309: 4xx = unavailable => allowed); "
          "www.starhealth.in itself timed out from this network, so its listing page could not be read")
R_CARE = "yes; cms.careinsurance.com/robots.txt HTTP 404 (no rules => allowed); www.careinsurance.com returned 403 (Akamai)"
R_CIO = "yes; cioins.co.in/robots.txt and www.cioins.co.in/robots.txt HTTP 404 (no rules => allowed)"
R_LS = "yes; sansad.in/robots.txt HTTP 404 (no rules => allowed)"

NIC_ZIP25 = ("https://nationalinsurance.nic.co.in/sites/default/files/Public%20Disclosures_Q4_2024-25.zip",
             "national/NIC_public_disclosures_Q4_2024-25.zip", "2026-10-13T19:49:15+00:00")
NIC_ZIP24 = ("https://nationalinsurance.nic.co.in/sites/default/files/Public%20Disclosures_Q4_2023-24%20%281%29_0.zip",
             "national/NIC_public_disclosures_Q4_2023-24.zip", "2026-10-13T19:50:52+00:00")
UI = "https://uiic.co.in/web/sites/default/files/Public_disclosures/"


def _src(insurer, period, url, local, utc, robots, forms, member=None, notes=""):
    return dict(insurer=insurer, period=period, url=url, local=local, retrieved_utc=utc,
                robots=robots, forms=forms, member=member, notes=notes)


Q4_25, Q4_24 = "FY2024-25 Q4 (as at 31 Mar 2025)", "FY2023-24 Q4 (as at 31 Mar 2024)"
SOURCES = [
    _src("New India Assurance", Q4_25,
         "https://www.newindia.co.in/assets/docs/public-disclosure/Public%20Disclosure%20March_2025.pdf",
         "new_india/NIA_public_disclosure_2025-03.pdf", "2026-10-13T19:39:00+00:00", R_NIA,
         ["NL-37", "NL-39", "NL-45"], notes="full NL bundle"),
    _src("New India Assurance", Q4_24,
         "https://www.newindia.co.in/assets/docs/public-disclosure/Public%20Disclosure%20March%202024%20(1).pdf",
         "new_india/NIA_public_disclosure_2024-03.pdf", "2026-10-13T19:39:38+00:00", R_NIA,
         ["NL-37", "NL-39", "NL-45"], notes="full NL bundle"),
    _src("Aditya Birla Health", Q4_25,
         "https://www.adityabirlacapital.com/healthinsurance/assets/PDF/20250709T090902.pdf",
         "aditya_birla_health/20250709T090902.pdf", "2026-10-13T19:41:25+00:00", R_ABHI,
         ["NL-37", "NL-39", "NL-45"],
         notes="full NL bundle; redirected to www.adityabirlahealthinsurance.com/assets/PDF/20250709T090902.pdf; "
               "URL found by web search because the disclosure page is rendered by JavaScript"),
    _src("Aditya Birla Health", Q4_24,
         "https://www.adityabirlahealthinsurance.com/assets/PDF/20241025T044804.pdf",
         "aditya_birla_health/20241025T044804.pdf", "2026-10-13T19:41:34+00:00", R_ABHI,
         ["NL-37", "NL-39", "NL-45"], notes="full NL bundle; URL found by web search"),
    _src("ManipalCigna", Q4_25,
         "https://www.manipalcigna.com/documents/20124/131100/Public+Disclosure+Mar+25-Final_1.pdf/853b41e7-1954-229c-ff8c-4cdf81f06881",
         "manipalcigna/MCHI_public_disclosure_2025-03.pdf", "2026-10-13T19:44:06+00:00", R_MC,
         ["NL-37", "NL-39", "NL-45"], notes="full NL bundle; link read from manipalcigna.com/disclosures/public-disclosures"),
    _src("ManipalCigna", Q4_24,
         "https://www.manipalcigna.com/documents/20124/0/Public+Disclosure+Mar+24-Final_1.pdf/104412ef-a99a-97bc-3ec6-71a170109bb1",
         "manipalcigna/MCHI_public_disclosure_2024-03.pdf", "2026-10-13T19:44:07+00:00", R_MC,
         ["NL-37", "NL-39", "NL-45"], notes="full NL bundle"),
    _src("Niva Bupa", Q4_25,
         "https://transactions.nivabupa.com/pages/doc/pub-dis/quarterly-reports/Website-Public-Disclosures-Mar-2025.pdf?v=1.0",
         "niva_bupa/NBHI_public_disclosure_2025-03.pdf", "2026-10-13T19:44:48+00:00", R_NB,
         ["NL-37", "NL-39", "NL-45"], notes="full NL bundle; link read from transactions.nivabupa.com/pages/public-disclosures.aspx"),
    _src("Niva Bupa", Q4_24,
         "https://transactions.nivabupa.com/pages/doc/pub-dis/quarterly-reports/Public-disclosure-Reports-March-2024.pdf?v=1.1",
         "niva_bupa/NBHI_public_disclosure_2024-03.pdf", "2026-10-13T19:44:49+00:00", R_NB,
         ["NL-37", "NL-39", "NL-45"], notes="full NL bundle"),
    _src("Care Health", Q4_25,
         "https://cms.careinsurance.com/cms/public/uploads/uploads/public_disclosure/FY%2024-25/Qtr%204%2024-25/PublicDisclosure_1756111277.pdf",
         "care_health/CARE_public_disclosure_2025-03.pdf", "2026-10-13T19:54:47+00:00", R_CARE,
         ["NL-37", "NL-39", "NL-45"], notes="full NL bundle; link read from cms.careinsurance.com/cms/public/public_disclosure"),
    _src("Care Health", Q4_24,
         "https://cms.careinsurance.com/cms/public/uploads/uploads/public_disclosure/FY%2023-24/Qtr%204%2023-24/Qtr_4_23_24_1755597904.pdf",
         "care_health/CARE_public_disclosure_2024-03.pdf", "2026-10-13T19:55:01+00:00", R_CARE,
         ["NL-37", "NL-39", "NL-45"], notes="full NL bundle"),
    _src("Star Health", "FY2024-25 Q3 (as at 31 Dec 2024; nine months year-to-date)",
         "https://d28c6jni2fmamz.cloudfront.net/Website_PD_Q3_FY_25_V1_8bf506a79f.pdf",
         "star_health/STAR_public_disclosure_2024-12.pdf", "2026-10-13T19:54:00+00:00", R_STAR,
         ["NL-37", "NL-39", "NL-45"],
         notes="Q4 FY2024-25 file not found (listing page on www.starhealth.in unreachable; not in search index); "
               "Q3 is the latest FY2024-25 bundle found; URL found by web search"),
    _src("Star Health", "FY2022-23 Q4 (as at 31 Mar 2023)",
         "https://d28c6jni2fmamz.cloudfront.net/PD_FY_23_Q4_V2_4_14dcf85789.pdf",
         "star_health/STAR_public_disclosure_2023-03.pdf", "2026-10-13T19:54:07+00:00", R_STAR,
         ["NL-37", "NL-39", "NL-45"], notes="latest full-year Star bundle found; URL found by web search"),
    _src("United India", Q4_25, UI + "NL-37-CLAIMS%20DATA_9_0.pdf", "united_india/UIIC_NL-37_2025-03.pdf",
         "2026-10-13T19:47:34+00:00", R_UI, ["NL-37"], notes="per-form file; listed on uiic.co.in/web/public-disclosures/2024-25/Fourth Quarter"),
    _src("United India", Q4_25, UI + "NL-39-%20AGEING%20OF%20CLAIMS_12_0.pdf", "united_india/UIIC_NL-39_2025-03.pdf",
         "2026-10-13T19:47:36+00:00", R_UI, ["NL-39"], notes="per-form file"),
    _src("United India", Q4_25, UI + "NL-45-GRIEVANCE%20DISPOSAL_10_0.pdf", "united_india/UIIC_NL-45_2025-03.pdf",
         "2026-10-13T19:47:37+00:00", R_UI, ["NL-45"], notes="per-form file"),
    _src("United India", Q4_24, UI + "NL-37-CLAIMS%20DATA%20%281%29.pdf", "united_india/UIIC_NL-37_2024-03.pdf",
         "2026-10-13T19:47:38+00:00", R_UI, ["NL-37"], notes="per-form file; listed on uiic.co.in/web/public-disclosures/2023-24/Fourth Quarter"),
    _src("United India", Q4_24, UI + "NL-39-%20AGEING%20OF%20CLAIMS%20%282%29.pdf", "united_india/UIIC_NL-39_2024-03.pdf",
         "2026-10-13T19:47:40+00:00", R_UI, ["NL-39"], notes="per-form file"),
    _src("United India", Q4_24, UI + "NL-45-GRIEVANCE%20DISPOSAL_6.pdf", "united_india/UIIC_NL-45_2024-03.pdf",
         "2026-10-13T19:47:42+00:00", R_UI, ["NL-45"], notes="per-form file"),
]
for _form in ("NL-37", "NL-39", "NL-45"):
    for (_url, _zip, _utc), _per, _tag, _dir in ((NIC_ZIP25, Q4_25, "2025-03", "Forms for uploading"),
                                                 (NIC_ZIP24, Q4_24, "2024-03", "Public Disclosures_Q4_2023-24")):
        SOURCES.append(_src("National Insurance", _per, _url, f"national/NIC_{_form}_{_tag}.pdf", _utc, R_NIC,
                            [_form], member=(_zip, _dir, _form),
                            notes=f"member of {Path(_zip).name}; zip listed on "
                                  "nationalinsurance.nic.co.in/about-us/public-disclosure/non-life-disclosure-forms"))

# --------------------------------------------------------------------------
# L7 (owner's decision, 26 Nov 2026): NL forms of further insurers, fetched on
# 27 Nov 2026 by scripts/l7_collect_disclosures.py from each insurer's own
# site (robots.txt read first, 2 s gap, every request in
# data/census/crawl_log_l7.csv). URL, robots verdict and the referring listing
# page come from results/l7_disclosures_fetch.json; the retrieval time from the
# log. The period of each file was read from the form's own printed heading
# ("Upto the quarter ending ...") before it was listed here.
# --------------------------------------------------------------------------
L7_FETCH = ROOT / "results" / "l7_disclosures_fetch.json"
L7_LOG = ROOT / "data" / "census" / "crawl_log_l7.csv"
L7_INSURER = {"bajaj_general": "Bajaj Allianz General", "chola_ms": "Cholamandalam MS",
              "iffco_tokio": "IFFCO Tokio", "magma": "Magma HDI", "go_digit": "Go Digit",
              "hdfc_ergo": "HDFC ERGO", "tata_aig": "Tata AIG", "kshema": "Raheja QBE",
              "universal_sompo": "Universal Sompo", "reliance_general": "Reliance General"}
Q2_27 = "FY2026-27 Q2 (as at 30 Sep 2026)"
#: local file -> (period as printed, forms read from it)
L7_FILES = {
    "bajaj_general/FY202425Q4__download-documents_financialinformation_general_2024-25q4_NL-37.pdf": (Q4_25, ["NL-37"]),
    "bajaj_general/FY202425Q4__download-documents_financialinformation_general_2024-25q4_NL-39.pdf": (Q4_25, ["NL-39"]),
    "bajaj_general/FY202425Q4__download-documents_financialinformation_general_2024-25q4_NL-45.pdf": (Q4_25, ["NL-45"]),
    "chola_ms/FY202425Q4__documents_20121_o_Public_Disclosures_for_Q4_FY_2024-25.pdf_229a6908-e442-a042-6b3b-"
    "8ba7c0ac3bb8.pdf": (Q4_25, ["NL-37", "NL-39", "NL-45"]),
    "iffco_tokio/FY202425Q4__content_dam_iffcotokio_iffco-pdf_public-disclosure-march-2025.pdf":
        (Q4_25, ["NL-37", "NL-39", "NL-45"]),
    "magma/FY202425Q4__documents_d_magmainsurance_NL_Q4FY_24-25_v1.pdf": (Q4_25, ["NL-37", "NL-39", "NL-45"]),
    "go_digit/FY202425Q4__content_dam_godigit_general_financials_public-disclosure_2024-2025_nl-37-claims-data.pdf":
        (Q4_25, ["NL-37"]),
    "hdfc_ergo/latesttochec__documents_NL-37-CLAIMSDATA-778585677281.pdf": (Q2_27, ["NL-37"]),
    "hdfc_ergo/latesttochec__documents_NL-39-AGEINGOFCLAIMS-621488864472.pdf": (Q2_27, ["NL-39"]),
    "tata_aig/FY202425Q4to__s3_NL_37_ad5b0fc01a.pdf": (Q4_25, ["NL-37"]),
    "tata_aig/latesttochec__s3_NL_37_b48893062d.pdf": (Q2_27, ["NL-37"]),
    "tata_aig/latesttochec__s3_NL_39_4f6e7a838e.pdf": (Q2_27, ["NL-39"]),
    "kshema/FY202425Q4__uploads_images_public-disclosures_pdf_2024-25_quarter4_NL-37-Claims-Data.pdf":
        (Q4_25, ["NL-37"]),
    "kshema/FY202425Q4__uploads_images_public-disclosures_pdf_2024-25_quarter4_NL-39-Ageing-of-Claims.pdf":
        (Q4_25, ["NL-39"]),
    "universal_sompo/FY202425Q4__assets_file_public-disclosure_FY-2024-2025_Q4_NL-37-CLAIMS-DATA.pdf":
        (Q4_25, ["NL-37"]),
    "universal_sompo/FY202425Q4__assets_file_public-disclosure_FY-2024-2025_Q4_NL-39-AGEING-OF-CLAIMS.pdf":
        (Q4_25, ["NL-39"]),
    "reliance_general/FY202425Q4__downloads_pd-q4-24-25.pdf": (Q4_25, ["NL-37", "NL-39", "NL-45"]),
}


def _l7_sources() -> list[dict]:
    if not L7_FETCH.exists():
        return []
    utc = {}
    if L7_LOG.exists():
        with L7_LOG.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["kind"] == "pdf" and r["status"] == "200":
                    utc[r["url"]] = r["utc"]
    out = []
    for f in json.loads(L7_FETCH.read_text(encoding="utf-8"))["files"]:
        if f.get("status") != "saved" or f["local"] not in L7_FILES:
            continue
        period, forms = L7_FILES[f["local"]]
        where = (f"link read from {f['referrer']}" if f.get("referrer") else f["how_found"])
        out.append(_src(L7_INSURER[f["key"]], period, f["url"], f["local"], utc.get(f["url"], "not recorded"),
                        "yes; " + f["robots"], forms, notes=f"L7 polite fetch, 27 Nov 2026; {where}"))
    return out


SOURCES += _l7_sources()

CIO_SOURCES = [
    _src("Council for Insurance Ombudsmen", "FY2023-24 (01.04.2023 to 31.03.2024)",
         "https://cioins.co.in/annualreports/AnnualReport2023-2024.pdf", "cio/CIO_AnnualReport2023-2024.pdf",
         "2026-10-13T19:58:56+00:00", R_CIO, ["Statement H3"], notes="linked from www.cioins.co.in/AnnualReports"),
    _src("Council for Insurance Ombudsmen", "FY2024-25 (01.04.2024 to 31.03.2025)",
         "https://cioins.co.in/annualreports/AnnualReport2024-2025.pdf", "cio/CIO_AnnualReport2024-2025.pdf",
         "2026-10-13T19:58:31+00:00", R_CIO, ["Statement H3"],
         notes="image-only PDF (no text layer); not extracted, no OCR used"),
]
LS_SOURCES = [
    _src("Lok Sabha (Ministry of Health and Family Welfare)", "answered 24 Jul 2026",
         "https://sansad.in/getFile/lsapps/loksabhaquestions/annex/188/AU1146_Rq9U22.pdf?source=lsapps",
         "parliament/LS18_S8_AU1146_Rq9U22.pdf", "2026-10-13T20:03:32+00:00", R_LS, ["LS USQ 1146"],
         notes="found via sansad.in/api_ls/question/qetFilteredQuestionsAns (Lok Sabha 18, session 8)"),
    _src("Lok Sabha (Ministry of Finance)", "answered 10 Aug 2026",
         "https://sansad.in/getFile/lsapps/loksabhaquestions/annex/188/AU3556_EndnJB.pdf?source=lsapps",
         "parliament/LS18_S8_AU3556_EndnJB.pdf", "2026-10-13T20:03:34+00:00", R_LS, ["LS USQ 3556"],
         notes="related: repudiation data held at aggregate level"),
    _src("Lok Sabha (Ministry of Health and Family Welfare)", "answered 24 Jul 2026",
         "https://sansad.in/getFile/lsapps/loksabhaquestions/annex/188/AU1081_rkcDvL.pdf?source=lsapps",
         "parliament/LS18_S8_AU1081_rkcDvL.pdf", "2026-10-13T20:03:33+00:00", R_LS, ["LS USQ 1081"],
         notes="checked and not relevant: CGHS reimbursement, not insurers"),
]

# Insurers that could not be covered, and why. Written verbatim into the output.
NOT_FOUND = [
    {"insurer": "Oriental Insurance", "what": "NL-37, NL-39, NL-45",
     "why": "orientalinsurance.org.in renders its disclosure list from cms.orientalinsurance.org.in/cms/api/"
            "public-disclosures, which returned HTTP 403 (needs a token; not bypassed). The forms themselves are "
            "hosted on oicl-cms-media.s3.ap-south-1.amazonaws.com, whose robots.txt is 'User-agent: * / "
            "Disallow: /', so nothing was downloaded from it (robots refusal)."},
    {"insurer": "Star Health", "what": "NL-37/39/45 for FY2024-25 Q4 and FY2023-24 Q4",
     "why": "www.starhealth.in (disclosure listing and robots.txt) timed out from this network; the Q4 files "
            "on its CloudFront host are not in the search index. Used FY2024-25 Q3 (nine months) and "
            "FY2022-23 Q4 instead."},
    {"insurer": "Care Health", "what": "www.careinsurance.com pages",
     "why": "HTTP 403 (Akamai) on every request including robots.txt; not bypassed. The forms were found on "
            "Care's own CMS host cms.careinsurance.com, which serves robots.txt as 404."},
    {"insurer": "IRDAI", "what": "anything on irdai.gov.in",
     "why": "not fetched: irdai.gov.in robots.txt disallows all agents (project policy, scripts/check_robots.py)."},
    {"insurer": "Council for Insurance Ombudsmen", "what": "FY2024-25 annual report company-wise tables",
     "why": "AnnualReport2024-2025.pdf is scanned images with no text layer (96 of 98 pages have 0 text "
            "characters); not extracted, because OCR digits could not be guaranteed."},
]

# --------------------------------------------------------------------------
# Number parsing
# --------------------------------------------------------------------------
NIL = {"-", "–", "—", "nil", "Nil", "NIL"}


def norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def parse_num(raw):
    """Return (value, flag) for a printed cell, or (None, reason).

    PDFs from several insurers break a number with one stray space after its
    first digit ("4 7,328", "1 ,57,97,225", "- 489.43"); that one space is
    dropped. Anything else with a space ("3 ,442 4 ,268", "139512.39 3516") is
    two cells merged by the table reader and is refused rather than glued into
    a number that was never printed. "(x)" is negative. A dash is a printed
    nil and becomes 0. Scientific notation is accepted but flagged, because it
    means the PDF lost digits.
    """
    if raw is None:
        return None, "empty"
    s = norm(raw)
    if s == "":
        return None, "empty"
    if s in NIL:
        return 0, "printed dash = nil"
    if " " in s and not re.fullmatch(r"[-(]?\d? [^ ]+", s):
        return None, "cell holds more than one number (merged cells in PDF table)"
    s2 = s.replace(" ", "").rstrip("*")
    neg = s2.startswith("(") and s2.endswith(")")
    if neg:
        s2 = s2[1:-1]
    if "," in s2 and not re.fullmatch(r"-?\d{1,3}(,\d{2,3})*(\.\d+)?", s2):
        return None, "digit grouping not valid (merged cells in PDF table)"
    s2 = s2.replace(",", "")
    if re.fullmatch(r"-?\d+(\.\d+)?", s2):
        v = float(s2)
        v = -v if neg else v
        return (int(v) if v.is_integer() and "." not in s2 else v), None
    if re.fullmatch(r"-?\d+(\.\d+)?[eE][+-]?\d+", s2):
        return float(s2), "scientific notation in PDF: digits lost"
    return None, "not a number"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# --------------------------------------------------------------------------
# Locating forms and their context
# --------------------------------------------------------------------------
FORM_PAT = {
    "NL-37": re.compile(r"NL\s*-?\s*37\s*-?\s*CLAIMS\s+DATA", re.I),
    "NL-39": re.compile(r"NL\s*-?\s*39\s*-?\s*AGEING\s+OF\s+CLAIMS", re.I),
    "NL-45": re.compile(r"NL\s*-?\s*45\s*-?\s*GR[IE]{2}VANCE\s+DISPOSAL", re.I),
}
TITLE_PAT = {
    "NL-37": re.compile(r"FORM\s+NL\s*-?\s*37[^\n]*", re.I),
    "NL-39": re.compile(r"FORM\s+NL\s*-?\s*39[^\n]*", re.I),
    "NL-45": re.compile(r"FORM\s+NL\s*-?\s*45[^\n]*", re.I),
}
YTD = re.compile(r"up\s*to\s+the\s+quarter|upto\s+the\s+quarter|year\s+ended|for\s+the\s+year|"
                 r"period\s+up\s*to|nine\s+months", re.I)
QTR = re.compile(r"(for\s+the\s+)?quarter\s+end(ed|ing)", re.I)
AMT = re.compile(r"amount|lakh|rs\.?\s*in|₹", re.I)
CNT = re.compile(r"no\.?\s*of\s+claims|claims\s+only|number\s+of\s+claims", re.I)


def form_pages(pdf, form: str) -> list[int]:
    """0-based pages whose text names the form (skips the bundle's index page)."""
    hits = []
    for i, p in enumerate(pdf.pages):
        t = p.extract_text() or ""
        # index pages list every form; a real form page lists one or two
        if (FORM_PAT[form].search(t)
                and not re.search(r"NL\s*-?\s*1\s*-?\s*B\s*-?\s*RA.*\n.*NL\s*-?\s*2", t[:3000])
                and len(set(re.findall(r"NL\s*-?\s*(\d+)", t))) <= 4):
            hits.append(i)
    return hits


def form_title(doc_text: str, form: str) -> str:
    m = TITLE_PAT[form].search(doc_text)
    return norm(m.group(0)) if m else "not found"


def crop_text(page, top: float, bottom: float) -> str:
    if bottom <= top + 1:
        return ""
    return page.crop((0, max(0, top), page.width, min(page.height, bottom))).extract_text() or ""


def classify(ctx: str, page_text: str, kind: str, ordinal: int, siblings: list[str]) -> tuple[str, str]:
    """Return (label, how) for a block's period basis or unit, read from the
    text printed above it. Falls back to an explicit inference, never a guess
    without a note."""
    if kind == "period":
        if YTD.search(ctx):
            return "year-to-date", "printed above block"
        if QTR.search(ctx):
            return "quarter", "printed above block"
        if any(s == "year-to-date" for s in siblings):
            return "quarter", "inferred: no label; another block on the page is labelled up-to-quarter"
        if YTD.search(page_text) and not QTR.search(page_text):
            return "year-to-date", "inferred: only an up-to-quarter label on the page"
        return "not printed", "no period label found"
    if AMT.search(ctx) and not CNT.search(ctx[-120:]):
        return "Rs lakh", "printed above block"
    if CNT.search(ctx):
        return "count", "printed above block"
    if ordinal == 0 and "Rs lakh" in siblings:
        return "count", "inferred: first block; a later block is labelled as amount"
    return "not printed", "no unit label found"


def blocks(page, header_re: re.Pattern):
    """Split every table on the page into blocks that start at a header row.

    Yields dicts with header (list of cells), rows (list of lists), header_top
    and the text printed between the previous block and this header."""
    out = []
    prev_y = 0.0
    for t in page.find_tables():
        rows = t.extract()
        heads = [i for i, r in enumerate(rows) if any(header_re.search(norm(c)) for c in r if c)]
        for k, h in enumerate(heads):
            end = heads[k + 1] if k + 1 < len(heads) else len(rows)
            y = t.rows[h].bbox[1]
            # rows inside the table above the header carry labels too
            above = [norm(" ".join(c for c in r if c)) for r in rows[(heads[k - 1] + 1 if k else 0):h]]
            ctx = crop_text(page, prev_y, y) + "\n" + "\n".join(above)
            out.append({"header": rows[h], "header_idx": h, "rows": rows[h + 1:end], "all_rows": rows,
                        "ctx": ctx, "header_top": y})
            prev_y = y
        prev_y = max(prev_y, t.bbox[3]) if not heads else prev_y
    return out


def label_of(row: list) -> tuple[int, str]:
    """Index and text of the first cell that reads as a label."""
    for i, c in enumerate(row[:4]):
        s = norm(c)
        if len(re.findall(r"[A-Za-z]", s)) >= 3:
            return i, s
    return -1, ""


def check(name: str, components: dict, printed, printed_name: str, *, amount: bool,
          note: str = "", printed_raw=None, printed_flag=None) -> dict:
    vals = {k: v for k, v in components.items() if v is not None}
    if printed_flag and "scientific" in printed_flag:
        return {"check": name, "components": components, "printed_total_metric": printed_name,
                "printed_total_raw": printed_raw, "result": "not checkable",
                "why": "printed total is in scientific notation (digits lost in the PDF)", "note": note}
    if norm(printed_raw) in NIL and any(vals.values()):
        return {"check": name, "components": components, "printed_total_metric": printed_name,
                "printed_total_raw": printed_raw, "result": "not checkable",
                "why": "total row printed as '-' although its components are non-zero", "note": note}
    if printed is None or len(vals) < len(components):
        missing = [k for k, v in components.items() if v is None]
        return {"check": name, "components": components, "printed_total_metric": printed_name,
                "printed_total": printed, "result": "not checkable",
                "why": f"missing: {missing}" if missing else "no printed total", "note": note}
    s = sum(vals.values())
    diff = round(s - printed, 6)
    tol = 0.5 * len(vals) + 1e-6 if amount else 0.5
    if abs(diff) < 1e-9:
        res = "pass"
    elif abs(diff) <= tol and amount:
        res = "pass (within rounding of lakh figures)"
    else:
        res = "fail"
    return {"check": name, "components": components, "sum_of_components": round(s, 6),
            "printed_total_metric": printed_name, "printed_total": printed, "difference": diff,
            "result": res, "note": note}


# --------------------------------------------------------------------------
# NL-37 Claims Data
# --------------------------------------------------------------------------
NL37_ROWS = [
    ("opening", re.compile(r"O/S at the beginning", re.I)),
    ("reported", re.compile(r"^\d*\s*Claims reported during", re.I)),
    ("booked", re.compile(r"Booked During", re.I)),
    ("reopened", re.compile(r"Reopened", re.I)),
    ("other_adj_reported", re.compile(r"^\(c\)\s*Other Adjustment", re.I)),
    ("settled", re.compile(r"Claims Settled during", re.I)),
    ("paid", re.compile(r"^\(a\)\s*paid during", re.I)),
    ("other_adj_settled", re.compile(r"^\(b\)\s*Other Adjustment", re.I)),
    ("repudiated", re.compile(r"Claims Repudiated", re.I)),
    ("other_adj_repudiated", re.compile(r"^Other Adjustment", re.I)),
    ("unclaimed", re.compile(r"^Unclaimed", re.I)),
    ("closing", re.compile(r"O/S at End", re.I)),
    ("age_lt_3m", re.compile(r"Less than 3\s*months", re.I)),
    ("age_3_6m", re.compile(r"^3 months to 6 months", re.I)),
    ("age_6_12m", re.compile(r"^6\s*months to 1 year", re.I)),
    ("age_gt_1y", re.compile(r"^1\s*year and above", re.I)),
]
AGE_KEYS = ["age_lt_3m", "age_3_6m", "age_6_12m", "age_gt_1y"]
REPORT_LINES = ("Health", "Total Health", "Total")


def nl37(pdf, pages, meta) -> tuple[list, list]:
    values, recs = [], []
    for pi in pages:
        page = pdf.pages[pi]
        ptext = page.extract_text() or ""
        bl = blocks(page, re.compile(r"^Claims Experience$", re.I))
        units, periods = [], []
        for k, b in enumerate(bl):
            u = classify(b["ctx"], ptext, "unit", k, units)
            units.append(u[0])
            b["unit"] = u
        for b in bl:
            pr = classify(b["ctx"], ptext, "period", 0, periods)
            periods.append(pr[0])
            b["period"] = pr
        for k, b in enumerate(bl):
            if b["unit"][0] == "not printed" and k == 0 and "Rs lakh" in units:
                b["unit"] = ("count", "inferred: first block; a later block is labelled as amount")
            if b["period"][0] == "not printed" and "year-to-date" in periods:
                b["period"] = ("quarter", "inferred: no label; another block on the page is labelled up-to-quarter")
        mark_ambiguous_periods(bl, unit_of=lambda b: b["unit"][0])
        for k, b in enumerate(bl):
            cols = {norm(c): i for i, c in enumerate(b["header"]) if c and norm(c)}
            line_cols = {n: i for n, i in cols.items() if not re.match(r"^(s\.?\s*no\.?|sl\.?\s*no\.?|claims experience)$", n, re.I)}
            data: dict[str, dict] = {}
            labels: dict[str, str] = {}
            prev_key = None
            for r in b["rows"]:
                li, lab = label_of(r)
                key = next((kk for kk, rx in NL37_ROWS if rx.search(lab)), None) if lab else None
                note = None
                if key is None and not lab and prev_key == "age_6_12m":
                    key, lab, note = "age_gt_1y", "", "label blank in PDF table; placed by position after '6 months to 1 year'"
                if key is None or key in data:
                    prev_key = key or prev_key
                    continue
                prev_key = key
                labels[key] = lab
                data[key] = {}
                for name, ci in line_cols.items():
                    raw = r[ci] if ci < len(r) else None
                    v, flag = parse_num(raw)
                    data[key][name] = (v, raw, flag, note)
            amount = b["unit"][0] == "Rs lakh"
            blk = {"page": pi + 1, "block": k, "unit": b["unit"][0], "unit_basis": b["unit"][1],
                   "period_basis": b["period"][0], "period_basis_how": b["period"][1]}
            lines_present = [n for n in REPORT_LINES if n in line_cols]
            totals_for = {"booked": "reported", "reopened": "reported", "other_adj_reported": "reported",
                          **{a: "closing" for a in AGE_KEYS}}
            for key, per_line in data.items():
                for line in lines_present:
                    v, raw, flag, note = per_line[line]
                    pt = None
                    if key in totals_for and totals_for[key] in data:
                        pt = {"metric_as_printed": labels[totals_for[key]], "value": data[totals_for[key]][line][0]}
                    elif line == "Health" and "Total" in per_line:
                        pt = {"metric_as_printed": f"{labels[key]} [column 'Total']", "value": per_line["Total"][0]}
                    values.append({**meta, "form": "NL-37", **blk, "line": line,
                                   "metric_as_printed": labels[key] or f"(blank label; {key})", "metric_key": key,
                                   "value": v, "raw": raw, "parse_flag": flag, "note": note, "printed_total": pt})

            def g(key, line, data=data):
                return data.get(key, {}).get(line, (None,))[0]

            def graw(key, line, data=data):
                t = data.get(key, {}).get(line)
                return (t[1], t[2]) if t else (None, None)

            def printed_or(key, line, parts, labels=labels):
                """Printed value of a sub-total row, or the sum of the rows
                under it when the sub-total is blank or a dash (UIIC and Care
                print 'Claims Settled' / 'O/S at End' blank and fill only the
                rows beneath)."""
                v = g(key, line)
                raw = graw(key, line)[0]
                sub = [g(p, line) for p in parts]
                if v is not None and not (norm(raw) in NIL and any(sub)):
                    return v, None
                if None in sub or not parts:
                    return None, None
                return sum(sub), f"'{labels.get(key, key)}' not printed; used sum of {parts}"

            for line in lines_present:
                base = {**meta, "form": "NL-37", **blk, "line": line}
                recs.append({**base, **check("reported = booked + reopened",
                                             {labels.get("booked", "booked"): g("booked", line),
                                              labels.get("reopened", "reopened"): g("reopened", line)},
                                             g("reported", line), labels.get("reported", "reported"), amount=amount,
                                             note=("printed '(c) Other Adjustment' = "
                                                   f"{g('other_adj_reported', line)}"),
                                             printed_raw=graw("reported", line)[0],
                                             printed_flag=graw("reported", line)[1])})
                recs.append({**base, **check("O/S at end = sum of ageing buckets",
                                             {labels.get(a, a): g(a, line) for a in AGE_KEYS},
                                             g("closing", line), labels.get("closing", "closing"), amount=amount,
                                             printed_raw=graw("closing", line)[0],
                                             printed_flag=graw("closing", line)[1])})
                op = g("opening", line)
                rp, n1 = printed_or("reported", line, ["booked", "reopened"])
                st, n2 = printed_or("settled", line, ["paid"])
                rj = g("repudiated", line)
                cl, n3 = printed_or("closing", line, AGE_KEYS)
                notes = [n for n in (n1, n2, n3) if n]
                name = "roll-forward: opening + reported - settled - repudiated = O/S at end"
                if None in (op, rp, st, rj, cl):
                    recs.append({**base, "check": name, "result": "not checkable",
                                 "why": "a row is missing or unreadable", "notes": notes})
                    continue
                resid = op + rp - st - rj - cl
                adjs = [a for a in ("other_adj_settled", "other_adj_repudiated", "unclaimed") if g(a, line)]
                variants = {"no adjustment": resid}
                for n in range(1, len(adjs) + 1):
                    for combo in itertools.combinations(adjs, n):
                        variants["minus " + " and ".join(labels.get(a, a) for a in combo)] = (
                            resid - sum(g(a, line) for a in combo))
                tol = 0.5 * 8 if amount else 0.5
                hit = next((k for k, r in variants.items() if abs(r) <= tol), None)
                recs.append({**base, "check": name, "residuals": {k: round(r, 6) for k, r in variants.items()},
                             "notes": notes,
                             "result": ("pass" if hit == "no adjustment" else
                                        f"pass after printed adjustment row ({hit})" if hit else "fail")})
            # across lines
            if "Total" in line_cols:
                comp_cols = [n for n in line_cols if not n.lower().startswith("total")]
                for key in ("opening", "reported", "settled", "repudiated", "closing"):
                    if key not in data:
                        continue
                    recs.append({**meta, "form": "NL-37", **blk, "line": "all lines",
                                 **check(f"'{labels[key]}': sum of line columns = column 'Total'",
                                         {c: data[key][c][0] for c in comp_cols}, data[key]["Total"][0], "Total",
                                         amount=amount, printed_raw=data[key]["Total"][1],
                                         printed_flag=data[key]["Total"][2])})
            if "Total Health" in line_cols:
                for key in ("reported", "settled", "repudiated", "closing"):
                    if key not in data:
                        continue
                    hc = [c for c in ("Health", "Personal Accident", "Travel") if c in line_cols]
                    recs.append({**meta, "form": "NL-37", **blk, "line": "Total Health",
                                 **check(f"'{labels[key]}': Health + PA + Travel = Total Health",
                                         {c: data[key][c][0] for c in hc}, data[key]["Total Health"][0],
                                         "Total Health", amount=amount, printed_raw=data[key]["Total Health"][1],
                                         printed_flag=data[key]["Total Health"][2])})
    return values, recs


def mark_ambiguous_periods(bl: list[dict], unit_of=lambda b: None) -> None:
    """Two blocks on one page with the same unit cannot both be the same period.

    Context-based labelling can copy the label above the first block onto the
    second (ManipalCigna NL-39, FY2024-25: two blocks both "quarter", the
    second plainly year-to-date). Rather than guess, both are marked.
    """
    groups: dict[tuple, list[dict]] = {}
    for b in bl:
        if b["period"][0] != "not printed":
            groups.setdefault((unit_of(b), b["period"][0]), []).append(b)
    for (_, label), members in groups.items():
        if len(members) > 1:
            for b in members:
                b["period"] = ("ambiguous", f"{len(members)} blocks on one page labelled '{label}'")


# --------------------------------------------------------------------------
# NL-39 Ageing of Claims (claims paid, by time to pay)
# --------------------------------------------------------------------------
def nl39(pdf, pages, meta) -> tuple[list, list]:
    values, recs = [], []
    for pi in pages:
        page = pdf.pages[pi]
        ptext = page.extract_text() or ""
        bl = blocks(page, re.compile(r"^Line of Business$", re.I))
        periods = []
        for b in bl:
            b["period"] = classify(b["ctx"], ptext, "period", 0, periods)
            periods.append(b["period"][0])
        for b in bl:
            if b["period"][0] == "not printed" and "year-to-date" in periods:
                b["period"] = ("quarter", "inferred: no label; another block on the page is labelled up-to-quarter")
        mark_ambiguous_periods(bl)
        for k, b in enumerate(bl):
            sub = next((r for r in b["rows"][:3] if any(re.search(r"upto\s*1|up to 1", norm(c), re.I) for c in r if c)), None)
            buckets = [norm(c) for c in sub if c and norm(c)] if sub else []
            health = next((r for r in b["rows"] if label_of(r)[1].lower() == "health"), None)
            blk = {"page": pi + 1, "block": k, "period_basis": b["period"][0], "period_basis_how": b["period"][1]}
            base = {**meta, "form": "NL-39", **blk, "line": "Health"}
            if health is None:
                recs.append({**base, "check": "health row", "result": "not found"})
                continue
            li, _ = label_of(health)
            cells = [(c, *parse_num(c)) for c in health[li + 1:] if c is not None and norm(c) != ""]
            nums = [(raw, v, f) for raw, v, f in cells if v is not None]
            if len(nums) != 16:
                recs.append({**base, "check": "health row has 16 values", "result": "fail",
                             "why": f"found {len(nums)} values"})
                continue
            names = ([f"No. of claims paid: {x}" for x in buckets[:7]] if len(buckets) >= 14 else
                     [f"No. of claims paid: bucket {i + 1} (header not read)" for i in range(7)])
            names += ([f"Amount of claims paid: {x}" for x in buckets[7:14]] if len(buckets) >= 14 else
                      [f"Amount of claims paid: bucket {i + 1} (header not read)" for i in range(7)])
            names += ["Total No. of claims paid", "Total amount of claims paid"]
            for i, (nm, (raw, v, f)) in enumerate(zip(names, nums, strict=True)):
                unit = "count" if i < 7 or i == 14 else "Rs lakh"
                pt = ({"metric_as_printed": names[14], "value": nums[14][1]} if i < 7 else
                      {"metric_as_printed": names[15], "value": nums[15][1]} if i < 14 else None)
                values.append({**base, "unit": unit, "metric_as_printed": nm, "value": v, "raw": raw,
                               "parse_flag": f, "printed_total": pt})
            recs.append({**base, "unit": "count", **check("sum of count buckets = Total No. of claims paid",
                         {names[i]: nums[i][1] for i in range(7)}, nums[14][1], names[14], amount=False)})
            recs.append({**base, "unit": "Rs lakh", **check("sum of amount buckets = Total amount of claims paid",
                         {names[i]: nums[i][1] for i in range(7, 14)}, nums[15][1], names[15], amount=True)})
    return values, recs


# --------------------------------------------------------------------------
# NL-45 Grievance Disposal
# --------------------------------------------------------------------------
CATEGORY = re.compile(r"^(proposal|claims?|policy|premium|refund|coverage|cover note|product|others?)\b", re.I)
SUPP = re.compile(r"Total No\.? of (policies|claims)|per 10,?000", re.I)
DUR = re.compile(r"^(up ?to \d+ days|\d+\s*-\s*\d+ days|90 days)", re.I)
DUR_TOTAL = re.compile(r"^Total (Number|No\.?) of complaints", re.I)


def nl45(pdf, pages, meta) -> tuple[list, list]:
    values, recs = [], []
    for pi in pages[:1]:
        page = pdf.pages[pi]
        tables = [t.extract() for t in page.find_tables()]
        rows_all = [r for t in tables for r in t]
        hi = next((i for i, r in enumerate(rows_all) if any(re.search(r"Opening", norm(c), re.I) for c in r if c)), None)
        base = {**meta, "form": "NL-45", "page": pi + 1, "unit": "count",
                "line": "total (all lines; NL-45 is not split by line of business)"}
        if hi is None:
            recs.append({**base, "check": "complaints table", "result": "not found"})
            continue
        head = [norm(c) for c in rows_all[hi] if c and norm(c)]
        sub = [norm(c) for c in rows_all[hi + 1] if c and norm(c)] if hi + 1 < len(rows_all) else []
        head = [h for h in head if not re.match(r"^(s\.?\s*no\.?|sl\.?\s*no\.?|particulars)$", h, re.I)]
        if len(head) == 5 and len(sub) == 3:
            cols = [head[0], head[1], *[f"{head[2]}: {s}" for s in sub], head[3], head[4]]
            cols_how = "read from header"
        else:
            cols = ["Opening balance", "Additions", "Resolved: Fully Accepted", "Resolved: Partial Accepted",
                    "Resolved: Rejected", "Pending at end", "Total registered up to quarter in FY"]
            cols_how = f"header not parsed (head={head}, sub={sub}); standard NL-45 column order assumed"
        cats, total, total_label = {}, None, None
        for r in rows_all[hi + 1:]:
            li, lab = label_of(r)
            if not lab:
                continue
            cells = [c for c in r[li + 1:] if c is not None and norm(c) != ""]
            parsed = [(c, *parse_num(c)) for c in cells]
            nums = [(raw, v, f) for raw, v, f in parsed if v is not None][:7]
            if re.match(r"^total", lab, re.I) and cats:
                total, total_label = nums, lab
                break
            m = CATEGORY.search(re.sub(r"^[a-z]\)\s*", "", lab, flags=re.I))
            if m and len(nums) == 7 and lab not in cats:
                cats[lab] = nums
        for lab, nums in cats.items():
            for c, (raw, v, f) in zip(cols, nums, strict=False):
                pt = None
                if total and len(total) == 7:
                    pt = {"metric_as_printed": f"{total_label} / {c}", "value": total[cols.index(c)][1]}
                values.append({**base, "metric_as_printed": f"{lab} / {c}", "category": lab, "column": c,
                               "column_names_how": cols_how, "value": v, "raw": raw, "parse_flag": f,
                               "printed_total": pt})
        if total:
            for c, (raw, v, f) in zip(cols, total, strict=False):
                values.append({**base, "metric_as_printed": f"{total_label} / {c}", "category": total_label,
                               "column": c, "column_names_how": cols_how, "value": v, "raw": raw,
                               "parse_flag": f, "printed_total": None})
        if not total or len(total) != 7:
            recs.append({**base, "check": "printed Total row", "result": "not found"})
        else:
            for j, c in enumerate(cols):
                recs.append({**base, **check(f"column '{c}': sum of categories = printed Total",
                                             {k: v[j][1] for k, v in cats.items()}, total[j][1], total_label,
                                             amount=False)})
            o, a, fa, pa, rj, pe = (total[j][1] for j in range(6))
            resid = o + a - fa - pa - rj - pe
            recs.append({**base, "check": "Total row: opening + additions - resolved = pending",
                         "residual": resid, "result": "pass" if resid == 0 else "fail"})
        # supplementary lines (policies, claims, complaints per 10,000)
        seen = set()
        for r in rows_all:
            li, lab = label_of(r)
            if not lab or not SUPP.search(lab) or len(lab) > 160 or lab in seen:
                continue
            cell = next((c for c in r[li + 1:] if c is not None and parse_num(c)[0] is not None), None)
            if cell is None:
                continue
            seen.add(lab)
            v, f = parse_num(cell)
            values.append({**base, "metric_as_printed": lab, "category": "supplementary", "value": v,
                           "raw": cell, "parse_flag": f, "printed_total": None})
        # duration-wise pending
        dur, dur_total = {}, None
        # the 'Total / Number' column: last cell headed "Number" in the sub-header
        num_hdr = next((r for r in rows_all if sum(1 for c in r if re.fullmatch(r"Numbe\s*r", norm(c))) >= 2), None)
        num_cols = [i for i, c in enumerate(num_hdr or []) if re.fullmatch(r"Numbe\s*r", norm(c))]
        for r in rows_all:
            li, lab = label_of(r)
            if not lab:
                continue
            if num_cols and num_cols[-1] < len(r) and norm(r[num_cols[-1]]):
                pick = r[num_cols[-1]]
            elif num_cols and num_cols[0] < len(r):
                pick = r[num_cols[0]]
            else:
                cells = [c for c in r[li + 1:] if c is not None and norm(c) != ""]
                pick = cells[0] if cells else None
            if DUR.search(lab) and lab not in dur:
                dur[lab] = (pick, *parse_num(pick))
            elif DUR_TOTAL.search(lab) and dur and dur_total is None:
                dur_total = (lab, pick, *parse_num(pick))
        for lab, (raw, v, f) in dur.items():
            values.append({**base, "metric_as_printed": f"Duration wise Pending Status / {lab} / Total Number",
                           "category": "pending by age", "value": v, "raw": raw, "parse_flag": f,
                           "printed_total": ({"metric_as_printed": dur_total[0], "value": dur_total[2]}
                                             if dur_total else None)})
        if dur and dur_total:
            recs.append({**base, **check("pending complaints: sum of age buckets = printed total",
                                         {k: v[1] for k, v in dur.items()}, dur_total[2], dur_total[0],
                                         amount=False)})
    return values, recs


# --------------------------------------------------------------------------
# CIO annual report, Statement H3 (company-wise health complaints)
# --------------------------------------------------------------------------
CIO_TARGETS = {
    "Star Health": r"Star Health", "Care Health": r"Care Health", "Niva Bupa": r"Niva Bupa|Max Bupa",
    "Aditya Birla Health": r"Aditya Birla Health", "ManipalCigna": r"Manipal\s*Cigna",
    "New India Assurance": r"New India Ass", "United India": r"United India",
    "National Insurance": r"National Ins", "Oriental Insurance": r"Oriental Ins",
}


def cio_header(page) -> list[str]:
    lines = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            raw = "".join(s["text"] for s in ln["spans"])
            lines.append((ln["bbox"], raw, tuple(round(x) for x in ln["dir"])))
    anchor = next(((bb, d) for bb, t, d in lines if norm(t) == "Name of Company"), None)
    if anchor is None:
        return []
    x0, anchor_dir = anchor[0][0], anchor[1]
    band = [(bb, t) for bb, t, d in lines if x0 - 6 <= bb[0] <= x0 + 20 and norm(t)
            and norm(t) != "Name of Company" and d == anchor_dir]
    band.sort(key=lambda z: -((z[0][1] + z[0][3]) / 2))
    clusters: list[list] = []
    for bb, t in band:
        yc = (bb[1] + bb[3]) / 2
        if clusters and abs(clusters[-1][0] - yc) <= 6:
            clusters[-1][1].append((bb[0], t))
        else:
            clusters.append([yc, [(bb[0], t)]])
    return [norm("".join(t for _, t in sorted(c[1]))) for c in clusters]


def cio_h3(path: Path, meta) -> tuple[list, list, dict]:
    doc = pymupdf.open(path)
    pages = [i for i, p in enumerate(doc) if re.search(r"STATEMENT\s*H\s*3\b", p.get_text())]
    header: list[str] = []
    rows: list[tuple[str, list, list, int]] = []
    for pi in pages:
        page = doc[pi]
        header = header or cio_header(page)
        lines = [ln.strip() for ln in page.get_text().split("\n")]
        start = next((i for i, ln in enumerate(lines) if ln.upper() == "HEALTH INSURANCE"), None)
        if start is None:
            continue
        name, nums = [], []
        for ln in lines[start + 1:]:
            if ln in ("ac", ""):
                continue
            v, _ = parse_num(ln)
            if v is not None and re.fullmatch(r"-?[\d,]+", ln):
                nums.append((ln, v))
                if len(nums) == 17:
                    rows.append((norm(" ".join(name)), [x[1] for x in nums], [x[0] for x in nums], pi + 1))
                    name, nums = [], []
            else:
                if nums:  # text after a partial number run: not a data row
                    name, nums = [], []
                name.append(ln)
    info = {"pages": [p + 1 for p in pages], "columns_as_printed": header, "rows_read": len(rows)}
    values, recs = [], []
    if len(header) != 17:
        info["warning"] = f"read {len(header)} column headers, expected 17"
        header = header if len(header) == 17 else [f"column {i + 1}" for i in range(17)]
    total = next((r for r in rows if r[0].lower() == "total"), None)
    companies = [r for r in rows if r[0].lower() != "total"]
    base = {**meta, "form": "CIO Statement H3", "unit": "count",
            "line": "health (statement H3 HEALTH INSURANCE)"}
    for ins, rx in CIO_TARGETS.items():
        hit = [r for r in companies if re.search(rx, r[0], re.I)]
        if not hit:
            values.append({**base, "insurer": ins, "metric_as_printed": "row", "value": None,
                           "note": "no row matching this insurer in statement H3"})
            continue
        for name, nums, raws, pg in hit:
            for c, v, raw in zip(header, nums, raws, strict=True):
                pt = None
                if total:
                    pt = {"metric_as_printed": f"Total / {c}", "value": total[1][header.index(c)]}
                values.append({**base, "insurer": ins, "company_as_printed": name, "page": pg,
                               "metric_as_printed": c, "value": v, "raw": raw, "printed_total": pt})
            b2 = {**base, "insurer": ins, "company_as_printed": name, "page": pg}
            recs.append({**b2, **check("O/s at beginning + received = Total", {header[0]: nums[0], header[1]: nums[1]},
                                       nums[2], header[2], amount=False)})
            recs.append({**b2, **check("disposed by way of (5 kinds) = Total Disposed",
                                       {header[i]: nums[i] for i in range(3, 8)}, nums[8], header[8], amount=False)})
            recs.append({**b2, **check("durationwise disposal = Total Disposed",
                                       {header[i]: nums[i] for i in range(9, 12)}, nums[12], header[12], amount=False)})
            recs.append({**b2, **check("durationwise outstanding = Total Outstanding",
                                       {header[i]: nums[i] for i in range(13, 16)}, nums[16], header[16], amount=False)})
            recs.append({**b2, **check("Total - Total Disposed = Total Outstanding",
                                       {header[2]: nums[2], f"minus {header[8]}": -nums[8]}, nums[16], header[16],
                                       amount=False)})
    if total:
        for j, c in enumerate(header):
            recs.append({**base, "insurer": "all companies", **check(
                f"column '{c}': sum over {len(companies)} companies = printed Total row",
                {"sum of company rows": sum(r[1][j] for r in companies)}, total[1][j], f"Total / {c}",
                amount=False)})
    else:
        recs.append({**base, "insurer": "all companies", "check": "printed Total row", "result": "not found"})
    return values, recs, info


# --------------------------------------------------------------------------
# Lok Sabha reply
# --------------------------------------------------------------------------
QUOTE_1146 = ("IRDAI captures data relating to the overall repudiation of health insurance claims of insurers, "
              "and at present does not capture claim repudiation data segregated on specific grounds such as "
              "\"non-medical necessity\", or \"exclusion\". Accordingly, insurer-wise data on repudiations "
              "attributable to these specific reasons is not available.")
QUOTE_3556 = ("The data on insurance claims repudiated is maintained by IRDAI at the aggregate level and is not "
              "maintained State-wise or city-wise.")


def _plain(s: str) -> str:
    s = s.replace("“", '"').replace("”", '"').replace("’", "'")
    return norm(s)


def ls_reply(src: dict, quote: str) -> dict:
    path = RAW / src["local"]
    text = _plain(" ".join(p.get_text() for p in pymupdf.open(path)))
    qno = re.search(r"QUESTION\s+NO\.?\s*:?\s*(\d+)", text, re.I)
    date = re.search(r"(?:TO BE ANSWERED ON|ANSWERED ON)\s+([A-Z ,]*\d{1,2}(?:ST|ND|RD|TH)?,?\s*[A-Z]+,?\s*\d{4}|"
                     r"[A-Z]+,\s*[A-Z]+\s+\d{1,2},\s*\d{4})", text, re.I)
    title = re.search(r"(?:ANSWERED ON[^0-9]*\d{1,2}(?:ST|ND|RD|TH)?,?\s*[A-Z]*,?\s*\d{4}(?:/[^)]*\))?)\s+"
                      r"(.{5,120}?)\s+†?\d+\.\s", text, re.I)
    minister = re.search(r"\(SHRI [A-Z ]+\)", text)
    return {"house": "Lok Sabha", "question": f"Unstarred Question No. {qno.group(1)}" if qno else "not found",
            "date_as_printed": norm(date.group(1)) if date else "not found",
            "subject_as_printed": norm(title.group(1)) if title else "not found",
            "answered_by_as_printed": minister.group(0) if minister else "not found",
            "url": src["url"], "local_path": f"data/raw/disclosures/{src['local']}",
            "quote": quote, "quote_words": len(quote.split()),
            "quote_found_verbatim_in_pdf": _plain(quote) in text}


# --------------------------------------------------------------------------
def ensure_member(src: dict) -> None:
    """Re-create a form PDF from its zip if it is missing (National Insurance)."""
    path = RAW / src["local"]
    if path.exists() or not src["member"]:
        return
    zpath, folder, form = src["member"]
    with zipfile.ZipFile(RAW / zpath) as z:
        name = next(i.filename for i in z.infolist()
                    if i.filename.startswith(folder + "/") and Path(i.filename).name.startswith(form + "-"))
        path.write_bytes(io.BytesIO(z.read(name)).getvalue())


def member_name(src: dict) -> str:
    zpath, folder, form = src["member"]
    with zipfile.ZipFile(RAW / zpath) as z:
        return next(i.filename for i in z.infolist()
                    if i.filename.startswith(folder + "/") and Path(i.filename).name.startswith(form + "-"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--manifest", type=Path, default=MANIFEST)
    args = ap.parse_args()

    values, recs, manifest, coverage = [], [], [], []
    for src in SOURCES:
        ensure_member(src)
        path = RAW / src["local"]
        if not path.exists():
            coverage.append({"insurer": src["insurer"], "period": src["period"], "file": src["local"],
                             "status": "file missing"})
            continue
        meta = {"insurer": src["insurer"], "period": src["period"], "file": f"data/raw/disclosures/{src['local']}"}
        with pdfplumber.open(path) as pdf:
            doc_text = "\n".join(p.extract_text() or "" for p in pdf.pages)
            for form in src["forms"]:
                pages = form_pages(pdf, form)
                title = form_title(doc_text if len(pdf.pages) < 5 else
                                   "\n".join(pdf.pages[i].extract_text() or "" for i in pages), form)
                fn = {"NL-37": nl37, "NL-39": nl39, "NL-45": nl45}[form]
                v, r = fn(pdf, pages, {**meta, "form_title_as_printed": title}) if pages else ([], [])
                values += v
                recs += r
                coverage.append({"insurer": src["insurer"], "period": src["period"], "form": form,
                                 "form_title_as_printed": title, "pages": [p + 1 for p in pages],
                                 "values_extracted": len(v), "checks": len(r),
                                 "checks_failed": sum(1 for x in r if x.get("result") == "fail")})
                manifest.append({"insurer": src["insurer"], "form": form, "form_title_as_printed": title,
                                 "period": src["period"], "url": src["url"],
                                 "local_path": f"data/raw/disclosures/{src['local']}",
                                 "sha256": sha256(path), "bytes": path.stat().st_size,
                                 "retrieved_utc": src["retrieved_utc"], "robots_checked": src["robots"],
                                 "notes": src["notes"] + (f"; zip member '{member_name(src)}'; zip sha256 "
                                                          f"{sha256(RAW / src['member'][0])}" if src["member"] else "")})

    # Cross-form: NL-39 year-to-date health claims paid (count) against NL-37
    # health claims settled (count). Also tells which period an unlabelled
    # NL-37 block covers.
    for ins, per in sorted({(v["insurer"], v["period"]) for v in values if v["form"] == "NL-39"}):
        paid39 = {v["period_basis"]: v["value"] for v in values
                  if (v["insurer"], v["period"], v["form"], v.get("line")) == (ins, per, "NL-39", "Health")
                  and v["metric_as_printed"] == "Total No. of claims paid"}
        settled37 = [v for v in values if (v["insurer"], v["period"], v["form"], v["line"], v["unit"]) ==
                     (ins, per, "NL-37", "Health", "count") and v["metric_key"] in ("settled", "paid")
                     and v["value"]]
        for s in settled37:
            for basis, paid in paid39.items():
                if paid is not None and paid == s["value"]:
                    recs.append({"insurer": ins, "period": per, "form": "NL-37 x NL-39", "line": "Health",
                                 "check": "NL-37 claims settled (count) = NL-39 total no. of claims paid",
                                 "nl37_block_period_basis": s["period_basis"], "nl37_metric": s["metric_as_printed"],
                                 "nl37_value": s["value"], "nl39_period_basis": basis, "nl39_value": paid,
                                 "result": "pass"})
                    break
            else:
                recs.append({"insurer": ins, "period": per, "form": "NL-37 x NL-39", "line": "Health",
                             "check": "NL-37 claims settled (count) = NL-39 total no. of claims paid",
                             "nl37_block_period_basis": s["period_basis"], "nl37_value": s["value"],
                             "nl39_values": paid39, "result": "no match (informational)"})

    cio_info = []
    for src in CIO_SOURCES:
        path = RAW / src["local"]
        meta = {"period": src["period"], "file": f"data/raw/disclosures/{src['local']}",
                "form_title_as_printed": "STATEMENT H3 HEALTH INSURANCE (Complaints Disposal statement)"}
        doc = pymupdf.open(path)
        text_pages = sum(1 for p in doc if len(p.get_text().strip()) > 50)
        if text_pages < len(doc) // 2:
            info = {"file": meta["file"], "pages": len(doc), "pages_with_text": text_pages,
                    "status": "image-only PDF; not extracted (no OCR)"}
            title = "not read (image-only PDF)"
        else:
            v, r, info = cio_h3(path, meta)
            values += v
            recs += r
            info = {"file": meta["file"], **info}
            title = meta["form_title_as_printed"]
        cio_info.append({"period": src["period"], **info})
        manifest.append({"insurer": src["insurer"], "form": "Statement H3", "form_title_as_printed": title,
                         "period": src["period"], "url": src["url"],
                         "local_path": f"data/raw/disclosures/{src['local']}", "sha256": sha256(path),
                         "bytes": path.stat().st_size, "retrieved_utc": src["retrieved_utc"],
                         "robots_checked": src["robots"], "notes": src["notes"]})

    ls = {s["forms"][0]: s for s in LS_SOURCES}
    not_published = {
        "primary": ls_reply(ls["LS USQ 1146"], QUOTE_1146),
        "related": ls_reply(ls["LS USQ 3556"], QUOTE_3556),
        "scope_note": ("The 24 Jul 2026 reply covers insurer-wise claim REJECTION REASONS only. No reply was found "
                       "stating that insurer-level cashless approval times are not published: the Lok Sabha 18 "
                       "session-8 question index (4,500 questions, sansad.in API) has no question on cashless "
                       "authorisation time in health insurance (its 'cashless' subjects are road-accident "
                       "schemes); Rajya Sabha and PIB were not searched systematically."),
    }
    for s in LS_SOURCES:
        path = RAW / s["local"]
        t = _plain(" ".join(p.get_text() for p in pymupdf.open(path)))
        title = re.search(r"(LOK SABHA\s+UNSTARRED QUESTION\s+NO\.?\s*:?\s*\d+)", t, re.I)
        manifest.append({"insurer": s["insurer"], "form": s["forms"][0],
                         "form_title_as_printed": norm(title.group(1)) if title else "not found",
                         "period": s["period"], "url": s["url"], "local_path": f"data/raw/disclosures/{s['local']}",
                         "sha256": sha256(path), "bytes": path.stat().st_size, "retrieved_utc": s["retrieved_utc"],
                         "robots_checked": s["robots"], "notes": s["notes"]})

    forms_found = {}
    for c in coverage:
        if c.get("form") and c.get("form_title_as_printed") not in (None, "not found"):
            forms_found.setdefault(c["form"], set()).add(c["form_title_as_printed"])
    payload = {
        "generated_by": "scripts/extract_disclosures.py",
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "inputs_sha256": {m["local_path"]: m["sha256"] for m in manifest},
        "forms": {
            "claims": {"form": "NL-37", "titles_as_printed": sorted(forms_found.get("NL-37", []))},
            "claims_ageing": {"form": "NL-39", "titles_as_printed": sorted(forms_found.get("NL-39", [])),
                              "note": "ageing of claims PAID (time to pay); outstanding-claim ageing is in NL-37"},
            "grievance": {"form": "NL-45", "titles_as_printed": sorted(forms_found.get("NL-45", []))},
        },
        "coverage": coverage,
        "cio_annual_reports": cio_info,
        "not_found": NOT_FOUND,
        "not_published_source": not_published,
        "reconciliation_summary": {
            "total": len(recs),
            "pass": sum(1 for r in recs if str(r.get("result", "")).startswith("pass")),
            "fail": sum(1 for r in recs if r.get("result") == "fail"),
            "not_checkable": sum(1 for r in recs if r.get("result") in ("not checkable", "not found")),
        },
        "reconciliations": recs,
        "values": values,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    with args.manifest.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["insurer", "form", "form_title_as_printed", "period", "url",
                                           "local_path", "sha256", "bytes", "retrieved_utc", "robots_checked",
                                           "notes"])
        w.writeheader()
        w.writerows(manifest)
    s = payload["reconciliation_summary"]
    print(f"{len(values)} values, {s['total']} checks: {s['pass']} pass, {s['fail']} fail, "
          f"{s['not_checkable']} not checkable -> {args.out.relative_to(ROOT)}")
    for c in coverage:
        if "form" in c:
            print(f"  {c['insurer']:20s} {c['form']} {c['period'][:22]:22s} pages={c['pages']} "
                  f"values={c['values_extracted']} checks={c['checks']} fail={c['checks_failed']}")


if __name__ == "__main__":
    main()
