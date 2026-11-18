"""The explainer's tools: the only source of facts in a reply.

Each tool returns a ``ToolResult``: its data (JSON-ready), the citations it
produced, and the ``Facts`` it makes available to the reply in this turn.
The offline router and the model's tool-use loop call the same functions, so
the two paths cannot disagree about what a policy says.

What counts as a fact a tool produced:

* ``get_field``: the figures in its sentence (``fields.get_field``);
* ``search_clauses`` / ``get_clause``: every figure inside the clause text
  returned, since the reply may restate what a clause says. The clause is
  shown beside the reply, so a reader can check;
* ``define``: the figures in IRDAI's definition ("45 days", "48 months");
* ``run_scenario``: every rupee figure the engine computed, and the inputs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ..appeal.factlock import extract
from ..schemas.policy_spec import PolicySpec
from . import definitions, fields, library
from .lock import PERCENT, PERIOD, SECTION, UIN, Facts, _num, _section


@dataclass
class ToolResult:
    tool: str
    args: dict
    ok: bool
    data: dict
    facts: Facts = field(default_factory=Facts)
    citations: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"tool": self.tool, "args": self.args, "ok": self.ok, "data": self.data,
                "facts": self.facts.as_dict(), "citations": self.citations}


def facts_in(text: str) -> Facts:
    """Every checkable figure in a piece of source text (clause, definition, question)."""
    f = Facts()
    for m in PERIOD.finditer(text):
        n = _num(m["n"])
        if n is not None:
            f.periods.add((n, m["u"].lower()))
    for m in PERCENT.finditer(text):
        f.percents.add(Decimal(m["n"]))
    for m in SECTION.finditer(text):
        f.sections.add(_section(m["id"] or m["excl"]))
    for m in UIN.finditer(text):
        f.uins.add(m.group(0))
    for mention in extract(text):
        if mention.kind == "amount":
            f.amounts.add(Decimal(mention.normalised))
        elif mention.kind == "date" and not mention.normalised.startswith("invalid"):
            f.dates.add(mention.normalised)
    return f


#: Keys in an engine result whose numbers are rupees.
MONEY_KEYS = frozenset({"bill", "policy_pays", "you_pay", "amount", "running_total",
                        "p_lo", "p_hi", "room_rate_per_day", "sum_insured", "bonus",
                        "already_paid_this_year", "available_before", "available_after",
                        "eligible_room_per_day"})


def facts_in_result(obj, key: str | None = None) -> Facts:
    """Every rupee figure and every dated sentence in an engine result.

    Amounts are allowed both exact and rounded to the rupee, since a reply
    that says "₹1,48,275" for 148274.6 is stating the engine's figure."""
    f = Facts()
    if isinstance(obj, dict):
        for k, v in obj.items():
            f = f | facts_in_result(v, k)
    elif isinstance(obj, list | tuple):
        for v in obj:
            f = f | facts_in_result(v, key)
    elif isinstance(obj, bool) or obj is None:
        pass
    elif isinstance(obj, int | float | Decimal) and key in MONEY_KEYS:
        d = Decimal(str(obj))
        f.amounts |= {d, d.quantize(Decimal("1"))}
    elif isinstance(obj, str):
        f = f | facts_in(obj)
        if key == "clause_id" and obj:
            f.sections.add(_section(obj))
    return f


def _clause_facts(spec: PolicySpec, clause: library.Clause) -> Facts:
    f = facts_in(clause.text)
    if clause.heading:
        f.sections.add(_section(clause.heading))
    return f


def _cite(spec: PolicySpec, clause: library.Clause, quote: str | None = None) -> dict:
    return {"doc_id": spec.doc_id, "product_name": spec.product_name,
            "clause_id": clause.clause_id, "section": clause.heading,
            "page": clause.page, "quote": quote or clause.text}


def get_field(spec: PolicySpec, key: str) -> ToolResult:
    if key not in fields.BY_KEY:
        return ToolResult("get_field", {"key": key}, False,
                          {"error": f"unknown field; one of {sorted(fields.BY_KEY)}"})
    a = fields.get_field(spec, key)
    return ToolResult("get_field", {"key": key}, True, a.as_dict(), a.facts, a.citations)


#: How much of a query a clause must match to count as an answer (see
#: ``search_clauses``). Provisional; the A1 evaluation reports abstention
#: precision and recall at this setting and chooses it on the dev split.
MIN_QUERY_COVERAGE = 0.5
#: ... and at least this many of its words (fewer only for a shorter query):
#: "space travel" must not be answered by a clause that mentions travel.
MIN_MATCHED_WORDS = 2
#: Words every health wording uses. They still rank clauses, but matching them
#: proves nothing, so the abstention rule ignores them ("pet insurance claim").
GENERIC = frozenset({"insurance", "claim", "cover", "covered", "coverage", "benefit",
                     "expense", "treatment", "medical", "hospital", "plan", "charge",
                     "cost", "pay", "paid", "payable", "amount"})


