"""Download the transfer-learning stack for A3.

The plan's chain is:

    InLegalBERT init -> LEDGAR -> CUAD -> ContractNLI -> ombudsman fine-tune

Every dataset here is CC-BY or MIT, deliberately. ILDC and IL-TUR are
CC-BY-NC and would make any derived model non-commercial, so they are not
fetched; that choice is documented rather than made by accident.

ContractNLI is the isomorphic task and the reason this chain works at all: a
hypothesis tested against a whole contract, with a **NotMentioned** class.
Insurers routinely deny on grounds the policy does not contain, and no 2-way
NLI set gives you that label.

Dataset ids on the Hub move around, so each entry lists candidates and the
first that loads wins. What actually resolved is written to the manifest.
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

CACHE = ROOT / "data" / "raw" / "transfer"
OUT = ROOT / "data" / "manifests" / "transfer_corpora.json"

#: (name, [candidate dataset ids], config, why we want it)
DATASETS: list[tuple[str, list[tuple[str, str | None]], str]] = [
    (
        "contractnli",
        [("kiddothe2b/contract-nli", None),
         ("nguha/legalbench", "contract_nli_confidentiality_of_agreement"),
         ("stanfordnlp/contract-nli", None)],
        "The isomorphic task: hypothesis vs whole contract, with NotMentioned.",
    ),
    (
        "cuad",
        [("theatticusproject/cuad-qa", None),
         ("cuad", None),
         ("dvgodoy/CUAD_v1_Contract_Understanding_clause_classification", None)],
        "Locate the governing clause in a long document. Stage one of adjudication.",
    ),
    (
        "ledgar",
        [("coastalcph/lex_glue", "ledgar"),
         ("lex_glue", "ledgar")],
        "60k provisions, 100 classes. Largest clause-type signal.",
    ),
    (
        "legalbench_contract_nli",
        [("nguha/legalbench", "contract_nli_explicit_identification")],
        "Held-out external generalisation probe.",
    ),
]

#: Encoders for the ladder. All ungated.
MODELS: list[tuple[str, str]] = [
    ("law-ai/InLegalBERT", "Pretrained on 5.4M Indian SC/HC docs. MIT. The cheapest certain win."),
    ("nlpaueb/legal-bert-base-uncased", "Legal register, non-Indian. Ladder rung."),
    ("bert-base-uncased", "The floor of the ladder."),
    ("answerdotai/ModernBERT-large", "Modern long-context encoder, top of the ladder."),
    ("BAAI/bge-m3", "B1 retrieval: multilingual, handles Hindi/code-mixed queries."),
]


def try_dataset(name: str, candidates, why: str) -> dict:
    from datasets import load_dataset

    for ds_id, config in candidates:
        try:
            print(f"  trying {ds_id}" + (f" [{config}]" if config else ""))
            ds = load_dataset(ds_id, config, cache_dir=str(CACHE))
            splits = {k: len(v) for k, v in ds.items()}
            cols = list(next(iter(ds.values())).features)
            print(f"    OK  splits={splits}")
            print(f"        columns={cols}")
            return {"name": name, "resolved": ds_id, "config": config,
                    "splits": splits, "columns": cols, "why": why}
        except Exception as err:  # noqa: BLE001 - probing many ids
            print(f"    no: {type(err).__name__}: {str(err)[:110]}")
    return {"name": name, "resolved": None, "why": why,
            "error": "no candidate id resolved"}


def try_model(model_id: str, why: str) -> dict:
    from huggingface_hub import snapshot_download

    try:
        print(f"  {model_id}")
        path = snapshot_download(
            model_id, cache_dir=str(CACHE / "models"),
            allow_patterns=["*.json", "*.txt", "*.model", "*.safetensors"],
        )
        size = sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file())
        print(f"    OK  {size / 1e6:.0f} MB")
        return {"model": model_id, "path": path, "bytes": size, "why": why}
    except Exception as err:  # noqa: BLE001
        print(f"    FAILED {type(err).__name__}: {str(err)[:130]}")
        return {"model": model_id, "error": f"{type(err).__name__}: {err}"[:300], "why": why}


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    CACHE.mkdir(parents=True, exist_ok=True)

    results: dict = {"datasets": [], "models": []}

    print("=== datasets ===")
    for name, candidates, why in DATASETS:
        print(f"\n{name}: {why}")
        try:
            results["datasets"].append(try_dataset(name, candidates, why))
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            results["datasets"].append({"name": name, "resolved": None, "error": "crashed"})

    print("\n=== models ===")
    for model_id, why in MODELS:
        results["models"].append(try_model(model_id, why))

    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")

    got_ds = [d for d in results["datasets"] if d.get("resolved")]
    got_m = [m for m in results["models"] if not m.get("error")]
    print(f"\n{'=' * 60}")
    print(f"  datasets: {len(got_ds)}/{len(DATASETS)}")
    print(f"  models:   {len(got_m)}/{len(MODELS)}")
    for d in results["datasets"]:
        if not d.get("resolved"):
            print(f"  MISSING dataset: {d['name']}")
    for m in results["models"]:
        if m.get("error"):
            print(f"  MISSING model: {m['model']}")
    print(f"  -> {OUT}")


if __name__ == "__main__":
    main()
