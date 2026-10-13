"""Check robots.txt for every registered insurer before harvesting them.

Worth doing explicitly rather than assuming. IRDAI turned out to publish a
blanket ``User-Agent: * / Disallow: /``, so it is off the table regardless of
whether a crawler could technically read it — and that is a decision that
should be made from the file, not from a guess.

Reports one of four positions per domain:

  allow_all     no robots.txt, or nothing that restricts us
  disallow_all  blanket Disallow: / for *
  partial       some paths disallowed; the crawler must respect them
  unknown       host unreachable, so no position could be read

Only ``allow_all`` and ``partial`` domains are passed to the harvester.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.insurer_registry import ALL  # noqa: E402

OUT = ROOT / "data" / "manifests" / "robots_positions.json"
UA = "bima-sahayak-research/0.1 (academic research)"


@dataclass
class Position:
    domain: str
    insurer: str
    line: str
    verdict: str
    disallowed: list[str] = field(default_factory=list)
    note: str = ""


def parse_robots(text: str) -> tuple[str, list[str]]:
    """Read the rules that apply to a generic crawler."""
    applies = False
    disallowed: list[str] = []
    saw_star = False

    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field_name, _, value = line.partition(":")
        field_name = field_name.strip().lower()
        value = value.strip()

        if field_name == "user-agent":
            applies = value == "*"
            saw_star = saw_star or applies
        elif field_name == "disallow" and applies:
            if value:
                disallowed.append(value)
        elif field_name == "allow" and applies and value == "/":
            # An explicit Allow: / alongside Disallow: / is a permit.
            disallowed = [d for d in disallowed if d != "/"]

    if not saw_star:
        return "allow_all", []
    if "/" in disallowed:
        return "disallow_all", disallowed
    return ("partial" if disallowed else "allow_all"), disallowed


def domains_for(insurer) -> list[str]:
    hosts: list[str] = []
    for url in insurer.seeds:
        host = urlparse(url).netloc
        if host and host not in hosts:
            hosts.append(host)
    return hosts[:1]  # one canonical host per insurer is enough


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    positions: list[Position] = []
    with httpx.Client(headers={"User-Agent": UA}, verify=False,
                      follow_redirects=True, timeout=25) as client:
        for insurer in ALL:
            for domain in domains_for(insurer):
                try:
                    r = client.get(f"https://{domain}/robots.txt")
                except httpx.HTTPError as err:
                    positions.append(Position(domain, insurer.key, insurer.line,
                                              "unknown", note=type(err).__name__))
                    continue
                if r.status_code != 200 or "text" not in r.headers.get("content-type", ""):
                    positions.append(Position(domain, insurer.key, insurer.line,
                                              "allow_all",
                                              note=f"no robots (HTTP {r.status_code})"))
                    continue
                verdict, disallowed = parse_robots(r.text)
                positions.append(Position(domain, insurer.key, insurer.line,
                                          verdict, disallowed[:12]))

    by_verdict: dict[str, list[Position]] = {}
    for p in positions:
        by_verdict.setdefault(p.verdict, []).append(p)

    print(f"{'verdict':<14} {'n':>4}")
    print("-" * 22)
    for verdict in ("allow_all", "partial", "disallow_all", "unknown"):
        print(f"  {verdict:<12} {len(by_verdict.get(verdict, [])):>4}")

    print("\nDISALLOW ALL — will not be harvested:")
    for p in by_verdict.get("disallow_all", []):
        print(f"  {p.insurer:<26} {p.line:<8} {p.domain}")
    if not by_verdict.get("disallow_all"):
        print("  (none)")

    print("\nPARTIAL — harvestable, respecting the listed paths:")
    for p in by_verdict.get("partial", [])[:15]:
        print(f"  {p.insurer:<26} {p.domain:<34} {p.disallowed[:3]}")

    print("\nUNREACHABLE — no position readable:")
    for p in by_verdict.get("unknown", []):
        print(f"  {p.insurer:<26} {p.line:<8} {p.domain:<32} {p.note}")

    harvestable = [p for p in positions if p.verdict in ("allow_all", "partial")]
    print(f"\n  {len(harvestable)} of {len(positions)} domains are harvestable")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps([p.__dict__ for p in positions], indent=2),
                   encoding="utf-8")
    print(f"  -> {OUT}")


if __name__ == "__main__":
    main()
