"""List the Anthropic models this key can reach, and price a token on each.

Run before any study that compares models, so the comparison is against models
that actually exist for this account rather than ones remembered from a docs
page. Writes `results/anthropic_models.json`.

    python scripts/probe_anthropic_models.py

Never prints the key. A failing model is recorded with its HTTP status rather
than dropped, because "this account cannot reach Opus" is itself a finding that
shapes what the paper can claim.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.settings import SETTINGS  # noqa: E402  (loads .env)
from bima.runprov import write_json  # noqa: E402

API = "https://api.anthropic.com/v1"
VERSION = "2023-06-01"
OUT = ROOT / "results" / "anthropic_models.json"


def _headers() -> dict[str, str]:
    key = SETTINGS.anthropic_key or os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        raise SystemExit("no ANTHROPIC_API_KEY in .env or the environment")
    return {"x-api-key": key, "anthropic-version": VERSION,
            "content-type": "application/json"}


def list_models() -> list[dict]:
    """The /v1/models endpoint: what this key may actually call."""
    req = urllib.request.Request(f"{API}/models?limit=100", headers=_headers())
    with urllib.request.urlopen(req, timeout=30) as r:          # noqa: S310
        return json.loads(r.read()).get("data", [])


def ping(model_id: str) -> dict:
    """One tiny call. Confirms the model answers and records its real usage."""
    body = json.dumps({
        "model": model_id, "max_tokens": 16,
        "messages": [{"role": "user", "content": "Reply with the digit 7 only."}],
    }).encode()
    req = urllib.request.Request(f"{API}/messages", data=body,
                                 headers=_headers(), method="POST")
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:      # noqa: S310
            payload = json.loads(r.read())
    except urllib.error.HTTPError as exc:
        # Read the body for the reason, but never echo headers: they carry the key.
        try:
            detail = json.loads(exc.read()).get("error", {}).get("message", "")
        except Exception:                                        # noqa: BLE001
            detail = ""
        return {"ok": False, "status": exc.code, "error": detail[:160]}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "status": None, "error": str(exc)[:160]}

    usage = payload.get("usage", {})
    text = "".join(b.get("text", "") for b in payload.get("content", []))
    return {"ok": True, "status": 200,
            "seconds": round(time.perf_counter() - started, 2),
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
            "stop_reason": payload.get("stop_reason"),
            "reply": text.strip()[:40]}


def main() -> None:
    print("Models this key can list\n")
    try:
        models = list_models()
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"/v1/models returned HTTP {exc.code}. "
                         f"Check the key is valid and not revoked.") from exc

    print(f"  {len(models)} returned by /v1/models\n")
    rows = []
    for m in models:
        mid = m.get("id", "")
        result = ping(mid)
        rows.append({"id": mid, "display_name": m.get("display_name"),
                     "created_at": m.get("created_at"), **result})
        mark = "ok  " if result["ok"] else "FAIL"
        extra = (f"{result['seconds']:>5.2f}s  in {result['input_tokens']:>3} "
                 f"out {result['output_tokens']:>2}  {result['reply']!r}"
                 if result["ok"]
                 else f"HTTP {result['status']}  {result['error'][:70]}")
        print(f"  [{mark}] {mid:<42} {extra}")

    reachable = [r for r in rows if r["ok"]]
    write_json(OUT, {
        "listed": len(models), "reachable": len(reachable),
        "models": rows,
        "note": ("probed live; a model listed but unreachable is recorded with "
                 "its HTTP status rather than dropped"),
    }, script=__file__, seed=None, inputs=[])
    print(f"\n  {len(reachable)}/{len(models)} answered")
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
