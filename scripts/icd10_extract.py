"""Extract the ICD-10 (WHO 2019) entries the disease-synonym table cites.

    python scripts/icd10_extract.py <dir of saved pages> <fetch log>

The pages are the WHO ICD-10 2019 browser's own category fragments,
``https://icd.who.int/browse10/2019/en/GetConcept?ConceptId=<code>``, fetched
on 28 Nov 2026 with ``curl`` one at a time, 2 seconds apart (robots.txt:
HTTP 404, so nothing disallowed), every URL, status, time and SHA-256 in the
fetch log. This script only parses the saved pages; it fetches nothing.

Output: ``data/reference/icd10_who2019_extract.json``: per code its title and
inclusion terms (``Incl.:``), per block its title and notes, and per page the
URL, status, time and digest. ``bima.engine.disease_synonyms`` cites these
entries and ``tests/test_disease_synonyms.py`` checks every citation against
this file. Only titles and inclusion terms are kept, not the pages.
"""
from __future__ import annotations

import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "reference" / "icd10_who2019_extract.json"
SOURCE = "https://icd.who.int/browse10/2019/en"

CODE = re.compile(r'(?=<a name="[A-Z]\d\d(?:\.\d)?" id="[A-Z]\d\d(?:\.\d)?" class="code">)')
HEAD = re.compile(r'<a name="([A-Z]\d\d(?:\.\d)?)"[^>]*>[^<]*</a>\s*<span class="label">(.*?)</span>', re.S)
BLOCK = re.compile(r'<a name="([A-Z]\d\d-[A-Z]\d\d)" id="[^"]+" class="anchor">(.*?)</a>(.*?)'
                   r'(?=<a name="[A-Z]\d\d|\Z)', re.S)


def _text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def _items(dl: str) -> list[str]:
    txt = html.unescape(re.sub(r"<[^>]+>", "\n", dl))
    return [" ".join(t.split()) for t in txt.split("\n")
            if t.strip() and t.strip() not in ("Incl.:", "Note:")]


def parse(page: str) -> tuple[dict, dict]:
    codes, blocks = {}, {}
    for part in CODE.split(page)[1:]:
        m = HEAD.match(part)
        if not m:
            continue
        incl = [t for dl in re.findall(r'<dl class="Rubric-inclusion[^"]*">(.*?)</dl>', part, re.S)
                for t in _items(dl)]
        codes[m.group(1)] = {"title": _text(m.group(2)), "inclusions": incl}
    for m in BLOCK.finditer(page):
        title = re.sub(r"\s*\([A-Z]\d\d-[A-Z]\d\d\)\s*$", "", _text(m.group(2)))
        notes = [" ".join(_items(dl)) for dl in
                 re.findall(r'<dl class="Rubric-note">(.*?)</dl>', m.group(3), re.S)]
        blocks[m.group(1)] = {"title": title, "notes": notes}
    return codes, blocks


def main() -> None:
    pages_dir, log = Path(sys.argv[1]), Path(sys.argv[2])
    fetched = []
    for line in log.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        fetched.append({"url": parts[0], "status": int(parts[1]), "utc": parts[2],
                        "sha256": parts[3] if len(parts) > 3 else None})
    codes: dict = {}
    blocks: dict = {}
    for f in sorted(pages_dir.glob("*.html")):
        c, b = parse(f.read_text(encoding="utf-8"))
        codes.update(c)
        for k, v in b.items():
            blocks.setdefault(k, v)
    out = {"source": "ICD-10 Version:2019, World Health Organization, " + SOURCE,
           "licence_note": "titles and inclusion terms only, quoted for citation",
           "extracted": date.today().isoformat(), "fetched": fetched,
           "blocks": dict(sorted(blocks.items())), "codes": dict(sorted(codes.items()))}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8",
                   newline="\n")
    print(f"{len(codes)} codes, {len(blocks)} blocks, {len(fetched)} URLs -> {OUT}")


if __name__ == "__main__":
    main()
