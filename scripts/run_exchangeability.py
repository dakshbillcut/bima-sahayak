"""Phase 4.3: the exchangeability test (Oren et al., ICLR 2024).

If a model was trained on a dataset *in a particular order*, it assigns that
canonical ordering a higher log-likelihood than a random permutation of the
same examples. Under the null — the model never saw the dataset — the ordering
is exchangeable and the canonical order is just one permutation among many.

    p = (1 + #{shuffles at least as likely as canonical}) / (1 + n_shuffles)

**The ordering tested here is the published one**, not one of my own. My A3
splits were constructed for this project and have never been published, so no
model could have seen their order and the test on them would return null for an
uninteresting reason. What a model plausibly *did* see is a run of awards in the
order they appear inside a published Ombudsman book, so that is the sequence.

**This runs on an open-weights model, and therefore says nothing directly about
the API models actually evaluated.** It needs token log-probabilities, which the
OpenRouter endpoints do not return. What it can establish is whether this corpus
is the kind of public document that ends up in a pretraining crawl — evidence
about the corpus, not about Claude or Gemini. That limitation is not a caveat to
be buried; it is the main thing to say about the result.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402

#: data/processed is gitignored; BIMA_DATA_ROOT points at the checkout with it.
AWARDS = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "awards.jsonl"
SEED = 20260924
DEFAULT_MODEL = "Qwen/Qwen2.5-0.5B"


def out_path(model: str) -> Path:
    """One results file per model, so a second model can never replace the first.

    The 0.5B result keeps its original path; any other model gets its own.
    (A fixed path here would repeat silent bugs 15 and 16.)
    """
    if model == DEFAULT_MODEL:
        return ROOT / "results" / "exchangeability.json"
    slug = "".join(c if c.isalnum() else "-" for c in model).strip("-")
    return ROOT / "results" / f"exchangeability__{slug}.json"


def load_sequences(n_sequences: int, run_length: int, excerpt_chars: int,
                   rng) -> list[dict]:
    """Runs of consecutive awards, in the order they appear in one book."""
    awards = [json.loads(line) for line in AWARDS.open(encoding="utf-8")]
    by_doc: dict[str, list] = {}
    for a in awards:
        by_doc.setdefault(a.get("source_doc", "?"), []).append(a)
    # Within a document the parse order is the order of appearance, because
    # the splitter walks the text start to finish.
    eligible = [(doc, rows) for doc, rows in by_doc.items()
                if len(rows) >= run_length * 2]
    if not eligible:
        return []

    out = []
    for _ in range(n_sequences):
        doc, rows = eligible[int(rng.integers(0, len(eligible)))]
        start = int(rng.integers(0, len(rows) - run_length))
        run = rows[start: start + run_length]
        excerpts = [" ".join((r.get("full_text") or "")[:excerpt_chars].split())
                    for r in run]
        # The coherence control: the same awards in an order that is coherent
        # but was never published. Sorting by insurer groups related awards
        # together exactly as the published order tends to, without being the
        # published order.
        order = sorted(range(len(run)),
                       key=lambda i: ((run[i].get("insurer_normalised") or "~"),
                                      str(run[i].get("award_date") or "")))
        out.append({
            "source_doc": doc, "start": start, "run_length": run_length,
            "case_numbers": [r.get("case_no") for r in run],
            "excerpts": excerpts,
            "control_excerpts": [excerpts[i] for i in order],
            "control_is_identity": order == list(range(len(run))),
        })
    return out


def sequence_logprob(model, tokenizer, pieces: list[str], device) -> float:
    """Total log-likelihood of the concatenated pieces, in the order given."""
    import torch

    text = "\n\n".join(pieces)
    ids = tokenizer(text, return_tensors="pt", truncation=True,
                    max_length=4096).input_ids.to(device)
    if ids.shape[1] < 2:
        return float("nan")
    with torch.no_grad():
        logits = model(ids).logits
    logprobs = torch.log_softmax(logits[:, :-1].float(), dim=-1)
    target = ids[:, 1:]
    token_lp = logprobs.gather(-1, target.unsqueeze(-1)).squeeze(-1)
    return float(token_lp.sum().item())


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(line_buffering=True)

    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--awards", default=None,
                    help="award file to sample sequences from (default data/processed/awards.jsonl); "
                         "R3 read the pre-dedup file, now awards.with_duplicates.jsonl")
    ap.add_argument("--dtype", default="float16", choices=["float16", "bfloat16"],
                    help="GPU weight dtype (R3 used float16)")
    ap.add_argument("--overwrite", action="store_true",
                    help="replace an existing results file for this model")
    ap.add_argument("--sequences", type=int, default=25)
    ap.add_argument("--run-length", type=int, default=12)
    ap.add_argument("--excerpt-chars", type=int, default=600)
    ap.add_argument("--shuffles", type=int, default=50)
    ap.add_argument("--resume", action="store_true",
                    help="continue from the per-sequence checkpoint of an interrupted run")
    args = ap.parse_args()
    global AWARDS
    if args.awards:
        AWARDS = Path(args.awards)
    OUT = out_path(args.model)
    # One row per finished sequence, with the generator state after it, so a
    # killed run resumes to exactly the result an uninterrupted run gives.
    CKPT = OUT.with_suffix(".partial.jsonl")
    if OUT.exists() and not args.overwrite:
        sys.exit(f"{OUT} exists; pass --overwrite to replace it")

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    rng = np.random.default_rng(SEED)
    sequences = load_sequences(args.sequences, args.run_length,
                               args.excerpt_chars, rng)
    if not sequences:
        print("no document holds enough awards for a run; nothing to test")
        write_json(OUT, {"status": "no eligible sequences"}, script=__file__,
                   seed=SEED, inputs=[AWARDS])
        return
    print(f"{len(sequences)} sequences of {args.run_length} consecutive awards, "
          f"{args.excerpt_chars} chars each")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"loading {args.model} on {device.type} ...")
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=getattr(torch, args.dtype) if device.type == "cuda" else torch.float32,
    ).to(device).eval()
    n_params = sum(p.numel() for p in model.parameters())
    print(f"  {n_params / 1e6:.0f}M parameters")

    rows = []
    n_identity = 0
    if args.resume and CKPT.exists():
        for line in CKPT.read_text(encoding="utf-8").splitlines():
            saved = json.loads(line)
            if saved.get("config") != vars(args) | {"resume": True}:
                sys.exit(f"{CKPT} was written with different arguments")
            rows.append(saved["row"])
            rng.bit_generator.state = saved["rng_state"]
        n_identity = sum(r["control_is_identity"] for r in rows)
        print(f"  resuming after {len(rows)} sequences from {CKPT.name}")
    else:
        CKPT.write_text("", encoding="utf-8")
    for i, seq in enumerate(sequences, 1):
        if i <= len(rows):
            continue
        canonical = sequence_logprob(model, tokenizer, seq["excerpts"], device)
        control = sequence_logprob(model, tokenizer, seq["control_excerpts"],
                                   device)
        if seq["control_is_identity"]:
            n_identity += 1
        shuffled = []
        for _ in range(args.shuffles):
            order = rng.permutation(len(seq["excerpts"]))
            pieces = [seq["excerpts"][j] for j in order]
            shuffled.append(sequence_logprob(model, tokenizer, pieces, device))
        shuffled = np.array([s for s in shuffled if np.isfinite(s)])
        # One-sided: contamination makes the canonical order MORE likely.
        at_least = int((shuffled >= canonical).sum())
        p = (1 + at_least) / (1 + len(shuffled))
        z = ((canonical - shuffled.mean()) / shuffled.std()
             if shuffled.std() > 0 else float("nan"))
        z_control = ((control - shuffled.mean()) / shuffled.std()
                     if shuffled.std() > 0 else float("nan"))
        rows.append({"sequence": i, "source_doc": seq["source_doc"],
                     "start": seq["start"],
                     "canonical_logprob": canonical,
                     "control_logprob": control,
                     "control_is_identity": seq["control_is_identity"],
                     "shuffled_mean": float(shuffled.mean()),
                     "shuffled_sd": float(shuffled.std()),
                     "n_shuffles": int(len(shuffled)),
                     "n_at_least_as_likely": at_least,
                     "p_value": p, "z": float(z),
                     "z_control": float(z_control),
                     "z_excess": float(z - z_control)})
        with CKPT.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"config": vars(args) | {"resume": True},
                                 "row": rows[-1],
                                 "rng_state": rng.bit_generator.state}) + "\n")
        print(f"  seq {i:>3}/{len(sequences)}  canonical z={z:+.2f} p={p:.3f}   "
              f"insurer-sorted control z={z_control:+.2f}   "
              f"excess={z - z_control:+.2f}")

    ps = np.array([r["p_value"] for r in rows])
    zs = np.array([r["z"] for r in rows if np.isfinite(r["z"])])
    # Fisher's method over the per-sequence p-values.
    from scipy import stats as sps
    chi2 = -2 * np.log(np.clip(ps, 1e-12, 1.0)).sum()
    fisher_p = float(sps.chi2.sf(chi2, df=2 * len(ps)))

    zc = np.array([r["z_control"] for r in rows if np.isfinite(r["z_control"])])
    excess = np.array([r["z_excess"] for r in rows
                       if np.isfinite(r["z_excess"])])
    usable_control = [r for r in rows if not r["control_is_identity"]]
    zc_u = np.array([r["z_control"] for r in usable_control
                     if np.isfinite(r["z_control"])])
    ex_u = np.array([r["z_excess"] for r in usable_control
                     if np.isfinite(r["z_excess"])])

    print(f"\n  sequences with p < 0.05           : {(ps < 0.05).sum()}/{len(ps)}")
    print(f"  expected under the null at 5%     : {0.05 * len(ps):.1f}")
    print(f"  mean z, canonical vs shuffled     : {zs.mean():+.3f}")
    print(f"  mean z, insurer-sorted control    : {zc.mean():+.3f}")
    print(f"  mean excess of canonical over it  : {excess.mean():+.3f}")
    print(f"  control orderings identical to canonical: {n_identity}/{len(rows)}")
    if len(zc_u):
        print(f"  excluding those: control z {zc_u.mean():+.3f}, "
              f"excess {ex_u.mean():+.3f}")
    print(f"  Fisher combined p (canonical)     : {fisher_p:.4g}")

    # The control carries the same local coherence as the published order but
    # was never published. Only an excess of canonical *over* control speaks
    # to memorisation.
    from scipy import stats as sps2
    if len(ex_u) > 2:
        t_stat, t_p = sps2.ttest_1samp(ex_u, 0.0)
        print(f"  excess over control, t-test       : t={t_stat:+.2f}, "
              f"p={t_p:.4g}  (n={len(ex_u)})")
    else:
        t_stat = t_p = float("nan")
        print("  excess over control: too few non-identical controls to test")

    coherence_explains = bool(len(zc_u) and zc_u.mean() > 0
                              and (not np.isfinite(t_p) or t_p >= 0.05))
    if coherence_explains:
        verdict = ("the canonical ordering is favoured, but so is an ordering "
                   "that was never published; local topical coherence explains "
                   "the effect and this is NOT evidence of contamination")
    elif fisher_p < 0.05 and zs.mean() > 0 and np.isfinite(t_p) and t_p < 0.05:
        verdict = ("the canonical ordering is favoured beyond what topical "
                   "coherence explains; consistent with contamination")
    else:
        verdict = "no evidence of contamination in this ordering"
    print(f"  -> {verdict}")

    write_json(OUT, {
        "model": args.model, "n_params": int(n_params),
        "sequences": len(rows), "run_length": args.run_length,
        "excerpt_chars": args.excerpt_chars, "shuffles": args.shuffles,
        "per_sequence": rows,
        "n_significant": int((ps < 0.05).sum()),
        "expected_under_null": 0.05 * len(ps),
        "mean_z": float(zs.mean()),
        "mean_z_control": float(zc.mean()) if len(zc) else None,
        "mean_z_excess": float(excess.mean()) if len(excess) else None,
        "n_control_identical_to_canonical": n_identity,
        "mean_z_control_excl_identical": float(zc_u.mean()) if len(zc_u) else None,
        "mean_z_excess_excl_identical": float(ex_u.mean()) if len(ex_u) else None,
        "excess_t_stat": float(t_stat), "excess_p": float(t_p),
        "fisher_chi2": float(chi2), "fisher_p": fisher_p,
        "verdict": verdict,
        "control": (
            "The same awards sorted by insurer: an ordering with the same "
            "local topical coherence as the published one, which was never "
            "published. A model prefers coherent text whether or not it "
            "memorised the file, so only the excess of canonical over this "
            "control speaks to contamination."),
        "limitation": (
            "Run on an open-weights model because the evaluated API models do "
            "not return token log-probabilities. Establishes whether this "
            "corpus is the kind of public document that enters a pretraining "
            "crawl; says nothing directly about Claude or Gemini."),
    }, script=__file__, seed=SEED, inputs=[AWARDS])
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
