"""Every IRDAI-registered insurer worth crawling, health and life.

The first crawl covered 15 general insurers and produced 93 health wordings.
Two gaps, both large:

**No life insurers at all.** India has 24 life insurers and the ombudsman
corpus is 60% life awards (5,930 of 9,832) — so the adjudication data is
majority life while the policy data was entirely general. That asymmetry makes
it impossible to pair a life award with the policy it turned on.

**Four health insurers blocked.** Star Health is the largest standalone health
insurer in the country and its absence is not a rounding error; Care, ICICI
Lombard and Oriental are also missing. All four defeat plain HTTP clients, so
they need a real browser.

``needs_browser`` marks those. Everything else is fetched with httpx, which is
faster and politer.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Insurer:
    key: str
    name: str
    line: str                      # health | life | general
    seeds: list[str]
    depth: int = 2
    #: True when plain HTTP is refused and Playwright is required.
    needs_browser: bool = False
    note: str = ""
    max_pages: int = 80


# --------------------------------------------------------------- health
HEALTH: list[Insurer] = [
    Insurer("star_health", "Star Health and Allied Insurance", "health", [
        "https://www.starhealth.in/",
        "https://www.starhealth.in/health-insurance/",
        "https://www.starhealth.in/downloads/",
        "https://www.starhealth.in/policy-wordings/",
    ], needs_browser=True,
        note="largest standalone health insurer; times out on plain fetch"),

    Insurer("care_health", "Care Health Insurance", "health", [
        "https://www.careinsurance.com/",
        "https://www.careinsurance.com/health-insurance-plans.html",
        "https://www.careinsurance.com/rhicl/policy-wordings",
        "https://www.careinsurance.com/customer-service.html",
    ], needs_browser=True, note="WAF 403 to non-browser clients"),

    Insurer("niva_bupa", "Niva Bupa Health Insurance", "health", [
        "https://www.nivabupa.com/",
        "https://www.nivabupa.com/health-insurance-plans.html",
        "https://www.nivabupa.com/customer-service.html",
    ], needs_browser=True, note="Next.js app, links rendered client-side"),

    Insurer("manipal_cigna", "ManipalCigna Health Insurance", "health", [
        "https://www.manipalcigna.com/",
        "https://www.manipalcigna.com/health-insurance-plans",
        "https://www.manipalcigna.com/download-centre",
    ], needs_browser=True),

    Insurer("aditya_birla_health", "Aditya Birla Health Insurance", "health", [
        "https://www.adityabirlacapital.com/healthinsurance/downloads",
        "https://www.adityabirlacapital.com/healthinsurance/product-brochures",
        "https://www.adityabirlacapital.com/healthinsurance",
    ]),
]

# --------------------------------------------------------------- general
GENERAL: list[Insurer] = [
    Insurer("tata_aig", "Tata AIG General Insurance", "general",
            ["https://www.tataaig.com/downloads"], depth=1,
            note="single index page, 812 PDFs"),
    Insurer("new_india", "New India Assurance", "general", [
        "https://www.newindia.co.in/",
        "https://www.newindia.co.in/portal/productList/health",
    ]),
    Insurer("united_india", "United India Insurance", "general",
            ["https://uiic.co.in/", "https://uiic.co.in/en/downloads"]),
    Insurer("national_insurance", "National Insurance", "general",
            ["https://nationalinsurance.nic.co.in/"]),
    Insurer("oriental", "Oriental Insurance", "general", [
        "https://orientalinsurance.org.in/en/web/guest/health",
        "https://orientalinsurance.org.in/",
    ], needs_browser=True, note="Liferay portal, JS-rendered listing"),
    Insurer("icici_lombard", "ICICI Lombard General Insurance", "general", [
        "https://www.icicilombard.com/",
        "https://www.icicilombard.com/health-insurance",
        "https://www.icicilombard.com/docs",
    ], needs_browser=True, note="WAF 403 to non-browser clients"),
    Insurer("bajaj_allianz", "Bajaj Allianz General Insurance", "general",
            ["https://www.bajajallianz.com/health-insurance-plans.html",
             "https://www.bajajallianz.com/"]),
    Insurer("hdfc_ergo", "HDFC ERGO General Insurance", "general",
            ["https://www.hdfcergo.com/health-insurance",
             "https://www.hdfcergo.com/"]),
    Insurer("sbi_general", "SBI General Insurance", "general",
            ["https://www.sbigeneral.in/health-insurance",
             "https://www.sbigeneral.in/"]),
    Insurer("reliance_general", "Reliance General Insurance", "general",
            ["https://www.reliancegeneral.co.in/insurance/health-insurance.aspx",
             "https://www.reliancegeneral.co.in/"]),
    Insurer("cholamandalam", "Cholamandalam MS General", "general",
            ["https://www.cholainsurance.com/", "https://www.cholainsurance.com/downloads"]),
    Insurer("iffco_tokio", "IFFCO Tokio General Insurance", "general",
            ["https://www.iffcotokio.co.in/", "https://www.iffcotokio.co.in/downloads"]),
    Insurer("royal_sundaram", "Royal Sundaram General Insurance", "general",
            ["https://www.royalsundaram.in/", "https://www.royalsundaram.in/policy-wordings"]),
    Insurer("universal_sompo", "Universal Sompo General Insurance", "general",
            ["https://www.universalsompo.com/", "https://www.universalsompo.com/downloads"]),
    Insurer("future_generali", "Future Generali India Insurance", "general",
            ["https://general.futuregenerali.in/", "https://general.futuregenerali.in/downloads"]),
    Insurer("go_digit", "Go Digit General Insurance", "general",
            ["https://www.godigit.com/", "https://www.godigit.com/health-insurance"]),
    Insurer("acko", "Acko General Insurance", "general",
            ["https://www.acko.com/", "https://www.acko.com/health-insurance/"]),
    Insurer("kotak_general", "Kotak Mahindra General Insurance", "general",
            ["https://www.kotakgeneral.com/"]),
    Insurer("liberty_general", "Liberty General Insurance", "general",
            ["https://www.libertyinsurance.in/"]),
    Insurer("magma_hdi", "Magma HDI General Insurance", "general",
            ["https://www.magmahdi.com/"]),
    Insurer("navi_general", "Navi General Insurance", "general",
            ["https://www.navi.com/"]),
    Insurer("raheja_qbe", "Raheja QBE General Insurance", "general",
            ["https://www.rahejaqbe.com/"]),
    Insurer("shriram_general", "Shriram General Insurance", "general",
            ["https://www.shriramgi.com/"]),
    Insurer("zuno", "Zuno General Insurance", "general",
            ["https://www.hizuno.com/"]),
]

# ----------------------------------------------------------------- life
#: All 24 IRDAI-registered life insurers. The ombudsman corpus is 60% life,
#: so without these the largest half of the adjudication data has no policy
#: documents to pair against.
LIFE: list[Insurer] = [
    Insurer("lic", "Life Insurance Corporation of India", "life", [
        "https://licindia.in/",
        "https://licindia.in/web/guest/insurance-plan",
        "https://licindia.in/web/guest/plans",
    ], note="state insurer, largest book in India"),
    Insurer("sbi_life", "SBI Life Insurance", "life",
            ["https://www.sbilife.co.in/", "https://www.sbilife.co.in/en/individual-life-insurance"]),
    Insurer("hdfc_life", "HDFC Life Insurance", "life",
            ["https://www.hdfclife.com/", "https://www.hdfclife.com/term-insurance-plans"]),
    Insurer("icici_prudential", "ICICI Prudential Life Insurance", "life",
            ["https://www.iciciprulife.com/", "https://www.iciciprulife.com/insurance-plans.html"]),
    Insurer("max_life", "Max Life Insurance", "life",
            ["https://www.maxlifeinsurance.com/", "https://www.maxlifeinsurance.com/downloads"]),
    Insurer("bajaj_allianz_life", "Bajaj Allianz Life Insurance", "life",
            ["https://www.bajajallianzlife.com/", "https://www.bajajallianzlife.com/life-insurance-plans.html"]),
    Insurer("tata_aia", "Tata AIA Life Insurance", "life",
            ["https://www.tataaia.com/", "https://www.tataaia.com/life-insurance-plans.html"]),
    Insurer("kotak_life", "Kotak Mahindra Life Insurance", "life",
            ["https://www.kotaklife.com/", "https://www.kotaklife.com/insurance-plans"]),
    Insurer("aditya_birla_sun_life", "Aditya Birla Sun Life Insurance", "life",
            ["https://lifeinsurance.adityabirlacapital.com/"]),
    Insurer("pnb_metlife", "PNB MetLife India Insurance", "life",
            ["https://www.pnbmetlife.com/", "https://www.pnbmetlife.com/insurance-plans.html"]),
    Insurer("canara_hsbc", "Canara HSBC Life Insurance", "life",
            ["https://www.canarahsbclife.com/"]),
    Insurer("star_union_daiichi", "Star Union Dai-ichi Life", "life",
            ["https://www.sudlife.in/"]),
    Insurer("bharti_axa_life", "Bharti AXA Life Insurance", "life",
            ["https://www.bhartiaxa.com/"]),
    Insurer("ageas_federal", "Ageas Federal Life Insurance", "life",
            ["https://www.ageasfederal.com/"]),
    Insurer("future_generali_life", "Future Generali India Life", "life",
            ["https://life.futuregenerali.in/"]),
    Insurer("edelweiss_life", "Edelweiss Life Insurance", "life",
            ["https://www.edelweisslife.in/"]),
    Insurer("aviva_life", "Aviva Life Insurance India", "life",
            ["https://www.avivaindia.com/"]),
    Insurer("indiafirst_life", "IndiaFirst Life Insurance", "life",
            ["https://www.indiafirstlife.com/"]),
    Insurer("reliance_nippon_life", "Reliance Nippon Life Insurance", "life",
            ["https://www.reliancenipponlife.com/"]),
    Insurer("shriram_life", "Shriram Life Insurance", "life",
            ["https://www.shriramlife.com/"]),
    Insurer("pramerica_life", "Pramerica Life Insurance", "life",
            ["https://www.pramericalife.in/"]),
    Insurer("sahara_life", "Sahara India Life Insurance", "life",
            ["https://www.saharalife.com/"]),
    Insurer("credit_access_life", "CreditAccess Life Insurance", "life",
            ["https://www.creditaccesslife.com/"]),
    Insurer("acko_life", "Acko Life Insurance", "life",
            ["https://www.acko.com/life-insurance/"]),
]

ALL: list[Insurer] = HEALTH + GENERAL + LIFE


def by_line(line: str) -> list[Insurer]:
    return [i for i in ALL if i.line == line]


def needing_browser() -> list[Insurer]:
    return [i for i in ALL if i.needs_browser]


def summary() -> str:
    lines = [f"{len(ALL)} insurers registered for crawling"]
    for line in ("health", "general", "life"):
        group = by_line(line)
        browser = sum(1 for i in group if i.needs_browser)
        lines.append(f"  {line:<9} {len(group):3d}  ({browser} need a browser)")
    return "\n".join(lines)
