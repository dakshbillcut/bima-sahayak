"""W4: a dated porting checklist and timeline.

Every step says what it rests on. A step is either **from the policy's own
clause** (the window, the credits, the enhanced-sum-insured rule, each quoted
with its page by ``porting.terms``) or a **practical step** that states no rule
at all ("ask the new insurer for its forms"). No regulatory rule is stated
from memory: irdai.gov.in is not read (its robots.txt disallows all agents),
so anything a policy's clause does not say is left for the person to ask.

All dates come from ``porting_window``; nothing here is estimated.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date

from .credit import Window

CLAUSE, PRACTICAL = "from your policy's clause", "practical step"


@dataclass
class Step:
    when: str            # ISO date, or "now"
    what: str
    basis: str           # CLAUSE or PRACTICAL
    page: int | None = None
    quote: str | None = None
    status: str = ""     # "past", "today", "upcoming"

    def as_dict(self) -> dict:
        return asdict(self)


def _status(day: date, today: date) -> str:
    return "past" if day < today else "today" if day == today else "upcoming"


def checklist(window: Window | None, *, today: date, window_clause: dict | None = None,
              credits_clause: dict | None = None,
              enhanced_clause: dict | None = None) -> list[dict]:
    """Ordered steps. ``window`` is None when neither policy states a window."""
    steps = [Step("now", "Collect your current policy schedule, the last renewal notice and "
                         "any claim papers; the new insurer will ask for them.", PRACTICAL,
                  status="today")]
    if credits_clause and credits_clause.get("value"):
        steps.append(Step("now", "Your policy's portability clause lists what transfers: "
                                 + ", ".join(v.replace("_", " ") for v in credits_clause["value"])
                                 + ". Ask the new insurer to confirm each in writing.",
                          CLAUSE, credits_clause.get("page"), credits_clause.get("quote"),
                          status="today"))
    else:
        steps.append(Step("now", "Your policy's clause does not list which credits transfer; ask "
                                 "the new insurer in writing which waiting periods it will credit.",
                          PRACTICAL, status="today"))
    if enhanced_clause and enhanced_clause.get("value"):
        steps.append(Step("now", "If you raise the sum insured when you move, waiting periods "
                                 "start again on the increase, as the new policy's wording says.",
                          CLAUSE, enhanced_clause.get("page"), enhanced_clause.get("quote"),
                          status="today"))
    if window is None:
        steps.append(Step("now", "Neither policy states a porting window. Ask the new insurer for "
                                 "its deadline in writing before your renewal date.", PRACTICAL,
                          status="today"))
        return [s.as_dict() for s in steps]

    page = (window_clause or {}).get("page")
    quote = (window_clause or {}).get("quote")
    steps += [
        Step(window.opens.isoformat(), "Earliest day to apply to the new insurer for porting.",
             CLAUSE, page, quote, _status(window.opens, today)),
        Step(window.closes.isoformat(), "Last day to apply to the new insurer for porting.",
             CLAUSE, page, quote, _status(window.closes, today)),
        Step(window.renewal.isoformat(), "Your current policy's renewal date. Do not let it lapse "
                                         "before the new policy is issued: ask both insurers "
                                         "how they handle the gap.",
             PRACTICAL, status=_status(window.renewal, today)),
    ]
    if today > window.closes:
        steps.insert(2, Step("now", "The window in your policy's clause has closed for this "
                                    "renewal. Ask the new insurer whether it will still accept the "
                                    "application, or plan for the next renewal.", PRACTICAL,
                             status="today"))
    return [s.as_dict() for s in steps]
