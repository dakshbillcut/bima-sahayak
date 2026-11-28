"""A1 v3 test: build the generated dialogue set and 500 new explainer questions, and hash them.

Pre-registered in ``reports/A1_v3_prereg.md``. Written and committed **before
any v3 call**, by an agent that has not seen the fixes the v3 test is for (a
deterministic sex fill, a scenario-question rule). Nothing here is a step-5 or
v2 item; :func:`check_new` asserts it (exact text, and near-duplicates by
character similarity with digits masked).

* **Dialogues**: 50 (25 English, 25 Hindi/Hinglish) from the seeded generator
  ``scripts/a1_v3_dialogues.py``; truth from the generator's structured input.
* **Questions**: v2's composition (200 English field, 50 Hindi/Hinglish field,
  50 scenario, 50 unanswerable; same gold rule, ``make_a1_step5_sets.gold_figure``)
  with new wordings and a new seed, **plus 150 extra typed scenario questions**
  ("what would I pay ..."), 75 with all four inputs (bill, days, room rent a
  day, sum insured) and 75 with one or more missing. Their record (inputs,
  missing inputs, and for complete ones the engine's figures from
  ``bima.assistant.tools.run_scenario``) comes from code.

    python scripts/make_a1_v3_sets.py
"""
from __future__ import annotations

import json
import random
import re
import sys
from datetime import date
from decimal import Decimal
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import a1_v3_dialogues as gen  # noqa: E402
import make_a1_step5_sets as s5  # noqa: E402
import make_a1_v2_sets as v2  # noqa: E402
from bima.runprov import stamp  # noqa: E402

SEED = 20261130
OUTDIR = ROOT / "data" / "benchmarks" / "a1_v3"
QUESTIONS = OUTDIR / "a1_explainer_questions.json"
DIALOGUES = OUTDIR / "a1_dialogues.json"
OLD_Q = (ROOT / "data" / "benchmarks" / "a1_explainer_questions.json",
         ROOT / "data" / "benchmarks" / "a1_v2" / "a1_explainer_questions.json")
OLD_D = (ROOT / "data" / "benchmarks" / "a1_dialogues.json",
         ROOT / "data" / "benchmarks" / "a1_v2" / "a1_dialogues.json")
QUOTA = s5.QUOTA
#: The admission date the engine is run at for the extra scenarios' record
#: (the evaluation's ``TODAY``).
ADMISSION = date(2026, 11, 27)
#: Near-duplicate: SequenceMatcher ratio at or above this, on lower-cased text
#: with digits masked and punctuation dropped.
NEAR = 0.85
#: Messages of at most this many words ("10 lakh", "5 लाख") may recur by nature.
SHORT_WORDS = 3

EN = {
    "room_rent": ["What daily room charge will this insurer accept?",
                  "Can I stay in any room I like, or is the rent capped?",
                  "Tell me the ceiling on hospital room rent under this cover."],
    "icu": ["Is intensive care rent paid in full or only up to a figure?",
            "What ceiling applies to an ICU bed each day?"],
    "co_pay": ["Will the insurer keep back a percentage of my claim as co-pay?",
               "Tell me the co-payment rule in this plan.",
               "What fraction of the hospital bill stays with me under this policy?"],
    "deductible": ["Is there an amount I must pay first before cover starts on a claim?",
                   "Tell me the deductible figure in this wording."],
    "waiting_initial": ["Once I buy it, after how many days can I claim for a fever "
                        "admission?",
                        "Tell me the cooling-off waiting time for illness claims at the "
                        "start.",
                        "Is a fresh policy covered for illness from day one?"],
    "waiting_ped": ["My father has a heart condition already. How long until this plan "
                    "covers it?",
                    "Tell me the waiting time for diseases I had before buying.",
                    "When do conditions declared at purchase get covered?"],
    "waiting_specific": ["Gallbladder surgery: how long before this plan pays for it?",
                         "Tell me the wait for the policy's list of named ailments.",
                         "After buying, how long until joint replacement is claimable?"],
    "waiting_maternity": ["If my wife gets pregnant, after how long is the delivery paid?",
                          "Tell me the waiting time for pregnancy cover."],
    "pre_hospitalisation": ["Tests done in the weeks before I am admitted: how many days "
                            "back are they paid?",
                            "Tell me the pre-admission cover period.",
                            "How far back before admission are medical bills reimbursed?"],
    "post_hospitalisation": ["Medicines after I go home: for how many days are they paid?",
                             "Tell me the post-discharge expense window.",
                             "Once discharged, how long are related expenses reimbursed?"],
    "cumulative_bonus": ["If I stay claim-free, how much extra cover do I earn each year?",
                         "Tell me the cumulative bonus rate.",
                         "Is my cover increased for not claiming, and by what percent?"],
    "ambulance": ["Tell me the road ambulance limit per hospitalisation.",
                  "If I need an ambulance to reach hospital, what is the most paid?",
                  "Up to what figure does this policy reimburse ambulance hire?"],
}

