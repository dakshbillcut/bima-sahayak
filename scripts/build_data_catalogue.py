"""Build the searchable HTML catalogue of every dataset in the project.

The volumes are never written by hand. This reads the live inventory from
``inventory_data.py`` and merges it with a description for each entry, so the
page cannot drift from the disk: a corpus that grows shows its new size, and
one that disappears is rendered as missing rather than as its last known count.

    python scripts/build_data_catalogue.py --out docs/data_catalogue.html

What is written by hand is the part a file listing cannot supply: what each
dataset *is*, where it came from, what produced it, and which experiment
consumes it. Those live in ENTRIES below, keyed to the inventory.
"""
from __future__ import annotations

import argparse
import html
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

_spec = importlib.util.spec_from_file_location(
    "inventory_data", ROOT / "scripts" / "inventory_data.py")
_inv_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_inv_mod)


# --------------------------------------------------------------------------
# The descriptions. Keyed by (section, key) into the inventory.
# "src" is where the bytes came from; "by" is what produced the file;
# "for" is what consumes it. Empty means honestly empty.
# --------------------------------------------------------------------------

ENTRIES: list[dict] = [
    # ---------------------------------------------------- adjudication corpus
    {
        "sec": "raw", "key": "cio_books", "cat": "adjudication",
        "name": "Ombudsman award books",
        "path": "data/raw/cio_books/",
        "what": "Bound volumes of Insurance Ombudsman awards, one PDF per line "
                "of business per book — Fire-Book10.pdf, MediClaim-Book15.pdf, "
                "DeathClaim-Book1.pdf. Each book holds dozens to hundreds of "
                "separate awards run together, which is why they have to be "
                "split before they are of any use.",
        "src": "Council for Insurance Ombudsmen",
        "src_url": "https://www.cioins.co.in/",
        "by": "scripts/probe_ejagriti.py → scripts/dedupe_books.py",
        "for": "awards.jsonl — the 9,832-award corpus",
        "tags": "ombudsman award pdf book mediclaim fire life gic cio",
    },
    {
        "sec": "raw", "key": "cio_awards", "cat": "adjudication",
        "name": "Month-wise award releases",
        "path": "data/raw/cio_awards/",
        "what": "The Ombudsman's monthly publication, filed by month and "
                "category: 'AwardsMonthwise__Apr2021__Health_individual April "
                "2021.pdf'. Larger and more recent than the bound books, and "
                "the reason the raw corpus is 10 GB rather than 1 GB.",
        "src": "Council for Insurance Ombudsmen",
        "src_url": "https://www.cioins.co.in/Ombudsman_Awards",
        "by": "scripts/build_award_db.py reads these directly",
        "for": "awards.jsonl",
        "tags": "ombudsman monthwise award health life mis-selling maturity",
    },
    {
        "sec": "raw", "key": "ejagriti", "cat": "adjudication",
        "name": "Consumer forum judgments",
        "path": "data/raw/ejagriti/",
        "what": "Orders and judgments from the consumer commissions, one PDF "
                "per case, named by commission and case number "
                "(SC_10_A_100_2018.pdf). Covers all 54 commissions including "
                "the NCDRC apex forum, which is reachable only through an "
                "undocumented commissionId of 11000000.",
        "src": "e-Jagriti (National Consumer Disputes Redressal Commission)",
        "src_url": "https://e-jagriti.gov.in/",
        "by": "scripts/harvest_ejagriti.py",
        "for": "ejagriti_cases.jsonl",
        "tags": "ejagriti consumer ncdrc commission judgment order district state",
    },
    {
        "sec": "raw", "key": "cio_reports", "cat": "adjudication",
        "name": "Ombudsman annual reports",
        "path": "data/raw/cio_reports/",
        "what": "Empty. The annual reports were located in the Wayback "
                "manifest and never downloaded — they carry aggregate "
                "statistics rather than individual awards, so they were "
                "deprioritised and then not returned to. Listed here because "
                "a directory that exists and is empty should say so.",
        "src": "Council for Insurance Ombudsmen",
        "src_url": "https://www.cioins.co.in/annualreports.html",
        "by": "—", "for": "nothing yet",
        "tags": "annual report empty not downloaded",
    },

    # ---------------------------------------------------------- policy corpus
    {
        "sec": "raw", "key": "cis", "cat": "policy",
        "name": "Customer Information Sheets",
        "path": "data/raw/cis/",
        "what": "The IRDAI-mandated one-page product summary every health "
                "policy must carry: waiting periods, room-rent basis, "
                "co-payment, sub-limits. A CIS states the product's *rules* "
                "and defers every per-customer value — sum insured above all — "
                "to the policy schedule. Of the 251 downloaded, 77 are "
                "genuinely health, 118 are other lines, and 56 are uncertain.",
        "src": "Insurer websites (United India, Tata AIG, National, New India, "
               "Bajaj Allianz, Aditya Birla, Reliance General)",
        "src_url": None,
        "by": "scripts/fetch_and_classify_cis.py",
        "for": "A2 extraction · cis_extracted/",
        "tags": "cis customer information sheet irdai health waiting room rent copay",
    },
    {
        "sec": "raw", "key": "wordings", "cat": "policy",
        "name": "General-line policy wordings",
        "path": "data/raw/wordings/",
        "what": "Full contract wordings for general insurance — the document "
                "the CIS summarises. These are where the proportionate-"
                "deduction clause, the exempt charge heads and the specified-"
                "disease lists actually live, in prose rather than in a table.",
        "src": "Tata AIG, National Insurance, United India, Reliance General, "
               "Bajaj Allianz, New India",
        "src_url": None,
        "by": "scripts/fetch_wordings.py",
        "for": "wording_findings.jsonl · proportionate_deduction_exemptions.csv",
        "tags": "wording policy contract general proportionate deduction clause",
    },
    {
        "sec": "raw", "key": "health_wordings", "cat": "policy",
        "name": "Health policy documents",
        "path": "data/raw/health_wordings/",
        "what": "Health-line contracts pulled from the four standalone health "
                "insurers plus Oriental and Aditya Birla Health. These came "
                "out of the browser crawl rather than the archive, because "
                "Star Health, Care, ICICI Lombard and Niva Bupa all sit behind "
                "a WAF that refuses a plain HTTP client.",
        "src": "Star Health, Care Health, Niva Bupa, Oriental, "
               "Aditya Birla Health, Manipal Cigna",
        "src_url": None,
        "by": "scripts/fetch_health_policy_docs.py (Playwright)",
        "for": "not yet parsed into PolicySpecs — an open to-do",
        "tags": "health wording star care niva bupa oriental manipal cigna playwright",
    },
    {
        "sec": "raw", "key": "life_wordings", "cat": "policy",
        "name": "Life policy documents",
        "path": "data/raw/life_wordings/",
        "what": "The largest single corpus by document count. Life contracts "
                "across twelve insurers, of which 2,428 were verified as real "
                "policy contracts rather than brochures or forms. 72% cite "
                "Section 45 of the Insurance Act, which is the non-disclosure "
                "provision every life repudiation turns on.",
        "src": "Reliance Nippon, Canara HSBC, Pramerica, ICICI Prudential, "
               "Max Life, Kotak, Bharti AXA, Future Generali, Aviva, Tata AIA, "
               "Aditya Birla Sun Life, Bajaj Allianz Life",
        "src_url": None,
        "by": "scripts/fetch_life_policy_docs.py",
        "for": "life_corpus_verified.csv · a life A3 dataset (not yet built)",
        "tags": "life wording contract section 45 non-disclosure term endowment ulip",
    },
    {
        "sec": "raw", "key": "schedules", "cat": "policy",
        "name": "Specimen policy schedules",
        "path": "data/raw/schedules/",
        "what": "The document that closed the project's worst data gap. A real "
                "policy schedule is per-customer and unpublished, so only 13% "
                "of extracted PolicySpecs were executable — the CIS never "
                "states a sum insured. Insurers do publish *specimen* "
                "contracts, and 351 of them gave the field layout: sum insured "
                "present in 91%, premium 97%, nominee 85%.",
        "src": "Reliance Nippon Life, Future Generali Life, ICICI Prudential, "
               "Aditya Birla Sun Life, Edelweiss, Canara HSBC, Ageas Federal, "
               "Aviva",
        "src_url": None,
        "by": "scripts/fetch_policy_schedules.py",
        "for": "policy_schedule_layout.json → scripts/bind_policy_schedules.py",
        "tags": "schedule specimen sample policy contract sum insured nominee premium",
    },
    {
        "sec": "raw", "key": "gi_council", "cat": "policy",
        "name": "General Insurance Council",
        "path": "data/raw/gi_council/",
        "what": "Empty. The GI Council was probed as a possible central source "
                "of filed wordings and yielded nothing downloadable. Kept as a "
                "directory so the negative result is visible rather than "
                "inferred from an absence.",
        "src": "General Insurance Council",
        "src_url": "https://www.gicouncil.in/",
        "by": "scripts/probe_insurers.py", "for": "nothing",
        "tags": "gi council empty probe negative result",
    },
    {
        "sec": "raw", "key": "reference", "cat": "reference",
        "name": "Government rate-list PDFs",
        "path": "data/raw/reference/",
        "what": "Source PDFs for the tariff tables: four CGHS rate lists "
                "(Delhi NCR 2014 and 2020, Bhopal 2014) and seven PMJAY "
                "health-benefit-package manuals. These are the published "
                "schedules an insurer benchmarks a hospital bill against.",
        "src": "CGHS · Ayushman Bharat PM-JAY / NHA",
        "src_url": "https://cghs.gov.in/",
        "by": "scripts/fetch_rate_tables.py + fetch_rate_tables_wayback.py",
        "for": "data/reference/*.csv",
        "tags": "cghs pmjay rate list tariff hbp package ayushman bharat",
    },
    {
        "sec": "raw", "key": "transfer", "cat": "transfer",
        "name": "Transfer corpora and model snapshots",
        "path": "data/raw/transfer/",
        "what": "External legal-NLP datasets used to pretrain and benchmark the "
                "entailment model — ContractNLI, LEDGAR via LexGLUE, and two "
                "LegalBench ContractNLI configs — alongside cached Hugging Face "
                "snapshots of InLegalBERT, LegalBERT, BERT-base and "
                "ModernBERT-large. CUAD was attempted and never resolved to a "
                "usable id.",
        "src": "Stanford ContractNLI · LexGLUE · LegalBench · Hugging Face",
        "src_url": "https://stanfordnlp.github.io/contract-nli/",
        "by": "scripts/fetch_transfer_corpora.py · fetch_contractnli_cuad.py",
        "for": "A3 entailment ladder",
        "tags": "contractnli ledgar lexglue legalbench cuad inlegalbert modernbert transfer",
    },

    # ------------------------------------------------------------- manifests
    {
        "sec": "manifests", "key": "insurer_docs_wayback.csv", "cat": "manifest",
        "name": "Wayback document index",
        "path": "data/manifests/insurer_docs_wayback.csv",
        "what": "The single largest manifest: every PDF the Internet Archive "
                "holds for the insurer domains swept, with its live URL, "
                "archived URL, timestamp, byte size and extracted UIN. This is "
                "an index of what *could* be fetched, not what was — the "
                "downloaded subsets are the life_ and health_policy_docs "
                "manifests.",
        "src": "Internet Archive CDX API",
        "src_url": "https://web.archive.org/",
        "by": "scripts/harvest_insurer_docs_wayback.py",
        "for": "life_policy_docs.csv · health_policy_docs.csv · policy_schedules.csv",
        "tags": "wayback cdx archive manifest index uin timestamp",
        "note": "Once silently corrupted from 44,162 rows to 28,308 by scanner-"
                "probe URLs whose embedded quotes broke CSV round-tripping. The "
                "filter that catches them is pinned by 19 tests.",
    },
    {
        "sec": "manifests", "key": "insurer_docs_all.csv", "cat": "manifest",
        "name": "Unified insurer document manifest",
        "path": "data/manifests/insurer_docs_all.csv",
        "what": "Every document found by direct crawl, across both the plain "
                "HTTP crawler and the Playwright browser crawler, classified "
                "by type: 419 wordings, 282 brochures, 269 CIS and 2,527 other. "
                "The doc_type column is what the CIS and wordings manifests are "
                "filtered out of.",
        "src": "Insurer websites, crawled directly",
        "src_url": None,
        "by": "scripts/crawl_all_insurers.py + crawl_blocked_insurers.py",
        "for": "cis_manifest.csv · wordings_manifest.csv",
        "tags": "manifest crawl insurer doc_type cis wording brochure uin",
    },
    {
        "sec": "manifests", "key": "insurer_docs_browser.csv", "cat": "manifest",
        "name": "Browser-crawl manifest",
        "path": "data/manifests/insurer_docs_browser.csv",
        "what": "The documents that only a real browser could reach. Star "
                "Health, Care Health, ICICI Lombard and Niva Bupa all sit "
                "behind a WAF that returns 403 to any plain HTTP client; "
                "driving Chromium through Playwright got all six insurers.",
        "src": "Star Health 329 · Care 160 · Oriental 66 · Niva Bupa 28 · "
               "ICICI Lombard 27 · Manipal Cigna 25",
        "src_url": None,
        "by": "src/bima/acquisition/browser_crawler.py",
        "for": "insurer_docs_all.csv",
        "tags": "playwright browser waf 403 star care niva bupa icici lombard",
    },
    {
        "sec": "manifests", "key": "cis_classified.csv", "cat": "manifest",
        "name": "CIS health classification",
        "path": "data/manifests/cis_classified.csv",
        "what": "Every downloaded CIS, opened and scored on health versus "
                "non-health vocabulary, with the counts that drove the verdict "
                "and whether the PDF carried a text layer at all. The 56 "
                "'uncertain' rows are an open lead: even half of them being "
                "health would add ~28 specs to a corpus of 77.",
        "src": "derived from data/raw/cis/",
        "src_url": None,
        "by": "scripts/fetch_and_classify_cis.py",
        "for": "scripts/test_cis_extraction.py (the A2 baseline)",
        "tags": "cis classified health verdict uncertain uin text layer",
    },
    {
        "sec": "manifests", "key": "policy_schedules.csv", "cat": "manifest",
        "name": "Specimen schedule manifest",
        "path": "data/manifests/policy_schedules.csv",
        "what": "358 specimen schedules located across eight life insurers, of "
                "which 351 downloaded. Records both the live URL and the "
                "Wayback URL, because several of these 404 on the live site "
                "and survive only in the archive.",
        "src": "Eight life insurers, live sites and Internet Archive",
        "src_url": None,
        "by": "scripts/fetch_policy_schedules.py",
        "for": "data/reference/policy_schedule_layout.json",
        "tags": "schedule specimen manifest wayback reliance future generali icici",
    },
    {
        "sec": "manifests", "key": "life_policy_docs.csv", "cat": "manifest",
        "name": "Life document download log",
        "path": "data/manifests/life_policy_docs.csv",
        "what": "What was actually fetched for the life line, with byte sizes "
                "and archive timestamps — the audit trail for the 2,525 PDFs "
                "in life_wordings/.",
        "src": "Internet Archive + live insurer sites",
        "src_url": None,
        "by": "scripts/fetch_life_policy_docs.py",
        "for": "life_corpus_verified.csv",
        "tags": "life download log manifest bytes timestamp uin",
    },
    {
        "sec": "manifests", "key": "health_policy_docs.csv", "cat": "manifest",
        "name": "Health document download log",
        "path": "data/manifests/health_policy_docs.csv",
        "what": "The health-line equivalent: 223 rows for the 214 PDFs that "
                "landed in health_wordings/, weighted towards Star Health and "
                "Care Health because those two publish the most.",
        "src": "Six health insurers, mostly via CDN origins",
        "src_url": None,
        "by": "scripts/fetch_health_policy_docs.py",
        "for": "not yet parsed — an open to-do",
        "tags": "health download log manifest star care niva oriental",
    },
    {
        "sec": "manifests", "key": "cio_books_manifest.csv", "cat": "manifest",
        "name": "Award book manifest",
        "path": "data/manifests/cio_books_manifest.csv",
        "what": "Every award book URL found on the Ombudsman site, with HTTP "
                "status and content type. 142 found; 123 survive deduplication, "
                "because the site publishes the same book under several paths.",
        "src": "cioins.co.in",
        "src_url": "https://www.cioins.co.in/",
        "by": "scripts/dedupe_books.py",
        "for": "data/raw/cio_books/",
        "tags": "cio book manifest dedupe status content type",
    },
    {
        "sec": "manifests", "key": "cio_manifest.csv", "cat": "manifest",
        "name": "Ombudsman site archive index",
        "path": "data/manifests/cio_manifest.csv",
        "what": "Every snapshot the Internet Archive holds of the Ombudsman "
                "site, with status codes and MIME types. Used to find award "
                "books that the live site has since dropped.",
        "src": "Internet Archive CDX",
        "src_url": "https://web.archive.org/",
        "by": "src/bima/acquisition/cdx.py",
        "for": "cio_books_manifest.csv",
        "tags": "cio wayback cdx snapshot archive index mimetype",
    },
    {
        "sec": "manifests", "key": "wordings_manifest.csv", "cat": "manifest",
        "name": "Wordings manifest",
        "path": "data/manifests/wordings_manifest.csv",
        "what": "The wording-classified slice of the crawl, 419 rows across "
                "seven general insurers. Tata AIG and National Insurance "
                "between them account for 80%.",
        "src": "Insurer websites",
        "src_url": None,
        "by": "scripts/mine_wordings.py",
        "for": "data/raw/wordings/",
        "tags": "wording manifest tata aig national united india",
    },
    {
        "sec": "manifests", "key": "cis_manifest.csv", "cat": "manifest",
        "name": "CIS manifest",
        "path": "data/manifests/cis_manifest.csv",
        "what": "269 CIS URLs found by crawl. The haul was 97 until a regex "
                "was fixed — '\\bcis\\b' cannot match 'Mediclaim_CIS.pdf', "
                "because an underscore is a word character, so every "
                "underscore-separated CIS was filed as 'other'.",
        "src": "Insurer websites",
        "src_url": None,
        "by": "src/bima/acquisition/insurer_crawler.py",
        "for": "data/raw/cis/",
        "tags": "cis manifest regex word boundary underscore",
    },
    {
        "sec": "manifests", "key": "ejagriti_commissions.json", "cat": "manifest",
        "name": "Consumer commission registry",
        "path": "data/manifests/ejagriti_commissions.json",
        "what": "All 54 consumer commissions with their numeric ids, including "
                "which are circuit benches. The NCDRC's id (11000000) is not "
                "documented anywhere and was found by probing.",
        "src": "e-Jagriti API",
        "src_url": "https://e-jagriti.gov.in/",
        "by": "scripts/discover_ejagriti_schema.py",
        "for": "scripts/harvest_ejagriti.py",
        "tags": "ejagriti commission registry ncdrc circuit bench id",
    },
    {
        "sec": "manifests", "key": "ejagriti_discovery.json", "cat": "manifest",
        "name": "e-Jagriti endpoint discovery",
        "path": "data/manifests/ejagriti_discovery.json",
        "what": "The reverse-engineered API surface — which endpoints exist, "
                "what they accept and what they return. e-Jagriti has no "
                "published API, so this file is the documentation.",
        "src": "e-Jagriti", "src_url": "https://e-jagriti.gov.in/",
        "by": "scripts/probe_ejagriti.py",
        "for": "scripts/harvest_ejagriti.py",
        "tags": "ejagriti api endpoint discovery reverse engineer schema",
    },
    {
        "sec": "manifests", "key": "robots_positions.json", "cat": "manifest",
        "name": "robots.txt positions",
        "path": "data/manifests/robots_positions.json",
        "what": "What each of 53 target sites permits, recorded before "
                "crawling rather than after. IRDAI's robots.txt is a blanket "
                "Disallow: / — so IRDAI was not crawled, directly or through "
                "the archive, and the gap that leaves is a deliberate one.",
        "src": "53 insurer and regulator domains",
        "src_url": None,
        "by": "scripts/check_robots.py",
        "for": "every crawler in the project",
        "tags": "robots txt crawl permission irdai disallow ethics compliance",
    },
    {
        "sec": "manifests", "key": "transfer_corpora.json", "cat": "manifest",
        "name": "Transfer corpus resolution log",
        "path": "data/manifests/transfer_corpora.json",
        "what": "Which external datasets resolved to which Hugging Face ids, "
                "their split sizes, and why each was wanted. Records CUAD as "
                "unresolved rather than omitting it — 'no candidate id "
                "resolved' is a result.",
        "src": "Hugging Face Hub", "src_url": "https://huggingface.co/",
        "by": "scripts/fetch_transfer_corpora.py",
        "for": "A3",
        "tags": "transfer corpora huggingface ledgar contractnli legalbench cuad",
    },
    {
        "sec": "manifests", "key": "cdx_raw.jsonl", "cat": "manifest",
        "name": "Raw CDX responses",
        "path": "data/manifests/cdx_raw.jsonl",
        "what": "Unparsed Internet Archive CDX rows, kept so a parsing change "
                "can be re-applied without re-querying an API that throttles "
                "aggressively.",
        "src": "Internet Archive CDX", "src_url": "https://web.archive.org/",
        "by": "src/bima/acquisition/cdx.py", "for": "cio_manifest.csv",
        "tags": "cdx raw jsonl archive throttle replay",
    },
    {
        "sec": "manifests", "key": "cio_domain_sweep.jsonl", "cat": "manifest",
        "name": "Ombudsman domain sweep",
        "path": "data/manifests/cio_domain_sweep.jsonl",
        "what": "A breadth-first sweep of every path under the Ombudsman "
                "domain, used to find the award books that are not linked from "
                "any index page.",
        "src": "cioins.co.in", "src_url": "https://www.cioins.co.in/",
        "by": "scripts/domain_sweep.py", "for": "cio_books_manifest.csv",
        "tags": "sweep domain crawl cio unlinked discovery",
    },
    {
        "sec": "manifests", "key": "insurer_index_probe.json", "cat": "manifest",
        "name": "Insurer reachability probe",
        "path": "data/manifests/insurer_index_probe.json",
        "what": "Which of 45 insurer sites answer a plain HTTP client and "
                "which return 403. This is the file that established the WAF "
                "problem and justified building a browser crawler.",
        "src": "45 insurer domains", "src_url": None,
        "by": "scripts/probe_insurers.py",
        "for": "the decision to use Playwright",
        "tags": "probe reachability 403 waf blocked insurer index",
    },

    {
        "sec": "manifests", "key": "insurer_docs_manifest.csv", "cat": "manifest",
        "name": "Direct-crawl manifest",
        "path": "data/manifests/insurer_docs_manifest.csv",
        "what": "The plain-HTTP crawl on its own, before the browser results "
                "were merged in. Kept separate from insurer_docs_all.csv so "
                "the contribution of the Playwright crawler can be measured "
                "rather than assumed.",
        "src": "Insurer websites, plain HTTP", "src_url": None,
        "by": "scripts/crawl_all_insurers.py",
        "for": "insurer_docs_all.csv",
        "tags": "manifest crawl http direct insurer merge",
    },
    {
        "sec": "manifests", "key": "cio_books_dedup.csv", "cat": "manifest",
        "name": "Award book deduplication",
        "path": "data/manifests/cio_books_dedup.csv",
        "what": "The 142 award-book URLs reduced to 123 distinct books, with "
                "the duplicate group recorded per row. The Ombudsman site "
                "publishes the same volume under several paths, so a naive "
                "download would have parsed some books twice and inflated the "
                "award count.",
        "src": "derived from cio_books_manifest.csv", "src_url": None,
        "by": "scripts/dedupe_books.py", "for": "data/raw/cio_books/",
        "tags": "dedupe book duplicate hash cio distinct",
    },
    {
        "sec": "manifests", "key": "ejagriti_schema.json", "cat": "manifest",
        "name": "e-Jagriti request schema",
        "path": "data/manifests/ejagriti_schema.json",
        "what": "The exact request body the case-search endpoint accepts, "
                "worked out by trial. Small, and the reason the harvester runs "
                "at all.",
        "src": "e-Jagriti", "src_url": "https://e-jagriti.gov.in/",
        "by": "scripts/discover_ejagriti_schema.py",
        "for": "scripts/harvest_ejagriti.py",
        "tags": "ejagriti schema request body api payload",
    },
    {
        "sec": "manifests", "key": "ejagriti_probe.json", "cat": "manifest",
        "name": "e-Jagriti probe log",
        "path": "data/manifests/ejagriti_probe.json",
        "what": "Eight endpoint probes with what each returned. The record of "
                "how the undocumented API was mapped, kept so the work is not "
                "repeated.",
        "src": "e-Jagriti", "src_url": "https://e-jagriti.gov.in/",
        "by": "scripts/probe_ejagriti.py", "for": "ejagriti_schema.json",
        "tags": "ejagriti probe endpoint log response",
    },
    {
        "sec": "manifests", "key": "irdai_probe.json", "cat": "manifest",
        "name": "IRDAI probe",
        "path": "data/manifests/irdai_probe.json",
        "what": "What IRDAI's site offers and what its robots.txt permits. The "
                "answer to the second is a blanket Disallow: /, so IRDAI was "
                "not crawled at all — not directly and not through the "
                "archive. This file is the record of that decision.",
        "src": "IRDAI", "src_url": "https://irdai.gov.in/",
        "by": "scripts/probe_irdai.py",
        "for": "nothing — the decision was not to crawl",
        "tags": "irdai probe robots disallow regulator ethics declined",
    },
    {
        "sec": "manifests", "key": "ncdrc_probe.json", "cat": "manifest",
        "name": "NCDRC probe",
        "path": "data/manifests/ncdrc_probe.json",
        "what": "How the apex consumer forum is reached. It is not listed in "
                "the commission registry like the state and district ones; it "
                "answers to commissionId 11000000, found by probing.",
        "src": "NCDRC", "src_url": "https://ncdrc.nic.in/",
        "by": "scripts/probe_ncdrc.py", "for": "scripts/harvest_ejagriti.py",
        "tags": "ncdrc apex probe commission id undocumented",
    },
    {
        "sec": "manifests", "key": "rate_tables.json", "cat": "manifest",
        "name": "Rate-table candidates",
        "path": "data/manifests/rate_tables.json",
        "what": "The CGHS and PMJAY URLs tried on the live sites and what came "
                "back — in both cases, nothing. Recorded as attempted-and-"
                "empty rather than deleted, because that is what sent the "
                "search to the archive.",
        "src": "CGHS · PMJAY", "src_url": "https://pmjay.gov.in/",
        "by": "scripts/fetch_rate_tables.py",
        "for": "rate_tables_wayback.json",
        "tags": "rate table candidate cghs pmjay failed live attempt",
    },
    {
        "sec": "manifests", "key": "rate_tables_wayback.json", "cat": "manifest",
        "name": "Rate tables via the archive",
        "path": "data/manifests/rate_tables_wayback.json",
        "what": "Where the tariff PDFs were actually found after the live "
                "sites yielded nothing: the Internet Archive. Eleven PDFs, "
                "which became the eight reference CSVs.",
        "src": "Internet Archive", "src_url": "https://web.archive.org/",
        "by": "scripts/fetch_rate_tables_wayback.py",
        "for": "data/raw/reference/ → data/reference/*.csv",
        "tags": "rate table wayback archive cghs pmjay recovered",
    },
    {
        "sec": "manifests", "key": "contractnli_cuad.json", "cat": "manifest",
        "name": "ContractNLI / CUAD fetch log",
        "path": "data/manifests/contractnli_cuad.json",
        "what": "The direct download of the Stanford ContractNLI zip — 615 "
                "entries, 65 MB, with its train/dev/test document counts "
                "recorded on arrival so a bad unpack is caught immediately. "
                "CUAD is logged in the same file as not resolved.",
        "src": "Stanford NLP",
        "src_url": "https://stanfordnlp.github.io/contract-nli/",
        "by": "scripts/fetch_contractnli_cuad.py",
        "for": "data/processed/contractnli/",
        "tags": "contractnli cuad download zip stanford nda log",
    },
    # ------------------------------------------------------------- processed
    {
        "sec": "processed", "key": "awards.jsonl", "cat": "derived",
        "name": "Parsed ombudsman awards",
        "path": "data/processed/awards.jsonl",
        "what": "The project's centrepiece. Every award split out of the books "
                "and month-wise releases into one record with 27 fields: case "
                "number, centre, insurer (raw and normalised), line, date, "
                "outcome with the sentence that proves it, denial grounds, "
                "rupee amounts tagged by role, and the full text. 67.8% carry "
                "a determined outcome; 225 state both a billed and an awarded "
                "figure, which is the external check on A1.",
        "src": "derived from cio_books/ and cio_awards/",
        "src_url": None,
        "by": "scripts/build_award_db.py · scripts/reclassify_outcomes.py",
        "for": "A3 entailment · B1 retrieval · B2 outcome prediction",
        "tags": "awards jsonl outcome denial ground centre insurer amount corpus",
        "note": "Outcome coverage went 64.9% → 67.8% by adding eight patterns "
                "measured against the 6,377 already-labelled awards first; "
                "three more were rejected for relabelling awards already right.",
    },
    {
        "sec": "processed", "key": "awards.duckdb", "cat": "derived",
        "name": "Award database",
        "path": "data/processed/awards.duckdb",
        "what": "The same 9,832 awards as a DuckDB table, so the corpus can be "
                "queried with SQL rather than streamed as JSON lines. Rebuilt "
                "from the JSONL, never edited directly.",
        "src": "derived from awards.jsonl", "src_url": None,
        "by": "scripts/reclassify_outcomes.py --write",
        "for": "ad-hoc analysis",
        "tags": "duckdb sql database awards query",
    },
    {
        "sec": "processed", "key": "a3_train.jsonl", "cat": "derived",
        "name": "Entailment set — train",
        "path": "data/processed/a3_entailment/train.jsonl",
        "what": "Clause-denial entailment. Each row pairs an award extract "
                "(premise) with a statement that the insurer validly denied on "
                "a named ground (hypothesis), labelled ENTAILED, CONTRADICTED "
                "or NOT_MENTIONED. Split by source document, so a model never "
                "sees an award's siblings.",
        "src": "derived from awards.jsonl", "src_url": None,
        "by": "src/bima/eval/entailment.py",
        "for": "A3 — five fine-tuned encoders and two prompted arms",
        "tags": "a3 entailment train premise hypothesis label nli",
    },
    {
        "sec": "processed", "key": "a3_dev.jsonl", "cat": "derived",
        "name": "Entailment set — dev",
        "path": "data/processed/a3_entailment/dev.jsonl",
        "what": "The development split. Note the class skew against train: "
                "15 ENTAILED against 93 CONTRADICTED, because the split is by "
                "document and documents differ in what they plead.",
        "src": "derived from awards.jsonl", "src_url": None,
        "by": "src/bima/eval/entailment.py", "for": "A3",
        "tags": "a3 entailment dev validation split",
    },
    {
        "sec": "processed", "key": "a3_test.jsonl", "cat": "derived",
        "name": "Entailment set — test",
        "path": "data/processed/a3_entailment/test.jsonl",
        "what": "The held-out split every A3 arm is scored on, fine-tuned and "
                "prompted alike. ENTAILED is the hardest class for every model "
                "— it is the one that requires deciding the insurer was right.",
        "src": "derived from awards.jsonl", "src_url": None,
        "by": "src/bima/eval/entailment.py",
        "for": "A3 · runs/a3/ · runs/a3_llm/",
        "tags": "a3 entailment test heldout evaluation",
    },
    {
        "sec": "processed", "key": "ejagriti_cases.jsonl", "cat": "derived",
        "name": "Consumer case records",
        "path": "data/processed/ejagriti_cases.jsonl",
        "what": "Structured case metadata from e-Jagriti: parties, advocates, "
                "filing and disposal dates, stage, and the path to the order "
                "PDF. Searched per insurer across all 54 commissions.",
        "src": "derived from e-Jagriti API + ejagriti/ PDFs",
        "src_url": None,
        "by": "scripts/harvest_ejagriti.py · scripts/analyse_ejagriti.py",
        "for": "a second adjudication line, not yet folded into the experiments",
        "tags": "ejagriti case metadata party advocate disposal stage order",
    },
    {
        "sec": "processed", "key": "wording_findings.jsonl", "cat": "derived",
        "name": "Wording clause findings",
        "path": "data/processed/wording_findings.jsonl",
        "what": "What was mined out of 402 general wordings: whether each "
                "carries a proportionate-deduction clause, the verbatim quote "
                "and page, which charge heads it exempts, which IRDAI standard "
                "exclusion codes it cites, and its specified-disease list.",
        "src": "derived from data/raw/wordings/", "src_url": None,
        "by": "src/bima/parsing/wording_parser.py",
        "for": "proportionate_deduction_exemptions.csv · the claims engine",
        "tags": "wording clause proportionate exempt head exclusion specified disease",
    },
    {
        "sec": "processed", "key": "life_corpus_verified.csv", "cat": "derived",
        "name": "Life corpus verification",
        "path": "data/processed/life_corpus_verified.csv",
        "what": "Each life PDF opened and checked: page count, characters per "
                "page, whether it has a text layer, which contract terms it "
                "contains, whether it is a real contract rather than a "
                "brochure, and whether it cites Section 45. 2,428 of 2,525 "
                "passed.",
        "src": "derived from data/raw/life_wordings/", "src_url": None,
        "by": "scripts/verify_life_corpus.py",
        "for": "the life A3 dataset (not yet built)",
        "tags": "life verified contract section 45 text layer brochure",
    },
    {
        "sec": "processed", "key": "cis_extracted", "cat": "derived",
        "name": "Extracted PolicySpecs",
        "path": "data/processed/cis_extracted/",
        "what": "One PolicySpec JSON per health CIS, produced by the "
                "regex/layout baseline. Every populated field carries an "
                "Evidence span — the document, page, clause id and verbatim "
                "quote it came from — so nothing in a spec is unattributable. "
                "Deliberately not under data/gold/: these are unverified "
                "machine output.",
        "src": "derived from data/raw/cis/", "src_url": None,
        "by": "scripts/test_cis_extraction.py",
        "for": "A2 baseline · bind_policy_schedules.py",
        "tags": "policyspec cis extracted evidence provenance schema pydantic",
    },
    {
        "sec": "processed", "key": "policy_specs_bound", "cat": "derived",
        "name": "Bound PolicySpecs",
        "path": "data/processed/policy_specs_bound/",
        "what": "The same 76 specs with the per-customer fields bound from the "
                "specimen-schedule layout, taking executability from 13% to "
                "100%. An assumed value is never disguised as an extracted "
                "one: it carries extractor='assumed:policy-schedule-not-"
                "available' and confidence 0.0, and its Evidence says in words "
                "that no document stated it.",
        "src": "derived from cis_extracted/ + policy_schedule_layout.json",
        "src_url": None,
        "by": "scripts/bind_policy_schedules.py",
        "for": "A1 deduction · B4 verification ladder",
        "tags": "policyspec bound executable sum insured assumed confidence",
        "note": "76 specs once wrote into 71 files because truncated filename "
                "stems collided. The digest that fixes it is pinned by 5 tests.",
    },
    {
        "sec": "processed", "key": "contractnli", "cat": "transfer",
        "name": "ContractNLI (prepared)",
        "path": "data/processed/contractnli/",
        "what": "The Stanford ContractNLI corpus prepared into the project's "
                "own example format — 10,319 examples, an exact match to the "
                "count in the paper, which is the check that the preparation "
                "did not drop anything.",
        "src": "Stanford NLP",
        "src_url": "https://stanfordnlp.github.io/contract-nli/",
        "by": "src/bima/eval/contractnli.py",
        "for": "A3 transfer stage",
        "tags": "contractnli stanford nda transfer pretrain 10319",
    },

    # ------------------------------------------------------------- reference
    {
        "sec": "reference", "key": "irdai_standard_exclusions.csv",
        "cat": "reference", "name": "IRDAI standard exclusions",
        "path": "data/reference/irdai_standard_exclusions.csv",
        "what": "All 18 standard exclusions (Excl01–Excl18) with code, title, "
                "summary, kind and default waiting period in months. Every row "
                "is marked verified against the circular. These are the "
                "exclusions every Indian health policy must carry in identical "
                "words.",
        "src": "IRDAI (Standardisation of Exclusions) Guidelines 2019",
        "src_url": None,
        "by": "transcribed and verified by hand",
        "for": "the claims engine · wording_findings.jsonl",
        "tags": "irdai exclusion excl01 excl18 standard waiting period regulation",
    },
    {
        "sec": "reference", "key": "irdai_non_payable_items.csv",
        "cat": "reference", "name": "IRDAI non-payable items",
        "path": "data/reference/irdai_non_payable_items.csv",
        "what": "All 145 items an insurer may disallow outright — gloves, "
                "admission kits, attendant charges — with their list id and "
                "the aliases hospitals actually print on bills. The aliases "
                "matter more than the canonical names: a bill says 'DISPOSABLE "
                "GLOVES', not the regulator's phrasing.",
        "src": "IRDAI list of non-medical items", "src_url": None,
        "by": "transcribed and verified by hand",
        "for": "the claims engine's first deduction step · B4's gate",
        "tags": "irdai non payable non-medical consumable alias bill item 145",
    },
    {
        "sec": "reference", "key": "cghs__New_CGHS_rate_list_2020.csv",
        "cat": "reference", "name": "CGHS rate list 2020",
        "path": "data/reference/cghs__New_CGHS_rate_list_2020.csv",
        "what": "1,791 procedures with NABH and non-NABH rates, parsed out of "
                "the government PDF with the source page recorded per row. The "
                "benchmark an insurer uses to test whether a hospital charge is "
                "reasonable.",
        "src": "Central Government Health Scheme",
        "src_url": "https://cghs.gov.in/",
        "by": "scripts/fetch_rate_tables.py",
        "for": "reasonableness checks · synthetic bill generation",
        "tags": "cghs rate 2020 procedure nabh tariff benchmark",
    },
    {
        "sec": "reference", "key": "cghs__Rate_List_Delhi_NCR.csv",
        "cat": "reference", "name": "CGHS Delhi NCR rate list",
        "path": "data/reference/cghs__Rate_List_Delhi_NCR.csv",
        "what": "1,776 procedures for the Delhi NCR zone. CGHS rates are "
                "zonal, which is why several lists are kept rather than one.",
        "src": "Central Government Health Scheme",
        "src_url": "https://cghs.gov.in/",
        "by": "scripts/fetch_rate_tables.py", "for": "reasonableness checks",
        "tags": "cghs delhi ncr rate zone procedure",
    },
    {
        "sec": "reference", "key": "cghs__Rate_list_Delhi_NCR_2014.csv",
        "cat": "reference", "name": "CGHS Delhi NCR 2014",
        "path": "data/reference/cghs__Rate_list_Delhi_NCR_2014.csv",
        "what": "The 2014 Delhi NCR list. Kept because awards from 2014–2019 "
                "were decided against the rates of their day, not today's.",
        "src": "Central Government Health Scheme",
        "src_url": "https://cghs.gov.in/",
        "by": "scripts/fetch_rate_tables_wayback.py",
        "for": "period-correct reasonableness checks",
        "tags": "cghs delhi 2014 historical rate period",
    },
    {
        "sec": "reference", "key": "cghs__Bhopal_CGHS_Rate_List_2014.csv",
        "cat": "reference", "name": "CGHS Bhopal 2014",
        "path": "data/reference/cghs__Bhopal_CGHS_Rate_List_2014.csv",
        "what": "1,776 procedures for the Bhopal zone, 2014. The second zone, "
                "kept to show how far rates move between cities.",
        "src": "Central Government Health Scheme",
        "src_url": "https://cghs.gov.in/",
        "by": "scripts/fetch_rate_tables_wayback.py",
        "for": "zone comparison",
        "tags": "cghs bhopal 2014 zone rate",
    },
    {
        "sec": "reference", "key": "pmjay__HBP-2.0-Package-master.csv",
        "cat": "reference", "name": "PMJAY health benefit packages 2.0",
        "path": "data/reference/pmjay__HBP-2.0-Package-master.csv",
        "what": "1,594 packages with code, specialty, procedure and rate. "
                "PMJAY is the public scheme; its package rates are the floor "
                "against which private hospital charges look large.",
        "src": "Ayushman Bharat PM-JAY / National Health Authority",
        "src_url": "https://pmjay.gov.in/",
        "by": "scripts/fetch_rate_tables.py",
        "for": "reasonableness checks",
        "tags": "pmjay hbp package ayushman bharat specialty code rate",
    },
    {
        "sec": "reference", "key": "pmjay__National-Master-for-Website_0.csv",
        "cat": "reference", "name": "PMJAY national master",
        "path": "data/reference/pmjay__National-Master-for-Website_0.csv",
        "what": "960 packages from the national master list — an earlier and "
                "shorter schedule than HBP 2.0, kept for the same period-"
                "correctness reason as the older CGHS lists.",
        "src": "Ayushman Bharat PM-JAY", "src_url": "https://pmjay.gov.in/",
        "by": "scripts/fetch_rate_tables.py", "for": "reasonableness checks",
        "tags": "pmjay national master package historical",
    },
    {
        "sec": "reference", "key": "proportionate_deduction_exemptions.csv",
        "cat": "reference", "name": "Proportionate-deduction exemptions",
        "path": "data/reference/proportionate_deduction_exemptions.csv",
        "what": "Which charge heads each wording exempts from proportionate "
                "deduction, with the verbatim clause and its page. Nine "
                "wordings state it explicitly. This single table decides "
                "whether pharmacy and implants get scaled down when a patient "
                "takes a room above their entitlement — often the largest "
                "deduction on a bill.",
        "src": "derived from data/raw/wordings/", "src_url": None,
        "by": "src/bima/parsing/wording_parser.py",
        "for": "the claims engine's proportionate step",
        "tags": "proportionate deduction exempt head pharmacy implant consumable room rent",
    },
    {
        "sec": "reference", "key": "policy_schedule_layout.json",
        "cat": "reference", "name": "Policy schedule layout",
        "path": "data/reference/policy_schedule_layout.json",
        "what": "The measured field frequency across 116 readable specimen "
                "schedules — sum insured 91%, premium 97%, nominee 85%, room "
                "rent 1%. The 1% is not an error: life schedules carry no "
                "room-rent sub-limit, which is why health values still have to "
                "come from the CIS.",
        "src": "derived from data/raw/schedules/", "src_url": None,
        "by": "scripts/bind_policy_schedules.py --sweep",
        "for": "binding per-customer fields onto PolicySpecs",
        "tags": "schedule layout field frequency sum insured nominee premium specimen",
    },

    # ------------------------------------------------------------------ runs
    {
        "sec": "runs", "key": "a1", "cat": "results",
        "name": "A1 — deduction computation",
        "path": "runs/a1/results.json",
        "what": "Nine arms on the same synthetic claims: the deterministic "
                "engine plus four prompting strategies against three "
                "providers. Holds per-arm exact rate, MAE, catastrophic rate, "
                "cost, latency and the per-claim answer spread that shows "
                "temperature 0 is not determinism.",
        "src": "OpenRouter → Anthropic, OpenAI, Google", "src_url": None,
        "by": "scripts/run_a1.py --providers",
        "for": "the headline experiment",
        "tags": "a1 deduction pal cot structured direct variance temperature results",
    },
    {
        "sec": "runs", "key": "a2", "cat": "results",
        "name": "A2 — CIS extraction",
        "path": "runs/a2/cis_llm_extraction.jsonl",
        "what": "Per-document LLM extraction output for the 77 health CIS, "
                "against which the regex baseline's 18.0% field fill is "
                "compared to the LLM's 53.6%.",
        "src": "OpenRouter → Gemini Flash Lite", "src_url": None,
        "by": "scripts/run_a2_llm.py", "for": "A2",
        "tags": "a2 cis extraction llm fill rate schema valid",
    },
    {
        "sec": "runs", "key": "a3", "cat": "results",
        "name": "A3 — entailment, fine-tuned",
        "path": "runs/a3/",
        "what": "Per-seed results for five encoders across three seeds, plus "
                "the model checkpoints themselves — which is why this is the "
                "largest directory outside data/. Each JSON holds macro-F1, "
                "per-class F1, parameter count and inference latency.",
        "src": "local GPU training", "src_url": None,
        "by": "src/bima/models/train_entailment.py · scripts/summarise_a3.py",
        "for": "A3 ladder",
        "tags": "a3 entailment encoder inlegalbert modernbert seed checkpoint f1",
        "note": "1.2 GB of that is runs/a3/checkpoints/ — model weights, not "
                "results. The results are the 34 JSON files.",
    },
    {
        "sec": "runs", "key": "a3_llm", "cat": "results",
        "name": "A3 — entailment, prompted",
        "path": "runs/a3_llm/results.json",
        "what": "Zero-shot and three-shot arms against Anthropic and Google on "
                "the identical 353-example test split, with per-example "
                "predictions kept. Fine-tuning wins by 0.156 macro-F1 and the "
                "weakest encoder beats the best prompted arm.",
        "src": "OpenRouter → Anthropic, Google", "src_url": None,
        "by": "scripts/run_a3_llm.py", "for": "A3's cost column",
        "tags": "a3 llm prompted zero shot few shot cost latency macro f1",
    },
    {
        "sec": "runs", "key": "b1", "cat": "results",
        "name": "B1 — precedent retrieval",
        "path": "runs/b1/results.json",
        "what": "Four arms — random, BM25, BGE-M3 dense and a reciprocal-rank "
                "fusion hybrid — with per-query nDCG kept so the distribution "
                "can be inspected rather than only its mean. The hybrid is "
                "worse than dense alone.",
        "src": "local, no API cost", "src_url": None,
        "by": "python -m bima.models.retrieval", "for": "B1",
        "tags": "b1 retrieval bm25 bge-m3 dense hybrid rrf ndcg recall mrr",
    },
    {
        "sec": "runs", "key": "b2", "cat": "results",
        "name": "B2 — outcome prediction",
        "path": "runs/b2/results.json",
        "what": "Four arms over five document-grouped folds, each reported raw "
                "and after isotonic recalibration, with the full reliability "
                "table per arm. The finding is the calibration, not the "
                "accuracy: the best arm's 0.8–0.9 confidence bin is 50% "
                "accurate.",
        "src": "local, no API cost", "src_url": None,
        "by": "src/bima/models/outcome_prediction.py", "for": "B2",
        "tags": "b2 outcome prediction calibration ece brier isotonic reliability fold",
    },
    {
        "sec": "runs", "key": "b4", "cat": "results",
        "name": "B4 — verification ladder",
        "path": "runs/b4/results.json",
        "what": "Five verification rungs against two generators, with every "
                "individual check kept: the draft, the final answer, whether "
                "the checker flagged it, the checker's own independent answer "
                "and the reasons it gave. That per-check detail is what makes "
                "the generator/checker correlation measurable at all.",
        "src": "OpenRouter → Anthropic, Google", "src_url": None,
        "by": "scripts/run_b4.py", "for": "B4",
        "tags": "b4 verification ladder gate judge self consistency chain "
                "correlation miss rate",
    },
]

