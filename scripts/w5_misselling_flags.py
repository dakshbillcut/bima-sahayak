"""W5 research add-on: how often each mis-selling red flag appears in life awards.

Design, fixed before counting:

* **Scope.** Life awards from ``awards_recent.jsonl`` (2018-2023 month-wise
  releases) that print a complaint-type field ("Type of complaint: ..."), the
  structured label the Rules-2017 layout carries. Older awards have no such
  field and are not used.
* **Mis-selling** = the complaint-type field names mis-selling, mis-sale or
  misrepresentation (any spelling). Precision of this filter is checked on a
  fixed random sample of 50 (``results/w5_misselling_flags.json``).
* **Comparison group** = the other life awards in scope (death-claim
  repudiations, cancellations, premium disputes, ...).
* **Red flags** are the W5 rule families, each detected by a phrase pattern in
  the award text. Reported as the share of awards mentioning it, with Wilson
  intervals, in both groups. Descriptive only: a mention is not a finding by
  the Ombudsman, and no causal claim is made.

    python scripts/w5_misselling_flags.py   -> results/w5_misselling_flags.json
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402
from bima.scorecard.awards import load_awards, wilson  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
TYPE_FIELD = re.compile(
    r"(?i)(?:type|nature|category)\s+of\s+(?:the\s+)?(?:complaint|grievance)\s*[:\-]?\s*"
    r"([^\n]{3,80})")
MISSELL = re.compile(r"(?i)mis[\s\-]*s+(?:ell|ale)|mis[\s\-]*represent")

#: W5 rule families (BUILD_PLAN W5), as phrases a complaint about them uses.
RED_FLAGS = {
    "guaranteed returns promised": r"guarantee(?:d)?\s+(?:return|bonus|income|amount|maturity)|assured\s+return",
    "sold as a deposit or a one-time payment": r"fixed\s+deposit|\bFD\b|one[\s\-]*time\s+(?:payment|premium|investment)|single\s+premium",
    "market-linked product (ULIP)": r"\bULIP\b|unit[\s\-]*linked|market[\s\-]*linked|\bNAV\b",
    "buyer elderly or retired": r"senior\s+citizen|retired|retirement|pensioner|aged\s+(?:6\d|7\d|8\d)\b|age\s+of\s+(?:6\d|7\d|8\d)\b",
    "long premium term or lock-in": r"lock[\s\-]*in|premium\s+paying\s+term|(?:1\d|2\d)\s+years?\s+(?:premium|term)",
    "premium unaffordable for income": r"\bincome\b|salary|afford|pension\s+(?:of|is)",
    "sold by a bank official": r"bank\s+(?:manager|official|staff|employee|officer)|bancassurance",
    "life cover far below premium paid": r"sum\s+assured\s+(?:is|was)?\s*(?:only|very\s+low|less)",
}
FLAG_RE = {k: re.compile(v, re.I) for k, v in RED_FLAGS.items()}


def main() -> None:
    awards, _ = load_awards([DATA / "awards_recent.jsonl"])
    scoped = []
    for a in awards:
        if a.get("line") != "life":
            continue
        text = a.get("full_text") or ""
        m = TYPE_FIELD.search(text[:5000])
        if not m:
            continue
        kind = " ".join(m.group(1).split())
        scoped.append({"award_id": a["award_id"], "type": kind,
                       "missell": bool(MISSELL.search(kind)), "text": text,
                       "outcome": a.get("outcome")})
    groups = {"mis_selling": [s for s in scoped if s["missell"]],
              "other_life": [s for s in scoped if not s["missell"]]}

    rows = {}
    for flag, pat in FLAG_RE.items():
        row = {}
        for g, members in groups.items():
            k = sum(1 for s in members if pat.search(s["text"]))
            lo, hi = wilson(k, len(members))
            row[g] = {"mentions": k, "of": len(members), "share": round(k / len(members), 4),
                      "wilson95": [round(lo, 4), round(hi, 4)]}
        a, b = row["mis_selling"]["share"], row["other_life"]["share"]
        row["ratio"] = round(a / b, 2) if b else None
        rows[flag] = row

    outcome = {g: {o: sum(1 for s in m if s["outcome"] == o)
                   for o in ("allowed", "partially_allowed", "dismissed", "settled", "unknown")}
               for g, m in groups.items()}
    rng = random.Random(20261014)
    sample = [{"award_id": s["award_id"], "type_field": s["type"],
               "context": " ".join(s["text"][:1200].split())}
              for s in rng.sample(groups["mis_selling"], min(50, len(groups["mis_selling"])))]
    out = {"scope": "life awards in awards_recent.jsonl with a complaint-type field",
           "life_awards_in_scope": len(scoped),
           "groups": {g: len(m) for g, m in groups.items()},
           "outcomes": outcome, "red_flags": rows, "patterns": RED_FLAGS,
           "filter_precision_sample": sample, "filter_precision": None}
    write_json(ROOT / "results" / "w5_misselling_flags.json", out, script=__file__,
               seed=20261014, inputs=[DATA / "awards_recent.jsonl"])
    print(json.dumps({k: out[k] for k in ("life_awards_in_scope", "groups", "outcomes")}, indent=1))
    for flag, r in rows.items():
        print(f"  {flag:<42} mis-selling {r['mis_selling']['share']:.1%}  "
              f"other {r['other_life']['share']:.1%}  ratio {r['ratio']}")


if __name__ == "__main__":
    main()