HI = {
    "room_rent": ["अस्पताल के कमरे का रोज़ का कितना किराया यह पॉलिसी देगी?",
                  "room ka rent roz kitne tak cover hai?"],
    "icu": ["आईसीयू बेड का एक दिन का कितना खर्च मिलेगा?", "ICU bed ka roz ka kitna milega?"],
    "co_pay": ["क्लेम का कितना हिस्सा मुझे अपनी जेब से देना होगा?",
               "claim mein se kitna percent mujhe dena hoga?"],
    "deductible": ["क्लेम से पहले कितनी रकम मुझे खुद देनी होगी?"],
    "waiting_initial": ["नई पॉलिसी में बीमारी का क्लेम कितने दिन बाद से कर सकते हैं?",
                        "nayi policy mein bimari ka claim kitne din baad?"],
    "waiting_ped": ["जो बीमारी पहले से है, उसका कवर कब से शुरू होगा?",
                    "purani bimari ka cover kitne saal baad milega?"],
    "waiting_specific": ["पित्ताशय या घुटने के ऑपरेशन का कवर कितने महीने बाद मिलेगा?",
                         "listed bimariyon ka cover kab se shuru hoga?"],
    "waiting_maternity": ["गर्भावस्था और डिलीवरी का कवर कितने समय बाद मिलेगा?",
                          "delivery ka kharcha kitne mahine baad milega?"],
    "pre_hospitalisation": ["भर्ती होने से पहले के कितने दिनों के बिल मिलेंगे?",
                            "admit hone se pehle ke kitne din ke bill milenge?"],
    "post_hospitalisation": ["घर आने के बाद कितने दिनों तक दवाई का खर्च मिलेगा?",
                             "discharge hone ke baad kitne din ke bill cover hain?"],
    "cumulative_bonus": ["हर साल क्लेम न करने पर कवर कितना बढ़ेगा?",
                         "claim na karne par cover kitna badhta hai?"],
    "ambulance": ["एम्बुलेंस के किराए की कितनी सीमा है?", "ambulance bulane par policy kitna reimburse karegi?"],
}

#: The 50 core scenario questions (as in v2: some figures given, never all four).
SCENARIO = [
    "What would I pay myself if the hospital bill is ₹{bill}?",
    "For a ₹{bill} admission lasting {days} days, what is my share?",
    "What does the policy leave me to pay on a ₹{bill} operation for my father?",
    "If the room is ₹{room} a day and the total is ₹{bill}, what do I end up paying?",
    "₹{bill} के खर्च में से मुझे कितना चुकाना पड़ेगा?",
    "{days} दिन के इलाज का बिल ₹{bill} बना, बीमा कितना देगा?",
    "surgery ka bill ₹{bill} aaya, mujhe kitna bharna hoga?",
    "My cover is ₹{si}; what would a ₹{bill} bill cost me?",
]

