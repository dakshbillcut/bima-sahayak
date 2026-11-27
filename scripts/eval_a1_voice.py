"""A1 voice evaluation: did the transcript lead to the right answer?

For each clip, the intended question is the script line the speaker read
(data/voice/references.csv). The transcript "leads to the right answer" on a
policy when the explainer's offline path gives the same answer for the
transcript as for the script: the same route, the same abstention, the same
tool calls (tool and, for get_field/define, its argument; a clause search's
query text is ignored because it is the question itself), and the same
clauses cited and shown. Wording is not compared, so a paraphrase that yields
the same answer counts as right. No word error rate is computed: the script
is the intended question, not a verbatim transcript (data/voice/README.md).

This scores the speech-to-text step only. Whether the script's own answer is
a good one is the explainer's evaluation, not this one; clips whose question
the offline explainer does not handle (advice, letters, a bill dispute) are
marked so the reader can set them aside.

Run on all 130 parsed specs, offline, no key:
    python scripts/eval_a1_voice.py
"""
from __future__ import annotations

import csv
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.assistant import explain  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import stamp  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402

VOICE = ROOT / "data" / "voice"
SYSTEMS = {
    "Sarvam saaras:v4": (VOICE / "sarvam_saaras_v4.csv", "transcript"),
    "Whisper large-v3 (local)": (VOICE / "daksh_draft_transcripts.csv", "draft_text"),
}
OUT_CSV = ROOT / "reports" / "A1_voice_results.csv"
OUT_MD = ROOT / "reports" / "A1_voice.md"

#: Script questions the offline explainer is not built to answer; the A1
#: advisor (fit report), the scenario form, A5 letters and the C-dispute flow
#: own them. Listed by hand from the script, before scoring.
OUT_OF_EXPLAINER_SCOPE = {
    "daksh_en_04": "scenario (pay from pocket)", "daksh_hi_04": "scenario (pay from pocket)",
    "daksh_en_05": "advisor (which policy)", "daksh_hi_05": "advisor (which policy)",
    "daksh_en_06": "compare two policies", "daksh_en_08": "bill dispute",
    "daksh_hi_07": "bill dispute", "daksh_en_14": "needs claim history",
    "daksh_hi_13": "needs claim history", "daksh_hi_14": "scenario (bill amount)",
    "daksh_en_15": "letter writer (A5)", "daksh_hi_15": "letter writer (A5)",
}


#: The script spells numbers as words so speakers read them naturally; both
#: systems write digits. Same question, different text, and the explainer's
#: clause search treats them differently. The second score uses the script
#: with only these number words written as digits. Nothing else is changed.
NUMERALS = {
    "daksh_en_05": ("sixty four", "64"),
    "daksh_en_08": ("forty two thousand", "42,000"),
    "daksh_hi_05": ("चौंसठ", "64"),
    "daksh_hi_07": ("बयालीस हज़ार", "42,000"),
    "daksh_hi_14": ("नब्बे हज़ार", "90,000"),
}


def signature(a: explain.Answer) -> str:
    calls = []
    for c in a.tool_calls:
        args = {} if c.get("tool") == "search_clauses" else c.get("args", {})
        # Case is not part of the answer: define() looks terms up case-blind.
        args = {k: v.casefold() if isinstance(v, str) else v for k, v in args.items()}
        calls.append((c.get("tool"), json.dumps(args, sort_keys=True, ensure_ascii=False)))
    return json.dumps({
        "route": a.route, "abstained": a.abstained, "needs": sorted(a.needs),
        "calls": calls,
        "cited": sorted(c.get("clause_id", "") for c in a.citations),
        "shown": sorted(c.get("clause_id", "") for c in a.clauses),
    }, sort_keys=True, ensure_ascii=False)


def read(path: Path, col: str) -> dict[str, str]:
    with open(path, encoding="utf-8") as fh:
        return {Path(r.get("file") or r["clip"]).stem: r[col] for r in csv.DictReader(fh)}