def search_clauses(spec: PolicySpec, query: str, k: int = 3) -> ToolResult:
    """BM25 over this policy's clauses. ``found`` is False when nothing matches
    at least ``MIN_QUERY_COVERAGE`` of the query's words and ``MIN_MATCHED_WORDS``
    of them: the abstention rule."""
    pol = library.policy(spec.doc_id)
    if pol is None:
        return ToolResult("search_clauses", {"query": query}, False,
                          {"error": "this policy's clauses are not in the library"})
    words = library.tokens(query)
    q = set(words) - GENERIC or set(words)
    hits = pol.search(query, k=k)
    kept = []
    for h in hits:
        have = set(library.tokens(f"{h.clause.heading or ''} {h.clause.text}"))
        joined = {a + b for a, b in zip(words, words[1:], strict=False)}
        matched = (q & have) | {j for j in joined if j in have}
        coverage = len(matched) / max(1, len(q))
        if coverage >= MIN_QUERY_COVERAGE and len(matched) >= min(MIN_MATCHED_WORDS, len(q)):
            kept.append((h, round(coverage, 2)))
    facts = Facts()
    cites = []
    for h, _ in kept:
        facts = facts | _clause_facts(spec, h.clause)
        cites.append(_cite(spec, h.clause))
    return ToolResult("search_clauses", {"query": query}, True, {
        "found": bool(kept),
        "clauses": [{**h.clause.as_dict(), "score": h.score, "query_coverage": c}
                    for h, c in kept]}, facts, cites)


def get_clause(spec: PolicySpec, clause_id: str) -> ToolResult:
    pol = library.policy(spec.doc_id)
    clause = pol.get(clause_id) if pol else None
    if clause is None:
        return ToolResult("get_clause", {"clause_id": clause_id}, False,
                          {"error": "no such clause in this policy"})
    return ToolResult("get_clause", {"clause_id": clause_id}, True, clause.as_dict(),
                      _clause_facts(spec, clause), [_cite(spec, clause)])


def define(term: str, *, exact: bool = False) -> ToolResult:
    hit = definitions.define(term, exact=exact)
    if hit is None:
        return ToolResult("define", {"term": term}, True, {
            "found": False,
            "note": "not one of the 46 terms IRDAI standardises; the policy's own "
                    "definitions section may define it"})
    d = definitions.as_dict(hit)
    cite = {"source": d["source"], "url": d["url"], "page": hit.page,
            "section": f"Chapter I, definition {hit.number}", "quote": hit.text,
            "amended_by": hit.amended_by}
    return ToolResult("define", {"term": term}, True, {"found": True, **d},
                      facts_in(hit.text), [cite])


def run_scenario(spec: PolicySpec, *, procedure_cost: Decimal, sum_insured: Decimal,
                 days: int = 4, room_rate: Decimal | None = None,
                 admission_date: date | None = None, city_tier: str = "tier1",
                 procedure_name: str = "Planned procedure") -> ToolResult:
    """The engine, through A2's personal estimate, at a sum insured the user states.

    A wording's own sum insured is an assumption, so this tool refuses to run
    without one from the user.
    """
    from ..personal.estimate import Admission, NeedInput, estimate
    from ..personal.policy import PersonalPolicy, from_user

    args = {"procedure_cost": str(procedure_cost), "sum_insured": str(sum_insured),
            "days": days, "room_rate": None if room_rate is None else str(room_rate),
            "city_tier": city_tier}
    pp = PersonalPolicy(spec=spec, sum_insured=from_user(sum_insured))
    adm = Admission(
        admission_date=admission_date or date.today(), procedure_name=procedure_name,
        procedure_cost=procedure_cost, days=days, city_tier=city_tier,
        room_rates=None if room_rate is None else (("Your room", room_rate),))
    try:
        result = estimate(pp, adm)
    except NeedInput as need:
        return ToolResult("run_scenario", args, False, {"need": str(need)})
    facts = Facts(amounts={procedure_cost, sum_insured}, periods={(Decimal(days), "day")})
    if room_rate is not None:
        facts.amounts.add(room_rate)
    facts = facts | facts_in_result(result)
    if spec.uin:
        facts.uins.add(spec.uin)
    return ToolResult("run_scenario", args, True, result, facts)
