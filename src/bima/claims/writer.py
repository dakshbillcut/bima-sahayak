"""A4: the reimbursement claim pack: the form, a checklist, a cover letter.

**The form** is IRDAI's standard Claim Form Part A ("to be filled in by the
insured"). Its field list below is taken from the regulator's own document,
not from memory and not from an insurer's reprint:

    Document:  Master Circular as per the provisions of IRDAI (Third Party
               Administrators - Health Services) Regulations, 2016
    Reference: IRDAI/TPA/REG/CIR/130/06/2020, dated 03.06.2020
    Where:     Annexure 30, "Claim Forms and Pre-Authorization Forms"
               (clause 4.1: "Claims Form Part - A: Claim Form Is Applicable
               For Health Insurance Policies Other Than Travel And Personal
               Accident Policies")
    First issued in: IRDA/TPA/REG/CIR/059/03/2016, dated 28-03-2016, Annexure 30
    Retrieved: 11 November 2026, from irdai.gov.in (URLs in ``SOURCES``)

Three cautions, carried into every response so nobody has to find this
docstring to learn them:

1. The form pages are **scans**. The field labels were transcribed by reading
   the page images of the 2016 circular and compared with the 2020 one at
   reduced resolution, not character by character. Section G's first two
   labels are faint on the form face and are taken from the circular's own
   guidance table. Check the printed form your insurer gives you.
2. **In-force status (checked 27 Nov 2026, lead prompt L8(e)).** Clause 4 of
   the TPA Master Circular (page 4 of 97) says insurers, TPAs and network
   providers "shall use the following forms specified at Annexure - 30";
   Part A is clause 4.1; Annexure 30 opens on page 83 and Part A with its
   guidance is on pages 84-85. No document the
   project holds supersedes or amends it: the 2024 Master Circular on Health
   Insurance Business (IRDAI/HLT/CIR/PRO/84/5/2024) lists 55 superseded
   circulars in its Annexure-6 (annexure volume pp. 43-46) and no TPA
   circular is among them; the 2024 Master Circular on Protection of
   Policyholders' Interests (IRDAI/PP&GR/CIR/MISC/117/9/2024) lists 30 in
   Chapter IX, clause 31.1 (pp. 150-151), none of them a TPA circular; and
   the 2024 Policyholders' Interests Regulations repeal eight regulations in
   regulation 58(1) (p. 32), not the TPA Regulations 2016 under which
   Annexure 30 is made. Neither 2024 master circular prescribes a claim form;
   both say insurers and TPAs "shall collect the required documents from the
   Hospitals" (health MC para 17(c), p. 9; PPI MC Chapter V, 3(iii)(3),
   p. 121). Not held, so not checked: the IRDAI (Insurance Products)
   Regulations 2024, any TPA master circular after 2020, and circulars after
   January 2025. Insurers reprint the form with their own additions (three
   compared field by field in ``docs/REGULATORY_FINDINGS.md``).
3. Part B is filled by the hospital and is not produced here.

**The rule this module keeps:** every field is filled from something the user
gave, their schedule, or the confirmed bill, or it is left blank and marked.
A claim form with a guessed policy number or bank account is worse than a
blank one. Bank details are never asked for and never filled.

The cover letter is a template. No model writes any of it, so there is
nothing for a fact lock to catch: every amount in it is a field of the audit.
"""
from __future__ import annotations

from datetime import date

from ..personal.estimate import inr
from ..personal.policy import PersonalPolicy
from .audit import Bill

RETRIEVED = "2026-11-11"

