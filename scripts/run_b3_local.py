"""RSLM: local open models on the B3 settlement claims (reports/review/RSLM_design.md).

    python scripts/run_b3_local.py generate --model qwen7 --set dev --limit 12 --batch 1
    python scripts/run_b3_local.py generate --model qwen7 --set test
    python scripts/run_b3_local.py score

No API call. Each model runs on the local GPU, 4-bit NF4 (bitsandbytes), greedy,
with the SYSTEM prompt and variant-0 prompts the API arms saw: the
``deduction_a1.py`` of commit ``B3_PROMPT_COMMIT`` (byte-identical to the module
that ran ``results/b3_main.json``), loaded from git. Raw outputs go to
``runs/b3_local_slm/<model>/<set>_<method>.jsonl`` (gitignored); ``score``
writes ``results/b3_local_slm.json`` on the v1, v2_wait and v2_both keys with
the B3 scoring rules (``rescore_b3_medical.rescore_row``, ``analyse_b3.cell``).
Synthetic claims throughout.
"""
from __future__ import annotations

import argparse
import copy
import functools
import hashlib
import importlib.util
import json
import statistics
import subprocess
import sys
import time
import types
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.stats import benjamini_hochberg, mcnemar_correctness  # noqa: E402
from bima.models.deduction_a1 import max_tokens_for, parse_for  # noqa: E402
from bima.models.llm import LlmResponse  # noqa: E402
from bima.runprov import write_json  # noqa: E402

#: Parent of 2d9d38c (28 Nov), whose describe_policy is the keyword wording the API arms saw.
B3_PROMPT_COMMIT = "0f1b94f6a71906ec1cd6fa339456bcd3bc92f539"
SETS = ROOT / "data" / "benchmarks" / "b3"
KEYS = SETS / "keys_v2.json"
#: Added 28 Nov after the runs: the main key from 28 Nov (wording order); holds v1/v2_* unchanged too.
KEYS_V3 = SETS / "keys_v3.json"
RUNS = ROOT / "runs" / "b3_local_slm"
OUT = ROOT / "results" / "b3_local_slm.json"
IMPACT = ROOT / "results" / "engine_rule_impact.json"
READINGS = ("v1", "v2_wait", "v2_both")
SCORE_READINGS = (*READINGS, "v3", "v3_both")
STRATA = ("all", "easy", "medium", "hard")
METHODS = ("llm_direct", "pal")
VRAM_CAP_GB = 10.0

#: Pre-specified in the design; Llama-3.1-8B-Instruct and gemma-2-9b-it returned 403 (gated).
MODELS = {
    "qwen7": ("Qwen/Qwen2.5-7B-Instruct", "a09a35458c702b33eeacc393d103063234e8bc28", 8),
    "mistral7": ("mistralai/Mistral-7B-Instruct-v0.3", "c170c708c41dac9275d15a8fff4eca08d52bab71", 8),
    "phi35mini": ("microsoft/Phi-3.5-mini-instruct", "2fe192450127e6a83f7441aef6e3ca586c338b77", 4),
    # Exploratory, not in the design: Phi-3.5-mini unquantised (bf16), dev only, to check whether
    # the stray digits in its 4-bit PAL identifiers ("total00_payable") come from quantisation.
    "phi35mini_bf16": ("microsoft/Phi-3.5-mini-instruct",
                       "2fe192450127e6a83f7441aef6e3ca586c338b77", 1),
}
UNQUANTISED = {"phi35mini_bf16"}


@functools.cache
def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def b3_prompt_module() -> tuple[types.ModuleType, str]:
    """deduction_a1 as of B3_PROMPT_COMMIT, imported inside the bima.models package."""
    src = subprocess.run(["git", "show", f"{B3_PROMPT_COMMIT}:src/bima/models/deduction_a1.py"],
                         cwd=ROOT, capture_output=True, check=True).stdout
    name = "bima.models._deduction_a1_b3"
    mod = types.ModuleType(name)
    mod.__package__ = "bima.models"
    mod.__file__ = f"<git {B3_PROMPT_COMMIT[:12]}>/deduction_a1.py"
    sys.modules[name] = mod
    exec(compile(src.decode("utf-8"), mod.__file__, "exec"), mod.__dict__)  # noqa: S102
    return mod, hashlib.sha256(src).hexdigest()


def load_keys() -> dict[str, dict]:
    kv2 = json.loads(KEYS.read_text(encoding="utf-8"))
    return {cid: k for part in kv2["keys"].values() for cid, k in part.items()}


