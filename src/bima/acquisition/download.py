"""Resumable downloader for the harvested manifests.

Fetches live first and falls back to the Wayback snapshot, because a
meaningful share of the CIO archive now 404s on the live site. Every file is
content-addressed by sha256 so re-runs are free and the corpus is
reproducible: the manifest plus these hashes is enough for someone else to
verify they have the same bytes we did.
"""
from __future__ import annotations

import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx

UA = "bima-sahayak-research/0.1 (academic research; polite crawler)"
CHUNK = 1 << 16


@dataclass
class Downloaded:
    url: str
    path: str
    sha256: str
    bytes: int
    source: str          # "live" | "wayback"
    content_type: str
    is_pdf: bool
    error: str | None = None


#: Windows resolves paths against a 260-character limit by default, and the
#: project lives under a directory that is already ~45 characters deep. Leave
#: room for that plus the ".pdf" the name usually ends with.
MAX_NAME_CHARS = 150


def safe_name(url: str) -> str:
    """Filesystem-safe name preserving the archive's directory structure.

    CIO filenames contain spaces, double spaces and misspellings that are
    load-bearing for URL reconstruction, so the original name is kept and only
    path separators and Windows-illegal characters are replaced.

    Long paths are truncated with a hash of the full URL appended. Flattening
    a deep CDN path produces names well past Windows' limit — one Max Life
    document came to 190 characters and killed a 2,528-file download at
    file 2,387 with ``FileNotFoundError``, which is what the OS reports for a
    name that is merely too long. The hash keeps distinct URLs distinct after
    truncation; the tail is kept because that is where the document name is.
    """
    path = unquote(urlparse(url).path).lstrip("/")
    for bad in '<>:"|?*':
        path = path.replace(bad, "_")
    name = path.replace("/", "__")

    if len(name) <= MAX_NAME_CHARS:
        return name

    digest = hashlib.sha1(url.encode()).hexdigest()[:10]
    stem, dot, suffix = name.rpartition(".")
    if dot and len(suffix) <= 5:
        keep = MAX_NAME_CHARS - len(digest) - len(suffix) - 2
        return f"{stem[-keep:]}_{digest}.{suffix}"
    keep = MAX_NAME_CHARS - len(digest) - 1
    return f"{name[-keep:]}_{digest}"


def fetch_one(client: httpx.Client, live_url: str, wayback_url: str | None, dest_dir: Path) -> Downloaded:
    dest = dest_dir / safe_name(live_url)
    if dest.exists() and dest.stat().st_size > 0:
        data = dest.read_bytes()
        return Downloaded(
            live_url, str(dest), hashlib.sha256(data).hexdigest(), len(data),
            "cache", "", data.startswith(b"%PDF"),
        )

    attempts: list[tuple[str, str]] = [("live", live_url)]
    if wayback_url:
        attempts.append(("wayback", wayback_url))

    last_err = "no attempt made"
    for source, url in attempts:
        try:
            with client.stream("GET", url, follow_redirects=True, timeout=180) as resp:
                if resp.status_code != 200:
                    last_err = f"{source} HTTP {resp.status_code}"
                    continue
                buf = bytearray()
                for chunk in resp.iter_bytes(CHUNK):
                    buf.extend(chunk)
                data = bytes(buf)
                ctype = resp.headers.get("content-type", "")

            if not data.startswith(b"%PDF"):
                last_err = f"{source} returned {len(data)}B of non-PDF ({ctype})"
                continue

            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            return Downloaded(
                live_url, str(dest), hashlib.sha256(data).hexdigest(), len(data),
                source, ctype, True,
            )
        except httpx.HTTPError as err:
            last_err = f"{source} {type(err).__name__}: {err}"
        except OSError as err:
            # Filesystem problems — a name too long, a full disk, a locked
            # file. Catching only HTTPError let one over-long filename raise
            # out of the worker thread and abort a 2,528-file download at
            # file 2,387. One unwritable file must cost one file.
            last_err = f"{source} write failed, {type(err).__name__}: {err}"

    return Downloaded(live_url, "", "", 0, "none", "", False, error=last_err)


def run(
    manifest: Path,
    dest_dir: Path,
    *,
    url_col: str = "original",
    wayback_col: str | None = "wayback_url",
    workers: int = 4,
    limit: int | None = None,
    pdf_only: bool = True,
) -> list[Downloaded]:
    rows = list(csv.DictReader(manifest.open(encoding="utf-8")))
    if pdf_only:
        rows = [r for r in rows if r.get("is_pdf") in (None, "1")
                or r[url_col].lower().endswith(".pdf")]
    if limit:
        rows = rows[:limit]

    dest_dir.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {len(rows)} files -> {dest_dir}")

    results: list[Downloaded] = []
    with (
        httpx.Client(headers={"User-Agent": UA}, verify=False, follow_redirects=True) as client,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        futures = {
            pool.submit(
                fetch_one, client, r[url_col],
                r.get(wayback_col) if wayback_col else None, dest_dir,
            ): r[url_col]
            for r in rows
        }
        for i, fut in enumerate(as_completed(futures), 1):
            try:
                res = fut.result()
            except Exception as err:  # noqa: BLE001
                # Belt and braces. fetch_one now handles its own failures, but
                # an exception escaping a worker should still cost one file
                # rather than the whole run.
                res = Downloaded(futures[fut], "", "", 0, "none", "", False,
                                 error=f"worker {type(err).__name__}: {err}")
            results.append(res)
            if res.error:
                print(f"  [{i:4d}/{len(rows)}] FAIL {res.error:45s} {futures[fut][-70:]}")
            elif i % 10 == 0 or res.source != "cache":
                print(f"  [{i:4d}/{len(rows)}] {res.source:7s} {res.bytes/1000:8.0f} KB  "
                      f"{Path(res.path).name[:70]}")

    log = dest_dir / "_download_log.jsonl"
    with log.open("w", encoding="utf-8") as fh:
        for r in results:
            fh.write(json.dumps(asdict(r)) + "\n")

    ok = [r for r in results if not r.error]
    total_mb = sum(r.bytes for r in ok) / 1e6
    by_source: dict[str, int] = {}
    for r in ok:
        by_source[r.source] = by_source.get(r.source, 0) + 1
    print(f"\n  {len(ok)}/{len(results)} downloaded, {total_mb:.0f} MB, {by_source}")
    failed = [r for r in results if r.error]
    if failed:
        print(f"  {len(failed)} failed; see {log}")
    return results


def main() -> None:
    import argparse
    import warnings

    warnings.filterwarnings("ignore")
    root = Path(__file__).resolve().parents[3]

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", default=str(root / "data" / "manifests" / "cio_manifest.csv"))
    ap.add_argument("--dest", default=str(root / "data" / "raw" / "cio_awards"))
    ap.add_argument("--url-col", default="original")
    ap.add_argument("--wayback-col", default="wayback_url")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    run(
        Path(args.manifest), Path(args.dest),
        url_col=args.url_col,
        wayback_col=args.wayback_col or None,
        workers=args.workers,
        limit=args.limit,
    )


if __name__ == "__main__":
    main()
