"""IRDAI standard exclusions, Excl01 to Excl18.

Source: Guidelines on Standardization of Exclusions in Health Insurance
Contracts, IRDAI/HLT/REG/CIR/177/09/2019, effective 1 October 2019 for new
products and 1 April 2021 for existing ones.

The range is Excl01 to Excl18. Earlier project documents said Excl01 to
Excl30; that is wrong and the architecture document needs correcting.

Every IRDAI-compliant health wording must reproduce these titles and codes
verbatim, which makes them a reliable anchor for clause matching: finding
"Excl04" in a wording tells you the clause boundaries without any model.

Codes and titles below are hand-keyed and are the load-bearing part. The
``summary`` text is a paraphrase for retrieval and prompting, not the
operative wording; ``verified`` tracks whether an entry has been checked
character-for-character against the circular PDF.
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class StandardExclusion:
    code: str
    title: str
    summary: str
    kind: str          # waiting_period | permanent_exclusion | conditional
    default_months: int | None = None
    verified: bool = False


STANDARD_EXCLUSIONS: tuple[StandardExclusion, ...] = (
    StandardExclusion(
        "Excl01", "Pre-Existing Diseases",
        "Expenses related to the treatment of a pre-existing disease and its direct "
        "complications are excluded until the expiry of the stated waiting period, "
        "counted from the first policy inception. Maximum permitted is 48 months; "
        "many products now use 36 or 24.",
        "waiting_period", 48,
    ),
    StandardExclusion(
        "Excl02", "Specified disease/procedure waiting period",
        "Expenses related to the treatment of listed conditions and surgeries are "
        "excluded until the expiry of the stated waiting period, commonly 24 months. "
        "The list is product-specific and typically covers cataract, hernia, "
        "hysterectomy, joint replacement, piles, stones and similar.",
        "waiting_period", 24,
    ),
    StandardExclusion(
        "Excl03", "30-day waiting period",
        "Expenses for any illness contracted within 30 days of the first policy "
        "commencement date are excluded, other than those arising from accident. "
        "Not applicable on renewal or for continuous coverage.",
        "waiting_period", 1,
    ),
    StandardExclusion(
        "Excl04", "Investigation and Evaluation",
        "Admission solely for diagnostic and evaluation purposes, and any diagnostic "
        "expense not incidental to the current diagnosis and treatment, are excluded. "
        "This is a very common denial ground for short admissions.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl05", "Rest Cure, rehabilitation and respite care",
        "Admission primarily for enforced bed rest, custodial or respite care, "
        "assistance with activities of daily living, or non-skilled nursing.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl06", "Obesity/Weight Control",
        "Bariatric and weight-control treatment is excluded unless the wording's "
        "conditions are all met, typically BMI above 40, or above 35 with a listed "
        "comorbidity, plus surgeon certification and age above 18.",
        "conditional",
    ),
    StandardExclusion(
        "Excl07", "Change-of-Gender treatments",
        "Expenses for any treatment, including surgery, to change the "
        "characteristics of the body to those of the opposite sex.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl08", "Cosmetic or plastic surgery",
        "Excluded unless required as part of medically necessary treatment to remove "
        "a direct result of accident, cancer or burns, and certified by the "
        "attending medical practitioner.",
        "conditional",
    ),
    StandardExclusion(
        "Excl09", "Hazardous or Adventure sports",
        "Expenses from participation as a professional in hazardous or adventure "
        "sports, including but not limited to para-jumping, rock climbing, "
        "mountaineering, rafting, motor racing, horse racing, scuba diving, "
        "hand gliding, sky diving and deep-sea diving.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl10", "Breach of law",
        "Expenses for treatment of any condition arising from the insured committing "
        "or attempting to commit a breach of law with criminal intent.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl11", "Excluded Providers",
        "Treatment at hospitals or by practitioners the insurer has expressly "
        "excluded and published on its website. Emergency care is payable, but only "
        "up to stabilisation.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl12", "Alcoholism, drug or substance abuse",
        "Treatment for alcoholism, drug or substance abuse, any addictive condition, "
        "and their consequences.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl13", "Treatments in establishments not covered",
        "Treatment received in health hydros, nature cure clinics, spas or similar "
        "establishments, or in a private bed registered as a nursing home attached "
        "to such, or where admission is arranged wholly or partly for domestic "
        "reasons.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl14", "Dietary supplements and substances",
        "Dietary supplements and substances purchasable without prescription, "
        "including but not limited to vitamins, minerals and organic substances, "
        "unless prescribed as part of hospitalisation or day care treatment.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl15", "Refractive Error",
        "Correction of eyesight due to refractive error of less than 7.5 dioptres.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl16", "Unproven Treatments",
        "Treatments, procedures and supplies lacking significant medical "
        "documentation to support their effectiveness.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl17", "Sterility and Infertility",
        "Expenses related to sterilisation, assisted reproduction services including "
        "IVF and ZIFT, gestational surrogacy and reversal of sterilisation.",
        "permanent_exclusion",
    ),
    StandardExclusion(
        "Excl18", "Maternity",
        "Medical treatment expenses traceable to childbirth including caesarean "
        "section, and expenses towards lawful medical termination of pregnancy. "
        "Ectopic pregnancy is not excluded under this code.",
        "permanent_exclusion",
    ),
)

BY_CODE: dict[str, StandardExclusion] = {e.code: e for e in STANDARD_EXCLUSIONS}

assert len(STANDARD_EXCLUSIONS) == 18, "IRDAI defines exactly 18 standard exclusions"


def to_csv(path: Path) -> Path:
    """Emit the table as CSV for the reference-data directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["code", "title", "summary", "kind", "default_months", "verified"]
        )
        writer.writeheader()
        for exc in STANDARD_EXCLUSIONS:
            writer.writerow(asdict(exc))
    return path


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[3]
    out = to_csv(root / "data" / "reference" / "irdai_standard_exclusions.csv")
    print(f"wrote {len(STANDARD_EXCLUSIONS)} standard exclusions -> {out}")
