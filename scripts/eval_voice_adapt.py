"""Voice adaptation: the one test on the 30 real clips (docs/VOICE_ADAPT.md §8-9).

Two stages:

    python scripts/eval_voice_adapt.py --decode   # GPU, once: whisper-medium base and adapters
    python scripts/eval_voice_adapt.py            # CPU: score every system, write the report

`--decode` checks every clip against its manifest sha256, decodes greedily with
the clip's language forced, and writes data/voice/whisper_medium_<system>.csv.
It refuses to overwrite an existing transcript file: the test is run once.
Sarvam saaras:v4 and Whisper large-v3 transcripts are the existing files
(no new call).

Scoring, per system, without and with number-word normalisation
(`bima.speech.numwords.normalise_numbers` on both script and transcript):
M1 right on every policy (eval_a1_voice's criterion, 130 parsed policies),
Wilson 95%; M2 clip x policy pairs; M3 script WER (pooled, bootstrap over
clips); M4 CER; by language and quiet/noisy (data/voice/clip_noise.csv).
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import subprocess
import sys
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.eval.stats import mcnemar_correctness, mde_mcnemar, wilson  # noqa: E402
from bima.speech.numwords import normalise_numbers  # noqa: E402
from bima.speech.textnorm import char_errors, word_errors  # noqa: E402
from eval_a1_voice import OUT_OF_EXPLAINER_SCOPE, signature  # noqa: E402

VOICE = ROOT / "data" / "voice"
MANIFEST = ROOT / "data" / "manifests" / "voice_clips_daksh.csv"
OUT_MD = ROOT / "reports" / "A1_voice_adapt.md"
OUT_CSV = ROOT / "reports" / "A1_voice_adapt_results.csv"
OUT_JSON = ROOT / "reports" / "A1_voice_adapt_summary.json"

ARMS = {"whisper-medium + LoRA enc+dec (primary)": "encdec",
        "whisper-medium + LoRA dec (secondary)": "dec"}
BASE = "whisper-medium (base)"
SARVAM = "Sarvam saaras:v4"
LARGE = "Whisper large-v3 (reference)"


#: The product's number-word normaliser (A1 advisor, `bima.assistant.numwords.normalise`),
#: used for the primary "with normalisation" scores at the lead's request
#: (docs/VOICE_ADAPT.md addendum A3). Until lead/voice is merged into main it is
#: read from main's blob (e20d8cf, the same blob lead/a1-advisor had), unchanged.
PRODUCT_NORMALISER_REF = "main:src/bima/assistant/numwords.py"


def product_normaliser():
    """(normalise function, where it came from)."""
    try:
        from bima.assistant.numwords import normalise
        return normalise, "bima.assistant.numwords (this checkout)"
    except ImportError:
        pass
    import importlib.util
    import tempfile

    blob = subprocess.run(["git", "rev-parse", PRODUCT_NORMALISER_REF], cwd=ROOT,
                          capture_output=True, text=True, check=True).stdout.strip()
    src = subprocess.run(["git", "show", PRODUCT_NORMALISER_REF], cwd=ROOT,
                         capture_output=True, check=True).stdout
    tmp = Path(tempfile.mkdtemp()) / "product_numwords.py"
    tmp.write_bytes(src)
    spec = importlib.util.spec_from_file_location("product_numwords", tmp)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.normalise, f"{PRODUCT_NORMALISER_REF} (git blob {blob})"


#: Scoring modes: no normalisation; the product's normaliser (primary); the
#: study's own (bima.speech.numwords, pre-registered; sensitivity).
MODES = ("raw", "product", "study")


def decoded_path(tag: str) -> Path:
    return VOICE / f"whisper_medium_{tag}.csv"


def check_clips() -> list[dict]:
    with open(MANIFEST, encoding="utf-8") as fh:
        clips = list(csv.DictReader(fh))
    for c in clips:
        sha = hashlib.sha256((VOICE / "daksh" / c["file"]).read_bytes()).hexdigest()
        assert sha == c["sha256"], f"{c['file']} does not match the manifest"
    assert len(clips) == 30
    return clips


def decode() -> None:
    import torch
    from peft import PeftModel
    from transformers import WhisperForConditionalGeneration, WhisperProcessor

    from voice_adapt_data import BASE_MODEL, transcribe
    from voice_audio import load_audio

    clips = check_clips()
    audio = {c["file"]: load_audio(VOICE / "daksh" / c["file"]) for c in clips}
    processor = WhisperProcessor.from_pretrained(BASE_MODEL)
    jobs = [("base", None)] + [(tag, ROOT / "models" / "voice_adapt" / tag)
                               for tag in ARMS.values()
                               if (ROOT / "models" / "voice_adapt" / tag).exists()]
    for tag, adapter in jobs:
        out = decoded_path(tag)
        if out.exists():
            print(f"{out.name} exists; the test is run once. Not decoding {tag} again.")
            continue
        model = WhisperForConditionalGeneration.from_pretrained(BASE_MODEL, dtype=torch.bfloat16)
        if adapter is not None:
            model = PeftModel.from_pretrained(model, str(adapter))
        model.to("cuda").eval()
        rows = []
        for lang in ("en", "hi"):
            files = [c["file"] for c in clips if c["file"].split("_")[1] == lang]
            hyps = transcribe(model, processor, [audio[f] for f in files], lang)
            rows += [{"file": f, "language": f"{lang}-IN", "model": BASE_MODEL,
                      "adapter": str(adapter.relative_to(ROOT)).replace("\\", "/") if adapter else "",
                      "transcript": h} for f, h in zip(files, hyps, strict=True)]
        rows.sort(key=lambda r: r["file"])
        with open(out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"-> {out.relative_to(ROOT)}")
        for r in rows:
            print(f"{r['file']}\t{r['transcript']}")
        del model
        torch.cuda.empty_cache()


def read(path: Path, col: str) -> dict[str, str]:
    with open(path, encoding="utf-8") as fh:
        return {Path(r.get("file") or r["clip"]).stem: r[col] for r in csv.DictReader(fh)}


def wer_text_no_numbers(text: str) -> str:
    """wer_text without the number step (the 'without normalisation' WER)."""
    t = unicodedata.normalize("NFC", text or "").casefold()
    t = t.replace("़", "").replace("ँ", "ं")
    t = "".join(" " if unicodedata.category(c)[0] in "PS" or c in "।॥" else c for c in t)
    return " ".join(t.split())


def boot_wer(errs: np.ndarray, refs: np.ndarray, seed: int = 0, n: int = 10_000):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(errs), size=(n, len(errs)))
    draws = errs[idx].sum(1) / refs[idx].sum(1)
    return float(errs.sum() / refs.sum()), float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def boot_wer_diff(ea, eb, refs, seed: int = 0, n: int = 10_000):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ea), size=(n, len(ea)))
    d = (ea[idx].sum(1) - eb[idx].sum(1)) / refs[idx].sum(1)
    return float((ea.sum() - eb.sum()) / refs.sum()), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))


def score() -> None:
    from bima.assistant import explain
    from bima.schemas.policy_spec import PolicySpec

    check_clips()
    specs = [PolicySpec.model_validate_json(Path(p).read_text(encoding="utf-8"))
             for p in sorted(glob.glob(str(ROOT / "data/policy_specs/wordings/*.json")))]
    refs = read(VOICE / "references.csv", "script_text")
    with open(VOICE / "clip_noise.csv", encoding="utf-8") as fh:
        noise = {r["clip"]: r["condition"] for r in csv.DictReader(
            line for line in fh if not line.startswith("#"))}
    systems = {BASE: read(decoded_path("base"), "transcript")}
    for name, tag in ARMS.items():
        if decoded_path(tag).exists():
            systems[name] = read(decoded_path(tag), "transcript")
    systems[SARVAM] = read(VOICE / "sarvam_saaras_v4.csv", "transcript")
    systems[LARGE] = read(VOICE / "daksh_draft_transcripts.csv", "draft_text")
    clips = sorted(refs)

    product_norm, product_src = product_normaliser()
    norm_fn = {"raw": lambda t: t, "product": product_norm, "study": normalise_numbers}
    cache: dict[str, list[str]] = {}

    def sigs(text: str) -> list[str]:
        if text not in cache:
            cache[text] = [signature(explain.answer(s, text)) for s in specs]
        return cache[text]

    rows = []
    for name, hyps in systems.items():
        for norm in MODES:
            f = norm_fn[norm]

            def wt(t, f=f):
                return wer_text_no_numbers(f(t))

            for clip in clips:
                ref, hyp = f(refs[clip]), f(hyps[clip])
                rs, hs = sigs(ref), sigs(hyp)
                same = sum(a == b for a, b in zip(rs, hs, strict=True))
                rw, hw = wt(refs[clip]).split(), wt(hyps[clip]).split()
                rows.append({
                    "system": name, "normalised": norm, "clip": clip,
                    "language": clip.split("_")[1], "condition": noise[clip],
                    "in_explainer_scope": clip not in OUT_OF_EXPLAINER_SCOPE,
                    "policies_same_answer": same, "policies": len(specs),
                    "right_on_all": same == len(specs),
                    "word_errors": word_errors(rw, hw), "ref_words": len(rw),
                    "char_errors": char_errors(" ".join(rw), " ".join(hw)),
                    "ref_chars": len(" ".join(rw)),
                    "script": refs[clip], "transcript": hyps[clip]})

    def sel(name, norm, **kw):
        return [r for r in rows if r["system"] == name and r["normalised"] == norm
                and all(r[k] == v for k, v in kw.items())]

    def m1(rs):
        k = sum(r["right_on_all"] for r in rs)
        iv = wilson(k, len(rs))
        return k, len(rs), iv.lo, iv.hi

    def m3(rs):
        e = np.array([r["word_errors"] for r in rs], float)
        n = np.array([r["ref_words"] for r in rs], float)
        return boot_wer(e, n)

    def m4(rs):
        return sum(r["char_errors"] for r in rs) / sum(r["ref_chars"] for r in rs)

    summary = {}
    for name in systems:
        for norm in MODES:
            rs = sel(name, norm)
            k, n, lo, hi = m1(rs)
            w, wlo, whi = m3(rs)
            entry = {"m1": [k, n, lo, hi],
                     "m2": [sum(r["policies_same_answer"] for r in rs), sum(r["policies"] for r in rs)],
                     "wer": [w, wlo, whi], "cer": m4(rs)}
            for key, kw in (("en", {"language": "en"}), ("hi", {"language": "hi"}),
                            ("quiet", {"condition": "quiet"}), ("noisy", {"condition": "noisy"})):
                sub = sel(name, norm, **kw)
                entry[key] = {"m1": list(m1(sub)), "wer": list(m3(sub)), "cer": m4(sub)}
            summary[f"{name} | {norm}"] = entry

    # Pre-registered comparison: primary arm against base, both normalised
    # (product normaliser, addendum A3).
    comparisons = {}
    for name in [n for n in ARMS if n in systems] + [SARVAM, LARGE]:
        a, b = sel(name, "product"), sel(BASE, "product")
        mc = mcnemar_correctness([r["right_on_all"] for r in a], [r["right_on_all"] for r in b])
        refs_w = np.array([r["ref_words"] for r in b], float)
        d, dlo, dhi = boot_wer_diff(np.array([r["word_errors"] for r in a], float),
                                    np.array([r["word_errors"] for r in b], float), refs_w)
        psi = mc.n_discordant / len(a)
        comparisons[name] = {"mcnemar_b_a_right_base_wrong": mc.b, "mcnemar_c": mc.c,
                             "p": mc.p_value, "wer_diff": [d, dlo, dhi],
                             "mde_mcnemar": mde_mcnemar(psi, len(a)) if psi else None}
    # Sarvam with against without normalisation (M1), paired.
    for name in systems:
        s_n, s_r = sel(name, "product"), sel(name, "raw")
        mc = mcnemar_correctness([r["right_on_all"] for r in s_n],
                                 [r["right_on_all"] for r in s_r])
        comparisons[f"{name}: product normaliser vs raw"] = {"b": mc.b, "c": mc.c,
                                                             "p": mc.p_value}

    prim = next((n for n in ARMS if n in systems), None)
    verdict = "no adapted model was decoded"
    if prim:
        c = comparisons[prim]
        a_k = summary[f"{prim} | product"]["m1"][0]
        b_k = summary[f"{BASE} | product"]["m1"][0]
        if c["wer_diff"][2] < 0 and a_k >= b_k:
            verdict = "adaptation helps"
        elif c["wer_diff"][1] > 0 or (a_k < b_k and c["p"] < 0.05):
            verdict = "adaptation hurts"
        else:
            verdict = "no detectable difference at n = 30"

    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    prov = {"command": "python scripts/eval_voice_adapt.py", "commit": commit,
            "date": f"{datetime.now(UTC):%Y-%m-%d}", "policies": len(specs),
            "product_normaliser": product_src,
            "study_normaliser": "bima.speech.numwords.normalise_numbers",
            "clips_manifest": "data/manifests/voice_clips_daksh.csv (sha256 checked)",
            "training_text": "data/manifests/voice_adapt_sentences.sha256"}
    OUT_JSON.write_bytes((json.dumps({"provenance": prov, "verdict": verdict,
                                      "summary": summary, "comparisons": comparisons},
                                     indent=1, ensure_ascii=False) + "\n").encode())
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(json.dumps({"verdict": verdict, "comparisons": comparisons}, indent=1))
    for k, v in summary.items():
        print(k, v["m1"][:2], f"WER {v['wer'][0]:.3f} [{v['wer'][1]:.3f}, {v['wer'][2]:.3f}]",
              f"CER {v['cer']:.3f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decode", action="store_true")
    args = ap.parse_args()
    decode() if args.decode else score()


if __name__ == "__main__":
    main()
