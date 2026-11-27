"""IRDAI list of non-payable / optional items.

Source: Master Circular on Standardization of Health Insurance Products,
IRDAI/HLT/REG/CIR/193/07/2020 (22 July 2020), Section 1, Annexure I, pp. 26-30
of 155. That circular is listed as superseded in Annexure-6 (item 1) of the
Master Circular on Health Insurance Business, IRDAI/HLT/CIR/PRO/84/5/2024,
which carries no list of its own (checked 27 Nov 2026; see
``docs/REGULATORY_FINDINGS.md``). The annexure is split into four lists
totalling 145 items here:

    List I    67  items not payable at all ("optional items"). The circular
                  has 68: item 67, "AMBULANCE", is applied by the engine
                  (``bima.engine.ambulance``) on the ambulance billing head,
                  together with the policy's own ambulance benefit, and is
                  deliberately not added here, because the synthetic bill
                  generator samples from this table and every generated bill
                  would change.
    List II   37  items that are part of the room charge and so not billable
                  separately
    List III  23  items that are part of the procedure/operation charge
    List IV   18  items that are part of the treatment cost

The list structure is what makes it useful. When a hospital bills gloves
separately, the deduction is not "gloves are excluded" but "gloves are already
inside the room charge you also billed", and the engine's explanation should
say so. That distinction is why ``NonPayableList`` is modelled rather than
flattening everything into one exclusion set.

STATUS: all 145 items are transcribed and the per-list counts match the
circular's 67/37/23/18 split, which is a useful arithmetic check on the
transcription. They are nonetheless marked ``verified=False``: matching counts
proves none are missing, not that every string is character-accurate. A
line-by-line diff against the circular PDF is still owed before any deduction
computed with this table is reported as a result. ``coverage()`` reports the
counts; ``verified`` tracks the stronger claim.
"""
from __future__ import annotations

import csv
import re
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path


class NonPayableList(str, Enum):
    """Which annexure list an item belongs to, and therefore why it is refused."""

    NOT_PAYABLE = "list_i_not_payable"                  # 67 expected
    PART_OF_ROOM_CHARGE = "list_ii_part_of_room_charge"  # 37 expected
    PART_OF_PROCEDURE = "list_iii_part_of_procedure"     # 23 expected
    PART_OF_TREATMENT = "list_iv_part_of_treatment"      # 18 expected


EXPECTED_COUNTS: dict[NonPayableList, int] = {
    NonPayableList.NOT_PAYABLE: 67,
    NonPayableList.PART_OF_ROOM_CHARGE: 37,
    NonPayableList.PART_OF_PROCEDURE: 23,
    NonPayableList.PART_OF_TREATMENT: 18,
}
EXPECTED_TOTAL = 145


@dataclass(frozen=True)
class NonPayableItem:
    name: str
    list_id: NonPayableList
    aliases: tuple[str, ...] = ()
    verified: bool = False

    @property
    def reason(self) -> str:
        return {
            NonPayableList.NOT_PAYABLE:
                "IRDAI Annexure I List I: not payable",
            NonPayableList.PART_OF_ROOM_CHARGE:
                "IRDAI Annexure I List II: already included in the room charge",
            NonPayableList.PART_OF_PROCEDURE:
                "IRDAI Annexure I List III: already included in the procedure charge",
            NonPayableList.PART_OF_TREATMENT:
                "IRDAI Annexure I List IV: already included in the treatment cost",
        }[self.list_id]


