"""Which of a policy's exclusions a claim falls under.

The engine's stage 1 used to check waiting periods only and never read
``PolicySpec.exclusions``. This module is the missing half.

An exclusion applies when two things are both true:

    1. the policy lists it (``spec.exclusions``), and
    2. the claim's facts trigger it.

Neither alone is enough. (1) without (2) is every ordinary claim. (2) without
(1) is an insurer denying on a ground the policy does not contain, which is
reported as a note and never repudiates.

**Where the trigger comes from.** Deterministic code, from two inputs only:

* the diagnosis text, matched against the whole-word phrases below; and
* ``ClaimInput.asserted_exclusions``, for exclusions that turn on a fact no
  diagnosis string can establish (was the admission *primarily* for
  evaluation? was the insured a *professional* in the sport?). The user, or
  the insurer's own letter, states those; nothing here infers them.

**What this module does not decide.**

* Excl01, Excl02 and Excl03 are waiting periods. ``spec.waiting_periods``
  carries their months and ``check_admissibility`` applies them. The wording
  parser marks every standard exclusion ``permanent=True``, so the reference
  table's ``kind`` is used here and that flag is ignored for standard codes.
* Excl14 (dietary supplements) removes a line, not the claim. It is applied
  at stage 2 to lines whose ``non_payable_reason`` names it.

**Conditional exclusions** (Excl06, Excl08, Excl15, and Excl18 where the
schedule carries a maternity benefit) contain their own carve-out. The engine
cannot see a BMI or a dioptre reading, so it applies the exclusion and says
what would lift it; ``ClaimInput.exclusion_exceptions`` lifts it.

The phrase lists are deliberately narrow. A missed exclusion over-states what
the policy pays and the user is told the estimate is an upper bound; a false
one tells a person their claim is not covered when it is. Bare "obesity" is
not a trigger for that reason: it appears as a comorbidity on claims that have
nothing to do with weight-loss surgery.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..reference.exclusions import BY_CODE
from ..schemas.claim import ClaimInput
from ..schemas.policy_spec import Exclusion, PolicySpec

LINE_LEVEL_CODES = frozenset({"Excl14"})
LINE_REASON_CODE = re.compile(r"^\s*(Excl\d{2})\b", re.IGNORECASE)


@dataclass(frozen=True)
class Rule:
    """How one standard exclusion is triggered."""

    code: str
    #: Whole-word phrases looked for in the diagnosis. Empty means the
    #: exclusion turns on a fact and can only be asserted.
    phrases: tuple[str, ...] = ()
    #: Phrases that defeat a match (the carve-out the wording names).
    unless_phrases: tuple[str, ...] = ()
    #: The carve-out in words, shown with the ground. Its presence marks the
    #: exclusion as conditional: ``exclusion_exceptions`` can lift it.
    unless: str | None = None
    #: Excl08 only: treatment needed as a direct result of an accident.
    lifted_by_accident: bool = False


RULES: dict[str, Rule] = {r.code: r for r in (
    Rule("Excl04"),
    Rule("Excl05", ("rest cure", "respite care", "custodial care")),
    Rule("Excl06",
         ("bariatric", "weight loss surgery", "weight-loss surgery",
          "weight control", "sleeve gastrectomy", "gastric bypass",
          "gastric banding", "obesity surgery", "treatment of obesity"),
         unless="the wording's conditions are all met (typically BMI of 40 or "
                "more, or 35 or more with a listed comorbidity, on a doctor's "
                "advice, age 18 or above)"),
    Rule("Excl07", ("gender reassignment", "sex reassignment", "change of gender",
                    "change-of-gender", "sex change")),
    Rule("Excl08",
         ("cosmetic", "plastic surgery", "rhinoplasty", "liposuction",
          "abdominoplasty", "breast augmentation", "hair transplant"),
         unless="it is reconstruction following an accident, burns or cancer, "
                "or part of medically necessary treatment certified by the "
                "attending doctor",
         lifted_by_accident=True),
    Rule("Excl09"),
    Rule("Excl10"),
    Rule("Excl11"),
    Rule("Excl12", ("alcoholism", "alcohol dependence", "alcohol withdrawal",
                    "alcoholic", "drug abuse", "substance abuse", "de-addiction",
                    "deaddiction", "drug dependence")),
    Rule("Excl13", ("naturopathy", "nature cure", "health hydro", "spa")),
    Rule("Excl14"),
    Rule("Excl15", ("refractive error", "lasik", "myopia correction"),
         unless="the refractive error is 7.5 dioptres or more"),
    Rule("Excl16"),
    Rule("Excl17", ("infertility", "sterility", "ivf", "in vitro fertilisation",
                    "in vitro fertilization", "in-vitro fertilisation",
                    "assisted reproduction", "sterilisation", "sterilization",
                    "tubectomy", "vasectomy", "surrogacy", "iui")),
    Rule("Excl18",
         ("maternity", "delivery", "caesarean", "cesarean", "childbirth", "lscs",
          "termination of pregnancy"),
         unless_phrases=("ectopic",),
         unless="the policy schedule carries a maternity benefit"),
)}


@dataclass(frozen=True)
class Hit:
    """One exclusion that applies to the claim."""

    code: str | None
    title: str
    #: The phrase found in the diagnosis, or None when the fact was asserted.
    matched: str | None
    clause_id: str | None
    page: int | None
    unless: str | None = None

    @property
    def ground(self) -> str:
        """One line for ``Adjudication.repudiation_grounds``.

        Starts with the code, like the waiting-period grounds, so a reader and
        the gate can tell which standard exclusion fired.
        """
        head = f"{self.code}: {self.title}" if self.code else f"Exclusion: {self.title}"
        why = (f"diagnosis matches '{self.matched}'" if self.matched
               else "stated as a fact of this claim")
        cite = _cite(self.clause_id, self.page)
        tail = f" Excluded unless {self.unless}." if self.unless else ""
        return f"{head}; {why} ({cite}).{tail}"


def _cite(clause_id: str | None, page: int | None) -> str:
    if clause_id and page:
        return f"clause {clause_id}, page {page}"
    if page:
        return f"page {page}"
    return "clause not located in the parsed wording"


def _word_match(phrases: tuple[str, ...], text: str) -> str | None:
    for phrase in phrases:
        if re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", text):
            return phrase
    return None


def _evidence_for(spec: PolicySpec, index: int, exc: Exclusion
                  ) -> tuple[str | None, int | None]:
    """The clause and page for one exclusion.

    The wording parser writes one Evidence per exclusion with ``clause_id``
    equal to the code. Match on that first; fall back to position only when
    the lists are the same length, and to nothing otherwise. A wrong page is
    worse than no page.
    """
    evidence = spec.exclusions.evidence
    if exc.code:
        for ev in evidence:
            if ev.clause_id == exc.code:
                return ev.clause_id, ev.page
    if len(evidence) == len(spec.exclusions.value) and index < len(evidence):
        ev = evidence[index]
        return ev.clause_id or exc.code, ev.page
    return exc.code, None


def clause_of(spec: PolicySpec, code: str) -> tuple[str | None, int | None] | None:
    """(clause, page) of a standard exclusion the policy lists, else None."""
    for i, exc in enumerate(spec.exclusions.value):
        if exc.code == code:
            return _evidence_for(spec, i, exc)
    return None


def has_maternity_cover(spec: PolicySpec) -> bool:
    """A maternity waiting period means maternity is covered once it is served."""
    return any(wp.kind == "maternity" for wp in spec.waiting_periods.value)


def find_exclusions(spec: PolicySpec, claim: ClaimInput) -> tuple[list[Hit], list[str]]:
    """Exclusions that repudiate this claim, and notes about ones that do not.

    Returns ``(hits, notes)``. A hit repudiates. A note explains an exclusion
    that was raised but not applied: asserted against a policy that does not
    list it, or time-bound with no duration in the spec.
    """
    diagnosis = (claim.diagnosis or "").lower()
    asserted = {a.strip().lower() for a in claim.asserted_exclusions}
    lifted = {e.strip().lower() for e in claim.exclusion_exceptions}
    listed = spec.exclusions.value

    hits: list[Hit] = []
    notes: list[str] = []
    seen: set[str] = set()

    for i, exc in enumerate(listed):
        key = (exc.code or exc.title).lower()
        if key in seen:
            continue
        seen.add(key)

        if exc.code and exc.code in BY_CODE:
            if BY_CODE[exc.code].kind == "waiting_period":
                continue
            if exc.code in LINE_LEVEL_CODES:
                continue
            rule = RULES[exc.code]
            if exc.code == "Excl18" and has_maternity_cover(spec):
                continue
            is_asserted = exc.code.lower() in asserted
            matched = None
            if not is_asserted:
                if _word_match(rule.unless_phrases, diagnosis):
                    continue
                matched = _word_match(rule.phrases, diagnosis)
                if matched is None:
                    continue
            if exc.code.lower() in lifted:
                continue
            if rule.lifted_by_accident and claim.is_accident:
                continue
            clause, page = _evidence_for(spec, i, exc)
            hits.append(Hit(exc.code, BY_CODE[exc.code].title, matched, clause,
                            page, rule.unless))
            continue

        # A product-specific exclusion: its own title is the only trigger.
        title = exc.title.strip()
        is_asserted = title.lower() in asserted
        matched = None if is_asserted else _word_match((title.lower(),), diagnosis)
        if not is_asserted and matched is None:
            continue
        if title.lower() in lifted:
            continue
        clause, page = _evidence_for(spec, i, exc)
        if not exc.permanent:
            notes.append(
                f"the policy has a time-bound exclusion '{title}' "
                f"({_cite(clause, page)}) that matches this claim, but the "
                f"parsed policy carries no duration for it; it was not applied. "
                f"Check the wording.")
            continue
        hits.append(Hit(None, title, matched, clause, page))

    listed_keys = {(e.code or e.title).lower() for e in listed}
    for raw in claim.asserted_exclusions:
        key = raw.strip().lower()
        if key and key not in listed_keys:
            notes.append(
                f"{raw.strip()} was raised against this claim, but the parsed "
                f"policy does not list it; it was not applied. An insurer may "
                f"only rely on an exclusion the policy contains.")
    return hits, notes


def line_exclusion_code(reason: str | None) -> str | None:
    """The standard code a non-payable line's reason names, e.g. 'Excl14'."""
    if not reason:
        return None
    m = LINE_REASON_CODE.match(reason)
    if not m:
        return None
    return "Excl" + m.group(1)[-2:]
