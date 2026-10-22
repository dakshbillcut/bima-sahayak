"""V2 — the Insurance Ombudsman Rules, 2017, as the code's only authority.

Every period, ceiling and precondition the eligibility checker applies is here,
with the rule number it comes from and a verbatim fragment of the rule, so a
reader can check the code against the statute rather than against a developer's
recollection.

**Source.** Downloaded from the Council for Insurance Ombudsmen, which is the
body the Rules themselves constitute (rule 5), not from a secondary summary:

    Title:     The Insurance Ombudsman Rules, 2017 [updated as on 9.11.2023]
    Made under: section 24, IRDA Act 1999 (41 of 1999), in supersession of the
               Redressal of Public Grievances Rules, 1998
    Retrieved: 22 October 2026
    URL:       https://cioins.co.in/notification/
               Insurance%20Ombudsman%20Rules,%202017(%20as%20amended%20till
               %2009.11.2023).pdf

**A correction this module exists to prevent.** The ceiling on an award is
rupees fifty lakh, and it is widely reported as a 2021 change. It is not. The
consolidated text's own footnote on the page carrying rule 17(3) attributes the
substitution of "fifty" to **G.S.R. 828(E) dated 9 November 2023**; the 2021
round of amendments is **G.S.R. 147(E) dated 2 March 2021** and did other work.
Both notification numbers are recorded against the provisions they changed, so
a figure in a letter can be traced to the instrument that set it.

The earlier draft of this work carried "2021" from memory. Checking the
footnote is what caught it.
"""
from __future__ import annotations

SOURCE = {
    "instrument": "The Insurance Ombudsman Rules, 2017",
    "version": "updated as on 9 November 2023",
    "made_under": "section 24, Insurance Regulatory and Development "
                  "Authority Act, 1999 (41 of 1999)",
    "supersedes": "Redressal of Public Grievances Rules, 1998",
    "publisher": "Council for Insurance Ombudsmen (constituted under rule 5)",
    "retrieved": "2026-10-22",
    "url": ("https://cioins.co.in/notification/Insurance%20Ombudsman%20"
            "Rules,%202017(%20as%20amended%20till%2009.11.2023).pdf"),
    # The full chain, from the consolidated text's closing note. Recorded in
    # full because the version matters: the Department of Financial Services
    # publishes a copy "last amended on 18.5.2021", which stops at
    # G.S.R. 334(E) and therefore still carries the old thirty lakh ceiling.
    # Citing a figure from that copy today would be citing a repealed one.
    "amendments_cited": {
        "G.S.R. 413(E)": "2017-04-25",      # principal rules
        "G.S.R. 785(E)": "2018-08-17",
        "G.S.R. 147(E)": "2021-03-02",
        "G.S.R. 334(E)": "2021-05-18",
        "G.S.R. 828(E)": "2023-11-09",      # raised the ceiling to fifty lakh
    },
    "principal_published": "Gazette of India, Extraordinary, Part II, "
                           "Section 3, Sub-section (i), 27 April 2017",
}

#: The consolidated text runs rule 1 to rule 20 and stops. A reference to
#: "rule 21" or "rule 35" is therefore to something that does not exist, which
#: is a check that needs no basis list and cannot produce a false positive.
#:
#: Sub-clause existence is *not* enumerated here. The Rules' sub-clauses are
#: numerous and this project does not have a verified list of all of them, so
#: `factlock` checks sub-clauses only for being within a rule the letter
#: relies on. A reference to a non-existent sub-clause of a real rule — rule
#: 14(9), say — is not caught, and the fact-lock evaluation says so rather
#: than implying the check is complete.
TOP_LEVEL_RULES = frozenset(str(n) for n in range(1, 21))

#: There is no prescribed complaint form in these Rules.
#:
#: The consolidated text runs from rule 1 to rule 20 and ends with the
#: amendment note; it carries no annexure and no form. So "the format the
#: Rules require" is the *contents* rule 14(2) enumerates, not a numbered
#: form, and this module must not invent one. A letter that announced itself
#: as "Form VI-A under the Insurance Ombudsman Rules" would be citing
#: something that does not exist.
HAS_PRESCRIBED_FORM = False