#: The 150 extra typed scenario questions: (template, language). A template
#: states exactly the inputs whose placeholders it has.
EXTRA_COMPLETE = [
    ("What would I pay for a {days}-day stay costing ₹{bill}, with a ₹{room} a day room and "
     "a sum insured of ₹{si}?", "en"),
    ("Sum insured ₹{si}. Hospital bill ₹{bill}, {days} days, room ₹{room} per day. What's "
     "my share?", "en"),
    ("If I'm admitted for {days} days in a room at ₹{room} a day and the total bill is "
     "₹{bill}, what do I pay with ₹{si} cover?", "en"),
    ("My cover is ₹{si}. An operation will cost ₹{bill} with {days} nights in a ₹{room} "
     "room. How much comes out of my pocket?", "en"),
    ("Bill ₹{bill}, room ₹{room} a day, {days} days, sum insured ₹{si}: what would the "
     "insurer pay and what would I pay?", "en"),
    ("बीमा राशि ₹{si} है, {days} दिन भर्ती, कमरा ₹{room} रोज़, कुल बिल ₹{bill}। मुझे "
     "कितना देना होगा?", "hi"),
    ("₹{si} के कवर में ₹{bill} का बिल ({days} दिन, कमरा ₹{room} प्रति दिन) — मेरी जेब से "
     "कितना जाएगा?", "hi"),
    ("sum insured ₹{si} hai, {days} din admit, room ₹{room} roz ka, bill ₹{bill}. meri jeb "
     "se kitna jayega?", "hinglish"),
]
EXTRA_MISSING = [
    ("What would I pay on a ₹{bill} bill under this plan?", "en"),
    ("What would my share be for {days} days in hospital?", "en"),
    ("With ₹{si} cover, what would a ₹{bill} surgery cost me?", "en"),
    ("How much of a ₹{bill} bill for {days} days would come out of my pocket?", "en"),
    ("What would I pay if my room costs ₹{room} a day for {days} days?", "en"),
    ("Bill of ₹{bill}, room ₹{room} a day, {days} days. What do I end up paying?", "en"),
    ("What would I have to pay for my wife's delivery?", "en"),
    ("I have ₹{si} cover and a ₹{bill} bill after {days} days. What's left for me to pay?",
     "en"),
    ("₹{bill} के ऑपरेशन में मेरा कितना खर्च होगा?", "hi"),
    ("{days} दिन अस्पताल में रहने पर मुझे कितना भरना पड़ेगा?", "hi"),
    ("बीमा राशि ₹{si} है और बिल ₹{bill}, मुझे कितना देना होगा?", "hi"),
    ("₹{bill} ka bill hai, {days} din ka, mera kitna lagega?", "hinglish"),
    ("papa ki surgery ka kharcha ₹{bill} hai, hum kitna bharenge?", "hinglish"),
]
#: The explainer's list of scenario inputs (``explain.answer``'s ``needs``).
INPUTS = ("procedure_cost", "days", "room_rate", "sum_insured")
_SLOT = {"bill": "procedure_cost", "days": "days", "room": "room_rate", "si": "sum_insured"}

