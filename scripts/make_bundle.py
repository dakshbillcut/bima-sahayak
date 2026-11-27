"""Build the handoff zips.

`bima-laptop.zip`     what the owner unzips and runs. Engine, gate, API, the
                      BUILT frontend, setup guide, demo script, doctor. Needs
                      Python and one package; no Node, no network, no keys.
`bima-handoff.zip`    the above plus every report, result, test and script, for
                      anyone picking the project up.

Neither carries `runs/**/checkpoints` (~11 GB of model weights) or `data/raw`
(~11 GB of source PDFs). The full working tree is 22 GB.

    python scripts/make_bundle.py
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"

SKIP_DIRS = {"__pycache__", ".git", ".ipynb_checkpoints", ".pytest_cache",
             ".ruff_cache", "checkpoints", "_browser_profile", "node_modules",
             ".vite"}
SKIP_SUFFIX = {".pyc", ".pyo", ".safetensors", ".bin", ".pt", ".ckpt"}
SKIP_NAMES = {".env"}

LOOSE = ["requirements-demo.txt", "requirements-demo-models.txt",
         "pyproject.toml", "README.md", "DEMO_SCRIPT.md", ".env.example",
         "run_prototype.ps1"]


def add_tree(zf: zipfile.ZipFile, rel: str, *, max_mb: float | None = None) -> int:
    base = ROOT / rel
    if not base.exists():
        return 0
    n = 0
    for p in sorted(base.rglob("*")):
        if not p.is_file() or any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.suffix.lower() in SKIP_SUFFIX or p.name in SKIP_NAMES:
            continue
        if max_mb and p.stat().st_size > max_mb * 1024 * 1024:
            continue
        zf.write(p, p.relative_to(ROOT).as_posix())
        n += 1
    return n


def add_files(zf: zipfile.ZipFile, names: list[str]) -> int:
    n = 0
    for name in names:
        p = ROOT / name
        if p.exists() and p.name not in SKIP_NAMES:
            zf.write(p, name)
            n += 1
    return n


LAPTOP_README = """Bima Sahayak - run it on your laptop
====================================

1. Install Python 3.11 or newer from python.org.
   ON WINDOWS: tick "Add python.exe to PATH" on the first installer screen.
   This is the one step people miss, and everything else fails without it.

2. Open a terminal in this folder.
   Windows: Windows key -> type "powershell" -> Enter, then:
       cd "<drag this folder onto the window>"
   Mac: Cmd+Space -> "terminal" -> Enter, then the same.

3. Install the one package the engine needs:
       pip install -r requirements-demo.txt

4. Check the machine is ready:
       python scripts/doctor.py
   It explains anything that is wrong, in plain words.

5. Run it:
       python prototype/app.py
   Your browser opens at http://127.0.0.1:8000
   Stop it with Ctrl+C.

No internet is needed after step 3. No API key is needed at all. No GPU.

Optional, once, with internet: the trained models (442 MB) for the appeal
screen's estimates and precedents. They need a GitHub token with read access
to the private repository (GITHUB_TOKEN, or "gh auth login" once):
       python scripts/fetch_models.py
Everything else, and every rupee figure, works without them.

