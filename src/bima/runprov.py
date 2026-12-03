"""Stamp every result file with what produced it.

A number in a results file is only reproducible if you can find your way back
to the code that made it. This records, on every artefact written from here on:
the script, the git commit (or an honest statement that the tree is
uncommitted), the seed, the UTC date, the Python and key package versions, and
a digest of the input files the run consumed.

**The git field never lies by omission.** This project has no commits yet, so
``commit`` comes back as ``"uncommitted"`` together with a digest over the
tracked source tree. That digest is weaker than a commit hash — it cannot be
checked out — but it does distinguish two runs made from different code, which
is the failure a missing provenance field actually causes.

    from bima.runprov import stamp, write_json
    write_json(path, payload, script=__file__, seed=11, inputs=[corpus_path])
"""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

#: Packages whose version can change a number. Recorded so a result that moves
#: after an upgrade can be attributed rather than argued about.
TRACKED = ("numpy", "scipy", "scikit-learn", "torch", "transformers",
           "pydantic", "duckdb", "lightgbm")


def _git() -> dict:
    def run(*args: str) -> str | None:
        try:
            out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                                 text=True, timeout=20)
            return out.stdout.strip() if out.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None

    commit = run("rev-parse", "HEAD")
    if commit:
        dirty = bool(run("status", "--porcelain"))
        return {"commit": commit[:12], "dirty": dirty,
                "branch": run("rev-parse", "--abbrev-ref", "HEAD")}

    # No commits. Say so, and digest the source tree instead, so two runs from
    # different code are at least distinguishable.
    h = hashlib.sha256()
    for p in sorted(ROOT.glob("src/**/*.py")) + sorted(ROOT.glob("scripts/*.py")):
        h.update(p.relative_to(ROOT).as_posix().encode())
        h.update(p.read_bytes())
    return {"commit": "uncommitted", "dirty": True,
            "source_digest": h.hexdigest()[:16],
            "note": "repository has no commits; source_digest covers "
                    "src/**/*.py and scripts/*.py"}


def _versions() -> dict:
    out = {"python": platform.python_version(), "platform": platform.platform()}
    for name in TRACKED:
        try:
            from importlib.metadata import version
            out[name] = version(name)
        except Exception:  # noqa: BLE001 - a missing package is not an error here
            pass
    return out


def digest_inputs(paths) -> dict:
    """sha256 (first 16 hex) and byte size of each input file the run read.

    A results file that cannot say which corpus it was computed over is not
    reproducible, and the corpus does change: awards.jsonl was rewritten when
    the outcome ruleset gained eight patterns.
    """
    out = {}
    for p in paths or []:
        p = Path(p)
        if not p.exists():
            out[str(p)] = {"exists": False}
            continue
        if p.is_dir():
            h = hashlib.sha256()
            n = size = 0
            for f in sorted(p.rglob("*")):
                if f.is_file():
                    h.update(f.name.encode())
                    h.update(str(f.stat().st_size).encode())
                    n += 1
                    size += f.stat().st_size
            out[str(p.relative_to(ROOT) if p.is_relative_to(ROOT) else p)] = {
                "exists": True, "files": n, "bytes": size,
                "listing_digest": h.hexdigest()[:16]}
            continue
        h = hashlib.sha256()
        with p.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        out[str(p.relative_to(ROOT) if p.is_relative_to(ROOT) else p)] = {
            "exists": True, "bytes": p.stat().st_size,
            "sha256": h.hexdigest()[:16]}
    return out


def stamp(*, script: str, seed: int | None = None, inputs=None,
          **extra) -> dict:
    """The provenance block to embed in a results file."""
    s = Path(script)
    return {
        "script": str(s.relative_to(ROOT) if s.is_absolute()
                      and s.is_relative_to(ROOT) else s.name),
        "argv": sys.argv[1:],
        "git": _git(),
        "seed": seed,
        "utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "versions": _versions(),
        "inputs": digest_inputs(inputs),
        **extra,
    }


def write_json(path, payload: dict, *, script: str, seed: int | None = None,
               inputs=None, **extra) -> Path:
    """Write a results file with its provenance block attached.

    The provenance goes in under ``_provenance`` rather than beside the file,
    because a sidecar gets separated from its data the first time somebody
    copies one of them.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = dict(payload)
    body["_provenance"] = stamp(script=script, seed=seed, inputs=inputs, **extra)
    path.write_text(json.dumps(body, indent=2, default=str), encoding="utf-8", newline="\n")
    return path


def merge_json(path, payload: dict, *, script: str, seed: int | None = None,
               inputs=None, **extra) -> Path:
    """Update a results file in place, keeping blocks this run did not produce.

    A script that writes several independent blocks to one path must not
    destroy the blocks it did not run. `run_contamination.py --recency`
    replaced the whole file and took the guided-completion probe with it; the
    only surviving copy of that run was a table in a markdown report.

    Top-level keys present in ``payload`` are replaced, keys absent from it are
    kept, and the superseded provenance stamp is appended to
    ``_provenance_history`` so it stays visible which run wrote which block.
    """
    path = Path(path)
    existing: dict = {}
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}
    if not isinstance(existing, dict):
        existing = {}
    history = existing.pop("_provenance_history", [])
    prior = existing.pop("_provenance", None)
    if prior is not None:
        history.append({"wrote": sorted(existing), **prior})
    body = {**existing, **payload}
    body["_provenance_history"] = history[-10:]
    return write_json(path, body, script=script, seed=seed, inputs=inputs,
                      **extra)
