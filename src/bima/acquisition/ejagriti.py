"""Client for the e-Jagriti consumer-commission API.

e-Jagriti is the supplement the ombudsman corpus needs. The Ombudsman
mediclaim digests stop in 2014; e-Jagriti runs from January 2025 and covers
the modern disputes — proportionate deduction, sub-limits, non-payable items —
that are almost absent from the older awards.

The API is genuinely open and unauthenticated for the report endpoints. The
POST schema was recovered from the endpoint's own validator rather than from a
browser session: send a body missing one field and it names the field it
wants. Two details matter and both are the server's own spelling, not typos
here:

    serchType        which kind of search (not "searchType")
    serchTypeValue   the free-text value (not "searchValue")

Sending the correctly spelled names returns 400 "Search type cannot be blank".
"""
from __future__ import annotations

import json
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import httpx

BASE = "https://e-jagriti.gov.in"
COMMISSIONS_URL = f"{BASE}/services/report/report/getStateCommissionAndCircuitBench"
SEARCH_URL = f"{BASE}/services/case/caseFilingService/v2/getCaseDetailsBySearchType"

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Origin": BASE,
    "Referer": f"{BASE}/advance-case-search",
}

#: Observed meanings of ``serchType``. Confirm with ``discover_search_types``
#: before relying on a particular code; the API exposes no enum.
SEARCH_TYPES = {
    1: "case_number",
    2: "complainant",
    3: "respondent",
    4: "complainant_advocate",
    5: "respondent_advocate",
    6: "industry_type",
    7: "judge",
}

#: ``dateRequestType``: 1 filters on the case filing date, 2 on the order or
#: judgment date. Judgment date is the one that matters for outcome labels.
DATE_BY_FILING = 1
DATE_BY_ORDER = 2

#: ``orderType`` selects which document comes back, and the difference is
#: large. Measured on Delhi State Commission, same query:
#:
#:     orderType=1   6.8 pages / 12,396 chars   interim and daily orders
#:     orderType=2  11.3 pages / 21,867 chars   final judgments
#:     orderType=3  no rows
#:
#: Final judgments are what carry the reasoning, so 2 is the default. The
#: first harvest ran at 1 and produced documents with a median of 1,655
#: characters — mostly procedural, and near-useless for extracting grounds.
ORDER_INTERIM = 1
ORDER_FINAL_JUDGMENT = 2

#: The National Commission (NCDRC), and it is **not in the published
#: commission list**. ``getStateCommissionAndCircuitBench`` returns 54 state
#: commissions and circuit benches; the national one is absent from all of
#: them, and every endpoint that sounds like it would list it
#: (getNationalCommission, getAllCommission, getCommission) returns 500.
#:
#: Found by probing ids directly. Verified: cases come back numbered
#: ``NC/CC/...`` and the judgments are headed "IN THE NATIONAL CONSUMER
#: DISPUTES REDRESSAL COMMISSION, NEW DELHI".
#:
#: This matters more than it sounds. ncdrc.nic.in publishes **no judgments at
#: all** — only circulars, notices, tenders and vacancy adverts — so this is
#: the route to the apex consumer forum. Its judgments are also substantially
#: fuller than the State Commissions': 24 pages against a State Commission
#: median of 11.
NCDRC_COMMISSION_ID = 11_000_000


@dataclass
class Commission:
    commission_id: int
    name: str
    is_circuit_bench: bool = False
    active: bool = True

    @classmethod
    def from_api(cls, row: dict[str, Any]) -> Commission:
        return cls(
            commission_id=row["commissionId"],
            name=row.get("commissionNameEn", "").strip(),
            is_circuit_bench=bool(row.get("circuitAdditionBenchStatus")),
            active=bool(row.get("activeStatus", True)),
        )


@dataclass
class SearchResult:
    rows: list[dict[str, Any]]
    status: int
    message: str
    body: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status == 200


