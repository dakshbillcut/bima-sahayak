"""Write every prompt used in a paid or model run to ``docs/prompts/``, verbatim from the code.

    python scripts/extract_prompts.py            # write docs/prompts/*.prompt.txt, MANIFEST.json, README.md
    python scripts/extract_prompts.py --check    # exit 1 if any written prompt no longer matches the code
    BIMA_ALT_REPOS="<trackB clone>;<data checkout>" python scripts/extract_prompts.py   # run checks also in those clones

Each registry entry names one source file and the symbols in it that make up a prompt: constants
(the string itself is written), and the functions that assemble the prompt (their source is written,
character for character). The body of each file is what ``tests/test_prompts_extracted.py`` compares
with the code, so a prompt edited in the code without re-running this script fails the suite.

The header records, per file: the last commit that changed the source file, the line range of each
symbol, the SHA-256 of the body, and, for each result file that used the prompt, whether the
symbols' source at the commit that result file records is the same as now. A run made from a dirty
tree is marked so: its uncommitted edits cannot be recovered.

Entries whose source file is not on this branch (another stream's work not yet merged) are listed in
README.md as pending and skipped; re-run after the merge.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "prompts"
SEP = "# " + "-" * 70

# One entry per place in the code that defines a prompt. "module" is set for files under src/
# (constants are read from the imported module, so the string is exactly what the code sends);
# scripts are parsed, never imported. "files" are data files whose text goes into the prompt.
REGISTRY: list[dict] = [
    {
        "id": "a1_settlement_methods",
        "title": "Settlement arithmetic: direct, chain of thought, structured JSON, PAL, with paraphrases v0-v4",
        "source": "src/bima/models/deduction_a1.py",
        "module": "bima.models.deduction_a1",
        "symbols": ["SYSTEM", "SYSTEM_WORDING_ORDER", "system_for", "PROMPT_VARIANTS", "describe_policy",
                    "describe_claim", "prompt_for",
                    "max_tokens_for"],
        "runs": ["A1 (Phase 3/5, OpenRouter)", "R5 paraphrase study (variants v1-v4)",
                 "Track A model ladder M1 (22 Oct, outside the ledger)", "fresh-claims holdout v1 and v2",
                 "pilot_claude_models", "B3 ladder: main, M2/M3 effort, hard repeats, stress, others, Fable 5.2",
                 "B4 generator drafts"],
        "results": ["results/b3_main.json", "results/b3_m2_low.json", "results/b3_m3_medium.json",
                    "results/b3_m3_high.json", "results/b3_hard_repeats.json", "results/b3_stress.json",
                    "results/b3_others.json", "results/b3_others_sonnet46.json",
                    "results/b3_reserve_fable52.json", "results/holdout_v2.json",
                    "results/model_ladder_m1.json", "results/pilot_claude_models.json"],
        "notes": "B3 and the holdouts use variant 0 only (prompt_for(..., 0)); R5 ran v1-v4. Effort and "
                 "thinking settings for direct Anthropic calls: entry anthropic_direct_settings.",
    },
    {
        "id": "b4_verification_rungs",
        "title": "B4 verification ladder: LLM judge, chain of verification, self-consistency draft",
        "source": "src/bima/models/verification_b4.py",
        "module": "bima.models.verification_b4",
        "symbols": ["JUDGE_SYSTEM", "JUDGE", "COVE_SYSTEM", "COVE", "COT_FOR_SAMPLING",
                    "SELF_CONSISTENCY_K", "SELF_CONSISTENCY_TEMPERATURE"],
        "runs": ["B4 (Phase 4) and B4 scaled (n = 100 per arm)", "fresh-claims holdout v1/v2 (B4 draft)"],
        "results": ["results/holdout_v2.json"],
    },
    {
        "id": "b4_lineitem_generator",
        "title": "B4 scaled: head-by-head generator whose output the line-item gate reads",
        "source": "scripts/run_b4_scaled.py",
        "symbols": ["LINEITEM_SYSTEM", "LINEITEM"],
        "runs": ["B4 scaled, line-item rung"],
        "results": [],
    },
    {
        "id": "a3_entailment",
        "title": "A3 clause-denial entailment, zero-shot and 3-shot (system, task, user template, shot template)",
        "source": "src/bima/models/entailment_llm.py",
        "module": "bima.models.entailment_llm",
        "symbols": ["SYSTEM", "TASK", "PROMPT", "SHOT", "PREMISE_CHARS", "LABELS", "build_shots"],
        "runs": ["A3 Phase 2 prompted arms (run_a3_llm.py)", "A3 v2 prompted (OpenRouter and Claude batches)",
                 "A3 v3 prompted: Haiku 4.5, Haiku 5.5, Gemini Flash-Lite, Sonnet 5.5 and Opus 5.5 (L10)",
                 "B8 item 4 counterfactual"],
        "results": ["results/a3_v2.json", "results/a3_v2_claude_models.json", "results/a3_v3.json",
                    "results/b8_counterfactual.json"],
        "notes": "The shots are build_shots(train, 3) on each split's own train file (fixed, not retrieved).",
    },
    {
        "id": "a3_v3_prompted_runner",
        "title": "A3 v3 prompted runner: how the zero-shot and 3-shot prompts are filled",
        "source": "scripts/run_a3_v3_prompted.py",
        "symbols": ["prompts"],
        "runs": ["A3 v3 prompted arms, including the L10 Sonnet 5.5 and Opus 5.5 arms"],
        "results": ["results/a3_v3.json"],
    },
    {
        "id": "b8_counterfactual_prompts",
        "title": "B8 item 4: the same A3 prompt on the published and the rewritten premise",
        "source": "scripts/b8_counterfactual.py",
        "symbols": ["_prompts"],
        "runs": ["B8 item 4 counterfactual contamination"],
        "results": ["results/b8_counterfactual.json"],
        "notes": "The rewrite itself is deterministic and uses no model (rewrite() in the same file).",
    },
    {
        "id": "a2_cis_extraction",
        "title": "A2 / R4: Customer Information Sheet extraction to JSON",
        "source": "src/bima/models/cis_extraction_llm.py",
        "module": "bima.models.cis_extraction_llm",
        "symbols": ["SCHEMA_FIELDS", "SYSTEM", "PROMPT", "build_prompt"],
        "runs": ["A2 CIS extraction (run_a2_llm.py)", "R4 uncertain-CIS recheck"],
        "results": ["results/r4_uncertain_cis.json"],
    },
    {
        "id": "contamination_guided_completion",
        "title": "Contamination probe: guided and control completion of an award's opening",
        "source": "src/bima/eval/contamination.py",
        "module": "bima.eval.contamination",
        "symbols": ["GUIDED_SYSTEM", "GUIDED", "CONTROL", "build_prompts"],
        "runs": ["Contamination study (report 04)", "R5 guided completion at n = 200 (Claude)"],
        "results": ["results/contamination.json"],
    },
    {
        "id": "b6_term_prelabel",
        "title": "B6 clause pre-labels (dicey terms), Claude Haiku 5.5 and Gemini 2.5 Flash-Lite",
        "source": "src/bima/models/term_prelabel.py",
        "module": "bima.models.term_prelabel",
        "symbols": ["SYSTEM", "GUIDE", "PROMPT", "FLAGS", "build_prompt"],
        "runs": ["B6 pre-label pilot (40 texts)", "B6 full pre-labels (silver training data)"],
        "results": ["results/b6_prelabels_pilot.json", "results/b6_prelabels_full.json"],
    },
    {
        "id": "b7_bill_readers",
        "title": "B7 LLM bill readers (vision and OCR-text arms)",
        "source": "scripts/run_b7_llm_readers.py",
        "symbols": ["PROMPT", "claude_content"],
        "runs": ["B7 reader comparison (Haiku 5.5, Sonnet 5.5, Gemini Flash-Lite; vision and OCR text)"],
        "results": ["results/b7_readers_v2.json"],
    },
    {
        "id": "a4_vision_reader",
        "title": "A4 default bill reader (Gemini 2.5 Flash-Lite on the image), the B7 prompt word for word",
        "source": "src/bima/bills/vision.py",
        "module": "bima.bills.vision",
        "symbols": ["MODEL", "PROMPT", "TEMPERATURE", "MAX_TOKENS"],
        "runs": ["A4 claim understander, default reader since 27 Nov", "A4 vision evaluation"],
        "results": ["results/a4_claims_eval_vision.json"],
    },
    {
        "id": "a5_appeal_letters",
        "title": "A5 appeal and Ombudsman letters: system prompt, first prompt, retry after the fact lock",
        "source": "src/bima/appeal/letters.py",
        "module": "bima.appeal.letters",
        "symbols": ["SYSTEM", "DISCLAIMER", "_prompt", "_retry_prompt"],
        "runs": ["A5 450-letter evaluation (run_a5_letters.py)", "A5 live letters (cheapest passing model)",
                 "C7 recheck after the owner's letter review"],
        "results": ["results/a5_letters_eval.json", "results/a5_live_letters.json"],
    },
    {
        "id": "r6_annotator_b",
        "title": "R6 annotator B (Gemini 2.5 Flash): the annotation guide plus the policy text",
        "source": "scripts/run_r6_annotator_b.py",
        "symbols": ["SYSTEM", "MODEL", "main"],
        "files": ["docs/POLICYSPEC_ANNOTATION_GUIDE.md"],
        "runs": ["R6 second annotator, 25 policy wordings"],
        "results": ["results/r6_compare.json"],
        "notes": "The whole annotation guide is the first part of the user prompt; its SHA-256 is in the body.",
    },
    {
        "id": "anthropic_direct_settings",
        "title": "Call parameters for direct Anthropic calls and batches (effort, thinking, max tokens)",
        "source": "src/bima/llm/anthropic_direct.py",
        "module": "bima.llm.anthropic_direct",
        "symbols": ["SETTINGS", "EFFORT_MODELS", "params_for"],
        "runs": ["every direct Anthropic run: B3, holdout v2, A3 v2/v3 Claude arms, B6, B7, B8, A5"],
        "results": ["results/b3_main.json", "results/a3_v3.json"],
    },
    {
        "id": "a1_advisor_orchestrator",
        "title": "A1 advisor and explainer: the model's system prompt and tools",
        "source": "src/bima/assistant/orchestrator.py",
        "module": "bima.assistant.orchestrator",
        "symbols": ["SYSTEM"],
        "runs": ["A1 advisor pilot runs 1 and 2 (A1_advisor, 52 calls)",
                 "A1 step 5 (A1_advisor, 5,049 calls; rules 1-6, before rule 7)",
                 "A1 v2 pilot and test (A1_advisor, 2,482 calls; with rule 7, before rule 8)"],
        "results": ["results/a1_eval.json", "results/a1_v2_eval.json"],
        "pending": "lead/a1-advisor (not merged into this branch when the script was written)",
    },
]


#: Other clones whose history holds run commits this checkout lacks (Track B's clone and the data
#: checkout): ``BIMA_ALT_REPOS`` = paths joined by os.pathsep. Used only for the run checks.
ALT_REPOS = [Path(x) for x in os.environ.get("BIMA_ALT_REPOS", "").split(os.pathsep) if x]


def git(*args: str, cwd: Path | None = None) -> str | None:
    try:
        out = subprocess.run(["git", *args], cwd=cwd or ROOT, capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.decode("utf-8", "replace") if out.returncode == 0 else None


def _nodes(tree: ast.Module) -> dict[str, ast.AST]:
    found: dict[str, ast.AST] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            found[node.name] = node
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    found[t.id] = node
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            found[node.target.id] = node
    return found


def segments(text: str, symbols: list[str]) -> dict[str, tuple[str, int, int, ast.AST]]:
    """Source text, first and last line, and node of each top-level symbol."""
    tree = ast.parse(text)
    nodes = _nodes(tree)
    out = {}
    for s in symbols:
        if s in nodes:
            n = nodes[s]
            start = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])])
            seg = "\n".join(text.splitlines()[start - 1:n.end_lineno])
            out[s] = (seg, start, n.end_lineno, n)
    return out


def render_value(name: str, value) -> list[tuple[str, str]]:
    """(section title, text) pairs for one constant's runtime value."""
    if isinstance(value, str):
        return [(f"{name} (string)", value)]
    if isinstance(value, dict) and value and all(
            isinstance(v, list) and all(isinstance(x, str) for x in v) for v in value.values()):
        return [(f"{name}[{k!r}][{i}] (string)", x) for k, v in value.items() for i, x in enumerate(v)]
    if isinstance(value, dict) and all(isinstance(v, str) for v in value.values()):
        return [(f"{name} (dict)", json.dumps(value, indent=2, ensure_ascii=False))]
    if isinstance(value, (set, frozenset)):  # set order varies between runs
        return [(f"{name} (set, sorted)", repr(sorted(value)))]
    if isinstance(value, dict):
        return [(f"{name} (dict)", "\n".join(f"{k!r}: {v!r}" for k, v in value.items()))]
    return [(f"{name} (value)", repr(value))]


