"""Score every parsed policy, to the definitions fixed in `docs/SCORES.md`.

Produces `results/v1_scores.json` and the ranking table the UI reads.

    python scripts/run_policy_scores.py

Nothing here chooses a weight. Weights, the claim basket and the handling of
unknown fields are all in `docs/SCORES.md`, which was committed before this
script existed.
"""
from __future__ import annotations

import hashlib
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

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


def main() -> None:
    precision = load_precision()
    eligible = [d for d, e in precision.items() if e.get("precision", 0) >= 0.80]
    print(f"detectors eligible to score: {eligible or 'NONE'}")
    if not precision:
        print("  no precision file; run scripts/check_detector_precision.py "
              "first. No detector will count toward clarity.")

    print("indexing wording PDFs by hash...")
    index = pdf_index()
    print(f"  {len(index)} PDFs indexed")
    spec_files = sorted(SPECS.glob("*.json"))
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
            "clarity": cl.as_dict() if cl else None,
            "coverage": cov.as_dict(),
        })
        if i % 25 == 0:
            print(f"  {i}/{len(spec_files)}")

    scored_cov = [r for r in rows if r["coverage"]["score"] is not None]
    scored_cl = [r for r in rows if r["clarity"]]

    # Sensitivity: the same policies under the second basket (SCORES.md §5.7).
    print("\nsensitivity: re-scoring under basket B")
    alt = {}
    for f in spec_files:
        spec = PolicySpec.model_validate_json(f.read_text(encoding="utf-8"))
        c = coverage(spec, BASKET_B)
        if c.score is not None:
            alt[spec.doc_id] = c.score

    base = {r["doc_id"]: r["coverage"]["score"] for r in scored_cov}
    tau, n_paired = kendall_tau_b(base, alt)

    distinct_a = len(set(base.values()))
    distinct_b = len(set(alt.values()))

    # Clarity under +/-25% weights (SCORES.md §5.7). The penalties are already
    # recorded per policy, so perturbing is arithmetic on those rather than a
    # re-parse of 133 PDFs.
    print("sensitivity: clarity with each weight perturbed independently")
    clarity_base = {r["doc_id"]: r["clarity"]["score"] for r in scored_cl}
    components = sorted({k for r in scored_cl for k in r["clarity"]["penalties"]})
    rng = random.Random(20261014)
    taus = []
    for _ in range(20):
        # Each component's weight moves independently within +/-25%. Scaling
        # every weight by one common factor, as the first version of this did,
        # is a monotone transform of the total and cannot change any ranking:
        # it returned +1.000 and tested nothing.
        factors = {c: rng.uniform(0.75, 1.25) for c in components}
        shifted = {
            r["doc_id"]: max(0.0, 100.0 - sum(
                v * factors[k] for k, v in r["clarity"]["penalties"].items()))
            for r in scored_cl}
        t, _ = kendall_tau_b(clarity_base, shifted)
        taus.append(t)
    taus.sort()
    clarity_tau = {"draws": len(taus), "min": round(taus[0], 4),
                   "median": round(taus[len(taus) // 2], 4),
                   "max": round(taus[-1], 4)}
    print(f"  tau-b over {len(taus)} draws: min {taus[0]:+.3f}, "
          f"median {taus[len(taus) // 2]:+.3f}, max {taus[-1]:+.3f}")

    summary = {
        "n_specs": len(rows),
        "n_clarity_scored": len(scored_cl),
        "n_coverage_scored": len(scored_cov),
        "n_no_room_rule": no_room_rule,
        "n_no_text": no_text,
        "eligible_detectors": eligible,
        "excluded_detectors": [d for d in precision if d not in eligible],
        "basket_size": len(BASKET),
        "kendall_tau_b_vs_basket_b": round(tau, 4),
        "tau_paired_on": n_paired,
        "distinct_coverage_scores": distinct_a,
        "distinct_coverage_scores_basket_b": distinct_b,
        "clarity_tau_b_under_weight_perturbation": clarity_tau,
        "clarity_mean": (round(sum(r["clarity"]["score"] for r in scored_cl)
                               / len(scored_cl), 2) if scored_cl else None),
        "coverage_mean": (round(sum(r["coverage"]["score"] for r in scored_cov)
                                / len(scored_cov), 2) if scored_cov else None),
        "mean_defaults_used": (
            round(sum(r["coverage"]["n_defaults"] for r in scored_cov)
                  / len(scored_cov), 2) if scored_cov else None),
    }

    print(f"\n  clarity scored  : {summary['n_clarity_scored']}/{len(rows)}"
          f"  mean {summary['clarity_mean']}")
    print(f"  coverage scored : {summary['n_coverage_scored']}/{len(rows)}"
          f"  mean {summary['coverage_mean']}")
    print(f"  no room rule    : {no_room_rule}  (coverage not available)")
    print(f"  mean defaults   : {summary['mean_defaults_used']}")
    print(f"  distinct coverage scores: {distinct_a} across "
          f"{len(scored_cov)} policies")
    print(f"  Kendall tau-b vs basket B: {tau:+.3f} (on {n_paired} policies)")

    write_json(OUT, {"summary": summary, "policies": rows,
                     "on_screen": (
                         "These scores describe the wording and the money paid "
                         "on a standard set of claims. They are not a "
                         "recommendation to buy or not buy a policy.")},
               script=__file__, seed=None, inputs=[LEDGER])
    print(f"\n-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
