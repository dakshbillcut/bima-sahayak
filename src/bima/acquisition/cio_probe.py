"""Probe cioins.co.in for URL-derivable award "Book" digests.

The monthly award bundles have unguessable filenames and must come from the
Wayback CDX index. The Book digests are different: they follow
``<LINE>/<subdir>/<Stem>-Book<N>.pdf`` and can therefore be enumerated
directly. This matters because the CDX index captured only two GIC books,
while the naming (``Mediclaim-Book14.pdf``) proves at least fourteen exist.

Mediclaim books are the general-insurance health award summaries, which is
the line this project actually needs; the monthly bundles are ~99% life.

Each candidate is tried live first, then against the Wayback "newest snapshot"
redirect, so removed files are still recovered.
"""
from __future__ import annotations

import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

import httpx

BASE = "https://www.cioins.co.in"
WAYBACK_LATEST = "https://web.archive.org/web/2023id_/{url}"
UA = "bima-sahayak-research/0.1 (academic research; polite crawler)"

# subdirectory -> filename stems seen or plausibly used. The site misspells
# "miscellanious" consistently, so that spelling is tried before the correct one.
GIC_LINES: dict[str, tuple[str, ...]] = {
    "mediclaim": ("Mediclaim", "MediClaim", "Health", "MediclaimBook"),
    "fire": ("Fire",),
    "motor": ("Motor", "MotorOD", "MotorTP"),
    "marine": ("Marine",),
    "miscellanious": ("Misc", "Miscellanious", "Miscellaneous"),
    "miscellaneous": ("Misc", "Miscellaneous"),
    "personalaccident": ("PA", "PersonalAccident", "Personal-Accident"),
    "pa": ("PA", "PersonalAccident"),
    "health": ("Health", "Mediclaim"),
}

LIC_LINES: dict[str, tuple[str, ...]] = {
    "deathclaim": ("DeathClaim",),
    "maturityclaim": ("MaturityClaim",),
    "survivalbenefit": ("SurvivalBenefit", "SB"),
    "miscellanious": ("Misc",),
}

MAX_BOOK = 30


@dataclass
class ProbeResult:
    url: str
    source: str          # "live" | "wayback" | None
    status: int
    size: int
    content_type: str

    @property
    def ok(self) -> bool:
        return self.source is not None


def _head_or_get(client: httpx.Client, url: str) -> tuple[int, int, str]:
    """HEAD, falling back to a ranged GET. Some CIO responses lie on HEAD."""
    try:
        r = client.head(url, follow_redirects=True, timeout=30)
        if r.status_code == 200:
            size = int(r.headers.get("content-length", 0))
            ctype = r.headers.get("content-type", "")
            if size or "pdf" in ctype.lower():
                return r.status_code, size, ctype
        elif r.status_code not in (403, 405):
            return r.status_code, 0, ""
    except httpx.HTTPError:
        pass

    r = client.get(url, follow_redirects=True, timeout=60,
                   headers={"Range": "bytes=0-2047"})
    body = r.content
    size = int(r.headers.get("content-range", "/0").split("/")[-1] or 0) or len(body)
    ctype = r.headers.get("content-type", "")
    # A real PDF starts with %PDF; the site serves an HTML error page otherwise.
    if r.status_code in (200, 206) and not body.startswith(b"%PDF"):
        return 415, size, ctype
    return r.status_code, size, ctype


def probe(client: httpx.Client, path: str) -> ProbeResult:
    live = f"{BASE}/{path}"
    try:
        status, size, ctype = _head_or_get(client, live)
        if status in (200, 206):
            return ProbeResult(live, "live", status, size, ctype)
    except httpx.HTTPError:
        status = 0

    archived = WAYBACK_LATEST.format(url=live)
    try:
        w_status, w_size, w_ctype = _head_or_get(client, archived)
        if w_status in (200, 206):
            return ProbeResult(live, "wayback", w_status, w_size, w_ctype)
    except httpx.HTTPError:
        w_status = 0

    return ProbeResult(live, None, status or w_status, 0, "")


def candidates() -> list[str]:
    paths: list[str] = []
    for line, stems in GIC_LINES.items():
        for stem in stems:
            for n in range(1, MAX_BOOK + 1):
                paths.append(f"GIC/{line}/{stem}-Book{n}.pdf")
    for line, stems in LIC_LINES.items():
        for stem in stems:
            for n in range(1, MAX_BOOK + 1):
                paths.append(f"LIC/{line}/{stem}-Book{n}.pdf")
    return paths


def run(workers: int = 6, out_dir: Path | None = None) -> list[ProbeResult]:
    out_dir = out_dir or Path(__file__).resolve().parents[3] / "data" / "manifests"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = candidates()
    print(f"Probing {len(paths)} candidate Book URLs with {workers} workers ...")

    found: list[ProbeResult] = []
    with (
        httpx.Client(headers={"User-Agent": UA}, verify=False) as client,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        futures = {pool.submit(probe, client, p): p for p in paths}
        for i, fut in enumerate(as_completed(futures), 1):
            res = fut.result()
            if res.ok:
                found.append(res)
                print(f"  [{res.source:7s}] {res.size/1000:8.0f} KB  {res.url}")
            if i % 100 == 0:
                print(f"  ... {i}/{len(paths)} probed, {len(found)} found")

    out = out_dir / "cio_books_manifest.csv"
    with out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["url", "source", "status", "size", "content_type"])
        for r in sorted(found, key=lambda r: r.url):
            w.writerow([r.url, r.source, r.status, r.size, r.content_type])

    gic = [r for r in found if "/GIC/" in r.url]
    med = [r for r in gic if "mediclaim" in r.url.lower() or "health" in r.url.lower()]
    print(f"\n  found {len(found)} books ({len(gic)} general insurance, "
          f"{len(med)} mediclaim/health)")
    print(f"  manifest -> {out}")
    return found


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")
    run()
