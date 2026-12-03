"""Which catalogue fields a question asks about: a field-synonym table (29 Nov 2026).

Replaces the raw substring keywords (``"ped" in q`` matched "capped"). Each field
has a list of rules; a rule is either

* a **phrase**, matched on word boundaries in the lower-cased question. Latin
  words must end where the phrase ends unless it ends in ``*`` ("pregnan*" also
  matches "pregnancy"); a hyphen in a phrase matches a hyphen, a space or
  nothing ("co-pay" matches "co pay", "copay"). Devanagari must *start* at a
  word start and may inflect after it ("किराय" matches "किराये"), since Hindi
  needs no tokeniser this way; or
* an **all-of** rule: a tuple of phrase groups, each group a tuple of phrases,
  that matches when every group has a match ("before"/"prior" with
  "admitted"/"admission" and an expense word, for pre-hospitalisation).

A few precedence rules follow the table (``route``): a sub-limit question about
a named disease is not also its waiting period unless it asks about waiting;
cashless and intimation questions are not pre-hospitalisation questions; a
restoration or bonus question does not also bring the sum-insured note; an ICU
room question is not a room-rent question. "Waiting" with no kind asks for every
waiting period read, as before.

Built on 29 Nov 2026 from the chatbot diagnosis
(``reports/review/CHATBOT_DIAGNOSIS.md``), tuned on the hand-written
development set ``data/benchmarks/a1_dev_routing`` (not a test set). The locked
A1 v3 result is unchanged by this table; a claim about it needs a fresh v4 test.
"""
from __future__ import annotations

import re
from functools import lru_cache

_DV = "ऀ-ॿ"
Rule = str | tuple[tuple[str, ...], ...]

#: Disease and procedure names usually on a policy's specified-disease list.
DISEASES: tuple[str, ...] = (
    "cataract*", "hernia*", "knee replacement", "joint replacement", "hip replacement",
    "gallbladder", "gall bladder", "gallstone*", "gall stone*", "kidney stone*",
    "stone*", "piles", "haemorrhoid*", "hemorrhoid*", "fistula*", "fissure*", "sinus*",
    "tonsil*", "adenoid*", "hysterectomy", "fibroid*", "varicose", "prostate",
    "मोतियाबिंद", "हर्निया", "पथरी", "बवासीर", "घुटन", "kidney ki pathri", "pathri",
    "motiyabind")
#: Long-standing conditions people name when they mean the pre-existing wait.
CONDITIONS: tuple[str, ...] = (
    "diabetes", "diabetic", "sugar", "bp", "blood pressure", "hypertension", "thyroid",
    "asthma", "heart condition*", "heart problem*", "heart disease*", "cholesterol",
    "डायबिटीज", "शुगर", "मधुमेह", "बीपी", "ब्लड प्रेशर", "थायराइड", "दमा")
_LIMIT_CUES = ("limit*", "cap", "caps", "capped", "maximum", "max", "upto", "up to",
               "sub-limit*", "how much", "amount", "payout", "सीमा", "लिमिट", "kitna paisa")
_WAIT_CUES = ("wait*", "how long", "when", "after how many", "how many months", "how soon",
              "kab", "कब", "इंतज़ार", "इंतजार", "महीने", "mahine", "months")
_EXPENSE = ("test*", "scan*", "expens*", "cost*", "bill*", "medicine*", "medicat*",
            "doctor*", "visit*", "consult*", "pay", "paid", "reimburs*", "covered", "cover",
            "charges", "pharmacy", "जाँच", "जांच", "टेस्ट", "खर्च", "दवा", "पैसा", "paisa",
            "kharcha", "kharch", "dawai", "dawa")
_ADMIT = ("admit*", "admission", "hospitalised", "hospitalized", "hospitalisation",
          "hospitalization")