def main() -> None:
    # Stamped before any output is written, so "dirty" means the code or inputs.
    prov = stamp(script=__file__, seed=None, inputs=[VOICE / "references.csv",
                                                     *(p for p, _ in SYSTEMS.values())])
    specs = [PolicySpec.model_validate_json(Path(p).read_text(encoding="utf-8"))
             for p in sorted(glob.glob(str(ROOT / "data/policy_specs/wordings/*.json")))]
    refs = read(VOICE / "references.csv", "script_text")
    hyps = {name: read(path, col) for name, (path, col) in SYSTEMS.items()}

    digit_refs = {clip: q.replace(*NUMERALS[clip]) if clip in NUMERALS else q
                  for clip, q in refs.items()}
    for clip, (words, _) in NUMERALS.items():
        assert words in refs[clip], f"{clip}: {words!r} not in the script"

    def sigs(texts):
        return {clip: [signature(explain.answer(s, q)) for s in specs] for clip, q in texts.items()}

    ref_sig, digit_sig = sigs(refs), sigs(digit_refs)
    ref_route = {clip: explain.answer(specs[0], q).route for clip, q in refs.items()}

    rows = []
    for name, texts in hyps.items():
        for clip, q in refs.items():
            hyp = [signature(explain.answer(s, texts[clip])) for s in specs]
            same = sum(h == r for h, r in zip(hyp, ref_sig[clip], strict=True))
            same_d = sum(h == r for h, r in zip(hyp, digit_sig[clip], strict=True))
            rows.append({"system": name, "clip": clip, "language": clip.split("_")[1],
                         "in_explainer_scope": clip not in OUT_OF_EXPLAINER_SCOPE,
                         "script_route": ref_route[clip],
                         "policies_same_answer": same, "policies": len(specs),
                         "right_on_all": same == len(specs),
                         "policies_same_answer_digits": same_d,
                         "right_on_all_digits": same_d == len(specs),
                         "script": q, "transcript": texts[clip]})

    OUT_CSV.parent.mkdir(exist_ok=True)
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    def tally(sel):
        n = len(sel)
        k = sum(r["right_on_all"] for r in sel)
        pol = sum(r["policies_same_answer"] for r in sel)
        tot = sum(r["policies"] for r in sel)
        return f"{k}/{n}", f"{pol}/{tot} ({pol / tot:.1%})"

    def ci(k: int, n: int) -> str:
        w = wilson(k, n)
        return f"{k}/{n} [{w.lo:.2f}, {w.hi:.2f}]"

    lines = [
        "# A1 voice evaluation: does the transcript lead to the right answer?",
        "",
        "Generated by `scripts/eval_a1_voice.py`. Inputs: 30 clips "
        "(`data/voice/daksh/`, several speakers, not the owner), the script they read "
        "(`data/voice/references.csv`), and the transcripts of two systems. "
        "A clip is right on a policy when the offline explainer gives the transcript the "
        "same answer as the script (route, abstention, tool calls, clauses cited and "
        "shown; wording ignored), checked on all "
        f"{len(specs)} parsed policies. No word error rate: the script is the intended "
        "question, not a verbatim transcript, and about 5% of clips were paraphrased "
        "by their speaker.",
        "",
        "Intervals: Wilson 95% over clips (the clip is the unit; the 130 policies of one "
        "clip are not independent, so the pair counts carry no interval).",
        "",
        "| System | Clips right on every policy [Wilson 95%] | Clip x policy pairs right | English | Hindi | In explainer scope |",
        "|---|---|---|---|---|---|",
    ]
    for name in hyps:
        sel = [r for r in rows if r["system"] == name]
        a, b = tally(sel)
        a = ci(sum(r["right_on_all"] for r in sel), len(sel))
        en = tally([r for r in sel if r["language"] == "en"])[0]
        hi = tally([r for r in sel if r["language"] == "hi"])[0]
        sc = tally([r for r in sel if r["in_explainer_scope"]])[0]
        lines.append(f"| {name} | {a} | {b} | {en} | {hi} | {sc} |")
    lines += ["", "**Second score: the script's number words written as digits** "
              f"({len(NUMERALS)} clips: " + ", ".join(NUMERALS) + "). The script spells "
              "numbers out for reading aloud and both systems write digits. That is the same "
              "question, but the explainer's clause search answers \"64\" and \"sixty four\" "
              "differently, so the first score counts it against speech-to-text.", "",
              "| System | Clips right on every policy [Wilson 95%] | Clip x policy pairs right |",
              "|---|---|---|"]
    for name in hyps:
        sel = [r for r in rows if r["system"] == name]
        k = sum(r["right_on_all_digits"] for r in sel)
        pol = sum(r["policies_same_answer_digits"] for r in sel)
        tot = sum(r["policies"] for r in sel)
        lines.append(f"| {name} | {ci(k, len(sel))} | {pol}/{tot} ({pol / tot:.1%}) |")
    lines += ["", "Earlier run (26 Nov 2026, before number words were read as digits in "
              "`bima.assistant.numwords`, `reports/A1_advisor.md`): Sarvam 24/30 and Whisper "
              "20/30 as written; 28/30 and 23/30 with digits. Superseded by the table above; "
              "the transcripts and the 30 clips are unchanged, only the explainer changed.",
              "", "Sarvam cost: $0.0147 for 138 s of audio (A1_advisor ledger). "
              "Whisper ran locally on the lab GPU and is a comparison, not the product's path.",
              "", "## Clips not right on every policy", "",
              "| System | Clip | Policies right | With digits | Script | Transcript |",
              "|---|---|---|---|---|---|"]
    for r in rows:
        if not r["right_on_all"]:
            lines.append(f"| {r['system']} | {r['clip']} | {r['policies_same_answer']}/{r['policies']} "
                         f"| {r['policies_same_answer_digits']}/{r['policies']} "
                         f"| {r['script']} | {r['transcript']} |")
    lines += ["", f"Clips whose question the offline explainer is not built for "
              f"({len(OUT_OF_EXPLAINER_SCOPE)}, listed before scoring): "
              + ", ".join(f"{k} ({v})" for k, v in OUT_OF_EXPLAINER_SCOPE.items())
              + ". For these, agreement still shows the transcript reached the same "
              "clauses, but the answer itself is not the feature's.", ""]
    git = prov["git"] or {}
    lines += [f"Provenance: `python {prov['script'].replace(chr(92), '/')}` at git `{git.get('commit')}`"
              f"{' (uncommitted changes)' if git.get('dirty') else ''}, {prov['utc']}, "
              "offline, no paid call.", ""]
    OUT_MD.write_bytes("\n".join(lines).encode("utf-8"))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
