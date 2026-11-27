"""A7 evaluation: IRR against Excel, the parser on a grid of synthetic illustrations,
the printed-net-yield relation, and the LifeSpec join.

No API calls, no model, nothing tuned. Every illustration here is synthetic
(``bima.ulip.synthetic``); no real filled-in illustration was available
(``reports/A7_ulip.md``, "Real illustrations").

    python scripts/eval_a7_ulip.py        # writes results/a7_ulip_eval.json
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import stamp  # noqa: E402
from bima.ulip import analyse, finance, parse, products, synthetic  # noqa: E402

EXCEL = ROOT / "tests" / "data" / "ulip_irr_excel.json"
OUT = ROOT / "results" / "a7_ulip_eval.json"
FIELDS = ("year", "premium", "mortality", "other_charges", "gst", "fund_end", "surrender",
          "death_benefit")


def excel_check() -> dict:
    cases = json.loads(EXCEL.read_text(encoding="utf-8"))["cases"]
    diffs = []
    for c in cases:
        mine = finance.irr([(float(t), float(a)) for t, a in enumerate(c["flows"])])
        diffs.append({"id": c["id"], "excel": c["excel_irr"], "bima": mine,
                      "abs_diff": abs(mine - c["excel_irr"])})
    within = sum(d["abs_diff"] < 1e-7 for d in diffs)
    return {"n": len(cases), "within_1e-7": within,
            "max_abs_diff": max(d["abs_diff"] for d in diffs),
            "method": "Excel 16.0 IRR() over COM (checked by code, not by hand)", "cases": diffs}


def grid() -> list[tuple[str, object]]:
    out = []
    for prem, (ppt, term), age, scale in itertools.product(
            (24000, 100000, 250000), ((5, 10), (10, 15), (10, 20), (15, 25)), (25, 40, 52),
            (0.6, 1.0, 1.6)):
        out.append(("linked", synthetic.ulip(premium=prem, premium_term=ppt, policy_term=term,
                                             age=age, sum_assured=10 * prem,
                                             charges=synthetic.UlipCharges().scaled(scale))))
    for prem, (ppt, term), mult in itertools.product(
            (24000, 100000), ((5, 10), (10, 15), (12, 20)), (1.2, 1.5, 1.8)):
        out.append(("non_linked", synthetic.endowment(
            premium=prem, premium_term=ppt, policy_term=term, age=35, sum_assured=10 * prem,
            maturity=round(prem * ppt * mult))))
    return out


def parser_check() -> dict:
    ok_rows = all_rows = ok_ills = 0
    irr_equal = 0
    gaps = []
    items = grid()
    for kind, ill in items:
        text = (synthetic.render_annexure_1(ill) if kind == "linked"
                else synthetic.render_annexure_6(ill))
        got = parse.parse_text(text)["illustration"]
        good = got is not None
        if good:
            for sc in ill.scenarios:
                for a, b in zip(sc.rows, got.scenario(sc.label).rows, strict=False):
                    all_rows += 1
                    fields = FIELDS if kind == "linked" else (
                        "year", "premium", "maturity_benefit", "death_benefit", "surrender")
                    same = all(getattr(a, f) == getattr(b, f) for f in fields)
                    ok_rows += same
                    good &= same
                good &= len(sc.rows) == len(got.scenario(sc.label).rows)
            good &= (got.policy_term, got.premium_term, got.annual_premium) == (
                ill.policy_term, ill.premium_term, ill.annual_premium)
            a1 = [s["irr_pct"] for s in analyse.analyse(ill)["scenarios"]]
            a2 = [s["irr_pct"] for s in analyse.analyse(got)["scenarios"]]
            irr_equal += a1 == a2
        ok_ills += good
        if kind == "linked":
            eight = analyse.analyse(ill)["scenarios"][1]
            gaps.append(eight["net_yield_gap_pp"])
    n = len(items)
    ci = wilson(ok_ills, n)
    return {"illustrations": n, "linked": sum(k == "linked" for k, _ in items),
            "non_linked": sum(k != "linked" for k, _ in items),
            "exact_illustrations": ok_ills, "exact_wilson95": [ci.lo, ci.hi],
            "rows": all_rows, "exact_rows": ok_rows, "same_irr_after_parsing": irr_equal,
            "net_yield_at_or_above_irr": sum(g >= 0 for g in gaps), "linked_n": len(gaps),
            "net_yield_gap_pp": {"min": min(gaps), "max": max(gaps),
                                 "median": sorted(gaps)[len(gaps) // 2]},
            "note": ("Round trip on the project's own synthetic renderer: shows the parser reads "
                     "the prescribed layout it was written for, not that it reads real "
                     "insurers' PDFs.")}


def lifespec_check() -> dict:
    docs = products._lifespec()["documents"]
    uins = sorted({d["uin"] for d in docs})
    listed = [u for u in uins if products.listed(u)]
    linked = [d for d in docs if d["linked"]["value"]]
    fmc = [d for d in linked if d["charges"]["fund_management_pct_pa"]["value"] is not None]
    fl = [d for d in docs if d["free_look_days"]["value"] is not None]
    return {"documents": len(docs), "uins": len(uins), "uins_on_irdai_list": len(listed),
            "linked_documents": len(linked), "linked_with_fmc_stated": len(fmc),
            "with_free_look": len(fl),
            "free_look_under_30": sum(d["free_look_days"]["value"] < 30 for d in fl)}


def main() -> None:
    body = {"excel_irr": excel_check(), "parser_round_trip": parser_check(),
            "lifespec": lifespec_check(),
            "real_illustrations": {
                "held_pdfs_scanned": 2525, "filled_in_illustrations_found": 0,
                "insurer_pages_tried": 5, "blocked": 3, "fetched_without_a_text_sample": 2,
                "log": "data/ulip/fetch_log.csv"},
            "_provenance": stamp(script=__file__, inputs=[EXCEL, products.LIFESPEC])}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(body, indent=1, default=str) + "\n", encoding="utf-8", newline="\n")
    e, p, ls = body["excel_irr"], body["parser_round_trip"], body["lifespec"]
    print(f"Excel IRR: {e['within_1e-7']}/{e['n']} within 1e-7, max diff {e['max_abs_diff']:.2e}")
    print(f"Parser: {p['exact_illustrations']}/{p['illustrations']} exact, "
          f"{p['exact_rows']}/{p['rows']} rows; net yield >= IRR in "
          f"{p['net_yield_at_or_above_irr']}/{p['linked_n']}; gap {p['net_yield_gap_pp']}")
    print(f"LifeSpec: {ls}")


if __name__ == "__main__":
    main()
