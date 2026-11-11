"""B1 (November plan) fact check, read-only: Q11 table of the 133 parsed health PolicySpecs (writes q11_table.md in the cwd)
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import json, re, collections, glob, os
R = REPO
d = json.load(open(R+r"\results\v1_step1_parse.json", encoding="utf-8"))
p = [x for x in d["documents"] if x["status"]=="parsed"]
specfiles = {os.path.basename(f) for f in glob.glob(R+r"\data\policy_specs\wordings\*.json")}
rows=[]; ins=collections.Counter(); miss=0; uin_mismatch=0
for x in p:
    sf = os.path.basename(x["spec"]); 
    if sf not in specfiles: miss+=1; continue
    s = json.load(open(R+"\data\policy_specs\wordings\\"+sf, encoding="utf-8"))
    if s["uin"]!=x["uin"]: uin_mismatch+=1
    ev = dict((k, int(v)) for k,v in re.findall(r"(\w+) (\d+)", x["line_evidence"]))
    eng = x.get("engine_fields_found", [])
    rows.append((s["insurer"], s["product_name"], s["uin"] or "—", x["doc_type"], "yes" if x["executable"] else "no",
                 "yes" if eng else "no", ev.get("indemnity"), ev.get("fixed_benefit"), ev.get("personal_accident"), ev.get("health"), ev.get("hospitalisation")))
    ins[s["insurer"]]+=1
rows.sort()
print("missing spec files:", miss, "uin mismatch ledger vs spec:", uin_mismatch, "n rows", len(rows))
print("by insurer:", ins.most_common())
print("doc_type:", collections.Counter(r[3] for r in rows))
print("executable:", collections.Counter(r[4] for r in rows), "informative(any engine field):", collections.Counter(r[5] for r in rows))
print("indemnity==0:", sum(1 for r in rows if r[6]==0), " fixed_benefit>0:", sum(1 for r in rows if r[7]>0), " PA>0:", sum(1 for r in rows if r[8]>0))
uins=[r[2] for r in rows if r[2]!="—"]; print("with UIN", len(uins), "distinct UIN", len(set(uins)))
print("distinct product names", len({r[1] for r in rows}))
with open("q11_table.md","w",encoding="utf-8") as f:
    f.write("| # | insurer | product_name (as recorded) | UIN | doc | executable | engine terms read | 'indemn' hits | fixed-benefit hits | PA hits |\n|---|---|---|---|---|---|---|---|---|---|\n")
    for i,r in enumerate(rows,1):
        f.write(f"| {i} | {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]} | {r[6]} | {r[7]} | {r[8]} |\n")
