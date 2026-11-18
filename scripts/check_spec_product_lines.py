"""Which of the parsed "health" specs are not hospitalisation products? (owner's 18 Nov question)

R6 annotator A found 4 of its 25 wordings were not hospitalisation policies
(three personal accident, one drone). The V1 parser's line classifier counts
keywords, and let them through. This re-checks all 130 specs in
data/policy_specs/wordings (133 at V1 step 1, less 3 travel specs removed on
16 Nov, a91c075).

Method (18 Nov, agent-judged): for every spec, the IRDAI UIN's product-type
code (HLIP / HLGP health, HLIA / HLGA health add-on, PAIP / PAGP personal
accident) and keyword counts over the PDF's text (in-patient, room rent,
accidental death, permanent total disablement, trip, out-patient, drone,
surrogacy, lump sum). Every spec whose code was not HLIP / HLGP, or whose
counts or title pointed away from in-patient cover, was then judged by reading
its title, the CIS "Type of Insurance Product" and "Policy Coverage" rows, or
the wording's operative cover clause. The verdicts, with that evidence, are
below; everything not listed is an in-patient hospitalisation product.

Categories:
* ``not_hospitalisation``: the base cover does not pay in-patient treatment
  costs (personal accident, out-patient only, a non-health policy).
* ``package_optional_health``: a home-and-health package whose in-patient
  cover is an optional section (Oriental Protection Plus; R6's p12, where
  annotator A annotated that section, the Super Health Top Up).
* ``add_on``: a rider to a base health policy, not a product on its own.
* ``narrow_hospitalisation``: pays in-patient costs, but only for one event
  (surrogacy / oocyte donation) or at a government scheme's package rates
  (PM-JAY), so the retail claim basket and most engine rules do not apply.

    python scripts/check_spec_product_lines.py      # no PDFs needed
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

SPECS = ROOT / "data" / "policy_specs" / "wordings"
OUT = ROOT / "results" / "spec_product_lines.json"

#: doc_id (sha256 prefix) -> (category, kind, evidence read on 18 Nov)
VERDICTS: dict[str, tuple[str, str, str]] = {
    "f51eba4384f42273": ("not_hospitalisation", "personal accident",
                         "Star Accident Trauma Care (CIS): 'Lump-sum payment: If the Insured Person sustain any "
                         "grievous bodily injury'; accident only"),
    "4c5439cf92ec43d6": ("not_hospitalisation", "personal accident",
                         "Care Group Secure, UIN CHIPAGP25037V022425 (PA group code)"),
    "a4735bee7caea6dc": ("not_hospitalisation", "personal accident",
                         "Care Secure, UIN CHIPAIP25046V042425 (PA individual code); pays 'the amount specified "
                         "against the Benefit'"),
    "60e1958726019987": ("not_hospitalisation", "personal accident",
                         "Niva Bupa Saral Suraksha Bima, UIN NBHPAIP22153V012122; 'benefit equal to 100% of Sum "
                         "Insured ... on death ... due to an Injury'"),
    "2d6e5c42a7a2faff": ("not_hospitalisation", "not a health policy",
                         "Oriental 'UAV UDAN (DRONE INSURANCE) Policy', UIN IRDAN556RP0007V01202324"),
    "536230f4b66c7bbb": ("package_optional_health", "property package, health sections optional",
                         "Oriental Protection Plus 'Happy Home Happy Health'; health only in optional section 5 "
                         "(Super Health Top Up) and 6 (Happy Cash)"),
    "5746b6b0730da2e3": ("not_hospitalisation", "out-patient only",
                         "Star Out Patient Care (CIS)"),
    "e23b442094d63eb5": ("not_hospitalisation", "out-patient only",
                         "Star Group OPD Care (CIS)"),
    "88228777c86faaa7": ("not_hospitalisation", "out-patient only",
                         "Star Group OPD Care wording: 'Section I - Base Cover a. Tele-consultation ...'"),
    "cfd68b19911fba89": ("add_on", "add-on", "Star Extra Protect - Add on Cover, UIN SHAHLIA23061V012223"),
    "fdb48e0556c84d28": ("add_on", "add-on", "Star Flexi, UIN SHAHLIA27050V022627; 'As per the underlying "
                                             "Base policy'"),
    "73dcde9a4aaa4727": ("add_on", "add-on", "Young Star Extra Protect-Add on Cover, UIN SHAHLIA23171V012223"),
    "066cee9ae50de800": ("add_on", "add-on", "Care Advanced, UIN CHIHLIA27059V022627 (unlimited-SI add-on)"),
    "9dd1335efa652136": ("add_on", "add-on (out-patient)", "CARE OPD ADD-ON, UIN CHIHLIA23060V012223"),
    "dbccb1db5b93e966": ("add_on", "add-on", "Care 'Domestic Staff Insurance Add-on' (CIS title)"),
    "3f4fd41ebeb9a709": ("add_on", "add-on", "Care Extra Care, UIN CHIHLIA24167V012324; 'subject to ... the "
                                             "Base policy'"),
    "2c21db03e0bae8e8": ("add_on", "add-on", "Care Protect Plus, UIN CHIHLIA25045V022425"),
    "ff39c0cdebc10f8b": ("narrow_hospitalisation", "surrogacy / oocyte donor",
                         "Care Surrogacy and Oocyte Care: complications during surrogacy pregnancy"),
    "8bb4bb302e23536c": ("narrow_hospitalisation", "ART / surrogacy",
                         "Oriental ART & Surrogacy Policy: complications from oocyte retrieval, surrogacy"),
    "82236849f8cd171b": ("narrow_hospitalisation", "government scheme (PM-JAY)",
                         "Star 'AYUSHMAN BHARAT - PRADHAN MANTRI JAN AROGYA YOJANA': cashless for '1350 Packages "
                         "pertaining to 23 specialty' under the MoU"),
}

#: Looked at because a signal pointed away, and kept as hospitalisation.
KEPT = {
    "67ada442f20928c8": "Star FHO Accident Care: Section I is Family Health Optima in-patient cover",
    "333b858df7034b3d": "Star Cancer Care Platinum: indemnity and benefit, in-patient cover for cancer",
    "a8c45d23cf55f1c0": "Star Net Plus: Section II 'Medical Section' pays in-patient costs (HIV lump sum is Section I)",
}

#: The 3 specs removed as travel on 16 Nov (a91c075) count against the 133.
REMOVED_TRAVEL_SINCE_V1 = 3


def code_of(uin: str | None) -> str:
    m = re.search(r"(HL|PA)(IP|GP|IA|GA)", uin or "")
    return m.group(0) if m else "none"


def main() -> None:
    specs = {}
    for f in sorted(SPECS.glob("*.json")):
        s = json.loads(f.read_text(encoding="utf-8"))
        specs[s["doc_id"]] = (f.name, s)
    missing = sorted(set(VERDICTS) - set(specs)) + sorted(set(KEPT) - set(specs))
    if missing:
        sys.exit(f"verdicts name specs that are not in the library: {missing}")
    rows = []
    for did, (name, s) in specs.items():
        cat, kind, ev = VERDICTS.get(did, ("hospitalisation", "", KEPT.get(did, "")))
        rows.append({"doc_id": did, "spec": name, "insurer": s["insurer"], "product": s["product_name"],
                     "source_kind": s["source_kind"], "uin": s.get("uin"), "uin_code": code_of(s.get("uin")),
                     "category": cat, "kind": kind, "evidence": ev})
    cats = Counter(r["category"] for r in rows)
    sel = json.loads((ROOT / "tools" / "r6" / "selection.json").read_text(encoding="utf-8"))["policies"]
    r6 = {f"p{i + 1:02d}": VERDICTS.get(p["sha256"][:16], ("hospitalisation" if p["sha256"][:16] in specs
                                                            else "removed (travel, a91c075)",))[0]
          for i, p in enumerate(sel)}
    res = {"specs": len(rows), "by_category": dict(cats),
           "by_kind": dict(Counter(r["kind"] for r in rows if r["kind"])),
           "uin_codes": dict(Counter(r["uin_code"] for r in rows)),
           "standalone_hospitalisation": cats["hospitalisation"],
           "against_133_at_v1": {"not_hospitalisation_incl_removed_travel":
                                 cats["not_hospitalisation"] + REMOVED_TRAVEL_SINCE_V1,
                                 "add_on": cats["add_on"],
                                 "narrow_hospitalisation": cats["narrow_hospitalisation"]},
           "r6_policies": r6,
           "judged_by": "agent (Track B), 18 Nov 2026; not checked by a person",
           "rows": rows}
    write_json(OUT, res, script=__file__)
    print(f"{len(rows)} specs: {dict(cats)}; UIN codes {res['uin_codes']}")
    print(f"R6: {Counter(r6.values())}")


if __name__ == "__main__":
    main()