def body_for(entry: dict) -> tuple[str, dict]:
    """The text the test compares with the code, and the line range of each symbol."""
    path = ROOT / entry["source"]
    text = path.read_text(encoding="utf-8")
    segs = segments(text, entry["symbols"])
    missing = [s for s in entry["symbols"] if s not in segs]
    if missing:
        raise KeyError(f"{entry['source']}: symbols not found: {missing}")
    module = None
    if entry.get("module"):
        if str(ROOT / "src") not in sys.path:
            sys.path.insert(0, str(ROOT / "src"))
        module = importlib.import_module(entry["module"])
    parts: list[tuple[str, str]] = []
    for s in entry["symbols"]:
        seg, _, _, node = segs[s]
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            parts.append((f"{s} (function source, verbatim)", seg))
            continue
        if module is not None:
            parts += render_value(s, getattr(module, s))
            continue
        value_node = node.value
        try:
            parts += render_value(s, ast.literal_eval(value_node))
        except ValueError:
            parts.append((f"{s} (source, verbatim)", seg))
    for f in entry.get("files", []):
        data = (ROOT / f).read_bytes()
        parts.append((f"file {f} (included in the prompt)",
                      f"sha256 {hashlib.sha256(data).hexdigest()}, {len(data):,} bytes; the file itself is the text sent"))
    body = "\n".join(f"===== {title} =====\n{txt}\n" for title, txt in parts)
    lines = {s: (segs[s][1], segs[s][2]) for s in entry["symbols"]}
    return body, lines


