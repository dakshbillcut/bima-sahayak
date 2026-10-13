"""Phase 6: dispute-proneness detectors over the health wordings.

Two halves, and the second is the one that can fail:

  1. Run D1-D4 over the 93 health wordings and report the distribution.
  2. Test whether the detector counts predict anything about how claims under
     those policies are actually decided.

The second half needs a join between wordings and awards, and the only key
available is the insurer. That is a coarse join and the sample is small, so the
predictive test is reported with its power rather than as a result on its own.
A null here is expected and is reported either way.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.stats import cluster_bootstrap, wilson  # noqa: E402
from bima.parsing.dispute_signals import analyse  # noqa: E402
from bima.runprov import write_json  # noqa: E402

FINDINGS = ROOT / "data" / "processed" / "wording_findings.jsonl"
WORDINGS = ROOT / "data" / "raw" / "wordings"
HEALTH_WORDINGS = ROOT / "data" / "raw" / "health_wordings"
AWARDS = ROOT / "data" / "processed" / "awards.jsonl"
STANDARD = ROOT / "data" / "reference" / "irdai_standard_exclusions.csv"
OUT = ROOT / "results" / "dispute_signals.json"
SEED = 20260924

#: Map a wording path to an insurer, the same normalisation the award parser
#: applies. The join is only as good as this, and it is reported as such.
INSURER_FROM_PATH = [
    (re.compile(r"(?i)tata[_\- ]?aig"), "Tata AIG"),
    (re.compile(r"(?i)national[_\- ]?insurance|nationalinsurance"), "National Insurance"),
    (re.compile(r"(?i)united[_\- ]?india|uiic"), "United India Insurance"),
    (re.compile(r"(?i)new[_\- ]?india"), "New India Assurance"),
    (re.compile(r"(?i)bajaj"), "Bajaj Allianz"),
    (re.compile(r"(?i)reliance"), "Reliance General"),
    (re.compile(r"(?i)aditya[_\- ]?birla|adityabirla"), "Aditya Birla Health"),
    (re.compile(r"(?i)star[_\- ]?health|starhealth"), "Star Health"),
    (re.compile(r"(?i)care[_\- ]?(?:health|insurance)|careinsurance"), "Care Health"),
    (re.compile(r"(?i)niva[_\- ]?bupa|nivabupa"), "Niva Bupa"),
    (re.compile(r"(?i)oriental|oicl"), "Oriental Insurance"),
    (re.compile(r"(?i)manipal|cigna"), "Manipal Cigna"),
    (re.compile(r"(?i)icici"), "ICICI Lombard"),
    (re.compile(r"(?i)sbi[_\- ]?general"), "SBI General"),
    (re.compile(r"(?i)hdfc"), "HDFC ERGO"),
]


#: Manifest insurer slugs to the canonical names the award parser produces.
SLUG_TO_INSURER = {
    "tata_aig": "Tata AIG",
    "national_insurance": "National Insurance",
    "united_india": "United India Insurance",
    "new_india": "New India Assurance",
    "bajaj_allianz": "Bajaj Allianz",
    "reliance_general": "Reliance General",
    "aditya_birla": "Aditya Birla Health",
    "aditya_birla_health": "Aditya Birla Health",
    "star_health": "Star Health",
    "care_health": "Care Health",
    "niva_bupa": "Niva Bupa",
    "oriental": "Oriental Insurance",
    "manipal_cigna": "Manipal Cigna",
    "icici_lombard": "ICICI Lombard",
    "sbi_general": "SBI General",
    "hdfc_ergo": "HDFC ERGO",
    "indusind": "IndusInd",
}

MANIFESTS = ("wordings_manifest.csv", "insurer_docs_all.csv",
             "health_policy_docs.csv", "insurer_docs_browser.csv")


def _filename_to_slug() -> dict[str, str]:
    """Filename -> insurer slug, from every manifest that records both."""
    out: dict[str, str] = {}
    for name in MANIFESTS:
        path = ROOT / "data" / "manifests" / name
        if not path.exists():
            continue
        with path.open(encoding="utf-8", errors="replace", newline="") as fh:
            for row in csv.DictReader(fh):
                fn = (row.get("filename") or "").strip()
                slug = (row.get("insurer") or "").strip()
                if fn and slug:
                    out.setdefault(fn.lower(), slug)
    return out


_FILENAME_SLUGS: dict[str, str] = {}


def insurer_of(path: str) -> str | None:
    """Canonical insurer for one wording, manifest first, path regex second."""
    global _FILENAME_SLUGS
    if not _FILENAME_SLUGS:
        _FILENAME_SLUGS = _filename_to_slug()
    # Stored paths flatten a URL with "__", so the real filename is the last
    # segment: "download-documents__health-insurance__x__Wording-Final.pdf".
    name = Path(path).name
    candidates = [name.lower(), name.rsplit("__", 1)[-1].lower()]
    slug = next((_FILENAME_SLUGS[c] for c in candidates
                 if c in _FILENAME_SLUGS), None)
    if slug:
        canonical = SLUG_TO_INSURER.get(slug)
        if canonical:
            return canonical
    for pattern, name in INSURER_FROM_PATH:
        if pattern.search(path):
            return name
    return None


def standard_titles() -> dict[str, str]:
    out = {}
    with STANDARD.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            out[row["code"]] = row.get("title", "")
    return out


def extract_text(path: Path) -> tuple[str, int]:
    import pymupdf
    try:
        doc = pymupdf.open(path)
        pages = doc.page_count
        text = "\n".join(doc[i].get_text("text") for i in range(pages))
        doc.close()
        return text, pages
    except Exception:  # noqa: BLE001 - a broken PDF is a skipped wording
        return "", 0


def find_wording(rel_path: str) -> Path | None:
    name = Path(rel_path).name
    for root in (WORDINGS, HEALTH_WORDINGS):
        candidate = root / rel_path
        if candidate.exists():
            return candidate
        hits = list(root.glob(f"**/{name}"))
        if hits:
            return hits[0]
    return None


def award_stats() -> dict:
    """Per-insurer award outcomes, for the predictive half."""
    by_insurer: dict[str, Counter] = defaultdict(Counter)
    amounts: dict[str, list] = defaultdict(list)
    grounds: dict[str, Counter] = defaultdict(Counter)
    for line in AWARDS.open(encoding="utf-8"):
        a = json.loads(line)
        if a.get("line") != "health":
            continue
        ins = a.get("insurer_normalised")
        if not ins:
            continue
        by_insurer[ins][a.get("outcome", "unknown")] += 1
        for g in a.get("denial_grounds") or []:
            grounds[ins][g] += 1
        for m in a.get("amount_roles") or []:
            if isinstance(m, dict) and m.get("role") == "billed" and m.get("amount"):
                amounts[ins].append(float(m["amount"]))
    return {"outcomes": {k: dict(v) for k, v in by_insurer.items()},
            "median_billed": {k: float(np.median(v)) for k, v in amounts.items() if v},
            "grounds": {k: dict(v) for k, v in grounds.items()}}


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(line_buffering=True)

    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    titles = standard_titles()
    findings = [json.loads(line) for line in FINDINGS.open(encoding="utf-8")]
    health = [f for f in findings if f.get("line_of_business") == "health"]
    if args.limit:
        health = health[: args.limit]
    print(f"{len(health)} health wordings to analyse\n")

    signals = []
    missing = 0
    for i, f in enumerate(health, 1):
        path = find_wording(f["path"])
        if path is None:
            missing += 1
            continue
        text, pages = extract_text(path)
        if len(text) < 2000:
            missing += 1
            continue
        sig = analyse(text, f["path"], titles, pages)
        signals.append(sig)
        if i % 20 == 0:
            print(f"  {i}/{len(health)} ...")

    print(f"\n{len(signals)} analysed, {missing} unreadable or missing\n")
    if not signals:
        return

    def col(name):
        return np.array([getattr(s, name) or 0 for s in signals], dtype=float)

    print(f"{'detector':<34} {'median':>9} {'mean':>9} {'max':>9} {'nonzero':>9}")
    print("-" * 74)
    for label, name in (
        ("D1 undefined terms", "undefined_terms"),
        ("D1 undefined rate", "undefined_rate"),
        ("D2 discretionary phrases", "discretion_total"),
        ("D2 per 10k chars", "discretion_per_10k_chars"),
        ("D3 clauses", "clauses"),
        ("D3 max reference depth", "max_reference_depth"),
        ("D3 chains of depth 3+", "deep_chains"),
        ("D3 dangling references", "dangling_references"),
        ("D4 standard codes cited", "standard_codes_cited"),
        ("D4 custom exclusion blocks", "custom_exclusion_blocks"),
    ):
        v = col(name)
        print(f"{label:<34} {np.median(v):>9.2f} {v.mean():>9.2f} "
              f"{v.max():>9.2f} {int((v > 0).sum()):>9}")

    d2 = col("discretion_total")
    d2_iv = cluster_bootstrap(d2, None, np.mean, seed=SEED)
    print(f"\nD2 mean discretionary phrases per wording: {d2_iv.fmt(places=2)}")
    kinds: Counter = Counter()
    for s in signals:
        kinds.update(s.discretion_by_kind)
    print("D2 by kind:", dict(kinds.most_common()))

    with_defs = sum(1 for s in signals if s.has_definitions_section)
    iv = wilson(with_defs, len(signals))
    print(f"\nwordings with a Definitions section: {iv.fmt(pct=True)}")

    dup = [s for s in signals if s.duplicated_standard]
    print(f"D4 wordings restating a standard exclusion without its code: "
          f"{wilson(len(dup), len(signals)).fmt(pct=True)}")

    # ---------------- the predictive half -------------------------------
    stats = award_stats()
    by_insurer: dict[str, list] = defaultdict(list)
    for s in signals:
        ins = insurer_of(s.path)
        if ins:
            by_insurer[ins].append(s)
    unmatched = sum(1 for s in signals if insurer_of(s.path) is None)
    print(f"\nwordings with no insurer resolved: {unmatched}/{len(signals)}")
    print(f"insurers represented in the wordings: {sorted(by_insurer)}")
    print(f"insurers in the health award corpus : "
          f"{sorted(stats['outcomes'])[:12]}")
    matched = {k: v for k, v in by_insurer.items() if k in stats["outcomes"]}
    print(f"insurers with both wordings and health awards: {len(matched)}")

    rows = []
    for ins, sigs in sorted(matched.items()):
        oc = stats["outcomes"][ins]
        decided = sum(v for k, v in oc.items() if k != "unknown")
        lost = oc.get("allowed", 0) + oc.get("partially_allowed", 0)
        if decided < 20:
            continue
        rows.append({
            "insurer": ins, "wordings": len(sigs),
            "d1_undefined": float(np.mean([s.undefined_terms for s in sigs])),
            "d2_discretion": float(np.mean([s.discretion_total for s in sigs])),
            "d2_per_10k": float(np.mean([s.discretion_per_10k_chars or 0
                                         for s in sigs])),
            "d3_deep_chains": float(np.mean([s.deep_chains for s in sigs])),
            "d4_missing_codes": float(np.mean([s.standard_codes_missing
                                               for s in sigs])),
            "awards_decided": decided, "awards_lost_by_insurer": lost,
            "loss_rate": lost / decided,
            "median_billed": stats["median_billed"].get(ins),
        })

    print(f"insurers with 20+ decided health awards: {len(rows)}")
    if rows:
        print(f"\n{'insurer':<24} {'wdg':>4} {'D1':>7} {'D2':>7} {'D3':>7} "
              f"{'D4':>5} {'awards':>7} {'loss':>6}")
        print("-" * 76)
        for r in sorted(rows, key=lambda x: -x["loss_rate"]):
            print(f"{r['insurer']:<24} {r['wordings']:>4} "
                  f"{r['d1_undefined']:>7.1f} {r['d2_discretion']:>7.1f} "
                  f"{r['d3_deep_chains']:>7.1f} {r['d4_missing_codes']:>5.1f} "
                  f"{r['awards_decided']:>7} {r['loss_rate']:>6.1%}")

    correlations = {}
    if len(rows) >= 4:
        from scipy import stats as sps
        y = np.array([r["loss_rate"] for r in rows])
        for key in ("d1_undefined", "d2_discretion", "d2_per_10k",
                    "d3_deep_chains", "d4_missing_codes"):
            x = np.array([r[key] for r in rows])
            if x.std() == 0:
                correlations[key] = {"note": "no variation across insurers"}
                continue
            rho, p = sps.spearmanr(x, y)
            correlations[key] = {"spearman_rho": float(rho), "p_value": float(p),
                                 "n_insurers": len(rows)}
        print(f"\nSpearman correlation of each detector with the insurer's "
              f"loss rate (n={len(rows)} insurers):")
        for key, c in correlations.items():
            if "spearman_rho" in c:
                print(f"  {key:<18} rho={c['spearman_rho']:+.3f}  "
                      f"p={c['p_value']:.3f}")
        print("\n  With this many insurers only a correlation above about 0.9")
        print("  would reach significance, so a null here is uninformative")
        print("  rather than evidence of no relationship.")
    else:
        print("\ntoo few matched insurers for any correlation; reported as such")

    write_json(OUT, {
        "n_wordings": len(signals), "n_missing": missing,
        "signals": [asdict(s) for s in signals],
        "per_insurer": rows,
        "correlations": correlations,
        "join_limitation": (
            "Wordings join to awards only by insurer, and an insurer sells "
            "many products. A claim decided against insurer X was not "
            "necessarily decided under the wording analysed here."),
    }, script=__file__, seed=SEED, inputs=[FINDINGS, AWARDS, STANDARD])
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
