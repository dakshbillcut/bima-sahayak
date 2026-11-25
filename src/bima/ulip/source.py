"""A7 — the prescribed benefit-illustration format, from the primary sources.

Everything in this module is read out of two IRDAI documents downloaded from
irdai.gov.in, with the reference, date, retrieval date and a SHA-256 of the
file recorded next to it. Nothing here is from recollection, and following the
cross-reference mattered: the Life Insurance Products master circular does not
contain the illustration format at all. It points elsewhere.

**The chain, because a reader has to be able to walk it.**

1. `IRDAI/ACTL/MSTCIR/MISC/89/6/2024`, 12 June 2024, Master Circular on Life
   Insurance Products. Clause 54.7 governs the customized benefit
   illustration: the gross return scenarios, that all charges and taxes are
   included, and that net yield and reduction in net yield are disclosed.
   Clause 54.7.5 then says the *format* is prescribed by the master circular
   issued under Regulation 56 of the Protection of Policyholders' Interests
   Regulations, 2024 — so this document is not the format's source.
2. Master Circular on Protection of Policyholders' interests, 2024, Schedule B
   ("Form and manner of policy documents and Benefits Illustration"). This is
   where the nine annexures live, and where the column layout below is taken
   from, verbatim.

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
understates what the policy costs its holder, and reporting it as "your real
return" would repeat the brochure's own flattery. `bima.ulip.finance` computes
an IRR over the actual cash flows instead, which includes every charge by
construction, and reports it beside the printed figure with the difference
named.
"""
from __future__ import annotations

#: The two documents, as downloaded. The hash is of the exact bytes read, so a
#: later reader can tell whether IRDAI has reissued the file underneath us.
SOURCES: dict[str, dict] = {
    "life_products": {
        "title": "Master Circular on Life Insurance Products",
        "ref": "IRDAI/ACTL/MSTCIR/MISC/89/6/2024",
        "dated": "2024-06-12",
        "pages": 69,
        "retrieved": "2026-11-18",
        "sha256": ("b385a0a6834879067afa5877981e1c44"
                   "f959f209ed2ab99f246670ca65dd7223"),
        "bytes": 1_102_008,
        "url": ("https://irdai.gov.in/documents/37343/991022/"
                "Master+Circular+on+Life+Insurance+Products+-+English.pdf"),
        "governs": "clause 54.7, the customized benefit illustration",
    },
    "policyholders_interests": {
        "title": ("Master Circular on Protection of Policyholders' "
                  "interests 2024"),
        "made_under": ("Regulation 56, IRDAI (Protection of Policyholders' "
                       "Interests, Operations and Allied Matters of Insurers) "
                       "Regulations, 2024"),
        "retrieved": "2026-11-18",
        "sha256": ("2356489207c4959ef14206f3fd15a441"
                   "5580cb35a6ade00f788777417de8b00e"),
        "bytes": 1_999_750,
        "url": ("https://irdai.gov.in/documents/37343/365525/"
                "Master+Circular+on+Protection+of+Policyholders%27"
                "+interests+2024.pdf"),
        "governs": "Schedule B, the illustration format and its annexures",
    },
}

#: Clause 54.7.1 and Schedule B clause 7. "for other than annuity products".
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

#: Schedule B clause 9. The nine prescribed formats, by product type.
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

#: Annexure 1, Part A. The circular numbers these columns 1 to 14 itself, and
#: the numbering is kept because a parser that reports "column 9 was missing"
#: can be checked against the printed form.
#:
#: Columns 3 to 8 repeat for 4% and columns 9 to 14 for 8%, so the same six
#: measures appear twice. A parser that matched on header text alone would
#: collapse the two blocks; the block is decided by which gross-rate heading
#: the column sits under.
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

