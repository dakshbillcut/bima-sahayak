"""Four detectors for clauses that tend to produce disputes.

The premise is narrow and testable: some drafting choices make a wording harder
to apply consistently, and a claim decided under such a clause is more likely
to be contested and more likely to be overturned. The four detectors below are
the ones that can be computed from a wording alone, without annotation.

    D1  undefined terms          — used in an operative clause, absent from
                                   the Definitions section
    D2  discretionary language   — "at the sole discretion of the Company"
    D3  cross-reference depth    — clause chains three or more links long
    D4  exclusion conformance    — custom exclusions that duplicate or
                                   contradict the IRDAI standard set

**What these are not.** They are not a measure of whether a policy is *bad* for
a claimant. A policy can be tightly drafted and mean. They measure how much
room a clause leaves for two honest readers to disagree, which is a different
thing and the only one a parser can see.

Scope and attachment ambiguity are deliberately out of scope. Parsing those
properly needs a syntactic analysis this corpus does not support, and a bad
approximation of them would add noise that swamps the four signals here.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

# ------------------------------------------------------------------- D1

#: The Definitions section, in the forms Indian health wordings actually use.
DEFINITIONS_HEAD = re.compile(
    r"(?im)^\s*(?:\d+[.)\s]*)?(?:standard\s+)?definitions?\s*(?:[:.\-]|$)")

#: Where the definitions stop. Any of the usual next headings.
DEFINITIONS_END = re.compile(
    r"(?im)^\s*(?:\d+[.)\s]*)?(?:benefits?|coverage|scope\s+of\s+cover|"
    r"what\s+(?:is|we)\s+cover|exclusions?|general\s+conditions?|"
    r"claims?\s+procedure)\b")

#: A defined term as these documents introduce it: a Title-Case or quoted
#: phrase followed by "means" or "shall mean".
DEFINED_TERM = re.compile(
    r"""(?x)
    (?:^|\n)\s*
    # Definitions are numbered 1., 1), 2.1, 3.1.4, (a) or bulleted. The
    # single-level form was the only one accepted, so a wording numbering its
    # definitions "2.1 Hospital means ..." yielded zero defined terms -- and
    # with nothing defined, every repeated Title-Case phrase in the body
    # counted as undefined. 17 of 93 wordings were scored that way
    # (silent bug 20).
    (?:\d+(?:\.\d+)*[.)]?\s*|\([a-z0-9]+\)\s*|[-•]\s*)?
    ["'“]?
    (?P<term>[A-Z][A-Za-z]*(?:[\s/-][A-Za-z()][A-Za-z]*){0,5})
    ["'”]?
    \s*(?:\([^)]{0,40}\)\s*)?
    (?:means|shall\s+mean|refers?\s+to|is\s+defined\s+as)
    """)

#: A term *used* in the body. Title Case of two or more words is the drafting
#: convention for a defined term in these contracts, so a Title-Case phrase
#: that never appears in Definitions is the signal.
USED_TERM = re.compile(r"\b(?:[A-Z][a-z]{2,}\s){1,4}[A-Z][a-z]{2,}\b")

#: Title-Case phrases that are not defined terms and never should be.
D1_STOPWORDS = {
    "the company", "the insured", "the policy", "the schedule", "the insurer",
    "this policy", "the proposal", "the premium", "the sum", "in witness",
    "general conditions", "special conditions", "table of benefits",
    "customer information sheet", "insurance regulatory", "development authority",
    "government of india", "new delhi", "reserve bank", "insurance ombudsman",
    "policy schedule", "policy period", "terms and conditions",
    "insurance act", "consumer protection", "national health authority",
}

# ------------------------------------------------------------------- D2

#: Discretionary formulations. Each leaves the decision with the insurer in a
#: way a claimant cannot check, which is exactly what gets contested.
DISCRETION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("sole_discretion", re.compile(
        r"(?i)\bat\s+the\s+sole\s+(?:and\s+absolute\s+)?discretion\s+of\s+"
        r"(?:the\s+)?(?:company|insurer|us)")),
    ("company_determines", re.compile(
        r"(?i)\bas\s+(?:may\s+be\s+)?determined\s+by\s+(?:the\s+)?"
        r"(?:company|insurer|us)\b")),
    ("to_satisfaction", re.compile(
        r"(?i)\bto\s+the\s+satisfaction\s+of\s+(?:the\s+)?"
        r"(?:company|insurer|us)\b")),
    ("in_the_opinion", re.compile(
        r"(?i)\bin\s+the\s+(?:sole\s+)?opinion\s+of\s+(?:the\s+)?"
        r"(?:company|insurer|us|our\s+medical)")),
    ("deemed_by_company", re.compile(
        r"(?i)\b(?:deemed|considered)\s+(?:necessary\s+|appropriate\s+)?by\s+"
        r"(?:the\s+)?(?:company|insurer|us)\b")),
    ("company_may_at_its", re.compile(
        r"(?i)\b(?:company|insurer|we)\s+may,?\s+at\s+(?:its|our)\s+"
        r"(?:sole\s+)?(?:discretion|option)")),
]

# ------------------------------------------------------------------- D3

#: A clause number as these documents write it: 4, 4.1, 4.1.2, or 4(a).
CLAUSE_HEADING = re.compile(
    r"(?m)^\s*(?P<num>\d{1,2}(?:\.\d{1,2}){0,3})[.)]?\s+(?=[A-Z])")

#: A reference from one clause to another.
CLAUSE_REFERENCE = re.compile(
    r"(?i)\b(?:clause|section|article|paragraph|point|condition)s?\s+"
    r"(?:no\.?\s*)?(?P<num>\d{1,2}(?:\.\d{1,2}){0,3})")

# ------------------------------------------------------------------- D4

#: The eighteen standard exclusion codes, as the wording cites them.
EXCL_CODE = re.compile(r"(?i)\bexcl\s*0?(?P<n>1[0-8]|[1-9])\b")

#: Headings that introduce a custom (non-standard) exclusion list.
CUSTOM_EXCLUSION_HEAD = re.compile(
    r"(?im)^\s*(?:\d+[.)\s]*)?(?:specific|additional|permanent|other|"
    r"general)\s+exclusions?\b")


@dataclass
class WordingSignals:
    path: str
    chars: int = 0
    pages: int = 0

    # D1
    defined_terms: int = 0
    used_terms: int = 0
    undefined_terms: int = 0
    undefined_rate: float | None = None
    undefined_examples: list[str] = field(default_factory=list)
    has_definitions_section: bool = False

    # D2
    discretion_total: int = 0
    discretion_by_kind: dict = field(default_factory=dict)
    discretion_per_10k_chars: float | None = None
    discretion_examples: list[str] = field(default_factory=list)

    # D3
    clauses: int = 0
    references: int = 0
    max_reference_depth: int = 0
    deep_chains: int = 0
    deep_chain_examples: list[str] = field(default_factory=list)
    dangling_references: int = 0

    # D4
    standard_codes_cited: int = 0
    standard_codes_missing: int = 0
    custom_exclusion_blocks: int = 0
    duplicated_standard: list[str] = field(default_factory=list)

    error: str | None = None


def _definitions_span(text: str) -> tuple[int, int] | None:
    head = DEFINITIONS_HEAD.search(text)
    if head is None:
        return None
    end = DEFINITIONS_END.search(text, head.end())
    return head.end(), (end.start() if end else min(len(text), head.end() + 60_000))


def detect_d1(text: str) -> dict:
    """Terms used in the body that the Definitions section never defines."""
    span = _definitions_span(text)
    if span is None:
        return {"has_definitions_section": False, "defined": 0, "used": 0,
                "undefined": 0, "examples": []}

    definitions = text[span[0]: span[1]]
    body = text[: span[0]] + text[span[1]:]

    defined = {m.group("term").strip().lower()
               for m in DEFINED_TERM.finditer(definitions)}
    defined = {d for d in defined if len(d) > 3}

    used = Counter()
    for m in USED_TERM.finditer(body):
        phrase = " ".join(m.group(0).split()).lower()
        if phrase in D1_STOPWORDS or len(phrase) < 8:
            continue
        used[phrase] += 1

    # A term is undefined when neither it nor its head noun appears in the
    # Definitions section. The head-noun allowance stops "Pre Existing
    # Disease" counting as undefined when "Pre-existing Disease" is defined.
    def is_defined(phrase: str) -> bool:
        flat = re.sub(r"[\s\-]+", "", phrase)
        for d in defined:
            if re.sub(r"[\s\-]+", "", d) == flat or flat in re.sub(r"[\s\-]+", "", d):
                return True
        return False

    undefined = {p: n for p, n in used.items() if not is_defined(p)}
    # Only terms used more than once: a single Title-Case phrase is as likely
    # to be a heading or a proper noun as a term of art.
    repeated = {p: n for p, n in undefined.items() if n >= 2}
    return {
        "has_definitions_section": True,
        "defined": len(defined), "used": len(used),
        "undefined": len(repeated),
        "examples": [p for p, _ in sorted(repeated.items(),
                                          key=lambda kv: -kv[1])[:8]],
    }


def detect_d2(text: str) -> dict:
    by_kind: dict[str, int] = {}
    examples: list[str] = []
    total = 0
    for name, pattern in DISCRETION_PATTERNS:
        hits = list(pattern.finditer(text))
        if hits:
            by_kind[name] = len(hits)
            total += len(hits)
            if len(examples) < 5:
                m = hits[0]
                examples.append(" ".join(
                    text[max(0, m.start() - 60): m.end() + 60].split()))
    return {"total": total, "by_kind": by_kind, "examples": examples}


def detect_d3(text: str, max_depth: int = 8) -> dict:
    """Clause reference graph, and the chains three or more links long."""
    headings = list(CLAUSE_HEADING.finditer(text))
    if not headings:
        return {"clauses": 0, "references": 0, "max_depth": 0,
                "deep_chains": 0, "examples": [], "dangling": 0}

    bounds = []
    for i, m in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        bounds.append((m.group("num"), m.end(), end))

    graph: dict[str, set[str]] = defaultdict(set)
    known = {num for num, _, _ in bounds}
    references = dangling = 0
    for num, start, end in bounds:
        for ref in CLAUSE_REFERENCE.finditer(text[start:end]):
            target = ref.group("num")
            references += 1
            if target == num:
                continue
            if target in known:
                graph[num].add(target)
            else:
                dangling += 1

    # Longest chain from each clause, cycle-safe.
    best_depth = 0
    deep = 0
    examples: list[str] = []

    def walk(node: str, seen: tuple[str, ...]) -> int:
        nonlocal best_depth
        depth = len(seen)
        best_depth = max(best_depth, depth)
        if depth >= max_depth:
            return depth
        longest = depth
        for nxt in graph.get(node, ()):
            if nxt in seen:
                continue
            longest = max(longest, walk(nxt, (*seen, nxt)))
        return longest

    for num in known:
        length = walk(num, (num,))
        if length >= 3:
            deep += 1
            if len(examples) < 5:
                chain = [num, *sorted(graph.get(num, ()))[:2]]
                examples.append(" -> ".join(chain))

    return {"clauses": len(bounds), "references": references,
            "max_depth": best_depth, "deep_chains": deep,
            "examples": examples, "dangling": dangling}


def detect_d4(text: str, standard_titles: dict[str, str]) -> dict:
    """Custom exclusions that duplicate or contradict the IRDAI standard set."""
    cited = {f"Excl{int(m.group('n')):02d}" for m in EXCL_CODE.finditer(text)}
    blocks = len(list(CUSTOM_EXCLUSION_HEAD.finditer(text)))

    # A duplicate is a standard exclusion's subject re-stated in a custom
    # block without citing its code. The regulator's point in standardising
    # the wording is that it should appear once, in the prescribed words.
    duplicated = []
    lowered = text.lower()
    for code, title in standard_titles.items():
        if code in cited:
            continue
        key = title.lower().split("(")[0].strip()
        if len(key) > 8 and key in lowered:
            duplicated.append(f"{code}: {title[:60]}")

    return {"cited": len(cited), "missing": 18 - len(cited),
            "custom_blocks": blocks, "duplicated": duplicated[:8]}


def analyse(text: str, path: str, standard_titles: dict[str, str],
            pages: int = 0) -> WordingSignals:
    sig = WordingSignals(path=path, chars=len(text), pages=pages)
    try:
        d1 = detect_d1(text)
        sig.has_definitions_section = d1["has_definitions_section"]
        sig.defined_terms = d1["defined"]
        sig.used_terms = d1["used"]
        sig.undefined_terms = d1["undefined"]
        sig.undefined_rate = (d1["undefined"] / d1["used"]) if d1["used"] else None
        sig.undefined_examples = d1["examples"]

        d2 = detect_d2(text)
        sig.discretion_total = d2["total"]
        sig.discretion_by_kind = d2["by_kind"]
        sig.discretion_per_10k_chars = (
            d2["total"] / (len(text) / 10_000) if text else None)
        sig.discretion_examples = d2["examples"]

        d3 = detect_d3(text)
        sig.clauses = d3["clauses"]
        sig.references = d3["references"]
        sig.max_reference_depth = d3["max_depth"]
        sig.deep_chains = d3["deep_chains"]
        sig.deep_chain_examples = d3["examples"]
        sig.dangling_references = d3["dangling"]

        d4 = detect_d4(text, standard_titles)
        sig.standard_codes_cited = d4["cited"]
        sig.standard_codes_missing = d4["missing"]
        sig.custom_exclusion_blocks = d4["custom_blocks"]
        sig.duplicated_standard = d4["duplicated"]
    except Exception as err:  # noqa: BLE001 - one bad wording must not stop a sweep
        sig.error = f"{type(err).__name__}: {err}"
    return sig
