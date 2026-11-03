"""Inventory every data file on this machine, including the ones git excludes.

The repository deliberately carries only 22 MB of its 12 GB of data: the
provenance manifests, the regulator reference tables and the derived policy
specs. The rest is excluded for two reasons that are not going to change —
single files run to 725 MB against GitHub's 100 MB ceiling, and the award
corpus contains named individuals' insurance disputes.

An exclusion with no record is indistinguishable from data that never existed.
So this writes a manifest of everything: what is here, how big, its SHA-256,
whether it is in the repository, and if not, why not and how to get it back.
A collaborator with the repository can then tell whether their rebuild matches
this machine's, file by file, without the bytes being published.

    python scripts/data_inventory.py              # hash everything
    python scripts/data_inventory.py --no-hash    # sizes and counts only

Writes `docs/DATA_INVENTORY.md` and `results/data_inventory.json`.
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402

OUT_JSON = ROOT / "results" / "data_inventory.json"
OUT_MD = ROOT / "docs" / "DATA_INVENTORY.md"

#: GitHub refuses a file over this and warns well below it.
GITHUB_FILE_LIMIT = 100 * 1024 * 1024

#: Why each excluded tree is excluded, and how to rebuild it. Written here
#: rather than inferred, because "why" is the part a reader cannot recover.
EXCLUSIONS = {
    "data/raw/cio_awards": (
        "personal data and size",
        "6,438 Insurance Ombudsman award PDFs published monthwise by the "
        "Council for Insurance Ombudsmen. They name complainants, give policy "
        "numbers and describe medical history. Individual files reach 725 MB. "
        "Re-downloadable from cioins.co.in; see data/manifests/ for the "
        "source listing."),
    "data/raw/wordings": (
        "insurer-published document, size and copyright",
        "Health policy wordings downloaded from insurer websites. Public "
        "documents, but they are the insurers' copyright and they are large. "
        "Every one is reconstructible: data/manifests/insurer_docs_*.csv is "
        "committed and carries the source URL, filename and the page it was "
        "found on for each file."),
    "data/raw/health_wordings": (
        "insurer-published document, size and copyright",
        "The health wordings the parser and the V1 scores run against. Same "
        "position as data/raw/wordings: public, insurer copyright, listed in "
        "the committed manifests with source URLs."),
    "data/raw/life_wordings": (
        "insurer-published document, size and copyright",
        "Life policy wordings, 2,526 files and 1.7 GB. Listed in "
        "data/manifests/life_policy_docs.csv, which is committed."),
    "data/raw/schedules": (
        "insurer-published document, size and copyright",
        "Policy schedules and prospectuses. Listed in the committed "
        "manifests."),
    "data/raw/cis": (
        "insurer-published document, size and copyright",
        "Customer Information Sheets, the IRDAI-mandated one-page summaries. "
        "Listed in the committed manifests."),
    "data/raw/disclosures": (
        "insurer-published document, size",
        "Public disclosures filed by insurers. Listed in the committed "
        "manifests."),
    "data/raw/cio_books": (
        "publisher's document, size",
        "Council for Insurance Ombudsmen annual reports. Public, and "
        "re-downloadable from cioins.co.in."),
    "data/raw/ejagriti": (
        "personal data",
        "Consumer court orders from the e-Jagriti portal. They name the "
        "parties to each dispute, so they are in the same position as the "
        "Ombudsman awards: usable as research input, not ours to republish."),
    "data/raw/_superseded": (
        "superseded, kept for provenance",
        "Earlier downloads replaced by later ones. Kept on the machine so a "
        "result computed before a re-download can still be traced, but of no "
        "value to anyone else."),
    "data/raw/reference": (
        "source copies of committed tables",
        "The original downloads behind data/reference/*.csv. The derived "
        "tables are committed; these are the untouched sources."),
    "data/raw/transfer": (
        "staging area",
        "Files staged for transfer between machines, including third-party "
        "model weights. Nothing original to this project."),
    "data/manifests": (
        "intermediate sweep logs",
        "The .jsonl crawl logs and _backup_* copies behind the manifests. "
        "The authoritative manifests, the .csv files, are committed; these "
        "are the raw crawler output they were built from."),
    "results/spend.jsonl": (
        "API usage log",
        "The running record of API spend. Excluded by .gitignore because it "
        "is append-only machine state, not a result."),
    "data/raw/transfer/models": (
        "third-party weights, re-downloadable",
        "A HuggingFace snapshot of answerdotai/ModernBERT-large (1.58 GB "
        "safetensors). Not this project's work and not modified; "
        "scripts/fetch_models.py retrieves it."),
    "data/processed": (
        "derived from personal data",
        "awards.jsonl and awards_recent.jsonl carry a `full_text` field that "
        "is the award verbatim, so every name in the PDFs is in them. The "
        "duckdb files are the same content indexed. Rebuilt from data/raw by "
        "the parsing scripts."),
    "data/processed/contractnli": (
        "third-party dataset, own licence",
        "ContractNLI (Koreeda and Manning, 2021). Redistribution is the "
        "licence holder's call, not this project's. Download from the "
        "authors' release."),
    "data/interim": (
        "intermediate, reproducible",
        "Scratch output of the parsing pipeline. Rebuilt by rerunning it."),
    "data/gold": (
        "contains annotated personal data",
        "Hand-annotated subsets of the award corpus, so they inherit its "
        "personal data. The annotation schema is in the repository; the "
        "annotations are not."),
    "data/bills": (
        "patient data",
        "Hospital bills. Never committed, per the first rule in .gitignore."),
    "models": (
        "build artefact, re-creatable",
        "Demo models built by scripts/build_demo_models.py, shipped as "
        "release assets with hashes in models/MANIFEST.json."),
    "web/node_modules": (
        "dependency tree",
        "Restored by `npm ci` from the committed lockfile."),
}

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".ruff_cache",
             "node_modules", ".vite"}


def sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(chunk):
            h.update(block)
    return h.hexdigest()


def tracked_files() -> set[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT,
                         capture_output=True, text=True).stdout
    return set(out.split())


def why_excluded(rel: str) -> tuple[str, str]:
    """The most specific recorded reason for this path."""
    best = ("", "")
    for prefix, reason in EXCLUSIONS.items():
        if ((rel == prefix or rel.startswith(prefix + "/"))
                and len(prefix) > len(best[0])):
            best = (prefix, reason)
    return (best[1] if best[0] else
            ("not recorded",
             "This path is excluded by .gitignore but has no entry in "
             "EXCLUSIONS. Add one: an unexplained exclusion is the thing this "
             "script exists to prevent."))


def walk(roots: list[str]) -> list[Path]:
    found: list[Path] = []
    for r in roots:
        base = ROOT / r
        if not base.exists():
            continue
        if base.is_file():
            found.append(base)
            continue
        for p in base.rglob("*"):
            if p.is_file() and not any(part in SKIP_DIRS for part in p.parts):
                found.append(p)
    return found


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-hash", action="store_true")
    ap.add_argument("--roots", default="data,models,results,web/fixtures")
    args = ap.parse_args()

    tracked = tracked_files()
    roots = [r.strip() for r in args.roots.split(",") if r.strip()]
    files = walk(roots)
    print(f"{len(files):,} files under {', '.join(roots)}")

    rows = []
    for i, p in enumerate(sorted(files), 1):
        rel = p.relative_to(ROOT).as_posix()
        size = p.stat().st_size
        in_repo = rel in tracked
        row = {"path": rel, "bytes": size, "in_repo": in_repo}
        if not in_repo:
            reason, detail = why_excluded(rel)
            row["excluded_because"] = reason
            row["detail"] = detail
            row["over_github_limit"] = size > GITHUB_FILE_LIMIT
        if not args.no_hash:
            row["sha256"] = sha256(p)
        rows.append(row)
        if i % 500 == 0:
            print(f"  {i:,}/{len(files):,}")

    total = sum(r["bytes"] for r in rows)
    in_repo = [r for r in rows if r["in_repo"]]
    excluded = [r for r in rows if not r["in_repo"]]
    oversize = [r for r in excluded if r.get("over_github_limit")]

    by_dir: dict[str, dict] = {}
    for r in rows:
        key = str(Path(r["path"]).parent)
        d = by_dir.setdefault(key, {"files": 0, "bytes": 0, "in_repo": 0})
        d["files"] += 1
        d["bytes"] += r["bytes"]
        d["in_repo"] += 1 if r["in_repo"] else 0

    reasons = Counter(r.get("excluded_because", "") for r in excluded)
    unexplained = [r["path"] for r in excluded
                   if r.get("excluded_because") == "not recorded"]

    print(f"\n  total      {total / 1e9:8.2f} GB  {len(rows):,} files")
    print(f"  in repo    {sum(r['bytes'] for r in in_repo) / 1e6:8.1f} MB  "
          f"{len(in_repo):,} files")
    print(f"  excluded   {sum(r['bytes'] for r in excluded) / 1e9:8.2f} GB  "
          f"{len(excluded):,} files")
    print(f"  over GitHub's 100 MB file limit: {len(oversize)}")
    for reason, count in reasons.most_common():
        print(f"    {count:>6} files  {reason}")
    if unexplained:
        print(f"\n  {len(unexplained)} excluded files have no recorded "
              f"reason, first few:")
        for u in unexplained[:5]:
            print(f"    {u}")

    write_json(OUT_JSON, {
        "totals": {
            "files": len(rows), "bytes": total,
            "in_repo_files": len(in_repo),
            "in_repo_bytes": sum(r["bytes"] for r in in_repo),
            "excluded_files": len(excluded),
            "excluded_bytes": sum(r["bytes"] for r in excluded),
            "over_github_file_limit": len(oversize),
        },
        "hashed": not args.no_hash,
        "by_directory": by_dir,
        "exclusion_reasons": dict(reasons),
        "unexplained_exclusions": unexplained,
        "files": rows,
    }, script=__file__, seed=None, inputs=[])

    _write_markdown(rows, by_dir, reasons, oversize, total, in_repo, excluded)
    print(f"\n-> {OUT_JSON.relative_to(ROOT)}")
    print(f"-> {OUT_MD.relative_to(ROOT)}")


def _write_markdown(rows, by_dir, reasons, oversize, total, in_repo,
                    excluded) -> None:
    lines = [
        "# What data is on the build machine, and what is in the repository",
        "",
        "Generated by `scripts/data_inventory.py`. Do not edit by hand.",
        "",
        f"- **{total / 1e9:.2f} GB** across **{len(rows):,}** files on the "
        f"machine.",
        f"- **{sum(r['bytes'] for r in in_repo) / 1e6:.1f} MB** in "
        f"**{len(in_repo):,}** files is in git.",
        f"- **{sum(r['bytes'] for r in excluded) / 1e9:.2f} GB** in "
        f"**{len(excluded):,}** files is not, and **{len(oversize)}** of those "
        f"individually exceed GitHub's 100 MB per-file limit.",
        "",
        "The full per-file manifest, with SHA-256 for every file, is "
        "`results/data_inventory.json`. That is what makes this honest: a "
        "collaborator can verify their rebuild matches this machine byte for "
        "byte without the bytes being published.",
        "",
        "## Why the big trees are not in git",
        "",
        "| files | reason |",
        "|---|---|",
    ]
    for reason, count in reasons.most_common():
        lines.append(f"| {count:,} | {reason} |")
    lines += [
        "",
        "Two of these are not matters of convenience. The award corpus names "
        "real complainants, gives their policy numbers and describes their "
        "medical history; `docs/PERMISSIONS.md` records the permission to use "
        "it as reported rather than evidenced, and separates permission to "
        "*use* from permission to *redistribute*. And ContractNLI is somebody "
        "else's dataset under somebody else's licence.",
        "",
        "## Directories",
        "",
        "| directory | files | size | in git |",
        "|---|---|---|---|",
    ]
    for key in sorted(by_dir, key=lambda k: -by_dir[k]["bytes"])[:28]:
        d = by_dir[key]
        size = (f"{d['bytes'] / 1e9:.2f} GB" if d["bytes"] > 1e9
                else f"{d['bytes'] / 1e6:.1f} MB")
        lines.append(f"| `{key}` | {d['files']:,} | {size} | "
                     f"{d['in_repo']:,} |")
    lines += [
        "",
        "## Files over GitHub's per-file limit",
        "",
        "These cannot go into a normal git repository at all, whatever is "
        "decided about publishing them.",
        "",
        "| file | size |",
        "|---|---|",
    ]
    for r in sorted(oversize, key=lambda x: -x["bytes"])[:15]:
        lines.append(f"| `{r['path']}` | {r['bytes'] / 1e6:.0f} MB |")
    lines += [
        "",
        "## Rebuilding",
        "",
        "| tree | how |",
        "|---|---|",
    ]
    for prefix, (_reason, detail) in sorted(EXCLUSIONS.items()):
        lines.append(f"| `{prefix}` | {detail} |")
    lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
