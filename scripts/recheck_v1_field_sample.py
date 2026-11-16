"""Re-check V1's field-precision sample (seed 20261016, 50 fields) against the current specs.

Each of the 50 fields was judged in October against its quote. For each one
this finds the same field in today's spec (same file; list fields matched by
their identity: waiting period by kind and code, sub-limit by name) and
reports whether the value is unchanged, changed or gone:

* unchanged -> the October judgement still describes it;
* changed or gone -> it needs judging again; the old and new values are
  printed, and the judgement goes in RELABELS below with a reason.

Fields renamed since the sample are followed (cumulative_bonus_pct, which held
the wording's rate, is cumulative_bonus_rate_pct since 16 Nov 2026).

    python scripts/recheck_v1_field_sample.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

SAMPLE = ROOT / "results" / "v1_field_sample_v3.json"
SPECS = ROOT / "data" / "policy_specs" / "wordings"
OUT = ROOT / "results" / "v1_field_sample_v3_recheck.json"
RENAMED = {"cumulative_bonus_pct": "cumulative_bonus_rate_pct"}
#: id -> (correct, reason) for items whose value changed; empty until one does.
RELABELS: dict[int, tuple[bool, str]] = {
    # 16 Nov 2026, after ATTACH_SPECIFIED_LISTS was switched on; read by the
    # Track B agent against the list text of each source document.
    3: (True, "months right; every listed term is in the ReAssure 2.0 list"),
    15: (True, "months right; every term in the list (kidney calculi listed but not recorded: a miss, not an error)"),
    24: (True, "months right; every term in the list ('fistula' also listed as 'Fistula, Fissure in Ano')"),
    26: (True, "months right; every term in the list"),
    32: (False, "'retina' recorded from '(other than retinal detachment)', an exception to the list"),
}
#: Judgements made after a parser fix that this sample itself prompted, so they
#: are post-hoc and reported apart from the as-measured figure. Each holds the
#: exact list it judged; a different value goes back to RELABELS / needs judging.
POST_HOC: dict[int, tuple[list[str], bool, str]] = {
    32: (["cataract", "hernia", "hydrocele", "prostat", "haemorrhoid", "hemorrhoid", "piles", "fistula",
          "fissure", "gall bladder", "gallstone", "cholecyst", "biliary", "varicose", "joint replacement",
          "arthroplasty", "intervertebral disc", "disc prolapse", "thyroid", "lipoma"],
         True, "post-hoc (after the 'other than' fix): every term is in the Star Medi Classic CIS list, p.7"),
}


def current(spec: dict, field: str, old_value):
    path = RENAMED.get(field, field).split(".")
    node = spec
    for part in path:
        node = node[part]
    value = node["value"]
    if not isinstance(value, list):
        return value
    if field == "waiting_periods":
        return next((w for w in value if w["kind"] == old_value["kind"]
                     and w.get("exclusion_code") == old_value.get("exclusion_code")), None)
    if field == "sub_limits":
        return next((s for s in value if s["name"] == old_value["name"]), None)
    if field.endswith("excluded_heads"):
        return old_value if old_value in value else None
    return value


def main() -> None:
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    labels = {x["id"]: x for x in sample["labels"]}
    rows = []
    for item in sample["items"]:
        spec = json.loads((SPECS / item["spec"]).read_text(encoding="utf-8"))
        now = current(spec, item["field"], item["value"])
        state = "unchanged" if now == item["value"] else ("gone" if now is None else "changed")
        correct = labels[item["id"]]["correct"]
        why = labels[item["id"]]["why"]
        post_hoc = False
        if state != "unchanged":
            ph = POST_HOC.get(item["id"])
            if ph and isinstance(now, dict) and now.get("applies_to") == ph[0]:
                _, correct, why = ph
                post_hoc = True
            elif item["id"] not in RELABELS:
                print(f"#{item['id']} {item['field']} needs judging: {item['value']} -> {now}")
                correct = None
            else:
                correct, why = RELABELS[item["id"]]
        rows.append({"id": item["id"], "field": item["field"], "state": state,
                     "old": item["value"], "now": now, "correct": correct, "why": why,
                     "post_hoc": post_hoc})
    judged = [r for r in rows if r["correct"] is not None]
    k = sum(r["correct"] for r in judged)
    out = {"sample": SAMPLE.name, "n": len(rows),
           "unchanged": sum(r["state"] == "unchanged" for r in rows),
           "changed": sum(r["state"] == "changed" for r in rows),
           "gone": sum(r["state"] == "gone" for r in rows),
           "awaiting_judgement": len(rows) - len(judged),
           "correct": k, "judged": len(judged),
           "post_hoc_ids": [r["id"] for r in rows if r["post_hoc"]],
           "correct_as_measured_before_post_hoc_fixes": k - sum(
               1 for r in rows if r["post_hoc"] and r["correct"]),
           "before": sample["precision"], "rows": rows}
    write_json(OUT, out, script=__file__, inputs=[SAMPLE])
    print({x: out[x] for x in ("n", "unchanged", "changed", "gone", "awaiting_judgement",
                               "correct", "judged")}, "before:", sample["precision"])


if __name__ == "__main__":
    main()
