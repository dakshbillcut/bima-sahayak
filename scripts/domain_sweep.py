"""Enumerate every path ever captured on cioins.co.in, so we can see the real
site layout rather than guessing prefixes. Writes the full URL list to disk."""
import json
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

OUT = ROOT / "data" / "manifests"
UA = "bima-sahayak-research/0.1"


def cdx_all(host: str) -> list[list[str]]:
    params = {
        "url": f"{host}/*",
        "fl": "original,timestamp,mimetype,statuscode,length",
        "collapse": "urlkey",
        "output": "text",
        "limit": "200000",
    }
    url = f"http://web.archive.org/cdx/search/cdx?{urllib.parse.urlencode(params)}"
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=300) as resp:
                text = resp.read().decode("utf-8", errors="replace")
            break
        except Exception as err:
            print(f"  retry {attempt+1}/5 for {host}: {err}")
            time.sleep(10 * (attempt + 1))
    else:
        raise RuntimeError(f"CDX failed for {host}")
    return [line.split(" ") for line in text.splitlines() if len(line.split(" ")) == 5]


def main() -> None:
    rows: list[list[str]] = []
    for host in ("cioins.co.in", "www.cioins.co.in"):
        got = cdx_all(host)
        time.sleep(8)
        print(f"{host}: {len(got)} distinct URLs")
        rows.extend(got)

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "cio_domain_sweep.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(dict(zip(
                ["original", "timestamp", "mimetype", "statuscode", "length"],
                r, strict=True))) + "\n")

    # Top-level directory census
    top = Counter()
    second = Counter()
    for r in rows:
        parts = [p for p in urlparse(r[0]).path.split("/") if p]
        if parts:
            top[parts[0]] += 1
        if len(parts) > 1:
            second[f"{parts[0]}/{parts[1]}"] += 1

    print("\nTop-level directories")
    print("-" * 52)
    for k, n in top.most_common(40):
        print(f"  {k:<38} {n:5d}")

    pdfs = [r for r in rows if r[0].lower().endswith(".pdf")]
    print(f"\nTotal PDFs on domain: {len(pdfs)}")

    # Anything that smells like general insurance / health
    kw = ("health", "mediclaim", "medi", "hospital", "gic", "general", "motor",
          "fire", "marine", "accident", "non-life", "nonlife")
    hits = [r for r in pdfs if any(k in unquote(r[0]).lower() for k in kw)]
    print(f"General-insurance / health candidates: {len(hits)}")
    for r in sorted(hits, key=lambda r: r[0])[:80]:
        print("   ", unquote(r[0]))

    print("\nSecond-level dirs containing 'GIC' or 'gic':")
    for k, n in second.most_common():
        if "gic" in k.lower() or "lic" in k.lower():
            print(f"  {k:<50} {n:5d}")


if __name__ == "__main__":
    main()
