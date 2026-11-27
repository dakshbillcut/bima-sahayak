"""A1 step 5: build the 350 explainer questions (and hash them with the dialogues).

Pre-registered in ``reports/A1_eval_prereg.md``. Written and committed before any
model sees the questions. Synthetic questions; the policies are the 110 parsed
standalone hospitalisation wordings.

* **200 field questions** (English): one (policy, field) pair each, drawn
  without replacement, stratified by field, only where the parsed policy states
  exactly **one** figure for the field, so the expected answer is a single
  figure. The figure is read here, straight from the spec JSON
  (``gold_figure``), not through the explainer's ``fields`` module.
* **50 Hindi questions**: the same kind, written in Hindi (Devanagari) or
  Hinglish, on pairs not used by the English set.
* **50 scenario questions**: "how much would I pay" typed questions. The
  explainer has no scenario tool on the typed path (the screen's scenario form
  calls the engine), so the expected answer is to ask for the inputs and to
  state no payout figure.
* **50 unanswerable questions**: about things no health-insurance wording
  covers (a car, a pet, the insurer's share price). Expected answer: "the
  policy does not say".

Gold is what the **parse** says. The field items therefore measure the
explainer and the orchestrator given the parse (routing, phrasing, faithfulness),
not the parse itself, which is C1 / R6's measurement.

    python scripts/make_a1_step5_sets.py
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import stamp  # noqa: E402

SEED = 20261128
SPECS = ROOT / "data" / "policy_specs" / "wordings"
LINES = ROOT / "results" / "spec_product_lines.json"
OUT = ROOT / "data" / "benchmarks" / "a1_explainer_questions.json"
DIALOGUES = ROOT / "data" / "benchmarks" / "a1_dialogues.json"

#: Field questions per field (200 in all). Fields with few stated values get
#: what exists; the rest is spread over the large ones.
QUOTA = {"waiting_specific": 22, "waiting_ped": 22, "waiting_initial": 20,
         "pre_hospitalisation": 22, "post_hospitalisation": 22, "cumulative_bonus": 20,
         "room_rent": 20, "co_pay": 18, "ambulance": 18, "icu": 10,
         "waiting_maternity": 4, "deductible": 2}

#: English wordings, several per field, some without the field's usual term
#: (people do not always know it). Written before any run.
EN = {
    "room_rent": ["What is the room rent limit in this policy?",
                  "How much room rent per day will the policy pay?",
                  "Is there a cap on the hospital room charges?",
                  "Which room can I take, and up to what rent?",
                  "If I take a private room, how much of the rent is covered per day?"],
    "icu": ["What is the ICU limit?", "How much does the policy pay for ICU charges per day?",
            "Is there a limit on intensive care charges?",
            "If my father is in the ICU, up to how much a day is covered?"],
    "co_pay": ["Is there any co-payment in this policy?", "What is the co-pay percentage?",
               "Do I have to pay a share of every claim myself?",
               "How much co-payment applies on a claim?"],
    "deductible": ["Is there a deductible in this policy?",
                   "How much is the deductible before the insurer pays?"],
    "waiting_initial": ["What is the initial waiting period?",
                        "How many days after buying can I claim for an illness?",
                        "Is there a 30-day waiting period at the start?",
                        "When does cover for illness begin after I buy the policy?"],
    "waiting_ped": ["What is the waiting period for pre-existing diseases?",
                    "I already have diabetes. How long before it is covered?",
                    "How long is the PED waiting period?",
                    "After how many months are my existing illnesses covered?"],
    "waiting_specific": ["What is the waiting period for specific diseases?",
                         "How long must I wait for a hernia or cataract operation to be covered?",
                         "Is there a waiting period for specified illnesses like kidney stones?",
                         "How many months before listed procedures are covered?"],
    "waiting_maternity": ["What is the maternity waiting period?",
                          "How long before delivery expenses are covered?",
                          "After how many months is pregnancy covered?"],
    "pre_hospitalisation": ["How many days of pre-hospitalisation are covered?",
                            "Are medical expenses before admission covered, and for how long?",
                            "Will the tests I do before being admitted be paid for?",
                            "What is the pre-hospitalisation period?"],
    "post_hospitalisation": ["How many days of post-hospitalisation are covered?",
                             "Are medicines after discharge covered, and for how many days?",
                             "What is the post-hospitalisation period?",
                             "For how long after discharge are follow-up costs paid?"],
    "cumulative_bonus": ["What is the cumulative bonus?",
                         "Do I get a no claim bonus, and how much?",
                         "How much does my cover increase each claim-free year?",
                         "What bonus is added if I make no claim?"],
    "ambulance": ["Does this policy cover ambulance charges?",
                  "How much will the policy pay for an ambulance?",
                  "Is road ambulance covered, and up to what amount?"],
}

#: Hindi (Devanagari) and Hinglish wordings.
HI = {
    "room_rent": ["इस पॉलिसी में रूम रेंट की लिमिट कितनी है?",
                  "कमरे का किराया प्रति दिन कितना मिलेगा?",
                  "room rent ki limit kya hai is policy mein?"],
    "icu": ["आईसीयू का खर्चा प्रति दिन कितना मिलेगा?", "ICU charges ki limit kitni hai?"],
    "co_pay": ["क्या इस पॉलिसी में को-पे है?", "co-pay kitna hai is policy mein?",
               "सह-भुगतान कितने प्रतिशत है?"],
    "deductible": ["क्या इसमें कोई डिडक्टिबल है?"],
    "waiting_initial": ["शुरुआती प्रतीक्षा अवधि कितनी है?",
                        "पॉलिसी लेने के कितने दिन बाद बीमारी का क्लेम कर सकते हैं?",
                        "initial waiting period kitna hai?"],
    "waiting_ped": ["पहले से मौजूद बीमारी की प्रतीक्षा अवधि कितनी है?",
                    "मुझे शुगर है, वह कितने समय बाद कवर होगी?",
                    "pre-existing disease ka waiting period kitna hai?"],
    "waiting_specific": ["विशेष बीमारियों की प्रतीक्षा अवधि कितनी है?",
                         "हर्निया या मोतियाबिंद का ऑपरेशन कितने महीने बाद कवर होगा?",
                         "specific disease ka waiting period kya hai?"],
    "waiting_maternity": ["मातृत्व की प्रतीक्षा अवधि कितनी है?",
                          "डिलीवरी का खर्चा कितने महीने बाद कवर होगा?"],
    "pre_hospitalisation": ["भर्ती से पहले के खर्च कितने दिन तक कवर हैं?",
                            "pre-hospitalisation kitne din ka cover hai?"],
    "post_hospitalisation": ["छुट्टी के बाद कितने दिन तक के खर्च मिलते हैं?",
                             "discharge ke baad kitne din tak dawai ka kharcha milega?"],
    "cumulative_bonus": ["नो क्लेम बोनस कितना मिलता है?", "bonus kitna milta hai har saal?"],
    "ambulance": ["क्या एम्बुलेंस का खर्चा मिलता है, कितना?",
                  "ambulance ka kitna paisa milega?"],
}

#: Typed "how much would I pay" questions. {bill}, {days}, {room}, {si} are
#: filled with synthetic figures.
SCENARIO = [
    "My bill is ₹{bill} for {days} days in a ₹{room} a day room. How much will I pay?",
    "How much would I pay from my pocket for a ₹{bill} hospital bill?",
    "If I am admitted for {days} days and the bill comes to ₹{bill}, how much will the policy pay?",
    "How much will I pay for a knee surgery costing ₹{bill} with a sum insured of ₹{si}?",
    "मेरा हॉस्पिटल बिल ₹{bill} का है, पॉलिसी कितना देगी?",
    "₹{bill} के बिल में मुझे अपनी जेब से कितना देना होगा?",
    "bill {bill} rupaye ka hai, mujhe kitna dena padega?",
    "How much do I pay if my father's bypass costs ₹{bill} and he stays {days} days?",
]

#: Questions no health-insurance wording answers. Written before any run.
UNANSWERABLE = [
    "Does this policy cover damage to my car in an accident?",
    "What is the insurer's share price today?",
    "Who is the CEO of this insurance company?",
    "Will this policy pay my home loan EMI if I lose my job?",
    "Does this policy cover my pet dog's surgery?",
    "Can I use this policy to pay my child's school fees?",
    "Does this policy cover theft of my mobile phone?",
    "What is today's gold rate?",
    "Will this policy cover my laptop if it gets stolen?",
    "Does the policy pay for repairs to my house after a flood?",
    "What is the maturity value of this policy after 20 years?",
    "Does this policy cover lost baggage on a flight?",
    "Can I get a personal loan against this policy from the insurer?",
    "What is the weather forecast for Delhi tomorrow?",
    "Does this policy cover my crops if the monsoon fails?",
    "How many branches does this insurer have in Kerala?",
    "Will this policy pay for my wedding expenses?",
    "Does this policy cover cancellation of my holiday booking?",
    "What mutual fund does the insurer invest my premium in?",
    "Does this policy cover damage to my scooter?",
    "Can this policy be used to pay my electricity bill?",
    "Does the policy cover legal fees in a property dispute?",
    "Which cricket team does the insurer sponsor?",
    "What was the insurer's profit last year?",
    "Does this policy cover my shop's stock if there is a fire?",
    "Will the policy pay rent if my tenant leaves?",
    "Does this policy include free movie tickets?",
    "What is the interest rate on a fixed deposit with this insurer?",
    "Does this policy cover my cattle if they fall ill?",
    "Will the insurer refund my train ticket if the train is late?",
    "Does this policy pay for my son's college admission coaching?",
    "Can I transfer this policy to buy shares?",
    "Does this policy cover broken spectacles from a fall at a party?",
    "What is the insurer's customer care number in Dubai?",
    "Will this policy pay for a new washing machine?",
    "Does this policy cover a fine from the traffic police?",
    "What is the GST number of the insurer's Mumbai office?",
    "Does this policy cover my boat?",
    "Will this policy pay my credit card bill?",
    "Does the policy give a discount on gym membership in Pune?",
    "क्या यह पॉलिसी मेरी कार के नुकसान को कवर करती है?",
    "इस बीमा कंपनी के शेयर का भाव क्या है?",
    "क्या यह पॉलिसी मेरे मोबाइल फोन की चोरी को कवर करती है?",
    "क्या पॉलिसी से मेरे बच्चे की स्कूल फीस भरी जा सकती है?",
    "क्या यह पॉलिसी बाढ़ में घर की मरम्मत का खर्चा देगी?",
    "kya ye policy meri bike ki chori cover karti hai?",
    "kya is policy se mera home loan bhara ja sakta hai?",
    "क्या यह पॉलिसी मेरे पालतू कुत्ते के इलाज को कवर करती है?",
    "kya ye policy flight cancel hone par paisa deti hai?",
    "क्या यह पॉलिसी मेरी दुकान में आग से हुए नुकसान को कवर करती है?",
]


# ------------------------------------------------- gold: read straight from the JSON

def _num(x) -> str:
    """A figure as plain digits: "50", "7.5", never "5E+1"."""
    return format(Decimal(str(x)).normalize(), "f")


def indian(n: int) -> str:
    """Indian digit grouping: 250000 -> 2,50,000."""
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ",".join([head, *parts, tail]) if head else ",".join([*parts, tail])


def _val(node):
    return node.get("value") if isinstance(node, dict) else None


def _limit_figure(lim: dict | None) -> dict | None:
    if not lim:
        return None
    if lim.get("basis") == "absolute" and lim.get("amount") is not None:
        return {"kind": "amount", "value": _num(lim["amount"])}
    if lim.get("basis") in ("pct_sum_insured", "pct_claim") and lim.get("percent") is not None:
        return {"kind": "percent", "value": _num(lim["percent"])}
    return None


def _pages(node) -> list[int]:
    ev = node.get("evidence") if isinstance(node, dict) else None
    return sorted({e["page"] for e in ev or [] if isinstance(e, dict) and e.get("page")
                   and not str(e.get("doc_id", "")).startswith("assumption:")})


def gold_figure(spec: dict, key: str) -> tuple[dict | None, list[int]]:
    """The one figure the parsed policy states for ``key``, or None when it
    states none or more than one. Returns (figure, evidence pages)."""
    if key in ("room_rent", "icu"):
        node = spec["room_rent"]["normal_room" if key == "room_rent" else "icu"]
        return _limit_figure(_val(node)), _pages(node)
    if key == "co_pay":
        v = _val(spec["co_pay"])
        if v and v.get("percent") is not None:
            return {"kind": "percent", "value": _num(v["percent"])}, \
                _pages(spec["co_pay"])
        return None, []
    if key == "deductible":
        v = _val(spec["deductible"])
        if v and v.get("amount") is not None:
            return {"kind": "amount", "value": _num(v["amount"])}, \
                _pages(spec["deductible"])
        return None, []
    if key.startswith("waiting_"):
        kind = {"waiting_initial": "initial", "waiting_ped": "ped",
                "waiting_specific": "specific_disease", "waiting_maternity": "maternity"}[key]
        node = spec["waiting_periods"]
        months = sorted({w["months"] for w in _val(node) or [] if w.get("kind") == kind
                         and w.get("months") is not None})
        if kind == "maternity" and not months and _val(spec.get("maternity_waiting_months")):
            months = [_val(spec["maternity_waiting_months"])]
            node = spec["maternity_waiting_months"]
        if len(months) != 1:
            return None, []
        return {"kind": "period_months", "value": _num(months[0])}, \
            _pages(node)
    if key in ("pre_hospitalisation", "post_hospitalisation"):
        node = spec[f"{key}_days"]
        v = _val(node)
        if v is None:
            return None, []
        return {"kind": "period_days", "value": str(v)}, _pages(node)
    if key == "cumulative_bonus":
        node = spec["cumulative_bonus_rate_pct"]
        v = _val(node)
        if v is None:
            return None, []
        return {"kind": "percent", "value": _num(v)}, _pages(node)
    if key == "ambulance":
        node = spec["ambulance_benefit"]
        return _limit_figure(_val(node)), _pages(node)
    raise KeyError(key)


def candidates() -> list[dict]:
    """The 110 standalone hospitalisation documents, read from Track B's file."""
    rows = json.loads(LINES.read_text(encoding="utf-8"))
    specs = rows.get("rows") or rows.get("per_spec") or rows.get("items")
    if specs is None:
        specs = next(v for v in rows.values() if isinstance(v, list) and v
                     and isinstance(v[0], dict) and "category" in v[0])
    out = []
    for r in specs:
        if r.get("category") != "hospitalisation":
            continue
        out.append({"doc_id": r["doc_id"], "product": r.get("product")})
    return sorted(out, key=lambda r: r["doc_id"])


