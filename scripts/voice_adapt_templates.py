"""Templates and slot values for the voice-adaptation training text (docs/VOICE_ADAPT.md §3).

Written by the agent (Claude) on 27 Nov 2026; no LLM call generates text.
Three groups: "en" (English), "hi" (Hindi, mostly native vocabulary) and
"hing" (Hinglish: Hindi grammar, English insurance words written in
Devanagari, the convention of the test scripts). Each template is a format
string; `{slot}` is filled from SLOTS[group][slot]. Number slots are filled
with number *words* in the group's language (the spoken form); the training
target writes them as digits.
"""
from __future__ import annotations

# ----------------------------------------------------------------- numbers --

_EN_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
            "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
            "seventeen", "eighteen", "nineteen"]
_EN_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def en_words(n: int) -> str:
    """Indian-system English number words: 250000 -> 'two lakh fifty thousand'."""
    if n < 20:
        return _EN_ONES[n]
    if n < 100:
        t, o = divmod(n, 10)
        return _EN_TENS[t] + (f" {_EN_ONES[o]}" if o else "")
    parts = []
    for size, name in ((10_000_000, "crore"), (100_000, "lakh"), (1000, "thousand"),
                       (100, "hundred")):
        if n >= size:
            q, n = divmod(n, size)
            parts.append(f"{en_words(q)} {name}")
    if n:
        parts.append(en_words(n))
    return " ".join(parts)


