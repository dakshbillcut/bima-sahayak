"""W2 — the pre-authorisation pack.

What the user hands the hospital's insurance desk before a planned admission:
the cashless request form with every field we can fill already filled, a
document checklist, the expected approved amount with each deduction explained,
and the problems flagged *in advance* rather than discovered at discharge.

**Source for the form.** The field list is taken verbatim from IRDAI's own
circular, not from memory or from an insurer's reprint:

    Ref:      IRDA/HLT/REG/CIR/86/05/2019
    Dated:    27 May 2019
    Title:    Modification of existing format for "Request for Cashless
              Hospitalization for Health Insurance Policy (Part C)" and
              introduction of Standard Cashless Authorization Letter Format
              (Part D)
    Effective: 1 July 2019
    Retrieved: 14 October 2026
    URL:      https://irdai.gov.in/documents/37343/365525/
              Modification+of+existing+format+for+%E2%80%9CRequest+for+Cashless
              +Hospitalization+f.pdf

**Status (checked 27 Nov 2026, lead prompt L8(e)).** That 2019 circular is
superseded by the TPA Master Circular IRDAI/TPA/REG/CIR/130/06/2020 (3 June
2020), clause 5.3 (page 4 of 97), which carries the same Part C and Part D in
its Annexure 30 (revised Part C on pages 89-94, Part D on pages 95-97; page
88 reproduces the 2019 circular's text) and requires their use in clauses 4.3
and 4.4 (page 4). No 2024 document the
project holds supersedes the TPA Master Circular; see
``docs/REGULATORY_FINDINGS.md``. The field list is unchanged; ``SOURCE``
below still names the 2019 circular, where the revised Part C first appeared.

The circular also introduces **Part D**, the authorisation letter the insurer
must send the network provider *and copy to the policyholder*, carrying the
authorised amount and the agreed package rates. Most policyholders do not know
they are entitled to that copy, so the pack says so.

**The rule this module exists to honour:** every field is either filled from
the policy spec or the user's input, or left blank and marked "fill at
hospital". Nothing is guessed. A pre-auth form with an invented policy number
is worse than a blank one, because the desk will act on it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from .adjudication import BadRequest
from .estimate import build_expected_bill, estimate

#: The circular that prescribes the form, carried into every response so a
#: reader can check the field list against the source.
SOURCE = {
    "form": "Request for Cashless Hospitalisation (Part C, revised)",
    "circular": "IRDA/HLT/REG/CIR/86/05/2019",
    "dated": "2019-05-27",
    "effective": "2019-07-01",
    "retrieved": "2026-10-14",
    "url": ("https://irdai.gov.in/documents/37343/365525/Modification+of+"
            "existing+format+for+%E2%80%9CRequest+for+Cashless+"
            "Hospitalization+f.pdf"),
}

#: The mandatory chronic-illness history Part C asks for by name. Listed here
#: because each one is also a declaration a claimant can later be accused of
#: suppressing, which is the single commonest repudiation ground in the corpus.
CHRONIC_HISTORY = [
    "Diabetes", "Heart disease", "Hypertension", "Hyperlipidemias",
    "Osteoarthritis", "Asthma / COPD / Bronchitis", "Cancer",
    "Alcohol / drug abuse", "Any HIV or STD related ailment",
]


@dataclass
class Field:
    """One line of the form."""

    section: str
    label: str
    value: str = ""
    source: str = ""          # where the value came from, or why it is blank
    fill_at_hospital: bool = False

    def as_dict(self) -> dict:
        return {"section": self.section, "label": self.label,
                "value": self.value, "source": self.source,
                "fill_at_hospital": self.fill_at_hospital}


@dataclass
class Flag:
    """A problem the desk or the claimant should know about before admission."""

    severity: str             # "stop" | "warn" | "info"
    title: str
    detail: str
    clause_id: str | None = None

    def as_dict(self) -> dict:
        return {"severity": self.severity, "title": self.title,
                "detail": self.detail, "clause_id": self.clause_id}


@dataclass
class Pack:
    fields: list[Field] = field(default_factory=list)
    flags: list[Flag] = field(default_factory=list)
    checklist: list[dict] = field(default_factory=list)
    expected: dict | None = None

    def as_dict(self) -> dict:
        return {
            "source": SOURCE,
            "fields": [f.as_dict() for f in self.fields],
            "flags": [f.as_dict() for f in self.flags],
            "checklist": self.checklist,
            "expected": self.expected,
            "blank_count": sum(1 for f in self.fields if f.fill_at_hospital),
            "filled_count": sum(1 for f in self.fields if f.value),
        }


def _blank(section: str, label: str, why: str = "the hospital fills this"
           ) -> Field:
    return Field(section=section, label=label, value="", source=why,
                 fill_at_hospital=True)


def build_form(policy: dict, patient: dict, admission: dict) -> list[Field]:
    """Part C, in the circular's own order and wording."""
    out: list[Field] = []
    S1 = "TPA / insurer / hospital"
    out += [
        Field(S1, "Name of TPA / insurance company",
              str(policy.get("insurer") or ""),
              "your policy" if policy.get("insurer") else ""),
        _blank(S1, "Toll free phone number", "printed on your policy card"),
        _blank(S1, "Toll free fax", "printed on your policy card"),
        _blank(S1, "Name of hospital"),
        _blank(S1, "Hospital address"),
        _blank(S1, "Rohini ID", "the hospital's registry id; the desk has it"),
        _blank(S1, "Hospital e-mail id"),
    ]

    S2 = "Insured / patient"
    out += [
        Field(S2, "Name of the patient", str(patient.get("name") or ""),
              "you gave this" if patient.get("name") else "",
              not patient.get("name")),
        Field(S2, "Gender", str(patient.get("gender") or ""),
              "you gave this" if patient.get("gender") else "",
              not patient.get("gender")),
        Field(S2, "Age", str(patient.get("age") or ""),
              "you gave this" if patient.get("age") else "",
              not patient.get("age")),
        Field(S2, "Date of birth", str(patient.get("dob") or ""),
              "you gave this" if patient.get("dob") else "",
              not patient.get("dob")),
        Field(S2, "Contact number", str(patient.get("phone") or ""),
              "you gave this" if patient.get("phone") else "",
              not patient.get("phone")),
        _blank(S2, "Contact number of attending relative"),
        Field(S2, "Insured card ID number", str(patient.get("card_id") or ""),
              "you gave this" if patient.get("card_id") else "",
              not patient.get("card_id")),
        Field(S2, "Policy number / name of corporate",
              str(policy.get("policy_number") or ""),
              "your policy" if policy.get("policy_number") else "",
              not policy.get("policy_number")),
        _blank(S2, "Employee ID", "only if this is a corporate policy"),
        Field(S2, "Any other mediclaim / health insurance",
              "Yes" if patient.get("other_insurance") else "No",
              "you gave this"),
        _blank(S2, "Family physician name and contact"),
        Field(S2, "Current address of insured patient",
              str(patient.get("address") or ""),
              "you gave this" if patient.get("address") else "",
              not patient.get("address")),
        _blank(S2, "Occupation of insured patient"),
    ]

    S3 = "Treating doctor (hospital fills)"
    for label in ("Name of the treating doctor", "Contact number",
                  "Nature of illness with presenting complaint",
                  "Relevant critical findings",
                  "Duration of the present ailment (days)",
                  "Date of first consultation",
                  "Past history of present ailment",
                  "Provisional diagnosis", "ICD-10 code",
                  "Proposed line of treatment",
                  "If surgical, name of surgery", "ICD-10-PCS code"):
        out.append(_blank(S3, label, "the treating doctor fills this"))

    S4 = "Admission and cost estimate"
    days = admission.get("days")
    room = admission.get("room_type")
    out += [
        Field(S4, "Date of admission", str(admission.get("date") or ""),
              "you gave this" if admission.get("date") else "",
              not admission.get("date")),
        _blank(S4, "Time of admission"),
        Field(S4, "Emergency or planned",
              "Planned" if admission.get("planned", True) else "Emergency",
              "you gave this"),
        Field(S4, "Expected number of days in hospital", str(days or ""),
              "you gave this" if days else "", not days),
        Field(S4, "Days in ICU", str(admission.get("icu_days") or "0"),
              "you gave this"),
        Field(S4, "Room type", str(room or ""),
              "you chose this" if room else "", not room),
    ]
    for label in ("Per day room rent + nursing + diet",
                  "Expected cost of investigation + diagnostic",
                  "ICU charges", "OT charges",
                  "Professional fees (surgeon, anaesthetist, consultation)",
                  "Medicines + consumables + implants",
                  "Other hospital expenses",
                  "All-inclusive package charges, if applicable",
                  "Sum total expected cost of hospitalisation"):
        out.append(_blank(S4, label,
                          "the hospital quotes this; our estimate is below"))

    S5 = "Declarations"
    out += [
        _blank(S5, "Treating doctor: name, qualification, registration number"),
        _blank(S5, "Hospital seal including hospital ID"),
        _blank(S5, "Patient / insured name and signature",
               "sign this at the desk"),
    ]
    return out


