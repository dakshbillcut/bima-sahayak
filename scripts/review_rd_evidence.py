"""Evidence for review findings D1-D5 (agent RD, 28 Nov 2026). No model calls.

Writes ``results/review_rd.json``:

* D1  the examiner's top-up case through the engine (indemnity / top-up /
      super top-up); every parsed document that states a claim-assessment
      order, and where it puts the deductible; the top-up products among the
      130 specs; and how many B3/B7 keys would move if every benchmark policy
      took the deductible and co-pay before the sum insured (keys are NOT
      changed: the benchmark specs carry no cover type, so the engine keeps
      its original order for them).
* D2/D3 documents that carry the "associated medical expenses" definition and
      the differential-billing carve-out; the demo claim under each billing
      answer and with diagnostics spared.
* D4  the Fig 7.2 counterfactual with associated charges scaled by the room
      ratio.
* D5  the annexure item counts in the circular text against the repo table,
      and the products whose text offers cover for List I items (a
      consumables or "claim shield" cover), which the engine has no input for.

Synthetic bills only. Run:  python scripts/review_rd_evidence.py
"""
from __future__ import annotations

import collections
import csv
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from bima.api.adjudication import run as run_api  # noqa: E402
from bima.engine.claims import CAP_FIRST, adjudicate, stage_order  # noqa: E402
from bima.engine.disease_synonyms import matching  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.build import sourced  # noqa: E402
from bima.schemas.claim import ChargeHead, ClaimInput  # noqa: E402
from bima.schemas.policy_spec import Limit, LimitBasis, PolicySpec  # noqa: E402

LINES = ROOT / "results" / "spec_product_lines.json"
CLAUSES = ROOT / "data" / "processed" / "clauses" / "health_clauses.jsonl"
SCENARIOS = ROOT / "prototype" / "scenarios.json"
NON_PAYABLE = ROOT / "data" / "reference" / "irdai_non_payable_items.csv"
SETS = {"b3_dev": "data/benchmarks/b3/dev.json", "b3_test": "data/benchmarks/b3/test.json",
        "b3_hard": "data/benchmarks/b3/hard.json", "b7_cases": "data/benchmarks/b7/cases.json"}
KEYS = {"b3": ROOT / "data/benchmarks/b3/keys_v2.json", "b7": ROOT / "data/benchmarks/b7/keys_v2.json"}
READINGS = {"v1": (False, False), "v2_wait": (True, False), "v2_both": (True, True)}
UNLIMITED = Limit(basis=LimitBasis.NO_LIMIT, per="hospitalisation")
OUT = ROOT / "results" / "review_rd.json"
L = Decimal(100000)


def rs(v) -> str:
    return f"{Decimal(v):.2f}"


# ------------------------------------------------------------------ corpus


