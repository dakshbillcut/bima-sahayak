"""Score every parsed policy, to the definitions fixed in `docs/SCORES.md`.

Produces `results/v1_scores.json` and the ranking table the UI reads.

    python scripts/run_policy_scores.py
    python scripts/run_policy_scores.py --specs DIR --out PATH   # e.g. an older spec set

Since 27 Nov 2026 (owner decision L6) every policy row carries its product
line (``bima.library``, from ``results/spec_product_lines.json``) and the
headline ``summary`` is computed on the **110 standalone hospitalisation
products**; ``summary_all_parsed`` keeps the same figures over every parsed
spec (130). Scoring itself is unchanged.

Nothing here chooses a weight. Weights, the claim basket and the handling of
unknown fields are all in `docs/SCORES.md`, which was committed before this
script existed.
"""
from __future__ import annotations

import hashlib
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima import library  # noqa: E402
from bima.parsing.wording_parser import _page_texts  # noqa: E402
from bima.reference.exclusions import STANDARD_EXCLUSIONS  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402
from bima.scoring.basket import BASKET, BASKET_B  # noqa: E402
from bima.scoring.scores import clarity, coverage, load_precision  # noqa: E402

SPECS = ROOT / "data" / "policy_specs" / "wordings"
WORDINGS = ROOT / "data" / "raw" / "health_wordings"
OUT = ROOT / "results" / "v1_scores.json"
LEDGER = ROOT / "results" / "v1_step1_parse.json"

TITLES = {e.code: e.title for e in STANDARD_EXCLUSIONS}


def pdf_index() -> dict[str, Path]:
    """{sha256 prefix: pdf}. Built once; hashing 211 PDFs takes a few seconds.

    A spec's `doc_id` is the first 16 hex characters of its source PDF's
    sha256 — confirmed against Track B's ledger, where `sha256` starts with the
    same string. Matching on the filename does not work: the spec's stem is a
    slug of insurer plus product, while the PDF's is the flattened source URL.
    """
    index: dict[str, Path] = {}
    for p in sorted(WORDINGS.glob("*.pdf")):
        try:
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
        except OSError:
            continue
        index[digest[:16]] = p
    return index


def source_pdf(spec: PolicySpec, index: dict[str, Path]) -> Path | None:
    return index.get(spec.doc_id)


def kendall_tau_b(a: dict[str, float], b: dict[str, float]) -> tuple[float, int]:
    """Kendall's tau-b over paired *scores*, handling ties properly.

    The first version of this compared two sorted orderings of doc ids. With
    only 8 distinct coverage scores across 35 policies, most pairs are tied,
    and sorting tied values produced the same arbitrary order in both baskets —
    so it returned exactly +1.000 and looked like perfect stability. It was
    measuring Python's sort being deterministic.

    tau-b counts a tied pair as neither concordant nor discordant and
    normalises by the number of pairs that are untied in both, which is the
    quantity actually wanted here.
    """
    keys = sorted(set(a) & set(b))
    concordant = discordant = tied_a = tied_b = 0
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            da = a[keys[i]] - a[keys[j]]
            db = b[keys[i]] - b[keys[j]]
            if da == 0 and db == 0:
                continue
            if da == 0:
                tied_a += 1
            elif db == 0:
                tied_b += 1
            elif (da > 0) == (db > 0):
                concordant += 1
            else:
                discordant += 1
    n0 = concordant + discordant
    denom = ((n0 + tied_a) * (n0 + tied_b)) ** 0.5
    return ((concordant - discordant) / denom if denom else 0.0), len(keys)