#: What rule 14(2) requires a complaint to state. The Ombudsman letter is
#: built to satisfy each of these, and the builder checks it did.
REQUIRED_CONTENTS: tuple[tuple[str, str], ...] = (
    ("complainant_name_address", "the name and address of the complainant"),
    ("insurer_office", "the name of the branch or office of the insurer "
                       "against whom the complaint is made"),
    ("facts", "the facts giving rise to the complaint, supported by "
              "documents"),
    ("loss", "the nature and extent of the loss caused to the complainant"),
    ("relief", "the relief sought from the Insurance Ombudsman"),
)

#: Rule 17(3), proviso (ii). The word "fifty" was substituted by
#: G.S.R. 828(E) dated 9 November 2023; before that it read "thirty".
AWARD_CEILING_INR = 50_00_000

#: Rule 14(3)(a)(ii): the complainant may approach the Ombudsman if no reply
#: arrived "within a period of one month after the insurer ... received his
#: representation".
INSURER_REPLY_WAIT_DAYS = 30

#: Rule 14(3)(b): the complaint must be made "within one year" of the trigger
#: in (i), (ii) or (iii).
FILING_WINDOW_DAYS = 365

#: Rule 17(4): the Ombudsman "shall finalise its findings and pass an award
#: within a period of three months of the receipt of all requirements".
AWARD_DEADLINE_DAYS = 90

#: Rule 17(6): the insurer "shall comply with the award within thirty days of
#: the receipt of the award".
INSURER_COMPLIANCE_DAYS = 30

#: Rule 16(2): acceptance of a mediated recommendation goes back "within
#: fifteen days of receipt of the recommendation".
MEDIATION_ACCEPTANCE_DAYS = 15

#: Rule 13(1)(a)-(i): the only grounds on which a complaint may be received.
#: The key is what this codebase calls the ground; the value is the rule's own
#: wording, trimmed. Clause (i) is the catch-all added by G.S.R. 147(E) (2021)
#: and is expressly limited to matters relating to clauses (a) to (h).
GROUNDS: dict[str, str] = {
    "delay_in_settlement": (
        "13(1)(a) delay in settlement of claims, beyond the time specified in "
        "the regulations, framed under the Insurance Regulatory and "
        "Development Authority of India Act, 1999"),
    "repudiation": (
        "13(1)(b) any partial or total repudiation of claims by the life "
        "insurer, General insurer or the health insurer"),
    "premium_dispute": (
        "13(1)(c) disputes over premium paid or payable in terms of insurance "
        "policy"),
    "misrepresentation_of_terms": (
        "13(1)(d) misrepresentation of policy terms and conditions at any "
        "time in the policy document or policy contract"),
    "legal_construction": (
        "13(1)(e) legal construction of insurance policies in so far as the "
        "dispute relates to claim"),
    "policy_servicing": (
        "13(1)(f) policy servicing related grievances against insurers and "
        "their agents and intermediaries"),
    "policy_not_per_proposal": (
        "13(1)(g) issuance of life insurance policy, general insurance policy "
        "including health insurance policy which is not in conformity with "
        "the proposal form submitted by the proposer"),
    "non_issuance_after_premium": (
        "13(1)(h) non-issuance of insurance policy after receipt of premium "
        "in life insurance and general insurance including health insurance"),
    "regulatory_non_observance": (
        "13(1)(i) any other matter arising from non-observance of or "
        "non-adherence to the provisions of any regulations ... insofar as "
        "such matter relates to issues referred to in clauses (a) to (h)"),
}

#: A partially paid claim is a *partial repudiation*, which is the single most
#: load-bearing mapping in this module: the whole product exists to surface
#: short payments, and a user who was paid something usually believes the
#: Ombudsman is not for them. Rule 13(1)(b) says otherwise, in terms.
SHORT_PAYMENT_GROUND = "repudiation"

#: Rule 3, read with rule 4(1)(h) to (k). The Ombudsman's remit is complaints
#: on "all personal lines of insurance, group insurance policies, policies
#: issued to sole proprietorship and micro enterprises" — so a company's own
#: commercial cover is outside it unless the company is a micro enterprise.
POLICY_SCOPE: dict[str, str] = {
    "personal": "4(1)(h) an insurance policy taken or given in an "
                "individual capacity",
    "group": "4(1)(i) insurance cover obtained by a group of individuals, "
             "either through an employer or otherwise, under a single "
             "contract",
    "sole_proprietorship": "4(1)(j) a business that legally has no separate "
                           "existence from its owner",
    "micro_enterprise": "4(1)(k) micro enterprises as defined in clause (h) "
                        "of section 2 of the Micro, Small and Medium "
                        "Enterprises Development Act, 2006",
}