CATEGORIES = {
    "adjudication": ("Adjudication", "What claims actually got decided"),
    "policy": ("Policy", "The contracts they were decided against"),
    "manifest": ("Manifests", "What was found, and where it came from"),
    "derived": ("Derived", "Parsed, structured, and ready to train on"),
    "reference": ("Reference", "The tariffs and regulations that bound a claim"),
    "transfer": ("Transfer", "External corpora and cached model weights"),
    "results": ("Results", "What each experiment actually produced"),
}


def build_records(inv: dict) -> list[dict]:
    """Merge the hand-written descriptions with the counted inventory."""
    out = []
    for e in ENTRIES:
        stat = inv.get(e["sec"], {}).get(e["key"], {})
        rec = dict(e)
        rec["exists"] = bool(stat.get("exists"))
        rec["files"] = stat.get("files")
        rec["rows"] = stat.get("rows")
        rec["size"] = stat.get("human")
        rec["bytes"] = stat.get("bytes", 0)
        rec["columns"] = stat.get("columns", [])
        rec["breakdown"] = stat.get("breakdown", {})
        if e["key"] == "awards.jsonl":
            # The same file grouped a second way. Two views of one dataset is
            # one catalogue entry, not two.
            rec["breakdown2"] = inv.get("processed", {}).get(
                "awards_line", {}).get("breakdown", {})
        rec["by_ext"] = stat.get("by_ext", {})
        out.append(rec)
    return out


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path,
                    default=ROOT / "docs" / "data_catalogue.html")
    ap.add_argument("--inventory", type=Path, default=None,
                    help="reuse a saved inventory instead of re-walking disk")
    args = ap.parse_args()

    if args.inventory and args.inventory.exists():
        inv = json.loads(args.inventory.read_text(encoding="utf-8"))
    else:
        tmp = ROOT / "runs" / "_inventory.json"
        subprocess.run([sys.executable, str(ROOT / "scripts" / "inventory_data.py"),
                        "--json", str(tmp)], check=True, capture_output=True)
        inv = json.loads(tmp.read_text(encoding="utf-8"))

    records = build_records(inv)
    totals = inv.get("totals", {})

    page = TEMPLATE.replace("__DATA__", json.dumps(records))
    page = page.replace("__CATS__", json.dumps(CATEGORIES))
    page = page.replace("__RAWFILES__", f"{totals.get('raw_files', 0):,}")
    page = page.replace("__PDFS__", f"{totals.get('pdfs', 0):,}")
    page = page.replace("__ALLSIZE__", esc(totals.get("all_data_human", "?")))
    page = page.replace("__NAWARDS__",
                        f"{inv['processed']['awards.jsonl'].get('rows', 0):,}")
    page = page.replace("__NSETS__", str(len(records)))
    page = page.replace("__NEMPTY__", str(sum(1 for r in records
                                              if not r.get("files")
                                              and not r.get("rows")
                                              and not r.get("bytes"))))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, encoding="utf-8")
    print(f"{len(records)} datasets catalogued -> {args.out}")
    print(f"  {len(page):,} bytes")