def corpus() -> tuple[dict, dict]:
    rows = json.loads(LINES.read_text(encoding="utf-8"))["rows"]
    ids = {r["doc_id"]: r for r in rows}
    text: dict[str, list] = collections.defaultdict(list)
    with CLAUSES.open(encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            k = c["doc_sha256"][:16]
            if k in ids:
                text[k].append((c["page"], c["clause_id"], re.sub(r"\s+", " ", c["text"])))
    return ids, text


ORDER = re.compile(r"assessed by (?:Us|the Company) in the following progressive order", re.I)
DED = re.compile(r"\bDeductible", re.I)
COPAY = re.compile(r"\bCo-?pay", re.I)
SI_DEDUCT = re.compile(r"deducted from the following amounts|deducted from[^.]{0,200}?Sum Insured",
                       re.I)
SUBLIM = re.compile(r"sub-?limit", re.I)


def assessment_orders(ids, text) -> dict:
    out = []
    for k, chunks in text.items():
        full = " ".join(t for _, _, t in chunks)
        m = ORDER.search(full)
        if not m:
            continue
        where = next((p, cid) for p, cid, t in chunks if ORDER.search(t))
        win = full[m.end(): m.end() + 2600]
        si = SI_DEDUCT.search(win)
        d = DED.search(win)
        cp = COPAY.search(win)
        cut = si.start() if si else None
        out.append({
            "doc_id": k, "insurer": ids[k]["insurer"], "product": ids[k]["product"],
            "category": ids[k]["category"], "page": where[0], "clause_id": where[1],
            "sum_insured_step_found": bool(si),
            "deductible_before_sum_insured": bool(d and si and d.start() < cut),
            "co_pay_before_sum_insured": bool(cp and si and cp.start() < cut),
            "excerpt": win[: (cut + 160) if si else 600]})
    read = [o for o in out if o["sum_insured_step_found"]]
    return {
        "pattern": ORDER.pattern, "documents": len(out),
        "standalone_hospitalisation": sum(o["category"] == "hospitalisation" for o in out),
        "insurers": dict(collections.Counter(o["insurer"] for o in out)),
        "with_sum_insured_step_in_text": len(read),
        "deductible_before_sum_insured": sum(o["deductible_before_sum_insured"] for o in read),
        "co_pay_before_sum_insured": sum(o["co_pay_before_sum_insured"] for o in read),
        "deductible_after_sum_insured": sum(
            bool(DED.search(o["excerpt"])) and not o["deductible_before_sum_insured"]
            for o in read),
        "rows": out}


TOPUP_NAME = re.compile(r"top[\s-]*up|super\s*surplus|\benhance\b", re.I)
AGG = re.compile(r"aggregate deductible|deductible[^.]{0,120}aggregate of all", re.I)
PER = re.compile(r"in excess of the deductible per hospitali[sz]ation"
                 r"|deductible[^.]{0,60}per claim basis", re.I)


def top_ups(ids, text) -> list[dict]:
    out = []
    for k, r in ids.items():
        chunks = text.get(k, [])
        full = " ".join(t for _, _, t in chunks)
        named = bool(TOPUP_NAME.search(r["product"]) or TOPUP_NAME.search(r["spec"]))
        super_words = bool(re.search(r"super[\s-]*top[\s-]*up", full, re.I))
        if not (named or super_words):
            continue
        agg = next(((p, t[max(0, m.start() - 60): m.end() + 200]) for p, _, t in chunks
                    for m in [AGG.search(t)] if m), None)
        per = next(((p, t[max(0, m.start() - 60): m.end() + 200]) for p, _, t in chunks
                    for m in [PER.search(t)] if m), None)
        spec = json.loads((ROOT / "data/policy_specs/wordings" / r["spec"]).read_text(encoding="utf-8"))
        out.append({"doc_id": k, "insurer": r["insurer"], "product": r["product"],
                    "source_kind": r["source_kind"], "category": r["category"],
                    "uin": r["uin"], "spec_deductible": (spec["deductible"] or {}).get("value"),
                    "aggregate_cue": agg, "per_claim_cue": per,
                    "named_as_top_up": named, "has_super_top_up_words": super_words})
    return out


DIFF = re.compile(r"differential billing", re.I)
AME = re.compile(r"associated? medical expenses?[^.]{0,400}(?:pharmacy|consumable|implant|diagnostic)", re.I)


def carve_outs(ids, text) -> dict:
    res = {}
    for name, pat in (("differential_billing", DIFF), ("associated_medical_expenses_excludes", AME)):
        rows = []
        for k, chunks in text.items():
            hit = next(((p, cid, t[max(0, m.start() - 250): m.end() + 250]) for p, cid, t in chunks
                        for m in [pat.search(t)] if m), None)
            if hit:
                rows.append({"doc_id": k, "insurer": ids[k]["insurer"], "product": ids[k]["product"],
                             "category": ids[k]["category"], "page": hit[0], "clause_id": hit[1],
                             "excerpt": hit[2]})
        res[name] = {"documents": len(rows),
                     "standalone_hospitalisation": sum(r["category"] == "hospitalisation" for r in rows),
                     "insurers": dict(collections.Counter(r["insurer"] for r in rows)),
                     "rows": rows}
    both = {r["doc_id"] for r in res["differential_billing"]["rows"]} | {
        r["doc_id"] for r in res["associated_medical_expenses_excludes"]["rows"]}
    res["either"] = {"documents": len(both),
                     "standalone_hospitalisation": sum(ids[k]["category"] == "hospitalisation"
                                                       for k in both)}
    return res


CONSUMABLES = re.compile(r"Claim Shield|Claim Safeguard|Claim Guard|Consumables Cover"
                         r"|Coverage for Non-?\s?medical Items|will cover non-payable items"
                         r"|non-payable items (?:are |as mentioned [^.]{0,60})?covered", re.I)


def consumables_covers(ids, text) -> dict:
    """Products whose text offers cover for IRDAI List I (or I-IV) items."""
    rows = []
    for k, chunks in text.items():
        hit = next(((p, t[max(0, m.start() - 80): m.end() + 200]) for p, _, t in chunks
                    for m in [CONSUMABLES.search(t)] if m), None)
        if hit:
            rows.append({"doc_id": k, "insurer": ids[k]["insurer"], "product": ids[k]["product"],
                         "category": ids[k]["category"], "page": hit[0], "excerpt": hit[1]})
    return {"pattern": CONSUMABLES.pattern, "documents": len(rows),
            "standalone_hospitalisation": sum(r["category"] == "hospitalisation" for r in rows),
            "add_on": sum(r["category"] == "add_on" for r in rows),
            "insurers": dict(collections.Counter(r["insurer"] for r in rows)),
            "engine_input": "none: List I-IV lines are always deducted",
            "rows": rows}


# ------------------------------------------------------------------ engine


def examiner_case() -> dict:
    from tests.test_claims_engine import line, make_claim, make_spec
    out = {"inputs": {"sum_insured": "1000000", "deductible": "500000", "bill": "1200000",
                      "co_pay": "none", "note": "one admissible line, no room or sub-limit step"}}
    for ct in (None, "indemnity", "top_up", "super_top_up"):
        spec = make_spec(sum_insured=10 * L, deductible=5 * L, proportionate=None)
        if ct:
            spec.cover_type = sourced(ct, page=1, clause_id="TYPE")
        r = adjudicate(spec, make_claim([line("Surgery", ChargeHead.PROCEDURE, "1200000")]))
        out[ct or "absent (as every stored spec)"] = {
            "payable": rs(r.payable_amount),
            "steps": [[s.rule_id, rs(s.amount), rs(s.running_total)] for s in r.steps],
            "warnings": r.warnings}
    return out


def frozen(spec: PolicySpec) -> PolicySpec:
    b = spec.ambulance_benefit
    if b is None or b.is_missing or b.value is None:
        return spec.model_copy(update={"ambulance_benefit": sourced(
            UNLIMITED, page=1, clause_id="frozen-key semantics (pre-L8(b))")})
    return spec


def order_sensitivity() -> dict:
    keys = {"b3": json.loads(KEYS["b3"].read_text(encoding="utf-8"))["keys"],
            "b7": json.loads(KEYS["b7"].read_text(encoding="utf-8"))["keys"]}
    res = {}
    for name, rel in SETS.items():
        cases = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        fam, part = ("b7", "cases") if name == "b7_cases" else ("b3", name.split("_")[1])
        kset = keys[fam][part]
        per = {}
        for reading, (w, s) in READINGS.items():
            same_as_key, moved = 0, []
            for c in cases:
                spec = frozen(PolicySpec.model_validate(c["spec"]))
                claim = ClaimInput.model_validate(c["claim"])
                with matching(waiting_period=w, sub_limit=s):
                    now = adjudicate(spec, claim).payable_amount
                    alt_spec = spec.model_copy(update={"cover_type": sourced("top_up", page=1)})
                    alt = adjudicate(alt_spec, claim).payable_amount
                key = kset.get(c["claim_id"], {}).get(reading)
                same_as_key += key is not None and Decimal(key) == now
                if alt != now:
                    moved.append({"claim_id": c["claim_id"], "stratum": c.get("stratum"),
                                  "key": rs(now), "deductible_and_co_pay_first": rs(alt),
                                  "difference": rs(alt - now)})
            diffs = [Decimal(m["difference"]) for m in moved]
            per[reading] = {"claims": len(cases), "engine_equals_stored_key": same_as_key,
                            "keys_with_key": sum(1 for c in cases if c["claim_id"] in kset),
                            "would_move": len(moved),
                            "sum_difference": rs(sum(diffs, Decimal(0))),
                            "max_difference": rs(max(diffs, default=Decimal(0))),
                            "min_difference": rs(min(diffs, default=Decimal(0))),
                            "rows": moved}
        res[name] = per
    res["note"] = ("would_move = payable with the deductible and co-pay applied before the "
                   "sum-insured cap (cover_type top_up) minus the stored key; keys unchanged")
    return res


def demo() -> dict:
    s = next(x for x in json.loads(SCENARIOS.read_text(encoding="utf-8")) if x["id"] == "room_upgrade")

    def go(policy=None, claim=None):
        out = run_api({"policy": {**s["policy"], **(policy or {})},
                       "claim": {**s["claim"], **(claim or {})}})
        return {"payable": out["payable"],
                "steps": [[st["rule"], st["amount"]] for st in out["steps"]],
                "gate": [out["gate"]["p_lo"], out["gate"]["p_hi"]]}

    res = {"differential_billing": {v: go(claim={"differential_billing": v})
                                    for v in ("yes", "unknown", "no")}}
    # D2: the 151/06/2020 clause-4 reading (diagnostics spared as well),
    # through the engine with investigations added to the exempt heads.
    spec_claim = s["claim"]
    from bima.api.adjudication import build_claim, build_policy
    spec = build_policy(s["policy"])
    spec.room_rent.proportionate_deduction_excluded_heads.value = [
        *spec.room_rent.proportionate_deduction_excluded_heads.value, "investigation"]
    r = adjudicate(spec, build_claim(spec_claim))
    res["diagnostics_also_spared"] = {
        "payable": float(r.payable_amount),
        "steps": [[st.rule_id, float(st.amount)] for st in r.steps]}
    # D4: the eligible-room counterfactual. As printed (Fig 7.2): same bill,
    # room at 5,000 a day. Realistic: the heads the deduction scales are also
    # billed at the room ratio (0.5) in the cheaper room.
    ratio = Decimal(5000) / Decimal(10000)
    scaled_heads = {"doctor", "ot", "investigation", "nursing"}
    lines_eligible = [dict(ln, amount=5000) if ln["head"] == "room" else dict(ln)
                      for ln in s["claim"]["lines"]]
    lines_scaled = [dict(ln, amount=float(Decimal(str(ln["amount"])) * ratio))
                    if ln["head"] in scaled_heads else dict(ln) for ln in lines_eligible]
    variants = {}
    for name, lines in (("above_cap_as_billed", s["claim"]["lines"]),
                        ("eligible_room_same_associated_charges", lines_eligible),
                        ("eligible_room_associated_charges_scaled_by_room_ratio", lines_scaled)):
        out = run_api({"policy": s["policy"],
                       "claim": {**s["claim"], "lines": lines,
                                 "room_charged_per_day": 10000 if name.startswith("above") else 5000}})
        billed = sum(Decimal(str(ln["amount"])) for ln in lines)
        variants[name] = {"billed": float(billed), "insurer_pays": out["payable"],
                          "policyholder_pays": float(billed - Decimal(str(out["payable"])))}
    res["fig_7_2"] = {"room_ratio": float(ratio), "scaled_heads": sorted(scaled_heads),
                      "variants": variants}
    return res


def annexure_counts() -> dict:
    rows = list(csv.DictReader(NON_PAYABLE.open(encoding="utf-8")))
    table = dict(collections.Counter(r["list_id"] for r in rows))
    circular = {"list_i_optional_items": 68, "list_ii_subsumed_into_room_charges": 37,
                "list_iii_subsumed_into_procedure_charges": 23,
                "list_iv_subsumed_into_costs_of_treatment": 18}
    return {"repo_table": table, "repo_total": len(rows),
            "circular_counted_from_text": circular, "circular_total": sum(circular.values()),
            "circular": "IRDAI/HLT/REG/CIR/193/07/2020, Section 1, Annexure I, pp. 26-31 of 155",
            "missing_from_table": "List I item 67, AMBULANCE (p. 28); applied by bima.engine.ambulance",
            "list_i_heading": ("LIST - I: Items that may be offered as optional items - Items "
                               "specified in the list are the Optional Items to which Insurers "
                               "may offer coverage (p. 26)"),
            "lists_ii_iv_heading": ("Where the costs are to be subsumed into the room charges "
                                    "specified in List - II or procedure charges specified in "
                                    "List III or costs of treatment (including costs of "
                                    "diagnostics) specified in List IV, all claims shall be "
                                    "settled in accordance to the terms and conditions of the "
                                    "policy contract (p. 28)")}


def main() -> None:
    ids, text = corpus()
    payload = {
        "synthetic_bills": True,
        "d1_examiner_case": examiner_case(),
        "d1_assessment_orders": assessment_orders(ids, text),
        "d1_top_up_products": top_ups(ids, text),
        "d1_order_sensitivity_b3_b7": order_sensitivity(),
        "d2_d3_policy_wording_carve_outs": carve_outs(ids, text),
        "d2_d3_d4_demo_claim": demo(),
        "d5_annexure_counts": annexure_counts(),
        "d5_consumables_covers": consumables_covers(ids, text),
        "cost_usd": 0,
    }
    write_json(OUT, payload, script=__file__, seed=None,
               inputs=[LINES, CLAUSES, SCENARIOS, NON_PAYABLE, *[ROOT / p for p in SETS.values()],
                       *KEYS.values()])
    print(OUT)


if __name__ == "__main__":
    # RD's evidence describes the engine as RD left it (cap first for an
    # ordinary policy); the wording order became the default afterwards
    # (owner, 28 Nov 2026; scripts/b3_rekey_order.py).
    with stage_order(CAP_FIRST):
        main()
