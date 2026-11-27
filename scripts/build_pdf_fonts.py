"""Build the two small fonts the appeal-letter PDF embeds (A5).

The letter PDF needs the rupee sign and Devanagari, which no built-in PDF font
has, so it embeds Noto Sans (Latin, punctuation, the rupee sign) and Noto Sans
Devanagari. Both are SIL Open Font License 1.1 (`src/bima/appeal/fonts/OFL.txt`).

This script is run once, by hand, and its output is committed. The laptop
never runs it: it needs ``fontTools``, which the demo does not install.

    pip install --target <dir> fonttools==4.69.1
    PYTHONPATH=<dir> python scripts/build_pdf_fonts.py --src <folder with the originals>

The originals are the unhinted static Regular TTFs from the Noto project's
font repository, pinned to one commit (``SOURCES`` below, with their sha256).
The script refuses an original whose hash differs, so the committed subsets
can only come from those files. Subsetting keeps every OpenType layout feature
of the Devanagari font (conjuncts, reordering and mark placement need them)
and drops hinting, which a PDF at letter size does not use.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "bima" / "appeal" / "fonts"

COMMIT = "92d2ea744479d3379927f1fb5f8b0945dd0349b7"
BASE = f"https://raw.githubusercontent.com/notofonts/notofonts.github.io/{COMMIT}"

SOURCES = {
    "NotoSans-Regular.ttf": {
        "url": f"{BASE}/fonts/NotoSans/unhinted/ttf/NotoSans-Regular.ttf",
        "sha256": "f3961a9cde016d41a4879aecda1474d3a36d6bf54fa0e4643de029cc2248b0e8",
        "out": "NotoSans-Regular-subset.ttf",
        # Basic Latin, Latin-1, Latin Extended-A, general punctuation, the
        # rupee sign, trade mark, minus, replacement character.
        "unicodes": "U+0020-007E,U+00A0-017F,U+2010-2027,U+2030-203A,U+20B9,"
                    "U+2122,U+2212,U+FFFD",
        "features": "kern,mark,mkmk",
    },
    "NotoSansDevanagari-Regular.ttf": {
        "url": f"{BASE}/fonts/NotoSansDevanagari/unhinted/ttf/NotoSansDevanagari-Regular.ttf",
        "sha256": "9c7d935139ea6a1e6ad9dbac4f6d27ece1e04bca8123c8888d00a0f9df4724cd",
        "out": "NotoSansDevanagari-Regular-subset.ttf",
        # Devanagari, Devanagari Extended, Vedic Extensions, the joiners,
        # the dotted circle HarfBuzz uses for a stray mark, space, rupee.
        "unicodes": "U+0020,U+00A0,U+0900-097F,U+A8E0-A8FF,U+1CD0-1CFF,"
                    "U+200B-200D,U+25CC,U+20B9",
        "features": "*",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", type=Path, required=True,
                    help="folder holding the two original TTFs")
    args = ap.parse_args()
    try:
        from fontTools import subset, version
    except ImportError:
        print("fontTools is needed to build the fonts (it is not a demo dependency):\n"
              "  pip install --target <dir> fonttools==4.69.1", file=sys.stderr)
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    record = {"fonttools": version, "commit": COMMIT, "fonts": {}}
    for name, s in SOURCES.items():
        src = args.src / name
        got = sha256(src)
        if got != s["sha256"]:
            print(f"{src}: sha256 {got} is not the pinned {s['sha256']}", file=sys.stderr)
            return 1
        dst = OUT / s["out"]
        subset.main([str(src), f"--unicodes={s['unicodes']}",
                     f"--layout-features={s['features']}", "--no-hinting",
                     "--name-IDs=*", f"--output-file={dst}"])
        record["fonts"][s["out"]] = {"from": name, "url": s["url"],
                                     "source_sha256": s["sha256"],
                                     "unicodes": s["unicodes"],
                                     "layout_features": s["features"],
                                     "bytes": dst.stat().st_size,
                                     "sha256": sha256(dst)}
        print(f"  {s['out']:<40} {dst.stat().st_size:>8,} bytes  {sha256(dst)[:12]}")
    (OUT / "fonts.json").write_text(json.dumps(record, indent=1) + "\n",
                                    encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
