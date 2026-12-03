"""``get_field``: what a parsed policy says about one thing, with its clause.

Each entry in ``CATALOGUE`` reads one part of a ``PolicySpec`` and renders a
sentence in English and Hindi. It returns the exact figures in that sentence
as ``Facts`` (the lock's allow-list) and the citations that survive
``library.Policy.locate``.

**"Not read" is not "not stated".** Most spec fields say "not stated in
document" when the regex extractor found nothing, and an extractor miss is not
proof the policy is silent. So a missing field is answered with "we could not
read this from the policy" plus a search query. The caller runs the query and
shows the clauses that come back. Only a search that finds nothing as well
produces "the policy does not say".

**The sum insured in a wording is an assumption.** A wording does not state a
customer's sum insured. Parsed wordings carry an assumed figure for the
engine (evidence ``assumption:...``). The explainer never presents it as the
policy's.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache

from ..personal.estimate import inr
from ..schemas.policy_spec import Limit, LimitBasis, PolicySpec
from . import library
from .lock import PERIOD, Facts


@dataclass
class Rendered:
    en: str
    hi: str
    value: object
    facts: Facts = field(default_factory=Facts)


@dataclass
class FieldAnswer:
    key: str
    label: str
    label_hi: str
    #: True when the spec holds a value; False means "not read", not "absent".
    read: bool
    en: str
    hi: str
    value: object
    facts: Facts
    citations: list[dict]
    #: Evidence the spec carries but the document does not contain verbatim.
    unverified_evidence: int
    search: str
    note: str | None = None

    def as_dict(self) -> dict:
        return {"key": self.key, "label": self.label, "label_hi": self.label_hi,
                "read": self.read, "en": self.en, "hi": self.hi,
                "value": self.value, "facts": self.facts.as_dict(),
                "citations": self.citations,
                "unverified_evidence": self.unverified_evidence,
                "search": self.search, "note": self.note}


# ---- rendering helpers --------------------------------------------------------

def _rs(x: Decimal) -> str:
    return f"₹{inr(x)}"


def _pct(x: Decimal) -> str:
    return f"{x.normalize():f}%"


_PER_EN = {"day": "per day", "event": "per event", "policy_year": "per policy year",
           "hospitalisation": "per hospitalisation"}
_PER_HI = {"day": "प्रति दिन", "event": "प्रति घटना", "policy_year": "प्रति पॉलिसी वर्ष",
           "hospitalisation": "प्रति अस्पताल में भर्ती"}


def _limit(lim: Limit) -> tuple[str, str, Facts] | None:
    per_en, per_hi = _PER_EN.get(lim.per, lim.per), _PER_HI.get(lim.per, lim.per)
    if lim.basis is LimitBasis.NO_LIMIT:
        return "no limit", "कोई सीमा नहीं", Facts()
    if lim.basis is LimitBasis.ABSOLUTE and lim.amount is not None:
        return (f"{_rs(lim.amount)} {per_en}", f"{_rs(lim.amount)} {per_hi}",
                Facts(amounts={lim.amount}))
    if lim.basis is LimitBasis.PCT_SUM_INSURED and lim.percent is not None:
        return (f"{_pct(lim.percent)} of the sum insured {per_en}",
                f"बीमा राशि का {_pct(lim.percent)} {per_hi}",
                Facts(percents={lim.percent}))
    if lim.basis is LimitBasis.PCT_CLAIM and lim.percent is not None:
        return (f"{_pct(lim.percent)} of the claim {per_en}",
                f"दावे का {_pct(lim.percent)} {per_hi}", Facts(percents={lim.percent}))
    return None


def _yes_no(flag: bool, what_en: str, what_hi: str) -> Rendered:
    if flag:
        return Rendered(f"Yes, {what_en} is covered.", f"हाँ, {what_hi} कवर है।", True)
    return Rendered(f"No, {what_en} is not covered.", f"नहीं, {what_hi} कवर नहीं है।", False)


# ---- one renderer per field ---------------------------------------------------

def _room(spec: PolicySpec) -> Rendered | None:
    rr = spec.room_rent
    if rr.normal_room.is_missing:
        return None
    got = _limit(rr.normal_room.value)
    if got is None:
        return None
    en, hi, facts = got
    if rr.normal_room.value.basis is LimitBasis.NO_LIMIT:
        en, hi = "There is no limit on room rent.", "कमरे के किराये पर कोई सीमा नहीं है।"
    else:
        en, hi = f"Room rent is covered up to {en}.", f"कमरे का किराया {hi} तक कवर है।"
    if not rr.room_category.is_missing and rr.room_category.value:
        en += f" Room category: {rr.room_category.value}."
        hi += f" कमरे की श्रेणी: {rr.room_category.value}।"
    prop = rr.proportionate_deduction_applies
    if not prop.is_missing and prop.value:
        en += (" If you stay in a costlier room, other charges are cut in the same "
               "proportion (proportionate deduction).")
        hi += (" महँगे कमरे में रहने पर दूसरे खर्च भी उसी अनुपात में काटे जाते हैं "
               "(आनुपातिक कटौती)।")
    return Rendered(en, hi, rr.normal_room.value.model_dump(mode="json"), facts)


def _icu(spec: PolicySpec) -> Rendered | None:
    f = spec.room_rent.icu
    if f.is_missing or (got := _limit(f.value)) is None:
        return None
    en, hi, facts = got
    if f.value.basis is LimitBasis.NO_LIMIT:
        return Rendered("There is no limit on ICU charges.",
                        "आईसीयू शुल्क पर कोई सीमा नहीं है।", f.value.model_dump(mode="json"))
    return Rendered(f"ICU charges are covered up to {en}.", f"आईसीयू शुल्क {hi} तक कवर है।",
                    f.value.model_dump(mode="json"), facts)


def _co_pay(spec: PolicySpec) -> Rendered | None:
    if spec.co_pay.is_missing:
        return None
    c = spec.co_pay.value
    p = _pct(c.percent)
    facts = Facts(percents={c.percent})
    if c.applies_when.startswith("age") and c.age_threshold:
        facts.periods.add((Decimal(c.age_threshold), "year"))
        en = (f"A co-payment of {p} applies if the insured person is aged "
              f"{c.age_threshold} years or more.")
        hi = f"बीमित व्यक्ति की उम्र {c.age_threshold} साल या अधिक होने पर {p} सह-भुगतान लगता है।"
    elif c.applies_when == "zone_mismatch":
        en = f"A co-payment of {p} applies if you are treated in a costlier zone than your policy's."
        hi = f"अपनी पॉलिसी से महँगे ज़ोन में इलाज कराने पर {p} सह-भुगतान लगता है।"
    elif c.applies_when == "voluntary":
        en = f"A voluntary co-payment of {p} applies (chosen when buying)."
        hi = f"{p} का स्वैच्छिक सह-भुगतान लगता है (खरीदते समय चुना गया)।"
    else:
        en = f"A co-payment of {p} applies to every claim: you pay {p} of the admissible amount."
        hi = f"हर दावे पर {p} सह-भुगतान लगता है: स्वीकार्य राशि का {p} आप देते हैं।"
    return Rendered(en, hi, c.model_dump(mode="json"), facts)


def _deductible(spec: PolicySpec) -> Rendered | None:
    if spec.deductible.is_missing:
        return None
    a = spec.deductible.value.amount
    return Rendered(f"A deductible of {_rs(a)} applies: the insurer pays only above it.",
                    f"{_rs(a)} की कटौती योग्य राशि लागू है: बीमा कंपनी इससे ऊपर ही भुगतान करती है।",
                    str(a), Facts(amounts={a}))


_WAIT_LABEL = {
    "initial": ("initial waiting period (illness, not accidents)",
                "शुरुआती प्रतीक्षा अवधि (बीमारी के लिए, दुर्घटना के लिए नहीं)"),
    "ped": ("waiting period for pre-existing diseases", "पहले से मौजूद बीमारियों की प्रतीक्षा अवधि"),
    "specific_disease": ("waiting period for specified diseases and procedures",
                         "विशेष बीमारियों और प्रक्रियाओं की प्रतीक्षा अवधि"),
    "maternity": ("maternity waiting period", "मातृत्व प्रतीक्षा अवधि"),
}


def _wait(kind: str) -> Callable[[PolicySpec], Rendered | None]:
    def render(spec: PolicySpec) -> Rendered | None:
        rows = [w for w in (spec.waiting_periods.value or []) if w.kind == kind]
        if not rows:
            return None
        w = max(rows, key=lambda r: r.months)
        label_en, label_hi = _WAIT_LABEL[kind]
        unit_en = "days" if kind == "initial" and w.months == 1 else "months"
        n = 30 if unit_en == "days" else w.months
        facts = Facts(periods={(Decimal(w.months), "month")})
        if unit_en == "days":
            facts.periods.add((Decimal(30), "day"))
        unit_hi = "दिन" if unit_en == "days" else "महीने"
        en = f"The {label_en} is {n} {unit_en}."
        hi = f"{label_hi} {n} {unit_hi} है।"
        if w.applies_to:
            names = ", ".join(w.applies_to[:12])
            en += f" It applies to: {names}."
            hi += f" यह इन पर लागू है: {names}।"
        return Rendered(en, hi, w.model_dump(mode="json"), facts)
    return render


def _days(attr: str, en_what: str, hi_what: str) -> Callable[[PolicySpec], Rendered | None]:
    def render(spec: PolicySpec) -> Rendered | None:
        f = getattr(spec, attr)
        if f.is_missing:
            return None
        n = f.value
        return Rendered(f"{en_what} are covered for {n} days.",
                        f"{hi_what} {n} दिनों तक कवर हैं।", n,
                        Facts(periods={(Decimal(n), "day")}))
    return render


def _flag(attr: str, en_what: str, hi_what: str) -> Callable[[PolicySpec], Rendered | None]:
    def render(spec: PolicySpec) -> Rendered | None:
        f = getattr(spec, attr)
        if f.is_missing:
            return None
        return _yes_no(bool(f.value), en_what, hi_what)
    return render


def _bonus(spec: PolicySpec) -> Rendered | None:
    f = spec.cumulative_bonus_rate_pct
    if f.is_missing:
        return None
    r = f.value
    return Rendered(
        f"A cumulative bonus of {_pct(r)} of the sum insured is added for each claim-free year "
        f"(up to the policy's cap).",
        f"हर दावा-मुक्त वर्ष के लिए बीमा राशि का {_pct(r)} संचयी बोनस जुड़ता है (पॉलिसी की सीमा तक)।",
        str(r), Facts(percents={r}))


def _ambulance(spec: PolicySpec) -> Rendered | None:
    f = spec.ambulance_benefit
    if f.is_missing or (got := _limit(f.value)) is None:
        return None
    en, hi, facts = got
    return Rendered(f"Road ambulance is covered up to {en}.", f"सड़क एम्बुलेंस {hi} तक कवर है।",
                    f.value.model_dump(mode="json"), facts)


def _sub_limits(spec: PolicySpec) -> Rendered | None:
    rows = spec.sub_limits.value or []
    if spec.sub_limits.is_missing or not rows:
        return None
    parts_en, parts_hi, facts = [], [], Facts()
    for s in rows[:10]:
        got = _limit(s.limit)
        if got is None:
            continue
        parts_en.append(f"{s.name}: {got[0]}")
        parts_hi.append(f"{s.name}: {got[1]}")
        facts = facts | got[2]
    if not parts_en:
        return None
    return Rendered("Sub-limits: " + "; ".join(parts_en) + ".",
                    "उप-सीमाएँ: " + "; ".join(parts_hi) + "।",
                    [s.model_dump(mode="json") for s in rows], facts)


def _exclusions(spec: PolicySpec) -> Rendered | None:
    rows = [e for e in (spec.exclusions.value or []) if e.code]
    if spec.exclusions.is_missing or not rows:
        return None
    names = "; ".join(f"{e.code} {e.title}" for e in rows)
    facts = Facts(sections={e.code for e in rows})
    # IRDAI's own titles carry periods ("Excl03 30-day waiting period"). They are
    # the regulator's fixed wording, so the periods in them are allowed, and only those.
    for e in rows:
        for m in PERIOD.finditer(e.title):
            facts.periods.add((Decimal(m["n"]), m["u"].lower()))
    return Rendered(f"The policy lists these IRDAI standard exclusions: {names}.",
                    f"पॉलिसी में ये IRDAI मानक अपवाद हैं: {names}।",
                    [e.code for e in rows], facts)


def _hours(attr: str, en_what: str, hi_what: str, unit: str = "hour"
           ) -> Callable[[PolicySpec], Rendered | None]:
    def render(spec: PolicySpec) -> Rendered | None:
        f = getattr(spec.claims_procedure, attr)
        if f.is_missing:
            return None
        n = f.value
        word_en, word_hi = ("hours", "घंटे") if unit == "hour" else ("days", "दिन")
        return Rendered(f"{en_what} within {n} {word_en}.", f"{hi_what} {n} {word_hi} के भीतर।",
                        n, Facts(periods={(Decimal(n), unit)}))
    return render


def _sum_insured(spec: PolicySpec) -> Rendered | None:
    f = spec.sum_insured
    if f.is_missing:
        return None
    if any(e.doc_id.startswith("assumption:") for e in f.evidence) or f.confidence == 0.0:
        return None          # an assumption made for the engine, not the policy's figure
    a = f.value.amount
    return Rendered(f"The sum insured stated is {_rs(a)}.", f"बताई गई बीमा राशि {_rs(a)} है।",
                    str(a), Facts(amounts={a}))


@dataclass(frozen=True)
class Entry:
    key: str
    label: str
    label_hi: str
    #: Dotted path(s) into the spec whose evidence is cited.
    paths: tuple[str, ...]
    render: Callable[[PolicySpec], Rendered | None]
    #: BM25 query for the clauses, used when the field was not read.
    search: str
    note: str | None = None


CATALOGUE: tuple[Entry, ...] = (
    Entry("room_rent", "Room rent limit", "कमरे के किराये की सीमा",
          ("room_rent.normal_room", "room_rent.room_category",
           "room_rent.proportionate_deduction_applies"), _room,
          "room rent room charges limit per day single private room category proportionate"),
    Entry("icu", "ICU limit", "आईसीयू सीमा", ("room_rent.icu",), _icu,
          "ICU intensive care unit charges limit per day"),
    Entry("co_pay", "Co-payment", "सह-भुगतान", ("co_pay",), _co_pay,
          "co-payment copayment percentage admissible claim"),
    Entry("deductible", "Deductible", "कटौती योग्य राशि", ("deductible",), _deductible,
          "deductible aggregate deductible amount"),
    Entry("waiting_initial", "Initial waiting period", "शुरुआती प्रतीक्षा अवधि",
          ("waiting_periods",), _wait("initial"),
          "first 30 days waiting period initial accident Excl03"),
    Entry("waiting_ped", "Pre-existing disease waiting period",
          "पहले से मौजूद बीमारी की प्रतीक्षा अवधि", ("waiting_periods",), _wait("ped"),
          "pre-existing diseases waiting period months continuous coverage Excl01"),
    Entry("waiting_specific", "Specified disease waiting period",
          "विशेष बीमारी की प्रतीक्षा अवधि", ("waiting_periods",), _wait("specific_disease"),
          "specified disease procedure waiting period months Excl02"),
    Entry("waiting_maternity", "Maternity waiting period", "मातृत्व प्रतीक्षा अवधि",
          ("waiting_periods",), _wait("maternity"),
          "maternity childbirth delivery waiting period months"),
    Entry("pre_hospitalisation", "Pre-hospitalisation", "अस्पताल में भर्ती से पहले",
          ("pre_hospitalisation_days",),
          _days("pre_hospitalisation_days", "Medical expenses before admission",
                "भर्ती से पहले के चिकित्सा खर्च"),
          "pre-hospitalisation medical expenses days prior admission"),
    Entry("post_hospitalisation", "Post-hospitalisation", "अस्पताल से छुट्टी के बाद",
          ("post_hospitalisation_days",),
          _days("post_hospitalisation_days", "Medical expenses after discharge",
                "छुट्टी के बाद के चिकित्सा खर्च"),
          "post-hospitalisation medical expenses days after discharge"),
    Entry("day_care", "Day care treatment", "डे केयर उपचार", ("day_care_covered",),
          _flag("day_care_covered", "day care treatment", "डे केयर उपचार"),
          "day care treatment procedures less than 24 hours"),
    Entry("ayush", "AYUSH treatment", "आयुष उपचार", ("ayush_covered",),
          _flag("ayush_covered", "AYUSH treatment (Ayurveda, Yoga, Unani, Siddha, Homeopathy)",
                "आयुष उपचार (आयुर्वेद, योग, यूनानी, सिद्ध, होम्योपैथी)"),
          "AYUSH ayurveda unani siddha homeopathy treatment"),
    Entry("domiciliary", "Treatment at home", "घर पर उपचार", ("domiciliary_covered",),
          _flag("domiciliary_covered", "treatment at home (domiciliary hospitalisation)",
                "घर पर उपचार (डोमिसिलियरी हॉस्पिटलाइज़ेशन)"),
          "domiciliary hospitalisation treatment at home"),
    Entry("restoration", "Restoration of sum insured", "बीमा राशि की बहाली",
          ("restoration_available",),
          _flag("restoration_available", "restoration of the sum insured",
                "बीमा राशि की बहाली"),
          "restoration recharge reinstatement of sum insured exhausted"),
    Entry("cumulative_bonus", "Cumulative bonus", "संचयी बोनस",
          ("cumulative_bonus_rate_pct",), _bonus,
          "cumulative bonus claim free year increase sum insured"),
    Entry("ambulance", "Ambulance", "एम्बुलेंस", ("ambulance_benefit",), _ambulance,
          "road ambulance charges emergency transport"),
    Entry("sub_limits", "Sub-limits", "उप-सीमाएँ", ("sub_limits",), _sub_limits,
          "sub-limit cataract limit per eye procedure maximum"),
    Entry("exclusions", "Exclusions", "अपवाद", ("exclusions",), _exclusions,
          "exclusions not covered excluded"),
    Entry("cashless_preauth", "Cashless pre-authorisation", "कैशलेस पूर्व-अनुमति",
          ("claims_procedure.cashless_preauth_hours",),
          _hours("cashless_preauth_hours", "Ask for cashless pre-authorisation",
                 "कैशलेस पूर्व-अनुमति माँगें"),
          "cashless pre-authorisation request network hospital hours before"),
    Entry("emergency_intimation", "Telling the insurer (emergency)",
          "बीमा कंपनी को सूचना (आपातकाल)", ("claims_procedure.emergency_intimation_hours",),
          _hours("emergency_intimation_hours", "Tell the insurer after an emergency admission",
                 "आपातकालीन भर्ती के बाद बीमा कंपनी को सूचित करें"),
          "intimation emergency hospitalisation notify within hours"),
    Entry("planned_intimation", "Telling the insurer (planned)",
          "बीमा कंपनी को सूचना (नियोजित)", ("claims_procedure.planned_intimation_hours",),
          _hours("planned_intimation_hours", "Tell the insurer before a planned admission",
                 "नियोजित भर्ती से पहले बीमा कंपनी को सूचित करें"),
          "intimation planned hospitalisation prior notify hours before admission"),
    Entry("document_submission", "Submitting claim documents", "दावे के दस्तावेज़ जमा करना",
          ("claims_procedure.document_submission_days",),
          _hours("document_submission_days", "Submit the claim documents",
                 "दावे के दस्तावेज़ जमा करें", unit="day"),
          "submit claim documents within days of discharge reimbursement"),
    Entry("sum_insured", "Sum insured", "बीमा राशि", ("sum_insured",), _sum_insured,
          "sum insured options", note=(
              "The sum insured is chosen when you buy and printed on your policy schedule; "
              "the wording does not state yours.")),
)

BY_KEY = {e.key: e for e in CATALOGUE}


def _sourced(spec: PolicySpec, path: str):
    obj = spec
    for part in path.split("."):
        obj = getattr(obj, part)
    return obj


@lru_cache(maxsize=256)
def _uploaded(doc_id: str) -> bool:
    """Not a parsed library policy: a wording the user uploaded."""
    from ..personal.policy import load_spec
    return load_spec(doc_id) is None


def citations_for(spec: PolicySpec, paths: tuple[str, ...]) -> tuple[list[dict], int]:
    """Evidence that the document really contains, as clause citations.

    A wording the user uploaded has no clause library: its evidence was read
    from the uploaded PDF itself, so it is cited by page and quote, with
    ``located`` False (no clause heading checked) (3 Dec 2026, the site's
    evidence panel)."""
    pol = library.policy(spec.doc_id)
    out, seen, unverified = [], set(), 0
    for path in paths:
        f = _sourced(spec, path)
        if f is None or f.is_missing:
            continue
        for ev in f.evidence:
            if pol is None and ev.doc_id == spec.doc_id and ev.quote.strip() and ev.page                     and _uploaded(spec.doc_id):
                key = (ev.page, ev.quote.strip())
                if key not in seen:
                    seen.add(key)
                    out.append({"doc_id": spec.doc_id, "product_name": spec.product_name,
                                "clause_id": ev.clause_id, "section": None, "page": ev.page,
                                "quote": ev.quote.strip(), "located": False})
                continue
            if ev.doc_id != spec.doc_id or pol is None:
                unverified += ev.doc_id == spec.doc_id
                continue
            clause = pol.locate(ev.quote, ev.page)
            if clause is None:
                unverified += 1
                continue
            if clause.clause_id in seen:
                continue
            seen.add(clause.clause_id)
            out.append({"doc_id": spec.doc_id, "product_name": spec.product_name,
                        "clause_id": clause.clause_id, "section": clause.heading,
                        "page": clause.page, "quote": ev.quote.strip()})
    return out, unverified


def get_field(spec: PolicySpec, key: str) -> FieldAnswer:
    entry = BY_KEY[key]
    rendered = entry.render(spec)
    if rendered is None:
        return FieldAnswer(
            key, entry.label, entry.label_hi, read=False,
            en=(f"We could not read the {entry.label.lower()} from this policy's text. "
                "The clauses most likely to cover it are below."),
            hi=(f"हम इस पॉलिसी के पाठ से {entry.label_hi} नहीं पढ़ पाए। "
                "इससे जुड़े सबसे संभावित खंड नीचे हैं।"),
            value=None, facts=Facts(), citations=[], unverified_evidence=0,
            search=entry.search, note=entry.note)
    cites, unverified = citations_for(spec, entry.paths)
    facts = rendered.facts
    facts.sections |= {c["section"] for c in cites if c["section"]}
    if spec.uin:
        facts.uins.add(spec.uin)
    return FieldAnswer(key, entry.label, entry.label_hi, read=True, en=rendered.en,
                       hi=rendered.hi, value=rendered.value, facts=facts, citations=cites,
                       unverified_evidence=unverified, search=entry.search, note=entry.note)