def load_cases(name: str, limit: int | None = None) -> list[dict]:
    """The frozen set; with ``limit``, the first ceil(limit/3) of each stratum (run_b3.load's rule)."""
    cases = json.loads((SETS / f"{name}.json").read_text(encoding="utf-8"))
    if limit:
        per: dict[str, list] = defaultdict(list)
        for c in cases:
            per[c["stratum"]].append(c)
        k = -(-limit // len(per))
        cases = [c for s in sorted(per) for c in per[s][:k]]
    return cases


def fence_closed(text: str) -> bool:
    """True once the reply holds a complete fenced block (two fences). run_pal reads only the
    first complete block, so stopping here cannot change a parsed PAL answer."""
    return text.count("```") >= 2


def parse(method: str, text: str) -> tuple[Decimal | None, str | None]:
    return parse_for(method, LlmResponse(text=text, model="local"))


def score_row(row: dict, truth: Decimal) -> dict:
    return _script("rescore_b3_medical").rescore_row(row, truth)


# ----------------------------------------------------------------------------- generation

def _load_model(key: str):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    rid, rev, _ = MODELS[key]
    tok = AutoTokenizer.from_pretrained(rid, revision=rev, padding_side="left")
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                           bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16)
    if key in UNQUANTISED:
        q = None
    model = AutoModelForCausalLM.from_pretrained(rid, revision=rev, quantization_config=q,
                                                 device_map={"": 0}, dtype=torch.bfloat16)
    model.eval()
    return tok, model


def _chat(tok, system: str, prompt: str) -> str:
    return tok.apply_chat_template([{"role": "system", "content": system},
                                    {"role": "user", "content": prompt}],
                                   add_generation_prompt=True, tokenize=False)


def _generate(tok, model, texts: list[str], method: str) -> list[dict]:
    import torch
    from transformers import StoppingCriteria, StoppingCriteriaList

    enc = tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to(0)
    plen = enc["input_ids"].shape[1]
    gc = copy.deepcopy(model.generation_config)
    gc.do_sample, gc.temperature, gc.top_p, gc.top_k = False, None, None, None
    gc.max_new_tokens = max_tokens_for(method)
    gc.pad_token_id = tok.pad_token_id
    fenced = [False] * len(texts)

    class FenceStop(StoppingCriteria):
        def __call__(self, input_ids, scores, **kw):
            out = torch.zeros(input_ids.shape[0], dtype=torch.bool, device=input_ids.device)
            for i in range(input_ids.shape[0]):
                if fenced[i]:
                    out[i] = True
                    continue
                if "`" in tok.decode(input_ids[i, -4:]) and fence_closed(
                        tok.decode(input_ids[i, plen:], skip_special_tokens=True)):
                    fenced[i] = out[i] = True
            return out

    stop = StoppingCriteriaList([FenceStop()]) if method == "pal" else None
    with torch.no_grad():
        gen = model.generate(**enc, generation_config=gc, stopping_criteria=stop)
    rows = []
    eos = gc.eos_token_id if isinstance(gc.eos_token_id, list) else [gc.eos_token_id]
    for i in range(len(texts)):
        new = gen[i, plen:].tolist()
        n = 0
        for t in new:
            if t in eos or t == tok.pad_token_id:
                break
            n += 1
        text = tok.decode(new[:n], skip_special_tokens=True)
        reason = ("fence" if fenced[i] else "length" if n >= gc.max_new_tokens else "eos")
        rows.append({"text": text, "out": n, "in": int(enc["attention_mask"][i].sum()),
                     "stop": reason})
    return rows