docs/LAPTOP_SETUP.md  the long version, with troubleshooting
DEMO_SCRIPT.md        the demo, step by step, with the figures that should appear
web/UI_BRIEF.md       for whoever redesigns the interface
"""


#: Trees the laptop zip carries. Besides the code and the built frontend,
#: every committed file a screen reads at run time (``scripts/doctor.py``
#: ``RUNTIME_DATA``; ``tests/test_doctor.py`` checks this list covers it):
#: parsed policy wordings, rate lists, scores, the scorecard, the A3 award
#: evidence (labels and counts, no award text), the A5 precedent readings,
#: the ULIP product list. About 40 MB before compression.
LAPTOP_TREES = [
    "src", "prototype", "configs",
    "web/dist",                      # the BUILT frontend
    "web/fixtures",
    "data/policy_specs/wordings", "data/reference", "data/premiums",
    "data/assistant", "data/term_flags", "data/precedents", "data/ulip",
    "data/census",
]
LAPTOP_FILES = [
    "web/UI_BRIEF.md", "web/API_CONTRACT.md", "docs/LAPTOP_SETUP.md",
    "scripts/doctor.py", "scripts/make_fixtures.py",
    # The model download: the script and the committed manifest it verifies
    # against (the models themselves are a separate 442 MB download).
    "scripts/fetch_models.py", "data/manifests/models_manifest.json",
    "data/policy_specs/portability_terms.json", "data/manual/irdai/SOURCES.txt",
    "results/v1_scores.json", "results/v1_step1_parse.json",
    "results/spec_product_lines.json", "results/w1_scorecard.json",
    "results/w5_misselling_flags.json", "results/v1_detector_precision.json",
]


def build_laptop() -> Path:
    path = OUT / "bima-laptop.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        n = sum(add_tree(zf, tree) for tree in LAPTOP_TREES)
        n += add_files(zf, LAPTOP_FILES)
        n += add_files(zf, LOOSE)
        zf.writestr("START-HERE.txt", LAPTOP_README)
    return path


def build_handoff() -> Path:
    path = OUT / "bima-handoff.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        n = 0
        for tree in ("src", "prototype", "scripts", "tests", "reports",
                     "results", "docs", "configs", "web"):
            n += add_tree(zf, tree, max_mb=20)
        n += add_tree(zf, "data/reference")
        n += add_tree(zf, "data/manifests", max_mb=8)
        for d in ("a3_entailment", "a3_life_entailment", "policy_specs_bound"):
            n += add_tree(zf, f"data/processed/{d}")
        for p in (ROOT / "runs").rglob("*.json"):
            if "checkpoints" not in p.parts:
                zf.write(p, p.relative_to(ROOT).as_posix())
                n += 1
        n += add_files(zf, [*LOOSE, "requirements.txt", "TASKS.md",
                            "PROGRESS.md", "FEATURES.md", "activate.ps1",
                            "Makefile", "data_and_execution_plan.md"])
        zf.writestr("START-HERE.txt", LAPTOP_README + """
This is the FULL handoff. For just running the demo, use bima-laptop.zip.

    python -m pytest                      the suite
    python scripts/verify_silent_bugs.py  every bug revert must still be caught

reports/00..08   the written record, one file per phase
results/         machine-readable tables, each with a provenance stamp

NOT INCLUDED, by size:
  runs/**/checkpoints   ~11 GB of model weights (retrainable)
  data/raw              ~11 GB of source PDFs (re-downloadable)
""")
    return path


def main() -> None:
    OUT.mkdir(exist_ok=True)

    built = ROOT / "web" / "dist" / "index.html"
    if not built.exists():
        print("  web/dist is missing: the laptop zip would ship the fallback UI.")
        print("  Build it first:  cd web && npm run build")
        print("  Continuing anyway.\n")

    for build in (build_laptop, build_handoff):
        p = build()
        with zipfile.ZipFile(p) as zf:
            count = len(zf.namelist())
        print(f"  {p.name:<22} {count:>5} files  {p.stat().st_size / 1e6:>7.2f} MB")

    # A zip nobody has opened is a zip that does not work. Prove the laptop one
    # at least contains an entry point and the built frontend.
    with zipfile.ZipFile(OUT / "bima-laptop.zip") as zf:
        names = set(zf.namelist())
    required = {"prototype/app.py", "scripts/doctor.py", "START-HERE.txt",
                "requirements-demo.txt", "DEMO_SCRIPT.md"}
    missing = required - names
    if missing:
        print(f"\n  INCOMPLETE: bima-laptop.zip is missing {sorted(missing)}")
        sys.exit(1)
    if not any(n.startswith("web/dist/") for n in names):
        print("\n  WARNING: bima-laptop.zip has no web/dist; the demo will "
              "serve the single-file fallback UI.")
    print("\n  Verify a clean unpack with:  python scripts/verify_bundle.py")


if __name__ == "__main__":
    main()
