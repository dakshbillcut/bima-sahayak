"""Model estimates beside the appeal letter: win chance, past awards, and the
entailment model's reading of the precedents (A5, lead prompt 2.6).

**Estimates, never a decision.** Everything here is shown next to the letter
and is kept out of it: it is computed after the fact sheet and the letter, it
reads only the sheet, and nothing it returns is passed back to the drafter, the
fact lock or the export. `tests/test_appeal_estimates.py` checks that the
fact sheet and the letter are identical with the models on and off.

Three things, each with its measured performance and its caveats attached, so
the screen never shows a number without them:

1. **Past awards on the same ground** (observed, not a model): how often the
   Ombudsman decided for the policyholder in health complaints mentioning the
   grounds found in the disputed deductions, with Wilson intervals
   (B6 dispute evidence, ``data/term_flags/library.json``).
2. **Win chance** from the B2 outcome model (``models/outcome``: LightGBM on
   award metadata and regex grounds, isotonic calibration). A probability, but
   from a model whose inputs are a few words and the metadata of 2004-2014
   awards, which is why the caveats are as long as they are.
3. **What the entailment model reads in each offered precedent** (``models/
   entailment``, A3): whether the award deals with the ground the user's
   dispute is on, and which way. Precomputed over the offered awards by
   ``scripts/build_precedent_entailment.py`` (the laptop carries no award
   text), so this is the model's output, looked up.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PRECEDENT_READINGS = ROOT / "data" / "precedents" / "entailment.json"

NOTICE = ("Model estimates from past Ombudsman awards. They are not a decision "
          "and not legal advice, they do not change any figure in your letter, "
          "and the letter does not use them.")

#: The model's training years (award_year of the B2 health awards).
TRAINING_YEARS = (2004, 2014)

#: Measured performance, with where each number is recorded. Kept here as
#: text so the screen and the API contract carry the same words; a test checks
#: the figures against `models/build_records/` when the models are present.
OUTCOME_MEASURED = [
    "Accuracy 0.80 (calibrated) and 0.82 (raw) in grouped 5-fold cross-validation "
    "on 2,170 health awards from 19 award books (models/build_records/outcome.json; "
    "HEADLINE B2-dup).",
    "Calibration error (ECE) 0.092 after calibration; Brier score 0.152 (same file).",
    "The awards cluster by book: the effective sample is about 111, not 2,170 "
    "(HEADLINE B2-5); the published model's 95% interval on accuracy is "
    "0.739 to 0.899 (HEADLINE B2-2).",
]
OUTCOME_CAVEATS = [
    "Trained on awards dated 2004 to 2014. When later years were held out, the "
    "share decided for the policyholder fell from 63% to 15% and the raw model "
    "did no better than always guessing the majority (HEADLINE N-B8-1). Your "
    "complaint is outside the years it learnt from, so the year is given to it "
    "as unknown, as undated awards were in training.",
    "It reads only the grounds found in the words of your disputed deductions, "
    "the insurer (if it is one of the 16 it knows), and the length of the "
    "description. It does not read your policy, your bill or the insurer's "
    "letter, and it moves with things that have nothing to do with the merits: "
    "'sensitivity' shows the same model's answer with one such input changed.",
    "Before calibration its confident predictions were badly overconfident: in "
    "the 0.8-0.9 band it was right half the time (HEADLINE B2-7).",
    "Outcomes in the training data were read from award text by rules, with no "
    "human-checked sample.",
]
ENTAILMENT_MEASURED = [
    "Macro-F1 0.68 on the 141 test examples whose award text was not in "
    "training (clean subset), 0.82 on the full test of 353, of which 212 share "
    "text with training (HEADLINE A3-d, A3-0).",
    "Per class on the full test: F1 0.72 'upheld', 0.81 'rejected', 0.93 'not "
    "in issue' (models/build_records/entailment.json).",
    "The same recipe retrained on the harder five-book test (v3) scored 0.685 "
    "(HEADLINE N-A3-2).",
]
ENTAILMENT_CAVEATS = [
    "Its labels were made by rules from each award's outcome, not by people; "
    "how often they are wrong is not measured.",
    "Many of these awards were in its training data. For those the reading is "
    "what it learnt, not a test of it; each one is marked.",
    "It reads the award only up to where the Ombudsman starts reasoning, and "
    "at most about 2,000 characters of that.",
]

LABEL_WORDS = {
    "ENTAILED": "the Ombudsman upheld the insurer on this ground",
    "CONTRADICTED": "the insurer relied on this ground and the Ombudsman rejected it",
    "NOT_MENTIONED": "this ground is not in issue in the award",
}


def facts_of(sheet) -> str:
    """The description of the dispute the models read: what the insurer
    deducted, in the labels of the disputed deductions.

    Only the labels: the sheet's ``because`` is this product's own
    explanation ("exempt: ambulance, consumables ..."), and the ground rules
    would read grounds into its words that the dispute is not about."""
    parts = [f"The insurer deducted: {d.label}." for d in sheet.deductions_disputed]
    if not parts:
        parts = ["The insurer paid less than the policy provides "
                 "(short settlement of a health claim)."]
    return " ".join(parts)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def insurer_known(name: str, vocabulary: list[str]) -> str | None:
    """The model's own spelling of the insurer, or None. Exact after
    normalisation; no fuzzy matching, which would attach the wrong insurer."""
    target = _norm(name or "")
    for v in vocabulary:
        if _norm(v) == target or any(_norm(p) == target for p in v.split("/")):
            return v
    return None


def _grounds(facts: str) -> list[str]:
    from bima.parsing.award_parser import classify_grounds
    return [g.value for g in classify_grounds(facts)]


def past_awards(grounds: list[str]) -> dict:
    from bima.api.terms import library
    lib = library()
    if lib is None:
        return {"available": False,
                "reason": "the award evidence (data/term_flags/library.json) is not "
                          "on this machine"}
    rows = []
    for g in grounds:
        v = lib["grounds"].get(g)
        if v:
            rows.append({"ground": g, "decided": v["decided"],
                         "for_policyholder": v["for_policyholder"],
                         "share_for_policyholder": v["share_for_policyholder"],
                         "ci95": v["ci95"], "small_sample": v["decided"] < 30})
    return {"available": True, "by_ground": rows,
            "all_health": {"decided": lib["evidence_baseline"]["decided"],
                           "share_for_policyholder":
                               lib["evidence_baseline"]["share_for_policyholder"]},
            "what": ("Observed, not a model: health complaints to the Ombudsman "
                     "mentioning the ground, and the share decided for the "
                     "policyholder (Wilson 95% interval)."),
            "caveats": list(lib["evidence_caveats"]),
            "source": "data/term_flags/library.json (B6 dispute evidence, HEADLINE N-B6-3)"}


def win_chance(provider, sheet, facts: str) -> dict:
    vocabulary = getattr(provider, "outcome_insurers", lambda: [])()
    insurer = insurer_known(sheet.insurer, vocabulary)
    pred = provider.outcome({"facts": facts, "insurer": insurer, "centre": None,
                             "year": None,
                             "sum_insured": float(sheet.sum_insured)})
    out = {"available": pred.available,
           "what": ("Model estimate of how often the Ombudsman allowed health "
                    "complaints that look like this one in past awards. Not a "
                    "forecast of your case."),
           "measured": OUTCOME_MEASURED, "caveats": OUTCOME_CAVEATS,
           "model": "B2 outcome model: LightGBM on award metadata + isotonic calibration "
                    "(models/outcome)"}
    if not pred.available:
        out["reason"] = pred.reason
        return out
    # The same model, asked again with one input changed: how much the
    # estimate moves with things that are not the merits of the dispute.
    base = {"facts": facts, "insurer": insurer, "centre": None, "year": None,
            "sum_insured": float(sheet.sum_insured)}
    changes = [("the year given as the filing year, 2026 (outside its 2004-2014 awards)",
                {"year": 2026}),
               ("the sum insured not given", {"sum_insured": None}),
               ("the same description written out eight times (only longer)",
                {"facts": " ".join([facts] * 8)})]
    sensitivity = []
    for what, change in changes:
        alt = provider.outcome({**base, **change})
        if alt.available:
            sensitivity.append({"change": what,
                                "p_allowed": round(float(alt.confidence), 3)})
    out.update({
        "p_allowed": round(float(pred.confidence), 3),
        "sensitivity": sensitivity,
        "inputs": {"grounds_read": pred.extra.get("grounds", []) if pred.extra else [],
                   "insurer": insurer or "not one of the insurers the model knows",
                   "year": "unknown (the model learnt from 2004-2014 awards)",
                   "centre": "not given",
                   "sum_insured": float(sheet.sum_insured),
                   "description_characters": len(facts)},
    })
    return out


@lru_cache(maxsize=1)
def _readings() -> dict | None:
    if not PRECEDENT_READINGS.exists():
        return None
    return json.loads(PRECEDENT_READINGS.read_text(encoding="utf-8"))


def precedent_readings(grounds: list[str], award_ids: list[str]) -> dict:
    data = _readings()
    base = {"what": ("What the entailment model reads in each offered award about "
                     "the ground your dispute is on. Precomputed with the same model "
                     "and call as /api/entailment over the awards this screen can "
                     "offer, because the laptop carries no award text."),
            "measured": ENTAILMENT_MEASURED, "caveats": ENTAILMENT_CAVEATS,
            "model": "A3 entailment model: InLegalBERT + ContractNLI, fine-tuned on "
                     "2,812 award examples (models/entailment)"}
    if data is None:
        return {**base, "available": False,
                "reason": "data/precedents/entailment.json is not on this machine"}
    known = [g for g in grounds if g in data["grounds"]]
    if not known:
        return {**base, "available": False,
                "reason": ("your disputed deductions match none of the grounds the "
                           "model was trained on (it knows 13, such as room-rent "
                           "proportionate deduction and non-payable items; not "
                           "co-payment or reasonable-and-customary cuts), so it has "
                           "nothing to check in these awards")}
    labels = data["labels"]
    by_award = {}
    for aid in award_ids:
        row = data["awards"].get(aid)
        if row is None:
            by_award[aid] = {"available": False,
                             "reason": data["skipped"].get(aid, "not precomputed")}
            continue
        readings = []
        for g in known:
            pr = row["probabilities"][data["grounds"].index(g)]
            best = max(range(len(labels)), key=lambda k: pr[k])
            readings.append({"ground": g, "label": labels[best],
                             "meaning": LABEL_WORDS[labels[best]],
                             "confidence": pr[best],
                             "probabilities": dict(zip(labels, pr, strict=True))})
        by_award[aid] = {"available": True, "readings": readings,
                         "in_training_data": row["split"] == "train",
                         "a3_split": row["split"]}
    return {**base, "available": True, "grounds": known, "by_award": by_award}


def model_estimates(provider, sheet, award_ids: list[str] | None = None) -> dict:
    """Everything the Appeal screen shows beside the letter, from the sheet."""
    facts = facts_of(sheet)
    grounds = _grounds(facts)
    out = {"kind": "model estimates, not a decision", "notice": NOTICE,
           "facts_used": facts, "grounds_read": grounds,
           "past_awards": past_awards(grounds),
           "win_chance": win_chance(provider, sheet, facts)}
    if award_ids is not None:
        out["precedent_readings"] = precedent_readings(grounds, award_ids)
    return out