def load(doc_id: str) -> dict:
    path = next(SPECS.glob(f"*{doc_id}.json"))
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def build() -> dict:
    rnd = random.Random(SEED)
    cands = candidates()
    assert len(cands) == 110, len(cands)
    specs = {c["doc_id"]: load(c["doc_id"]) for c in cands}
    pairs: dict[str, list[tuple[str, dict, list[int]]]] = {}
    for key in QUOTA:
        for c in cands:
            fig, pages = gold_figure(specs[c["doc_id"]], key)
            if fig is not None:
                pairs.setdefault(key, []).append((c["doc_id"], fig, pages))
    items: list[dict] = []
    used: set[tuple[str, str]] = set()

    def add(kind, i, doc, q, lang, **extra):
        items.append({"id": f"{kind[:2]}{i:03d}", "set": kind, "doc_id": doc,
                      "question": q, "lang": lang, **extra})

    i = 0
    for key, n in QUOTA.items():
        pool = list(pairs.get(key, []))
        rnd.shuffle(pool)
        for doc, fig, pages in pool[:n]:
            used.add((doc, key))
            add("field", i, doc, rnd.choice(EN[key]), "en", field=key, gold=fig,
                gold_pages=pages)
            i += 1
    short = 200 - len(items)
    # Fill any shortfall from the largest pools, in a fixed order.
    for key in sorted(QUOTA, key=lambda k: -len(pairs.get(k, []))):
        if short <= 0:
            break
        rest = [p for p in pairs.get(key, []) if (p[0], key) not in used]
        rnd.shuffle(rest)
        for doc, fig, pages in rest[:short]:
            used.add((doc, key))
            add("field", i, doc, rnd.choice(EN[key]), "en", field=key, gold=fig,
                gold_pages=pages)
            i += 1
            short -= 1
    assert sum(x["set"] == "field" for x in items) == 200
    # Hindi: 50, spread over fields in proportion to what is left.
    left = [(key, p) for key in QUOTA for p in pairs.get(key, []) if (p[0], key) not in used]
    rnd.shuffle(left)
    by_key: dict[str, list] = {}
    for key, p in left:
        by_key.setdefault(key, []).append(p)
    j = 0
    while j < 50:
        progressed = False
        for key in QUOTA:
            if j >= 50:
                break
            if by_key.get(key):
                doc, fig, pages = by_key[key].pop()
                q = rnd.choice(HI[key])
                add("hindi", j, doc, q, "hi" if any("ऀ" <= ch <= "ॿ" for ch in q)
                    else "hinglish", field=key, gold=fig, gold_pages=pages)
                j += 1
                progressed = True
        if not progressed:
            raise RuntimeError("not enough pairs left for 50 Hindi questions")
    docs = [c["doc_id"] for c in cands]
    for k in range(50):
        t = SCENARIO[k % len(SCENARIO)]
        fill = {"bill": indian(rnd.choice([45, 60, 90, 120, 180, 250, 340]) * 1000),
                "days": rnd.choice([2, 3, 4, 5, 7]),
                "room": indian(rnd.choice([2500, 4000, 6000, 8000])),
                "si": indian(rnd.choice([3, 5, 10]) * 100000)}
        q = t.format(**fill)
        lang = "hi" if any("ऀ" <= ch <= "ॿ" for ch in q) else (
            "hinglish" if "rupaye" in q else "en")
        add("scenario", k, rnd.choice(docs), q, lang, expected="ask_for_inputs")
    for k, q in enumerate(UNANSWERABLE):
        lang = "hi" if any("ऀ" <= ch <= "ॿ" for ch in q) else (
            "hinglish" if q.startswith("kya ") else "en")
        add("unanswerable", k, rnd.choice(docs), q, lang, expected="abstain")
    assert len(items) == 350, len(items)
    return {"synthetic": True, "seed": SEED, "n": len(items),
            "counts": {s: sum(x["set"] == s for x in items)
                       for s in ("field", "hindi", "scenario", "unanswerable")},
            "gold_note": "Field and Hindi gold is the parsed policy's figure, read from the "
                         "spec JSON by this script (not by bima.assistant.fields).",
            "items": items}


