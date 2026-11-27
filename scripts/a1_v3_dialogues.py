"""The 50 A1 v3 dialogues (synthetic), generated from a structured household with a seed.

Written 28 Nov 2026, before any v3 run, by an agent that has not seen the
v3-era fixes (the deterministic sex fill and the scenario-question rule).
``scripts/make_a1_v3_sets.py`` calls :func:`generate`, checks the result
against the step-5 and v2 dialogues, writes ``data/benchmarks/a1_v3/``
``a1_dialogues.json`` and hashes it.

Same row format and scoring as step 5 and v2 (``scripts/a1_step5_dialogues.py``,
``scripts/a1_v2_dialogues.py``): turns (message, selected policy or None, the
turn's intent) and ``expected``, the profile the dialogue conveys. Step 5 and
v2 were written by hand; v3 is drawn by this generator, so **the truth labels
are the generator's structured input**, never a reading of the text:

* each member is drawn as (relation, age); the phrase that renders the member
  is picked from a table that says whether it states the sex and how
  (``relation``: a relation word with a sex, "grandmother", "चाचा";
  ``grammar``: the Hindi verb or possessive, "34 साल की हूँ", "meri partner";
  ``explicit``: "a 40-year-old woman", "male", "लड़की"; or ``None``);
* a member's sex is in ``expected`` only when its phrase states it, as in v2;
  where a phrase is ambiguous ("बच्चा", "partner", "me") the sex is left out, so
  it is never scored;
* every other slot is in ``expected`` exactly when a sentence for it was added.

Every age is attached to its member in the same phrase (v2en05's "my wife and
I are 31 and 30" was a gold error), and every optional slot is said in a full
sentence, so no answer depends on the order the system asks its questions.
Every dialogue ends on an advisor (profile) turn with members and sum insured
already given.
"""
from __future__ import annotations

import random

SEED = 20261130

#: Policies the explainer turns ask about: drawn in ``make_a1_v3_sets`` from the
#: 110 standalone wordings, excluding step 5's six and v2's six.
P, X = "profile", "explain"

# --------------------------------------------------------------- members
#: relation -> (sex of the person, English phrases, Devanagari, Hinglish).
#: A phrase is (text, how the sex is stated). ``{a}`` is the age.
REL = {
    "wife": ("female", [("my wife ({a})", "relation"), ("my wife, aged {a}", "relation")],
             [("पत्नी {a}", "relation"), ("मेरी पत्नी {a} साल की", "relation")],
             [("wife {a}", "relation"), ("biwi {a}", "relation")]),
    "husband": ("male", [("my husband ({a})", "relation"), ("my husband, {a}", "relation")],
                [("पति {a}", "relation"), ("मेरे पति {a} साल के", "relation")],
                [("pati {a}", "relation"), ("husband {a}", "relation")]),
    "son": ("male", [("my son ({a})", "relation"), ("my son aged {a}", "relation")],
            [("बेटा {a}", "relation"), ("बेटा {a} साल का", "relation")],
            [("beta {a}", "relation"), ("mera beta {a} saal ka", "relation")]),
    "daughter": ("female", [("my daughter ({a})", "relation"),
                            ("my daughter aged {a}", "relation")],
                 [("बेटी {a}", "relation"), ("बेटी {a} साल की", "relation")],
                 [("beti {a}", "relation"), ("meri beti {a} saal ki", "relation")]),
    "father": ("male", [("my father ({a})", "relation"), ("my dad, {a}", "relation")],
               [("पिताजी {a}", "relation"), ("पापा {a} के", "relation")],
               [("papa {a}", "relation"), ("pitaji {a}", "relation")]),
    "mother": ("female", [("my mother ({a})", "relation"), ("my mum, {a}", "relation")],
               [("माँ {a}", "relation"), ("मम्मी {a} की", "relation")],
               [("mummy {a}", "relation"), ("maa {a}", "relation")]),
    "father_in_law": ("male", [("my father-in-law ({a})", "relation")],
                      [("ससुर {a}", "relation")], [("sasur ji {a}", "relation")]),
    "mother_in_law": ("female", [("my mother-in-law ({a})", "relation")],
                      [("सास {a}", "relation")], [("saas {a}", "relation")]),
    "grandfather": ("male", [("my grandfather ({a})", "relation"),
                             ("my grandpa, {a}", "relation")],
                    [("दादा {a}", "relation"), ("नाना {a}", "relation")],
                    [("dada {a}", "relation"), ("nana ji {a}", "relation")]),
    "grandmother": ("female", [("my grandmother ({a})", "relation"),
                               ("my granny, {a}", "relation")],
                    [("दादी {a}", "relation"), ("नानी {a}", "relation")],
                    [("dadi {a}", "relation"), ("nani {a}", "relation")]),
    "brother": ("male", [("my brother ({a})", "relation"),
                         ("my younger brother, {a}", "relation")],
                [("भाई {a}", "relation")], [("bhai {a}", "relation")]),
    "sister": ("female", [("my sister ({a})", "relation"),
                          ("my elder sister, {a}", "relation")],
               [("बहन {a}", "relation")], [("behen {a}", "relation")]),
    "uncle": ("male", [("my uncle ({a})", "relation")],
              [("चाचा {a}", "relation"), ("मामा {a}", "relation")],
              [("chacha {a}", "relation"), ("mama ji {a}", "relation")]),
    "aunt": ("female", [("my aunt ({a})", "relation")],
             [("चाची {a}", "relation"), ("मौसी {a}", "relation"), ("बुआ {a}", "relation")],
             [("chachi {a}", "relation"), ("mausi {a}", "relation")]),
    "nephew": ("male", [("my nephew ({a})", "relation")], [("भतीजा {a}", "relation")],
               [("bhatija {a}", "relation")]),
    "niece": ("female", [("my niece ({a})", "relation")], [("भतीजी {a}", "relation")],
              [("bhatiji {a}", "relation")]),
}