SOURCES = {
    "claim_form": {
        "form": "Claim Form for Health Insurance Policies other than Travel and "
                "Personal Accident - Part A (to be filled in by the insured)",
        "document": "Master Circular as per the provisions of IRDAI (Third Party "
                    "Administrators - Health Services) Regulations, 2016",
        "reference": "IRDAI/TPA/REG/CIR/130/06/2020",
        "dated": "2020-06-03",
        "annexure": "Annexure 30",
        "first_issued": "IRDA/TPA/REG/CIR/059/03/2016, dated 28-03-2016",
        "retrieved": RETRIEVED,
        "url": ("https://irdai.gov.in/documents/37343/365525/Master+circular+for+TPAs.pdf/"
                "dbee3b1e-3497-26fe-b07f-69d4ada1a42f?version=1.3&t=1665587683616&download=true"),
        "cautions": [
            "Field labels were transcribed from scanned pages; check them "
            "against the printed form your insurer gives you.",
            "No document after 2020 that this project holds supersedes or "
            "amends this form (the 2024 master circulars on health insurance "
            "business and on policyholders' interests, and the 2024 "
            "policyholders' interests regulations, were checked on 27 Nov "
            "2026); a later circular the project does not hold could.",
            "Part B is filled in by the hospital and is not produced here.",
        ],
    },
    "settlement_time": {
        "document": "Master Circular on Protection of Policyholders' Interests, 2024",
        "reference": "IRDAI/PP&GR/CIR/MISC/117/9/2024",
        "dated": "2024-09-05",
        "quote": "Settlement of claims (other than cashless) shall be settled "
                 "within fifteen days from submission of claim.",
        "quote_reasons": "In case, the claim is repudiated or rejected or disallowed "
                         "partially, details shall be communicated to the claimant "
                         "along with full details giving reference to the specific "
                         "terms and conditions of the policy document.",
        "retrieved": RETRIEVED,
        "url": "https://irdai.gov.in/document-detail?documentId=5625747",
        "cautions": ["Read from the OCR text layer of a scanned document; "
                     "amendments after January 2025 were not checked."],
    },
    "proportionate_deduction": {
        "document": "Modified Guidelines on Product filing in Health Insurance "
                    "Business - Norms on Proportionate Deductions",
        "reference": "IRDAI/HLT/REG/CIR/151/06/2020",
        "dated": "2020-06-11",
        "quote": "The following expenses are not allowed to be part of the "
                 "definition of 'associate medical expenses'. a. Cost of pharmacy "
                 "and consumables; b. Cost of implants and medical devices c. Cost "
                 "of diagnostics",
        "quote_icu": "Insurers are not permitted to apply proportionate deduction "
                     "for 'ICU charges' as different categories of ICU are not there.",
        "retrieved": RETRIEVED,
        "url": ("https://irdai.gov.in/documents/37343/365525/Modified+Guidelines+on+"
                "Product+filing+in+Health+Insurance+Business-Norms+on.pdf/"
                "7b50effc-e553-f0a6-389d-3ca90ab11af5?version=1.0&t=1631531502137&download=true"),
        "cautions": [
            "This circular is listed as superseded in Annexure-6 of the Master "
            "Circular on Health Insurance Business (IRDAI/HLT/CIR/PRO/84/5/2024). "
            "No replacement text on proportionate deduction was found in the "
            "2024 documents. What binds your claim is your own policy's "
            "definition of associated medical expenses; quote this circular as "
            "the regulator's stated norm when the policy was filed, not as a "
            "rule in force today.",
        ],
    },
}

#: The form's own "Claim Documents Submitted - Check List", in printed order.
FORM_CHECKLIST = (
    "Claim Form Duly signed", "Copy of the claim intimation, if any",
    "Hospital Main Bill", "Hospital Break-up Bill", "Hospital Bill Payment Receipt",
    "Hospital Discharge Summary", "Pharmacy Bill", "Operation Theatre Notes", "ECG",
    "Doctor's request for investigation",
    "Investigation Reports (Including CT / MRI / USG / HPE)",
    "Doctor's Prescriptions", "Others")

DECLARATION = (
    "I hereby declare that the information furnished in this claim form is true & "
    "correct to the best of my knowledge and belief. If I have made any false or "
    "untrue statement, suppression or concealment of any material fact with respect "
    "to questions asked in relation to this claim, my right to claim reimbursement "
    "shall be forfeited. I also consent & authorize TPA / insurance company, to seek "
    "necessary medical information / documents from any hospital / Medical "
    "Practitioner who has attended on the person against whom this claim is made. I "
    "hereby declare that I have included all the bills / receipts for the purpose of "
    "this claim & that I will not be making any supplementary claim except the "
    "pre/post-hospitalization claim, if any.")

BLANK = "fill this in by hand"


def _f(section: str, label: str, value="", source: str = "") -> dict:
    text = "" if value in (None, "") else str(value)
    return {"section": section, "label": label, "value": text,
            "source": source if text else (source or BLANK), "blank": not text}


def _whole(amount) -> str:
    """Rupees with no paise: the form's guidance says 'Do not enter paise values'."""
    return inr(amount) if amount not in (None, "") else ""


