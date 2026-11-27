"""Synthetic hospital bill generator.

## What this is for, and what it is not for

**It is for:** exercising the claims engine end to end, generating A1 test set
(b) — rule-derived synthetic claims with a known correct answer — and giving
annotators something to practise the guideline on before real bills arrive.

**It is NOT for:** training or evaluating the bill *extraction* model (B3).
A generated bill has no scanner noise, no hospital-specific abbreviations, no
inconsistent column alignment, and no handwriting. A VLM scored on synthetic
bills would report a number that says nothing about real ones. The plan is
right that no annotated hospital bill dataset exists in any country, and
generating one does not change that.

Stated plainly because synthetic data that looks good is the easiest way to
convince yourself a pipeline works when it does not.

## What makes these bills realistic where it matters

Realism is targeted at the *arithmetic and structure* the engine consumes,
not at pixels:

- Charge heads in the proportions Indian bills actually show, with room
  rent driving the proportionate-deduction path.
- Non-payable items drawn from the real IRDAI 145-item list, at the rate they
  appear on real bills (a handful of lines, small amounts, large consequences).
- Room categories priced so that a configurable share of bills *breach* the
  entitlement — that is the case the project exists to explain.
- Per-day room lines rather than one aggregated line, because the engine
  computes proportionate deduction per day.
- Totals that reconcile, so `reconciliation_error` is zero by construction
  and any non-zero value in a test indicates a real bug.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from ..reference.non_payable import NON_PAYABLE_ITEMS
from ..reference.non_payable import match as match_non_payable
from ..schemas.claim import ChargeHead, ClaimInput, ClaimLine

#: Which generator a caller gets by default.
#:
#: * **1** (October): "Oxygen mask adult" is drawn from ``CONSUMABLE_ITEMS``
#:   and billed as a payable consumable, though "Oxygen mask" is item 62 of
#:   List I (not payable) in Annexure I of IRDAI's Master Circular on
#:   Standardization of Health Insurance Products (2024; page 137 of the PDF
#:   in ``data/manual/irdai/regulations/``). Every experiment run before
#:   27 Nov 2026 used it, and every script that reproduces one pins it.
#: * **2**: any generated line the IRDAI matcher finds is flagged
#:   non-payable with the list's reason. The random stream is the same, so a
#:   v2 bill is the v1 bill with corrected flags (and ``non_payable_total``).
GENERATOR_VERSION = 2

#: Procedures with a plausible cost band, drawn from the kinds of admission
#: that dominate Indian health claims.
PROCEDURES: list[tuple[str, int, int, str]] = [
    ("Cataract surgery (phacoemulsification)", 25_000, 55_000, "Cataract right eye"),
    ("Appendicectomy", 45_000, 90_000, "Acute appendicitis"),
    ("Laparoscopic cholecystectomy", 60_000, 130_000, "Cholelithiasis"),
    ("Inguinal hernia repair (mesh)", 50_000, 110_000, "Inguinal hernia"),
    ("Total knee replacement", 180_000, 380_000, "Osteoarthritis knee"),
    ("Coronary angioplasty with stent", 200_000, 450_000, "Coronary artery disease"),
    ("Caesarean section", 55_000, 120_000, "Maternity - caesarean delivery"),
    ("Hysterectomy (abdominal)", 70_000, 150_000, "Fibroid uterus"),
    ("Dialysis (per session package)", 3_000, 8_000, "Chronic kidney disease"),
    ("Dengue - conservative management", 35_000, 85_000, "Dengue fever with thrombocytopenia"),
    ("Pneumonia - conservative management", 40_000, 95_000, "Lobar pneumonia"),
    ("Craniotomy for meningioma", 250_000, 500_000, "Meningioma"),
    ("Septoplasty", 40_000, 80_000, "Deviated nasal septum"),
    ("Piles - stapler haemorrhoidopexy", 45_000, 85_000, "Grade III haemorrhoids"),
    ("Kidney stone - RIRS", 70_000, 140_000, "Renal calculus"),
]

ROOM_CATEGORIES: list[tuple[str, int]] = [
    ("General Ward", 2_000),
    ("Twin Sharing", 4_000),
    ("Single Private AC Room", 6_500),
    ("Deluxe Room", 10_000),
    ("Suite", 18_000),
]

HOSPITALS = [
    ("Apollo Hospitals", "APL"), ("Fortis Healthcare", "FOR"),
    ("Max Super Speciality Hospital", "MAX"), ("Manipal Hospitals", "MAN"),
    ("Narayana Health", "NAR"), ("Kokilaben Dhirubhai Ambani Hospital", "KDA"),
    ("Ruby Hall Clinic", "RHC"), ("Yashoda Hospitals", "YAS"),
    ("Sir Ganga Ram Hospital", "SGR"), ("Lilavati Hospital", "LIL"),
]

INVESTIGATIONS = [
    ("CBC with ESR", 400, 900), ("Liver function test", 800, 1_600),
    ("Kidney function test", 700, 1_500), ("Chest X-ray PA view", 400, 1_200),
    ("ECG", 300, 800), ("2D Echocardiography", 2_000, 4_500),
    ("USG abdomen and pelvis", 1_500, 3_500), ("CT scan abdomen", 5_000, 12_000),
    ("MRI brain with contrast", 8_000, 18_000), ("Histopathology", 2_000, 6_000),
    ("Blood culture and sensitivity", 1_200, 3_000), ("HbA1c", 500, 1_200),
]

PHARMACY_ITEMS = [
    "Inj Monocef 1g", "Inj Pantop 40mg", "Tab Dolo 650", "IV fluids RL 500ml",
    "Inj Emeset 4mg", "Tab Pan 40", "Inj Tramadol", "Syp Grilinctus",
    "Inj Heparin 5000IU", "Tab Ecosprin 75", "Inj Augmentin 1.2g",
]

CONSUMABLE_ITEMS = [
    "Disposable syringe 5ml", "IV cannula 20G", "Surgical dressing pack",
    "Urine collection bag", "Suction catheter", "Oxygen mask adult",
]


@dataclass
class SyntheticBill:
    """A generated bill, plus the facts a grader needs."""

    claim: ClaimInput
    hospital: str
    room_category: str
    room_rate: int
    days: int
    procedure: str
    gross: Decimal
    non_payable_total: Decimal
    #: True when the room taken exceeds a 1%-of-sum-insured entitlement,
    #: which is the case that triggers proportionate deduction.
    breaches_typical_room_cap: bool
    sum_insured: Decimal
    notes: list[str] = field(default_factory=list)

    def as_printed_bill(self) -> str:
        """Render as text, roughly as a hospital would print it."""
        out = [
            f"{self.hospital}",
            f"{'=' * 72}",
            f"Patient: <redacted>            IPD No: {self.claim.claim_id}",
            f"Admission: {self.claim.admission_date}   Discharge: {self.claim.discharge_date}",
            f"Diagnosis: {self.claim.diagnosis}",
            f"Room: {self.room_category} @ {self.room_rate:,}/day x {self.days} days",
            f"{'-' * 72}",
            f"{'Description':<44}{'Head':<14}{'Amount':>12}",
            f"{'-' * 72}",
        ]
        for line in self.claim.lines:
            flag = " *" if line.is_non_payable else "  "
            out.append(f"{line.description[:42]:<44}{line.head.value:<14}"
                       f"{line.amount:>10,.2f}{flag}")
        out += [
            f"{'-' * 72}",
            f"{'GROSS TOTAL':<58}{self.gross:>12,.2f}",
            f"{'of which non-payable (*)':<58}{self.non_payable_total:>12,.2f}",
        ]
        return "\n".join(out)


def _money(rng: random.Random, low: int, high: int, *, round_to: int = 50) -> Decimal:
    value = rng.randint(low, high)
    return Decimal(round(value / round_to) * round_to)


def generate_bill(
    rng: random.Random,
    *,
    sum_insured: Decimal = Decimal("500000"),
    breach_room_cap: bool | None = None,
    include_non_payable: bool = True,
    claim_id: str | None = None,
    version: int = GENERATOR_VERSION,
) -> SyntheticBill:
    """Generate one bill.

    ``breach_room_cap`` forces the room category above or below a 1%-of-SI
    entitlement. Left as None it is chosen at random, which is how the
    population is made rather than the individual case.

    ``version`` is described at ``GENERATOR_VERSION``.
    """
    if version not in (1, 2):
        raise ValueError(f"version must be 1 or 2, got {version!r}")
    hospital, code = rng.choice(HOSPITALS)
    procedure, lo, hi, diagnosis = rng.choice(PROCEDURES)
    days = rng.choice([1, 2, 3, 3, 4, 4, 5, 5, 6, 7, 9, 12])

    entitlement = int(sum_insured / 100)  # the common 1%-of-SI room cap
    if breach_room_cap is None:
        breach_room_cap = rng.random() < 0.45
    affordable = [(n, r) for n, r in ROOM_CATEGORIES
                  if (r > entitlement) == breach_room_cap]
    room_category, room_rate = rng.choice(affordable or ROOM_CATEGORIES)

    lines: list[ClaimLine] = []
    admission = date(2024, 1, 1) + timedelta(days=rng.randint(0, 600))

    # Room, one line per day. The engine computes proportionate deduction
    # per day, so an aggregated line would hide the mechanism being tested.
    for day in range(days):
        lines.append(ClaimLine(
            description=f"Room charges - {room_category} (day {day + 1})",
            head=ChargeHead.ROOM, amount=Decimal(room_rate), qty=Decimal(1),
            rate=Decimal(room_rate), service_date=admission + timedelta(days=day),
        ))

    # Nursing scales with the room category, as it does in practice.
    nursing = Decimal(int(room_rate * 0.25)) * days
    lines.append(ClaimLine(description="Nursing charges", head=ChargeHead.NURSING,
                           amount=nursing))

    procedure_cost = _money(rng, lo, hi, round_to=500)
    lines.append(ClaimLine(description=f"{procedure} - surgeon fees",
                           head=ChargeHead.DOCTOR,
                           amount=(procedure_cost * Decimal("0.45")).quantize(Decimal("1"))))
    lines.append(ClaimLine(description="Anaesthetist charges", head=ChargeHead.DOCTOR,
                           amount=(procedure_cost * Decimal("0.15")).quantize(Decimal("1"))))
    lines.append(ClaimLine(description="Operation theatre charges", head=ChargeHead.OT,
                           amount=(procedure_cost * Decimal("0.25")).quantize(Decimal("1"))))

    for _ in range(rng.randint(2, 6)):
        name, ilo, ihi = rng.choice(INVESTIGATIONS)
        lines.append(ClaimLine(description=name, head=ChargeHead.INVESTIGATION,
                               amount=_money(rng, ilo, ihi, round_to=10)))

    for _ in range(rng.randint(3, 8)):
        lines.append(ClaimLine(
            description=f"Pharmacy - {rng.choice(PHARMACY_ITEMS)}",
            head=ChargeHead.PHARMACY, amount=_money(rng, 150, 3_500, round_to=10)))

    for _ in range(rng.randint(1, 4)):
        lines.append(ClaimLine(
            description=rng.choice(CONSUMABLE_ITEMS),
            head=ChargeHead.CONSUMABLES, amount=_money(rng, 200, 2_500, round_to=10)))

    if "stent" in procedure.lower() or "replacement" in procedure.lower():
        lines.append(ClaimLine(description="Implant - prosthesis", head=ChargeHead.IMPLANT,
                               amount=_money(rng, 40_000, 180_000, round_to=1_000)))

    # Non-payable items, drawn from the real IRDAI list so the engine's
    # matcher is exercised against strings it will actually meet.
    notes: list[str] = []
    non_payable_total = Decimal(0)
    if include_non_payable:
        for item in rng.sample(list(NON_PAYABLE_ITEMS), rng.randint(2, 6)):
            amount = _money(rng, 50, 2_000, round_to=10)
            non_payable_total += amount
            lines.append(ClaimLine(
                description=item.name, head=ChargeHead.OTHER, amount=amount,
                is_non_payable=True, non_payable_reason=item.reason))
        notes.append(f"{len(lines)} lines, non-payable total {non_payable_total}")

    if version >= 2:
        # No line on IRDAI's list is billed as payable. Only "Oxygen mask
        # adult" (a consumable) is caught today; the rule is general so a
        # new item name cannot reintroduce the fault. No random draw here.
        for line in lines:
            hit = None if line.is_non_payable else match_non_payable(line.description)
            if hit:
                line.is_non_payable = True
                line.non_payable_reason = hit.reason
                non_payable_total += line.amount

    for i, line in enumerate(lines):
        line.source_line_item_id = i

    gross = sum((line.amount for line in lines), Decimal(0))
    claim = ClaimInput(
        claim_id=claim_id or f"{code}-{admission:%Y%m}-{rng.randint(1000, 9999)}",
        policy_inception=admission - timedelta(days=rng.randint(40, 2_200)),
        admission_date=admission,
        discharge_date=admission + timedelta(days=days),
        lines=lines,
        room_rate_charged=Decimal(room_rate),
        room_category_occupied=room_category,
        insured_age=rng.randint(19, 82),
        diagnosis=diagnosis,
        is_pre_existing=rng.random() < 0.18,
        is_accident=rng.random() < 0.08,
    )

    return SyntheticBill(
        claim=claim, hospital=hospital, room_category=room_category,
        room_rate=room_rate, days=days, procedure=procedure, gross=gross,
        non_payable_total=non_payable_total,
        breaches_typical_room_cap=room_rate > entitlement,
        sum_insured=sum_insured, notes=notes,
    )


def generate_corpus(
    n: int, *, seed: int = 0, sum_insured_choices: list[int] | None = None,
    version: int = GENERATOR_VERSION,
) -> list[SyntheticBill]:
    """A population of bills, deterministic for a given seed and version."""
    rng = random.Random(seed)
    choices = sum_insured_choices or [300_000, 500_000, 500_000, 750_000,
                                      1_000_000, 1_000_000, 1_500_000]
    return [
        generate_bill(rng, sum_insured=Decimal(rng.choice(choices)), version=version)
        for _ in range(n)
    ]