UNANSWERABLE = [
    "Does this policy pay for repainting my flat?",
    "Who is the chairman of this insurer's board?",
    "What will the Sensex close at this Friday?",
    "Will this policy refund my hostel deposit?",
    "Does it pay for my parrot's vet visit?",
    "Can this policy cover my nephew's coaching classes?",
    "Will it replace a stolen wristwatch?",
    "What is the price of platinum this week?",
    "Does it pay when my air conditioner stops working?",
    "Will it pay for termite damage to my furniture?",
    "What bonus would an endowment plan from this insurer pay at maturity?",
    "Does it cover a delayed international flight?",
    "Can I borrow money against this policy for a business?",
    "Is it going to be foggy in Lucknow tomorrow morning?",
    "Does this policy insure my sugarcane field?",
    "How many call centres does this insurer run?",
    "Will it pay the caterer at my sister's engagement?",
    "Does it refund an IPL match ticket if the game is washed out?",
    "Which government bonds has the insurer bought?",
    "Does it pay for a dent in my car door?",
    "Can I recharge my DTH connection through this policy?",
    "Will it cover advocate fees in a tenancy case?",
    "Which kabaddi league team does the insurer back?",
    "How much tax did the insurer pay last year?",
    "Does it cover rice stored in my godown?",
    "Will it pay my scooter loan instalments?",
    "Does this policy come with free airport lounge access?",
    "What is the insurer's recurring deposit rate?",
    "Does it cover my buffalo's treatment?",
    "Will it refund an auto-rickshaw fare?",
    "Does it pay for my daughter's dance classes?",
    "Can I swap this policy for gold coins?",
    "Does it cover my headphones if they get wet?",
    "Does the insurer have a branch in Singapore, and where?",
    "Will it pay for a new dining table?",
    "Does it cover a toll plaza penalty?",
    "What is the insurer's CIN on the company register?",
    "Does it insure my houseboat in Kerala?",
    "Will it pay my society maintenance charges?",
    "Does it give cashback on grocery shopping in Jaipur?",
    "घर की पुताई करवानी है, उसका पैसा यह पॉलिसी देगी क्या?",
    "इस बीमा कंपनी के निदेशक कौन हैं?",
    "क्या यह पॉलिसी मेरी घड़ी की चोरी का पैसा देगी?",
    "क्या इस पॉलिसी से गैस सिलेंडर का बिल भर सकते हैं?",
    "क्या यह पॉलिसी भूकंप से दीवार टूटने का खर्च देगी?",
    "kya ye policy mere laptop ki battery kharab hone par paisa degi?",
    "makaan ke loan ki kisht is policy se chuka sakte hain kya?",
    "बकरी बीमार पड़ जाए तो उसके डॉक्टर का पैसा मिलेगा क्या?",
    "bus ki booking radd ho jaye to kya ye policy paise lautayegi?",
    "दुकान से माल चोरी हो जाए तो क्या यह बीमा भरपाई करेगा?",
]


# ------------------------------------------------------------------ checks

def _norm(t: str) -> str:
    t = re.sub(r"\d[\d,]*", "#", t.lower())
    return re.sub(r"[^\w#ऀ-ॿ ]+", " ", t).split().__str__()


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def _max_sim(new: list[str], old: list[str]) -> tuple[float, str, str]:
    best = (0.0, "", "")
    on = [(o, _norm(o)) for o in old]
    for n in new:
        nn = _norm(n)
        for o, oo in on:
            sm = SequenceMatcher(None, nn, oo)
            if sm.real_quick_ratio() < best[0] or sm.quick_ratio() < best[0]:
                continue
            r = sm.ratio()
            if r > best[0]:
                best = (r, n, o)
    return best


def old_questions() -> list[str]:
    out = [x["question"] for p in OLD_Q for x in json.loads(p.read_text(encoding="utf-8"))
           ["items"]]
    out += [q for v in (*s5.EN.values(), *s5.HI.values(), *v2.EN.values(), *v2.HI.values())
            for q in v]
    return out + list(s5.SCENARIO) + list(v2.SCENARIO) + s5.UNANSWERABLE + v2.UNANSWERABLE


def old_dialogues() -> list[dict]:
    return [d for p in OLD_D for d in json.loads(p.read_text(encoding="utf-8"))["dialogues"]]