def generate(a) -> None:
    import torch

    torch.manual_seed(0)
    total = torch.cuda.get_device_properties(0).total_memory / 2**30
    torch.cuda.set_per_process_memory_fraction(min(1.0, VRAM_CAP_GB / total), 0)
    pm, psha = b3_prompt_module()
    keys = load_keys()
    cases = load_cases(a.set, a.limit)
    out_dir = RUNS / a.model
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    tok, model = _load_model(a.model)
    load_s = time.perf_counter() - t0
    rid, rev, default_batch = MODELS[a.model]
    print(f"{rid}@{rev[:8]} loaded in {load_s:.0f}s, "
          f"{torch.cuda.memory_allocated() / 2**30:.2f} GiB; prompts {psha[:12]}", flush=True)
    for method in a.methods.split(","):
        path = out_dir / f"{a.set}{'_l' + str(a.limit) if a.limit else ''}_{method}.jsonl"
        done = ({json.loads(x)["claim_id"] for x in path.read_text(encoding="utf-8").splitlines()}
                if path.exists() else set())
        todo = []
        for c in cases:
            if c["claim_id"] in done:
                continue
            from bima.schemas.claim import ClaimInput
            from bima.schemas.policy_spec import PolicySpec
            prompt = pm.prompt_for(method, PolicySpec.model_validate(c["spec"]),
                                   ClaimInput.model_validate(c["claim"]), 0)
            text = _chat(tok, pm.SYSTEM, prompt)
            todo.append((c, text, len(tok(text, add_special_tokens=False)["input_ids"])))
        todo.sort(key=lambda x: x[2])
        batch = a.batch or default_batch
        i = 0
        torch.cuda.reset_peak_memory_stats()
        while i < len(todo):
            chunk = todo[i:i + batch]
            t1 = time.perf_counter()
            try:
                res = _generate(tok, model, [x[1] for x in chunk], method)
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache()
                if batch == 1:
                    raise
                batch = max(1, batch // 2)
                print(f"  OOM: batch -> {batch}", flush=True)
                continue
            dt = time.perf_counter() - t1
            with path.open("a", encoding="utf-8", newline="\n") as fh:
                for (c, _, _), r in zip(chunk, res, strict=True):
                    pred, err = parse(method, r["text"])
                    k = keys[c["claim_id"]]
                    fh.write(json.dumps({
                        "model": rid, "revision": rev, "key": a.model, "set": a.set,
                        "method": method, "run": 0, "effort": "default",
                        "claim_id": c["claim_id"], "stratum": c["stratum"],
                        "interacting_rules": c["interacting_rules"],
                        "pred": None if pred is None else float(pred), "parse_error": err,
                        "keys": {r_: k[r_] for r_ in READINGS},
                        "in": r["in"], "out": r["out"], "stop": r["stop"],
                        "batch": len(chunk), "batch_seconds": round(dt, 3),
                        "seconds": round(dt / len(chunk), 3),
                        "peak_gib": round(torch.cuda.max_memory_allocated() / 2**30, 2),
                        "prompt_module_sha256": psha, "text": r["text"]}) + "\n")
            i += len(chunk)
            print(f"  {method}: {i}/{len(todo)} ({dt:.0f}s for {len(chunk)}; "
                  f"peak {torch.cuda.max_memory_allocated() / 2**30:.2f} GiB)", flush=True)
    meta = out_dir / "load.json"
    info = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}
    info[f"{a.set}:{a.methods}:{a.limit}"] = {"load_seconds": round(load_s, 1)}
    meta.write_text(json.dumps(info, indent=1), encoding="utf-8", newline="\n")


# ----------------------------------------------------------------------------- scoring

@functools.cache
def _score_keys() -> dict[str, dict]:
    """Every reading by claim id, from keys_v3.json (whose v1/v2 columns equal keys_v2.json)."""
    kv = json.loads(KEYS_V3.read_text(encoding="utf-8"))
    return {cid: k for part in kv["keys"].values() for cid, k in part.items()}


def _rows(path: Path, reading: str) -> list[dict]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        base = {**r, "truth": None, "error": None, "thinking": 0, "visible_out": r["out"],
                "cost": 0.0}
        if reading in r["keys"] and r["keys"][reading] != _score_keys()[r["claim_id"]][reading]:
            sys.exit(f"{r['claim_id']}: stored {reading} key differs from keys_v3.json")
        out.append(score_row(base, Decimal(_score_keys()[r["claim_id"]][reading])))
    return out