#: Neutral relations: the phrase decides whether a sex is stated. Each entry is
#: (text, how, sex) with sex None where the phrase does not state one.
NEUTRAL = {
    "self": {
        "en": [("me ({a})", None, None), ("myself, {a}", None, None),
               ("myself ({a}, female)", "explicit", "female"),
               ("myself ({a}, male)", "explicit", "male")],
        "hi": [("मैं {a}", None, None), ("मेरी उम्र {a} साल", None, None),
               ("मैं {a} साल का हूँ", "grammar", "male"),
               ("मैं {a} साल की हूँ", "grammar", "female"),
               ("मैं {a} साल की महिला हूँ", "explicit", "female"),
               ("मैं {a} साल का पुरुष हूँ", "explicit", "male")],
        "hinglish": [("main {a}", None, None), ("meri age {a}", None, None),
                     ("main {a} saal ka hoon", "grammar", "male"),
                     ("main {a} saal ki hoon", "grammar", "female"),
                     ("main {a} saal ki mahila hoon", "explicit", "female")],
    },
    "partner": {
        "en": [("my partner ({a})", None, None), ("my spouse, {a}", None, None),
               ("my partner, a {a}-year-old woman", "explicit", "female"),
               ("my partner, a {a}-year-old man", "explicit", "male")],
        "hi": [("जीवनसाथी {a}", None, None)],
        "hinglish": [("partner {a}", None, None),
                     ("meri partner {a} ki hai", "grammar", "female")],
    },
    "child": {
        "en": [("my child aged {a}", None, None), ("a kid of {a}", None, None),
               ("a girl aged {a}", "explicit", "female"),
               ("a boy aged {a}", "explicit", "male")],
        "hi": [("बच्चे की उम्र {a}", None, None),
               ("{a} साल की एक लड़की", "explicit", "female"),
               ("{a} साल का एक लड़का", "explicit", "male")],
        "hinglish": [("bachcha {a} saal", None, None),
                     ("ek ladki {a} saal ki", "explicit", "female"),
                     ("ek ladka {a} saal ka", "explicit", "male")],
    },
}


