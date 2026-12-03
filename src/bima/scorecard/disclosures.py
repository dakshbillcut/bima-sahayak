"""W1: a few figures per insurer, derived from its own public disclosures.

Input is ``results/w1_disclosures.json`` (``scripts/extract_disclosures.py``),
which holds every value read from the NL forms with its page, and the result
of every printed-total check. Three figures are derived, all for the
**health** line, counted in claims, not rupees:

* ``repudiated_share`` (NL-37): claims repudiated ÷ (claims settled +
  repudiated) in the latest year reported. Any other closures the form prints
  (an adjustment row such as "claims closed without payment") are shown
  beside it with their label as printed, never folded in.
* ``paid_within_1_month`` (NL-39): claims paid within a month ÷ claims paid.
* ``ombudsman_awards_for_complainant`` (Council for Insurance Ombudsmen
  annual report, statement H3): awards in the complainant's favour ÷ all
  awards, health complaints.

Every figure carries the form, page, period, whether the period is the
quarter or the year to date (or "not printed"), and the outcome of every total
check on the block it came from. A figure whose block fails a check is still
shown, marked, never silently dropped or silently used.

Grievance figures (NL-45) are not derived: the form is not split by line of
business, so for a multi-line insurer it mixes motor and health.

Held back (``HELD_BACK``): figures read from files whose source permission is
for the owner to confirm (insurer site blocks automated access, or the file
was found on an unbranded host). They are reported as held back, with the
reason, and not shown.
"""
from __future__ import annotations

from collections import defaultdict

from .awards import wilson

#: Insurer-site NL forms whose source permission the owner must confirm.
#: The Ombudsman's report (cioins.co.in) is not affected.
HELD_BACK = {
    "Care Health": ("NL forms taken from cms.careinsurance.com while "
                    "www.careinsurance.com refuses automated access (HTTP 403); "
                    "owner to confirm before use"),
    "Star Health": ("NL forms taken from an unbranded CloudFront host found by search; "
                    "www.starhealth.in and its robots.txt could not be reached; "
                    "owner to confirm before use"),
}
#: One form of one insurer held back (L7, 27 Nov 2026): the health block the
#: figure would come from does not reconcile with the form's own printed
#: totals, so it is not shown until a person reads the page. Each reason
#: names the failed check, read from results/w1_disclosures.json.
HELD_BACK_FORMS: dict[tuple[str, str], str] = {
    ("Go Digit", "NL-37"): ("FY2024-25 Q4 health block: the 'reported', 'settled' and 'O/S at end' totals are "
                            "printed blank, and the roll-forward from the printed rows is off by 11,520 claims"),
    ("Tata AIG", "NL-37"): ("health block: 'Claims Settled' equals paid + repudiated (5,27,918 = 4,96,862 + "
                            "31,056 at Q2 FY2026-27), so the form's own roll-forward fails and the share's "
                            "denominator would count repudiations twice"),
    ("Raheja QBE", "NL-37"): ("FY2024-25 Q4 health block: 'Claims reported during the period' is printed as 0 "
                              "beside 5,322 booked and 41 reopened; the roll-forward fails"),
}
NL_FORMS = ("NL-37", "NL-39")
OK_RESULTS = ("pass", "not checkable", "no match (informational)")


def _block_key(row: dict) -> tuple:
    return (row["insurer"], row["period"], row["form"], row["line"],
            row.get("unit"), row.get("period_basis"), row.get("page"), row.get("block"))


def _checks(recs: list[dict], key: tuple) -> list[dict]:
    return [{"check": r["check"], "result": r["result"]}
            for r in recs if _block_key(r) == key]


def _status(checks: list[dict]) -> str:
    if not checks:
        return "no total printed to check against"
    bad = [c["check"] for c in checks if not c["result"].startswith(OK_RESULTS)]
    return "all total checks pass" if not bad else "a total check fails: " + "; ".join(bad)


def _pick_block(values: list[dict], form: str) -> tuple | None:
    """Latest period; year-to-date preferred over 'not printed' over quarter.

    A block whose period label is ambiguous (two blocks on one page given the
    same label) is never used.
    """
    pref = {"year-to-date": 0, "not printed": 1, None: 1, "quarter": 2}
    keys = {_block_key(v) for v in values
            if v["form"] == form and v["line"] == "Health" and v.get("unit") == "count"
            and v.get("period_basis") != "ambiguous"}
    if not keys:
        return None
    latest = max(k[1] for k in keys)
    return min((k for k in keys if k[1] == latest), key=lambda k: (pref.get(k[5], 1), k[6] or 0))


def _value(values: list[dict], key: tuple, *, metric_key: str | None = None,
           printed: str | None = None) -> dict | None:
    for v in values:
        if _block_key(v) != key:
            continue
        if metric_key is not None and v.get("metric_key") == metric_key:
            return v
        if printed is not None and v.get("metric_as_printed") == printed:
            return v
    return None