class EJagritiClient:
    """Thin, polite wrapper over the two endpoints that matter."""

    def __init__(self, *, delay: float = 1.0, timeout: float = 60.0) -> None:
        self.delay = delay
        self._client = httpx.Client(
            headers=HEADERS, verify=False, follow_redirects=True, timeout=timeout
        )

    def __enter__(self) -> EJagritiClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # ---------------------------------------------------------- endpoints

    def commissions(self, *, include_ncdrc: bool = True) -> list[Commission]:
        """The state commissions and circuit benches, plus the NCDRC.

        The API returns 54 rows and the National Commission is not one of
        them, so it is prepended here. Pass ``include_ncdrc=False`` to get
        exactly what the endpoint returns.
        """
        resp = self._client.get(COMMISSIONS_URL)
        resp.raise_for_status()
        out = [Commission.from_api(r) for r in resp.json().get("data") or []]
        if include_ncdrc and not any(c.commission_id == NCDRC_COMMISSION_ID for c in out):
            out.insert(0, Commission(
                commission_id=NCDRC_COMMISSION_ID,
                name="NATIONAL COMMISSION (NCDRC)",
            ))
        return out

    def search(
        self,
        commission_id: int,
        value: str,
        *,
        search_type: int = 2,
        from_date: date | str = "2025-01-01",
        to_date: date | str = "2025-12-31",
        date_request_type: int = DATE_BY_ORDER,
        order_type: int = ORDER_FINAL_JUDGMENT,
        page: int = 0,
        size: int = 30,
        judge_id: str = "",
    ) -> SearchResult:
        """One page of case results.

        ``serchType`` and ``serchTypeValue`` are the server's spellings. Do
        not "fix" them.
        """
        body = {
            "commissionId": commission_id,
            "dateRequestType": date_request_type,
            "fromDate": str(from_date),
            "toDate": str(to_date),
            "judgeId": judge_id,
            "orderType": order_type,
            "page": page,
            "serchType": search_type,
            "serchTypeValue": value,
            "size": size,
        }
        try:
            resp = self._client.post(SEARCH_URL, json=body)
            payload = resp.json()
        except (httpx.HTTPError, ValueError) as err:
            return SearchResult([], 0, f"{type(err).__name__}: {err}", body)

        data = payload.get("data")
        return SearchResult(
            rows=data if isinstance(data, list) else [],
            status=resp.status_code,
            message=str(payload.get("message", "")),
            body=body,
        )

    def iter_pages(self, commission_id: int, value: str, *, max_pages: int = 50, **kwargs) -> Iterator[dict]:
        """Walk every page for one query, stopping on the first empty page."""
        for page in range(max_pages):
            result = self.search(commission_id, value, page=page, **kwargs)
            if not result.ok or not result.rows:
                return
            yield from result.rows
            time.sleep(self.delay)

    # ---------------------------------------------------------- discovery

    def discover_search_types(
        self, commission_id: int, probes: list[str], **kwargs
    ) -> list[dict[str, Any]]:
        """Find which (serchType, value) combinations actually return rows.

        The API documents no enum for ``serchType``, so the mapping in
        SEARCH_TYPES is inferred. This re-derives it against live data.
        """
        found: list[dict[str, Any]] = []
        for search_type, label in SEARCH_TYPES.items():
            for probe in probes:
                result = self.search(commission_id, probe, search_type=search_type, **kwargs)
                found.append({
                    "serchType": search_type,
                    "label": label,
                    "value": probe,
                    "status": result.status,
                    "rows": len(result.rows),
                    "message": result.message,
                    "fields": sorted(result.rows[0]) if result.rows else None,
                })
                time.sleep(self.delay)
        return found


def main() -> None:
    """Run discovery and write what was learned to the manifest directory."""
    import warnings
    warnings.filterwarnings("ignore")

    root = Path(__file__).resolve().parents[3]
    out_dir = root / "data" / "manifests"
    out_dir.mkdir(parents=True, exist_ok=True)

    with EJagritiClient() as client:
        commissions = client.commissions()
        print(f"{len(commissions)} commissions")
        (out_dir / "ejagriti_commissions.json").write_text(
            json.dumps([c.__dict__ for c in commissions], indent=2), encoding="utf-8"
        )

        # Probe the largest states with insurer names, which is what a health
        # claim dispute is filed against.
        targets = [c for c in commissions
                   if c.name in {"MAHARASHTRA", "DELHI", "KARNATAKA", "TAMIL NADU", "UTTAR PRADESH"}]
        probes = ["INSURANCE", "STAR HEALTH", "NEW INDIA", "UNITED INDIA", "a"]

        all_findings: list[dict] = []
        for commission in targets or commissions[:3]:
            print(f"\n== {commission.name} ({commission.commission_id})")
            findings = client.discover_search_types(commission.commission_id, probes)
            for f in findings:
                if f["rows"] or f["status"] != 200:
                    marker = "  <-- ROWS" if f["rows"] else ""
                    print(f"   serchType={f['serchType']:<2} {f['label']:<22} "
                          f"{f['value']:<14} status={f['status']} rows={f['rows']}{marker}")
                    if f["fields"]:
                        print(f"      fields: {f['fields']}")
            for f in findings:
                f["commission"] = commission.name
            all_findings.extend(findings)

        (out_dir / "ejagriti_discovery.json").write_text(
            json.dumps(all_findings, indent=2), encoding="utf-8"
        )
        hits = [f for f in all_findings if f["rows"]]
        print(f"\n{len(hits)} of {len(all_findings)} probes returned rows")
        print(f"-> {out_dir / 'ejagriti_discovery.json'}")


if __name__ == "__main__":
    main()