SYNONYMS: dict[str, tuple[Rule, ...]] = {
    "room_rent": (
        "room rent", "room charge*", "room limit", "room category", "which room", "room",
        "rooms", "bed", "beds", "ward", "suite", "कमरे", "कमरा", "किराय", "किराए", "रूम", "बेड",
        "kamra", "kamre", "kiraya", "kiraye"),
    "icu": ("icu", "iccu", "intensive care", "critical care", "आईसीयू", "आई सी यू"),
    "co_pay": (
        "co-pay*", "co-share", "सह-भुगतान", "सह भुगतान", "को-पे",
        (("percent*", "%", "part", "portion", "share", "हिस्सा", "प्रतिशत", "परसेंट", "fraction"),
         ("claim*", "bill*", "bear", "myself", "deduct*", "खुद", "क्लेम", "दावे", "दावा", "बिल"))),
    "deductible": (
        "deductible*", "कटौती योग्य",
        (("amount", "pay first"), ("before the insurer", "before insurance", "before they",
                                   "starts paying", "start paying", "kicks in"))),
    "waiting_initial": (
        "initial waiting", "initial wait*", "first 30 days", "30 day*", "30-day", "शुरुआती",
        (("after buying", "after purchase", "after i buy", "straight after", "right after",
          "immediately after", "after taking the policy", "first month", "policy lene ke",
          "खरीदने के बाद", "पॉलिसी लेने के", "नई पॉलिसी"),
         ("claim*", "covered", "cover", "wait*", "illness*", "period", "क्लेम", "दावा", "कवर"))),
    "waiting_ped": (
        "pre-existing", "preexisting", "ped", "peds", "existing disease*", "existing illness*",
        "existing condition*", "existing problem*", "existing ailment*", "already has",
        "already have", "already had", "already suffer*", "from before", "chronic", "पहले से मौजूद", "पहले से", "पुरानी बीमारी", "पहले की बीमारी",
        "purani bimari", "pehle se", *CONDITIONS),
    "waiting_specific": (
        "specific disease*", "specified disease*", "specific illness*", "specified illness*",
        "listed illness*", "listed disease*", "specific ailment*", "named ailment*",
        "specified procedure*", "विशेष बीमारी", *DISEASES),
    "waiting_maternity": (
        "maternity", "pregnan*", "delivery", "deliveries", "childbirth", "child birth", "baby",
        "babies", "c-section", "caesarean", "cesarean", "मातृत्व", "प्रसव", "गर्भ", "डिलीवरी",
        "बच्चे के जन्म", "बच्चे का जन्म", "janam"),
    "pre_hospitalisation": (
        "pre-hospitali*", "pre-admission", "prior to admission", "prior to hospitali*",
        "भर्ती से पहले", "भर्ती होने से पहले", "भर्ती के पहले", "bharti se pehle",
        "bharti hone se pehle", "admit hone se pehle", "admit se pehle",
        (("before", "prior"), _ADMIT, _EXPENSE)),
    "post_hospitalisation": (
        "post-hospitali*", "after discharge", "post-discharge", "once discharged",
        "after being discharged", "छुट्टी के बाद", "डिस्चार्ज के बाद", "घर आने के बाद",
        "घर जाने के बाद", "अस्पताल से छुट्टी", "discharge ke baad", "ghar aane ke baad",
        "ghar aane ke bad", "ghar jane ke baad", "chhutti ke baad",
        (("after", "once", "post"),
         ("discharge*", "go home", "going home", "leave the hospital", "leaving the hospital",
          "leave hospital", "leaving hospital", "get home", "back home", "come home",
          "coming home"))),
    "day_care": (
        "day care", "daycare", "डे केयर", "overnight", "same day", "few hours",
        "less than 24 hours", "under 24 hours", "without admission", "without being admitted",
        "without staying", "dialysis", "chemotherapy", "chemo", "रात भर", "24 घंटे से कम",
        "बिना भर्ती", "भर्ती के बिना"),
    "ayush": ("ayush", "ayurved*", "homeopath*", "homoeopath*", "unani", "siddha",
              "naturopath*", "yoga", "आयुष", "आयुर्वेद", "होम्योपैथ", "यूनानी"),
    "domiciliary": ("domiciliary", "at home", "home treatment", "home care",
                    "treatment at home", "घर पर", "ghar par", "ghar pe"),
    "restoration": (
        "restoration", "restore*", "recharge*", "reinstat*", "refill*", "बहाली",
        (("sum insured", "cover", "coverage", "limit", "बीमा राशि", "कवर", "amount"),
         ("run out", "runs out", "ran out", "used up", "use it all", "exhaust*", "finish*",
          "khatam", "खत्म", "ख़त्म", "dobara", "दोबारा", "reset"))),
    "cumulative_bonus": (
        "bonus", "no claim", "no-claim", "ncb", "claim-free", "बोनस",
        (("don't claim", "do not claim", "not claiming", "without claim*", "without a claim",
          "no claims", "claim nahi", "क्लेम नहीं", "दावा नहीं"),
         ("cover", "sum insured", "increase*", "go up", "goes up", "grow*", "reward*",
          "benefit", "बढ़", "badh", "कवर", "extra"))),
    "ambulance": ("ambulance*", "एम्बुलेंस", "एंबुलेंस", "ऐम्बुलेंस"),
    "sub_limits": ("sub-limit*", "उप-सीमा", (DISEASES, _LIMIT_CUES)),
    "exclusions": ("exclusion*", "excluded", "exclude*", "not covered", "never pay",
                   "won't pay", "will not pay", "not payable", "अपवाद", "कवर नहीं",
                   "cover nahi", "शामिल नहीं"),
    "cashless_preauth": ("cashless", "pre-auth*", "pre-approval", "prior approval",
                         "approval in advance", "advance approval", "network hospital*",
                         "कैशलेस", "पूर्व-अनुमति"),
    "emergency_intimation": ("emergency", "emergencies", "rushed", "आपात", "इमरजेंसी"),
    "planned_intimation": (
        "planned admission", "planned hospitali*", "नियोजित",
        (("planned", "scheduled", "pre-planned"),
         ("inform*", "intimat*", "notify", "tell", "let them know", "told", "admission",
          "surgery", "operation"))),
    "document_submission": ("document*", "papers", "submit*", "reimbursement", "claim form",
                            "send the bills", "file a claim", "file the claim", "दस्तावेज़",
                            "दस्तावेज", "कागज़", "कागज", "kagaz"),
    "sum_insured": ("sum insured", "cover amount", "coverage amount", "amount of cover",
                    "how much cover", "बीमा राशि", "सम इंश्योर्ड"),
}