def _ddmmyy(d: date | None) -> str:
    return d.strftime("%d-%m-%y") if d else ""


def build_form(pp: PersonalPolicy, bill: Bill, audit: dict, who: dict) -> list[dict]:
    """Part A, in the circular's order. ``who`` is what the user typed about
    the policyholder, the patient and the hospital; any of it may be absent."""
    holder = who.get("policyholder") or {}
    patient = who.get("patient") or {}
    hospital = who.get("hospital") or {}
    told = "you told us"
    out: list[dict] = []

    a = "A. Details of primary insured"
    out += [
        _f(a, "a) Policy No", pp.policy_number.value if pp.policy_number.given else "",
           pp.policy_number.label if pp.policy_number.given else "on your schedule"),
        _f(a, "b) Sl. No / Certificate No", "", "only for a social or group scheme"),
        _f(a, "c) Company / TPA ID No", "", "printed on your health card"),
        _f(a, "d) Name (surname, first name, middle name)", holder.get("name"), told),
        _f(a, "e) Address", holder.get("address"), told),
        _f(a, "City", holder.get("city"), told),
        _f(a, "State", holder.get("state"), told),
        _f(a, "Pin Code", holder.get("pin"), told),
        _f(a, "Phone No", holder.get("phone"), told),
        _f(a, "Email ID", holder.get("email"), told),
    ]

    b = "B. Details of insurance history"
    other = holder.get("other_insurance")
    out += [
        _f(b, "a) Currently covered by any other Mediclaim / Health Insurance",
           {True: "Yes", False: "No"}.get(other, ""), told),
        _f(b, "b) Date of commencement of first Insurance without break",
           _ddmmyy(pp.continuous_since.value) if pp.continuous_since.given else "",
           pp.continuous_since.label if pp.continuous_since.given else "on your schedule"),
        _f(b, "c) If yes, company name / Policy No / Sum Insured", "",
           "only if another policy covers you"),
        _f(b, "d) Hospitalized in the last four years since inception of the "
              "contract? Date and diagnosis", "", BLANK),
        _f(b, "e) Previously covered by any other Mediclaim / Health insurance", "", BLANK),
        _f(b, "f) If yes, Company Name", "", BLANK),
    ]

    c = "C. Details of insured person hospitalized"
    age = bill.member_age if bill.member_age is not None else patient.get("age")
    out += [
        _f(c, "a) Name (surname, first name, middle name)", patient.get("name"), told),
        _f(c, "b) Gender", patient.get("gender"), told),
        _f(c, "c) Age", f"{age} years" if age not in (None, "") else "", told),
        _f(c, "d) Date of Birth", patient.get("dob"), told),
        _f(c, "e) Relationship to Primary insured", patient.get("relationship"), told),
        _f(c, "f) Occupation", patient.get("occupation"), told),
        _f(c, "g) Address (if different from above)", patient.get("address"), told),
        # h) and i) are on the printed form and in its guidance (Annexure 30,
        # TPA Master Circular 2020, pp. 84-85); added after the field-by-field
        # check of 16 November 2026.
        _f(c, "h) Phone No", patient.get("phone"), told),
        _f(c, "i) E-mail ID", patient.get("email"), told),
    ]

    d = "D. Details of hospitalization"
    reason = "Injury" if bill.is_accident else (
        "Maternity" if any(k in bill.diagnosis.lower()
                           for k in ("maternity", "delivery", "caesarean")) else "")
    out += [
        _f(d, "a) Name of Hospital where Admitted", hospital.get("name"), told),
        _f(d, "b) Room Category occupied (Day care / Single occupancy / Twin "
              "sharing / 3 or more beds per room)", hospital.get("room_category"), told),
        _f(d, "c) Hospitalization due to (Injury / Illness / Maternity)", reason,
           "from what you told us about the admission" if reason else
           "tick Illness unless it was an injury or maternity"),
        _f(d, "d) Date of Injury / Date Disease first detected / Date of Delivery",
           patient.get("first_detected"), told),
        _f(d, "e) Date of Admission", _ddmmyy(bill.admission_date), "your confirmed bill"),
        _f(d, "f) Time", "", "on the discharge summary"),
        _f(d, "g) Date of Discharge", _ddmmyy(bill.discharge_date), "your confirmed bill"),
        _f(d, "h) Time", "", "on the discharge summary"),
        _f(d, "i) If Injury give cause; medico legal; reported to police; MLC "
              "report and FIR attached", "", "only for an injury"),
        _f(d, "j) System of Medicine", hospital.get("system_of_medicine"), told),
    ]

    e = "E. Details of claim"
    gross = audit["bill"]["gross"]
    pre, post = who.get("pre_hospitalisation"), who.get("post_hospitalisation")
    total = ""
    if pre is not None and post is not None:
        total = _whole(gross + float(pre) + float(post))
    out += [
        _f(e, "a) i. Pre-hospitalization Expenses (Rs)",
           _whole(pre) if pre is not None else "", told if pre is not None else
           "add your bills from before admission, if any"),
        _f(e, "a) ii. Hospitalization Expenses (Rs)", _whole(gross),
           "the total of your confirmed bill"),
        _f(e, "a) iii. Post-hospitalization Expenses (Rs)",
           _whole(post) if post is not None else "", told if post is not None else
           "add your bills from after discharge, if any"),
        _f(e, "a) iv. Health-Check up Cost (Rs)", "", BLANK),
        _f(e, "a) v. Ambulance Charges (Rs)", "", "if not already on the hospital bill"),
        _f(e, "a) vi. Others (code) (Rs)", "", BLANK),
        _f(e, "a) Total (Rs)", total,
           "hospitalisation plus the pre- and post-hospitalisation amounts you gave"
           if total else "total it once the pre- and post-hospitalisation lines are in"),
        _f(e, "a) vii. Pre-hospitalization period (days)", "", BLANK),
        _f(e, "a) viii. Post-hospitalization period (days)", "", BLANK),
        _f(e, "b) Claim for Domiciliary Hospitalization", "No" if gross else "",
           "this is a hospital bill"),
        _f(e, "c) Details of Lump sum / cash benefit claimed", "",
           "only if your policy has a cash benefit"),
    ]

    f = "F. Details of bills enclosed"
    out += [
        _f(f, "1. Hospital Main Bill: Bill No", hospital.get("bill_no"), told),
        _f(f, "1. Hospital Main Bill: Date", hospital.get("bill_date"), told),
        _f(f, "1. Hospital Main Bill: Issued by", hospital.get("name"), told),
        _f(f, "1. Hospital Main Bill: Amount (Rs)", _whole(gross),
           "the total of your confirmed bill"),
        _f(f, "2. Pre-hospitalization Bills: Nos / Amount", "", BLANK),
        _f(f, "3. Post-hospitalization Bills: Nos / Amount", "", BLANK),
        _f(f, "4. Pharmacy Bills", "", "only pharmacy bills not on the main bill"),
    ]

    g = "G. Details of primary insured's bank account"
    never = "we do not ask for bank details; write these yourself"
    out += [_f(g, label, "", never) for label in (
        "a) PAN", "b) Account Number", "c) Bank Name and Branch",
        "d) Cheque / DD Payable details", "e) IFSC Code")]

    h = "H. Declaration by the insured"
    out += [
        _f(h, "Declaration", DECLARATION, "the form's own wording; read it before signing"),
        _f(h, "Date", "", "the day you sign"),
        _f(h, "Place", "", BLANK),
        _f(h, "Signature of the Insured", "", "sign the printed form"),
    ]
    return out