def body_hash(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def run_commit_checks(entry: dict) -> list[str]:
    """For each result file: is the symbols' source at the run's commit the same as now?"""
    now = segments((ROOT / entry["source"]).read_text(encoding="utf-8"), entry["symbols"])
    out = []
    for rf in entry.get("results", []):
        p = ROOT / rf
        if not p.exists():
            out.append(f"{rf}: file not on this branch")
            continue
        try:
            g = json.loads(p.read_text(encoding="utf-8")).get("_provenance", {}).get("git", {})
        except (json.JSONDecodeError, AttributeError):
            out.append(f"{rf}: provenance not readable")
            continue
        commit, dirty = g.get("commit"), g.get("dirty")
        if not commit or commit == "uncommitted":
            out.append(f"{rf}: run commit not recorded (tree uncommitted)")
            continue
        tag = f"{rf}: run at {commit}{' (dirty tree)' if dirty else ''}"
        repo = next((r for r in [ROOT, *ALT_REPOS]
                     if git("cat-file", "-e", f"{commit}^{{commit}}", cwd=r) is not None), None)
        if repo is None:
            out.append(f"{tag}: that commit is in none of the clones searched (not checkable)")
            continue
        if repo != ROOT:
            tag += f" (commit found in {repo.name})"
        old = git("show", f"{commit}:{entry['source']}", cwd=repo)
        if old is None:
            out.append(f"{tag}: source file absent at that commit")
            continue
        try:
            then = segments(old, entry["symbols"])
        except SyntaxError:
            out.append(f"{tag}: source not parseable at that commit")
            continue
        same = [s for s in entry["symbols"] if s in then and then[s][0] == now[s][0]]
        differ = [s for s in entry["symbols"] if s in then and then[s][0] != now[s][0]]
        absent = [s for s in entry["symbols"] if s not in then]
        if not differ and not absent:
            out.append(f"{tag}: identical")
        else:
            bits = []
            if differ:
                bits.append("changed since: " + ", ".join(differ))
            if absent:
                bits.append("not yet defined: " + ", ".join(absent))
            if same:
                bits.append("identical: " + ", ".join(same))
            out.append(f"{tag}: " + "; ".join(bits))
    return out


def out_path(entry: dict) -> Path:
    return OUT / f"{entry['id']}.prompt.txt"


def split_file(text: str) -> tuple[str, str]:
    head, _, body = text.partition(SEP + "\n")
    return head, body


def write_all() -> dict:
    manifest = {"generated_by": "scripts/extract_prompts.py", "head": (git("rev-parse", "--short=12", "HEAD") or "").strip(),
                "entries": [], "pending": []}
    for e in REGISTRY:
        if not (ROOT / e["source"]).exists():
            manifest["pending"].append({"id": e["id"], "title": e["title"], "source": e["source"],
                                        "symbols": e["symbols"], "why": e.get("pending", "source file absent")})
            continue
        body, lines = body_for(e)
        h = body_hash(body)
        last = (git("log", "-1", "--format=%h %cs", "--", e["source"]) or "not committed").strip()
        dirty = bool((git("status", "--porcelain", "--", e["source"]) or "").strip())
        checks = run_commit_checks(e)
        head = [
            f"# Prompt {e['id']}: {e['title']}",
            "# Generated by scripts/extract_prompts.py from the code; do not edit by hand.",
            f"# Source: {e['source']}, last changed in commit {last}{' (+ uncommitted edits)' if dirty else ''}",
            "# Symbols (lines at generation): " + "; ".join(f"{s} L{a}-{b}" for s, (a, b) in lines.items()),
            f"# Body SHA-256: {h}",
            "# Used by: " + "; ".join(e["runs"]),
        ]
        if e.get("notes"):
            head.append("# Note: " + e["notes"])
        for c in checks:
            head.append("# Run check: " + c)
        out_path(e).write_bytes(("\n".join(head) + "\n" + SEP + "\n" + body).encode("utf-8"))
        manifest["entries"].append({"id": e["id"], "title": e["title"], "file": out_path(e).name,
                                    "source": e["source"], "source_last_commit": last,
                                    "symbols": {s: f"L{a}-{b}" for s, (a, b) in lines.items()},
                                    "body_sha256": h, "runs": e["runs"], "run_checks": checks})
    (OUT / "MANIFEST.json").write_bytes((json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    write_readme(manifest)
    return manifest


def write_readme(manifest: dict) -> None:
    older = sorted(p.name for p in OUT.iterdir()
                   if p.is_file() and not p.name.endswith(".prompt.txt") and p.name not in ("MANIFEST.json", "README.md"))
    lines = [
        "# Prompts used in paid and model runs",
        "",
        "Generated by `python scripts/extract_prompts.py`; `tests/test_prompts_extracted.py` fails if any "
        "prompt below no longer matches the code (re-run the script after a deliberate change, and say so "
        "in the run's report). Each file's header gives the source file, the last commit that changed it, "
        "the line range of every symbol, the SHA-256 of the body, and for each result file that used the "
        "prompt whether the code at that run's recorded commit was the same.",
        "",
        "| File | What | Source | Body SHA-256 (first 16) |",
        "|---|---|---|---|",
    ]
    for e in manifest["entries"]:
        lines.append(f"| `{e['file']}` | {e['title']} | `{e['source']}` @ {e['source_last_commit'].split()[0]} "
                     f"| `{e['body_sha256'][:16]}` |")
    lines += ["", "## Runs and the prompt files they used", ""]
    for e in manifest["entries"]:
        for r in e["runs"]:
            lines.append(f"- {r}: `{e['file']}`")
    if manifest["pending"]:
        lines += ["", "## Pending (source not on this branch)", ""]
        for p in manifest["pending"]:
            lines.append(f"- `{p['id']}`: {p['title']}; `{p['source']}` ({', '.join(p['symbols'])}); {p['why']}. "
                         "Re-run the script after the merge.")
    lines += [
        "",
        "## Runs with no prompt",
        "",
        "- R3 and B8.5 exchangeability (Qwen2.5-3B, SmolLM3-3B-Base, local): the award text itself is scored, "
        "no instruction (`exchangeability_no_prompt.txt`).",
        "- A1 voice: Sarvam `saaras` speech-to-text and `bulbul` text-to-speech take audio or the sentence to "
        "speak; there is no prompt. The voice-adaptation training sentences are data (lead/voice).",
        "- The fine-tuned encoders (A3, B6) and the outcome model take no prompt; see `docs/model_cards/`.",
        "",
        "## Older hand-written notes",
        "",
        "Written by hand in October and November with run notes the code cannot give (for example which "
        "shot block a run used, or argv that was not recorded). They are kept as they were; where they "
        "and a generated file differ, the generated file is the code as it is now and the run-check lines "
        "say whether the run used the same code.",
        "",
    ]
    lines += [f"- `{n}`" for n in older]
    (OUT / "README.md").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def check() -> list[str]:
    """Problems: prompt files that no longer match the code, or entries with no file."""
    problems = []
    for e in REGISTRY:
        if not (ROOT / e["source"]).exists():
            continue
        p = out_path(e)
        if not p.exists():
            problems.append(f"{e['id']}: {p.name} missing; run scripts/extract_prompts.py")
            continue
        _, stored = split_file(p.read_text(encoding="utf-8"))
        body, _ = body_for(e)
        if stored != body:
            problems.append(f"{e['id']}: the code's prompt differs from {p.name}")
    return problems


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="compare only; write nothing")
    a = ap.parse_args()
    if a.check:
        problems = check()
        print("\n".join(problems) or "all prompts match the code")
        sys.exit(1 if problems else 0)
    m = write_all()
    print(f"wrote {len(m['entries'])} prompt files, {len(m['pending'])} pending, to {OUT}")


if __name__ == "__main__":
    main()