def _num(v: dict | None) -> int | None:
    return None if v is None or v.get("value") is None else int(round(v["value"]))


def _share(k: int, n: int) -> dict:
    lo, hi = wilson(k, n) or (None, None)
    return {"value": round(k / n, 4), "k": k, "n": n,
            "ci95": [round(lo, 4), round(hi, 4)] if lo is not None else None}


def _inr(n: int) -> str:
    """Indian digit grouping for counts: 23,80,796."""
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ",".join([head, *groups, tail]) if head else ",".join([*groups, tail])


def _pct(k: int, n: int) -> str:
    """One decimal, but never "100.0%" or "0.0%" for a share that is not exact."""
    text = f"{k / n:.1%}"
    if text == "100.0%" and k < n:
        return ">99.9%"
    if text == "0.0%" and k > 0:
        return "<0.1%"
    return text


def _figure(name: str, key: tuple, share: dict, recs: list[dict], *, file: str,
            **extra) -> dict:
    checks = _checks(recs, key)
    extra["display"] = f"{_pct(share['k'], share['n'])} ({_inr(share['k'])} of {_inr(share['n'])})"
    extra["file"] = file
    insurer, period, form, line, unit, basis, page, block = key
    if form.startswith("CIO"):
        basis = "financial year"
    return {"figure": name, **share, **extra, "form": form, "period": period,
            "period_basis": basis or "not printed", "page": page, "block": block, "line": line,
            "unit": unit, "checks": checks, "check_status": _status(checks)}


def _nl37(values, recs, key) -> dict | None:
    settled = _num(_value(values, key, metric_key="settled")) \
        or _num(_value(values, key, metric_key="paid"))
    rep = _num(_value(values, key, metric_key="repudiated"))
    if not settled or rep is None:
        return None
    closed = _value(values, key, metric_key="other_adj_repudiated")
    other = ({"count": _num(closed), "label_as_printed": closed["metric_as_printed"]}
             if closed and _num(closed) else None)
    return _figure("repudiated_share", key, _share(rep, settled + rep), recs,
                   file=_value(values, key, metric_key="repudiated")["file"],
                   settled=settled, repudiated=rep, other_closures=other,
                   definition="claims repudiated / (claims settled + repudiated)")


def _nl39(values, recs, key) -> dict | None:
    within = _num(_value(values, key, printed="No. of claims paid: upto 1 month"))
    total = _num(_value(values, key, printed="Total No. of claims paid"))
    if within is None or not total:
        return None
    return _figure("paid_within_1_month", key, _share(within, total), recs,
                   file=_value(values, key, printed="Total No. of claims paid")["file"],
                   definition="claims paid within 1 month / claims paid")


def _cio(values, recs) -> dict[str, dict]:
    out = {}
    by_ins = defaultdict(dict)
    for v in values:
        if v["form"] == "CIO Statement H3" and v["metric_as_printed"] in (
                "Awards fvg complainant", "Awards fvg ins.co."):
            by_ins[v["insurer"]][v["metric_as_printed"]] = v
    for insurer, m in by_ins.items():
        fav, against = m.get("Awards fvg complainant"), m.get("Awards fvg ins.co.")
        if not fav or not against or not (_num(fav) + _num(against)):
            continue
        key = _block_key(fav)
        out[insurer] = _figure(
            "ombudsman_awards_for_complainant", key,
            _share(_num(fav), _num(fav) + _num(against)), recs, file=fav["file"],
            company_as_printed=fav.get("company_as_printed"),
            definition="Ombudsman awards for the complainant / all awards (health)")
    return out


def derive(disclosures: dict) -> dict[str, dict]:
    """Per insurer: ``{"figures": [...], "held_back": [...]}``."""
    values, recs = disclosures.get("values", []), disclosures.get("reconciliations", [])
    by_insurer = defaultdict(list)
    for v in values:
        by_insurer[v["insurer"]].append(v)
    out: dict[str, dict] = defaultdict(lambda: {"figures": [], "held_back": []})
    for insurer, vals in by_insurer.items():
        for form, fn in (("NL-37", _nl37), ("NL-39", _nl39)):
            key = _pick_block(vals, form)
            fig = fn(vals, recs, key) if key else None
            if fig is None:
                continue
            reason = HELD_BACK.get(insurer) or HELD_BACK_FORMS.get((insurer, form))
            if reason:
                out[insurer]["held_back"].append({"figure": fig["figure"], "form": form, "reason": reason})
            else:
                out[insurer]["figures"].append(fig)
    for insurer, fig in _cio(values, recs).items():
        out[insurer]["figures"].append(fig)
    return dict(out)