def build_checklist(bill: Bill, audit: dict, held: list[str]) -> list[dict]:
    """The form's own thirteen items, then what this claim adds."""
    have = {h.strip().lower() for h in held}
    heads = {r["head"] for r in audit["bill"]["lines"]}
    rows = []
    for item in FORM_CHECKLIST:
        needed, why = True, "on the form's own check list"
        if item == "Pharmacy Bill":
            needed = "pharmacy" in heads
            why = ("your bill has pharmacy charges" if needed else
                   "your bill shows no pharmacy charges")
        elif item == "Operation Theatre Notes":
            needed = bool(heads & {"ot", "procedure"})
            why = ("your bill has theatre or procedure charges" if needed else
                   "your bill shows no theatre charges")
        elif item == "Investigation Reports (Including CT / MRI / USG / HPE)":
            needed = "investigation" in heads
            why = ("your bill has investigation charges" if needed else
                   "your bill shows no investigation charges")
        elif item in ("ECG", "Others", "Copy of the claim intimation, if any"):
            needed, why = False, "only if it applies to you"
        rows.append({"item": item, "from_form": True, "needed": needed, "why": why,
                     "you_have_it": item.lower() in have})
    extra = []
    if "implant" in heads:
        extra.append(("Implant invoice and sticker (the label from the implant's box)",
                      "your bill has an implant; insurers ask for the invoice"))
    if bill.is_accident:
        extra.append(("MLC report and police FIR",
                      "Part A asks whether they are attached for an injury"))
    if bill.for_declared_condition:
        extra.append(("Earlier treatment records for the declared condition",
                      "a pre-existing condition claim turns on documented history"))
    extra += [
        ("Photo identity proof of the patient", "insurers ask for it with every claim"),
        ("A cancelled cheque or bank passbook copy",
         "Section G takes bank details for the payment"),
        ("Copies of everything, kept by you",
         "originals go to the insurer; an appeal needs your own set"),
    ]
    for item, why in extra:
        rows.append({"item": item, "from_form": False, "needed": True, "why": why,
                     "you_have_it": item.lower() in have})
    return rows


