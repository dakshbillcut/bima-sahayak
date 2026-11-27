"""B4 (27 Nov 2026): parse the health documents not yet in the library, with the V1 parser unchanged.

Inputs, all collected from insurers' own sites and never parsed before:

    data/raw/b4_crawl/<insurer>/   the polite crawls of 16 and 27 Nov 2026
    data/raw/wordings/             the 16 Sep 2026 general-line wordings
                                   (Tata AIG, National, United India, Reliance,
                                   Bajaj), 93 of them health by content

Each PDF ends in one state, as in V1 step 1 (``scripts/parse_health_wordings.py``):
``in_library`` (same bytes as a document V1 step 1 already read),
``duplicate`` (same bytes as a file earlier in this run), ``not_wording``
(a brochure, prospectus, claim or proposal form, or a notice: the library
holds wordings and CIS only), ``not_health``, ``no_text``, ``error``, or
``parsed``. A parsed spec whose UIN is already in the library is kept but
marked ``uin_in_library``, so it is never counted as a new product.

Specs go to ``data/policy_specs/wordings_b4/`` (not the V1 library folder, so
V1's 130 and the 110 standalone set are untouched until the owner decides);
the ledger and counts to ``results/b4_parse.json``. Executable has V1's
meaning: 20 synthetic claims (seed 11) adjudicate with 0 <= payable <= bill.

    BIMA_DATA_ROOT=<data checkout> python scripts/parse_b4_wordings.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.parsing.wording_spec import build_spec, read_pdf  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

DATA_ROOT = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
RAW = DATA_ROOT / "data" / "raw"
V1 = ROOT / "results" / "v1_step1_parse.json"
LIBRARY = ROOT / "data" / "policy_specs" / "wordings"
OUT_SPECS = ROOT / "data" / "policy_specs" / "wordings_b4"
OUT_JSON = ROOT / "results" / "b4_parse.json"
WORDINGS_MANIFEST = ROOT / "data" / "manifests" / "wordings_manifest.csv"
ENGINE_FIELDS = ["room_rent", "proportionate_deduction", "proportionate_exempt_heads",
                 "co_pay", "deductible", "waiting_periods", "sub_limits"]

#: What a file is, from its name (the library holds wordings and CIS; V1 read nothing else).
CIS = re.compile(r"(?i)(?<![a-z])cis(?![a-z])|customer[\s_-]*information")
WORDING = re.compile(r"(?i)wording|policy[\s_-]*(?:document|doc|terms|contract)|terms[\s_-]*(?:and|&)[\s_-]*"
                     r"conditions|t[\s_-]*&[\s_-]*c")
NOT_WORDING = re.compile(r"(?i)brochure|prospectus|sales[\s_-]*literature|leaflet|benefit[\s_-]*illustration|"
                         r"claim[\s_-]*form|proposal|notes?[\s_-]*pertaining|notice|circular|faq")


def doc_kind(name: str) -> str:
    if NOT_WORDING.search(name) and not WORDING.search(name):
        return "other"
    if CIS.search(name):
        return "cis"
    if WORDING.search(name):
        return "wording"
    return "unknown"


def wordings_insurers() -> dict[str, str]:
    """File name in data/raw/wordings -> insurer, through the download log and the manifest."""
    by_url = {}
    with WORDINGS_MANIFEST.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            by_url[row["url"]] = row["insurer"]
    out = {}
    log = RAW / "wordings" / "_download_log.jsonl"
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            e = json.loads(line)
            out[Path(e["path"].replace("\\", "/")).name] = by_url.get(e["url"]) or by_url.get(unquote(e["url"])) \
                or "unknown"
    return out


def _slug(text: str, n: int = 50) -> str:
    keep = "".join(c if c.isalnum() else "-" for c in text)
    return "-".join(p for p in keep.split("-") if p)[:n]


def inputs() -> list[tuple[str, str, Path]]:
    """(source group, insurer, path) for every candidate file, in a fixed order."""
    out = []
    crawl = RAW / "b4_crawl"
    for d in sorted(p for p in crawl.iterdir() if p.is_dir()):
        for f in sorted(d.iterdir()):
            if f.is_file():
                out.append(("b4_crawl", d.name, f))
    names = wordings_insurers()
    for f in sorted((RAW / "wordings").iterdir()):
        if f.suffix.lower() == ".pdf":
            out.append(("wordings_sep", names.get(f.name, "unknown"), f))
    return out


def main() -> None:
    v1 = json.loads(V1.read_text(encoding="utf-8"))["documents"]
    v1_sha = {d["sha256"]: d["file"] for d in v1 if d.get("sha256")}
    lib_uins = {}
    for f in LIBRARY.glob("*.json"):
        s = json.loads(f.read_text(encoding="utf-8"))
        if s.get("uin"):
            lib_uins[s["uin"]] = f.name
    basket = [b.claim for b in generate_corpus(20, seed=11)]
    OUT_SPECS.mkdir(parents=True, exist_ok=True)
    for old in OUT_SPECS.glob("*.json"):
        old.unlink()

    seen: dict[str, str] = {}
    ledger = []
    for group, insurer, path in inputs():
        data = path.read_bytes()
        entry = {"group": group, "insurer": insurer, "file": f"{path.parent.name}/{path.name}"}
        if not data.startswith(b"%PDF"):
            entry.update(status="error", reason="not a PDF")
            ledger.append(entry)
            continue
        sha = hashlib.sha256(data).hexdigest()
        entry["sha256"] = sha
        kind = doc_kind(path.name)
        entry["doc_kind"] = kind
        if sha in v1_sha:
            entry.update(status="in_library", reason=f"same bytes as V1 step 1 file {v1_sha[sha]}")
        elif sha in seen:
            entry.update(status="duplicate", reason=f"same bytes as {seen[sha]}")
        elif kind == "other":
            entry.update(status="not_wording", reason="brochure, prospectus, form or notice (by file name)")
        if "status" in entry:
            ledger.append(entry)
            continue
        seen[sha] = entry["file"]
        try:
            doc = read_pdf(path)
        except Exception as err:  # noqa: BLE001 - recorded, not swallowed
            entry.update(status="error", reason=f"{type(err).__name__}: {err}"[:200])
            ledger.append(entry)
            continue
        entry["pages"] = len(doc.pages)
        result = build_spec(doc, insurer=insurer, source_kind="cis" if kind == "cis" else "wording")
        entry.update(line=result.line, line_evidence=result.line_evidence)
        if result.spec is None:
            entry.update(status="no_text" if result.line == "no_text" else "not_health", reason=result.failure)
            ledger.append(entry)
            continue
        spec = result.spec
        problems = []
        for claim in basket:
            try:
                adj = adjudicate(spec, claim)
            except Exception as err:  # noqa: BLE001
                problems.append(f"{claim.claim_id}: {type(err).__name__}: {err}"[:160])
                continue
            if not 0 <= adj.payable_amount <= adj.gross_amount:
                problems.append(f"{claim.claim_id}: payable {adj.payable_amount} outside [0, bill]")
        found = result.fields_found
        out_name = f"{insurer}__{_slug(path.stem)}__{spec.doc_id}.json"
        (OUT_SPECS / out_name).write_text(spec.model_dump_json(indent=1), encoding="utf-8", newline="\n")
        how, name_page, name_quote = result.product_name_source
        entry.update(status="parsed", spec=f"data/policy_specs/wordings_b4/{out_name}", uin=spec.uin,
                     uin_in_library=lib_uins.get(spec.uin) if spec.uin else None,
                     product_name=spec.product_name,
                     product_name_source={"method": how, "page": name_page, "quote": name_quote},
                     fields_found=sorted(found),
                     engine_fields_found=sorted(f for f in found if f in ENGINE_FIELDS),
                     executable=not problems, engine_problems=problems[:3], notes=result.notes)
        ledger.append(entry)

    parsed = [e for e in ledger if e["status"] == "parsed"]
    new = [e for e in parsed if not e["uin_in_library"]]
    by_insurer = defaultdict(Counter)
    for e in ledger:
        by_insurer[e["insurer"]][e["status"]] += 1
    fill = Counter(f for e in parsed for f in e["fields_found"])
    uins_new = {e["uin"] for e in new if e["uin"]}
    summary = {
        "files": len(ledger),
        "by_group": dict(Counter(e["group"] for e in ledger)),
        "status_counts": dict(Counter(e["status"] for e in ledger)),
        "not_health_by_line": dict(Counter(e.get("line") for e in ledger if e["status"] == "not_health")),
        "parsed": len(parsed),
        "parsed_uin_already_in_library": len(parsed) - len(new),
        "parsed_new": len(new),
        "parsed_new_distinct_uins": len(uins_new),
        "parsed_new_without_uin": sum(1 for e in new if not e["uin"]),
        "executable": sum(e["executable"] for e in parsed),
        "informative": sum(bool(e["engine_fields_found"]) for e in parsed),
        "field_fill_rate": {f: round(n / len(parsed), 3) for f, n in fill.most_common()} if parsed else {},
        "by_insurer": {k: dict(v) for k, v in sorted(by_insurer.items())},
    }
    write_json(OUT_JSON, {"summary": summary, "documents": ledger}, script=__file__,
               inputs=[V1, WORDINGS_MANIFEST])
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
