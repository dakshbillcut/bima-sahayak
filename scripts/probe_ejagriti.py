"""Probe the e-Jagriti consumer-commission API.

The plan lists the POST schema for ``getCaseDetailsBySearchType`` as an open
question to be captured from browser DevTools. Before spending a session in
DevTools it is worth establishing what responds without authentication, since
the plan also records the API as "open unauthenticated REST".

e-Jagriti matters as the fallback and the supplement to the ombudsman corpus:
it runs from January 2025, where the ombudsman digests stop in 2014, and it
covers exactly the modern proportionate-deduction disputes that are almost
absent from the older awards.
"""
from __future__ import annotations

import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]

BASES = [
    "https://e-jagriti.gov.in",
    "https://e-jagriti.gov.in/services",
]

# GET endpoints that enumerate the commission hierarchy.
GET_PATHS = [
    "/services/report/report/getStateCommissionAndCircuitBench",
    "/services/report/report/getDistrictCommissionByStateId/1",
    "/services/case/caseFilingService/v2/getStateCommissionAndCircuitBench",
    "/services/master/master/getStateCommission",
    "/services/master/master/v1/getState",
    "/api/report/getStateCommissionAndCircuitBench",
]

POST_PATHS = [
    "/services/case/caseFilingService/v2/getCaseDetailsBySearchType",
    "/services/report/report/getCaseDetailsBySearchType",
]

# Best guess at the POST body, to be corrected from DevTools.
POST_BODY = {
    "commissionId": 11290000,
    "dateRequestType": 1,
    "fromDate": "2025-01-01",
    "toDate": "2025-01-31",
    "judgeId": "",
    "orderType": 1,
    "page": 0,
    "serchType": 1,           # the API's own spelling, per public clients
    "searchTypeValue": "insurance",
    "size": 30,
}

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Origin": "https://e-jagriti.gov.in",
    "Referer": "https://e-jagriti.gov.in/advance-case-search",
}


def describe(resp: httpx.Response) -> str:
    ctype = resp.headers.get("content-type", "")
    if "json" in ctype:
        try:
            body = resp.json()
        except ValueError:
            return f"{len(resp.content)}B unparseable json"
        if isinstance(body, dict):
            keys = list(body)[:6]
            inner = body.get("data")
            n = len(inner) if isinstance(inner, list) else ""
            return f"json dict keys={keys} data_len={n}"
        if isinstance(body, list):
            return f"json list len={len(body)}"
    return f"{len(resp.content)}B {ctype[:40]}"


def main() -> None:
    results: list[dict] = []
    with httpx.Client(headers=HEADERS, verify=False, follow_redirects=True, timeout=45) as client:
        print("== reachability ==")
        for base in BASES:
            try:
                r = client.get(base)
                print(f"  {r.status_code}  {base}")
            except httpx.HTTPError as err:
                print(f"  ERR  {base}  {type(err).__name__}")

        print("\n== GET endpoints ==")
        for path in GET_PATHS:
            url = f"https://e-jagriti.gov.in{path}"
            try:
                r = client.get(url)
                note = describe(r) if r.status_code == 200 else ""
                print(f"  {r.status_code}  {path}\n        {note}")
                results.append({"method": "GET", "path": path,
                                "status": r.status_code, "note": note})
                if r.status_code == 200 and "json" in r.headers.get("content-type", ""):
                    sample = r.json()
                    data = sample.get("data") if isinstance(sample, dict) else sample
                    if isinstance(data, list) and data:
                        print(f"        first item: {json.dumps(data[0])[:220]}")
            except httpx.HTTPError as err:
                print(f"  ERR  {path}  {type(err).__name__}: {err}")
                results.append({"method": "GET", "path": path, "error": str(err)})

        print("\n== POST endpoints ==")
        for path in POST_PATHS:
            url = f"https://e-jagriti.gov.in{path}"
            try:
                r = client.post(url, json=POST_BODY)
                note = describe(r) if r.status_code == 200 else r.text[:160]
                print(f"  {r.status_code}  {path}\n        {note}")
                results.append({"method": "POST", "path": path,
                                "status": r.status_code, "note": note})
            except httpx.HTTPError as err:
                print(f"  ERR  {path}  {type(err).__name__}: {err}")
                results.append({"method": "POST", "path": path, "error": str(err)})

    out = ROOT / "data" / "manifests" / "ejagriti_probe.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n-> {out}")


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")
    main()
