"""Bind a policy schedule to a CIS-derived PolicySpec so the engine can run it.

The gap this closes, stated exactly: a CIS is a product *template*. It states
the rules -- room-rent basis, co-pay, waiting periods -- and then says "refer to
your policy schedule" for every per-customer value. ``PolicySpec.is_executable``
is a single test, ``sum_insured is not None``, so one missing field keeps most
extracted specs out of the claims engine.

Insurers do not publish a customer's schedule, and they should not. But they do
publish **specimen** schedules, and the format is what this project actually
needs: with the field layout known, schedules can be synthesised with values we
control, which is both what A1 requires and safer than handling real customer
documents.

Two steps, either runnable alone:

``--derive-layout``
    Read the downloaded specimens and measure which fields a real schedule
    carries. Writes ``data/reference/policy_schedule_layout.json``.

``--bind``
    Emit executable specs by binding the per-customer fields the CIS omitted.
    The bound value is **not** presented as extracted: it carries an Evidence
    span naming itself an assumption, so nothing downstream can mistake a
    chosen sum insured for one the document stated.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.schemas.policy_spec import Money, PolicySpec  # noqa: E402
from bima.schemas.provenance import Evidence, Sourced  # noqa: E402

SPECIMENS = ROOT / "data" / "raw" / "schedules"
SPECS_IN = ROOT / "data" / "processed" / "cis_extracted"
SPECS_OUT = ROOT / "data" / "processed" / "policy_specs_bound"
LAYOUT = ROOT / "data" / "reference" / "policy_schedule_layout.json"

#: The fields a schedule carries and a CIS does not. Patterns are matched
#: against specimen text to measure how standard the layout really is.
SCHEDULE_FIELDS = {
    "schedule_header": r"policy\s*schedule|schedule\s*to\s*(?:the\s*)?polic|"
                       r"certificate\s*of\s*insurance",
    "policy_number": r"policy\s*(?:no|number)|certificate\s*(?:no|number)",
    "insured_name": r"name\s*of\s*(?:the\s*)?(?:insured|life\s*assured|policyholder)|"
                    r"proposer\W{0,2}s?\s*name",
    "sum_insured": r"sum\s*(?:insured|assured)",
    "policy_period": r"policy\s*period|period\s*of\s*insurance|"
                     r"date\s*of\s*commencement|risk\s*commencement",
    "premium": r"premium",
    "nominee": r"nominee",
    "room_rent_entry": r"room\s*(?:rent|category|type)",
    "deductible_entry": r"deductible|co[\s-]*pay",
    "member_table": r"insured\s*(?:person|member)|relationship|date\s*of\s*birth",
}

#: Retail sum-insured options offered across the Indian health market. Used
#: only when no schedule value exists, and recorded as an assumption.
RETAIL_SI_BAND = [300_000, 500_000, 1_000_000, 1_500_000, 2_500_000, 5_000_000]

#: The single SI used when one bound spec per product is wanted rather than a
#: sweep. Five lakh is the modal retail cover.
DEFAULT_SI = 500_000


def derive_layout(limit: int) -> dict:
    """Measure the specimen corpus: which schedule fields are actually standard."""
    import pdfplumber

    pats = {k: re.compile(v, re.I) for k, v in SCHEDULE_FIELDS.items()}
    files = sorted(SPECIMENS.glob("*.pdf"))[:limit]
    hits: Counter[str] = Counter()
    scored = 0
    unreadable = 0
    exemplars: list[tuple[int, str]] = []

    for path in files:
        try:
            with pdfplumber.open(path) as pdf:
                text = "\n".join((p.extract_text() or "") for p in pdf.pages[:6])
        except Exception:  # noqa: BLE001 - one bad PDF must not stop the scan
            unreadable += 1
            continue
        if len(text) < 200:          # scanned, no text layer
            unreadable += 1
            continue
        scored += 1
        found = [k for k, p in pats.items() if p.search(text)]
        for key in found:
            hits[key] += 1
        exemplars.append((len(found), path.name))

    layout = {
        "specimens_seen": len(files),
        "specimens_with_text": scored,
        "unreadable_or_scanned": unreadable,
        "field_frequency": {k: (hits[k] / scored if scored else 0.0)
                            for k in SCHEDULE_FIELDS},
        "field_counts": {k: hits[k] for k in SCHEDULE_FIELDS},
        "best_exemplars": [n for _, n in sorted(exemplars, reverse=True)[:10]],
        "note": ("Derived from published specimen schedules, overwhelmingly "
                 "life-line. Health-specific entries (room rent, deductible) "
                 "are rare here because life schedules carry no such sub-limits "
                 "-- for health those values come from the CIS rules instead."),
    }
    LAYOUT.parent.mkdir(parents=True, exist_ok=True)
    LAYOUT.write_text(json.dumps(layout, indent=2), encoding="utf-8")

    print(f"{scored}/{len(files)} specimens carried a text layer "
          f"({unreadable} scanned or unreadable)\n")
    print(f"  {'schedule field':<22}{'seen':>7}{'rate':>8}")
    print("  " + "-" * 37)
    for key in SCHEDULE_FIELDS:
        rate = hits[key] / scored if scored else 0.0
        print(f"  {key:<22}{hits[key]:>7}{rate:>8.0%}")
    print(f"\n  -> {LAYOUT}")
    return layout


def assumed(value: Decimal, why: str) -> Sourced:
    """A value the engine needs that no document supplied.

    Still carries evidence, because ``Sourced`` requires it -- but the evidence
    names itself an assumption. That is the point: an assumed sum insured must
    never be indistinguishable from an extracted one.
    """
    return Sourced(
        value=Money(amount=value),
        evidence=[Evidence(
            doc_id="assumption:retail-si-band",
            page=1,
            quote=why,
        )],
        confidence=0.0,
        extractor="assumed:policy-schedule-not-available",
    )


def spec_filename(stem: str, sum_insured: int | None) -> str:
    """Name one bound spec so distinct sources can never collide.

    Truncating the stem alone is not enough: CIS filenames from one insurer
    share long prefixes, five of them agreed on the first 60 characters, and
    each silently overwrote the last. Seventy-six writes left seventy-one
    files, with no error — the count was the only symptom. A digest of the
    full stem keeps distinct sources distinct at any name length.
    """
    suffix = "" if sum_insured is None else f"__si{sum_insured // 100_000}L"
    digest = hashlib.sha256(stem.encode()).hexdigest()[:8]
    return f"{stem[:60]}__{digest}{suffix}.json"


def bind(sweep: bool) -> None:
    """Emit executable specs, one per SI option when sweeping."""
    paths = sorted(SPECS_IN.glob("*.json"))
    if not paths:
        print(f"no extracted specs in {SPECS_IN}; run test_cis_extraction.py first")
        return

    SPECS_OUT.mkdir(parents=True, exist_ok=True)
    for stale in SPECS_OUT.glob("*.json"):
        stale.unlink()

    before = after = loaded = written = 0
    rule_complete: list[float] = []

    for path in paths:
        try:
            spec = PolicySpec.model_validate_json(path.read_text(encoding="utf-8"))
        except Exception as err:  # noqa: BLE001
            print(f"  skip {path.name[:54]}: {type(err).__name__}")
            continue
        loaded += 1
        before += int(spec.is_executable)
        rule_complete.append(spec.rule_completeness)

        if spec.is_executable:
            targets: list[int | None] = [None]     # already bound; keep as is
        elif sweep:
            targets = list(RETAIL_SI_BAND)
        else:
            targets = [DEFAULT_SI]

        for si in targets:
            bound = spec.model_copy(deep=True)
            if si is not None:
                bound.sum_insured = assumed(
                    Decimal(si),
                    f"sum insured not stated in the CIS; bound to INR {si:,} "
                    f"from the standard retail band because the policy "
                    f"schedule that would state it is not published",
                )
            after += int(bound.is_executable)
            out = SPECS_OUT / spec_filename(path.stem, si)
            out.write_text(bound.model_dump_json(indent=2), encoding="utf-8")
            written += 1

    if not loaded:
        print("nothing loaded")
        return

    mean_rules = sum(rule_complete) / len(rule_complete)
    print(f"{loaded} CIS-derived specs loaded\n")
    print(f"  {'mean RULE completeness (what the CIS does give)':<52}{mean_rules:>7.0%}")
    print(f"  {'executable BEFORE binding':<52}{before:>4} {before / loaded:>6.0%}")
    print(f"  {'executable AFTER  binding':<52}{after:>4} {after / written:>6.0%}")
    print(f"\n  {written} spec files written"
          + (f" ({len(RETAIL_SI_BAND)} SI variants each)" if sweep else ""))
    print(f"  -> {SPECS_OUT}")
    print("\n  Every bound sum insured carries "
          "extractor='assumed:policy-schedule-not-available'\n"
          "  and confidence 0.0, so no downstream consumer can mistake it for\n"
          "  a value a document actually stated.")


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--derive-layout", action="store_true")
    ap.add_argument("--bind", action="store_true")
    ap.add_argument("--sweep", action="store_true",
                    help="emit one spec per sum-insured option, not just the default")
    ap.add_argument("--limit", type=int, default=120,
                    help="specimens to read when deriving the layout")
    args = ap.parse_args()

    if not (args.derive_layout or args.bind):
        args.derive_layout = args.bind = True

    if args.derive_layout:
        print("== schedule layout, measured on published specimens ==")
        derive_layout(args.limit)
        print()
    if args.bind:
        print("== binding per-customer fields ==")
        bind(args.sweep)


if __name__ == "__main__":
    main()
