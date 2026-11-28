"""A2 (examiner review): run the settlement engine on real health Ombudsman awards.

    python scripts/a2_awards_engine_check.py

Design (committed before any sampled award was read): ``reports/review/A2_design.md``.
Sample (seed 20261128): ``results/a2_award_sample.json`` from ``scripts/a2_draw_award_sample.py``.
Per-award reading, each value with a verbatim quote: ``data/manual/a2_awards/extraction.json``.

What this script does, with no model anywhere:
1. checks every sampled award has one reading, and that every quote in it is a
   substring of the award text (whitespace collapsed);
2. lists, by regex, the rupee figures, percentages, dates and UIN-shaped strings
   each award contains (counts only), as the mechanical half of the reading;
3. counts the classes per stratum with Wilson intervals;
4. builds a ``PolicySpec`` and ``ClaimInput`` for every award in class a, b or
   b_gate from the award's own figures (the library spec where the product
   matches), runs ``bima.engine.claims.adjudicate``, and compares the engine's
   figure with the insurer's and the Ombudsman's;
5. writes ``results/a2_awards_engine_check.json`` with run metadata.

Real award figures; no bill is synthetic here, and no award text is copied into
the results beyond the short quotes in the reading file.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.reference.non_payable import match as np_match  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.build import absent, sourced  # noqa: E402
from bima.schemas.claim import ChargeHead, ClaimInput, ClaimLine  # noqa: E402
from bima.schemas.policy_spec import (  # noqa: E402
    ClaimsProcedure,
    CoPay,
    Limit,
    LimitBasis,
    Money,
    PolicySpec,
    RoomRentRule,
    SubLimit,
    WaitingPeriod,
)

SEED = 20261128
CORPUS = [ROOT / "data/processed/awards.jsonl", ROOT / "data/processed/awards_recent.jsonl"]
SAMPLE = ROOT / "results/a2_award_sample.json"
READING = ROOT / "data/manual/a2_awards/extraction.json"
LIBRARY = ROOT / "data/policy_specs/wordings"
FHO_SPEC = LIBRARY / "star_health__CIS-Family-Health-Optima-Insurance-Plan-V-2-b5d9cd__5527cb614c86736c.json"
OUT = ROOT / "results/a2_awards_engine_check.json"
TOL = Decimal("1")
#: Insurers with at least one spec in the 130-spec library that appear in the sample
#: (the library also holds Aditya Birla, Care, Manipal Cigna and Niva Bupa, the
#: successor of Max Bupa).
LIBRARY_INSURERS = ("Star Health", "Oriental", "Max Bupa")
D = Decimal

RUPEE_RE = re.compile(r"(?:Rs\.?|INR|₹)\s*[\d,]+(?:\.\d+)?", re.IGNORECASE)
PCT_RE = re.compile(r"\d+(?:\.\d+)?\s*%")
DATE_RE = re.compile(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b")
UIN_RE = re.compile(r"\b[A-Z]{3}[A-Z]{2}[A-Z]{2}\d{5}V\d{6}\b")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- inputs

def load() -> tuple[dict, dict, dict]:
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    strata = {}
    for key, name in (("S1_corpus_srs", "S1"), ("S2_deduction_srs", "S2"),
                      ("S3_deduction_extension", "S3")):
        for i in sample.get(key, []):
            strata[i] = name
    texts = {}
    for p in CORPUS:
        with p.open(encoding="utf-8") as fh:
            for raw in fh:
                r = json.loads(raw)
                if r["award_id"] in strata:
                    texts[r["award_id"]] = r.get("full_text") or ""
    reading = {a["award_id"]: a for a in json.loads(READING.read_text(encoding="utf-8"))["awards"]}
    return strata, texts, reading


def quotes_of(a: dict) -> list[str]:
    qs = [v[1] for v in a.get("fields", {}).values()]
    qs += list(a["ruling"][1:])
    if a.get("ground"):
        qs.append(a["ground"])
    return qs


def check_reading(strata: dict, texts: dict, reading: dict) -> dict:
    missing = sorted(set(strata) - set(reading))
    extra = sorted(set(reading) - set(strata))
    wrong_stratum = sorted(i for i in strata if i in reading and reading[i]["stratum"] != strata[i])
    bad = []
    n_quotes = 0
    for i, a in reading.items():
        t = norm(texts.get(i, ""))
        for q in quotes_of(a):
            n_quotes += 1
            if norm(q) not in t:
                bad.append({"award_id": i, "quote": q})
    return {"sampled": len(strata), "read": len(reading), "missing": missing, "extra": extra,
            "wrong_stratum": wrong_stratum, "quotes_checked": n_quotes, "quotes_not_found": bad}


def regex_pass(texts: dict) -> dict:
    out = {}
    for i, t in texts.items():
        out[i] = {"rupee_figures": len(RUPEE_RE.findall(t)), "percentages": len(PCT_RE.findall(t)),
                  "dates": len(DATE_RE.findall(t)), "uin_strings": UIN_RE.findall(t),
                  "mentions_case_no": len(re.findall(r"case\s*no", t, re.IGNORECASE))}
    return out


# ---------------------------------------------------------------- spec / claim

def spec(*, si=None, cb_pct=None, room=None, prop=None, copay=None, sub_limits=None,
         waits=None, ambulance=None, name="award-stated terms") -> PolicySpec:
    """A PolicySpec holding only the terms the award states; everything else absent."""
    ev = dict(doc_id="award", page=1)
    return PolicySpec(
        insurer="(from award)", product_name=name, uin=None, doc_id="award-stated",
        sum_insured=sourced(Money(amount=D(str(si))), **ev) if si is not None else absent(),
        cumulative_bonus_pct=sourced(D(str(cb_pct)), **ev) if cb_pct is not None else absent(),
        restoration_available=absent(), deductible=absent(),
        co_pay=sourced(CoPay(percent=D(str(copay)), applies_when="always"), **ev) if copay else absent(),
        room_rent=RoomRentRule(
            normal_room=sourced(room, **ev) if room is not None else absent(),
            icu=absent(), room_category=absent(),
            proportionate_deduction_applies=sourced(prop, **ev) if prop is not None else absent(),
            proportionate_deduction_excluded_heads=absent()),
        sub_limits=sourced(sub_limits or [], **ev),
        pre_hospitalisation_days=absent(), post_hospitalisation_days=absent(),
        day_care_covered=absent(), ayush_covered=absent(), domiciliary_covered=absent(),
        ambulance_benefit=sourced(ambulance, **ev) if ambulance is not None else absent(),
        waiting_periods=sourced(waits or [], **ev), exclusions=sourced([], **ev),
        claims_procedure=ClaimsProcedure(
            cashless_preauth_hours=absent(), emergency_intimation_hours=absent(),
            planned_intimation_hours=absent(), document_submission_days=absent()),
    )


def ln(desc, head, amount, *, non_payable=False, reason=None) -> ClaimLine:
    return ClaimLine(description=desc, head=head, amount=D(str(amount)),
                     is_non_payable=non_payable, non_payable_reason=reason)


def np_line(desc, amount, head=ChargeHead.OTHER) -> ClaimLine:
    """A bill line marked non-payable only if the project's own IRDAI-list matcher says so."""
    hit = np_match(desc)
    return ln(desc, head, amount, non_payable=hit is not None,
              reason=f"IRDAI list: {hit.name}" if hit else None)