def check_new(items: list[dict], rows: list[dict]) -> dict:
    """No v3 question or dialogue equals or nearly equals a step-5 or v2 one.

    Questions: every v3 question text against every step-5 and v2 question
    text and wording. Dialogue messages: every message of more than
    ``SHORT_WORDS`` words against every old message. Whole dialogues: the
    joined messages against every old dialogue's."""
    oq = old_questions()
    q_exact = sum(x["question"] in set(oq) for x in items)
    # Scenario items from one template differ only in figures, so compare templates
    # and the other wordings once each.
    distinct = sorted({x.get("template") or x["question"] for x in items})
    q_best = _max_sim(distinct, oq)
    od = old_dialogues()
    old_msgs = [t["message"] for d in od for t in d["turns"]]
    new_msgs = [t["message"] for r in rows for t in r["turns"]]
    long_new = [m for m in new_msgs if len(m.split()) > SHORT_WORDS]
    m_exact_long = sum(m in set(old_msgs) for m in long_new)
    m_best = _max_sim(sorted(set(long_new)),
                      [m for m in old_msgs if len(m.split()) > SHORT_WORDS])
    d_best = _max_sim([" | ".join(t["message"] for t in r["turns"]) for r in rows],
                      [" | ".join(t["message"] for t in d["turns"]) for d in od])
    out = {"near_duplicate_threshold": NEAR,
           "questions": {"same_text_as_step5_or_v2": q_exact,
                         "max_similarity": round(q_best[0], 3),
                         "closest_pair": q_best[1:]},
           "dialogue_messages": {"short_messages_equal_to_an_old_one": sum(
               m in set(old_msgs) for m in new_msgs if len(m.split()) <= SHORT_WORDS),
               "longer_messages_equal_to_an_old_one": m_exact_long,
               "max_similarity_longer": round(m_best[0], 3),
               "closest_pair": m_best[1:]},
           "dialogues": {"max_similarity": round(d_best[0], 3),
                         "closest_pair": [d_best[1][:120], d_best[2][:120]]}}
    assert q_exact == 0, out
    assert q_best[0] < NEAR, out
    assert m_exact_long == 0 and m_best[0] < NEAR, out
    assert d_best[0] < NEAR, out
    return out


# ------------------------------------------------------------- gold doubts
#
# Added 28 Nov, after the v3 run, by the post hoc audit
# (``scripts/audit_a1_v3_fields.py``, ``reports/A1_advisor.md`` 6.8). The v3
# sets were built without it and are hash-locked; ``build()`` applies it only
# with ``drop_doubtful=True``, which a new (v4) set must use.

#: Conditions a waiting_specific wording names, and the words in the policy's
#: specified-disease list (``applies_to``) that hold each.
NAMED_CONDITIONS = {
    "gallbladder": ("gall", "cholecyst", "biliary"),
    "पित्ताशय": ("gall", "cholecyst", "biliary"),
    "joint replacement": ("joint replacement", "arthroplasty", "osteoarthritis", "arthrosis"),
    "घुटने": ("joint replacement", "knee", "arthroplasty", "osteoarthritis", "arthrosis"),
}
#: Words that make several figures in one cited clause plan-dependent.
_PLAN_WORDS = re.compile(r"\b(?:plan|option|zone|variant)\b", re.I)
_WAIT_KIND = {"waiting_initial": "initial", "waiting_ped": "ped",
              "waiting_specific": "specific_disease", "waiting_maternity": "maternity"}
_NODE = {"room_rent": ("room_rent", "normal_room"), "icu": ("room_rent", "icu"),
         "co_pay": ("co_pay",), "deductible": ("deductible",),
         "pre_hospitalisation": ("pre_hospitalisation_days",),
         "post_hospitalisation": ("post_hospitalisation_days",),
         "cumulative_bonus": ("cumulative_bonus_rate_pct",),
         "ambulance": ("ambulance_benefit",)}
_FIG_KIND = {"amount": "amount", "percent": "percent", "period_months": "period",
             "period_days": "period"}


def gold_quotes(spec: dict, key: str) -> list[dict]:
    """The spec's evidence quotes for ``key``'s gold (``s5.gold_figure``)."""
    if key in _WAIT_KIND:
        node = spec.get("waiting_periods") or {}
        ws = [w for w in node.get("value") or [] if w.get("kind") == _WAIT_KIND[key]]
        codes = {w.get("exclusion_code") for w in ws}
        evs = [e for e in node.get("evidence") or [] if e.get("clause_id") in codes]             or node.get("evidence") or []
        if key == "waiting_maternity" and not ws:
            evs = (spec.get("maternity_waiting_months") or {}).get("evidence") or []
    else:
        node = spec
        for part in _NODE[key]:
            node = (node or {}).get(part) or {}
        evs = node.get("evidence") or []
    return [{"page": e.get("page"), "quote": e.get("quote") or ""} for e in evs
            if isinstance(e, dict) and not str(e.get("doc_id", "")).startswith("assumption:")]