def _household(rnd: random.Random) -> list[tuple[str, int]]:
    """A household as (relation, age) pairs; ``self`` first when present."""
    kind = rnd.choice(["single", "couple", "couple_kids", "couple_kids", "parents",
                       "self_parent", "one_relative", "one_relative", "single_parent",
                       "couple_parent"])
    me = rnd.randint(23, 58)
    spouse = rnd.choice(["wife", "husband", "partner", "wife", "husband"])
    sp_age = max(21, me + rnd.randint(-5, 5))

    def kids(n):
        top = max(1, min(20, me - 20))
        return [(rnd.choice(["son", "daughter", "child"]), rnd.randint(1, top))
                for _ in range(n)]

    if kind == "single":
        return [("self", me)]
    if kind == "couple":
        return [("self", me), (spouse, sp_age)]
    if kind == "couple_kids":
        return [("self", me), (spouse, sp_age), *kids(rnd.randint(1, 3))]
    if kind == "single_parent":
        return [("self", me), *kids(rnd.randint(1, 2))]
    if kind == "parents":
        a = rnd.randint(56, 82)
        first, second = rnd.choice([("father", "mother"), ("father_in_law", "mother_in_law")])
        if rnd.random() < 0.3:
            return [(rnd.choice([first, second]), a)]
        return [(first, a), (second, max(50, a + rnd.randint(-6, 2)))]
    if kind == "self_parent":
        return [("self", me), (rnd.choice(["father", "mother"]),
                               min(90, me + rnd.randint(22, 34)))]
    if kind == "couple_parent":
        return [("self", me), (spouse, sp_age),
                (rnd.choice(["father", "mother", "mother_in_law", "father_in_law"]),
                 min(90, me + rnd.randint(24, 32)))]
    rel = rnd.choice(["grandfather", "grandmother", "brother", "sister", "uncle", "aunt",
                      "nephew", "niece", "son", "daughter"])
    age = {"grandfather": (70, 88), "grandmother": (70, 88), "brother": (18, 45),
           "sister": (18, 45), "uncle": (48, 76), "aunt": (48, 76), "nephew": (2, 20),
           "niece": (2, 20), "son": (18, 30), "daughter": (18, 30)}[rel]
    return [(rel, rnd.randint(*age))]


def _phrase(rnd, rel: str, age: int, style: str, avoid: str | None = None
            ) -> tuple[str, str | None, str | None]:
    """(text, how the sex is stated, sex stated) for one member. ``avoid``: a
    sex the phrase must not state (the user beside a wife is not "female")."""
    if rel in NEUTRAL:
        text, how, sex = rnd.choice([x for x in NEUTRAL[rel][style] if avoid is None or x[2] != avoid])
        return text.format(a=age), how, sex
    sex, en, hi, hing = REL[rel]
    text, how = rnd.choice({"en": en, "hi": hi, "hinglish": hing}[style])
    return text.format(a=age), how, sex


def _join(parts: list[str], style: str) -> str:
    if len(parts) == 1:
        return parts[0]
    word = {"en": "and", "hi": "और", "hinglish": "aur"}[style]
    return ", ".join(parts[:-1]) + f" {word} " + parts[-1]


EN_FRAMES = ["I need health insurance for {L}.", "Please compare plans that would cover {L}.",
             "Looking for a family policy: {L}.", "Can you find cover for {L}?",
             "The policy is for {L}."]
HI_FRAMES = ["इनके लिए पॉलिसी चाहिए: {L}।", "परिवार में ये लोग हैं: {L}।",
             "{L} — इनके लिए स्वास्थ्य बीमा देखना है।"]
HING_FRAMES = ["policy chahiye: {L}", "hum log: {L}, sabke liye cover chahiye",
               "{L}, inke liye health insurance dikhao"]

# ------------------------------------------------------------ sum insured
EN_NUM = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
          10: "ten", 12: "twelve", 15: "fifteen", 20: "twenty", 25: "twenty-five",
          50: "fifty"}
HI_NUM = {2: "दो", 3: "तीन", 4: "चार", 5: "पाँच", 6: "छह", 7: "सात", 8: "आठ", 10: "दस",
          12: "बारह", 15: "पंद्रह", 20: "बीस", 25: "पच्चीस", 50: "पचास"}
SI_EN = ["{n} lakh", "A sum insured of {n} lakh, please.", "{w} lakh of cover.",
         "I'll take {n} lakh as the cover amount.", "I'd like cover of {w} lakh rupees."]
SI_HI = ["{n} लाख", "कवर {n} लाख का होना चाहिए।", "{w} लाख का कवर चाहिए।"]
SI_HING = ["{n} lakh", "{n} lakh ka cover chahiye", "cover {n} lakh ka rakhna"]
SI_CRORE = {"en": ["One crore of cover.", "1 crore"], "hi": ["एक करोड़ का कवर"],
            "hinglish": ["1 crore ka cover"]}


def _si(rnd, style: str) -> tuple[int, str]:
    if rnd.random() < 0.06:
        return 10_000_000, rnd.choice(SI_CRORE[style])
    n = rnd.choice(list(EN_NUM))
    t = rnd.choice({"en": SI_EN, "hi": SI_HI, "hinglish": SI_HING}[style])
    w = {"en": EN_NUM, "hi": HI_NUM, "hinglish": EN_NUM}[style][n]
    return n * 100_000, t.format(n=n, w=w)