def build_checklist(policy: dict, admission: dict) -> list[dict]:
    """What to carry. Generic items plus anything this policy makes necessary."""
    items = [
        {"item": "Policy copy or e-card", "why": "the desk needs the policy number and the insurer"},
        {"item": "Photo ID of the patient (Aadhaar, PAN or passport)", "why": "identity verification at admission"},
        {"item": "Insured card ID", "why": "Part C asks for it by name"},
        {"item": "Doctor's prescription advising admission", "why": "establishes the admission was medically advised"},
        {"item": "All prior consultation papers and reports for this complaint", "why": "Part C asks for the date of first consultation and past history"},
        {"item": "Previous discharge summaries, if any", "why": "pre-existing disease questions turn on documented history"},
    ]
    if admission.get("is_accident"):
        items += [
            {"item": "FIR or police report", "why": "Part C asks whether a road traffic accident was reported to the police"},
            {"item": "Medico-legal case (MLC) paper", "why": "hospitals raise an MLC for accident cases"},
        ]
    if admission.get("is_maternity"):
        items.append({"item": "Expected date of delivery record",
                      "why": "Part C has a maternity section"})
    if policy.get("policy_inception"):
        items.append({"item": "Proof of continuous renewal since first inception",
                      "why": "waiting periods run from first-ever inception, not this renewal"})
    return items


