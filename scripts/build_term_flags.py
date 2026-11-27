"""A3 parts 2 and 3: dicey-wording flags and dispute evidence, for the library.

    python scripts/build_term_flags.py      # CPU, after scripts/predict_b6_clauses.py

1. **Thresholds** (docs/TERM_FLAGS.md §2). With ``threshold_set`` = ``human_cv``
   (configs/term_flags.json, since 27 Nov 2026): the per-flag thresholds chosen on
   the two people's labels by cross-validation (reports/B6_dicey_terms.md §2.2,
   ``scripts/b6_thresholds_to_config.py``); a flag gets a threshold only where the
   bootstrap interval supports ``precision_target``, every other flag is shown
   only as "possible" and stays provisional. With ``silver_dev`` (the earlier,
   provisional set): the lowest threshold from ``threshold_floor`` in steps of
   0.01 at which silver-dev precision reaches ``precision_target``, with at
   least ``min_predictions_above_threshold`` predictions above it.
   -> ``results/a3_thresholds.json``.
2. **Clause flags per document**: every clause whose mean probability is at
   least the floor on some flag, with its page, heading and status ("flag" at
   or above the threshold, "possible" below it).
3. **Dispute evidence per flag**, from ``results/b6_dispute_evidence.json``,
   with up to two award excerpts per ground, **redacted** with
   ``bima.privacy.redact.redact_award`` (owner's decision, 16 Nov 2026).

Writes ``data/term_flags/library.json``, which the API serves offline.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.stats import wilson  # noqa: E402
from bima.privacy.redact import redact_award  # noqa: E402
from bima.runprov import write_json  # noqa: E402

PROBS = ROOT / "results" / "a3_clause_probs.json"
DEV = ROOT / "data" / "benchmarks" / "b6" / "silver_dev.json"
TEXTS = ROOT / "data" / "processed" / "clauses" / "distinct_texts.jsonl"
CLAUSES = ROOT / "data" / "processed" / "clauses" / "health_clauses.jsonl"
EVIDENCE = ROOT / "results" / "b6_dispute_evidence.json"
AWARDS = ROOT / "data" / "processed" / "awards.jsonl"
CONFIG = ROOT / "configs" / "term_flags.json"
OUT = ROOT / "data" / "term_flags" / "library.json"
THRESHOLDS = ROOT / "results" / "a3_thresholds.json"

SHOWN = ("ambiguous", "discretionary", "undefined_term", "hidden_limitation")

#: Words that locate a ground in an award, for the excerpt window.
GROUND_WORDS = {
    "policy_exclusion": r"exclu", "pre_existing_disease": r"pre[- ]?existing",
    "non_disclosure": r"disclos|suppress", "waiting_period": r"waiting period",
    "not_medically_necessary": r"medically necessar|not necessary",
    "late_submission": r"late submission|delay in submi",
    "non_payable_items": r"non[- ]?payable|consumable",
    "late_intimation": r"intimat", "sub_limit": r"sub[- ]?limit|capping",
    "outside_scope": r"not covered|outside the scope",
    "room_rent_proportionate": r"room rent|proportionat",
}

#: Plain words for each flag, shown on screen.
WHY = {
    "ambiguous": "This clause can be read two ways, and the two readings pay "
                 "different amounts.",
    "discretionary": "The insurer's own opinion or satisfaction decides this, with "
                     "nothing in the text to check that decision against.",
    "undefined_term": "A word that decides cover is not defined, or is defined by an "
                      "open standard such as 'reasonable' or 'necessary'.",
    "hidden_limitation": "A cap, sub-limit or condition that reduces what is paid, "
                         "placed where a reader of the benefits and exclusions would "
                         "not look.",
}


def thresholds(probs: dict, dev: list[dict], flags: list[str], cfg: dict) -> dict:
    out = {}
    for f in SHOWN:
        j = flags.index(f)
        pairs = [(probs[d["text_id"]][j], d["labels"][f]) for d in dev
                 if d["labels"][f] != -1 and d["text_id"] in probs]
        positives = sum(y == 1 for _, y in pairs)
        chosen = None
        t = cfg["threshold_floor"]
        while t < 1.0:
            above = [(p, y) for p, y in pairs if p >= t]
            if len(above) < cfg["min_predictions_above_threshold"]:
                break
            tp = sum(y == 1 for _, y in above)
            prec = tp / len(above)
            if prec >= cfg["precision_target"]:
                ci = wilson(tp, len(above))
                chosen = {"threshold": round(t, 2), "precision": round(prec, 4),
                          "precision_ci95": [round(ci.lo, 4), round(ci.hi, 4)],
                          "predicted": len(above), "recall": round(tp / positives, 4)
                          if positives else None}
                break
            t = round(t + 0.01, 2)
        at_half = [(p, y) for p, y in pairs if p >= 0.5]
        out[f] = {"labelled": len(pairs), "positives": positives,
                  "precision_at_0.5": round(sum(y == 1 for _, y in at_half) / len(at_half), 4)
                  if at_half else None,
                  "chosen": chosen, "supported": False, "basis": "silver_dev"}
    return out


def thresholds_human(cfg: dict) -> dict:
    """Per-flag thresholds from the human labels (configs/term_flags.json -> ``flags``).

    ``chosen`` is set only for a supported flag; an unsupported flag has no threshold, so
    every clause from the floor up is "possible" (reports/B6_dicey_terms.md §2.2).
    """
    out = {}
    for f in SHOWN:
        c = cfg["flags"][f]
        chosen = None
        if c["supported"]:
            chosen = {"threshold": c["threshold"], "precision": c["oof_precision"],
                      "precision_ci95": c["oof_precision_ci"],
                      "precision_weighted": c["oof_precision_weighted"],
                      "precision_weighted_ci95": c["oof_precision_weighted_ci"],
                      "predicted": c["oof_predicted"], "recall": c["oof_recall"]}
        out[f] = {"labelled": c["labelled"], "positives": c["positives"], "chosen": chosen,
                  "supported": bool(c["supported"]), "basis": "human_cv",
                  "threshold_all_labelled": c["threshold"],
                  "oof_precision": c["oof_precision"], "oof_precision_ci": c["oof_precision_ci"],
                  "oof_precision_weighted": c["oof_precision_weighted"],
                  "oof_precision_weighted_ci": c["oof_precision_weighted_ci"],
                  "oof_predicted": c["oof_predicted"]}
    return out


def excerpt(award: dict, ground: str, width: int = 420) -> str:
    text = redact_award(award)
    m = re.search(GROUND_WORDS.get(ground, r"claim"), text, re.IGNORECASE)
    start = max(0, (m.start() if m else 0) - width // 3)
    piece = " ".join(text[start:start + width].split())
    return ("... " if start else "") + piece + " ..."


def main() -> None:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    p = json.loads(PROBS.read_text(encoding="utf-8"))
    flags = p["flags"]
    dev = json.loads(DEV.read_text(encoding="utf-8"))
    if cfg["threshold_set"] == "human_cv":
        th = thresholds_human(cfg)
    elif cfg["threshold_set"] == "silver_dev":
        th = thresholds(p["silver_dev"], dev, flags, cfg)
    else:
        raise SystemExit(f"unknown threshold_set {cfg['threshold_set']!r}")
    write_json(THRESHOLDS, {"config": cfg, "flags": th, "model": p["model"]},
               script=__file__, inputs=[PROBS, DEV, CONFIG])

    clauses = {}
    for line in CLAUSES.read_text(encoding="utf-8").splitlines():
        c = json.loads(line)
        clauses[c["clause_id"]] = c
    docs: dict[str, list] = {}
    texts_out: dict[str, str] = {}
    counts = {f: {"flag": 0, "possible": 0} for f in SHOWN}
    for line in TEXTS.read_text(encoding="utf-8").splitlines():
        t = json.loads(line)
        probs = p["clauses"].get(t["text_id"])
        if probs is None:
            continue
        hits = {}
        for f in SHOWN:
            v = probs[flags.index(f)]
            if v < cfg["threshold_floor"]:
                continue
            chosen = th[f]["chosen"]
            status = "flag" if chosen and v >= chosen["threshold"] else "possible"
            hits[f] = {"p": round(v, 3), "status": status}
        if not hits:
            continue
        texts_out[t["text_id"]] = t["text"]
        for cid in t["clause_ids"]:
            c = clauses.get(cid)
            if c is None:
                continue
            doc = c["doc_sha256"][:16]
            docs.setdefault(doc, []).append({"clause_id": cid, "text_id": t["text_id"],
                                             "page": c["page"], "heading": c.get("heading"),
                                             "flags": hits})
            for f, h in hits.items():
                counts[f][h["status"]] += 1

    ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    wanted = {aid for g in ev["grounds"] for aid in g["examples"][:2]}
    awards = {}
    with AWARDS.open(encoding="utf-8") as fh:
        for line in fh:
            if '"award_id"' not in line:
                continue
            a = json.loads(line)
            if a["award_id"] in wanted:
                awards[a["award_id"]] = a
    grounds = {}
    for g in ev["grounds"]:
        grounds[g["ground"]] = {
            "complaints": g["complaints"], "decided": g["decided"],
            "for_policyholder": g["for_policyholder"],
            "share_for_policyholder": g["share_for_policyholder"], "ci95": g["ci"],
            "flags": g["term_flags_proposed"],
            "examples": [{"award_id": aid, "case_no": awards[aid].get("case_no"),
                          "year": awards[aid].get("award_year"),
                          "outcome": awards[aid].get("outcome"),
                          "excerpt": excerpt(awards[aid], g["ground"]),
                          "names_removed": True}
                         for aid in g["examples"][:2] if aid in awards]}
    write_json(OUT, {
        "flags_shown": list(SHOWN), "why": WHY, "thresholds": th,
        "threshold_status": cfg["threshold_status"],
        "precision_target": cfg["precision_target"],
        "documents": docs, "texts": texts_out, "grounds": grounds,
        "evidence_baseline": {"share_for_policyholder": ev["baseline_share_for_policyholder"],
                              "decided": ev["baseline_decided"]},
        "evidence_caveats": ev["caveats"],
        "award_text_note": "Names and personal details removed from award text "
                           "(bima.privacy.redact).",
        "counts": counts}, script=__file__,
        inputs=[PROBS, TEXTS, CLAUSES, EVIDENCE, CONFIG])
    print(json.dumps({"thresholds": th, "counts": counts, "documents": len(docs),
                      "texts": len(texts_out)}, indent=1))


if __name__ == "__main__":
    main()