def build_cover_letter(pp: PersonalPolicy, bill: Bill, audit: dict, who: dict,
                       checklist: list[dict], today: date) -> str:
    """A template letter. Every amount in it is a field of the audit."""
    holder = (who.get("policyholder") or {}).get("name") or "[your name]"
    patient = (who.get("patient") or {}).get("name") or "[patient's name]"
    hospital = (who.get("hospital") or {}).get("name") or "[hospital's name]"
    policy_no = pp.policy_number.value if pp.policy_number.given else "[policy number]"
    enclosed = [c["item"] for c in checklist if c["you_have_it"]]
    st = SOURCES["settlement_time"]
    lines = [
        f"Date: {today.day} {today.strftime('%B %Y')}", "",
        "To",
        "The Claims Department",
        f"{audit['policy']['insurer'].replace('_', ' ').title()}", "",
        f"Subject: Reimbursement claim under policy {policy_no}", "",
        "Dear Sir or Madam,", "",
        f"I am submitting a reimbursement claim for the hospitalisation of {patient} "
        f"at {hospital}, from {bill.admission_date.day} "
        f"{bill.admission_date.strftime('%B %Y')} to {bill.discharge_date.day} "
        f"{bill.discharge_date.strftime('%B %Y')}, for {bill.diagnosis}.", "",
        f"The hospital's final bill is Rs {inr(audit['bill']['gross'])}. The "
        f"completed Claim Form Part A is enclosed. The hospital will provide Part B.", "",
    ]
    if enclosed:
        lines += ["Enclosed:"] + [f"  {i + 1}. {item}" for i, item in enumerate(enclosed)] + [""]
    else:
        lines += ["Enclosed: [list the documents you are sending]", ""]
    lines += [
        "I request that the claim be settled within the time the Authority has "
        f"laid down. The {st['document']} ({st['reference']}) states: "
        f"\"{st['quote']}\"", "",
        "If any amount is disallowed, please give the reason for each deduction "
        "with the policy clause relied on. The same circular states: "
        f"\"{st['quote_reasons']}\"", "",
        "Please acknowledge receipt of this claim and its enclosures.", "",
        "Yours faithfully,", "",
        holder,
        f"Policy number: {policy_no}",
    ]
    return "\n".join(lines)


def build_pack(pp: PersonalPolicy, bill: Bill, audit: dict, who: dict,
               held: list[str], today: date) -> dict:
    form = build_form(pp, bill, audit, who)
    checklist = build_checklist(bill, audit, held)
    return {
        "source": SOURCES["claim_form"],
        "form": form,
        "filled_count": sum(1 for f in form if not f["blank"]),
        "blank_count": sum(1 for f in form if f["blank"]),
        "checklist": checklist,
        "missing_documents": [c["item"] for c in checklist
                              if c["needed"] and not c["you_have_it"]],
        "cover_letter": build_cover_letter(pp, bill, audit, who, checklist, today),
        "cover_letter_source": SOURCES["settlement_time"],
        "expected": {"bill": audit["bill"]["gross"],
                     "policy_should_pay": audit["policy_should_pay"],
                     "you_bear": audit["you_bear"],
                     "note": "What your policy's clauses, as parsed, would pay on "
                             "this bill. The claim form asks for the full bill "
                             "amount, not this figure."},
        "offer_appeal": audit.get("offer_appeal", False),
        "written_by": "a template; no language model wrote any part of this pack",
    }