#: Verbatim fragments, kept so a letter or a screen can quote the rule rather
#: than paraphrase it. Quoting matters here: an insurer's grievance cell is far
#: likelier to act on the words of the rule than on a summary of them.
QUOTES: dict[str, str] = {
    "14(3)(a)": (
        "No complaint to the Insurance Ombudsman shall lie unless the "
        "complainant has made a representation in writing or through "
        "electronic mail or online through website of the insurer or "
        "insurance broker concerned named in the complaint and— (i) either "
        "the insurer ... had rejected the complaint; or (ii) the complainant "
        "had not received any reply within a period of one month after the "
        "insurer ... received his representation; or (iii) the complainant is "
        "not satisfied with the reply given to him by the insurer."),
    "14(3)(b)": (
        "The complaint is made within one year— (i) after the order of the "
        "insurer ... rejecting the representation is received; or (ii) after "
        "receipt of decision of the insurer ... which is not to the "
        "satisfaction of the complainant; (iii) after expiry of a period of "
        "one month from the date of sending the written representation to the "
        "insurer ... if the insurer ... fails to furnish reply."),
    "14(4)": (
        "The Ombudsman shall be empowered to condone the delay in such cases "
        "as he may consider necessary, after calling for objections of the "
        "insurer ... and after recording reasons for condoning the delay."),
    "14(5)": (
        "No complaint before the Insurance Ombudsman shall be maintainable on "
        "the same subject matter on which proceedings are pending before or "
        "disposed of by any court or consumer forum or arbitrator."),
    "17(3)": (
        "Provided that the Ombudsman shall,— (i) not award any compensation "
        "in excess of the loss suffered by the complainant as a direct "
        "consequence of the cause of action; or (ii) not award compensation "
        "exceeding rupees fifty lakhs (including relevant expenses, if any)."),
    "17(4)": (
        "The Ombudsman shall finalise its findings and pass an award within a "
        "period of three months of the receipt of all requirements from the "
        "complainant."),
    "17(6)": (
        "The insurer ... shall comply with the award within thirty days of "
        "the receipt of the award and intimate compliance of the same to the "
        "Ombudsman and upload the details in the complaints management "
        "system."),
    "17(7)": (
        "The complainant shall be entitled to such interest at a rate per "
        "annum as specified in the regulations ... from the date the claim "
        "ought to have been settled under the regulations, till the date of "
        "payment of the amount awarded by the Ombudsman."),
    "17(8)": (
        "The award of Insurance Ombudsman shall be binding on the insurers "
        "or insurance broker, as the case may be."),
    "14(1)": (
        "Any person who has a grievance against an insurer or insurance "
        "broker may himself or through his legal heirs, nominee or assignee, "
        "make a complaint in writing to the Insurance Ombudsman within whose "
        "territorial jurisdiction the branch or office of the insurer ... or "
        "the residential address or place of residence of the complainant is "
        "located."),
    "14(2)": (
        "The complaint shall be in writing, duly signed, or made by way of "
        "electronic mail or online through the website of the Council for "
        "Insurance Ombudsmen, by the complainant ... and shall state clearly "
        "the name and address of the complainant, the name of the branch or "
        "office of the insurer against whom the complaint is made, the facts "
        "giving rise to the complaint, supported by documents, the nature and "
        "extent of the loss caused to the complainant and the relief sought."),
}

#: Two asymmetries worth telling a user, both straight from the text.
#:
#: 1. Rule 17(8) binds the *insurer* only. An award the complainant dislikes
#:    does not bind the complainant, who keeps every other remedy. Rule 14(5)
#:    bars the Ombudsman only where proceedings are already pending or
#:    disposed of elsewhere — so the order in which remedies are used matters,
#:    and going to the Ombudsman first costs nothing and forecloses nothing.
#: 2. Rule 17(7) gives interest from the date the claim *ought* to have been
#:    settled, not from the date of the award, so delay by the insurer is not
#:    free.
ASYMMETRIES = (
    ("17(8)", "The award binds the insurer, not you. If it goes against you, "
              "every other forum is still open."),
    ("14(5)", "The bar applies only where a court, consumer forum or "
              "arbitrator is already seized of the same subject matter. "
              "Approaching the Ombudsman first keeps the other doors open; "
              "filing elsewhere first closes this one."),
    ("17(7)", "Interest runs from the date the claim ought to have been "
              "settled, not from the date of the award."),
)