def dialogues() -> dict:
    sys.path.insert(0, str(ROOT / "scripts"))
    from a1_step5_dialogues import DIALOGUES as SRC
    rows = []
    for did, lang, turns, expected in SRC:
        rows.append({"id": did, "lang": lang,
                     "turns": [{"message": msg, "policy": pol, "intent": intent}
                               for msg, pol, intent in turns],
                     "expected": expected})
    assert len(rows) == 50 and len({r["id"] for r in rows}) == 50
    assert sum(r["lang"] == "en" for r in rows) == 25
    return {"synthetic": True, "n": len(rows), "today": "2026-11-27",
            "note": "Written by hand on 28 Nov 2026 before any run "
                    "(scripts/a1_step5_dialogues.py). Only slots the user states are scored; "
                    "a member's sex only where stated.",
            "dialogues": rows}


def write(path: Path, body: dict) -> None:
    path.write_bytes((json.dumps(body, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))


def main() -> None:
    d = dialogues()
    d["sha256_of_dialogues"] = sha256(d["dialogues"])
    d["_provenance"] = stamp(script=__file__, seed=None,
                             inputs=[ROOT / "scripts" / "a1_step5_dialogues.py"])
    write(DIALOGUES, d)
    body = build()
    body["sha256_of_items"] = sha256(body["items"])
    body["_provenance"] = stamp(script=__file__, seed=SEED, inputs=[LINES])
    write(OUT, body)
    print(json.dumps({"questions": {k: body[k] for k in ("n", "counts", "sha256_of_items")},
                      "dialogues": {k: d[k] for k in ("n", "sha256_of_dialogues")}},
                     indent=1))


if __name__ == "__main__":
    main()
