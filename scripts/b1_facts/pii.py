"""B1 (November plan) fact check, read-only: Q16 indicators of personal data in the award corpus
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import json, re, collections
D = DATA + r"\data\processed"
for f in ["awards.jsonl","awards_recent.jsonl"]:
    n=0; c=collections.Counter()
    for ln in open(D+"\\"+f,encoding="utf-8"):
        r=json.loads(ln); n+=1; t=r["full_text"]
        c["complainant_field"]+= bool(r.get("complainant"))
        c["policy_no_field"]+= bool(r.get("policy_no"))
        c["Mr/Mrs/Smt/Shri in text"]+= bool(re.search(r"\b(?:Mr|Mrs|Ms|Smt|Shri|Sri)\.?\s+[A-Z][a-z]+", t))
        c["phone-like 10 digit"]+= bool(re.search(r"(?<!\d)[6-9]\d{9}(?!\d)", t))
        c["address PIN 6 digit"]+= bool(re.search(r"(?i)(?:pin|pincode)\s*[:\-]?\s*\d{6}", t))
        c["age stated"]+= bool(re.search(r"(?i)\baged?\s+(?:about\s+)?\d{1,2}\s*(?:years|yrs)", t))
    print(f, n, dict(c))
