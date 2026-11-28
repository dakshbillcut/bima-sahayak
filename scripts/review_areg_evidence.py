"""Evidence for review AREG (D2, D3, clause 7): IRDAI/HLT/REG/CIR/151/06/2020.

No model calls. Synthetic bills only. Writes ``results/review_areg.json``:

* ``circular``: the June 2020 circular on disk (hash, pages) and every clause
  quoted in the paper and the engine, checked against its text layer, with
  the page it is on;
* ``icu_clause_7``: on the B3 and B7 sets, ICU stays, the ones whose stored key
  includes a proportionate deduction, and how many keys would move if
  clause 7 were the engine's default (keys are NOT changed: the synthetic
  specs carry no ICU carve-out, so the engine keeps the deduction for them);
* ``clause_4_default_heads``: the same for the clause 4 reading (diagnostics
  spared) where a benchmark spec leaves the spared heads unstated;
* ``wordings``: the 130 parsed specs after the parser change of 06bfd93
  (spared heads read from the 2020 definition, ICU carve-out), joined with
  ``results/spec_product_lines.json``; every evidence quote checked on its
  page of the PDF when the raw PDFs are reachable;
* ``demo``: the ICU worked example (``prototype/scenarios.json``,
  ``icu_high_value``) with and without the ICU carve-out.

    python scripts/review_areg_evidence.py
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.adjudication import build_claim, build_policy  # noqa: E402
from bima.engine import claims as engine  # noqa: E402
from bima.engine.claims import adjudicate  # noqa: E402
from bima.engine.disease_synonyms import matching  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.build import sourced  # noqa: E402
from bima.schemas.claim import ChargeHead, ClaimInput  # noqa: E402
from bima.schemas.policy_spec import Limit, LimitBasis, PolicySpec  # noqa: E402

CIRCULAR = (ROOT / "data" / "manual" / "irdai" / "regulations"
            / "Norms_on_Proportionate_Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf")
SHA256 = "8b786b22ae9d0526a66a8748bb169240ad4eaf1dd6d7dd9279c146e0bbe938ec"
SPECS = ROOT / "data" / "policy_specs" / "wordings"
LINES = ROOT / "results" / "spec_product_lines.json"
PARSE = ROOT / "results" / "v1_step1_parse.json"
RD = ROOT / "results" / "review_rd.json"
SCENARIOS = ROOT / "prototype" / "scenarios.json"
RAW = ROOT / "data" / "raw" / "health_wordings"
SETS = {"b3_dev": "data/benchmarks/b3/dev.json", "b3_test": "data/benchmarks/b3/test.json",
        "b3_hard": "data/benchmarks/b3/hard.json", "b7_cases": "data/benchmarks/b7/cases.json"}
KEYS = {"b3": ROOT / "data/benchmarks/b3/keys_v2.json", "b7": ROOT / "data/benchmarks/b7/keys_v2.json"}
READINGS = {"v1": (False, False), "v2_wait": (True, False), "v2_both": (True, True)}
UNLIMITED = Limit(basis=LimitBasis.NO_LIMIT, per="hospitalisation")
OUT = ROOT / "results" / "review_areg.json"

#: Every clause the paper or the engine quotes, verbatim from the printed
#: circular (page 1: clauses 1-7; page 2: clauses 8-10). The text layer reads
#: "01st" as "O 1st"; the check maps that one artefact back.
CLAUSES = {
    "3": (1, "Where as part of product design insurers propose proportionate deduction of "
             "the 'associated medical expenses' when a policyholder chooses a higher room "
             "category than the category that is eligible as per terms and conditions of the "
             "policy, insurers shall define 'associate medical expenses' in the terms and "
             "conditions of policy contract."),
    "4": (1, engine.IRDAI_151_CLAUSE_4),
    "5": (1, "Insurers shall not recover any expenses towards proportionate deductions other "
             "than the defined 'associate medical expenses' while processing claims."),
    "6": (1, engine.IRDAI_151_CLAUSE_6),
    "7": (1, engine.IRDAI_151_CLAUSE_7),
    "8": (2, "The provisions of these guidelines shall be applicable to the Health Insurance "
             "products filed as per Guidelines on Product Filing in Health Insurance Business "
             "on or after 01st October, 2020. All policy contracts of the existing health "
             "insurance products that are not in compliance with these guidelines shall be "
             "modified as and when they are due for renewal from 01st April, 2021 onwards."),
    "9": (2, "Insurer shall modify the policy wordings of the existing health insurance "
             "products without any change in UIN to comply with these guidelines."),
}


def norm(text: str) -> str:
    text = text.replace("‘", "'").replace("’", "'").replace("O 1st", "01st")
    text = re.sub(r"\s+", " ", text)
    return text.replace("proportion ate", "proportionate").strip()


def rs(v) -> str:
    return f"{Decimal(v):.2f}"


def circular() -> dict:
    if not CIRCULAR.exists():
        return {"on_disk": False}
    import pymupdf
    data = CIRCULAR.read_bytes()
    with pymupdf.open(CIRCULAR) as doc:
        pages = [norm(p.get_text()) for p in doc]
    return {
        "on_disk": True, "path": str(CIRCULAR.relative_to(ROOT)).replace("\\", "/"),
        "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        "sha256_matches_owner": hashlib.sha256(data).hexdigest() == SHA256,
        "pages": len(pages),
        "reference": engine.IRDAI_151, "dated": "2020-06-11",
        "title": ("Modified Guidelines on Product filing in Health Insurance Business-"
                  "Norms on Proportionate Deductions"),
        "clauses": {k: {"page": p, "quote": q, "found_on_page": norm(q) in pages[p - 1]}
                    for k, (p, q) in CLAUSES.items()},
    }


def frozen(spec: PolicySpec) -> PolicySpec:
    """The key semantics the stored B3/B7 keys were built under (as RD)."""
    b = spec.ambulance_benefit
    if b is None or b.is_missing or b.value is None:
        return spec.model_copy(update={"ambulance_benefit": sourced(
            UNLIMITED, page=1, clause_id="frozen-key semantics (pre-L8(b))")})
    return spec


def with_room(spec: PolicySpec, field: str, value) -> PolicySpec:
    room = spec.room_rent.model_copy(update={field: sourced(value, page=1, clause_id="areg")})
    return spec.model_copy(update={"room_rent": room})


def sensitivity() -> tuple[dict, dict]:
    keys = {"b3": json.loads(KEYS["b3"].read_text(encoding="utf-8"))["keys"],
            "b7": json.loads(KEYS["b7"].read_text(encoding="utf-8"))["keys"]}
    icu, c4 = {}, {}
    for name, rel in SETS.items():
        cases = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        fam, part = ("b7", "cases") if name == "b7_cases" else ("b3", name.split("_")[1])
        kset = keys[fam][part]
        per_icu, per_c4 = {}, {}
        for reading, (w, s) in READINGS.items():
            same = 0
            icu_rows, c4_rows = [], []
            icu_stays = icu_prop = default_used = 0
            for c in cases:
                spec = frozen(PolicySpec.model_validate(c["spec"]))
                claim = ClaimInput.model_validate(c["claim"])
                with matching(waiting_period=w, sub_limit=s):
                    r = adjudicate(spec, claim)
                    now = r.payable_amount
                    key = kset.get(c["claim_id"], {}).get(reading)
                    same += key is not None and Decimal(key) == now
                    prop = sum((st.amount for st in r.steps
                                if st.rule_id == "room_rent_proportionate"), Decimal(0))
                    if claim.icu_days > 0:
                        icu_stays += 1
                        if prop > 0:
                            icu_prop += 1
                            alt = adjudicate(with_room(
                                spec, "proportionate_deduction_on_icu_stay", False),
                                claim).payable_amount
                            if alt != now:
                                icu_rows.append({"claim_id": c["claim_id"],
                                                 "stratum": c.get("stratum"),
                                                 "key": rs(now), "clause_7": rs(alt),
                                                 "difference": rs(alt - now)})
                    ex = spec.room_rent.proportionate_deduction_excluded_heads
                    if prop > 0 and (ex is None or ex.is_missing):
                        default_used += 1
                        heads = sorted(h.value for h in
                                       ChargeHead.default_proportionate_exempt()
                                       | {ChargeHead.INVESTIGATION})
                        alt = adjudicate(with_room(
                            spec, "proportionate_deduction_excluded_heads", heads),
                            claim).payable_amount
                        if alt != now:
                            c4_rows.append({"claim_id": c["claim_id"], "key": rs(now),
                                            "clause_4": rs(alt), "difference": rs(alt - now)})
            for rows, out, extra in ((icu_rows, per_icu,
                                      {"icu_stays": icu_stays,
                                       "icu_stays_with_proportionate_deduction": icu_prop}),
                                     (c4_rows, per_c4,
                                      {"proportionate_with_default_heads": default_used})):
                d = [Decimal(x["difference"]) for x in rows]
                out[reading] = {"claims": len(cases), "engine_equals_stored_key": same,
                                **extra, "would_move": len(rows),
                                "sum_difference": rs(sum(d, Decimal(0))),
                                "min_difference": rs(min(d, default=Decimal(0))),
                                "max_difference": rs(max(d, default=Decimal(0))),
                                "rows": rows}
        icu[name], c4[name] = per_icu, per_c4
    note = "keys unchanged; would_move = payable under the reading minus the stored key"
    icu["note"] = note
    c4["note"] = note
    return icu, c4


def _page_text(pdf: Path) -> list[str] | None:
    if not pdf.exists():
        return None
    from bima.parsing.wording_spec import read_pdf
    return [" ".join(p.split()) for p in read_pdf(pdf).pages]


def wordings() -> dict:
    lines = {r["doc_id"]: r for r in json.loads(LINES.read_text(encoding="utf-8"))["rows"]}
    ledger = {Path(e["spec"]).name: e for e in
              json.loads(PARSE.read_text(encoding="utf-8"))["documents"]
              if e.get("status") == "parsed"}
    rd = json.loads(RD.read_text(encoding="utf-8"))["d2_d3_policy_wording_carve_outs"]
    diff_billing = {r["doc_id"] for r in rd["differential_billing"]["rows"]}
    rd_ame = {r["doc_id"] for r in rd["associated_medical_expenses_excludes"]["rows"]}
    rows, quotes_checked, quotes_on_page = [], 0, 0
    for path in sorted(SPECS.glob("*.json")):
        s = json.loads(path.read_text(encoding="utf-8"))
        rr = s["room_rent"]
        ex, icu = rr["proportionate_deduction_excluded_heads"], rr.get(
            "proportionate_deduction_on_icu_stay") or {}
        from_def = bool(ex["evidence"]) and ex["evidence"][0].get(
            "clause_id") == "associated_medical_expenses_definition"
        if not (from_def or icu.get("value") is False):
            continue
        cat = lines.get(s["doc_id"], {}).get("category")
        evid = [e for e in (ex["evidence"] if from_def else []) + (icu.get("evidence") or [])]
        pages = _page_text(RAW / ledger[path.name]["file"]) if path.name in ledger else None
        on_page = None
        if pages is not None:
            on_page = all(" ".join(e["quote"].split()) in pages[e["page"] - 1] for e in evid)
            quotes_checked += 1
            quotes_on_page += on_page
        rows.append({
            "doc_id": s["doc_id"], "insurer": s["insurer"], "product": s["product_name"],
            "category": cat,
            "proportionate_applies": rr["proportionate_deduction_applies"]["value"],
            "room_cap_in_wording": rr["normal_room"]["value"] is not None,
            "icu_cap_in_wording": rr["icu"]["value"] is not None,
            "spared_heads": ex["value"] if from_def else None,
            "spared_heads_page": ex["evidence"][0]["page"] if from_def else None,
            "spared_heads_quote": ex["evidence"][0]["quote"] if from_def else None,
            "icu_carve_out_page": icu["evidence"][0]["page"] if icu.get("value") is False else None,
            "icu_carve_out_quote": icu["evidence"][0]["quote"] if icu.get("value") is False else None,
            "differential_billing_clause": s["doc_id"] in diff_billing,
            "quotes_on_their_page": on_page,
        })
    hosp = [r for r in rows if r["category"] == "hospitalisation"]
    spared = [r for r in rows if r["spared_heads"]]
    spared_hosp = [r for r in spared if r["category"] == "hospitalisation"]
    union_hosp = ({r["doc_id"] for r in hosp}
                  | {k for k in diff_billing if lines.get(k, {}).get("category") == "hospitalisation"})
    inclusive = sorted(k for k in rd_ame - {r["doc_id"] for r in spared})
    return {
        "documents_changed_by_parser": len(rows),
        "spared_heads_from_definition": {
            "documents": len(spared), "standalone_hospitalisation": len(spared_hosp),
            "all_four_clause_4_heads": sum(set(r["spared_heads"]) == {
                "pharmacy", "consumables", "implant", "investigation"} for r in spared),
            "with_proportionate_applies_true": sum(bool(r["proportionate_applies"]) for r in spared),
            "standalone_with_proportionate_applies_true": sum(
                bool(r["proportionate_applies"]) for r in spared_hosp),
        },
        "icu_carve_out": {
            "documents": sum(r["icu_carve_out_page"] is not None for r in rows),
            "standalone_hospitalisation": sum(r["icu_carve_out_page"] is not None for r in hosp)},
        "standalone_with_definition_or_icu_or_differential_billing": len(union_hosp),
        "rd_definition_hits_not_read_as_spared": [
            {"doc_id": k, "product": lines.get(k, {}).get("product"),
             "category": lines.get(k, {}).get("category")} for k in inclusive],
        "rd_definition_hits_note": (
            "RD's regex (any 'associated medical expenses' within 400 characters of "
            "pharmacy/consumable/implant/diagnostic) also matched inclusive definitions, "
            "which list diagnostics as scaled (Niva Bupa) or give no spared list; the "
            "parser reads only the negative 2020 form"),
        "quotes_checked_against_pdf": quotes_checked,
        "quotes_on_their_page": quotes_on_page,
        "rows": rows,
    }


def demo() -> dict:
    s = next(x for x in json.loads(SCENARIOS.read_text(encoding="utf-8"))
             if x["id"] == "icu_high_value")
    spec, claim = build_policy(s["policy"]), build_claim(s["claim"])
    out = {}
    for name, sp in (("record_silent", spec),
                     ("wording_carve_out", with_room(
                         spec, "proportionate_deduction_on_icu_stay", False))):
        r = adjudicate(sp, claim)
        out[name] = {"payable": rs(r.payable_amount),
                     "steps": [[st.rule_id, rs(st.amount)] for st in r.steps],
                     "clause_7_warning": [w for w in r.warnings if "clause 7" in w]}
    return out


def main() -> None:
    icu, c4 = sensitivity()
    payload = {"circular": circular(), "icu_clause_7": icu, "clause_4_default_heads": c4,
               "wordings": wordings(), "demo_icu_high_value": demo()}
    inputs = [p for p in (CIRCULAR, LINES, PARSE, RD, SCENARIOS,
                          *(ROOT / v for v in SETS.values()), *KEYS.values()) if p.exists()]
    write_json(OUT, payload, script=__file__, inputs=inputs)
    w = payload["wordings"]
    print(json.dumps({k: v for k, v in w.items() if k not in ("rows",)}, indent=1))
    for name in SETS:
        print(name, {r: (icu[name][r]["icu_stays"], icu[name][r]
                         ["icu_stays_with_proportionate_deduction"], icu[name][r]["would_move"],
                         icu[name][r]["engine_equals_stored_key"]) for r in READINGS},
              {r: (c4[name][r]["proportionate_with_default_heads"], c4[name][r]["would_move"])
               for r in READINGS})
    print(json.dumps(payload["demo_icu_high_value"], indent=1)[:1500])
    print(collections.Counter(c["found_on_page"] for c in payload["circular"]["clauses"].values())
          if payload["circular"].get("on_disk") else "circular not on disk")
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
