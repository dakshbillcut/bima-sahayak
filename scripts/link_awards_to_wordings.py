"""R8: link Ombudsman awards to policy wordings through product names.

Phase 6 could not test whether its wording detectors predict disputes,
because only 2 insurers linked to enough awards when the only key was the
insurer. This tries the product name: awards often name the policy ("Family
Health Optima", "Happy Family Floater"); wordings carry the product name in
their title.

Decision rule, fixed before running (BUILD_PLAN R8): the predictive test is
attempted only if hand-checked link precision is >= 0.90 **and** at least 5
insurers have >= 20 linked awards each. Otherwise the link rate is reported and
Phase 6 stays descriptive.

Linking (deterministic):
* product phrase = the document's product name with the insurer's brand and
  generic words ("policy", "insurance", "plan", "CIS", "wording", "individual",
  "group", version tags) removed; kept only if at least two words or one word
  of 7+ letters remains, and not a standardised product every insurer sells
  (Arogya Sanjeevani, Corona Kavach/Rakshak), which cannot identify a wording;
* an award links to a document when the award's insurer entity equals the
  document's (``bima.scorecard.names``) and the phrase occurs in the award's
  first 6,000 characters (where the complaint states the policy).

    python scripts/link_awards_to_wordings.py   -> results/r8_links.json
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402
from bima.scorecard.awards import load_awards  # noqa: E402
from bima.scorecard.names import match  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
LEDGER = ROOT / "results" / "v1_step1_parse.json"
INSURER_KEY = {"star_health": "Star Health", "care_health": "Care Health",
               "niva_bupa": "Niva Bupa", "aditya_birla_health": "Aditya Birla Health",
               "manipal_cigna": "ManipalCigna", "oriental": "Oriental Insurance"}
GENERIC = {"policy", "policies", "insurance", "plan", "cis", "wording", "wordings",
           "individual", "group", "customer", "information", "sheet", "terms",
           "and", "conditions", "the", "for", "of", "v", "pdf", "final", "updated",
           "product", "prospectus", "brochure", "document", "health", "new"}
BRANDS = {"star", "care", "niva", "bupa", "aditya", "birla", "manipal", "cigna",
          "oriental", "abhi", "nb", "maxbupa", "religare"}
STANDARD = re.compile(r"(?i)arogya\s+sanjeevani|corona\s+(?:kavach|rakshak)|saral\s+suraksha")


def phrase(filename: str) -> str | None:
    stem = re.sub(r"\.[A-Za-z]+$", "", filename)
    stem = re.sub(r"_[0-9a-f]{8,}$", "", stem)               # crawler hash suffix
    words = re.findall(r"[A-Za-z]+", stem.replace("__", " "))
    words = [w.lower() for w in words if not re.fullmatch(r"(?i)v\d*|\d+", w)]
    # Path segments ("content", "dam", "pdf") precede the title; keep the tail.
    core = [w for w in words if w not in GENERIC and w not in BRANDS
            and w not in {"content", "dam", "cms", "public", "uploads", "download",
                          "center", "pages", "doc", "assets", "healthinsurance", "sites",
                          "default", "files", "en", "hindi", "media", "upload", "master",
                          "landingpages", "nivabupa", "maxbupa", "userfiles", "file", "pdf"}]
    if not core:
        return None
    text = " ".join(core[-4:])
    if STANDARD.search(text):
        return None
    if len(core) >= 2 or (len(core) == 1 and len(core[0]) >= 7):
        return text
    return None


def main() -> None:
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))["documents"]
    docs = []
    for d in ledger:
        if d["status"] != "parsed":
            continue
        ent = INSURER_KEY.get(d["insurer"])
        p = phrase(d["file"])
        if ent and p:
            docs.append({"file": d["file"], "spec": d["spec"], "entity": ent, "phrase": p,
                         "regex": re.compile(r"(?i)\b" + r"\W+".join(map(re.escape, p.split())) + r"\b")})

    awards, _ = load_awards([DATA / "awards.jsonl", DATA / "awards_recent.jsonl"])
    health = [a for a in awards if a.get("line") == "health"]
    by_entity = Counter()
    links = []
    for a in health:
        ent = match(a.get("insurer"))
        if not ent:
            continue
        by_entity[ent.name] += 1
        head = a.get("full_text", "")[:6000]
        for d in docs:
            if d["entity"] == ent.name and d["regex"].search(head):
                m = d["regex"].search(head)
                links.append({"award_id": a["award_id"], "entity": ent.name,
                              "year": a.get("award_year"), "outcome": a.get("outcome"),
                              "phrase": d["phrase"], "spec": d["spec"],
                              "context": " ".join(head[max(m.start() - 150, 0): m.end() + 150].split())})
                break
    linked_awards = {lk["award_id"] for lk in links}
    per_insurer = Counter(lk["entity"] for lk in links)
    sample = random.Random(20261014).sample(links, min(50, len(links)))
    out = {
        "documents_with_a_usable_phrase": len(docs),
        "phrases": sorted({d["phrase"] for d in docs}),
        "health_awards": len(health),
        "health_awards_by_entity_of_linkable_insurers": {k: by_entity[k] for k in INSURER_KEY.values()},
        "linked_awards": len(linked_awards),
        "link_rate": round(len(linked_awards) / len(health), 4) if health else None,
        "linked_by_insurer": dict(per_insurer),
        "insurers_with_20_plus": sum(1 for v in per_insurer.values() if v >= 20),
        "decision_rule": "predictive test only if precision >= 0.90 and >= 5 insurers have >= 20 links",
        "sample_for_hand_check": sample,
        "links": links,
    }
    write_json(ROOT / "results" / "r8_links.json", out, script=__file__,
               seed=20261014, inputs=[LEDGER])
    print(json.dumps({k: v for k, v in out.items() if k not in ("links", "sample_for_hand_check", "phrases")}, indent=1))
    print("phrases:", len(out["phrases"]))


if __name__ == "__main__":
    main()