def claim(cid, lines, *, inception=date(2000, 1, 1), adm=date(2010, 1, 1), dis=date(2010, 1, 2),
          **kw) -> ClaimInput:
    return ClaimInput(claim_id=cid, policy_inception=inception, admission_date=adm,
                      discharge_date=dis, lines=lines, **kw)


def r2(x) -> Decimal:
    return D(str(x)).quantize(D("0.01"), rounding=ROUND_HALF_UP)


def step(adj, prefix) -> Decimal:
    return sum((s.amount for s in adj.steps if s.rule_id.startswith(prefix)), D(0))


def cmp(engine, figure) -> bool | None:
    if figure is None:
        return None
    return abs(D(str(engine)) - D(str(figure))) <= TOL


# ---------------------------------------------------------------- the runs

def runs(reading: dict) -> list[dict]:
    f = {i: {k: v[0] for k, v in a.get("fields", {}).items()} for i, a in reading.items()}
    out = []

    def add(award_id, kind, quantity, engine, insurer, ombudsman, driver_ins, driver_omb,
            spec_source, note, primary=True, extra=None):
        row = {"award_id": award_id, "kind": kind, "primary": primary, "quantity": quantity,
               "spec_source": spec_source, "engine": str(engine),
               "insurer": None if insurer is None else str(insurer),
               "ombudsman": None if ombudsman is None else str(ombudsman),
               "agree_insurer": cmp(engine, insurer) if kind == "money" else (engine == insurer),
               "agree_ombudsman": cmp(engine, ombudsman) if kind == "money" else (engine == ombudsman),
               "driver_vs_insurer": driver_ins, "driver_vs_ombudsman": driver_omb, "note": note}
        if extra:
            row.update(extra)
        out.append(row)

    # 1ef5f2dbe7fb7cce: 30-day initial waiting period (gate).
    a = f["1ef5f2dbe7fb7cce"]
    adj = adjudicate(
        spec(waits=[WaitingPeriod(kind="initial", months=1)]),
        claim("a2-1ef5", [ln("claim amount not stated", ChargeHead.OTHER, 0)],
              inception=date.fromisoformat(a["cover_from"]), adm=date.fromisoformat(a["admission"]),
              dis=date.fromisoformat(a["discharge"]), diagnosis=a["diagnosis"]))
    add("1ef5f2dbe7fb7cce", "gate", "admissible under the 30-day initial waiting period",
        adj.outcome.value, "repudiated", "repudiated",
        "engine rule difference: the engine tests the admission date (50 days after cover); "
        "clause 4.2 as applied tests when the illness was contracted (first consultation 20 days after cover)",
        "same as vs insurer", "award-stated (30 days entered as 1 month)",
        "The engine's month arithmetic gives 1 month from 14-08-2009 to 03-10-2009, so the 1-month "
        "initial wait has passed. A days-based test on the admission date gives the same answer (50 > 30).")

    # 2745df10d85b1808: PED exclusion for 4 years from inception (gate).
    a = f["2745df10d85b1808"]
    adj = adjudicate(
        spec(waits=[WaitingPeriod(kind="ped", months=12 * a["ped_wait_years"])]),
        claim("a2-2745", [ln("hospitalisation", ChargeHead.OTHER, a["claimed"])],
              inception=date(a["first_inception_year"], 12, 31), adm=date.fromisoformat(a["admission"]),
              dis=date.fromisoformat(a["admission"]), is_pre_existing=a["pre_existing"]))
    add("2745df10d85b1808", "gate", "admissible under the pre-existing-disease exclusion",
        adj.outcome.value, "repudiated", "payable",
        "policy interpretation: the insurer read the disclosed-condition exclusion as permanent; the spec "
        "holds the 4-year limit the Ombudsman read in clause 4.1, so agreement with the Ombudsman is partly "
        "by construction", None, "award-stated (4-year PED limit as the award quotes clause 4.1)",
        "Inception taken as 31-12-1997, the latest date consistent with 'first obtained in 1997'; any 1997 "
        "date gives more than 48 months.")

    # 982f48a4dfe25371: cataract cap of Rs 24,000 per surgery, both eyes.
    a = f["982f48a4dfe25371"]
    half = r2(D(str(a["claimed"])) / 2)
    other = r2(D(str(a["claimed"])) - half)
    cap = SubLimit(name="cataract", limit=Limit(basis=LimitBasis.ABSOLUTE,
                                                amount=D(str(a["cap_per_surgery"])), per="event"))
    sp = spec(sub_limits=[cap])
    pay = sum((adjudicate(sp, claim(f"a2-982f-{k}", [ln(f"cataract surgery, eye {k}", ChargeHead.PROCEDURE, amt)],
                                    diagnosis="cataract")).payable_amount
               for k, amt in ((1, half), (2, other))), D(0))
    add("982f48a4dfe25371", "money", "payable for two cataract surgeries", pay, a["paid"], a["paid"],
        None, None, "award-stated (insurer's circular cap; not in the 130-spec library)",
        "The per-eye split is not stated; an equal split was used. The engine gives 48,000 for any split "
        "in which each eye cost at least Rs 24,000. The dispute was the policy version (a circular applied "
        "irrespective of inception), which the engine cannot decide.")

    # ba79110f577f472d: SI cap at the old SI plus cumulative bonus.
    a = f["ba79110f577f472d"]
    cb = D(str(a["cb_amount"])) * 100 / D(str(a["old_si"]))
    c = claim("a2-ba79", [ln("hospitalisation", ChargeHead.OTHER, a["claimed"])], diagnosis=a["diagnosis"])
    adj = adjudicate(spec(si=a["old_si"], cb_pct=cb), c)
    adj_new = adjudicate(spec(si=a["new_si"], cb_pct=cb), c)
    add("ba79110f577f472d", "money", "payable after the sum-insured cap", adj.payable_amount,
        a["paid"], a["paid"], None, None, "award-stated (old SI and bonus; New India Mediclaim not in library)",
        "Agreement holds only because the old SI was entered: the engine has no rule for a waiting period "
        "on an enhanced sum insured, which was the point in dispute.",
        extra={"engine_with_enhanced_si": str(adj_new.payable_amount)})

    # 45c35870c9f023d5: SI cap for a pre-existing condition at the pre-enhancement SI plus 20% bonus.
    a = f["45c35870c9f023d5"]
    gross = D(str(a["paid"])) + D(str(a["deducted"]))
    adj = adjudicate(spec(si=a["eligible_si"], cb_pct=a["cb_pct"]),
                     claim("a2-45c3", [ln("hospitalisation", ChargeHead.OTHER, gross)]))
    add("45c35870c9f023d5", "money", "payable after the sum-insured cap", adj.payable_amount,
        a["paid"], a["paid"],
        "missing input: the stated rule (Rs 50,000 + 20% bonus = Rs 60,000) does not reproduce the "
        "insurer's Rs 65,000; the bonus basis that would (for example 30%, or a bonus on another SI) is not stated",
        "same as vs insurer (the Ombudsman upheld the insurer's figure)",
        "award-stated (New India Mediclaim not in library)",
        "The claimed amount is taken as paid plus deducted (65,000 + 17,063), the award's own arithmetic.")

    # 1516747a96ffe2cf: room-rent cap (isolable step).
    a = f["1516747a96ffe2cf"]
    rate = D(str(a["room_billed"])) / a["room_days"]
    rest = D(str(a["claimed"])) - D(str(a["room_billed"]))
    room = Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=D(1), per="day")
    lines = [ln("room rent", ChargeHead.ROOM, a["room_billed"]),
             ln("all other charges (heads not stated)", ChargeHead.OTHER, rest)]
    dis = date(2010, 11, 14) + timedelta(days=a["room_days"])
    c = claim("a2-1516", lines, adm=date(2010, 11, 14), dis=dis, room_rate_charged=rate)
    adj = adjudicate(spec(si=a["sum_insured"], room=room, prop=False), c)
    insurer_cut = D(str(a["room_billed"])) - D(str(a["insurer_room_allowed"]))
    c_omb = claim("a2-1516o", lines, adm=date(2010, 11, 14), dis=dis,
                  room_rate_charged=D(str(a["eligible_rent"])))
    adj_omb = adjudicate(spec(si=a["sum_insured"], room=room, prop=False), c_omb)
    adj_prop = adjudicate(spec(si=a["sum_insured"], room=room, prop=True),
                          claim("a2-1516p", [lines[0], ln("all other charges", ChargeHead.DOCTOR, rest)],
                                adm=date(2010, 11, 14), dis=dis, room_rate_charged=rate))
    add("1516747a96ffe2cf", "money", "room-rent excess deducted", step(adj, "room_rent_cap"),
        insurer_cut, D(0), None,
        "fact finding: the Ombudsman held the room rent actually paid was below 1% of SI because of a "
        "hospital subsidy; with that fact as input the engine deducts nothing and pays the full claim",
        "award-stated (1% of SI per day; New India Mediclaim not in library)",
        "Only the room step is compared: the other heads are not stated, so the proportionate deduction "
        "cannot be recomputed. Engine payable range under the billed rate: from the proportionate cut on "
        "every other head to none; the insurer's final total lies inside it.",
        extra={"engine_payable_with_ombudsman_fact": str(adj_omb.payable_amount),
               "ombudsman_total": str(D(str(a["paid_first"])) + D(str(a["paid_second"])) + D(str(a["awarded"]))),
               "engine_payable_range_billed_rate": [str(adj_prop.payable_amount), str(adj.payable_amount)],
               "insurer_total": str(D(str(a["paid_first"])) + D(str(a["paid_second"])))})

    # 5b115be5965d65ec: hospital service charge line.
    a = f["5b115be5965d65ec"]
    line = np_line("Service Charges (15% levied by the hospital)", a["deducted"])
    adj = adjudicate(spec(), claim("a2-5b11", [line]))
    add("5b115be5965d65ec", "money", "service-charge line deducted", step(adj, "non_payable"),
        a["deducted"], D(0),
        "regulatory version and missing input: the 2007 award predates the IRDAI list; List I's item is "
        "'service charges where nursing charge also charged', and the award does not say whether nursing was billed",
        None, "none (single line)",
        "The engine pays the line because its lexical matcher finds no list item for 'Service Charges'; it "
        "never tests the List I condition. Agreement with the Ombudsman is for a different reason "
        "(the Forum's 'holistic view').", extra={"matcher_hit": line.non_payable_reason})

    # 41bf1168506165bf: Star Family Health Optima, room-rent head.
    a = f["41bf1168506165bf"]
    days = a["days"]
    heads = [("room rent, boarding and nursing", ChargeHead.ROOM, a["room_billed"]),
             ("professional fees", ChargeHead.DOCTOR, a["professional_fees"]),
             ("investigation charges", ChargeHead.INVESTIGATION, a["investigation"]),
             ("medicines", ChargeHead.PHARMACY, a["medicines"]),
             ("misc. (PPE kits)", ChargeHead.CONSUMABLES, a["misc_ppe"])]
    lines = [ln(*h) for h in heads] + [np_line("Food charges", a["food"])]
    rate = D(str(a["room_billed"])) / days
    c = claim("a2-41bf", lines, adm=date(2020, 6, 30), dis=date(2020, 6, 30) + timedelta(days=days), room_rate_charged=rate)
    lib = PolicySpec.model_validate(json.loads(FHO_SPEC.read_text(encoding="utf-8")))
    lib = lib.model_copy(update={"sum_insured": sourced(Money(amount=D(str(a["sum_insured"]))),
                                                        doc_id="award", page=1)})
    adj_lib = adjudicate(lib, c)
    room = Limit(basis=LimitBasis.ABSOLUTE, amount=D(str(a["eligible_rent"])), per="day")
    adj_aw = adjudicate(spec(si=a["sum_insured"], room=room), c)
    common = {"food_line_deducted_by_engine": str(step(adj_aw, "non_payable")),
              "food_line_deducted_by_insurer_and_ombudsman": str(a["food"]),
              "engine_payable_award_spec": str(adj_aw.payable_amount),
              "ombudsman_total": str(D(str(a["paid"])) + D(str(a["awarded"]))),
              "outside_engine_rules": ["Meropenem (medical necessity; Ombudsman allowed 23,160)",
                                       "PPE kits (per-day rate; Ombudsman used the Tamil Nadu tariff)",
                                       "investigations without break-up (20% cut, upheld)",
                                       "hospital discount 279"]}
    add("41bf1168506165bf", "money", "room-rent excess deducted", step(adj_lib, "room_rent_cap"),
        a["room_disallowed"], a["room_disallowed"],
        "policy version: the library holds the current CIS (SHAHLIP26046V092526), which states no room-rent "
        "limit; the 2020-21 policy had Rs 5,000 a day for a Rs 4 lakh SI",
        "same as vs insurer (the Forum upheld the room limit)",
        "library: SHAHLIP26046V092526 (name match, later version; SI set to the award's 4 lakh)",
        "Primary run uses the library spec, as the design requires when the product name matches.",
        extra={"library_doc_id": lib.doc_id, "library_room_limit_stated": not lib.room_rent.normal_room.is_missing,
               **common})
    add("41bf1168506165bf", "money", "room-rent excess deducted", step(adj_aw, "room_rent_cap"),
        a["room_disallowed"], a["room_disallowed"], None, None,
        "award-stated (Rs 5,000 a day; proportionate deduction not stated, and none was applied by the insurer)",
        "Secondary run with the award's own room limit. Food (Rs 5,000) is a separate line: the engine's "
        "matcher does not treat 'Food charges' as non-payable; the insurer and the Forum treated it as boarding "
        "inside the room cap.", primary=False, extra=common)

    # 6db76f579430a29c: ICICI Lombard, disputed non-payable items and ambulance.
    a = f["6db76f579430a29c"]
    items = [("Registration charges", "registration"), ("Medical Record Dept (MRD) charges", "mrd"),
             ("Infection control charges", "infection_control"), ("N-95 mask", "n95_mask"),
             ("Respirometer", "respirometer"), ("PPE kit charges", "ppe"), ("DMO charges", "dmo")]
    item_lines = [np_line(d, a[k]) for d, k in items]
    amb = ln("Ambulance charges", ChargeHead.AMBULANCE, a["ambulance"])
    listed = sum((D(str(a[k])) for _, k in items), D(0)) + D(str(a["ambulance"]))
    rest = ln("rest of the bill (not itemised in the award)", ChargeHead.OTHER, D(str(a["claimed"])) - listed)
    amb_limit = Limit(basis=LimitBasis.ABSOLUTE, amount=D(str(a["ambulance_benefit"])), per="hospitalisation")
    adj = adjudicate(spec(si=a["sum_insured"], ambulance=amb_limit),
                     claim("a2-6db7", item_lines + [amb, rest], adm=date(2020, 7, 19), dis=date(2020, 7, 26)))
    engine_cut = adj.gross_amount - adj.payable_amount
    ins_cut = D(str(a["claimed"])) - D(str(a["released_total"])) - D(str(a["ambulance_benefit"]))
    omb_cut = ins_cut - D(str(a["awarded"]))
    # Per item: insurer deducted every listed item (PPE in part, ambulance net of the 1,500 benefit);
    # the Ombudsman upheld registration, MRD, N-95 and respirometer (1,490) and the ambulance benefit.
    omb_np = {"registration", "mrd", "n95_mask", "respirometer"}
    per_item = []
    for (d, k), line in zip(items, item_lines, strict=True):
        e = D(str(a[k])) if line.is_non_payable else D(0)
        ins = D(str(a["ppe_disallowed"])) if k == "ppe" else D(str(a[k]))
        omb = D(str(a[k])) if k in omb_np else D(0)
        per_item.append({"item": d, "matcher": line.non_payable_reason, "engine": str(e), "insurer": str(ins),
                         "ombudsman": str(omb), "agree_insurer": cmp(e, ins), "agree_ombudsman": cmp(e, omb)})
    e_amb = step(adj, "ambulance")
    amb_cut = D(str(a["ambulance"])) - D(str(a["ambulance_benefit"]))
    per_item.append({"item": "Ambulance charges", "matcher": "ambulance rule (policy benefit 1,500)",
                     "engine": str(e_amb), "insurer": str(amb_cut), "ombudsman": str(amb_cut),
                     "agree_insurer": cmp(e_amb, amb_cut), "agree_ombudsman": cmp(e_amb, amb_cut)})
    # Sensitivity: the three items the matcher misses, marked by reading IRDAI List I
    # ("Medical records", "Mask", "Spirometre").
    hand = {"mrd": "Medical records", "n95_mask": "Mask", "respirometer": "Spirometre"}
    hand_lines = [ln(d, ChargeHead.OTHER, a[k], non_payable=True, reason=f"IRDAI List I: {hand[k]}")
                  if k in hand else line for (d, k), line in zip(items, item_lines, strict=True)]
    adj_hand = adjudicate(spec(si=a["sum_insured"], ambulance=amb_limit),
                          claim("a2-6db7h", hand_lines + [amb, rest], adm=date(2020, 7, 19), dis=date(2020, 7, 26)))
    add("6db76f579430a29c", "money", "total deducted from the claim (listed items and ambulance)",
        engine_cut, ins_cut, omb_cut,
        "insurer practice the engine does not encode (GI Council Covid rates: infection control, DMO, PPE "
        "per day) plus three matcher misses",
        "input classification: the project's lexical matcher misses MRD charges, N-95 mask and Respirometer "
        "(List I 'Medical records', 'Mask', 'Spirometre'): Rs 1,390",
        "award-stated (ambulance benefit Rs 1,500; ICICI Lombard not in library)",
        "Items are marked non-payable only by bima.reference.non_payable.match.",
        extra={"per_item": per_item, "engine_cut_with_list_i_by_reading": str(adj_hand.gross_amount - adj_hand.payable_amount)})

    # 7150f5a70a55b5f8: cancer cap applied to radiotherapy and chemotherapy.
    a = f["7150f5a70a55b5f8"]
    lines = [ln("radiotherapy and chemotherapy", ChargeHead.PROCEDURE, a["claimed"])]
    cap = Limit(basis=LimitBasis.ABSOLUTE, amount=D(str(a["cap_max"])), per="event")
    adj = adjudicate(spec(sub_limits=[SubLimit(name="cancer surgery", limit=cap)]),
                     claim("a2-7150", lines, diagnosis=a["diagnosis"]))
    adj_word = adjudicate(spec(sub_limits=[SubLimit(name="cancer", limit=cap)]),
                          claim("a2-7150w", lines, diagnosis=a["diagnosis"]))
    add("7150f5a70a55b5f8", "money", "payable after the cancer cap", adj.payable_amount, a["paid"],
        a["claimed"],
        "engine rule difference: the cap's scope turned on the treatment (surgery), and the claim input has "
        "no treatment field; the result follows how the sub-limit is named", None,
        "award-stated (cap entered as its Rs 2 lakh maximum; the SI is not stated)",
        "Sub-limit named 'cancer surgery', as the award describes clause 1.2. Named 'cancer', the same "
        "engine caps the claim at Rs 2,00,000 and agrees with the insurer instead.",
        extra={"engine_if_named_cancer": str(adj_word.payable_amount)})

    # 7e38e771d28518f4: hysterectomy cap of 20% of SI.
    a = f["7e38e771d28518f4"]
    hosp = r2(D(str(a["claimed"])) - D(str(a["pre_post_paid"])))
    sub = SubLimit(name="hysterectomy", limit=Limit(basis=LimitBasis.PCT_SUM_INSURED,
                                                    percent=D(str(a["cap_pct"])), per="event"))
    adj = adjudicate(spec(si=a["sum_insured"], sub_limits=[sub]),
                     claim("a2-7e38", [ln("hospitalisation", ChargeHead.PROCEDURE, hosp)], diagnosis=a["diagnosis"]))
    ins_hosp = D(str(a["paid"])) - D(str(a["pre_post_paid"]))
    add("7e38e771d28518f4", "money", "hospitalisation part payable under the hysterectomy cap",
        adj.payable_amount, ins_hosp, ins_hosp + D(str(a["awarded_ex_gratia"])), None,
        "Ombudsman discretion: Rs 10,000 ex gratia because part of the surgery fell outside the cap and "
        "could not be separated", "award-stated (UII Gold not in library)",
        "Hospitalisation part taken as the claim less the pre/post amount paid (the split is not stated).")

    # 27b33bcdf3568718: 10% co-pay after the insurer's reasonable-and-customary cut.
    a = f["27b33bcdf3568718"]
    adj = adjudicate(spec(si=a["sum_insured"], copay=a["copay_pct"]),
                     claim("a2-27b3", [ln("cataract surgery, after the R&C cut", ChargeHead.PROCEDURE, a["after_rc"])],
                           diagnosis="cataract"))
    cap40 = SubLimit(name="cataract", limit=Limit(basis=LimitBasis.ABSOLUTE, amount=D(str(a["omb_total"])), per="event"))
    adj_omb = adjudicate(spec(si=a["sum_insured"], copay=a["copay_pct"], sub_limits=[cap40]),
                         claim("a2-27b3o", [ln("cataract surgery", ChargeHead.PROCEDURE, a["claimed"])],
                               diagnosis="cataract"))
    add("27b33bcdf3568718", "money", "payable after the 10% co-pay", adj.payable_amount, a["paid"],
        a["omb_total"], None,
        "Ombudsman discretion and regulatory guidance: the Forum set aside the reasonable-and-customary cut "
        "and used a Rs 40,000 ceiling from IRDAI guidance; the policy has no cataract cap",
        "award-stated (Oriental Happy Family Floater 2015 not in library)",
        "The co-pay is applied to the amount left after the insurer's cut (Rs 26,667), so only the co-pay "
        "is recomputed. With the Forum's ceiling entered as a sub-limit the engine gives 36,000: it caps "
        "before the co-pay, while the Forum applied the co-pay first (47,779 x 0.9 = 43,001 > 40,000).",
        extra={"engine_with_forum_ceiling_as_sub_limit": str(adj_omb.payable_amount)})

    # 2f1890ab7b7e8cf0: room excess (as stated), registration, 20% co-pay.
    a = f["2f1890ab7b7e8cf0"]
    rest = D(str(a["claimed"])) - D(str(a["room_excess"])) - D(str(a["registration"]))
    lines = [ln("room rent above entitlement (amount as stated)", ChargeHead.ROOM, a["room_excess"],
                non_payable=True, reason="room rent above entitlement, amount agreed"),
             np_line("Registration charges", a["registration"]),
             ln("rest of the bill", ChargeHead.OTHER, rest)]
    adj = adjudicate(spec(copay=a["copay_pct"]), claim("a2-2f18", lines))
    add("2f1890ab7b7e8cf0", "money", "payable after the deductions and the 20% co-pay", adj.payable_amount,
        a["paid"], a["omb_payable"],
        "missing input: the insurer's own computation of Rs 32,501 is not given in the award", None,
        "award-stated (20% co-pay; UII policy not named)",
        "The room excess is entered as the stated amount (no rates or days); the engine decides the "
        "registration line with its matcher and applies the co-pay last.")
    return out


