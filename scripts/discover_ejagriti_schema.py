"""Discover the e-Jagriti case-search POST schema by talking to the API.

The plan lists this as an open question to be answered from browser DevTools.
It turns out not to need a browser: the endpoint validates its input and
returns the name of whatever is wrong, so the schema can be recovered by
sending deliberately incomplete bodies and reading the complaints back.

That matters beyond convenience. A schema captured from one DevTools session
is a snapshot of one query; a schema derived from the validator is checkable
and re-derivable when the API changes.
"""
from __future__ import annotations

import itertools
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]

BASE = "https://e-jagriti.gov.in"
COMMISSIONS = f"{BASE}/services/report/report/getStateCommissionAndCircuitBench"
DISTRICTS = f"{BASE}/services/report/report/getDistrictCommissionByCommissionId"
SEARCH = f"{BASE}/services/case/caseFilingService/v2/getCaseDetailsBySearchType"

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Origin": BASE,
    "Referer": f"{BASE}/advance-case-search",
}

# Candidate names for the free-text search value, and for the field that says
# which kind of search it is.
VALUE_KEYS = ["searchValue", "search_value", "value", "searchTypeValue",
              "serchValue", "caseSearchValue", "searchText"]
TYPE_KEYS = ["searchType", "serchType", "search_type", "caseSearchType"]


def post(client: httpx.Client, body: dict) -> tuple[int, dict | str]:
    try:
        r = client.post(SEARCH, json=body)
    except httpx.HTTPError as err:
        return 0, f"{type(err).__name__}: {err}"
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, r.text[:200]


def main() -> None:
    findings: dict = {}
    with httpx.Client(headers=HEADERS, verify=False, follow_redirects=True, timeout=60) as client:
        # --- 1. commissions -------------------------------------------------
        commissions = client.get(COMMISSIONS).json().get("data", [])
        findings["n_commissions"] = len(commissions)
        findings["commission_sample"] = commissions[:3]
        print(f"{len(commissions)} state commissions / circuit benches")
        for c in commissions[:5]:
            print(f"   {c['commissionId']}  {c['commissionNameEn']}")

        first_id = commissions[0]["commissionId"] if commissions else 11290000

        # --- 2. district commissions ---------------------------------------
        print("\ndistrict-commission endpoint:")
        for url in (f"{DISTRICTS}/{first_id}",
                    f"{BASE}/services/report/report/getDistrictCommissionByStateId/{first_id}"):
            try:
                r = client.get(url)
                note = ""
                if r.status_code == 200:
                    data = r.json().get("data")
                    note = f"{len(data)} districts" if isinstance(data, list) else "no list"
                    if isinstance(data, list) and data:
                        findings["district_sample"] = data[:2]
                print(f"   {r.status_code}  {url.rsplit('/', 2)[-2]}/{url.rsplit('/', 1)[-1]}  {note}")
            except httpx.HTTPError as err:
                print(f"   ERR  {url}: {type(err).__name__}")

        # --- 3. the search body --------------------------------------------
        # Send a body that is complete except for the search value, and see
        # which key name makes the "cannot be blank" complaint go away.
        print("\nprobing the search-value field name:")
        base_body = {
            "commissionId": first_id,
            "dateRequestType": 1,
            "fromDate": "2025-01-01",
            "toDate": "2025-01-31",
            "judgeId": "",
            "orderType": 1,
            "page": 0,
            "size": 30,
        }
        accepted: list[tuple[str, str]] = []
        for value_key, type_key in itertools.product(VALUE_KEYS, TYPE_KEYS):
            body = dict(base_body, **{value_key: "insurance", type_key: 1})
            status, payload = post(client, body)
            message = payload.get("message") if isinstance(payload, dict) else str(payload)
            blank_complaint = isinstance(message, str) and "blank or empty" in message.lower()
            marker = "  <-" if status == 200 or not blank_complaint else ""
            if marker:
                accepted.append((value_key, type_key))
            print(f"   {status}  {value_key:>16} + {type_key:<14} {str(message)[:66]}{marker}")

        findings["accepted_key_pairs"] = accepted

        # --- 4. exercise whichever pair got through -------------------------
        if accepted:
            value_key, type_key = accepted[0]
            print(f"\nexercising {value_key} + {type_key}:")
            for search_type in (1, 2, 3, 4, 5):
                body = dict(base_body, **{value_key: "insurance", type_key: search_type})
                status, payload = post(client, body)
                data = payload.get("data") if isinstance(payload, dict) else None
                message = payload.get("message") if isinstance(payload, dict) else payload
                n = len(data) if isinstance(data, list) else 0
                print(f"   {type_key}={search_type}  status={status}  rows={n}  {str(message)[:60]}")
                if n:
                    findings["result_sample"] = data[0]
                    findings["result_fields"] = sorted(data[0]) if isinstance(data[0], dict) else None
                    print(f"      fields: {sorted(data[0])}")
                    break

    out = ROOT / "data" / "manifests" / "ejagriti_schema.json"
    out.write_text(json.dumps(findings, indent=2), encoding="utf-8")
    print(f"\n-> {out}")


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")
    main()