#: Annexure 1, Part B. One block per gross rate, each with these columns in
#: this order. "Other charges" carries a "*Specify details, if any" footnote.
PART_B_COLUMNS: tuple[str, ...] = (
    "Policy Year",
    "Annualized Premium (AP)",
    "Premium Allocation Charge (PAC)",
    "Annualized Premium less Premium Allocation Charges",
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

#: Annexure 9. The reduction-in-yield sheet runs month by month, not year by
#: year — its worked example is a 15-year term over months 1 to 180 — so a
#: yearly reimplementation is not the prescribed calculation. The circular
#: also marks that sheet "NOT a point of sale document".
RIY_IS_MONTHLY = True
RIY_DEFINITION = (
    "Reduction in Yield is the gross investment return less the net yield, "
    "both as defined in the illustration. Annexure 9 sets out the calculation "
    "month by month over the policy term."
)

#: Verbatim fragments, so a screen or a report can quote the circular rather
#: than paraphrase it. Paraphrase is where a regulatory claim goes wrong.
QUOTES: dict[str, str] = {
    "54.7.1": (
        "At the point of sale, a benefit illustration shall be shown as per "
        "the gross investment returns. Considering the dynamic nature of "
        "movement of interest rates, currently the gross investment returns "
        "are stipulated as 4% p.a. and 8% p.a. The corresponding net yield "
        "shall be demonstrated only with respect to gross investment return "
        "as stipulated by the Competent Authority. Currently such rate is "
        "8% p.a."),
    "54.7.3": (
        "The customized benefit illustration shall include all charges and "
        "taxes as applicable, and fund values including commission or "
        "remuneration payable."),
    "54.7.4": (
        "The net yield and hence reduction in net yield as calculated, shall "
        "be disclosed in the benefit illustration indicating gross yield "
        "figures."),
    "54.7.5": (
        "The benefit illustration shall be in the format as prescribed in the "
        "master circular issued in exercise of power vested under Regulation "
        "56 of IRDAI (Protection of Policyholders' Interests, Operations and "
        "Allied Matters of Insurers) Regulations, 2024."),
    "schedule_b_5": (
        "The illustrations shall be clear and fair to enable a customer to "
        "make an informed decision. They shall clearly distinguish between "
        "guaranteed and non-guaranteed benefits and state that the quantum "
        "of benefits in respect of non-guaranteed category may vary."),
    "schedule_b_7": (
        "Except for those life insurance products where all the benefits are "
        "assured in absolute amounts at the outset of the contract, all other "
        "life insurance products shall provide the prospective policyholder a "
        "customized benefit illustration at the point of sale, illustrating "
        "the guaranteed and non-guaranteed benefits at gross investment "
        "returns as stipulated by the Authority."),
    "annexure_1_net_yield": (
        "Net yield mentioned corresponds to the gross investment return of "
        "8% p.a. net of all charges but does not consider mortality, "
        "morbidity charges, underwriting extra if any, guarantee charges and "
        "cost of riders, if deducted by cancellation of units. It "
        "demonstrates the impact of charges and taxes on the net yield."),
    "annexure_1_purpose": (
        "This benefit illustration is intended to show what charges are "
        "deducted from your premiums and how the unit fund, net of charges "
        "and taxes, may grow over the years of the policy term if the fund "
        "earns a gross return of 8% p.a. or 4% p.a. These rates ... are "
        "assumed only for the purpose of illustrating the flow of benefits if "
        "the returns are at this level. It should not be interpreted that the "
        "returns under the plan are going to be either 8% p.a. or 4% p.a."),
    "annexure_1_risk": (
        "IN THIS POLICY, THE INVESTMENT RISK IS BORNE BY THE POLICYHOLDER "
        "AND THE ABOVE INTEREST RATES ARE ONLY FOR ILLUSTRATIVE PURPOSE."),
    "annexure_1_note_3": (
        "In case rider charges are collected explicitly through collection of "
        "rider premium, and not by way of cancellation of units, then, such "
        "charges are not considered in this illustration. In other cases, "
        "rider charges are included in other charges."),
}

#: Shown on every screen and in every export. V4 step 5.
DISCLAIMER = ("This compares cash flows under stated assumptions. It is not "
              "financial advice.")

#: The sentence the circular itself puts on the illustration, which belongs on
#: any screen that reproduces its numbers.
ILLUSTRATIVE_ONLY = QUOTES["annexure_1_risk"]