# ------------------------------------------------------------ optional slots
#: slot -> value -> {style: [sentences]}
OPTIONAL = {
    "plans_child": {
        True: {"en": ["We hope to have a baby in the next year or two.",
                      "We're planning to have a child soon."],
               "hi": ["अगले साल बच्चे की योजना है।"],
               "hinglish": ["hum baby plan kar rahe hain agle saal"]},
        False: {"en": ["We aren't planning any more children.",
                       "No pregnancy is planned for us."],
                "hi": ["बच्चे की कोई योजना नहीं है।"],
                "hinglish": ["aur bachcha plan nahi hai"]},
    },
    "room_rate": {r: {"en": [f"Our nearest hospital charges about {r} a day for a room.",
                             f"Rooms in our local hospital are roughly ₹{r} per day."],
                      "hi": [f"यहाँ अस्पताल का कमरा लगभग {r} रुपये रोज़ का है।"],
                      "hinglish": [f"yahan room ka kiraya {r} rupaye roz hai"]}
                  for r in (1800, 2500, 3200, 4500, 5500, 7000)},
    "price_level": {
        1: {"en": ["Hospital prices here are about the same as CGHS rates."],
            "hi": ["यहाँ अस्पताल लगभग CGHS दर ही लेते हैं।"],
            "hinglish": ["yahan hospital CGHS jitna hi rate lete hain"]},
        1.5: {"en": ["Hospitals here charge about one and a half times the CGHS rate."],
              "hi": ["यहाँ अस्पताल CGHS दर का डेढ़ गुना लेते हैं।"],
              "hinglish": ["hospital CGHS ka dedh guna charge karte hain"]},
        2: {"en": ["Our private hospitals cost about two times what CGHS pays."],
            "hi": ["यहाँ अस्पताल CGHS दर का दोगुना लेते हैं।"],
            "hinglish": ["hospital CGHS se do guna lete hain"]},
        3: {"en": ["Our hospitals charge around three times CGHS prices."],
            "hi": ["यहाँ अस्पताल CGHS से तीन गुना महँगे हैं।"],
            "hinglish": ["yahan ke hospital CGHS ke rate ka teen guna maangte hain"]},
    },
    "sector": {"rural": {"en": ["We live in a village.", "Our home is in a rural district."],
                         "hi": ["हम गाँव में रहते हैं।"],
                         "hinglish": ["hum gaon mein rehte hain"]}},
    "requires_restoration": {
        True: {"en": ["I need the sum insured restored after a claim."],
               "hi": ["क्लेम के बाद बीमा राशि फिर से भरने वाली (restoration) पॉलिसी चाहिए।"],
               "hinglish": ["restoration benefit zaroor chahiye"]},
        False: {"en": ["Restoration of the cover is not needed."],
                "hi": ["restoration ज़रूरी नहीं है।"],
                "hinglish": ["restoration ki zarurat nahi hai"]},
    },
    "criterion": {
        "lowest_premium": {"en": ["Sort them by the cheapest premium.",
                                  "Show the lowest premium first."],
                           "hi": ["सबसे कम प्रीमियम वाली पहले दिखाइए।"],
                           "hinglish": ["sabse kam premium wali pehle dikhao"]},
        "lowest_out_of_pocket": {
            "en": ["Rank them by how little I'd pay out of pocket on a claim."],
            "hi": ["जिसमें क्लेम पर जेब से सबसे कम देना पड़े, वह पहले दिखाइए।"],
            "hinglish": ["claim pe jeb se sabse kam dena pade, woh pehle"]},
        "lowest_expected_out_of_pocket": {
            "en": ["Order them by my expected cost per year."],
            "hi": ["साल भर के अनुमानित खर्च के हिसाब से क्रम लगाइए।"],
            "hinglish": ["har saal ke expected kharche se order karo"]},
    },
}

#: Field questions for the explainer turns inside dialogues (not gold-scored;
#: only the turn's intent is).
EXPLAIN = {"en": ["What does this plan say about the room rent limit?",
                  "Can you tell me the waiting period for existing diseases in this policy?",
                  "How many days after discharge does this policy cover?",
                  "Does this one have any co-payment?",
                  "What is the ambulance limit in this wording?"],
           "hi": ["इस पॉलिसी में आईसीयू की सीमा क्या लिखी है?",
                  "इसमें पुरानी बीमारी कितने समय बाद कवर होती है?"],
           "hinglish": ["is policy mein co-payment kitna likha hai?",
                        "isme ambulance ka kitna milta hai?"]}