def score(_a) -> None:
    an = _script("analyse_b3")
    ambulance = set(json.loads(IMPACT.read_text(encoding="utf-8"))
                    ["ambulance_rule_ambiguous"]["b3_test"])
    files = sorted(RUNS.glob("*/*.jsonl"))
    res: dict = {"design": "reports/review/RSLM_design.md", "synthetic": True,
                 "api_cost_usd": 0.0, "electricity": "not measured",
                 "prompt_commit": B3_PROMPT_COMMIT, "models": {}, "test": {}, "dev_smoke": {},
                 "mcnemar_pal_v_direct": {}}
    for k, (rid, rev, b) in MODELS.items():
        res["models"][k] = {"id": rid, "revision": rev, "default_batch": b,
                            "quantisation": ("none (bf16), exploratory, dev only" if k in UNQUANTISED
                                             else "bitsandbytes 4-bit NF4, double quant, bf16 compute"),
                            "ran": any(f.parent.name == k for f in files)}
    for f in files:
        raw = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
        key, method = f.parent.name, raw[0]["method"]
        setname = f.stem[:-len(method) - 1]
        timing = {"rows": len(raw),
                  "seconds_per_claim": round(sum(r["seconds"] for r in raw) / len(raw), 2),
                  "batch_sizes": sorted({r["batch"] for r in raw}),
                  "peak_gib": max(r["peak_gib"] for r in raw),
                  "tokens_in_mean": round(sum(r["in"] for r in raw) / len(raw), 1),
                  "tokens_out_mean": round(sum(r["out"] for r in raw) / len(raw), 1),
                  "stop": {s: sum(r["stop"] == s for r in raw) for s in ("eos", "fence", "length")},
                  "parse_errors": sum(r["pred"] is None for r in raw),
                  "prompt_module_sha256": sorted({r["prompt_module_sha256"] for r in raw})}
        cell: dict = {"timing": timing}
        for reading in SCORE_READINGS:
            rows = _rows(f, reading)
            cell[reading] = {s: an.cell([r for r in rows if s == "all" or r["stratum"] == s])
                             for s in STRATA}
            cell[reading]["all_excl_ambulance"] = an.cell(
                [r for r in rows if r["claim_id"] not in ambulance])
            errs = sorted(r["abs_err"] for r in rows if r["abs_err"] is not None)
            # descriptive only (not in the design): MAE is dominated by a few absurd answers
            cell[reading]["all"]["median_abs_err_rupees"] = (
                round(statistics.median(errs), 2) if errs else None)
        bucket = res["test"] if setname == "test" else res["dev_smoke"].setdefault(setname, {})
        bucket.setdefault(key, {})[method] = cell
    labels, pvals, info = [], [], []
    for key in res["test"]:
        if not all(m in res["test"][key] for m in METHODS):
            continue
        for reading in ("v1", "v2_wait", "v3"):
            ex = {m: {r["claim_id"]: r["exact"] for r in _rows(RUNS / key / f"test_{m}.jsonl",
                                                                 reading)} for m in METHODS}
            ids = sorted(ex["pal"].keys() & ex["llm_direct"].keys())
            t = mcnemar_correctness([ex["pal"][i] for i in ids], [ex["llm_direct"][i] for i in ids])
            labels.append(f"{key} {reading}")
            pvals.append(t.p_value)
            info.append({"model": key, "reading": reading, "n": len(ids),
                         "pal_right_direct_wrong": t.b, "pal_wrong_direct_right": t.c})
    for row, corr in zip(info, benjamini_hochberg(pvals, labels), strict=True):
        res["mcnemar_pal_v_direct"][f"{row['model']} {row['reading']}"] = {
            **row, "p_raw": round(corr.p_raw, 6), "p_bh": round(corr.p_adj, 6),
            "significant_bh": corr.significant, "family_size": len(pvals)}
    write_json(OUT, res, script=__file__, seed=0,
               inputs=[SETS / "test.json", SETS / "dev.json", KEYS, KEYS_V3, IMPACT, *files])
    for key, cells in res["test"].items():
        for m, c in cells.items():
            print(f"{key:10} {m:11} " + "  ".join(
                f"{r}: {c[r]['all']['exact']}/{c[r]['all']['n']} {c[r]['all']['rate']:.3f} "
                f"{c[r]['all']['ci']} cat {c[r]['all']['catastrophic']}" for r in ("v1", "v2_wait", "v3"))
                + f"  {c['timing']['seconds_per_claim']} s/claim")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--model", required=True, choices=sorted(MODELS))
    g.add_argument("--set", required=True, choices=["dev", "test"])
    g.add_argument("--limit", type=int, default=None)
    g.add_argument("--methods", default=",".join(METHODS))
    g.add_argument("--batch", type=int, default=None)
    sub.add_parser("score")
    a = ap.parse_args()
    if a.cmd == "generate":
        if a.set == "test" and a.model in UNQUANTISED:
            sys.exit("the unquantised check is dev only")
        if a.set == "test" and a.limit:
            sys.exit("test is run whole")
        generate(a)
    else:
        score(a)


if __name__ == "__main__":
    main()
