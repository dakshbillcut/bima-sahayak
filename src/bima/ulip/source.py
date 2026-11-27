"""A7 — the prescribed benefit-illustration format, and the rules A7 cites.

Everything here is read out of three IRDAI documents the owner supplied in
``data/manual/irdai/regulations/`` (downloaded through his Chrome on
15 Nov 2026; ``data/manual/irdai/SOURCES.txt`` gives each file's URL and
``MANIFEST.sha256`` its hash). Nothing here is from recollection. Every quote
below is checked word for word against the PDF, on the page given, by
``tests/test_ulip_source.py`` whenever the PDFs are on the machine.

**The chain, because a reader has to be able to walk it.**

1. ``IRDAI/ACTL/MSTCIR/MISC/89/6/2024``, 12 June 2024, Master Circular on Life
   Insurance Products. Clause 54.7 governs the customized benefit
   illustration: the gross return scenarios, that all charges and taxes are
   included, and that net yield and reduction in net yield are disclosed.
   Clause 54.7.5 then says the *format* is prescribed by the master circular
   issued under Regulation 56 of the Protection of Policyholders' Interests
   Regulations, 2024, so this document is not the format's source.
2. ``IRDAI/PP&GR/CIR/MISC/117/9/2024``, 5 September 2024, Master Circular on
   Protection of Policyholders' Interests, Schedule B ("Form and manner of
   policy documents and Benefits Illustration"). This is where the nine
   annexures live, and where the column layout below is taken from.

**Two findings in the source text that change what the feature may claim.**

*The net yield is only ever quoted at 8%.* Clause 54.7.1 stipulates gross
returns of 4% and 8% per annum, and then: "The corresponding net yield shall be
demonstrated only with respect to gross investment return as stipulated by the
Competent Authority. Currently such rate is 8% p.a." So an illustration carries
two fund projections but one net yield. A tool that prints a net yield at 4%
has computed something the illustration does not contain.

*The stated net yield is not net of everything.* Annexure 1's own reader's note
says the net yield is "net of all charges but does not consider mortality,
morbidity charges, underwriting extra if any, guarantee charges and cost of
riders, if deducted by cancellation of units." Those charges are nonetheless
cancelled out of the policyholder's units. The printed net yield therefore
understates what the policy costs its holder. ``bima.ulip.finance`` computes
an IRR over the actual cash flows instead, which includes every charge by
construction, and the result is shown beside the printed figure with the
difference named.

Corrections to the uncommitted draft of 18 Nov (made 27 Nov, on checking every
line against the PDFs): the draft gave a retrieval date of 18 Nov and two
shortened URLs that are not the ones the files came from; it gave no reference
number for the Policyholders' Interests circular; and it reworded one Part B
column heading ("less" for the printed "--"). All are fixed below.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MANUAL = ROOT / "data" / "manual" / "irdai"

#: The documents, as supplied. The hash is of the exact bytes read (it equals
#: the line in ``MANIFEST.sha256``), so a later reader can tell whether IRDAI
#: has reissued the file underneath us. The URL is in ``SOURCES.txt``; see
#: :func:`source_url`.
SOURCES: dict[str, dict] = {
    "life_products": {
        "title": "Master Circular on Life Insurance Products",
        "ref": "IRDAI/ACTL/MSTCIR/MISC/89/6/2024",
        "dated": "2024-06-12",
        "pages": 69,
        "file": "regulations/Master_Circular_on_Life_Insurance_Products_English.pdf",
        "retrieved": "2026-11-15",
        "sha256": ("b385a0a6834879067afa5877981e1c44"
                   "f959f209ed2ab99f246670ca65dd7223"),
        "bytes": 1_102_008,
        "governs": "clause 54.7, the customized benefit illustration",
    },
    "policyholders_interests": {
        "title": "Master Circular on Protection of Policyholders' Interests, 2024",
        "ref": "IRDAI/PP&GR/CIR/MISC/117/9/2024",
        "dated": "2024-09-05",
        "pages": 203,
        "made_under": ("Regulation 56, IRDAI (Protection of Policyholders' "
                       "Interests, Operations and Allied Matters of Insurers) "
                       "Regulations, 2024"),
        "file": "regulations/Master_Circular_on_Protection_of_Policyholders_Interests_2024.pdf",
        "retrieved": "2026-11-15",
        "sha256": ("2356489207c4959ef14206f3fd15a441"
                   "5580cb35a6ade00f788777417de8b00e"),
        "bytes": 1_999_750,
        "governs": "Schedule B, the illustration format and its annexures",
    },
    "ppi_regulations": {
        "title": ("IRDAI (Protection of Policyholders' Interests, Operations "
                  "and Allied Matters of Insurers) Regulations, 2024"),
        "ref": "F. No. IRDAI/Reg/11/205/2024 (Gazette of India, Extraordinary, No. 208)",
        "dated": "2024-03-22",
        "pages": 32,
        "file": "regulations/IRDAI_Protection_of_Policyholders_Interests_Regulations_2024.pdf",
        "retrieved": "2026-11-15",
        "sha256": ("9223b941381edb53dd992505aa19ae5c"
                   "8501bbc8b366ba254759f51485ca1875"),
        "bytes": 1_644_109,
        "governs": "Regulation 5(9), the definition of mis-selling",
    },
}


def source_url(key: str) -> str | None:
    """The URL the file was downloaded from, read from ``SOURCES.txt``."""
    want = SOURCES[key]["file"]
    path = MANUAL / "SOURCES.txt"
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(want + " |"):
            return line.split("|", 1)[1].strip().split(" (found via")[0]
    return None


#: Clause 54.7.1 and Schedule B clause 7, "for other than annuity products".
GROSS_RATES_PCT: tuple[float, float] = (4.0, 8.0)

#: Clause 54.7.1. One net yield, at 8%, however many projections there are.
NET_YIELD_AT_PCT: float = 8.0

#: Annexure 1's reader's note. These are deducted from the policyholder's
#: units but left out of the printed net yield, which is why the printed
#: figure is not the cost of the policy.
NET_YIELD_EXCLUDES: tuple[str, ...] = (
    "mortality charges",
    "morbidity charges",
    "underwriting extra, if any",
    "guarantee charges",
    "cost of riders, if deducted by cancellation of units",
)

#: Schedule B clause 3. No illustration is required at the point of sale for
#: these, so the parser must not treat a missing illustration as a defect and
#: the screen must not ask for one.
ILLUSTRATION_NOT_REQUIRED: tuple[str, ...] = (
    "regular premium pure term products",
    "regular premium pure health products",
    "group term products",
    "group credit life products",
    "group fund based products",
)

#: Schedule B clause 9. The nine prescribed formats, by product type, as the
#: clause names them (the annexure pages print slightly different titles, for
#: example "Annexure 1 : BI for Linked Insurance Products - Life").
ANNEXURES: dict[int, str] = {
    1: "BI for Linked Life Insurance Products",
    2: "BI for Linked Pension Products",
    3: "Annual Disclosure for pension products",
    4: "BI for Non-Linked Participating Life Insurance Products",
    5: "BI for Non-Linked Participating Pension Products",
    6: "BI for Non-Linked Non-Participating Life Insurance Products",
    7: "BI for non-Linked Non-Participating Pension Products",
    8: "BI for Non-Linked Non-Participating Annuity Products",
    9: ("Illustration for calculation of Reduction in Yield (RIY) for "
        "Linked Life Insurance Products"),
}

#: Annexure 1, Part A (printed page 161). The circular numbers these columns
#: 1 to 14 itself, and the numbering is kept because a parser that reports
#: "column 9 was missing" can be checked against the printed form.
#:
#: Columns 3 to 8 repeat for 4% and columns 9 to 14 for 8%, so the same six
#: measures appear twice. A parser that matched on header text alone would
#: collapse the two blocks; the block is decided by position.
PART_A_COLUMNS: tuple[tuple[int, str, float | None], ...] = (
    (1, "Policy Year", None),
    (2, "Annualized Premium", None),
    (3, "Mortality, Morbidity Charges", 4.0),
    (4, "Other Charges", 4.0),
    (5, "GST", 4.0),
    (6, "Fund at End of Year", 4.0),
    (7, "Surrender Value", 4.0),
    (8, "Death Benefit", 4.0),
    (9, "Mortality, Morbidity Charges", 8.0),
    (10, "Other Charges", 8.0),
    (11, "GST", 8.0),
    (12, "Fund at End of Year", 8.0),
    (13, "Surrender Value", 8.0),
    (14, "Death Benefit", 8.0),
)

#: Annexure 1, Part B (printed page 162). One block per gross rate, each with
#: these columns in this order. "Other charges" carries a "*Specify details,
#: if any" footnote. The fourth heading is printed "Annualized Premium --
#: Premium Allocation Charges".
PART_B_COLUMNS: tuple[str, ...] = (
    "Policy Year",
    "Annualized Premium (AP)",
    "Premium Allocation Charge (PAC)",
    "Annualized Premium - Premium Allocation Charges",
    "Mortality charge, Morbidity Charges",
    "GST",
    "Policy Admin. Charge",
    "Guarantee charge",
    "Other charges",
    "Additions to the fund",
    "Fund before FMC",
    "FMC",
    "Fund at End of Year",
    "Surrender Value",
    "Death Benefit",
)

#: Annexure 6 (Non-Linked Non-Par, Life; printed pages 177-178). No charge
#: columns at all: an endowment illustration shows benefits, not charges, so a
#: charges breakdown for one is "not disclosed in this format", never zero.
ANNEX_6_COLUMNS: tuple[str, ...] = (
    "Policy year",
    "Single/Annualized Premium",
    "Survival benefits/Loyalty Additions",
    "Other Benefits if any",
    "Maturity Benefit",
    "Death Benefit",
    "guaranteed surrender value (GSV)",
    "Special surrender value (SSV)",
    "surrender value payable",
)

#: Annexure 9. The reduction-in-yield sheet runs month by month, not year by
#: year (its worked example is a 15-year term over months 1 to 180), so a
#: yearly reimplementation is not the prescribed calculation. The sheet's own
#: note says it is "NOT a point or sale document" (sic, printed page 187).
RIY_IS_MONTHLY = True
RIY_DEFINITION = (
    "Reduction in Yield is the gross investment return less the net yield, "
    "both as defined in the illustration. Annexure 9 sets out the calculation "
    "month by month over the policy term."
)

#: Every rule A7 quotes, verbatim, with the document and the PDF page it is
#: on (1-based; for the Policyholders' Interests circular the PDF page equals
#: the printed page). ``tests/test_ulip_source.py`` finds each quote on its
#: page. Paraphrase is where a regulatory claim goes wrong, so a screen or a
#: report quotes these rather than rewording them.
REFS: dict[str, dict] = {
    "54.7.1": {
        "doc": "life_products", "clause": "54.7.1", "page": 34,
        "quote": (
            "At the point of sale, a benefit illustration shall be shown as per "
            "the gross investment returns. Considering the dynamic nature of "
            "movement of interest rates, currently the gross investment returns "
            "are stipulated as 4% p.a. and 8% p.a. The corresponding net yield "
            "shall be demonstrated only with respect to gross investment return "
            "as stipulated by the Competent Authority. Currently such rate is "
            "8% p.a.")},
    "54.7.3": {
        "doc": "life_products", "clause": "54.7.3", "page": 35,
        "quote": (
            "The customized benefit illustration shall include all charges and "
            "taxes as applicable, and fund values including commission or "
            "remuneration payable.")},
    "54.7.4": {
        "doc": "life_products", "clause": "54.7.4", "page": 35,
        "quote": (
            "The net yield and hence reduction in net yield as calculated, shall "
            "be disclosed in the benefit illustration indicating gross yield "
            "figures.")},
    "54.7.5": {
        "doc": "life_products", "clause": "54.7.5", "page": 35,
        "quote": (
            "The benefit illustration shall be in the format as prescribed in the "
            "master circular issued in exercise of power vested under Regulation "
            "56 of IRDAI (Protection of Policyholders' Interests, Operations and "
            "Allied Matters of Insurers) Regulations, 2024.")},
    "lock_in": {
        "doc": "life_products", "clause": "Section I, Key features, item 4",
        "page": 4,
        "quote": (
            "Lock-in period of 5 years for Linked Insurance products during which "
            "period the policy proceeds are not allowed to be payable to "
            "policyholders except in case of death or other covered "
            "contingencies.")},
    "54.2": {
        "doc": "life_products", "clause": "54.2", "page": 33,
        "quote": (
            "the Linked Insurance Products do not offer any liquidity during the "
            "first five years of the contract. The policyholder will not be able "
            "to surrender or withdraw the monies invested in Linked Insurance "
            "Products completely or partially till the end of the fifth year")},
    "free_look": {
        "doc": "life_products", "clause": "Section I, item 5(a)", "page": 4,
        "quote": (
            "A period of 30 days (from the date of receipt of the policy "
            "document) is available to the policyholder to review the terms and "
            "conditions of the policy.")},
    "38.1": {
        "doc": "life_products", "clause": "38.1", "page": 24,
        "quote": ("Minimum policy term shall be at least: 38.1. five years for "
                  "individual Unit linked insurance products.")},
    "36": {
        "doc": "life_products", "clause": "36", "page": 23,
        "quote": ("For the purpose of minimum Sum Assured in terms of clause 3 of "
                  "Schedule I of IRDAI (Insurance Products) regulations, 2024")},
    "84_C2": {
        "doc": "life_products", "clause": "84, C2", "page": 41,
        "quote": ("C2: 4 is an alphabet to indicate the nature of product/rider: "
                  "L would indicate Linked product; N: Non-linked product; A: "
                  "Rider (linked); B: Rider (non-linked)")},
    "schedule_b_5": {
        "doc": "policyholders_interests", "clause": "Schedule B, clause 5",
        "page": 158,
        "quote": (
            "The illustrations shall be clear and fair to enable a customer to "
            "make an informed decision. They shall clearly distinguish between "
            "guaranteed and non-guaranteed benefits and state that the quantum "
            "of benefits in respect of non-guaranteed category may vary.")},
    "schedule_b_7": {
        "doc": "policyholders_interests", "clause": "Schedule B, clause 7",
        "page": 158,
        "quote": (
            "Except for those life insurance products where all the benefits are "
            "assured in absolute amounts at the outset of the contract, all other "
            "life insurance products shall provide the prospective policyholder a "
            "customized benefit illustration at the point of sale, illustrating "
            "the guaranteed and non-guaranteed benefits at gross investment "
            "returns as stipulated by the Authority.")},
    "annexure_1_net_yield": {
        "doc": "policyholders_interests", "clause": "Schedule B, Annexure 1",
        "page": 160,
        "quote": (
            "Net yield mentioned corresponds to the gross investment return of "
            "8% p.a. net of all charges but does not consider mortality, "
            "morbidity charges, underwriting extra if any, guarantee charges and "
            "cost of riders, if deducted by cancellation of units. It "
            "demonstrates the impact of charges and taxes on the net yield.")},
    "annexure_1_purpose": {
        "doc": "policyholders_interests", "clause": "Schedule B, Annexure 1",
        "page": 160,
        "quote": (
            "This benefit illustration is intended to show what charges are "
            "deducted from your premiums and how the unit fund, net of charges "
            "and taxes, may grow over the years of the policy term if the fund "
            "earns a gross return of 8% p.a. or 4% p.a. These rates ... are "
            "assumed only for the purpose of illustrating the flow of benefits if "
            "the returns are at this level. It should not be interpreted that the "
            "returns under the plan are going to be either 8% p.a. or 4% p.a.")},
    "annexure_1_risk": {
        "doc": "policyholders_interests", "clause": "Schedule B, Annexure 1, Part A",
        "page": 161,
        "quote": (
            "IN THIS POLICY, THE INVESTMENT RISK IS BORNE BY THE POLICYHOLDER "
            "AND THE ABOVE INTEREST RATES ARE ONLY FOR ILLUSTRATIVE PURPOSE.")},
    "annexure_1_note_3": {
        "doc": "policyholders_interests", "clause": "Schedule B, Annexure 1, Part B, note 3",
        "page": 162,
        "quote": (
            "In case rider charges are collected explicitly through collection of "
            "rider premium, and not by way of cancellation of units, then, such "
            "charges are not considered in this illustration. In other cases, "
            "rider charges are included in other charges.")},
    "annexure_4_guaranteed": {
        "doc": "policyholders_interests", "clause": "Schedule B, Annexure 4",
        "page": 170,
        "quote": ("If your policy offers guaranteed benefits, then these will be "
                  "clearly marked `guaranteed' in the illustration table on this "
                  "page.")},
    "suitability": {
        "doc": "policyholders_interests",
        "clause": "Section 2, Chapter II, clause 5.1", "page": 140,
        "quote": (
            "Suitability assessment shall be done in case of savings related life "
            "insurance products and annuity products except those annuities "
            "purchased from proceeds of NPS and from employer offered "
            "superannuation fund.")},
    "suitability_assessment": {
        "doc": "policyholders_interests",
        "clause": "Section 2, Chapter II, clause 5.1(ii)", "page": 140,
        "quote": (
            "'Suitability Assessment' means evaluation of suitability of a product for "
            "the prospect, based on the suitability information collected from them and "
            "considering the nature of product, mode of premium payment and tenure of "
            "policy as well as premium payment period.")},
    "affordability": {
        "doc": "policyholders_interests",
        "clause": "Section 1, Part A, I.5(i)", "page": 100,
        "quote": (
            "Insurer/distribution channel who source insurance policy obtain "
            "details like need for buying insurance, income of the prospect and "
            "affordability")},
    "financial_underwriting": {
        "doc": "policyholders_interests",
        "clause": "Section 2, Chapter II, clause 7.6", "page": 141,
        "quote": (
            "Insurers shall ensure that the financial underwriting requirements "
            "are clearly spelt out to assess the continued financial capacity of "
            "the prospect to pay the premium for the duration of the premium "
            "paying term along with the sources available to the prospect for "
            "such premium payments.")},
    "fair_treatment_affordable": {
        "doc": "policyholders_interests",
        "clause": "Section 2, Chapter I, clause 2.2", "page": 138,
        "quote": (
            "products solicited and services offered are designed to meet the "
            "needs of prospects or policyholders and are targeted accordingly; "
            "and are affordable.")},
    "mis_selling": {
        "doc": "ppi_regulations", "clause": "Regulation 5(9)", "page": 20,
        "quote": (
            "\"Mis-selling\" includes sale or solicitation of policies by the "
            "insurer or through distribution channels, directly or indirectly by")},
    "mis_selling_b": {
        "doc": "ppi_regulations", "clause": "Regulation 5(9)(b)", "page": 20,
        "quote": ("making a false or misleading statement or misrepresenting the "
                  "facts or benefits")},
    "mis_selling_d": {
        "doc": "ppi_regulations", "clause": "Regulation 5(9)(d)", "page": 20,
        "quote": ("not taking reasonable care to ensure suitability of the policy "
                  "to the prospects/policyholders.")},
}

#: Kept for callers of the draft: the quotes alone, by key.
QUOTES: dict[str, str] = {k: v["quote"] for k, v in REFS.items()}


def cite(key: str) -> dict:
    """A citation ready for a response: document, reference, clause, page, quote."""
    ref = REFS[key]
    doc = SOURCES[ref["doc"]]
    return {"document": doc["title"], "ref": doc["ref"], "dated": doc["dated"],
            "clause": ref["clause"], "page": ref["page"], "quote": ref["quote"]}


#: Shown on every screen and in every export. V4 step 5.
DISCLAIMER = ("This compares cash flows under stated assumptions. It is not "
              "financial advice.")

#: The sentence the circular itself puts on the illustration, which belongs on
#: any screen that reproduces its numbers.
ILLUSTRATIVE_ONLY = QUOTES["annexure_1_risk"]