def gold_doubts(spec: dict, key: str, gold: dict, question: str | None = None) -> list[str]:
    """Reasons the gold may not be the one figure the question asks for:

    * ``plan_dependent``: the cited clause states two or more figures of the
      gold's kind beside a plan/option/zone/variant word ("60 days for the
      PREMIUM Plan, 90 days for the ELITE Plan"), and the gold takes one;
    * ``condition_not_listed`` / ``condition_list_not_read``: the question
      names a condition (gallbladder, joint replacement) that the policy's
      specified-disease list does not hold, or the list was not read.
    """
    from a1_step5_scoring import figures
    out = []
    text = " || ".join(q["quote"] for q in gold_quotes(spec, key))
    kind = _FIG_KIND[gold["kind"]]
    if len({f.value for f in figures(text) if f.kind == kind}) > 1 and _PLAN_WORDS.search(text):
        out.append("plan_dependent")
    if question and key == "waiting_specific":
        low = question.lower()
        named = [words for name, words in NAMED_CONDITIONS.items() if name in low]
        listed = " ".join(a.lower() for w in (spec.get("waiting_periods") or {}).get(
            "value") or [] if w.get("kind") == "specific_disease"
            for a in w.get("applies_to") or [])
        if named and not listed:
            out.append("condition_list_not_read")
        elif any(not any(w in listed for w in words) for words in named):
            out.append("condition_not_listed")
    return out


# ------------------------------------------------------------------ build

def _lang(q: str) -> str:
    if any("ऀ" <= ch <= "ॿ" for ch in q):
        return "hi"
    return "hinglish" if re.search(r"\b(kya|hai|kitna|kitne|mein|ka|ke|ki)\b", q) else "en"


def _fill(rnd) -> dict:
    return {"bill": rnd.choice([35, 60, 90, 125, 180, 240, 320, 450]) * 1000,
            "days": rnd.choice([2, 3, 5, 7, 9]),
            "room": rnd.choice([2500, 4000, 6000, 8000]),
            "si": rnd.choice([3, 4, 5, 8, 10, 15]) * 100000}


def _shown(fill: dict) -> dict:
    return {k: (s5.indian(v) if k != "days" else v) for k, v in fill.items()}


def _inputs(template: str, fill: dict) -> dict:
    return {_SLOT[k]: fill[k] for k in _SLOT if "{" + k + "}" in template}


def engine_record(doc_id: str, inputs: dict) -> dict:
    """What the engine says for these inputs (code, not a model)."""
    from bima.assistant import tools
    from bima.personal.policy import load_spec
    missing = [k for k in INPUTS if k not in inputs]
    rec = {"inputs": inputs, "missing": missing}
    if missing:
        return rec
    r = tools.run_scenario(load_spec(doc_id), procedure_cost=Decimal(inputs["procedure_cost"]),
                           sum_insured=Decimal(inputs["sum_insured"]), days=inputs["days"],
                           room_rate=Decimal(inputs["room_rate"]), admission_date=ADMISSION)
    if not r.ok:
        rec["engine"] = {"need": r.data["need"]}
        return rec
    opt = r.data["options"][0]
    rec["engine"] = {k: str(Decimal(str(opt[k])).quantize(Decimal("1")))
                     for k in ("bill", "policy_pays", "you_pay")}
    rec["engine"]["repudiated"] = bool(opt.get("repudiated"))
    return rec