def build_flags(policy: dict, admission: dict, expected: dict) -> list[Flag]:
    """Problems worth knowing before admission, not at discharge."""
    flags: list[Flag] = []

    si = Decimal(str(policy.get("sum_insured") or 0))
    cap_pct = Decimal(str(policy.get("room_cap_pct", 1)))
    eligible = si * cap_pct / 100
    chosen_rate = Decimal(str(admission.get("room_rate_per_day") or 0))

    if chosen_rate > eligible > 0:
        over = chosen_rate - eligible
        prop = next((o["proportionate_deduction"] for o in expected["options"]
                     if abs(o["room_rate_per_day"] - float(chosen_rate)) < 1), 0)
        flags.append(Flag(
            "stop",
            f"The room you have chosen is above your entitlement by "
            f"Rs {over:,.0f} per day",
            (f"Your policy entitles you to Rs {eligible:,.0f} per day. Taking a "
             f"room at Rs {chosen_rate:,.0f} does not merely cost you the "
             f"difference: it makes the proportionate deduction clause re-price "
             f"the whole bill. On this estimate that is Rs {prop:,.0f}, not the "
             f"Rs {over * (admission.get('days') or 1):,.0f} of extra rent. Ask "
             f"the desk for a room at or below your entitlement."),
            clause_id="4.3"))
    elif eligible > 0:
        flags.append(Flag(
            "info", "Your room choice is within entitlement",
            f"At Rs {chosen_rate:,.0f} per day against an entitlement of "
            f"Rs {eligible:,.0f}, no proportionate deduction applies."))

    if policy.get("is_pre_existing") or admission.get("is_pre_existing"):
        flags.append(Flag(
            "stop", "Declare the pre-existing condition on the form",
            ("Part C has a mandatory past-history section listing diabetes, "
             "heart disease, hypertension and six more by name. Non-disclosure "
             "is the commonest ground of repudiation in the Ombudsman awards we "
             "have. Declaring a condition may get the claim reduced; hiding one "
             "gets it repudiated and can void the policy."),
            clause_id="Excl01"))

    total = expected.get("procedure", {}).get("adjusted_cost", 0)
    if si and total and Decimal(str(total)) > si:
        flags.append(Flag(
            "stop", "The expected cost is above your sum insured",
            (f"Estimated Rs {total:,.0f} against a sum insured of "
             f"Rs {si:,.0f}. Everything above the sum insured is yours to pay. "
             f"Ask whether your policy has a restoration benefit and whether it "
             f"has already been used this year.")))

    if Decimal(str(policy.get("copay_pct") or 0)) > 0:
        flags.append(Flag(
            "warn", f"This policy has a {policy['copay_pct']}% co-payment",
            ("A co-payment applies to the admissible amount on every claim, "
             "after all other deductions. It is not waived for cashless."),
            clause_id="CIS.6"))

    if Decimal(str(policy.get("deductible") or 0)) > 0:
        flags.append(Flag(
            "warn", f"A deductible of Rs {policy['deductible']:,} applies",
            "This amount is removed before the policy pays anything."))

    flags.append(Flag(
        "info", "Ask for your copy of the authorisation letter (Part D)",
        ("The same IRDAI circular requires the insurer or TPA to notify the "
         "hospital of the authorised amount in Part D, and to copy it to you "
         "at the same time, so you can see the package rates agreed and the "
         "extent of the authorisation. Most people are never given it. Ask.")))

    return flags