#: A household of one, the user: (text, how the sex is stated, sex).
SINGLE = {
    "en": [("I'm {a} and need a health plan for myself.", None, None),
           ("Health cover for just me, please. I'm {a}.", None, None),
           ("Health insurance for me alone: I'm a woman of {a}.", "explicit", "female"),
           ("Health insurance for me alone: I'm a man of {a}.", "explicit", "male"),
           ("A plan for myself: {a}, female.", "explicit", "female")],
    "hi": [("सिर्फ़ अपने लिए बीमा लेना है, उम्र {a} साल।", None, None),
           ("मैं {a} साल का हूँ, अपने लिए पॉलिसी चाहिए।", "grammar", "male"),
           ("मैं {a} साल की हूँ, अपने लिए बीमा चाहिए।", "grammar", "female"),
           ("मैं {a} साल की महिला हूँ, मुझे हेल्थ पॉलिसी चाहिए।", "explicit", "female")],
    "hinglish": [("akele mere liye cover dhoondhna hai, umar {a}", None, None),
                 ("sirf apne liye cover chahiye, main {a} saal ka hoon", "grammar", "male"),
                 ("main {a} saal ki hoon, mujhe health cover chahiye", "grammar", "female")],
}


def _members(rnd, style: str) -> tuple[str, list[dict], list[str | None], list]:
    house = _household(rnd)
    if len(house) == 1 and house[0][0] == "self":
        text, how, sex = rnd.choice(SINGLE[style])
        age = house[0][1]
        return text.format(a=age), [{"age": age, **({"sex": sex} if how else {})}],             [how], house
    rels = {r for r, _ in house}
    avoid = "male" if "husband" in rels else "female" if "wife" in rels else None
    parts, exp, hows = [], [], []
    for rel, age in house:
        text, how, sex = _phrase(rnd, rel, age, style, avoid if rel in ("self", "partner")
                                 else None)
        if rel == "self":
            avoid = sex     # a partner is not given the user's stated sex
        parts.append(text)
        exp.append({"age": age, **({"sex": sex} if how else {})})
        hows.append(how)
    frame = rnd.choice({"en": EN_FRAMES, "hi": HI_FRAMES, "hinglish": HING_FRAMES}[style])
    return frame.format(L=_join(parts, style)), exp, hows, house


def one(rnd, did: str, lang: str, style: str, explain_policies: list[str]) -> tuple:
    msg, members, hows, house = _members(rnd, style)
    si, si_text = _si(rnd, style)
    expected: dict = {"members": members, "sum_insured": si}
    turns = []
    if rnd.random() < 0.2:      # sum insured in the first message
        sep = {"en": " ", "hi": " ", "hinglish": ", "}[style]
        turns.append((msg + sep + si_text, None, P))
    else:
        turns += [(msg, None, P), (si_text, None, P)]
    rels = {r for r, _ in house}
    couple = "self" in rels and rels & {"wife", "husband", "partner"}
    pool = ["room_rate", "price_level", "criterion", "requires_restoration", "sector"]
    if couple and house[0][1] <= 42:
        pool += ["plans_child", "plans_child"]
    extra = []
    for slot in rnd.sample(pool, k=rnd.choice([0, 1, 1, 2, 2, 3])):
        if slot in expected:
            continue
        value = rnd.choice(list(OPTIONAL[slot]))
        expected[slot] = value
        extra.append((rnd.choice(OPTIONAL[slot][value][style]), None, P))
    if rnd.random() < 0.3 and explain_policies:
        q = rnd.choice(EXPLAIN[style])
        extra.insert(rnd.randint(0, len(extra)), (q, rnd.choice(explain_policies), X))
    if extra and extra[-1][2] == X:
        extra.append(({"en": "Okay, show me the plans that fit.",
                       "hi": "ठीक है, अब उपयुक्त पॉलिसियाँ दिखाइए।",
                       "hinglish": "theek hai, ab fit hone wali policies dikhao"}[style],
                      None, P))
    turns += extra
    if style == "en":
        turns = [(t[0][0].upper() + t[0][1:], *t[1:]) for t in turns]
    return did, lang, turns, expected, {"sex_stated_by": hows, "style": style}


def generate(explain_policies: list[str], seed: int = SEED) -> list[tuple]:
    """50 dialogues: 25 English, then 25 Hindi (13 Devanagari, 12 Hinglish)."""
    rnd = random.Random(seed)
    out = []
    for k in range(25):
        out.append(one(rnd, f"v3en{k + 1:02d}", "en", "en", explain_policies))
    for k in range(25):
        style = "hi" if k % 2 == 0 else "hinglish"
        out.append(one(rnd, f"v3hi{k + 1:02d}", "hi", style, explain_policies))
    return out
