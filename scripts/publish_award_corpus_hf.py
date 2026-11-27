"""B9: upload the award corpus package to a Hugging Face dataset. Dry run by default.

Nothing is published unless every gate below passes AND --publish is given:

1. the package exists (``python scripts/package_award_corpus.py`` builds
   ``dist/award_corpus/``) and every file's SHA-256 matches
   ``results/b9_package.json``;
2. ``docs/PERMISSIONS.md`` records the professor's permission (the line
   ``PROFESSOR PERMISSION: RECORDED`` is present, written by the owner);
3. the datasheet's takedown contact is filled in (no "to be supplied");
4. ``HF_TOKEN`` is in the environment or the checkout's ``.env``.

The token is read, used and never printed, logged or written anywhere; the
dry run says only whether one was found. The dataset is created private
first and stays private unless --public is given, so the owner can look at
it on the website before anyone else can.

    python scripts/publish_award_corpus_hf.py --repo <hf-user>/<dataset-name>          # dry run
    python scripts/publish_award_corpus_hf.py --repo <hf-user>/<dataset-name> --publish
    python scripts/publish_award_corpus_hf.py --repo <hf-user>/<dataset-name> --record   # read back, write results/b9_upload.json
    python scripts/publish_award_corpus_hf.py --repo <hf-user>/<dataset-name> --squash-history
    python scripts/publish_award_corpus_hf.py --repo <hf-user>/<dataset-name> --go-public

``--squash-history`` folds every earlier commit into the current one and
permanently deletes the LFS files no longer referenced, so earlier private
revisions (before the 28 Nov ID masking) can't be fetched once the dataset is
public. ``--go-public`` refuses unless the history is a single commit and the
gates pass.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "dist" / "award_corpus"
RECORD = ROOT / "results" / "b9_package.json"
PERMISSIONS = ROOT / "docs" / "PERMISSIONS.md"
DATASHEET = ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md"
PERMISSION_LINE = "PROFESSOR PERMISSION: RECORDED"
UPLOAD_RECORD = ROOT / "results" / "b9_upload.json"


def token() -> str | None:
    value = os.environ.get("HF_TOKEN", "").strip()
    if value:
        return value
    data_root = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
    for env in (ROOT / ".env", data_root / ".env"):
        if not env.exists():
            continue
        for line in env.read_text(encoding="utf-8").splitlines():
            name, sep, val = line.partition("=")
            if sep and name.strip() == "HF_TOKEN" and val.strip():
                return val.strip().strip('"').strip("'")
    return None


def checks() -> list[tuple[str, bool, str]]:
    out = []
    record = json.loads(RECORD.read_text(encoding="utf-8")) if RECORD.exists() else {}
    files = record.get("files", {})
    bad = []
    for name, meta in files.items():
        path = PACKAGE / name
        if not path.exists():
            bad.append(f"{name} missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
            bad.append(f"{name} hash differs")
    out.append(("package built and hashes match results/b9_package.json",
                bool(files) and not bad, "; ".join(bad) or f"{len(files)} files"))
    perm = PERMISSIONS.read_text(encoding="utf-8") if PERMISSIONS.exists() else ""
    out.append(("professor's permission recorded in docs/PERMISSIONS.md",
                PERMISSION_LINE in perm, f"needs the line '{PERMISSION_LINE}'"))
    sheet = DATASHEET.read_text(encoding="utf-8") if DATASHEET.exists() else ""
    out.append(("takedown contact filled in the datasheet",
                "to be supplied" not in sheet.lower(), "datasheet still says 'to be supplied'"))
    out.append(("HF_TOKEN available", token() is not None, "add HF_TOKEN to .env"))
    return out


def logged_out_check(repo: str, files: list[str]) -> dict[str, int]:
    """HTTP status of the page, the API entry and each file, with no token (2 s between requests)."""
    import time
    import urllib.error
    import urllib.request
    base = f"https://huggingface.co/datasets/{repo}"
    urls = [base, f"https://huggingface.co/api/datasets/{repo}"] + [f"{base}/resolve/main/{f}" for f in files]
    out = {}
    for u in urls:
        req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "bima-b9-check/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                out[u] = r.status
        except urllib.error.HTTPError as e:
            out[u] = e.code
        time.sleep(2)
    return out


def record(repo: str) -> int:
    """Read the dataset back from the Hub and write what is there (no token in the file)."""
    sys.path.insert(0, str(ROOT / "src"))
    from huggingface_hub import HfApi

    from bima.runprov import write_json
    info = HfApi(token=token()).dataset_info(repo, files_metadata=True)
    local = json.loads(RECORD.read_text(encoding="utf-8")).get("files", {})
    files = {}
    for s in info.siblings:
        sha = s.lfs.sha256 if s.lfs else None
        if sha is None and (PACKAGE / s.rfilename).exists():
            sha = hashlib.sha256((PACKAGE / s.rfilename).read_bytes()).hexdigest()
        files[s.rfilename] = {"bytes": s.size, "sha256": sha,
                              "matches_b9_package": (local.get(s.rfilename, {}).get("sha256") == sha
                                                     if s.rfilename in local else None)}
    out = {"repo": repo, "url": f"https://huggingface.co/datasets/{repo}", "private": info.private,
           "revision": info.sha, "files": files}
    if not info.private:
        out["logged_out_check"] = logged_out_check(repo, sorted(files))
    write_json(UPLOAD_RECORD, out, script=__file__)
    print(json.dumps({k: v for k, v in out.items() if k != "files"}))
    return 0


def squash_history(repo: str) -> int:
    """One commit left; LFS objects not in it deleted for good."""
    from huggingface_hub import HfApi
    api = HfApi(token=token())
    api.super_squash_history(repo_id=repo, repo_type="dataset",
                             commit_message="Award corpus release (history squashed: ID masking, 28 Nov 2026)")
    head = {s.lfs.sha256 for s in api.dataset_info(repo, files_metadata=True).siblings if s.lfs}
    stale = [f for f in api.list_lfs_files(repo_id=repo, repo_type="dataset") if f.file_oid not in head]
    if stale:
        api.permanently_delete_lfs_files(repo_id=repo, lfs_files=stale, repo_type="dataset")
    commits = api.list_repo_commits(repo_id=repo, repo_type="dataset")
    print(f"commits now: {len(commits)}; stale LFS files deleted: {len(stale)}")
    return 0


def go_public(repo: str) -> int:
    from huggingface_hub import HfApi
    api = HfApi(token=token())
    if not all(ok for _, ok, _ in checks()):
        print("refused: a gate is not met")
        return 2
    commits = api.list_repo_commits(repo_id=repo, repo_type="dataset")
    if len(commits) != 1:
        print(f"refused: {len(commits)} commits; run --squash-history first")
        return 2
    api.update_repo_settings(repo_id=repo, repo_type="dataset", private=False)
    print(f"public: {not api.dataset_info(repo).private}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="<hf-user>/<dataset-name>")
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--public", action="store_true", help="make the dataset public (default private)")
    ap.add_argument("--record", action="store_true", help="read the uploaded dataset back into results/")
    ap.add_argument("--squash-history", action="store_true", help="one commit; delete unreferenced LFS files")
    ap.add_argument("--go-public", action="store_true", help="make an existing, squashed dataset public")
    args = ap.parse_args()
    if args.record:
        return record(args.repo)
    if args.squash_history:
        return squash_history(args.repo)
    if args.go_public:
        return go_public(args.repo)
    results = checks()
    for name, ok, why in results:
        print(f"  [{'ok' if ok else '  '}] {name}" + ("" if ok else f"  ({why})"))
    files = sorted(p for p in PACKAGE.glob("*") if p.is_file()) if PACKAGE.exists() else []
    print(f"would upload {len(files)} files to datasets/{args.repo} "
          f"({'public' if args.public else 'private'}):")
    for p in files:
        print(f"    {p.name}  {p.stat().st_size:,} bytes")
    if not args.publish:
        print("dry run: nothing uploaded")
        return 0
    if not all(ok for _, ok, _ in results):
        print("refused: a gate above is not met")
        return 2
    from huggingface_hub import HfApi
    api = HfApi(token=token())
    api.create_repo(args.repo, repo_type="dataset", private=not args.public, exist_ok=True)
    api.upload_folder(folder_path=str(PACKAGE), repo_id=args.repo, repo_type="dataset",
                      commit_message="Award corpus release (see DATASHEET.md)")
    print(f"uploaded to https://huggingface.co/datasets/{args.repo} "
          f"({'public' if args.public else 'private'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