def summarise(rows: list[dict], alt: dict[str, float], eligible: list[str],
              precision: dict) -> dict:
    """The run's summary figures over ``rows`` (one population)."""
    scored_cov = [r for r in rows if r["coverage"]["score"] is not None]
    scored_cl = [r for r in rows if r["clarity"]]
    base = {r["doc_id"]: r["coverage"]["score"] for r in scored_cov}
    tau, n_paired = kendall_tau_b(base, {k: v for k, v in alt.items()
                                         if k in {r["doc_id"] for r in rows}})
    # Clarity under +/-25% weights (SCORES.md §5.7). Each component's weight
    # moves independently within +/-25%: scaling every weight by one common
    # factor is a monotone transform and cannot change any ranking.
    clarity_base = {r["doc_id"]: r["clarity"]["score"] for r in scored_cl}
    components = sorted({k for r in scored_cl for k in r["clarity"]["penalties"]})
    rng = random.Random(20261014)
    taus = []
    for _ in range(20):
        factors = {c: rng.uniform(0.75, 1.25) for c in components}
        shifted = {
            r["doc_id"]: max(0.0, 100.0 - sum(
                v * factors[k] for k, v in r["clarity"]["penalties"].items()))
            for r in scored_cl}
        t, _ = kendall_tau_b(clarity_base, shifted)
        taus.append(t)
    taus.sort()
    findings = Counter()
    for r in scored_cl:
        f = r["clarity"]["findings"]
        findings["no definitions section"] += not f.get("has_definitions_section")
        findings["dangling cross-reference"] += (f.get("dangling_references") or 0) > 0
        findings["discretionary language"] += bool(f.get("discretion_by_kind"))
        findings["standard exclusion without its code"] += bool(f.get("duplicated_standard"))
        findings["reference chains of depth >= 3"] += (f.get("deep_chains") or 0) > 0
        findings["undefined terms used more than once"] += (f.get("undefined_terms") or 0) > 0
    by_insurer = {}
    for ins in sorted({r["insurer"] for r in rows}):
        cl = [r["clarity"]["score"] for r in scored_cl if r["insurer"] == ins]
        cv = [r["coverage"]["score"] for r in scored_cov if r["insurer"] == ins]
        by_insurer[ins] = {"policies": sum(r["insurer"] == ins for r in rows),
                           "clarity_mean": round(sum(cl) / len(cl), 1) if cl else None,
                           "coverage_scored": len(cv),
                           "coverage_mean": round(sum(cv) / len(cv), 1) if cv else None}
    cov_scores = [r["coverage"]["score"] for r in scored_cov]
    cl_scores = [r["clarity"]["score"] for r in scored_cl]
    return {
        "n_specs": len(rows),
        "n_clarity_scored": len(scored_cl),
        "n_coverage_scored": len(scored_cov),
        "n_no_room_rule": len(rows) - len(scored_cov),
        "n_no_text": len(rows) - len(scored_cl),
        "eligible_detectors": eligible,
        "excluded_detectors": [d for d in precision if d not in eligible],
        "basket_size": len(BASKET),
        "kendall_tau_b_vs_basket_b": round(tau, 4),
        "tau_paired_on": n_paired,
        "distinct_coverage_scores": len(set(base.values())),
        "distinct_coverage_scores_basket_b": len({alt[k] for k in base if k in alt}),
        "clarity_tau_b_under_weight_perturbation": {
            "draws": len(taus), "min": round(taus[0], 4), "median": round(taus[len(taus) // 2], 4),
            "max": round(taus[-1], 4)} if taus else None,
        "clarity_mean": round(sum(cl_scores) / len(cl_scores), 2) if cl_scores else None,
        "clarity_range": [min(cl_scores), max(cl_scores)] if cl_scores else None,
        "coverage_mean": round(sum(cov_scores) / len(cov_scores), 2) if cov_scores else None,
        "coverage_range": [min(cov_scores), max(cov_scores)] if cov_scores else None,
        "mean_defaults_used": (
            round(sum(r["coverage"]["n_defaults"] for r in scored_cov)
                  / len(scored_cov), 2) if scored_cov else None),
        "findings_policies": dict(findings),
        "by_insurer": by_insurer,
    }


def main() -> None:
    args = sys.argv[1:]
    specs_dir = Path(args[args.index("--specs") + 1]) if "--specs" in args else SPECS
    out = Path(args[args.index("--out") + 1]) if "--out" in args else OUT
    precision = load_precision()
    eligible = [d for d, e in precision.items() if e.get("precision", 0) >= 0.80]
    print(f"detectors eligible to score: {eligible or 'NONE'}")
    if not precision:
        print("  no precision file; run scripts/check_detector_precision.py "
              "first. No detector will count toward clarity.")

    print("indexing wording PDFs by hash...")
    index = pdf_index()
    print(f"  {len(index)} PDFs indexed")
    spec_files = sorted(specs_dir.glob("*.json"))
    print(f"{len(spec_files)} specs to score\n")

    rows = []
    no_text = no_room_rule = 0
    for i, f in enumerate(spec_files, 1):
        spec = PolicySpec.model_validate_json(f.read_text(encoding="utf-8"))
        pdf = source_pdf(spec, index)

        cl = None
        if pdf:
            try:
                pages, _ = _page_texts(pdf)
                cl = clarity("\n".join(pages), str(pdf.name), TITLES, precision)
            except Exception as exc:                             # noqa: BLE001
                print(f"  ! {f.name}: clarity failed ({type(exc).__name__})")
        if cl is None:
            no_text += 1

        cov = coverage(spec)
        if cov.score is None:
            no_room_rule += 1

        rows.append({
            "doc_id": spec.doc_id,
            "insurer": spec.insurer,
            "product": spec.product_name,
            "uin": spec.uin,
            **library.describe(spec.doc_id),
            "clarity": cl.as_dict() if cl else None,
            "coverage": cov.as_dict(),
        })
        if i % 25 == 0:
            print(f"  {i}/{len(spec_files)}")

    # Sensitivity: the same policies under the second basket (SCORES.md §5.7).
    print("\nsensitivity: re-scoring under basket B")
    alt = {}
    for f in spec_files:
        spec = PolicySpec.model_validate_json(f.read_text(encoding="utf-8"))
        c = coverage(spec, BASKET_B)
        if c.score is not None:
            alt[spec.doc_id] = c.score

    summary = summarise([r for r in rows if r["product_line"] == library.STANDALONE], alt,
                        eligible, precision)
    summary_all = summarise(rows, alt, eligible, precision)
    summary["population"] = "110 standalone hospitalisation products (owner decision L6)"
    summary_all["population"] = "every parsed spec"
    summary["n_parsed"] = len(rows)
    summary["product_lines"] = dict(sorted(Counter(r["product_line"] for r in rows).items()))

    for name, sm in (("standalone hospitalisation", summary), ("all parsed", summary_all)):
        print(f"\n  [{name}]")
        print(f"  clarity scored  : {sm['n_clarity_scored']}/{sm['n_specs']}"
              f"  mean {sm['clarity_mean']}")
        print(f"  coverage scored : {sm['n_coverage_scored']}/{sm['n_specs']}"
              f"  mean {sm['coverage_mean']}")
        print(f"  no room rule    : {sm['n_no_room_rule']}  (coverage not available)")
        print(f"  distinct coverage scores: {sm['distinct_coverage_scores']}")
        print(f"  Kendall tau-b vs basket B: {sm['kendall_tau_b_vs_basket_b']:+.3f} "
              f"(on {sm['tau_paired_on']} policies)")

    write_json(out, {"summary": summary, "summary_all_parsed": summary_all, "policies": rows,
                     "on_screen": (
                         "These scores describe the wording and the money paid "
                         "on a standard set of claims. They are not a "
                         "recommendation to buy or not buy a policy.")},
               script=__file__, seed=None, inputs=[LEDGER, library.PRODUCT_LINES])
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
