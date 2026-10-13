"""Pre-commit guard: lint and a secret scan over what is actually staged.

Run by `.githooks/pre-commit`, which is active because `core.hooksPath` points
at `.githooks` (set once in T0, and version-controlled so both tracks and any
fresh clone get it).

It checks only **staged** content, read with `git show :<path>`, not the working
tree. That matters: a key removed from the file after `git add` would still be
committed, and scanning the working tree would miss it.

    python scripts/pre_commit_check.py          # exits non-zero to block

To bypass in an emergency: `git commit --no-verify`, then say so in PROGRESS.md.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: Provider key shapes. Each is anchored on a vendor prefix so that ordinary
#: prose about keys does not trip it; `.env.example` holds empty values and so
#: matches nothing here.
SECRET_PATTERNS = [
    ("OpenRouter", re.compile(r"sk-or-v1-[A-Za-z0-9_-]{16,}")),
    ("Anthropic", re.compile(r"sk-ant-[A-Za-z0-9_-]{16,}")),
    ("OpenAI", re.compile(r"sk-proj-[A-Za-z0-9_-]{16,}")),
    ("OpenAI (legacy)", re.compile(r"sk-[A-Za-z0-9]{32,}")),
    ("Google", re.compile(r"AIza[A-Za-z0-9_-]{30,}")),
    ("Hugging Face", re.compile(r"\bhf_[A-Za-z0-9]{30,}")),
    ("Sarvam", re.compile(r"\bsk_[a-z0-9]{8}_[A-Za-z0-9]{20,}")),
    ("AWS", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

#: Files that may legitimately contain a key-shaped string: this file, and the
#: docs that teach people what a key looks like.
ALLOW = {"scripts/pre_commit_check.py"}

BINARY = {".zip", ".png", ".jpg", ".jpeg", ".gif", ".pdf", ".duckdb",
          ".safetensors", ".bin", ".pt", ".ckpt", ".ico", ".woff", ".woff2"}

MAX_MB = 50


def staged_files() -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        capture_output=True, text=True, cwd=ROOT, check=True)
    return [line for line in out.stdout.splitlines() if line.strip()]


def staged_bytes(path: str) -> bytes:
    out = subprocess.run(["git", "show", f":{path}"],
                         capture_output=True, cwd=ROOT)
    return out.stdout if out.returncode == 0 else b""


def main() -> int:
    files = staged_files()
    if not files:
        return 0

    problems: list[str] = []

    # ---- secrets, and size, over the staged blobs ------------------------
    for path in files:
        if path in ALLOW:
            continue
        blob = staged_bytes(path)
        mb = len(blob) / 1_048_576
        if mb > MAX_MB:
            problems.append(f"{path}: {mb:.1f} MB staged, over the {MAX_MB} MB limit")
        if Path(path).suffix.lower() in BINARY:
            continue
        try:
            text = blob.decode("utf-8", errors="ignore")
        except Exception:
            continue
        for name, pattern in SECRET_PATTERNS:
            m = pattern.search(text)
            if m:
                line = text[:m.start()].count("\n") + 1
                problems.append(
                    f"{path}:{line}: looks like a {name} key "
                    f"({m.group(0)[:12]}...)")

    if problems:
        print("BLOCKED - do not commit this:\n", file=sys.stderr)
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        print("\nRemove the secret, rotate the key if it was ever real, and "
              "re-stage.\nSecrets belong in .env, which is gitignored.",
              file=sys.stderr)
        return 1

    # ---- ruff, on staged python only -------------------------------------
    py = [f for f in files if f.endswith(".py") and (ROOT / f).exists()]
    if py:
        r = subprocess.run([sys.executable, "-m", "ruff", "check", *py],
                           cwd=ROOT)
        if r.returncode != 0:
            print("\nruff failed on staged files. Fix, or run "
                  "`python -m ruff check --fix <files>`.", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