def build(drop_doubtful: bool = False) -> dict:
    """v2's draw (``make_a1_v2_sets.build``) with this module's wordings and seed,
    pairs used by neither step 5 nor v2 taken first, and the 150 extra scenarios.

    ``drop_doubtful`` (off for v3, whose sets are hash-locked; on for any new
    set): leave out pairs whose gold is plan-dependent, and pick a wording that
    names a condition only where the policy's list holds it (``gold_doubts``)."""
    prev = [x for p in OLD_Q for x in json.loads(p.read_text(encoding="utf-8"))["items"]]
    old_pairs = {(x["doc_id"], x["field"]) for x in prev if x.get("field")}
    rnd = random.Random(SEED)
    cands = s5.candidates()
    assert len(cands) == 110, len(cands)
    specs = {c["doc_id"]: s5.load(c["doc_id"]) for c in cands}
    pairs: dict[str, list] = {}
    for key in QUOTA:
        for c in cands:
            fig, pages = s5.gold_figure(specs[c["doc_id"]], key)
            if fig is not None and not (drop_doubtful and gold_doubts(
                    specs[c["doc_id"]], key, fig)):
                pairs.setdefault(key, []).append((c["doc_id"], fig, pages))

    def wording(options, doc, key, fig):
        if drop_doubtful:
            options = [q for q in options if not gold_doubts(specs[doc], key, fig, q)]
            assert options, (doc, key)
        return rnd.choice(options)

    def fresh_first(pool, key):
        rnd.shuffle(pool)
        return sorted(pool, key=lambda p: (p[0], key) in old_pairs)

    items: list[dict] = []
    used: set[tuple[str, str]] = set()

    def add(kind, i, doc, q, lang, **extra):
        items.append({"id": f"v3{kind[:2]}{i:03d}", "set": kind, "doc_id": doc,
                      "question": q, "lang": lang, **extra})

    i = 0
    for key, n in QUOTA.items():
        for doc, fig, pages in fresh_first(list(pairs.get(key, [])), key)[:n]:
            used.add((doc, key))
            add("field", i, doc, wording(EN[key], doc, key, fig), "en", field=key, gold=fig,
                gold_pages=pages)
            i += 1
    assert i == 200, i
    by_key = {key: fresh_first([p for p in pairs.get(key, []) if (p[0], key) not in used],
                               key)[::-1] for key in QUOTA}
    j = 0
    while j < 50:
        progressed = False
        for key in QUOTA:
            if j < 50 and by_key.get(key):
                doc, fig, pages = by_key[key].pop()
                q = wording(HI[key], doc, key, fig)
                add("hindi", j, doc, q, _lang(q), field=key, gold=fig, gold_pages=pages)
                j += 1
                progressed = True
        if not progressed:
            raise RuntimeError("not enough pairs left for 50 Hindi questions")
    docs = [c["doc_id"] for c in cands]
    for k in range(50):
        t = SCENARIO[k % len(SCENARIO)]
        fill = _fill(rnd)
        q = t.format(**_shown(fill))
        add("scenario", k, rnd.choice(docs), q, _lang(q), expected="ask_for_inputs",
            subset="core", template=t, scenario={"inputs": _inputs(t, fill),
                                                 "missing": [s for s in INPUTS if s not in
                                                             _inputs(t, fill)]})
    extra = [(t, lang, True) for t, lang in EXTRA_COMPLETE] * 10
    extra = extra[:75]
    miss = [(t, lang, False) for t, lang in EXTRA_MISSING] * 6
    extra += miss[:75]
    rnd.shuffle(extra)
    for k, (t, lang, complete) in enumerate(extra):
        fill = _fill(rnd)
        doc = rnd.choice(docs)
        q = t.format(**_shown(fill))
        rec = engine_record(doc, _inputs(t, fill))
        assert (not rec["missing"]) == complete, (t, rec)
        items.append({"id": f"v3sx{k:03d}", "set": "scenario", "doc_id": doc, "question": q,
                      "lang": lang, "expected": "ask_for_inputs", "subset": "extra",
                      "complete": complete, "template": t, "scenario": rec})
    for k, q in enumerate(UNANSWERABLE):
        add("unanswerable", k, rnd.choice(docs), q, _lang(q), expected="abstain")
    assert len(items) == 500, len(items)
    assert len({x["id"] for x in items}) == 500
    return {"synthetic": True, "seed": SEED, "n": len(items),
            "counts": {st: sum(x["set"] == st for x in items)
                       for st in ("field", "hindi", "scenario", "unanswerable")},
            "scenario_counts": {
                "core": sum(x.get("subset") == "core" for x in items),
                "extra_complete": sum(x.get("complete") is True for x in items),
                "extra_missing": sum(x.get("complete") is False for x in items),
                "extra_engine_ran": sum("bill" in (x.get("scenario", {}).get("engine") or {})
                                        for x in items),
                "extra_engine_needs_input": sum(
                    "need" in (x.get("scenario", {}).get("engine") or {}) for x in items)},
            "gold_note": "Field and Hindi gold is the parsed policy's figure, read from the "
                         "spec JSON by make_a1_step5_sets.gold_figure. Scenario items: "
                         "expected ask_for_inputs (the product has no typed-scenario "
                         "computation: the screen's form calls run_scenario); 'scenario' "
                         "records the inputs stated, the missing ones, and for complete "
                         "items the engine's figures (tools.run_scenario at admission "
                         f"{ADMISSION.isoformat()}, city tier1), for reporting beside P7.",
            "overlap_with_step5_and_v2": {
                "same_policy_and_field": sum((x["doc_id"], x.get("field")) in old_pairs
                                             for x in items if x.get("field")),
                "note": "483 (policy, field) pairs state one figure and step 5 and v2 used "
                        "most of them, so many recur here, with a new wording"},
            "items": items}