TEMPLATE = r"""<title>Bima Sahayak Data Register</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bitter:wght@500;600;700&family=Public+Sans:ital,wght@0,400;0,500;0,600;1,400&family=IBM+Plex+Mono:wght@400;500;600&display=swap">

<style>
:root{
  --paper:#F2F5F4; --surface:#FFFFFF; --sunk:#E7ECEA; --raised:#FAFCFB;
  --ink:#121816; --ink-2:#414947; --ink-3:#757E7B;
  --rule:#D6DEDB; --rule-2:#E7EDEB;
  --accent:#15616D; --accent-soft:#DCEBED; --accent-line:#8FBCC2;
  --flag:#9E3B26; --flag-soft:#F6E6E1;
  --c-adjudication:#15616D; --c-policy:#4B4E8C; --c-manifest:#7A6320;
  --c-derived:#1F6B4E; --c-reference:#8A4A2A; --c-transfer:#5D5A66;
  --c-results:#A03D6B;
  --shadow:0 1px 2px rgba(18,24,22,.06);
  --display:"Bitter",Georgia,"Times New Roman",serif;
  --body:"Public Sans",-apple-system,"Segoe UI",Roboto,sans-serif;
  --mono:"IBM Plex Mono",ui-monospace,"Cascadia Mono",Consolas,monospace;
}
@media (prefers-color-scheme:dark){
  :root:not([data-theme="light"]){
    --paper:#0D1211; --surface:#151B1A; --sunk:#101615; --raised:#1A2120;
    --ink:#E3EAE8; --ink-2:#A2AFAB; --ink-3:#6D7A76;
    --rule:#26302E; --rule-2:#1B2322;
    --accent:#6FBAC4; --accent-soft:#122A2D; --accent-line:#2E5A60;
    --flag:#E08B78; --flag-soft:#2B1712;
    --c-adjudication:#6FBAC4; --c-policy:#9A9CD8; --c-manifest:#D4B865;
    --c-derived:#6DBF9A; --c-reference:#D8926A; --c-transfer:#A9A5B5;
    --c-results:#E08AB4;
    --shadow:0 1px 2px rgba(0,0,0,.4);
  }
}
:root[data-theme="dark"]{
  --paper:#0D1211; --surface:#151B1A; --sunk:#101615; --raised:#1A2120;
  --ink:#E3EAE8; --ink-2:#A2AFAB; --ink-3:#6D7A76;
  --rule:#26302E; --rule-2:#1B2322;
  --accent:#6FBAC4; --accent-soft:#122A2D; --accent-line:#2E5A60;
  --flag:#E08B78; --flag-soft:#2B1712;
  --c-adjudication:#6FBAC4; --c-policy:#9A9CD8; --c-manifest:#D4B865;
  --c-derived:#6DBF9A; --c-reference:#D8926A; --c-transfer:#A9A5B5;
  --c-results:#E08AB4;
  --shadow:0 1px 2px rgba(0,0,0,.4);
}

*{box-sizing:border-box}
body{
  margin:0; background:var(--paper); color:var(--ink);
  font-family:var(--body); font-size:15px; line-height:1.6;
  -webkit-font-smoothing:antialiased;
}
.wrap{max-width:1100px; margin:0 auto; padding:0 20px 80px}

/* ---------- masthead ---------- */
.mast{padding-block:44px 22px}
.kicker{
  font-family:var(--mono); font-size:11px; font-weight:500; letter-spacing:.14em;
  text-transform:uppercase; color:var(--accent);
}
h1{
  font-family:var(--display); font-weight:700; font-size:clamp(32px,5.4vw,48px);
  line-height:1.06; letter-spacing:-.018em; margin:10px 0 0; text-wrap:balance;
}
.dek{color:var(--ink-2); max-width:62ch; margin:12px 0 0; font-size:16px}
.tallies{
  display:flex; flex-wrap:wrap; gap:8px 26px; margin-top:20px;
  font-family:var(--mono); font-size:12.5px; color:var(--ink-3);
}
.tallies b{
  color:var(--ink); font-weight:600; font-variant-numeric:tabular-nums;
}

/* ---------- controls ---------- */
.controls{
  position:sticky; top:env(safe-area-inset-top,0px); z-index:20;
  background:var(--paper); border-bottom:1px solid var(--rule);
  padding-block:12px; margin-bottom:6px;
}
.searchrow{display:flex; gap:10px; align-items:center; flex-wrap:wrap}
.searchbox{position:relative; flex:1 1 280px; min-width:0}
#q{
  width:100%; font-family:var(--body); font-size:15px; color:var(--ink);
  background:var(--surface); border:1px solid var(--rule); border-radius:3px;
  padding:9px 34px 9px 12px; box-shadow:var(--shadow);
}
#q::placeholder{color:var(--ink-3)}
#q:focus{outline:2px solid var(--accent); outline-offset:1px; border-color:var(--accent)}
.slash{
  position:absolute; right:9px; top:50%; transform:translateY(-50%);
  font-family:var(--mono); font-size:11px; color:var(--ink-3);
  border:1px solid var(--rule); border-radius:2px; padding:0 4px;
  pointer-events:none;
}
#count{
  font-family:var(--mono); font-size:12.5px; color:var(--ink-3);
  white-space:nowrap; font-variant-numeric:tabular-nums;
}
.chips{display:flex; flex-wrap:wrap; gap:6px; margin-top:10px}
.chip{
  font-family:var(--mono); font-size:11px; font-weight:500; letter-spacing:.05em;
  text-transform:uppercase; padding:4px 9px; border-radius:2px; cursor:pointer;
  background:var(--surface); color:var(--ink-2); border:1px solid var(--rule);
}
.chip:hover{border-color:var(--accent-line); color:var(--ink)}
.chip[aria-pressed="true"]{
  background:var(--accent); color:var(--paper); border-color:var(--accent);
}
.chip:focus-visible{outline:2px solid var(--accent); outline-offset:2px}

/* ---------- group headings ---------- */
.group{margin-top:34px}
.group h2{
  font-family:var(--display); font-weight:600; font-size:20px; margin:0;
  letter-spacing:-.01em;
}
.group .sub{
  color:var(--ink-3); font-size:13.5px; margin:2px 0 0;
  display:flex; gap:10px; align-items:baseline; flex-wrap:wrap;
}
.group .sub .n{font-family:var(--mono); font-size:12px}

/* ---------- dataset rows ---------- */
.rows{display:flex; flex-direction:column; gap:1px; margin-top:12px;
      background:var(--rule-2); border:1px solid var(--rule); border-radius:3px;
      overflow:hidden}
.ds{background:var(--surface); border-left:3px solid var(--stripe,var(--rule))}
.ds[data-empty="1"]{border-left-color:var(--flag)}
.ds > summary{
  list-style:none; cursor:pointer; padding:13px 16px;
  display:grid; grid-template-columns:1fr auto; gap:4px 18px; align-items:start;
}
.ds > summary::-webkit-details-marker{display:none}
.ds > summary:hover{background:var(--raised)}
.ds > summary:focus-visible{outline:2px solid var(--accent); outline-offset:-2px}
.nm{font-weight:600; font-size:15px; letter-spacing:-.005em}
.nm .marker{
  font-family:var(--mono); font-size:10px; font-weight:600; letter-spacing:.08em;
  text-transform:uppercase; color:var(--flag); background:var(--flag-soft);
  padding:1px 5px; border-radius:2px; margin-left:7px; vertical-align:1px;
}
.pth{
  font-family:var(--mono); font-size:11.5px; color:var(--ink-3);
  word-break:break-all; margin-top:1px;
}
.vol{
  font-family:var(--mono); font-size:12.5px; color:var(--ink-2);
  font-variant-numeric:tabular-nums; text-align:right; white-space:nowrap;
}
.vol .sz{display:block; color:var(--ink-3); font-size:11px}
.body{padding:2px 16px 18px; border-top:1px solid var(--rule-2)}
.body p{margin:12px 0 0; max-width:74ch; color:var(--ink-2); font-size:14px}
.meta{
  display:grid; grid-template-columns:76px 1fr; gap:4px 12px; margin-top:14px;
  font-size:13px;
}
.meta dt{
  font-family:var(--mono); font-size:10.5px; font-weight:600; letter-spacing:.09em;
  text-transform:uppercase; color:var(--ink-3); padding-top:3px;
}
.meta dd{margin:0; color:var(--ink-2)}
.meta dd code, .cols code{
  font-family:var(--mono); font-size:11.5px; background:var(--sunk);
  border:1px solid var(--rule-2); border-radius:2px; padding:1px 5px;
}
.cols{margin-top:12px; display:flex; flex-wrap:wrap; gap:4px}
.note{
  margin-top:14px; background:var(--sunk); border-left:2px solid var(--accent-line);
  padding:10px 13px; font-size:13px; color:var(--ink-2);
}
.note b{
  font-family:var(--mono); font-size:10px; letter-spacing:.09em;
  text-transform:uppercase; color:var(--ink-3); display:block; margin-bottom:3px;
}
.bd{margin-top:12px; display:flex; flex-wrap:wrap; gap:1px;
    background:var(--rule-2); border:1px solid var(--rule-2); border-radius:2px}
.bd span{
  background:var(--surface); font-family:var(--mono); font-size:11.5px;
  padding:4px 9px; color:var(--ink-2); font-variant-numeric:tabular-nums;
}
.bd span b{color:var(--ink); font-weight:600}
a{color:var(--accent)}
.empty{
  margin-top:28px; padding:28px 20px; text-align:center; color:var(--ink-3);
  background:var(--surface); border:1px dashed var(--rule); border-radius:3px;
}
.foot{
  margin-top:44px; padding-top:18px; border-top:1px solid var(--rule);
  font-family:var(--mono); font-size:11.5px; color:var(--ink-3); line-height:1.7;
}
@media(max-width:640px){
  .ds > summary{grid-template-columns:1fr}
  .vol{text-align:left}
  .meta{grid-template-columns:1fr; gap:1px 0}
  .meta dd{margin-bottom:8px}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style>

<div class="wrap">

<header class="mast">
  <div class="kicker">Bima Sahayak &middot; every dataset on disk</div>
  <h1>Data Register</h1>
  <p class="dek">Every corpus, manifest, derived table and results file this project
  holds &mdash; what each one is, where it came from, what produced it, and which
  experiment consumes it. Counted from disk, not remembered.</p>
  <div class="tallies">
    <span><b>__NSETS__</b> datasets</span>
    <span><b>__RAWFILES__</b> raw files</span>
    <span><b>__PDFS__</b> PDFs</span>
    <span><b>__NAWARDS__</b> awards parsed</span>
    <span><b>__ALLSIZE__</b> under data/</span>
  </div>
</header>

<div class="controls">
  <div class="searchrow">
    <div class="searchbox">
      <input id="q" type="search" autocomplete="off" spellcheck="false"
             placeholder="Search names, paths, columns, insurers, sources&hellip;">
      <span class="slash">/</span>
    </div>
    <span id="count"></span>
  </div>
  <div class="chips" id="chips" role="group" aria-label="Filter by category"></div>
</div>

<main id="list"></main>

<p class="foot">
  Rebuild with <code>python scripts/build_data_catalogue.py</code>, which reads
  <code>scripts/inventory_data.py</code> so every count comes from the files
  themselves.<br>
  Paths are relative to the project root. External links go to the publisher, not
  to the copy held here &mdash; nothing in this corpus is affirmatively licensed for
  redistribution, and licence clearing is an open item.
</p>

</div>

<script>
const DATA = __DATA__;
const CATS = __CATS__;

const list = document.getElementById('list');
const q = document.getElementById('q');
const countEl = document.getElementById('count');
const chipsEl = document.getElementById('chips');
let active = null;

for (const r of DATA) {
  r._hay = [r.name, r.what, r.path, r.src, r.by, r.for, r.tags, r.note || '',
            (r.columns || []).join(' '), Object.keys(r.breakdown || {}).join(' ')]
           .join(' ').toLowerCase();
  r._vol = r.rows != null ? r.rows : (r.files != null ? r.files : 0);
}

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"]/g,
    c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
}
function num(n) { return n == null ? '' : n.toLocaleString('en-IN'); }

function render() {
  const term = q.value.trim().toLowerCase();
  const words = term ? term.split(/\s+/) : [];
  const hits = DATA.filter(r =>
    (!active || r.cat === active) && words.every(w => r._hay.includes(w)));

  countEl.textContent = hits.length === DATA.length
    ? DATA.length + ' datasets'
    : hits.length + ' of ' + DATA.length;

  if (!hits.length) {
    list.innerHTML = '<div class="empty">Nothing matches &ldquo;' + esc(term) +
      '&rdquo;. Try an insurer, a file extension, a column name, or a script.</div>';
    return;
  }

  let out = '';
  for (const key of Object.keys(CATS)) {
    const group = hits.filter(r => r.cat === key);
    if (!group.length) continue;
    const files = group.reduce((a, r) => a + (r.files || 0), 0);
    const rows = group.reduce((a, r) => a + (r.rows || 0), 0);
    const bits = [group.length + (group.length === 1 ? ' dataset' : ' datasets')];
    if (files) bits.push(num(files) + ' files');
    if (rows) bits.push(num(rows) + ' records');

    out += '<section class="group"><h2>' + esc(CATS[key][0]) + '</h2>' +
           '<p class="sub">' + esc(CATS[key][1]) +
           ' <span class="n">' + bits.join(' &middot; ') + '</span></p>' +
           '<div class="rows">';

    for (const r of group) {
      const isEmpty = !r.files && !r.rows && !r.bytes;
      const volMain = r.rows != null && r.rows
        ? num(r.rows) + ' rows'
        : (r.files ? num(r.files) + ' files' : (isEmpty ? 'empty' : ''));

      out += '<details class="ds" data-empty="' + (isEmpty ? 1 : 0) +
             '" style="--stripe:var(--c-' + esc(r.cat) + ')">' +
             '<summary><div><div class="nm">' + esc(r.name) +
             (isEmpty ? '<span class="marker">empty</span>' : '') +
             '</div><div class="pth">' + esc(r.path) + '</div></div>' +
             '<div class="vol">' + esc(volMain) +
             (r.size && !isEmpty ? '<span class="sz">' + esc(r.size) + '</span>' : '') +
             '</div></summary><div class="body">';

      out += '<p>' + esc(r.what) + '</p>';

      if (r.breakdown && Object.keys(r.breakdown).length) {
        out += '<div class="bd">';
        for (const [k, v] of Object.entries(r.breakdown)) {
          out += '<span>' + esc(k) + ' <b>' + num(v) + '</b></span>';
        }
        out += '</div>';
      }
      if (r.breakdown2 && Object.keys(r.breakdown2).length) {
        out += '<div class="bd">';
        for (const [k, v] of Object.entries(r.breakdown2)) {
          out += '<span>' + esc(k) + ' <b>' + num(v) + '</b></span>';
        }
        out += '</div>';
      }
      if (r.by_ext && Object.keys(r.by_ext).length > 1) {
        out += '<div class="bd">';
        for (const [k, v] of Object.entries(r.by_ext)) {
          out += '<span>' + esc(k) + ' <b>' + num(v) + '</b></span>';
        }
        out += '</div>';
      }

      out += '<dl class="meta">';
      const srcHtml = r.src_url
        ? '<a href="' + esc(r.src_url) + '" target="_blank" rel="noopener">' +
          esc(r.src) + '</a>'
        : esc(r.src);
      out += '<dt>Source</dt><dd>' + srcHtml + '</dd>';
      out += '<dt>Built by</dt><dd><code>' + esc(r.by) + '</code></dd>';
      out += '<dt>Used for</dt><dd>' + esc(r.for) + '</dd>';
      out += '</dl>';

      if (r.columns && r.columns.length) {
        out += '<div class="cols">';
        for (const c of r.columns.slice(0, 32)) {
          out += '<code>' + esc(c) + '</code>';
        }
        if (r.columns.length > 32) {
          out += '<code>+' + (r.columns.length - 32) + ' more</code>';
        }
        out += '</div>';
      }
      if (r.note) {
        out += '<div class="note"><b>Worth knowing</b>' + esc(r.note) + '</div>';
      }
      out += '</div></details>';
    }
    out += '</div></section>';
  }
  list.innerHTML = out;
}

for (const [key, [label]] of Object.entries(CATS)) {
  const n = DATA.filter(r => r.cat === key).length;
  const b = document.createElement('button');
  b.className = 'chip';
  b.type = 'button';
  b.setAttribute('aria-pressed', 'false');
  b.dataset.cat = key;
  b.textContent = label + ' ' + n;
  b.addEventListener('click', () => {
    active = active === key ? null : key;
    for (const c of chipsEl.children) {
      c.setAttribute('aria-pressed', String(c.dataset.cat === active));
    }
    render();
  });
  chipsEl.appendChild(b);
}

q.addEventListener('input', render);
document.addEventListener('keydown', e => {
  if (e.key === '/' && document.activeElement !== q) { e.preventDefault(); q.focus(); }
  if (e.key === 'Escape' && document.activeElement === q) { q.value = ''; render(); }
});

render();
</script>
"""


if __name__ == "__main__":
    main()