def _normalise(text: str) -> str:
    """Lowercase, strip punctuation and collapse whitespace for matching."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


#: Head nouns that a slash alternation distributes over, so that
#: "Admission / registration charges" yields "admission charges" as well as
#: "registration charges".
_HEAD_NOUNS = ("charges", "charge", "equipments", "equipment", "kit", "kits",
               "cost", "costs", "fees", "expenses")

#: Alias fragments too generic to match on. Without this, splitting
#: "Nutrition planning charges - dietician charges" would mint the alias
#: "charges" and every line on the bill would be ruled non-payable.
_ALIAS_STOPLIST = {
    "charges", "charge", "expenses", "cost", "costs", "fees", "equipment",
    "equipments", "services", "service", "material", "materials", "others",
    "other", "misc", "items", "item", "nursing", "hospital", "patient",
    "treatment", "procedure", "medical", "surgical", "solution",
}

#: Single-word modifiers that must not have a head noun distributed onto them.
#: These name a property of the item, not the item, so pairing them with the
#: trailing noun invents a term that means something else entirely.
_BARE_MODIFIERS = {
    "water", "air", "gas", "hot", "cold", "long", "short", "hinged",
    "warm", "dry", "wet", "small", "large", "single", "double",
}


def _expand_aliases(name: str) -> tuple[str, ...]:
    """Derive matchable surface forms from a circular entry.

    Entries are written for a human reading a list, not for string matching:
    they carry parentheticals, slash alternations and comma-joined groups.
    A bill line says "Registration charges", never "Admission / registration
    charges", so the alternation has to be expanded or the item never matches.
    """
    aliases: set[str] = set()

    # Split only the paren-stripped form. Splitting the raw name on "/" or ","
    # cuts through parentheses and mints fragments like "Knee braces (long"
    # and "hinged)" that match nothing and read as bugs in the CSV.
    base = re.sub(r"\([^)]*\)", " ", name)
    base = re.sub(r"\s+", " ", base).strip(" -,")
    if base and base != name:
        aliases.add(base)

    parts = [p.strip(" -,") for p in re.split(r"[/,]| - | or ", base) if p.strip(" -,")]
    if len(parts) > 1:
        # If the final part ends in a head noun, distribute it over the
        # earlier parts: "CPAP / CAPD equipments" -> "CPAP equipments".
        tail_noun = next(
            (n for n in _HEAD_NOUNS if parts[-1].lower().endswith(n)), None
        )
        for part in parts:
            aliases.add(part)
            # Skip bare modifiers. "Nimbus bed or water or air bed charges"
            # would otherwise mint "water charges", which is a real line on
            # some bills and nothing to do with this item.
            if (
                tail_noun
                and not part.lower().endswith(tail_noun)
                and part.lower() not in _BARE_MODIFIERS
            ):
                aliases.add(f"{part} {tail_noun}")

    return tuple(sorted(
        a for a in aliases
        if a.lower() != name.lower()
        and _normalise(a) not in _ALIAS_STOPLIST
        and len(_normalise(a)) >= 6
        and a.count("(") == a.count(")")
    ))


def _items(list_id: NonPayableList, names: str) -> list[NonPayableItem]:
    return [
        NonPayableItem(
            name=line.strip(),
            list_id=list_id,
            aliases=_expand_aliases(line.strip()),
        )
        for line in names.strip().splitlines()
        if line.strip()
    ]


# --- List I: not payable at all -------------------------------------------
_LIST_I = _items(NonPayableList.NOT_PAYABLE, """
Baby food
Baby utility charges
Beauty services
Belts / braces
Buds
Cold pack / hot pack
Carry bags
Email / internet charges
Food charges other than patient's diet provided by hospital
Leggings
Laundry charges
Mineral water
Sanitary pad
Telephone charges
Guest services
Crepe bandage
Diaper of any type
Eyelet collar
Slings
Blood grouping and cross matching of donor's samples
Service charges where nursing charge also charged
Television charges
Surcharges
Attendant charges
Extra diet of patient other than that which forms part of bed charge
Birth certificate
Certificate charges
Courier charges
Conveyance charges
Medical certificate
Medical records
Photocopies charges
Mortuary charges
Walking aids charges
Oxygen cylinder (for usage outside the hospital)
Spacer
Spirometre
Nebulizer kit
Steam inhaler
Armsling
Thermometer
Cervical collar
Splint
Diabetic foot wear
Knee braces (long / short / hinged)
Knee immobilizer / shoulder immobilizer
Lumbo sacral belt
Nimbus bed or water or air bed charges
Ambulance collar
Ambulance equipment
Abdominal binder
Private nurses charges / special nursing charges
Sugar free tablets
Creams, powders, lotions (toileteries are not payable, only prescribed medical pharmaceuticals payable)
ECG electrodes
Gloves
Nebulisation kit
Any kit with no details mentioned (delivery kit, orthokit, recovery kit)
Kidney tray
Mask
Ounce glass
Oxygen mask
Pelvic traction belt
Pan can
Trolly cover
Urometer, urine jug
Vasofix safety
""")

# --- List II: already inside the room charge ------------------------------
_LIST_II = _items(NonPayableList.PART_OF_ROOM_CHARGE, """
Baby charges (unless specified / indicated)
Hand wash
Shoe cover
Caps
Cradle charges
Comb
Eau-de-cologne / room freshener
Foot cover
Gown
Slippers
Tissue paper
Tooth paste
Tooth brush
Bed pan
Face mask
Flexi mask
Hand holder
Sputum cup
Disinfectant lotions
Luxury tax
HVAC
House keeping charges
Air conditioner charges
IM IV injection charges
Clean sheet
Blanket / warmer blanket
Admission kit
Diabetic chart charges
Documentation charges / administrative expenses
Discharge procedure charges
Daily chart charges
Entrance pass / visitors pass charges
Expenses related to prescription on discharge
File opening charges
Incidental expenses / misc. charges (not explained)
Patient identification band / name tag
Pulseoxymeter charges
""")

# --- List III: already inside the procedure charge ------------------------
_LIST_III = _items(NonPayableList.PART_OF_PROCEDURE, """
Hair removal cream
Disposables razors charges (for site preparations)
Eye pad
Eye sheild
Camera cover
DVD, CD charges
Gause soft
Gauze
Ward and theatre booking charges
Arthroscopy and endoscopy instruments
Microscope cover
Surgical blades, harmonic scalpel, shaver
Surgical drill
Eye kit
Eye drape
X-ray film
Boyles apparatus charges
Cotton
Cotton bandage
Surgical tape
Apron
Torniquet
Orthobundle, gynaec bundle
""")

# --- List IV: already inside the treatment cost ---------------------------
_LIST_IV = _items(NonPayableList.PART_OF_TREATMENT, """
Admission / registration charges
Hospitalisation for evaluation / diagnostic purpose
Urine container
Blood reservation charges and ante natal booking charges
Bipap machine
CPAP / CAPD equipments
Infusion pump - cost
Hydrogen peroxide, spirit, disinfectants etc
Nutrition planning charges - dietician charges, diet charges
HIV kit
Antiseptic mouthwash
Lozenges
Mouth paint
Vaccination charges
Alcohol swabs
Scrub solution / sterillium
Glucometer and strips
Urine bag
""")

NON_PAYABLE_ITEMS: tuple[NonPayableItem, ...] = tuple(
    _LIST_I + _LIST_II + _LIST_III + _LIST_IV
)


_INDEX: dict[str, NonPayableItem] = {}
for _item in NON_PAYABLE_ITEMS:
    _INDEX[_normalise(_item.name)] = _item
    for _alias in _item.aliases:
        _INDEX[_normalise(_alias)] = _item

#: Short, distinctive tokens that identify an item inside a longer bill line.
#: Generic words are excluded because a bill line reading "Nursing charges"
#: must not match "Private nurses charges".
_KEYWORDS: list[tuple[str, NonPayableItem]] = sorted(
    (
        (_normalise(name), item)
        for item in NON_PAYABLE_ITEMS
        for name in (item.name, *item.aliases)
        if len(_normalise(name)) >= 6
    ),
    key=lambda pair: -len(pair[0]),
)


#: The same names and keywords with their spaces removed, for lines whose
#: spaces the OCR lost ("Oxygenmaskadult"). Used only when asked for.
_JOINED_INDEX: dict[str, NonPayableItem] = {k.replace(" ", ""): v for k, v in _INDEX.items()}
_JOINED_KEYWORDS: list[tuple[str, NonPayableItem]] = sorted(
    ((k.replace(" ", ""), item) for k, item in _KEYWORDS), key=lambda pair: -len(pair[0]))


def match(description: str, *, joined: bool = False) -> NonPayableItem | None:
    """Match a bill line against the list.

    Exact match first, then longest-substring. Longest-first ordering matters:
    "knee immobilizer / shoulder immobilizer" must win over a shorter entry
    that happens to be contained in it.

    This is a lexical baseline, not the finished classifier. Hospital bills
    abbreviate heavily ("Neb kit", "Disp. syringe") and a fuzzy or learned
    matcher will beat it; the point here is a transparent, auditable default
    that a human can check line by line.

    ``joined=True`` adds a fallback for text read by OCR, which on scans
    drops spaces and glues the serial number on ("20Oxygenmaskadult"): when
    nothing matched, the line and the list are compared with every space
    removed and a leading serial number dropped. B7's scans had 291
    non-payable lines that only this finds. Off by default, so callers that
    read typed text keep exactly the matches they had.
    """
    normalised = _normalise(description)
    if not normalised:
        return None
    if normalised in _INDEX:
        return _INDEX[normalised]
    for keyword, item in _KEYWORDS:
        if keyword in normalised:
            return item
    if joined:
        squeezed = re.sub(r"^\d+", "", normalised.replace(" ", ""))
        if squeezed in _JOINED_INDEX:
            return _JOINED_INDEX[squeezed]
        for keyword, item in _JOINED_KEYWORDS:
            if keyword in squeezed:
                return item
    return None


def coverage() -> dict[str, tuple[int, int]]:
    """How much of each annexure list has actually been transcribed."""
    counts = {lid: 0 for lid in NonPayableList}
    for item in NON_PAYABLE_ITEMS:
        counts[item.list_id] += 1
    return {lid.value: (counts[lid], EXPECTED_COUNTS[lid]) for lid in NonPayableList}


def to_csv(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["name", "list_id", "aliases", "verified"])
        writer.writeheader()
        for item in NON_PAYABLE_ITEMS:
            row = asdict(item)
            row["list_id"] = item.list_id.value
            row["aliases"] = "|".join(item.aliases)
            writer.writerow(row)
    return path


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[3]
    out = to_csv(root / "data" / "reference" / "irdai_non_payable_items.csv")

    print(f"{'list':<36} {'have':>5} {'expected':>9}")
    print("-" * 54)
    total = 0
    for name, (have, expected) in coverage().items():
        total += have
        flag = "" if have == expected else "   <- INCOMPLETE"
        print(f"{name:<36} {have:>5} {expected:>9}{flag}")
    print("-" * 54)
    print(f"{'TOTAL':<36} {total:>5} {EXPECTED_TOTAL:>9}")
    if total < EXPECTED_TOTAL:
        print(f"\n{EXPECTED_TOTAL - total} item(s) still to transcribe from "
              f"IRDAI/HLT/REG/CIR/193/07/2020 Annexure I.")
    print(f"\n-> {out}")
