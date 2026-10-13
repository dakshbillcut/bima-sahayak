"""Fetch ContractNLI and CUAD from source.

The Hub route gave only LegalBench's ContractNLI *probe* subsets (8 train /
82 test), which are an evaluation slice, not the 10,319-example training set
the transfer chain needs. Both datasets are published directly by their
authors, so fetch them from there and stop guessing at Hub ids.

  ContractNLI  607 NDAs x 17 hypotheses = 10,319 examples, 3-way with
               evidence spans. CC BY 4.0.
  CUAD         510 contracts, 22,450 train QA spans, 41 clause categories.
               CC BY 4.0, commercial use permitted.

Both are CC-BY, which keeps the whole stack commercially clean alongside
InLegalBERT (MIT) and LEDGAR (CC BY 4.0).
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data" / "raw" / "transfer"
OUT = ROOT / "data" / "manifests" / "contractnli_cuad.json"

UA = "bima-sahayak-research/0.1 (academic research)"

SOURCES: dict[str, list[str]] = {
    "contractnli": [
        "https://stanfordnlp.github.io/contract-nli/resources/contract-nli.zip",
        "https://stanfordnlp.github.io/contract-nli/contract-nli.zip",
        "https://github.com/stanfordnlp/contract-nli/raw/main/data/contract-nli.zip",
    ],
    "cuad": [
        "https://github.com/TheAtticusProject/cuad/raw/main/data.zip",
        "https://zenodo.org/record/4595826/files/CUAD_v1.zip",
        "https://zenodo.org/records/4595826/files/CUAD_v1.zip",
    ],
}


def fetch(name: str, urls: list[str]) -> dict:
    target = DEST / name
    with httpx.Client(headers={"User-Agent": UA}, follow_redirects=True,
                      verify=False, timeout=300) as client:
        for url in urls:
            try:
                print(f"  trying {url}")
                resp = client.get(url)
            except httpx.HTTPError as err:
                print(f"    no: {type(err).__name__}: {str(err)[:90]}")
                continue
            if resp.status_code != 200:
                print(f"    no: HTTP {resp.status_code}")
                continue
            data = resp.content
            if not data.startswith(b"PK"):
                print(f"    no: {len(data)}B, not a zip "
                      f"({resp.headers.get('content-type', '')[:40]})")
                continue

            target.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                names = zf.namelist()
                zf.extractall(target)
            print(f"    OK  {len(data) / 1e6:.0f} MB, {len(names)} entries -> {target}")
            return {"name": name, "url": url, "bytes": len(data),
                    "entries": len(names), "path": str(target),
                    "sample": names[:12]}
    return {"name": name, "error": "no source resolved"}


def describe_json_files(root: Path, limit: int = 6) -> list[dict]:
    """Report what actually landed, so the shape is known before training."""
    out = []
    for path in sorted(root.rglob("*.json"))[:limit]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as err:  # noqa: BLE001
            out.append({"file": path.name, "error": str(err)[:80]})
            continue
        info: dict = {"file": str(path.relative_to(root)),
                      "mb": round(path.stat().st_size / 1e6, 1)}
        if isinstance(payload, dict):
            info["keys"] = list(payload)[:10]
            for key in ("documents", "data", "labels"):
                if isinstance(payload.get(key), list):
                    info[f"len_{key}"] = len(payload[key])
                    first = payload[key][0]
                    if isinstance(first, dict):
                        info[f"{key}_fields"] = list(first)[:12]
        elif isinstance(payload, list):
            info["len"] = len(payload)
        out.append(info)
    return out


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    results = []
    for name, urls in SOURCES.items():
        print(f"\n{name}")
        res = fetch(name, urls)
        if not res.get("error"):
            res["contents"] = describe_json_files(DEST / name)
        results.append(res)

    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print("\n" + "=" * 60)
    for res in results:
        if res.get("error"):
            print(f"  MISSING {res['name']}: {res['error']}")
        else:
            print(f"  OK {res['name']}: {res['entries']} entries")
            for c in res.get("contents", []):
                bits = {k: v for k, v in c.items() if k != "file"}
                print(f"     {c.get('file', '?')}  {bits}")
    print(f"  -> {OUT}")


if __name__ == "__main__":
    main()