# ---------------------------------------------------------------- summary

def ci(k: int, n: int) -> dict:
    w = wilson(k, n)
    return {"k": k, "n": n, "p": round(w.point, 4) if n else None,
            "wilson95": [round(w.lo, 4), round(w.hi, 4)] if n else None}


def main() -> None:
    strata, texts, reading = load()
    check = check_reading(strata, texts, reading)
    if check["missing"] or check["extra"] or check["wrong_stratum"] or check["quotes_not_found"]:
        print(json.dumps(check, indent=1, ensure_ascii=False))
        raise SystemExit("reading file does not match the sample or the award text")
    rx = regex_pass(texts)

    classes = {}
    for s in ("S1", "S2", "S3"):
        ids = [i for i, st in strata.items() if st == s]
        cnt = Counter(reading[i]["cls"] for i in ids)
        n = len(ids)
        recon = cnt["a"] + cnt["b"]
        classes[s] = {"n": n, "counts": dict(sorted(cnt.items())),
                      "a_or_b": ci(recon, n), "a_b_or_gate": ci(recon + cnt["b_gate"], n),
                      "near_misses": sum(bool(reading[i].get("near_miss")) for i in ids)}
    d_ids = [i for i, st in strata.items() if st in ("S2", "S3")]
    d_cnt = Counter(reading[i]["cls"] for i in d_ids)
    classes["S2_S3_deduction_frame"] = {
        "n": len(d_ids), "counts": dict(sorted(d_cnt.items())),
        "a_or_b": ci(d_cnt["a"] + d_cnt["b"], len(d_ids)),
        "note": "S2 and S3 are both simple random samples from the deduction-mention frame minus earlier draws"}
    allc = Counter(a["cls"] for a in reading.values())
    classes["all"] = {"n": len(reading), "counts": dict(sorted(allc.items())),
                      "a_or_b": ci(allc["a"] + allc["b"], len(reading)),
                      "multi_award_records": sum(1 for a in reading.values() if a["cls"] == "c6")}

    rows = runs(reading)
    prim = [r for r in rows if r["primary"]]
    money = [r for r in prim if r["kind"] == "money"]
    gates = [r for r in prim if r["kind"] == "gate"]
    agree = {
        "money_runs": len(money),
        "engine_vs_insurer": ci(sum(bool(r["agree_insurer"]) for r in money), len(money)),
        "engine_vs_ombudsman": ci(sum(bool(r["agree_ombudsman"]) for r in money), len(money)),
        "insurer_vs_ombudsman": ci(sum(cmp(r["insurer"], r["ombudsman"]) for r in money), len(money)),
        "gate_runs": len(gates),
        "gate_vs_insurer": ci(sum(bool(r["agree_insurer"]) for r in gates), len(gates)),
        "gate_vs_ombudsman": ci(sum(bool(r["agree_ombudsman"]) for r in gates), len(gates)),
    }
    items = next(r["per_item"] for r in rows if r["award_id"] == "6db76f579430a29c")
    agree["icici_items_vs_insurer"] = ci(sum(bool(i["agree_insurer"]) for i in items), len(items))
    agree["icici_items_vs_ombudsman"] = ci(sum(bool(i["agree_ombudsman"]) for i in items), len(items))

    awards = [{"award_id": i, "stratum": strata[i], "cls": reading[i]["cls"], "reason": reading[i]["reason"],
               "insurer": reading[i]["insurer"], "policy": reading[i]["policy"],
               "near_miss": bool(reading[i].get("near_miss")), "ruling": reading[i]["ruling"][0],
               "regex": rx[i], "arithmetic": reading[i].get("arithmetic")}
              for i in sorted(strata, key=lambda x: (strata[x], x))]
    payload = {
        "finding": "A2 (examiner review): engine run on a seeded sample of real health Ombudsman awards",
        "design": "reports/review/A2_design.md", "seed": SEED, "tolerance_rupees": str(TOL),
        "reading_check": check, "classes": classes, "agreement": agree, "engine_runs": rows,
        "awards": awards,
        "library_matches": {"matched_by_name": ["41bf1168506165bf: Star Family Health Optima "
                                                "(library version SHAHLIP26046V092526, later than the 2020-21 policy)"],
                            "uin_in_award_text": sum(bool(rx[i]["uin_strings"]) for i in rx),
                            "insurer_has_any_library_spec": sum(
                                reading[i]["insurer"].startswith(LIBRARY_INSURERS) for i in reading),
                            "library_insurers_in_sample": list(LIBRARY_INSURERS)},
        "notes": ["Real award figures; no synthetic bill. No paid API call; no model used.",
                  "agreement = within Rs 1 for money runs; same outcome for gate runs.",
                  "Agreement with the Ombudsman is partly by construction where the spec holds the "
                  "Ombudsman's reading of a clause (2745df10d85b1808)."],
    }
    write_json(OUT, payload, script=__file__, seed=SEED,
               inputs=[*CORPUS, SAMPLE, READING, FHO_SPEC])
    print(json.dumps({"classes": {k: v["counts"] for k, v in classes.items()}, "agreement": agree},
                     indent=1))
    for r in rows:
        print(r["award_id"], "P" if r["primary"] else "s", r["kind"], "engine", r["engine"], "ins", r["insurer"],
              "omb", r["ombudsman"], r["agree_insurer"], r["agree_ombudsman"])


if __name__ == "__main__":
    main()