#: "Waiting" with no kind: every waiting period read.
WAITING: tuple[str, ...] = ("waiting period", "wait period", "waiting time", "waiting", "wait",
                            "प्रतीक्षा अवधि", "प्रतीक्षा", "intezaar", "इंतज़ार", "इंतजार")
WAITING_KEYS = ("waiting_initial", "waiting_ped", "waiting_specific", "waiting_maternity")
#: "Inform the insurer" with neither "emergency" nor "planned": both rules.
_INFORM = (("inform*", "intimat*", "notify", "let them know", "tell the insurer",
            "tell the company", "be told"),
           ("insurer", "insurance company", "company", "them", "tpa", "बीमा कंपनी"))


@lru_cache(maxsize=4096)
def _compile(phrase: str) -> re.Pattern:
    star = phrase.endswith("*")
    p = phrase.rstrip("*").lower()
    parts = []
    for word in p.split():
        bits = [re.escape(b) for b in word.split("-")]
        parts.append(r"[-\s]?".join(bits))
    body = r"\s+".join(parts)
    devanagari_end = bool(re.search(f"[{_DV}]$", p))
    right = "" if (star or devanagari_end) else rf"(?![\w{_DV}])"
    return re.compile(rf"(?<![\w{_DV}]){body}{right}")


def phrase_matches(phrase: str, text: str) -> bool:
    """``phrase`` in ``text`` (already lower-cased) on the boundaries above."""
    return _compile(phrase).search(text) is not None


def _any(phrases, text: str) -> bool:
    return any(phrase_matches(p, text) for p in phrases)


def rule_matches(rule: Rule, text: str) -> bool:
    if isinstance(rule, str):
        return phrase_matches(rule, text)
    return all(_any(group, text) for group in rule)


def route(question: str) -> list[str]:
    """The catalogue fields ``question`` asks about, in catalogue order."""
    q = question.lower()
    hits = [k for k, rules in SYNONYMS.items() if any(rule_matches(r, q) for r in rules)]
    if (not {"emergency_intimation", "planned_intimation"} & set(hits)
            and rule_matches(_INFORM, q)):
        hits += ["emergency_intimation", "planned_intimation"]
    # A named disease with a limit word is a sub-limit question, not its wait,
    # unless it asks about waiting too.
    if "sub_limits" in hits and "waiting_specific" in hits and not _any(_WAIT_CUES, q):
        hits.remove("waiting_specific")
    # Before admission, with cashless or telling the insurer, is that rule's
    # timing, not pre-hospitalisation expenses.
    if "pre_hospitalisation" in hits and {"cashless_preauth", "planned_intimation",
                                          "emergency_intimation"} & set(hits):
        hits.remove("pre_hospitalisation")
    # Restoration and the bonus speak about the sum insured; the sum-insured
    # note ("the wording does not state yours") answers nothing there.
    if "sum_insured" in hits and {"restoration", "cumulative_bonus"} & set(hits):
        hits.remove("sum_insured")
    if _any(WAITING, q):
        waits = [k for k in hits if k in WAITING_KEYS]
        hits = [k for k in hits if k not in WAITING_KEYS] + (waits or list(WAITING_KEYS))
    # "room" alone also matches "ICU room": prefer the specific entry.
    if "icu" in hits and "room_rent" in hits and not _any(("room rent", "रूम रेंट"), q):
        hits.remove("room_rent")
    return hits
