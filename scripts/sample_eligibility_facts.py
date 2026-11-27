"""Fill rates of the eligibility facts, and a fixed-seed sample for a precision check.

Eligibility facts (entry ages, sum-insured options, maternity) were added to
the wording parser on 27 Nov 2026 for A1's ``filter_eligible`` (TASKS.md,
NEEDS-B). This script

1. measures, over the 130 parsed specs and over the 110 standalone
   hospitalisation products (``results/spec_product_lines.json``), how often
   each fact is stated, and
2. draws a fixed-seed sample of filled values, stratified by field, for a
   reader to check against the source page. The labels are kept in
   ``LABELS`` below, with the reason for every one judged wrong.

    python scripts/sample_eligibility_facts.py            # fill rates + sample
    python scripts/sample_eligibility_facts.py --show     # print the sample to label
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

SPECS = ROOT / "data" / "policy_specs" / "wordings"
LINES = ROOT / "results" / "spec_product_lines.json"
OUT = ROOT / "results" / "eligibility_facts.json"
#: Sample 1 (seed 20261127) was labelled on the parser at 57a94a9; its nine
#: errors were fixed after (post-hoc, so that sample no longer measures the
#: parser). Sample 2 (seed 20261128) was drawn and labelled after the fixes and
#: is the current estimate.
SEED = 20261128
SAMPLE_1_AS_MEASURED = {
    "seed": 20261127, "parser_commit": "57a94a9", "correct": 40, "labelled": 49,
    "precision": 0.816, "wilson95": [0.686, 0.9],
    "by_group": {"entry_ages": "12/12", "sum_insured_options": "8/10", "maternity_cover": "12/15",
                 "maternity_waiting_months": "5/6", "maternity_sub_limit": "3/6"},
    "errors_fixed_after": [
        "Activ One sum-insured lists were a feature's applicable sums insured (2)",
        "maternity read 'base' where it is an optional benefit (Care Classic, Ultimate Care)",
        "Star Flexi maternity 'base' (an add-on; not fixed in the parser, labelled rider in the library)",
        "Heartbeat maternity wait 48 was HIV / AIDS's",
        "maternity limit varying by plan column; % cap with rupee maximum; per policy period read as per event"],
}

FIELDS = ["entry_age_min", "entry_age_max", "child_entry_age_min", "child_entry_age_max",
          "sum_insured_options", "maternity_cover", "maternity_waiting_months",
          "maternity_sub_limit"]
#: Sample size per field group (all filled values when fewer).
PER_GROUP = {"entry_ages": 12, "sum_insured_options": 10, "maternity_cover": 15,
             "maternity_waiting_months": 6, "maternity_sub_limit": 6}


def group_of(field: str) -> str:
    return "entry_ages" if "entry_age" in field else field


#: sample id -> (correct?, reason). Judged by the agent (27 Nov 2026) by reading
#: the quoted span and its page in the PDF text; for "excluded" maternity, by
#: searching the whole document for maternity, delivery and pregnancy cover.
#: Not checked by a person.
LABELS_SAMPLE_1: dict[str, tuple[bool, str]] = {
    # entry ages (12/12)
    "0d5808eb960a557b:entry_age_max": (True, "benefit table: 'Minimum - 18 years Maximum - No capping'"),
    "c9baf8e38cb5b530:child_entry_age_max": (True, "dependent children 'between the age 3 months to 25 years'"),
    "536230f4b66c7bbb:entry_age_max": (True, "'Maximum entry age under the policy is 65years'"),
    "5af2c7d73d1da155:entry_age_max": (True, "'Entry age for Adults is 18 years - 65 Years'"),
    "9dcb37dbebc9e6d6:child_entry_age_min": (True, "'between the ages of day one to 18 years'"),
    "351b69e0dcafbdce:child_entry_age_min": (True, "'Dependent Child ... - 91 Days to 25 Years'"),
    "351b69e0dcafbdce:entry_age_max": (True, "'Maximum - No capping' in the entry-age rows"),
    "5af2c7d73d1da155:child_entry_age_min": (True, "'from 91 days to 21 years ... for children'"),
    "73ff738922e11968:entry_age_max": (True, "'Maximum - No capping' in the entry-age rows"),
    "536230f4b66c7bbb:child_entry_age_min": (True, "'between the ages of 91days to 18 years'"),
    "5af2c7d73d1da155:child_entry_age_max": (True, "'from 91 days to 21 years ... for children'"),
    "233881d6a4361174:child_entry_age_min": (True, "'Dependent Child ... - 91 days to 25 years'"),
    # sum-insured options (8/10)
    "b54af2ed017bbeda:sum_insured_options": (True, "union of the plans' Base Sum Insured lists, pp. 52-54"),
    "10c99ba09f666f6d:sum_insured_options": (True, "union of the plans' Base Sum Insured lists, pp. 54-56"),
    "73ff738922e11968:sum_insured_options": (False, "p. 47 lists are the sums insured one feature applies to "
                                             "('Applicable Base Sum Insured Options - INR 10 ... 25 Lacs'); "
                                             "the product goes to 6 crore (p. 46 band table); 50 Lacs also dropped"),
    "02d3b6d0f32c5088:sum_insured_options": (True, "'Sum Insured : 2L / 3L/ 4L/ 5L/ 7L/ 10L'"),
    "c753cf63930f44a7:sum_insured_options": (True, "'Sum Insured : 1L,2L,...,600L'"),
    "3094729709966717:sum_insured_options": (True, "'Sum Insured : 3 Lac / 5 Lac'"),
    "b091f2c5cae5b178:sum_insured_options": (True, "'Sum Insured : 25 L/50 L/ ... 600 L'"),
    "ff39c0cdebc10f8b:sum_insured_options": (True, "'Sum Insured : Rs. 2Lacs/5 Lacs /10 Lacs'"),
    "0fea69c1f8cb142a:sum_insured_options": (True, "'Sum Insured : 2L/3L/4L/5L/7L/10L'"),
    "351b69e0dcafbdce:sum_insured_options": (False, "as Activ One MAX: a feature's applicable sums insured, not the menu"),
    # maternity cover (12/15; base v. optional v. excluded)
    "f957c1f3b420bff8:maternity_cover": (True, "Excl18; no other maternity, delivery or pregnancy cover in the document"),
    "0d5808eb960a557b:maternity_cover": (True, "'Optional Covers Maternity Cover', p. 47"),
    "12a4b013d4e975a8:maternity_cover": (True, "Excl 18; no other maternity or delivery cover"),
    "afe91f7446ed4dfc:maternity_cover": (True, "II(13) 'Delivery and New Born' is a base coverage row"),
    "c7129fd19a356f30:maternity_cover": (True, "Excl18; other mentions are hospital names and a day-care list"),
    "d5cf46c29f5de98d:maternity_cover": (True, "Excl 18; no other maternity or delivery cover"),
    "fc7bc8757c2eed81:maternity_cover": (True, "Excl 18; no other maternity or delivery cover"),
    "e694b13914542855:maternity_cover": (False, "read 'base'; it is an Optional Benefit (3.2.x, 'if Opted', p. 5)"),
    "f187fca7e07842df:maternity_cover": (True, "Excl18; no other maternity cover"),
    "cb42f5537482f39d:maternity_cover": (True, "Excl18; no other maternity cover"),
    "fdb48e0556c84d28:maternity_cover": (False, "read 'base'; Star Flexi is an add-on whose covers are each opted"),
    "5af2c7d73d1da155:maternity_cover": (True, "Excl18; 'normal vaginal delivery' only in the day-care list"),
    "b6d9630a263af9f1:maternity_cover": (False, "read 'base'; 3.2.14 sits under 'Optional Benefits' (3.1.8 heading)"),
    "f61f51ba13fe8a0e:maternity_cover": (True, "'Available only under Gold Plan 16. Delivery Expenses'"),
    "1037793484539a87:maternity_cover": (True, "Excl 18; only new-born cover, no delivery cover"),
    # maternity waiting period (5/6)
    "f4723651c24dbe7f:maternity_waiting_months": (True, "plan table: maternity 'after a Waiting Period of 48 months'"),
    "10c99ba09f666f6d:maternity_waiting_months": (False, "48 is 'HIV / AIDS (waiting period of 4 years)', the next row"),
    "e694b13914542855:maternity_waiting_months": (True, "'Waiting period of 24 months is applicable'"),
    "c9baf8e38cb5b530:maternity_waiting_months": (True, "'after a waiting period of 48 months'"),
    "203610da16d1069e:maternity_waiting_months": (True, "'Maternity & New Born Cover : 24 months (if Opted)'"),
    "39e454dea561b744:maternity_waiting_months": (True, "'after a waiting period of 36 months'"),
    # maternity sub-limit (3/6)
    "536230f4b66c7bbb:maternity_sub_limit": (True, "'automatic maternity cover upto 10% of the Sum Insured'"),
    "7377ec73b8a13a54:maternity_sub_limit": (False, "'up to Rs 1 Lac up to Rs 2 Lac': varies by plan column"),
    "f61f51ba13fe8a0e:maternity_sub_limit": (True, "'up to Rs.30,000/- per delivery'"),
    "233881d6a4361174:maternity_sub_limit": (True, "'Domestic Maternity Cover up to INR 1 Lac'"),
    "9dcb37dbebc9e6d6:maternity_sub_limit": (False, "'10% of the Sum Insured max 2 lakhs': the rupee maximum is dropped"),
    "dee7ad7164961f85:maternity_sub_limit": (False, "amount right but per policy period, recorded per event"),
}


#: Sample 2 labels (seed 20261128), same method.
LABELS: dict[str, tuple[bool, str]] = {
    "83bc85d8b8c0b095:entry_age_max": (True, "'Maximum - No capping' in the entry-age rows"),
    "233881d6a4361174:entry_age_min": (True, "'Minimum - 18 years'"),
    "233881d6a4361174:entry_age_max": (True, "'Maximum - No capping'"),
    "0d5808eb960a557b:child_entry_age_max": (True, "'Dependent Child ... - 91 days to 25 years'"),
    "d0eeff62adc29d61:entry_age_min": (True, "'Minimum Entry Age Maximum Entry Age 1 day No Limit'"),
    "73ff738922e11968:entry_age_max": (True, "'Maximum - No capping'"),
    "73ff738922e11968:child_entry_age_min": (True, "'91 Days to 25 Years'"),
    "73ff738922e11968:child_entry_age_max": (True, "'91 Days to 25 Years'"),
    "9dcb37dbebc9e6d6:entry_age_max": (True, "'There is no Minimum or Maximum entry age'"),
    "0d5808eb960a557b:entry_age_min": (True, "'Minimum - 18 years'"),
    "536230f4b66c7bbb:child_entry_age_max": (True, "'between the ages of 91days to 18 years'"),
    "60e1958726019987:child_entry_age_min": (True, "'between the age 3 months to 25 years'"),
    "0fea69c1f8cb142a:sum_insured_options": (True, "'Sum Insured : 2L/3L/4L/5L/7L/10L'"),
    "c753cf63930f44a7:sum_insured_options": (True, "'Sum Insured : 1L,...,600L'"),
    "a284044647d63264:sum_insured_options": (True, "'Sum Insured : 50k to 10L (in multiple of 50k)'"),
    "3094729709966717:sum_insured_options": (True, "'Sum Insured : 3 Lac / 5 Lac'"),
    "b54af2ed017bbeda:sum_insured_options": (True, "union of the plans' Base Sum Insured lists"),
    "10c99ba09f666f6d:sum_insured_options": (True, "union of the plans' Base Sum Insured lists"),
    "9dcb37dbebc9e6d6:sum_insured_options": (True, "union of the plans' 'Coverage options of' lists, p. 9"),
    "32629c317b812672:sum_insured_options": (True, "union of the plans' Base Sum Insured lists"),
    "02d3b6d0f32c5088:sum_insured_options": (True, "'Sum Insured : 2L / 3L/ 4L/ 5L/ 7L/ 10L'"),
    "65fa88838c14c193:sum_insured_options": (True, "union of the plans' Base Sum Insured lists"),
    "2c21db03e0bae8e8:maternity_cover": (True, "listed under 'Optional Benefits'"),
    "4cac748cb130ac53:maternity_cover": (True, "3.10 Maternity Benefit in every plan, with plan-specific limits"),
    "ea422d346f408aef:maternity_cover": (True, "Excl18; no other maternity cover"),
    "a273ce33a0dd1cc5:maternity_cover": (True, "3.2.15 under Optional Benefits"),
    "a52f33cc10034bfe:maternity_cover": (True, "Excl18; other mentions are hospital names and mid-term inclusion on childbirth"),
    "e15000a42b5605d9:maternity_cover": (True, "Excl18; no other maternity cover"),
    "74b557a07bafce4b:maternity_cover": (True, "Excl 18; no other maternity or delivery cover in the CIS"),
    "351b69e0dcafbdce:maternity_cover": (True, "Excl18; other mentions are infertility definitions"),
    "20177e7a868fca96:maternity_cover": (True, "Excl18; no other maternity cover"),
    "ee9fb17e9ff7051b:maternity_cover": (True, "Excl 18; no other maternity or delivery cover in the CIS"),
    "73ff738922e11968:maternity_cover": (True, "Excl18; other mentions are infertility definitions"),
    "e23b442094d63eb5:maternity_cover": (True, "Excl 18; an out-patient product"),
    "4bce1a10ebf35729:maternity_cover": (True, "2.7 Maternity Benefit, 'We will indemnify'"),
    "370410981cd3f512:maternity_cover": (True, "Excl 18; no other maternity cover"),
    "a86704a75bcddc54:maternity_cover": (True, "Excl18; no other maternity cover"),
    "203610da16d1069e:maternity_waiting_months": (True, "'Maternity & New Born Cover : 24 months (if Opted)'"),
    "3094729709966717:maternity_waiting_months": (False, "9 months is Joy Today only; Joy Tomorrow is 2 years (same sentence)"),
    "2c21db03e0bae8e8:maternity_waiting_months": (True, "'Waiting period : 9 months'"),
    "39e454dea561b744:maternity_waiting_months": (True, "'after a waiting period of 36 months'"),
    "c9baf8e38cb5b530:maternity_waiting_months": (True, "'after a waiting period of 48 months'"),
    "f4723651c24dbe7f:maternity_waiting_months": (True, "plan table: 'after a Waiting Period of 48 months'"),
    "dee7ad7164961f85:maternity_sub_limit": (True, "'up to Rs.50,000/- per policy period'"),
    "f61f51ba13fe8a0e:maternity_sub_limit": (True, "'up to Rs.30,000/- per delivery'"),
    "536230f4b66c7bbb:maternity_sub_limit": (True, "'automatic maternity cover upto 10% of the Sum Insured'"),
    "9b577e1226bbfde5:maternity_sub_limit": (True, "'up to 10% of the Sum Insured is payable'"),
}


def main() -> None:
    show = "--show" in sys.argv
    lines = {r["doc_id"]: r["category"] for r in json.loads(LINES.read_text(encoding="utf-8"))["rows"]}
    specs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(SPECS.glob("*.json"))]
    hosp = [s for s in specs if lines.get(s["doc_id"]) == "hospitalisation"]

    def fill(pop: list[dict]) -> dict:
        out = {f: sum(s.get(f, {}).get("value") is not None for s in pop) for f in FIELDS}
        out["any_entry_age"] = sum(any(s.get(f, {}).get("value") is not None for f in FIELDS[:4])
                                   for s in pop)
        return {k: {"n": v, "of": len(pop), "rate": round(v / len(pop), 3)} for k, v in out.items()}

    values = Counter((s["maternity_cover"]["value"] or "not stated") for s in hosp)

    filled = [(s, f) for s in specs for f in FIELDS if s.get(f, {}).get("value") is not None]
    rng = random.Random(SEED)
    sample = []
    for g, k in PER_GROUP.items():
        pool = [(s, f) for s, f in filled if group_of(f) == g]
        pool.sort(key=lambda sf: (sf[0]["doc_id"], sf[1]))
        for s, f in rng.sample(pool, min(k, len(pool))):
            ev = s[f]["evidence"]
            sid = f"{s['doc_id']}:{f}"
            item = {"id": sid, "product": s["product_name"], "field": f, "value": s[f]["value"],
                    "pages": [e["page"] for e in ev], "quote": ev[0]["quote"] if ev else None,
                    "category": lines.get(s["doc_id"])}
            if sid in LABELS:
                item["correct"], item["reason"] = LABELS[sid]
            sample.append(item)
    by_group = {}
    for g in PER_GROUP:
        items = [i for i in sample if group_of(i["field"]) == g and "correct" in i]
        k = sum(i["correct"] for i in items)
        ci = wilson(k, len(items)) if items else None
        by_group[g] = {"correct": k, "labelled": len(items), "precision": round(k / len(items), 3)
                       if items else None, "wilson95": [round(ci.lo, 3), round(ci.hi, 3)] if ci else None}
    lab = [i for i in sample if "correct" in i]
    k = sum(i["correct"] for i in lab)
    overall = {"correct": k, "labelled": len(lab), "sampled": len(sample)}
    if lab:
        ci = wilson(k, len(lab))
        overall.update(precision=round(k / len(lab), 3), wilson95=[round(ci.lo, 3), round(ci.hi, 3)])
    if show:
        for i in sample:
            print(json.dumps(i, ensure_ascii=False, default=str))
    write_json(OUT, {
        "fill_rate_all_130": fill(specs),
        "fill_rate_110_hospitalisation": fill(hosp),
        "maternity_cover_values_110": dict(values),
        "precision_sample": {"seed": SEED, "per_group": PER_GROUP, "method": (
            "fixed-seed sample of filled values, stratified by field group; each judged by the "
            "agent against the quoted span and its page in the PDF text (for maternity "
            "'excluded', the whole document was searched for maternity, delivery and pregnancy "
            "cover). Not checked by a person."),
            "by_group": by_group, "overall": overall, "items": sample},
        "sample_1_as_measured": SAMPLE_1_AS_MEASURED,
        "sample_2_overlap_with_sample_1": sorted(set(LABELS) & set(LABELS_SAMPLE_1)),
    }, script=__file__, seed=SEED, inputs=[LINES])
    print(json.dumps({"fill_110": fill(hosp), "precision": by_group, "overall": overall}, indent=1))


if __name__ == "__main__":
    main()
