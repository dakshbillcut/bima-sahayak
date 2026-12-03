"""Wayback CDX harvesting for cioins.co.in.

The Ombudsman site publishes no index and several previously-live URLs now 404.
The CDX API is the only way to enumerate what was ever published, and Wayback
snapshots are the only way to recover what has since been removed.

Run this first. The count it returns sizes the entire project.
"""
from __future__ import annotations

import csv
import json
import time
import urllib.parse
import urllib.request
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

CDX_ENDPOINT = "http://web.archive.org/cdx/search/cdx"
USER_AGENT = (
    "bima-sahayak-research/0.1 (academic research crawler; "
    "contact via project maintainer)"
)

# Both hosts must be queried: cioins.co.in and www.cioins.co.in are NOT
# equivalent and each serves files the other does not.
HOSTS = ("cioins.co.in", "www.cioins.co.in")

# Path prefixes that hold award material.
PREFIXES = (
    "AwardsMonthwise",  # monthly bundles of full award texts, 2018-
    "GIC",              # general insurance "Book" digests
    "LIC",              # life insurance "Book" digests
    "Awards",           # older / alternative layout
    "annualreport",     # annual reports with centre-wise counts
    "AnnualReport",
)


@dataclass(frozen=True)
class CdxRecord:
    """One capture row from the CDX index."""

    urlkey: str
    timestamp: str
    original: str
    mimetype: str
    statuscode: str
    digest: str
    length: str

    @property
    def wayback_url(self) -> str:
        """Direct-download form of the snapshot (id_ suppresses the toolbar)."""
        return f"https://web.archive.org/web/{self.timestamp}id_/{self.original}"

    @property
    def is_pdf(self) -> bool:
        return self.original.lower().endswith(".pdf") or "pdf" in self.mimetype


def _get(url: str, retries: int = 4, backoff: float = 3.0) -> str:
    """Fetch with retries. The CDX API rate-limits aggressively."""
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=180) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as err:  # noqa: BLE001 - network layer, retry on anything
            last_err = err
            if attempt < retries - 1:
                time.sleep(backoff * (attempt + 1))
    raise RuntimeError(f"CDX request failed after {retries} tries: {url}") from last_err


def query(url_pattern: str, *, match_type: str = "prefix", limit: int | None = None) -> list[CdxRecord]:
    """Query the CDX index for every capture under a URL pattern."""
    params = {
        "url": url_pattern,
        "matchType": match_type,
        "fl": "urlkey,timestamp,original,mimetype,statuscode,digest,length",
        "collapse": "digest",
        "output": "text",
    }
    if limit:
        params["limit"] = str(limit)
    text = _get(f"{CDX_ENDPOINT}?{urllib.parse.urlencode(params)}")

    records: list[CdxRecord] = []
    for line in text.splitlines():
        parts = line.split(" ")
        if len(parts) != 7:
            continue
        records.append(CdxRecord(*parts))
    return records


def harvest(hosts: Iterable[str] = HOSTS, prefixes: Iterable[str] = PREFIXES) -> list[CdxRecord]:
    """Sweep every host x prefix combination."""
    seen: set[tuple[str, str]] = set()
    out: list[CdxRecord] = []
    for host in hosts:
        for prefix in prefixes:
            pattern = f"{host}/{prefix}"
            try:
                records = query(pattern)
            except RuntimeError as err:
                print(f"  !! {pattern}: {err}")
                continue
            fresh = 0
            for rec in records:
                key = (rec.original, rec.digest)
                if key in seen:
                    continue
                seen.add(key)
                out.append(rec)
                fresh += 1
            print(f"  {pattern:45s} {len(records):6d} captures, {fresh:6d} new")
            time.sleep(1.0)
    return out


def best_capture_per_url(records: Iterable[CdxRecord]) -> dict[str, CdxRecord]:
    """Pick one snapshot per URL: prefer HTTP 200, then the largest, then newest.

    Largest wins over newest because truncated re-captures are common and a
    short capture of a monthly award bundle is almost always a partial fetch.
    """
    best: dict[str, CdxRecord] = {}
    for rec in records:
        current = best.get(rec.original)
        if current is None:
            best[rec.original] = rec
            continue

        def rank(r: CdxRecord) -> tuple[int, int, str]:
            ok = 1 if r.statuscode == "200" else 0
            try:
                size = int(r.length)
            except ValueError:
                size = 0
            return (ok, size, r.timestamp)

        if rank(rec) > rank(current):
            best[rec.original] = rec
    return best


def write_manifest(records: Iterable[CdxRecord], out_dir: Path) -> Path:
    """Persist the harvest as both raw JSONL and a deduplicated download manifest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    records = list(records)

    raw_path = out_dir / "cdx_raw.jsonl"
    with raw_path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(asdict(rec)) + "\n")

    best = best_capture_per_url(records)
    manifest_path = out_dir / "cio_manifest.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["original", "wayback_url", "timestamp", "statuscode", "length", "mimetype", "is_pdf"]
        )
        for url in sorted(best):
            rec = best[url]
            writer.writerow(
                [rec.original, rec.wayback_url, rec.timestamp, rec.statuscode,
                 rec.length, rec.mimetype, int(rec.is_pdf)]
            )
    return manifest_path


def main() -> None:
    root = Path(__file__).resolve().parents[3]
    out_dir = root / "data" / "manifests"

    print("Harvesting Wayback CDX index for cioins.co.in ...")
    records = harvest()
    manifest_path = write_manifest(records, out_dir)

    best = best_capture_per_url(records)
    pdfs = [r for r in best.values() if r.is_pdf]
    monthwise = [r for r in pdfs if "AwardsMonthwise" in r.original]
    books = [r for r in pdfs if "/GIC/" in r.original or "/LIC/" in r.original]

    print()
    print("=" * 62)
    print(f"  total captures          {len(records):6d}")
    print(f"  distinct URLs           {len(best):6d}")
    print(f"  distinct PDFs           {len(pdfs):6d}")
    print(f"    AwardsMonthwise       {len(monthwise):6d}   <- full award texts")
    print(f"    GIC/LIC Book digests  {len(books):6d}   <- award summaries")
    print("=" * 62)
    print(f"  manifest -> {manifest_path}")


if __name__ == "__main__":
    main()