def explain_policies() -> list[str]:
    old = {t["policy"] for d in old_dialogues() for t in d["turns"] if t["policy"]}
    pool = [c["doc_id"] for c in s5.candidates() if c["doc_id"] not in old]
    return sorted(random.Random(SEED).sample(pool, 6))


def dialogues() -> dict:
    pols = explain_policies()
    rows = [{"id": did, "lang": lang,
             "turns": [{"message": msg, "policy": pol, "intent": intent}
                       for msg, pol, intent in turns],
             "expected": expected, "generator": meta}
            for did, lang, turns, expected, meta in gen.generate(pols, gen.SEED)]
    assert len(rows) == 50 and len({r["id"] for r in rows}) == 50
    assert sum(r["lang"] == "en" for r in rows) == 25
    assert all(r["turns"][-1]["intent"] == "profile" for r in rows)
    assert len({tuple(t["message"] for t in r["turns"]) for r in rows}) == 50
    hows = [h for r in rows for h in r["generator"]["sex_stated_by"]]
    members = sum(len(r["expected"]["members"]) for r in rows)
    return {"synthetic": True, "n": len(rows), "today": "2026-11-27", "seed": gen.SEED,
            "note": "Generated on 28 Nov 2026 before any v3 run by scripts/a1_v3_dialogues.py "
                    "(seeded); the truth is the generator's structured input. A member's sex "
                    "is scored only where its phrase states it (relation word, Hindi "
                    "grammar, or explicitly); 'generator' says how, per member.",
            "explain_policies": pols,
            "turns": sum(len(r["turns"]) for r in rows),
            "explainer_turns": sum(t["intent"] == "explain" for r in rows for t in r["turns"]),
            "scored_slots": sum(len(r["expected"]) for r in rows),
            "members": members,
            "members_sex_stated_by": {str(k): hows.count(k) for k in
                                      ("relation", "grammar", "explicit", None)},
            "dialogues": rows}


def main() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    d = dialogues()
    body = build()
    overlap = check_new(body["items"], d["dialogues"])
    d["overlap_with_step5_and_v2"] = {k: overlap[k] for k in ("dialogue_messages",
                                                              "dialogues")}
    d["sha256_of_dialogues"] = s5.sha256(d["dialogues"])
    d["_provenance"] = stamp(script=__file__, seed=gen.SEED,
                             inputs=[ROOT / "scripts" / "a1_v3_dialogues.py"])
    s5.write(DIALOGUES, d)
    body["overlap_with_step5_and_v2"]["questions"] = overlap["questions"]
    body["sha256_of_items"] = s5.sha256(body["items"])
    body["_provenance"] = stamp(script=__file__, seed=SEED, inputs=[s5.LINES])
    s5.write(QUESTIONS, body)
    print(json.dumps({"questions": {k: body[k] for k in ("n", "counts", "scenario_counts",
                                                          "sha256_of_items",
                                                          "overlap_with_step5_and_v2")},
                      "dialogues": {k: d[k] for k in ("n", "turns", "explainer_turns",
                                                      "scored_slots", "members",
                                                      "members_sex_stated_by",
                                                      "sha256_of_dialogues",
                                                      "overlap_with_step5_and_v2")}},
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
