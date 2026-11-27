"""V0 — pre-admission estimate.

Before admission, answer the question a policyholder actually has: *if I go in
for this, what will the policy pay and what will I pay?*

Two design decisions, both load-bearing.

**The estimate is built from published rates, not invented.** Procedure costs
come from the CGHS and PMJAY schedules already in `data/reference/`, and every
response says which schedule and which year. A made-up cost would produce a
confident, wrong rupee figure, which is exactly what this project exists not to
do.

**The headline output is the room choice.** For most claims the largest
avoidable loss is not the room charge but the proportionate deduction a room
upgrade triggers across the whole bill, and that is knowable *before*
admission. The endpoint therefore prices every room option and names the
cheapest total cost to the patient, which is usually not the cheapest room.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from .adjudication import BadRequest, run

ROOT = Path(__file__).resolve().parents[3]
REFERENCE = ROOT / "data" / "reference"

#: City tier multipliers applied to a schedule rate.
#:
#: These are an ASSUMPTION, not a published schedule, and the response labels
#: them as such. CGHS publishes separate city rate lists rather than a
#: multiplier, and PMJAY varies by state; a single national multiplier is a
#: simplification a user can override.
#: A rupee amount inside arbitrary text: an optional sign, digits with Indian
#: or Western grouping, and an optional decimal part. Matched rather than
#: carved out, so punctuation around the number cannot leak into it.
MONEY_RE = re.compile(r"(?P<sign>[-−])?\s*(?P<num>\d[\d,]*(?:\.\d+)?)")

TIER_MULTIPLIER = {"metro": Decimal("1.25"), "tier1": Decimal("1.00"),
                   "tier2": Decimal("0.85"), "tier3": Decimal("0.75")}

#: How a hospital bill divides, as a share of the procedure cost. Derived from
#: the synthetic bill generator's own distribution, which was built to match
#: the structure of the award corpus's itemised bills.
BILL_SHAPE = [
    ("doctor", Decimal("0.26"), "Surgeon and anaesthetist fees"),
    ("ot", Decimal("0.17"), "Operation theatre"),
    ("investigation", Decimal("0.11"), "Investigations and imaging"),
    ("nursing", Decimal("0.07"), "Nursing charges"),
    ("pharmacy", Decimal("0.19"), "Pharmacy and consumables"),
    ("implant", Decimal("0.14"), "Implants and devices"),
    ("consumables", Decimal("0.06"), "Disposables"),
]

#: Room options offered, as a multiple of the policy's eligible rate. The point
#: of showing these together is that the cheapest room is not always the
#: cheapest outcome, and the most expensive is almost never worth it.
ROOM_OPTIONS = [
    ("General ward", Decimal("0.5")),
    ("Shared room", Decimal("0.8")),
    ("At your entitlement", Decimal("1.0")),
    ("One category up", Decimal("2.0")),
    ("Deluxe / suite", Decimal("3.0")),
]


@dataclass(frozen=True)
class Procedure:
    code: str
    name: str
    cost: Decimal
    source: str
    year: str


@lru_cache(maxsize=1)
def procedures() -> list[Procedure]:
    """Read the published schedules once.

    Only rows with a parseable name and rate are kept, and the source file is
    carried through, so a user can check any figure against the original.
    """
    out: list[Procedure] = []
    for path, source, year in (
            (REFERENCE / "pmjay__HBP-2.0-Package-master.csv",
             "PMJAY HBP 2.0 package master", "2022"),
            (REFERENCE / "cghs__New_CGHS_rate_list_2020.csv",
             "CGHS rate list (NABH)", "2020")):
        if not path.exists():
            continue
        with path.open(encoding="utf-8", errors="ignore", newline="") as fh:
            for row in csv.DictReader(fh):
                # Column names taken from the files themselves, not guessed:
                # PMJAY is code,specialty,procedure,rate,page,source and CGHS
                # is serial,procedure,rate,rate_secondary,source,page.
                name = _first(row, ("procedure", "procedure_name", "name"))
                rate = _first(row, ("rate", "package_rate", "amount"))
                code = _first(row, ("code", "serial", "package_code")) or ""
                specialty = _first(row, ("specialty",)) or ""
                value = _money(rate)
                if not name or value is None or value <= 0:
                    continue
                label = " ".join(str(name).split())[:120]
                if specialty:
                    label = f"{label} ({str(specialty).strip()})"
                out.append(Procedure(code=str(code).strip(), name=label,
                                     cost=value, source=source, year=year))
    return out


def _first(row: dict, keys: tuple[str, ...]) -> str | None:
    for k in keys:
        if k in row and str(row[k]).strip():
            return row[k]
    return None


def _money(raw) -> Decimal | None:
    """Parse a rupee figure out of text that may surround it.

    Stripping every non-digit was wrong twice over. It turned "-5" into 5, so a
    negative cost silently became positive and passed validation. And it turned
    "Rs. 1,23,456" into ".123456", because the full stop in "Rs." survived as a
    decimal point and the figure came out six orders of magnitude low.

    So the number is *matched*, not carved out of the surrounding text, and the
    sign is read rather than discarded.
    """
    if raw is None:
        return None
    text = str(raw).strip()
    m = MONEY_RE.search(text)
    if not m:
        return None
    body = m.group("num").replace(",", "")
    if not body or body == ".":
        return None
    try:
        value = Decimal(body)
    except Exception:                                            # noqa: BLE001
        return None
    return -value if m.group("sign") else value


def search(query: str, limit: int = 20) -> list[dict]:
    """Substring search over the published schedules. No fuzzy matching: a
    near-miss here becomes a wrong cost estimate."""
    q = query.strip().lower()
    if len(q) < 2:
        raise BadRequest("query: at least two characters")
    # The schedules repeat a procedure across pages and variants, so dedupe on
    # (name, cost): five identical "Surgery for Pediatric Cataract, Rs 9,200"
    # rows is a worse answer than one.
    seen: set[tuple[str, Decimal]] = set()
    hits: list[Procedure] = []
    for p in procedures():
        if q not in p.name.lower():
            continue
        key = (p.name.lower(), p.cost)
        if key in seen:
            continue
        seen.add(key)
        hits.append(p)
    hits.sort(key=lambda p: (len(p.name), p.name))
    return [{"code": p.code, "name": p.name, "cost": float(p.cost),
             "source": p.source, "year": p.year} for p in hits[:limit]]


def find_procedure(source: str, code: str, name: str) -> Procedure | None:
    """The schedule row a picked procedure came from, or None.

    Matched on all three of source, code and the displayed name, exactly, so
    the rate used is the published one and never a figure the browser sent.
    """
    source, code, name = (str(x or "").strip() for x in (source, code, name))
    for p in procedures():
        if p.source == source and p.code == code and p.name == name:
            return p
    return None


def build_expected_bill(cost: Decimal, room_rate: Decimal, days: int
                        ) -> list[dict]:
    """An itemised bill for a procedure of this cost, at this room rate."""
    lines = [{"description": f"Room rent ({days} day(s))", "head": "room",
              "amount": float(room_rate * days)}]
    for head, share, label in BILL_SHAPE:
        amount = (cost * share).quantize(Decimal("1"))
        if amount > 0:
            lines.append({"description": label, "head": head,
                          "amount": float(amount)})
    return lines


def estimate(payload: dict) -> dict:
    """Price every room option against one policy and one procedure."""
    policy = payload.get("policy") or {}
    if not policy.get("sum_insured"):
        raise BadRequest("policy.sum_insured is required")

    cost = _money(payload.get("procedure_cost"))
    name = str(payload.get("procedure_name") or "").strip()
    source = str(payload.get("procedure_source") or "").strip()
    if cost is None or cost <= 0:
        raise BadRequest("procedure_cost: a positive amount is required")

    days = payload.get("days", 4)
    if not isinstance(days, int) or not 1 <= days <= 60:
        raise BadRequest("days: a whole number between 1 and 60")

    tier = str(payload.get("city_tier") or "tier1").lower()
    if tier not in TIER_MULTIPLIER:
        raise BadRequest(f"city_tier: one of {sorted(TIER_MULTIPLIER)}")
    adjusted = (cost * TIER_MULTIPLIER[tier]).quantize(Decimal("1"))

    si = Decimal(str(policy["sum_insured"]))
    cap_pct = Decimal(str(policy.get("room_cap_pct", 1)))
    eligible = (si * cap_pct / 100).quantize(Decimal("1"))

    admission = payload.get("admission_date") or "2024-06-10"
    options = []
    for label, multiple in ROOM_OPTIONS:
        room_rate = (eligible * multiple).quantize(Decimal("1"))
        lines = build_expected_bill(adjusted, room_rate, days)
        claim = {
            "admission_date": admission,
            "discharge_date": _plus_days(admission, days),
            "diagnosis": name or "Planned procedure",
            "is_pre_existing": bool(payload.get("is_pre_existing")),
            "is_icu": False,
            "room_occupied": label,
            "room_charged_per_day": float(room_rate),
            "lines": lines,
        }
        result = run({"policy": policy, "claim": claim})
        options.append({
            "room": label,
            "room_rate_per_day": float(room_rate),
            "multiple_of_entitlement": float(multiple),
            "bill": result["gross"],
            "policy_pays": result["payable"],
            "you_pay": result["gross"] - result["payable"],
            "steps": result["steps"],
            "within_entitlement": multiple <= 1,
            "proportionate_deduction": next(
                (s["amount"] for s in result["steps"]
                 if "proportionate" in s["label"].lower()), 0.0),
        })

    cheapest = min(options, key=lambda o: o["you_pay"])
    at_entitlement = next(o for o in options if o["multiple_of_entitlement"] == 1.0)
    one_up = next((o for o in options if o["multiple_of_entitlement"] == 2.0), None)

    return {
        "procedure": {"name": name or "Planned procedure",
                      "base_cost": float(cost),
                      "city_tier": tier,
                      "tier_multiplier": float(TIER_MULTIPLIER[tier]),
                      "adjusted_cost": float(adjusted),
                      "source": source or "entered by hand",
                      "days": days},
        "policy": {"sum_insured": float(si),
                   "eligible_room_per_day": float(eligible),
                   "room_cap_pct": float(cap_pct)},
        "options": options,
        "best_for_you": cheapest["room"],
        "upgrade_cost": (
            round(one_up["you_pay"] - at_entitlement["you_pay"], 2)
            if one_up else None),
        "assumptions": [
            f"Procedure cost from {source or 'your own figure'}"
            + (f" ({payload.get('procedure_year')})"
               if payload.get("procedure_year") else "")
            + ". Hospitals are not bound by these schedules and may charge more.",
            f"City tier '{tier}' multiplies the schedule rate by "
            f"{TIER_MULTIPLIER[tier]}. This multiplier is our assumption, not a "
            f"published figure; CGHS publishes separate city lists.",
            "The bill is split across heads using the proportions in the "
            "synthetic bill generator, which were built to match the itemised "
            "bills in the award corpus. A real bill will differ line by line.",
            f"A {days}-day stay is assumed.",
            "Pre- and post-hospitalisation expenses are not included.",
        ],
        "disclaimer": (
            "An estimate, not a quotation. It shows how this policy's clauses "
            "would apply to a bill of this size and shape. Your hospital's "
            "actual bill decides the real figure."),
    }


def _plus_days(iso: str, days: int) -> str:
    from datetime import date, timedelta
    y, m, d = (int(x) for x in iso.split("-"))
    return (date(y, m, d) + timedelta(days=days)).isoformat()