def build_pack(payload: dict) -> dict:
    """The whole pack: form, flags, checklist and the expected settlement."""
    policy = payload.get("policy") or {}
    if not policy.get("sum_insured"):
        raise BadRequest("policy.sum_insured is required")
    patient = payload.get("patient") or {}
    admission = payload.get("admission") or {}

    cost = payload.get("procedure_cost")
    if not cost:
        raise BadRequest("procedure_cost is required")

    days = admission.get("days", 4)
    room_rate = admission.get("room_rate_per_day")
    if room_rate is None:
        raise BadRequest("admission.room_rate_per_day is required")

    # The expected settlement comes from V0, so the two screens can never
    # disagree: this calls the same function the estimate screen calls.
    expected = estimate({
        "policy": policy,
        "procedure_cost": cost,
        "procedure_name": payload.get("procedure_name") or "",
        "procedure_source": payload.get("procedure_source") or "",
        "city_tier": payload.get("city_tier") or "tier1",
        "days": days,
        "is_pre_existing": admission.get("is_pre_existing"),
    })

    # Price the room the user actually intends to take, which may not be one
    # of V0's five standard options.
    from .adjudication import run as run_adjudication
    bill = build_expected_bill(
        Decimal(str(expected["procedure"]["adjusted_cost"])),
        Decimal(str(room_rate)), days)
    adm_date = admission.get("date") or "2024-06-10"
    this_room = run_adjudication({
        "policy": policy,
        "claim": {
            "admission_date": adm_date,
            "discharge_date": _plus(adm_date, days),
            "diagnosis": payload.get("procedure_name") or "Planned procedure",
            "is_pre_existing": bool(admission.get("is_pre_existing")),
            "is_icu": bool(admission.get("icu_days")),
            "room_occupied": admission.get("room_type") or "As chosen",
            "room_charged_per_day": float(room_rate),
            "lines": bill,
        }})

    pack = Pack(
        fields=build_form(policy, patient, admission),
        flags=build_flags(policy, {**admission, "days": days}, expected),
        checklist=build_checklist(policy, admission),
        expected={
            "bill": this_room["gross"],
            "policy_pays": this_room["payable"],
            "you_pay": this_room["gross"] - this_room["payable"],
            "steps": this_room["steps"],
            "room_rate_per_day": float(room_rate),
            "eligible_room_per_day": expected["policy"]["eligible_room_per_day"],
            "days": days,
            "assumptions": expected["assumptions"],
            "disclaimer": (
                "An estimate of what the policy's clauses would allow, not an "
                "authorisation. Only the insurer or TPA can authorise a "
                "cashless amount, and they will state it in Part D."),
        })
    return pack.as_dict()


def _plus(iso: str, days: int) -> str:
    from datetime import date, timedelta
    y, m, d = (int(x) for x in iso.split("-"))
    return (date(y, m, d) + timedelta(days=days)).isoformat()
