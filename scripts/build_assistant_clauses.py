"""A1: the explainer's clause store, for the parsed library only.

    BIMA_DATA_ROOT=<data checkout> python scripts/build_assistant_clauses.py

Takes the clauses B6 step 1 cut from every health document
(``data/processed/clauses/health_clauses.jsonl``, ``bima.parsing.clauses``)
and keeps those of the documents in the parsed library
(``data/policy_specs/wordings``). Writes ``data/assistant/library_clauses.json.gz``,
which the demo ships, because ``data/processed`` is not in git. No text is
changed. Every clause keeps its id, page and section heading.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.assistant.library import STORE  # noqa: E402


def main() -> None:
    data_root = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
    source = data_root / "data" / "processed" / "clauses" / "health_clauses.jsonl"
    specs = sorted((ROOT / "data" / "policy_specs" / "wordings").glob("*.json"))
    ids = {json.loads(p.read_text(encoding="utf-8"))["doc_id"] for p in specs}
    docs: dict[str, list] = {}
    with source.open(encoding="utf-8") as fh:
        for line in fh:
            c = json.loads(line)
            key = c["doc_sha256"][:16]
            if key in ids:
                docs.setdefault(key, []).append(
                    [c["clause_id"], c["page"], c["heading"], c["text"]])
    missing = sorted(ids - docs.keys())
    if missing:
        raise SystemExit(f"no clauses for {len(missing)} library documents: {missing[:5]}")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                            text=True).stdout.strip()
    payload = {
        "_provenance": {
            "command": "python scripts/build_assistant_clauses.py",
            "source": "data/processed/clauses/health_clauses.jsonl (B6 step 1)",
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "git_commit": commit, "date": date.today().isoformat(),
            "documents": len(docs), "clauses": sum(len(v) for v in docs.values()),
            "columns": ["clause_id", "page", "heading", "text"]},
        "documents": docs,
    }
    STORE.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    # mtime=0: the same input gives the same bytes, so git sees no change.
    with STORE.open("wb") as out, gzip.GzipFile(fileobj=out, mode="wb", mtime=0,
                                                compresslevel=9) as gz:
        gz.write(raw)
    print(f"{payload['_provenance']['documents']} documents, "
          f"{payload['_provenance']['clauses']} clauses -> {STORE.relative_to(ROOT)} "
          f"({STORE.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