def hi_words(n: int) -> str:
    from bima.speech.numwords import _HI_WORDS

    if n < 100:
        return _HI_WORDS[n]
    parts = []
    for size, name in ((10_000_000, "करोड़"), (100_000, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        if n >= size:
            q, n = divmod(n, size)
            parts.append(f"{hi_words(q)} {name}")
    if n:
        parts.append(hi_words(n))
    return " ".join(parts)


AGES = list(range(18, 86))
CHILD_AGES = list(range(2, 18))
AMOUNTS = ([k * 1000 for k in range(5, 100, 3)]
           + [k * 100_000 for k in range(1, 11)]
           + [k * 100_000 + 50_000 for k in range(1, 8)]
           + [k * 100_000 + 25_000 for k in range(1, 5)]
           + [1500, 2500, 3500, 7500, 12500])
SUMS = [200_000, 300_000, 500_000, 700_000, 1_000_000, 1_500_000, 2_000_000, 2_500_000,
        5_000_000, 10_000_000]
PERCENTS = [5, 10, 15, 20, 25, 30, 40, 50]
DAYS = [2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15]
WAIT_DAYS = [30, 60, 90]
MONTHS = [3, 6, 9, 12, 18, 24, 36, 48]
YEARS = [2, 3, 4, 5]
ROOM_RENT = [2000, 3000, 4000, 5000, 6000, 7500, 8000, 10000]


def _num(values, lang):
    f = en_words if lang == "en" else hi_words
    return [f(v) for v in values]


# ------------------------------------------------------------------- slots --

_EN = {
    "rel": ["my father", "my mother", "my wife", "my husband", "my son", "my daughter",
            "my grandmother", "my grandfather", "my brother", "my sister",
            "my father-in-law", "my mother-in-law", "my uncle", "my aunt"],
    "name": ["Ramesh", "Sunita", "Anil", "Priya", "Mohan", "Kavita", "Suresh", "Neha",
             "Rajesh", "Pooja", "Vikram", "Anjali", "Arjun", "Meena", "Deepak", "Lakshmi",
             "Imran", "Farah", "Joseph", "Gurpreet", "Sanjay", "Rekha", "Tarun", "Asha"],
    "disease": ["diabetes", "high blood pressure", "thyroid", "asthma", "heart disease",
                "kidney stones", "arthritis", "high cholesterol", "a slipped disc",
                "hypertension", "sugar"],
    "procedure": ["cataract surgery", "knee replacement", "hernia surgery",
                  "gallbladder surgery", "angioplasty", "dialysis", "chemotherapy",
                  "piles surgery", "an appendix operation", "bypass surgery",
                  "a hip replacement", "a C-section", "kidney stone removal",
                  "a tonsil operation", "sinus surgery", "a hysterectomy"],
    "insurer": ["Star Health", "HDFC Ergo", "Niva Bupa", "Care Health", "ICICI Lombard",
                "Bajaj Allianz", "Aditya Birla", "New India Assurance", "United India",
                "Tata AIG", "ManipalCigna", "SBI General", "Oriental Insurance",
                "National Insurance"],
    "room": ["a single private room", "a shared room", "a deluxe room", "a twin-sharing room",
             "a suite", "a general ward bed", "an AC private room"],
    "city": ["Delhi", "Mumbai", "Pune", "Lucknow", "Jaipur", "Patna", "Indore", "Chennai",
             "Kolkata", "Bhopal", "Nagpur", "Kochi", "Guwahati", "Surat"],
    "hospital": ["Apollo", "Fortis", "Max", "Medanta", "AIIMS", "a nursing home",
                 "a government hospital", "a network hospital", "a non-network hospital",
                 "the city hospital"],
    "doc": ["the discharge summary", "the original bills", "the doctor's prescription",
            "the investigation reports", "the claim form", "a cancelled cheque",
            "the KYC documents", "the pharmacy bills", "the FIR copy", "the health card"],
    "item": ["gloves", "the nebuliser kit", "the admission kit", "the attendant charges",
             "the food charges", "the registration fee", "the PPE kit", "the thermometer",
             "the toiletries", "the walker", "the belt", "the oxygen mask"],
    "age": None, "child_age": None, "amt": None, "si": None, "pct": None, "days": None,
    "wdays": None, "months": None, "years": None, "rent": None,
}
_HI = {
    "rel": ["मेरे पापा", "मेरी माँ", "मेरी पत्नी", "मेरे पति", "मेरे बेटे", "मेरी बेटी",
            "मेरी दादी", "मेरे दादाजी", "मेरे भाई", "मेरी बहन", "मेरे ससुर", "मेरी सास",
            "मेरे चाचा", "मेरी मौसी", "मेरे पिताजी", "मेरी माताजी"],
    "name": ["रमेश", "सुनीता", "अनिल", "प्रिया", "मोहन", "कविता", "सुरेश", "नेहा", "राजेश",
             "पूजा", "विक्रम", "अंजलि", "अर्जुन", "मीना", "दीपक", "लक्ष्मी", "इमरान", "फ़राह",
             "गुरप्रीत", "संजय", "रेखा", "आशा"],
    "disease": ["शुगर", "ब्लड प्रेशर", "थायराइड", "दमा", "दिल की बीमारी", "पथरी", "गठिया",
                "मधुमेह", "उच्च रक्तचाप", "कोलेस्ट्रॉल", "कमर दर्द"],
    "procedure": ["मोतियाबिंद का ऑपरेशन", "घुटने का ऑपरेशन", "हर्निया का ऑपरेशन",
                  "पित्त की थैली का ऑपरेशन", "एंजियोप्लास्टी", "डायलिसिस", "कीमोथेरेपी",
                  "बवासीर का ऑपरेशन", "अपेंडिक्स का ऑपरेशन", "दिल का बाईपास",
                  "कूल्हे का ऑपरेशन", "सिजेरियन डिलीवरी", "पथरी का ऑपरेशन", "गर्भाशय का ऑपरेशन"],
    "insurer": ["स्टार हेल्थ", "एचडीएफसी एर्गो", "निवा बूपा", "केयर हेल्थ", "आईसीआईसीआई लोम्बार्ड",
                "बजाज आलियांज़", "आदित्य बिड़ला", "न्यू इंडिया एश्योरेंस", "यूनाइटेड इंडिया",
                "टाटा एआईजी", "एसबीआई जनरल", "ओरिएंटल इंश्योरेंस", "नेशनल इंश्योरेंस"],
    "room": ["निजी कमरा", "साझा कमरा", "अकेले वाला कमरा", "जनरल वार्ड", "बड़ा कमरा",
             "एसी वाला कमरा"],
    "city": ["दिल्ली", "मुंबई", "पुणे", "लखनऊ", "जयपुर", "पटना", "इंदौर", "चेन्नई",
             "कोलकाता", "भोपाल", "नागपुर", "वाराणसी", "कानपुर", "रांची"],
    "hospital": ["अपोलो", "फोर्टिस", "मैक्स", "एम्स", "सरकारी अस्पताल", "नर्सिंग होम",
                 "शहर के अस्पताल", "पास के अस्पताल"],
    "doc": ["डिस्चार्ज के कागज़", "असली बिल", "डॉक्टर का पर्चा", "जाँच की रिपोर्ट",
            "दावा फ़ॉर्म", "रद्द किया हुआ चेक", "पहचान पत्र", "दवाइयों के बिल", "एफ़आईआर की कॉपी",
            "बीमा कार्ड"],
    "item": ["दस्ताने", "भर्ती का सामान", "खाने का खर्चा", "पंजीकरण शुल्क", "थर्मामीटर",
             "साबुन तेल", "वॉकर", "बेल्ट", "ऑक्सीजन मास्क", "सेवादार का खर्चा"],
}
_HING = {
    "rel": ["मेरे फादर", "मेरी मदर", "मेरी वाइफ़", "मेरे हस्बैंड", "मेरे बेटे", "मेरी बेटी",
            "मेरी दादी", "मेरे दादाजी", "मेरे ब्रदर", "मेरी सिस्टर", "मेरे फादर इन लॉ",
            "मेरी मदर इन लॉ", "मेरे पापा", "मेरी मम्मी", "मेरे अंकल", "मेरी आंटी"],
    "name": _HI["name"],
    "disease": ["डायबिटीज़", "हाई बीपी", "थायराइड", "अस्थमा", "हार्ट की प्रॉब्लम", "किडनी स्टोन",
                "आर्थराइटिस", "हाई कोलेस्ट्रॉल", "स्लिप डिस्क", "हाइपरटेंशन", "शुगर"],
    "procedure": ["कैटरैक्ट सर्जरी", "नी रिप्लेसमेंट", "हर्निया सर्जरी", "गॉल ब्लैडर सर्जरी",
                  "एंजियोप्लास्टी", "डायलिसिस", "कीमोथेरेपी", "पाइल्स सर्जरी", "अपेंडिक्स ऑपरेशन",
                  "बाईपास सर्जरी", "हिप रिप्लेसमेंट", "सी सेक्शन", "किडनी स्टोन का ऑपरेशन",
                  "टॉन्सिल का ऑपरेशन", "साइनस सर्जरी"],
    "insurer": _HI["insurer"],
    "room": ["सिंगल प्राइवेट रूम", "शेयरिंग रूम", "डीलक्स रूम", "ट्विन शेयरिंग रूम", "सुइट",
             "जनरल वार्ड", "एसी प्राइवेट रूम"],
    "city": _HI["city"],
    "hospital": ["अपोलो", "फोर्टिस", "मैक्स", "मेदांता", "एम्स", "नर्सिंग होम",
                 "नेटवर्क हॉस्पिटल", "नॉन नेटवर्क हॉस्पिटल", "सिटी हॉस्पिटल"],
    "doc": ["डिस्चार्ज समरी", "ओरिजिनल बिल", "डॉक्टर का प्रिस्क्रिप्शन", "इन्वेस्टिगेशन रिपोर्ट",
            "क्लेम फ़ॉर्म", "कैंसल्ड चेक", "केवाईसी डॉक्यूमेंट", "फ़ार्मेसी बिल", "एफ़आईआर कॉपी",
            "हेल्थ कार्ड"],
    "item": ["ग्लव्स", "नेबुलाइज़र किट", "एडमिशन किट", "अटेंडेंट चार्ज", "फ़ूड चार्ज",
             "रजिस्ट्रेशन फ़ीस", "पीपीई किट", "थर्मामीटर", "टॉयलेटरीज़", "वॉकर", "बेल्ट",
             "ऑक्सीजन मास्क"],
}


def _add_numbers(slots: dict, lang: str) -> dict:
    slots = dict(slots)
    slots.update({
        "age": _num(AGES, lang), "child_age": _num(CHILD_AGES, lang),
        "amt": _num(AMOUNTS, lang), "si": _num(SUMS, lang), "pct": _num(PERCENTS, lang),
        "days": _num(DAYS, lang), "wdays": _num(WAIT_DAYS, lang),
        "months": _num(MONTHS, lang), "years": _num(YEARS, lang),
        "rent": _num(ROOM_RENT, lang),
    })
    return slots


SLOTS = {"en": _add_numbers(_EN, "en"), "hi": _add_numbers(_HI, "hi"),
         "hing": _add_numbers(_HING, "hi")}

# --------------------------------------------------------------- templates --
# topic -> {group: [templates]}

T: dict[str, dict[str, list[str]]] = {
    "room_rent": {
        "en": ["How much room rent does my plan allow per day?",
               "Is there a cap on the room charges under my {insurer} policy?",
               "Can I take {room} or will the insurer object?",
               "My policy says one percent of sum insured for the room. What does that mean for a {si} rupee cover?",
               "Which room category am I eligible for?",
               "The hospital room costs {rent} rupees a day. Will all of it be paid?",
               "Does the room rent limit apply in {hospital} too?",
               "If my room rent is capped, do other charges also get reduced?",
               "Is there any limit on room charges in {city} hospitals?",
               "What happens if I upgrade to {room}?"],
        "hi": ["मेरी बीमा योजना में कमरे का किराया रोज़ का कितना मिलेगा?",
               "क्या मैं {room} ले सकता हूँ?",
               "अस्पताल का कमरा {rent} रुपये रोज़ का है, क्या पूरा पैसा मिलेगा?",
               "कमरे के किराये पर कोई सीमा है क्या?",
               "{hospital} में कौन सा कमरा लेना ठीक रहेगा?",
               "अगर कमरा महँगा लिया तो बाकी खर्चे भी कटेंगे क्या?"],
        "hing": ["मेरे प्लान में पर डे रूम रेंट कितना अलाउड है?",
                 "क्या {room} लेने पर एक्स्ट्रा पैसे देने पड़ेंगे?",
                 "रूम रेंट कैपिंग का मतलब मेरे क्लेम के लिए क्या है?",
                 "हॉस्पिटल का रूम {rent} रुपये पर डे है, क्या फुल अमाउंट मिलेगा?",
                 "{insurer} की पॉलिसी में रूम कैटेगरी की लिमिट क्या है?",
                 "रूम अपग्रेड करने से क्लेम में डिडक्शन होगा क्या?"],
    },
    "icu": {
        "en": ["Are ICU charges paid in full?", "Is there a daily limit for the ICU?",
               "{rel} was in the ICU for {days} days. How much will the policy pay?",
               "Does my plan cap intensive care charges?"],
        "hi": ["आईसीयू का खर्चा पूरा मिलेगा क्या?",
               "{rel} {days} दिन आईसीयू में रहे, बीमा कितना देगा?",
               "गहन चिकित्सा कक्ष के खर्चे पर कोई सीमा है क्या?"],
        "hing": ["आईसीयू चार्जेस पर कोई कैप है क्या?",
                 "{rel} {days} दिन आईसीयू में एडमिट थे, क्लेम कितना मिलेगा?",
                 "आईसीयू का डेली लिमिट कितना है?"],
    },
    "sub_limits": {
        "en": ["Is there a sub-limit on {procedure}?",
               "How much will the policy pay for {procedure}?",
               "Does my plan have a cap for {procedure}?",
               "What are the sub-limits in my {insurer} plan?",
               "Is {procedure} paid fully or only up to a limit?",
               "The bill for {procedure} is {amt} rupees. Is there any limit on it?"],
        "hi": ["{procedure} के लिए बीमा कितना देगा?",
               "क्या {procedure} पर कोई अलग सीमा है?",
               "{procedure} का खर्चा {amt} रुपये है, पूरा मिलेगा या आधा?",
               "मेरी योजना में किन इलाजों पर अलग सीमा है?"],
        "hing": ["{procedure} पर सब लिमिट कितनी है?",
                 "क्या {procedure} फुली कवर है या कैप है?",
                 "{insurer} के प्लान में सब लिमिट्स कौन सी हैं?",
                 "{procedure} का बिल {amt} रुपये आया, क्लेम में कितना मिलेगा?"],
    },
    "waiting_ped": {
        "en": ["{rel} has {disease}. When will it be covered?",
               "How long is the waiting period for pre-existing diseases?",
               "I have had {disease} for {years} years. Can I still buy a policy?",
               "Is {disease} covered from day one?",
               "Will my {disease} be covered after {years} years?",
               "Does the pre-existing disease wait reduce if I renew on time?",
               "{rel} is {age} and has {disease}. How long must we wait for cover?"],
        "hi": ["{rel} को {disease} है, इसका इलाज कब से मिलेगा?",
               "पुरानी बीमारी के लिए कितने साल इंतज़ार करना पड़ेगा?",
               "मुझे {years} साल से {disease} है, क्या मुझे बीमा मिलेगा?",
               "पहले से मौजूद बीमारी कितने साल बाद कवर होती है?",
               "{rel} की उम्र {age} साल है और उन्हें {disease} है, कब से इलाज कवर होगा?"],
        "hing": ["{disease} का वेटिंग पीरियड कितना है?",
                 "प्री एक्ज़िस्टिंग डिज़ीज़ कितने साल बाद कवर होती है?",
                 "{rel} को {disease} है, क्या फ़र्स्ट डे से कवर मिलेगा?",
                 "{years} साल बाद {disease} कवर हो जाएगी क्या?",
                 "मेरा पीईडी वेटिंग पीरियड कब ख़त्म होगा?"],
    },
    "waiting_specific": {
        "en": ["Is there a waiting period for {procedure}?",
               "How long before {procedure} is covered?",
               "Which illnesses have a {years} year waiting period?",
               "Can I claim for {procedure} in the first year?"],
        "hi": ["{procedure} के लिए कितने समय बाद बीमा मिलेगा?",
               "किन बीमारियों में {years} साल रुकना पड़ता है?",
               "पहले साल में {procedure} का दावा कर सकते हैं क्या?"],
        "hing": ["{procedure} का वेटिंग पीरियड कितना है?",
                 "स्पेसिफ़िक डिज़ीज़ वेटिंग पीरियड में कौन सी बीमारियाँ आती हैं?",
                 "फ़र्स्ट ईयर में {procedure} क्लेम हो सकता है क्या?"],
    },
    "waiting_initial": {
        "en": ["Is there a waiting period when I first buy the policy?",
               "I bought the policy {wdays} days ago. Can I claim now?",
               "Are accidents covered in the first month?",
               "What is the initial waiting period?"],
        "hi": ["नई पॉलिसी लेने के बाद कितने दिन तक दावा नहीं कर सकते?",
               "मैंने {wdays} दिन पहले बीमा लिया था, अब दावा कर सकता हूँ?",
               "शुरुआती प्रतीक्षा अवधि कितनी होती है?"],
        "hing": ["इनिशियल वेटिंग पीरियड कितने दिन का है?",
                 "पॉलिसी लिए {wdays} दिन हुए हैं, अब क्लेम कर सकते हैं?",
                 "एक्सीडेंट फ़र्स्ट मंथ में कवर होता है क्या?"],
    },
    "maternity": {
        "en": ["Does my policy pay for childbirth?",
               "How many months must I wait before maternity is covered?",
               "Is {procedure} covered under maternity?",
               "Is the newborn baby covered from birth?",
               "How much does the policy pay for a normal delivery?",
               "My wife is pregnant. Can we still claim for the delivery?",
               "Are vaccination costs for the baby covered?"],
        "hi": ["क्या बच्चे के जन्म का खर्चा बीमा देगा?",
               "मातृत्व लाभ के लिए कितने महीने रुकना होगा?",
               "नवजात शिशु का खर्च कवर है क्या?",
               "सामान्य प्रसव के लिए कितना पैसा मिलेगा?",
               "मेरी पत्नी गर्भवती है, क्या प्रसव का दावा कर सकते हैं?"],
        "hing": ["मैटरनिटी कवर कितने महीने बाद शुरू होगा?",
                 "नॉर्मल डिलीवरी के लिए कितना क्लेम मिलता है?",
                 "न्यू बॉर्न बेबी फ़र्स्ट डे से कवर है क्या?",
                 "सी सेक्शन का खर्चा मैटरनिटी में कवर है?",
                 "{months} महीने बाद मैटरनिटी क्लेम कर सकते हैं क्या?"],
    },
    "co_pay": {
        "en": ["Is there a co-payment in my plan?",
               "What percentage do I pay as co-pay?",
               "Does the co-pay go up after age {age}?",
               "My policy has a {pct} percent co-pay. How much will I pay on a {amt} rupee bill?",
               "Is co-pay applicable for {rel}?",
               "Can I remove the co-payment by paying extra premium?"],
        "hi": ["सह भुगतान कितना देना होता है?",
               "मेरी योजना में मुझे बिल का कितना हिस्सा खुद देना होगा?",
               "{pct} प्रतिशत सह भुगतान का मतलब {amt} रुपये के बिल पर कितना?",
               "क्या {age} साल के बाद सह भुगतान बढ़ जाता है?"],
        "hing": ["मेरे प्लान में को पे कितने परसेंट है?",
                 "{pct} परसेंट को पे पर {amt} रुपये के बिल में मुझे कितना देना पड़ेगा?",
                 "सीनियर सिटिज़न के लिए को पेमेंट ज़रूरी है क्या?",
                 "को पे हटाने का कोई ऑप्शन है?"],
    },
    "deductible": {
        "en": ["What is the deductible on my top-up plan?",
               "My super top-up has a deductible of {si} rupees. When does it start paying?",
               "Is the deductible per claim or per year?"],
        "hi": ["टॉप अप योजना में कटौती की रकम कितनी है?",
               "{si} रुपये की कटौती के बाद बीमा कब से पैसा देगा?"],
        "hing": ["सुपर टॉप अप में डिडक्टिबल कितना है?",
                 "डिडक्टिबल पर क्लेम है या पर ईयर?",
                 "{si} रुपये का डिडक्टिबल पार होने के बाद क्लेम कैसे मिलेगा?"],
    },
    "out_of_pocket": {
        "en": ["How much will I have to pay myself if the bill is {amt} rupees?",
               "What expenses will not be paid by the insurer?",
               "Why did I have to pay so much at discharge?",
               "If {rel} stays {days} days in {room}, what will we pay ourselves?",
               "Which charges come out of my own pocket?"],
        "hi": ["{amt} रुपये के बिल में मुझे खुद कितना देना पड़ेगा?",
               "छुट्टी के समय इतने पैसे क्यों देने पड़े?",
               "कौन से खर्चे बीमा कंपनी नहीं देती?",
               "{rel} {days} दिन भर्ती रहें तो हमें खुद कितना भरना होगा?"],
        "hing": ["{amt} रुपये के बिल में आउट ऑफ़ पॉकेट कितना जाएगा?",
                 "डिस्चार्ज के टाइम इतना पेमेंट क्यों करना पड़ा?",
                 "कौन से चार्जेस नॉन पेएबल होते हैं?",
                 "{room} लेने पर मुझे कितना एक्स्ट्रा देना पड़ेगा?"],
    },
    "ambulance": {
        "en": ["Is the ambulance cost paid?", "How much ambulance charge can I claim?",
               "Is road ambulance covered up to a limit?", "Is an air ambulance covered?",
               "We paid {amt} rupees for the ambulance. Will we get it back?"],
        "hi": ["एम्बुलेंस का किराया बीमा देगा क्या?", "एम्बुलेंस के कितने पैसे वापस मिलेंगे?",
               "हमने एम्बुलेंस को {amt} रुपये दिए, क्या ये पैसे मिलेंगे?"],
        "hing": ["एम्बुलेंस चार्जेस की लिमिट कितनी है?", "एयर एम्बुलेंस कवर है क्या?",
                 "एम्बुलेंस का बिल {amt} रुपये था, रीइम्बर्स होगा?"],
    },
    "deductions": {
        "en": ["Why did the insurer deduct {amt} rupees from my claim?",
               "The TPA cut money for {item}. Is that allowed?",
               "Can the insurance company deduct charges for {item}?",
               "How do I check if the deductions in my settlement letter are right?",
               "They paid {amt} rupees less than the bill. What can I do?",
               "Are consumables like {item} payable?"],
        "hi": ["बीमा कंपनी ने मेरे दावे से {amt} रुपये क्यों काटे?",
               "{item} के पैसे काट लिए गए, क्या यह ठीक है?",
               "बिल से कम पैसे मिले हैं, मैं क्या करूँ?",
               "दावा निपटान पत्र में कटौती सही है या नहीं, कैसे पता करूँ?"],
        "hing": ["टीपीए ने {item} के पैसे क्यों काटे?",
                 "क्लेम सेटलमेंट में {amt} रुपये का डिडक्शन हुआ है, क्या ये सही है?",
                 "कंज़्यूमेबल्स जैसे {item} पेएबल होते हैं क्या?",
                 "सेटलमेंट लेटर में डिडक्शन चेक कैसे करूँ?"],
    },
    "documents": {
        "en": ["Do I need {doc} for my claim?",
               "Which papers should I send for reimbursement?",
               "How many days do I have to submit the claim documents?",
               "What if I lost {doc}?",
               "Can I send photocopies instead of {doc}?",
               "Where should I submit the documents for {rel}'s claim?"],
        "hi": ["क्या दावे के लिए {doc} ज़रूरी हैं?",
               "पैसे वापस लेने के लिए कौन से दस्तावेज़ भेजने होंगे?",
               "दावे के कागज़ कितने दिन में जमा करने हैं?",
               "अगर {doc} खो गए तो क्या करूँ?"],
        "hing": ["रीइम्बर्समेंट के लिए कौन से डॉक्यूमेंट्स सबमिट करने हैं?",
                 "क्या क्लेम के लिए {doc} ज़रूरी है?",
                 "डॉक्यूमेंट सबमिशन की लास्ट डेट क्या है?",
                 "{doc} खो गया है, क्लेम कैसे करूँ?"],
    },
    "cashless": {
        "en": ["How do I get cashless treatment at {hospital}?",
               "Is {hospital} in the network for cashless?",
               "How long does pre-authorisation take?",
               "My cashless request was denied. What now?",
               "Can I get cashless in {city}?"],
        "hi": ["{hospital} में बिना पैसे दिए इलाज कैसे होगा?",
               "पहले से मंज़ूरी लेने में कितना समय लगता है?",
               "बिना नकद इलाज की अर्ज़ी खारिज हो गई, अब क्या करें?"],
        "hing": ["{hospital} में कैशलेस ट्रीटमेंट कैसे मिलेगा?",
                 "प्री ऑथराइज़ेशन अप्रूवल में कितना टाइम लगता है?",
                 "कैशलेस रिक्वेस्ट रिजेक्ट हो गई, अब क्या करूँ?",
                 "{city} के नेटवर्क हॉस्पिटल कौन से हैं?"],
    },
    "intimation": {
        "en": ["Within how many hours must I inform the insurer about an emergency admission?",
               "{rel} is having {procedure} next week. When should I inform the insurer?",
               "What happens if I inform the insurer late?"],
        "hi": ["आपात भर्ती की सूचना कितने घंटे में देनी होती है?",
               "अगले हफ़्ते {rel} का {procedure} है, बीमा कंपनी को कब बताएँ?",
               "देर से सूचना देने पर क्या दावा रद्द हो जाएगा?"],
        "hing": ["इमरजेंसी एडमिशन का इंटिमेशन कितने घंटे में देना है?",
                 "प्लान्ड हॉस्पिटलाइज़ेशन के लिए कितने दिन पहले इन्फ़ॉर्म करना है?",
                 "लेट इंटिमेशन पर क्लेम रिजेक्ट हो सकता है क्या?"],
    },
    "porting": {
        "en": ["I want to switch from {insurer} to another company. Will I keep my waiting period credit?",
               "How do I port my health policy?",
               "When should I apply for portability before renewal?",
               "Can I port my family floater to an individual policy?",
               "Will my no claim bonus carry over if I port?",
               "Can the new insurer refuse my porting request?"],
        "hi": ["मैं {insurer} से दूसरी कंपनी में जाना चाहता हूँ, क्या पुराना इंतज़ार गिना जाएगा?",
               "स्वास्थ्य बीमा दूसरी कंपनी में कैसे बदलें?",
               "नवीनीकरण से कितने दिन पहले बीमा बदलने की अर्ज़ी देनी होती है?",
               "कंपनी बदलने पर बोनस मिलेगा क्या?"],
        "hing": ["{insurer} से पॉलिसी पोर्ट करने पर वेटिंग पीरियड का क्रेडिट मिलेगा?",
                 "हेल्थ पॉलिसी पोर्टेबिलिटी का प्रोसेस क्या है?",
                 "रिन्यूअल से कितने दिन पहले पोर्टिंग अप्लाई करनी है?",
                 "पोर्ट करने पर नो क्लेम बोनस कैरी फ़ॉरवर्ड होगा?"],
    },
    "proportionate": {
        "en": ["Why did they apply proportionate deduction on my claim?",
               "How is proportionate deduction calculated?",
               "If I take {room}, will proportionate deduction apply to the doctor's fees?",
               "Can proportionate deduction be applied to medicines?",
               "Explain proportionate deduction with an example."],
        "hi": ["अनुपातिक कटौती क्यों लगाई गई?",
               "अनुपात वाली कटौती का हिसाब कैसे होता है?",
               "महँगा कमरा लेने पर डॉक्टर की फ़ीस भी कटती है क्या?",
               "दवाइयों पर भी अनुपात में कटौती होती है क्या?"],
        "hing": ["मेरे क्लेम में प्रपोर्शनेट डिडक्शन क्यों लगा?",
                 "प्रपोर्शनेट डिडक्शन कैलकुलेट कैसे होता है?",
                 "{room} लेने पर डॉक्टर फ़ीस पर भी प्रपोर्शनेट डिडक्शन लगेगा?",
                 "प्रपोर्शनेट डिडक्शन का एक एग्ज़ाम्पल दीजिए।"],
    },
    "ombudsman": {
        "en": ["How do I file a complaint with the insurance Ombudsman?",
               "The insurer has not replied for {days} weeks. Can I approach the Ombudsman?",
               "Is there a fee to go to the Ombudsman?",
               "Where is the Ombudsman office for {city}?",
               "My claim of {amt} rupees was rejected. Should I go to the Ombudsman or consumer court?",
               "What is the time limit to approach the Ombudsman?"],
        "hi": ["बीमा लोकपाल में शिकायत कैसे करें?",
               "कंपनी ने {days} हफ़्ते से जवाब नहीं दिया, क्या लोकपाल के पास जाऊँ?",
               "लोकपाल के पास जाने की कोई फ़ीस है क्या?",
               "{city} में बीमा लोकपाल का दफ़्तर कहाँ है?",
               "मेरा {amt} रुपये का दावा नामंज़ूर हुआ, उपभोक्ता अदालत जाऊँ या लोकपाल?"],
        "hing": ["इंश्योरेंस ओम्बड्समैन में कंप्लेंट कैसे फ़ाइल करें?",
                 "ओम्बड्समैन के पास जाने की टाइम लिमिट क्या है?",
                 "{city} में ओम्बड्समैन ऑफ़िस कहाँ है?",
                 "{amt} रुपये का क्लेम रिजेक्ट हुआ, ओम्बड्समैन जाऊँ या कंज़्यूमर कोर्ट?",
                 "बीमा लोकपाल में ऑनलाइन कंप्लेंट हो सकती है?"],
    },
    "rejection": {
        "en": ["My claim was rejected because of {disease}. Can I appeal?",
               "Why would an insurer reject a claim for {procedure}?",
               "They say I hid {disease}. What should I do?",
               "The insurer rejected {rel}'s claim. How do I ask for a review?"],
        "hi": ["{disease} की वजह से मेरा दावा नामंज़ूर हुआ, अब क्या करूँ?",
               "कंपनी कहती है मैंने {disease} छुपाई, क्या करूँ?",
               "{rel} का दावा खारिज हो गया, दोबारा जाँच कैसे करवाएँ?"],
        "hing": ["{disease} की वजह से क्लेम रिजेक्ट हुआ, अपील कैसे करूँ?",
                 "नॉन डिस्क्लोज़र बोलकर क्लेम रिजेक्ट कर दिया, अब क्या करें?",
                 "{rel} का क्लेम डिनाई हो गया, रिव्यू कैसे माँगूँ?"],
    },
    "sum_insured": {
        "en": ["How much cover is left after {rel}'s claim?",
               "My sum insured is {si} rupees and I claimed {amt}. What is the balance?",
               "Does the sum insured get restored after a claim?",
               "What is my total sum insured including bonus?",
               "Is {si} rupees enough cover for a family of four in {city}?"],
        "hi": ["{rel} के दावे के बाद कितनी बीमा राशि बची है?",
               "मेरी बीमा राशि {si} रुपये है और {amt} का दावा हुआ, अब कितना बचा?",
               "दावे के बाद बीमा राशि दोबारा भर जाती है क्या?",
               "{city} में चार लोगों के परिवार के लिए {si} रुपये काफ़ी हैं क्या?"],
        "hing": ["क्लेम के बाद बैलेंस सम इंश्योर्ड कितना है?",
                 "मेरा सम इंश्योर्ड {si} है और {amt} का क्लेम हुआ, बचा कितना?",
                 "रेस्टोरेशन बेनिफ़िट से सम इंश्योर्ड वापस आता है क्या?",
                 "{si} का कवर फ़ैमिली फ़्लोटर के लिए काफ़ी है?"],
    },
    "bonus_restore": {
        "en": ["How much no claim bonus do I get every year?",
               "Does the cumulative bonus reduce after a claim?",
               "How does the restoration benefit work?",
               "Can the restored amount be used for the same illness?"],
        "hi": ["हर साल बिना दावे के कितना बोनस मिलता है?",
               "दावा करने पर बोनस कम हो जाता है क्या?",
               "बीमा राशि की बहाली कैसे काम करती है?"],
        "hing": ["नो क्लेम बोनस हर साल कितना बढ़ता है?",
                 "क्लेम करने पर क्यूमुलेटिव बोनस कम होगा क्या?",
                 "रिस्टोरेशन बेनिफ़िट सेम बीमारी के लिए यूज़ हो सकता है?"],
    },
    "pre_post": {
        "en": ["How many days of tests before admission are covered?",
               "Are medicines after discharge paid for {days} days?",
               "Is post-hospitalisation covered for {months} months?",
               "Can I claim the pharmacy bills after discharge?"],
        "hi": ["भर्ती से पहले की जाँच के कितने दिन के पैसे मिलते हैं?",
               "छुट्टी के बाद की दवाइयों का खर्च कितने दिन तक मिलेगा?",
               "अस्पताल से आने के बाद के बिल का दावा कैसे करें?"],
        "hing": ["प्री हॉस्पिटलाइज़ेशन कितने दिन का कवर है?",
                 "पोस्ट हॉस्पिटलाइज़ेशन के फ़ार्मेसी बिल क्लेम हो सकते हैं?",
                 "डिस्चार्ज के बाद {days} दिन की दवाइयाँ कवर हैं क्या?"],
    },
    "daycare_ayush_home": {
        "en": ["Is {procedure} covered as a day care procedure?",
               "Does my plan cover Ayurveda treatment?",
               "Is homeopathy covered under AYUSH?",
               "Is treatment at home covered?",
               "Are OPD consultations covered?"],
        "hi": ["एक दिन में होने वाला इलाज कवर है क्या?",
               "आयुर्वेद का इलाज बीमा में आता है क्या?",
               "घर पर इलाज का खर्चा मिलेगा क्या?",
               "होम्योपैथी का खर्चा कवर है?"],
        "hing": ["डे केयर प्रोसीजर में {procedure} आता है क्या?",
                 "आयुष ट्रीटमेंट कवर है?",
                 "डोमिसिलियरी हॉस्पिटलाइज़ेशन का मतलब क्या है?",
                 "ओपीडी कंसल्टेशन क्लेम हो सकता है?"],
    },
    "exclusions": {
        "en": ["What is not covered in my policy?", "Is {procedure} excluded?",
               "Are cosmetic treatments excluded?", "Is dental treatment covered?",
               "What are the permanent exclusions?"],
        "hi": ["मेरी पॉलिसी में किन चीज़ों का खर्च नहीं मिलता?",
               "क्या {procedure} बीमा से बाहर है?", "दाँतों का इलाज कवर है क्या?"],
        "hing": ["मेरी पॉलिसी के एक्सक्लूज़न्स क्या हैं?", "क्या {procedure} एक्सक्लूडेड है?",
                 "डेंटल ट्रीटमेंट कवर होता है?", "कॉस्मेटिक सर्जरी क्यों कवर नहीं है?"],
    },
    "definitions": {
        "en": ["What does sum insured mean?", "What is a deductible?",
               "What is meant by a network hospital?", "Define pre-existing disease.",
               "What is a cashless facility?", "What does co-payment mean?",
               "What is a free look period?", "What does domiciliary hospitalisation mean?",
               "Explain the grace period.", "What is a family floater?"],
        "hi": ["बीमा राशि का मतलब क्या है?", "नेटवर्क अस्पताल का मतलब क्या होता है?",
               "पहले से मौजूद बीमारी का अर्थ क्या है?", "फ़्री लुक अवधि क्या होती है?",
               "ग्रेस अवधि का मतलब समझाइए।"],
        "hing": ["सम इंश्योर्ड का मतलब क्या है?", "डिडक्टिबल का मतलब क्या है?",
                 "को पेमेंट का मतलब क्या होता है?", "फ़्री लुक पीरियड क्या होता है?",
                 "फ़ैमिली फ़्लोटर का मतलब समझाइए।", "ग्रेस पीरियड का मतलब क्या है?"],
    },
    "advice": {
        "en": ["{rel} is {age} years old. Which health insurance should we buy?",
               "What should I look for in a policy for {rel}, who is {age}?",
               "Is a {si} rupee cover enough for {rel}?",
               "Can a {age} year old get health insurance?",
               "What is the best cover for a {child_age} year old child?",
               "{name} is {age}. Should they take a family floater or an individual plan?"],
        "hi": ["{rel} की उम्र {age} साल है, कौन सा स्वास्थ्य बीमा लें?",
               "{age} साल की उम्र में बीमा मिल सकता है क्या?",
               "{rel} के लिए {si} रुपये का बीमा काफ़ी है क्या?",
               "{child_age} साल के बच्चे के लिए कौन सा बीमा ठीक है?"],
        "hing": ["{rel} की एज {age} साल है, कौन सा हेल्थ प्लान लें?",
                 "{age} साल में हेल्थ इंश्योरेंस मिलता है क्या?",
                 "{rel} के लिए {si} का कवर काफ़ी है?",
                 "फ़ैमिली फ़्लोटर लें या इंडिविजुअल प्लान?"],
    },
    "compare": {
        "en": ["Which of these two policies has lower co-pay?",
               "Compare the waiting periods of {insurer} and the other plan.",
               "Which plan pays more for {procedure}?",
               "How do these policies differ on room rent?"],
        "hi": ["इन दोनों में से किस बीमा में सह भुगतान कम है?",
               "{insurer} और दूसरी योजना में इंतज़ार की अवधि की तुलना कीजिए।",
               "{procedure} के लिए कौन सी योजना ज़्यादा देती है?"],
        "hing": ["इन दोनों पॉलिसीज़ में को पे कंपेयर कीजिए।",
                 "{insurer} और दूसरे प्लान का वेटिंग पीरियड कंपेयर करो।",
                 "रूम रेंट में कौन सा प्लान बेहतर है?"],
    },
    "letter": {
        "en": ["Help me write a letter to the insurer about my rejected claim.",
               "Draft a grievance to {insurer} about the deduction of {amt} rupees.",
               "Write an appeal for {rel}'s claim.",
               "Can you prepare a complaint for the Ombudsman?"],
        "hi": ["बीमा कंपनी को दावा नामंज़ूर होने पर पत्र लिखने में मदद कीजिए।",
               "{insurer} को {amt} रुपये की कटौती के बारे में शिकायत लिखिए।",
               "लोकपाल के लिए शिकायत पत्र तैयार कर दीजिए।"],
        "hing": ["{insurer} को क्लेम रिजेक्शन के बारे में ग्रीवेंस लेटर लिख दो।",
                 "{amt} रुपये के डिडक्शन पर कंप्लेंट ड्राफ़्ट कर दीजिए।",
                 "ओम्बड्समैन के लिए अपील लेटर बना दो।"],
    },
    "bill_scenario": {
        "en": ["The hospital bill is {amt} rupees. How much will the insurer pay?",
               "{rel} was admitted for {days} days and the bill came to {amt} rupees. What will be covered?",
               "If the bill is {amt} rupees and I have a {si} rupee cover, what do I get?",
               "{name} had {procedure} costing {amt} rupees. How much is claimable?"],
        "hi": ["अस्पताल का बिल {amt} रुपये है, बीमा कितना देगा?",
               "{rel} {days} दिन भर्ती रहे और बिल {amt} रुपये आया, कितना मिलेगा?",
               "{name} का {procedure} हुआ, खर्च {amt} रुपये, कितना वापस मिलेगा?"],
        "hing": ["हॉस्पिटल बिल {amt} रुपये आया, क्लेम कितना पास होगा?",
                 "{rel} {days} दिन एडमिट रहे, बिल {amt} रुपये, कितना मिलेगा?",
                 "{si} के कवर में {amt} रुपये के बिल पर कितना मिलेगा?"],
    },
    "renewal_premium": {
        "en": ["Why did my premium go up at renewal?",
               "What happens if I miss the renewal date?",
               "Will my premium increase after age {age}?",
               "Can the insurer refuse to renew my policy?"],
        "hi": ["नवीनीकरण पर प्रीमियम क्यों बढ़ गया?",
               "तारीख निकल जाने पर बीमा का क्या होगा?",
               "{age} साल के बाद प्रीमियम बढ़ेगा क्या?"],
        "hing": ["रिन्यूअल पर प्रीमियम इतना क्यों बढ़ा?",
                 "रिन्यूअल डेट मिस हो गई तो क्या होगा?",
                 "क्या कंपनी रिन्यूअल से मना कर सकती है?"],
    },
}

PREFIX = {
    "en": ["", "", "", "", "Hello. ", "Quick question. ", "I have a doubt. ", "Please help. ",
           "Excuse me. ", "{name} here. "],
    "hi": ["", "", "", "", "नमस्ते, ", "एक सवाल है, ", "ज़रा बताइए, ", "सुनिए, ", "मेरा नाम {name} है, "],
    "hing": ["", "", "", "", "हेलो, ", "एक क्वेश्चन है, ", "प्लीज़ बताइए, ", "सुनिए, ", "मैं {name} बोल रहा हूँ, "],
}
SUFFIX = {
    "en": ["", "", "", "", " Please explain.", " Thank you.", " In simple words, please."],
    "hi": ["", "", "", "", " कृपया बताइए।", " धन्यवाद।", " आसान शब्दों में समझाइए।"],
    "hing": ["", "", "", "", " प्लीज़ एक्सप्लेन कीजिए।", " थैंक यू।", " सिंपल वर्ड्स में बताइए।"],
}
