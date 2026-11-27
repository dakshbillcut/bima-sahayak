"""V1 step 1: parse every health policy document on disk into a PolicySpec.

Every PDF in ``data/raw/health_wordings/`` ends in exactly one state:

    parsed       a PolicySpec, checked by running it through the engine
    duplicate    same bytes (sha256) as a file already parsed
    not_health   content says motor, life, personal accident or unclear
    no_text      no extractable text (scanned)
    error        the PDF could not be read, with the exception

Nothing is patched by hand. Specs are written to
``data/policy_specs/wordings/`` (committed: small, public product documents,
no personal data) and the per-document ledger plus counts to
``results/v1_step1_parse.json``.

**Executable** means: the spec, with its assumed sum insured, adjudicates 20
standard synthetic claims (seed 11) without error and with
0 <= payable <= bill on every one. **Informative** counts the engine-relevant
terms actually read from the document (room cap, proportionate deduction,
exempt heads, co-pay, deductible, waiting periods, sub-limits): a spec with
none of them executes, but only on the assumed sum insured.

    python scripts/parse_health_wordings.py

``BIMA_DATA_ROOT`` points at the checkout holding ``data/raw`` (gitignored).
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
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
RAW = DATA_ROOT / "data" / "raw" / "health_wordings"
MANIFEST = ROOT / "data" / "manifests" / "health_policy_docs.csv"
OUT_SPECS = ROOT / "data" / "policy_specs" / "wordings"
OUT_JSON = ROOT / "results" / "v1_step1_parse.json"

ENGINE_FIELDS = ["room_rent", "proportionate_deduction", "proportionate_exempt_heads",
                 "co_pay", "deductible", "waiting_periods", "sub_limits"]


def sources() -> dict[str, dict]:
    """File name on disk -> manifest row, joined through the download log."""
    by_url = {}
    with MANIFEST.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            by_url[row["url"]] = row
    out = {}
    log = RAW / "_download_log.jsonl"
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        name = Path(entry["path"].replace("\\", "/")).name
        row = by_url.get(entry["url"]) or by_url.get(unquote(entry["url"]))
        out[name] = {"url": entry["url"], **(row or {})}
    return out


def _slug(text: str, n: int = 50) -> str:
    keep = "".join(c if c.isalnum() else "-" for c in text)
    return "-".join(p for p in keep.split("-") if p)[:n]


def main() -> None:
    meta = sources()
    basket = [b.claim for b in generate_corpus(20, seed=11, version=1)]
    OUT_SPECS.mkdir(parents=True, exist_ok=True)
    for old in OUT_SPECS.glob("*.json"):
        old.unlink()

    seen: dict[str, str] = {}
    ledger = []
    pdfs = sorted(p for p in RAW.iterdir() if p.suffix.lower() == ".pdf")
    for path in pdfs:
        info = meta.get(path.name, {})
        insurer = info.get("insurer") or "unknown"
        entry = {"file": path.name, "insurer": insurer,
                 "doc_type": info.get("doc_type") or "unknown",
                 "url": info.get("url")}
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        entry["sha256"] = sha
        if sha in seen:
            entry.update(status="duplicate", reason=f"same bytes as {seen[sha]}")
            ledger.append(entry)
            continue
        seen[sha] = path.name
        try:
            doc = read_pdf(path)
        except Exception as err:  # noqa: BLE001 - recorded, not swallowed
            entry.update(status="error", reason=f"{type(err).__name__}: {err}"[:200])
            ledger.append(entry)
            continue
        entry["pages"] = len(doc.pages)
        result = build_spec(doc, insurer=insurer,
                            source_kind="cis" if entry["doc_type"] == "cis" else "wording")
        entry.update(line=result.line, line_evidence=result.line_evidence)
        if result.spec is None:
            status = "no_text" if result.line == "no_text" else "not_health"
            entry.update(status=status, reason=result.failure)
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
        informative = sorted(f for f in found if f in ENGINE_FIELDS)
        out_name = f"{insurer}__{_slug(path.stem)}__{spec.doc_id}.json"
        (OUT_SPECS / out_name).write_bytes(spec.model_dump_json(indent=1).encode("utf-8"))
        how, name_page, name_quote = result.product_name_source
        entry.update(status="parsed", spec=f"data/policy_specs/wordings/{out_name}",
                     uin=spec.uin, product_name=spec.product_name,
                     product_name_source={"method": how, "page": name_page,
                                          "quote": name_quote},
                     fields_found=sorted(found),
                     engine_fields_found=informative,
                     executable=not problems, engine_problems=problems[:3],
                     notes=result.notes)
        ledger.append(entry)

    parsed = [e for e in ledger if e["status"] == "parsed"]
    counts = Counter(e["status"] for e in ledger)
    by_insurer = defaultdict(Counter)
    for e in ledger:
        by_insurer[e["insurer"]][e["status"]] += 1
        if e["status"] == "parsed":
            by_insurer[e["insurer"]]["executable"] += e["executable"]
            by_insurer[e["insurer"]]["informative"] += bool(e["engine_fields_found"])
    fill = Counter(f for e in parsed for f in e["fields_found"])
    summary = {
        "pdfs_on_disk": len(pdfs),
        "distinct_by_sha256": len(seen),
        "status_counts": dict(counts),
        "not_health_by_line": dict(Counter(e.get("line") for e in ledger
                                           if e["status"] == "not_health")),
        "parsed": len(parsed),
        "executable": sum(e["executable"] for e in parsed),
        "informative": sum(bool(e["engine_fields_found"]) for e in parsed),
        "engine_fields_found_distribution": dict(Counter(
            len(e["engine_fields_found"]) for e in parsed)),
        "field_fill_rate": {f: round(n / len(parsed), 3) for f, n in fill.most_common()}
                           if parsed else {},
        "by_insurer": {k: dict(v) for k, v in sorted(by_insurer.items())},
        "with_uin": sum(bool(e.get("uin")) for e in parsed),
        "product_name_method": dict(Counter(e["product_name_source"]["method"]
                                            for e in parsed)),
    }
    write_json(OUT_JSON, {"summary": summary, "documents": ledger}, script=__file__,
               inputs=[MANIFEST])
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
