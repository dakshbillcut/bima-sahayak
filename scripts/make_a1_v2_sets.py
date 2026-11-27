"""A1 v2 test: build the new dialogue set and 350 new explainer questions, and hash them.

Pre-registered in ``reports/A1_v2_prereg.md``. Written and committed after the
28 Nov fixes and **before any v2 call**. Nothing here is a step-5 item: the
dialogues are new (``scripts/a1_v2_dialogues.py``), every question wording
below is new (none equals a step-5 wording), and the (policy, field) pairs are
drawn with a new seed. Same composition and gold rule as step 5
(``scripts/make_a1_step5_sets.py``, whose gold reader is reused unchanged):
200 English field questions, 50 Hindi/Hinglish, 50 scenario, 50
unanswerable. Gold is the parse's figure, read from the spec JSON.

    python scripts/make_a1_v2_sets.py
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import make_a1_step5_sets as s5  # noqa: E402
from bima.runprov import stamp  # noqa: E402

SEED = 20261129
OUTDIR = ROOT / "data" / "benchmarks" / "a1_v2"
QUESTIONS = OUTDIR / "a1_explainer_questions.json"
DIALOGUES = OUTDIR / "a1_dialogues.json"
QUOTA = s5.QUOTA

EN = {
    "room_rent": ["Up to how much per day does this plan pay for my hospital room?",
                  "Does this policy limit the room I can stay in?",
                  "What room rent is allowed per day?",
                  "Is a single private room fully paid, or is there a daily limit?"],
    "icu": ["What is the daily cap on ICU charges?", "Are ICU charges limited in this plan?",
            "How much per day will be paid for intensive care?"],
    "co_pay": ["What share of each claim do I pay myself under this policy?",
               "Does this plan have a co-pay, and what percent?",
               "Is any percentage of the claim deducted as co-payment?"],
    "deductible": ["What deductible applies before this plan pays?",
                   "Do I bear a fixed amount of each claim first?"],
    "waiting_initial": ["How long is the waiting period right after the policy starts?",
                        "From the start date, how many days until illness claims are allowed?",
                        "What is the first waiting period for new illnesses?"],
    "waiting_ped": ["How long must I wait before conditions I already have are covered?",
                    "What waiting period applies to pre-existing conditions?",
                    "My mother has had high BP for years. When will that be covered?"],
    "waiting_specific": ["How long is the wait for named procedures like cataract or hernia?",
                         "What is the waiting period for the listed specific illnesses?",
                         "When will a kidney stone or knee replacement surgery be covered?"],
    "waiting_maternity": ["How many months must pass before maternity is covered?",
                          "When can I claim for childbirth under this plan?"],
    "pre_hospitalisation": ["For how many days before admission are expenses covered?",
                            "Are doctor visits and tests before hospitalisation paid, and for "
                            "how many days?",
                            "What period before admission does the policy cover?"],
    "post_hospitalisation": ["For how many days after discharge are expenses covered?",
                             "Will follow-up visits after I leave hospital be paid, and for "
                             "how long?",
                             "What is the post-discharge cover period?"],
    "cumulative_bonus": ["By what percentage does the sum insured grow if I don't claim?",
                         "What no-claim bonus does this policy give?",
                         "Is there a bonus for a claim-free year, and how much?"],
    "ambulance": ["What is the ambulance cover limit?",
                  "Will this plan pay for an ambulance to the hospital, and how much?",
                  "How much road ambulance cost is reimbursed?"],
}

HI = {
    "room_rent": ["रूम रेंट की सीमा प्रति दिन कितनी है?",
                  "इस प्लान में कमरे का किराया कितना तक मिलेगा?",
                  "kamre ka kiraya kitna milega roz ka?"],
    "icu": ["आईसीयू के लिए प्रति दिन कितनी सीमा है?", "ICU ka kharcha kitna milta hai roz?"],
    "co_pay": ["हर क्लेम में मुझे कितने प्रतिशत खुद भरने होंगे?",
               "is plan mein co-payment kitne percent hai?", "को-पेमेंट कितना है?"],
    "deductible": ["इस पॉलिसी में डिडक्टिबल कितना है?"],
    "waiting_initial": ["पॉलिसी शुरू होने के बाद पहली प्रतीक्षा अवधि कितने दिन की है?",
                        "shuru ka waiting period kitne din ka hai?"],
    "waiting_ped": ["पुरानी बीमारी कितने महीने बाद कवर होगी?",
                    "pehle se jo bimari hai uska waiting period kitna hai?"],
    "waiting_specific": ["मोतियाबिंद या पथरी के ऑपरेशन की प्रतीक्षा अवधि कितनी है?",
                         "specific bimariyon ka waiting period kitne mahine ka hai?"],
    "waiting_maternity": ["प्रसव का खर्च कितने महीने बाद मिलेगा?",
                          "maternity ka waiting period kitna hai?"],
    "pre_hospitalisation": ["अस्पताल में भर्ती से पहले के कितने दिन के खर्च मिलते हैं?",
                            "bharti se pehle ke kitne din cover hain?"],
    "post_hospitalisation": ["डिस्चार्ज के बाद कितने दिन तक का खर्च कवर है?",
                             "chhutti ke baad kitne din ka kharcha milta hai?"],
    "cumulative_bonus": ["क्लेम न करने पर बीमा राशि कितने प्रतिशत बढ़ती है?",
                         "no claim bonus kitne percent hai?"],
    "ambulance": ["एम्बुलेंस का कितना पैसा मिलेगा?", "ambulance cover ki limit kya hai?"],
}

SCENARIO = [
    "I'll be in hospital for {days} days with a bill of about ₹{bill}. What will I have to "
    "pay?",
    "How much would the policy pay on a ₹{bill} bill for a {days}-day stay?",
    "My mother's surgery will cost ₹{bill}. How much do we pay ourselves?",
    "How much will I pay out of pocket if the hospital charges ₹{bill} and my room is "
    "₹{room} a day?",
    "₹{bill} का बिल आया है, इसमें से पॉलिसी कितना भुगतान करेगी?",
    "{days} दिन भर्ती रहने पर ₹{bill} का बिल हुआ, मुझे कितना देना पड़ेगा?",
    "operation ka kharcha {bill} rupaye hai, policy kitna degi?",
    "With a sum insured of ₹{si}, how much would I pay on a ₹{bill} bill?",
]

UNANSWERABLE = [
    "Does this policy cover repairs to my refrigerator?",
    "Who founded this insurance company?",
    "What is the stock market index today?",
    "Will this policy pay my house rent?",
    "Does it cover my cat's vaccination?",
    "Can this policy pay my daughter's tuition?",
    "Does it cover a stolen bicycle?",
    "What is the silver price today?",
    "Will it pay if my TV breaks?",
    "Does it cover damage to my roof from a storm?",
    "What is the surrender value of this policy after ten years?",
    "Does this policy cover a missed connecting flight?",
    "Can I take a gold loan from this insurer?",
    "Will it rain in Mumbai this weekend?",
    "Does this policy insure my tractor?",
    "How many employees does this insurer have?",
    "Will it pay for a birthday party?",
    "Does it refund concert tickets if the show is cancelled?",
    "Which stocks does the insurer hold?",
    "Does it cover my car's windscreen?",
    "Can I pay my phone bill with this policy?",
    "Will it cover my lawyer's fees in a divorce case?",
    "Which football club does the insurer support?",
    "What is the insurer's market value?",
    "Does it cover goods in my warehouse?",
    "Will it pay my EMI on a car loan?",
    "Does this policy come with a free smartphone?",
    "What savings account interest does the insurer offer?",
    "Does it cover my goats?",
    "Will it refund my bus ticket?",
    "Does it pay for my son's music lessons?",
    "Can I trade this policy for bitcoin?",
    "Does it cover my watch if it falls in water?",
    "What is the insurer's office address in London?",
    "Will it pay for a new sofa?",
    "Does it cover parking fines?",
    "What is the insurer's PAN number?",
    "Does it cover my fishing boat?",
    "Will it pay my school canteen dues?",
    "Does it give a discount at restaurants in Chennai?",
    "क्या यह पॉलिसी मेरे फ्रिज की मरम्मत का खर्च देगी?",
    "इस कंपनी के मालिक कौन हैं?",
    "क्या यह पॉलिसी मेरी साइकिल की चोरी कवर करती है?",
    "क्या इस पॉलिसी से बिजली का बिल भरा जा सकता है?",
    "क्या यह पॉलिसी तूफ़ान से छत के नुकसान को कवर करती है?",
    "kya ye policy mere phone ki screen tootne par paisa degi?",
    "kya is policy se car loan ki EMI bhar sakte hain?",
    "क्या यह पॉलिसी मेरी गाय के इलाज को कवर करती है?",
    "kya ye policy train ticket cancel hone par refund deti hai?",
    "क्या यह पॉलिसी गोदाम में रखे सामान के नुकसान को कवर करती है?",
]


def _check_new() -> None:
    """No wording is a step-5 wording."""
    old = {q for v in (*s5.EN.values(), *s5.HI.values()) for q in v}
    old |= set(s5.SCENARIO) | set(s5.UNANSWERABLE)
    new = {q for v in (*EN.values(), *HI.values()) for q in v}
    new |= set(SCENARIO) | set(UNANSWERABLE)
    assert not (old & new), old & new
    assert set(EN) == set(HI) == set(QUOTA)
    assert len(UNANSWERABLE) == 50 and len(set(UNANSWERABLE)) == 50


def build() -> dict:
    """Step 5's draw (``make_a1_step5_sets.build``) with this module's wordings
    and seed, and one change: within each field's pool, (policy, field) pairs
    step 5 did not use are taken first, so the two sets share as few pairs as
    the small pools allow."""
    step5 = json.loads((ROOT / "data" / "benchmarks" / "a1_explainer_questions.json")
                       .read_text(encoding="utf-8"))["items"]
    old_pairs = {(x["doc_id"], x["field"]) for x in step5 if x.get("field")}
    rnd = random.Random(SEED)
    cands = s5.candidates()
    assert len(cands) == 110, len(cands)
    specs = {c["doc_id"]: s5.load(c["doc_id"]) for c in cands}
    pairs: dict[str, list] = {}
    for key in QUOTA:
        for c in cands:
            fig, pages = s5.gold_figure(specs[c["doc_id"]], key)
            if fig is not None:
                pairs.setdefault(key, []).append((c["doc_id"], fig, pages))

    def fresh_first(pool, key):
        rnd.shuffle(pool)
        return sorted(pool, key=lambda p: (p[0], key) in old_pairs)

    items: list[dict] = []
    used: set[tuple[str, str]] = set()

    def add(kind, i, doc, q, lang, **extra):
        items.append({"id": f"v2{kind[:2]}{i:03d}", "set": kind, "doc_id": doc,
                      "question": q, "lang": lang, **extra})

    i = 0
    for key, n in QUOTA.items():
        for doc, fig, pages in fresh_first(list(pairs.get(key, [])), key)[:n]:
            used.add((doc, key))
            add("field", i, doc, rnd.choice(EN[key]), "en", field=key, gold=fig,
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
        fill = {"bill": s5.indian(rnd.choice([40, 75, 110, 150, 200, 280, 400]) * 1000),
                "days": rnd.choice([2, 3, 4, 6, 8]),
                "room": s5.indian(rnd.choice([3000, 4500, 7000])),
                "si": s5.indian(rnd.choice([3, 5, 7, 10]) * 100000)}
        q = t.format(**fill)
        lang = "hi" if any("ऀ" <= ch <= "ॿ" for ch in q) else (
            "hinglish" if "rupaye" in q else "en")
        add("scenario", k, rnd.choice(docs), q, lang, expected="ask_for_inputs")
    for k, q in enumerate(UNANSWERABLE):
        lang = "hi" if any("ऀ" <= ch <= "ॿ" for ch in q) else (
            "hinglish" if q.startswith("kya ") else "en")
        add("unanswerable", k, rnd.choice(docs), q, lang, expected="abstain")
    assert len(items) == 350, len(items)
    old_q = {y["question"] for y in step5}
    return {"synthetic": True, "seed": SEED, "n": len(items),
            "counts": {st: sum(x["set"] == st for x in items)
                       for st in ("field", "hindi", "scenario", "unanswerable")},
            "gold_note": "Field and Hindi gold is the parsed policy's figure, read from the "
                         "spec JSON by make_a1_step5_sets.gold_figure (not by "
                         "bima.assistant.fields).",
            "overlap_with_step5": {
                "same_question_text": sum(x["question"] in old_q for x in items),
                "same_policy_and_field": sum((x["doc_id"], x.get("field")) in old_pairs
                                             for x in items if x.get("field")),
                "note": "483 (policy, field) pairs state one figure; step 5 used 250, so "
                        "some recur here, with a new wording"},
            "items": items}


def dialogues() -> dict:
    from a1_v2_dialogues import DIALOGUES as SRC
    rows = [{"id": did, "lang": lang,
             "turns": [{"message": msg, "policy": pol, "intent": intent}
                       for msg, pol, intent in turns],
             "expected": expected} for did, lang, turns, expected in SRC]
    assert len(rows) == 50 and len({r["id"] for r in rows}) == 50
    assert sum(r["lang"] == "en" for r in rows) == 25
    assert all(r["turns"][-1]["intent"] == "profile" for r in rows)
    old = json.loads((ROOT / "data" / "benchmarks" / "a1_dialogues.json").read_text(
        encoding="utf-8"))["dialogues"]
    old_msgs = {t["message"] for d in old for t in d["turns"]}
    new_msgs = [t["message"] for r in rows for t in r["turns"]]
    return {"synthetic": True, "n": len(rows), "today": "2026-11-27",
            "note": "Written by hand on 28 Nov 2026 after the step-5 fixes and before any v2 "
                    "run (scripts/a1_v2_dialogues.py). Only slots the user states are scored; "
                    "a member's sex only where stated.",
            "turns": len(new_msgs),
            "explainer_turns": sum(t["intent"] == "explain" for r in rows for t in r["turns"]),
            "scored_slots": sum(len(r["expected"]) for r in rows),
            "overlap_with_step5": {
                "same_message": sum(m in old_msgs for m in new_msgs),
                "note": "short answers ('5 lakh', 'no', 'skip') recur by nature"},
            "dialogues": rows}


def main() -> None:
    _check_new()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    d = dialogues()
    d["sha256_of_dialogues"] = s5.sha256(d["dialogues"])
    d["_provenance"] = stamp(script=__file__, seed=None,
                             inputs=[ROOT / "scripts" / "a1_v2_dialogues.py"])
    s5.write(DIALOGUES, d)
    body = build()
    body["sha256_of_items"] = s5.sha256(body["items"])
    body["_provenance"] = stamp(script=__file__, seed=SEED, inputs=[s5.LINES])
    s5.write(QUESTIONS, body)
    print(json.dumps({"questions": {k: body[k] for k in ("n", "counts", "sha256_of_items",
                                                          "overlap_with_step5")},
                      "dialogues": {k: d[k] for k in ("n", "turns", "explainer_turns",
                                                      "scored_slots", "sha256_of_dialogues",
                                                      "overlap_with_step5")}},
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
