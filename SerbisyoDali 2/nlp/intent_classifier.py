"""
SerbisyoDali: Intent and Category Classifier

Description:
Implements a rule-based language interpreter with phrase patterns and pattern weights
to determine intent, domain category, and boundary checks (Cebuano/English/Mixed).
"""

import re
try:
    from nlp.preprocessing import normalize_text, tokenize
except ImportError:  # run directly from nlp/
    from preprocessing import normalize_text, tokenize

# 1. Out-of-Score Patterns (Boundary Detection)
OUT_OF_SCOPE_TRIGGERS = [
    r"\bpassport\b", r"\bdfa\b", r"\blto\b", r"\bdriver'?s license\b",
    r"\breklamo\b", r"\bsilingan\b", r"\bvideoke\b", r"\bpolice blotter batok\b",
    r"\bnbi clearance\b", r"\bpolice clearance\b", r"\bcedula\b",
    r"\bmayor'?s permit\b", r"\bbusiness permit\b", r"\bvoter\b", r"\bcomelec\b",
    r"\breal property tax\b", r"\bland title\b"
]

# 2. Greetings
GREETING_TRIGGERS = [
    r"\bmaayong adlaw\b", r"\bmaayong buntag\b", r"\bmaayong hapon\b",
    r"\bmaayong gabii\b", r"\bhello\b", r"\bhi\b", r"\bgood morning\b",
    r"\bgood afternoon\b", r"\bgood day\b"
]

# 3. Intent Patterns
REQUIREMENTS_TRIGGERS = [
    r"\brequirements?\b", r"\brekisitos\b", r"\bpapeles\b", r"\bdokumento\b",
    r"\bunsay kinahanglan\b", r"\bunsa kinahanglan\b", r"\bwhat documents\b",
    r"\bwhat are the requirements\b", r"\bunsaon pag apply\b", r"\bhow to apply\b"
]

LOCATION_TRIGGERS = [
    r"\basa dapit\b", r"\basa ang opisina\b", r"\basa ko moadto\b",
    r"\bwhere is the\b", r"\bwhere can i find\b", r"\bcontact number\b",
    r"\bhotline\b", r"\blocation\b", r"\baddress\b",
    # English: "Where should I go?", "Where can I apply?", "Which office should I visit?", "nearest office"
    r"\bwhere (?:should|shall|must|do|can|could|may|would) (?:i|we) (?:go|apply|visit|proceed|inquire|enquire|ask|file|register|enroll|claim|avail|get)\b",
    r"\bwhere to (?:go|apply|inquire|enquire|register|claim|file)\b",
    r"\b(?:which|what) (?:\w+ ){0,2}offices?\b",
    r"\b(?:nearest|closest) (?:\w+ ){0,2}(?:offices?|branch|peso|cswdo|mswdo)\b",
    # Bisaya: "Asa ko moadto?", "Asa ko mag-apply?", "Asa dapit ang opisina?", "Unsa nga opisina akong adtoan?"
    r"\basa (?:ko|ako|mi|kami)\b",
    r"\basa (?:man |pud |ba )?(?:ang |ni )?(?:opisina|office)\b",
    r"\b(?:unsa|unsang|unsay)(?: nga)? (?:\w+ ){0,2}(?:opisina|office)\b",
    r"\b(?:akong |among |atong )?(?:adtoan|pagadtoan)\b",
    r"\b(?:labing|pinaka)\s?duol(?: nga)? (?:opisina|office)\b",
    r"\basa (?:man |ba )?(?:pwede|puwede|mahimo)\b.{0,25}\b(?:apply|mangayo|moadto)\b"
]

# 4. Domain Category Patterns
CATEGORY_TRIGGERS = {
    "MEDICAL": [
        r"\bospital\b", r"\btambalanan\b", r"\bna admit\b", r"\b(na|ma)?sakit\b",
        r"\btambal\b", r"\breseta\b", r"\bopera\b", r"\boperahanon\b",
        r"\bdialysis\b", r"\bchemotherapy\b", r"\bhospital bill\b",
        r"\bmedical\b", r"\bdoctor\b", r"\bspmc\b"
    ],
    "BURIAL": [
        r"\bnamatay\b", r"\bnamatyan\b", r"\blungon\b", r"\bpunerarya\b",
        r"\blubong\b", r"\bhaya\b", r"\bburial\b", r"\bfuneral\b",
        r"\bcasket\b", r"\bdeath certificate\b"
    ],
    "LIVELIHOOD": [
        r"\btupad\b", r"\btrabaho\b", r"\bnawad an\b", r"\bdisplaced\b",
        r"\bconstruction laborer\b", r"\bnegosyo\b", r"\bmagnegosyo\b",
        r"\bsari sari store\b", r"\bseed capital\b", r"\bslp\b", r"\bpuhunan\b",
        r"\bmag uuma\b", r"\brsbsa\b", r"\brffa\b", r"\bhumay\b",
        r"\brice farmer\b", r"\bfarmers?\b", r"\blivelihood\b", r"\btemporary work\b",
        r"\bearn money\b", r"\bearn\b"
    ],
    "EDUCATIONAL": [
        r"\bched\b", r"\btulong dunong\b", r"\btes\b", r"\bspes\b",
        r"\bscholarship\b", r"\bcollege\b", r"\bkolehiyo\b", r"\bestudyante\b",
        r"\btuition\b", r"\bsummer job\b", r"\bstudent\b", r"\buniversity\b",
        r"\beskwela\b", r"\bnagpa eskwela\b", r"\bpaeskwela\b"
    ],
    "SOCIAL": [
        r"\bstranded\b", r"\bna stranded\b", r"\bplete\b", r"\bpasahe\b",
        r"\btransit\b", r"\bbus terminal\b", r"\bpauli\b",
        r"\bcash aid\b", r"\bayuda\b", r"\bfinancial aid\b"
    ]
}

def is_unintelligible(text: str) -> bool:
    """
    Returns True if text is empty, has excessive punctuation/symbols (>50%),
    or lacks valid vowels/words.
    """
    if not isinstance(text, str) or len(text.strip()) < 3:
        return True

    # Check symbol/noise ratio on the raw string
    symbols_and_punct = len(re.findall(r"[^\w\s]", text))
    total_len = len(text.strip())
    if (symbols_and_punct / total_len) > 0.45:
        return True

    cleaned = normalize_text(text)
    vowels = re.findall(r"[aeiou]", cleaned)
    alpha = re.findall(r"[a-z]", cleaned)
    if not alpha or len(vowels) == 0:
        return True
    
    # Check for keyboard consonant mashing
    if re.search(r"[bcdfghjklmnpqrstvwxyz]{6,}", cleaned):
        return True

    return False


def classify_intent_and_category(raw_text: str) -> dict:
    """
    Evaluates input string and returns intent, category, and diagnostic metadata.
    """
    if is_unintelligible(raw_text):
        return {
            "intent": "UNINTELLIGIBLE",
            "category": "UNKNOWN",
            "confidence": 0.0,
            "matched_rules": ["UNINTELLIGIBLE_OR_NOISE"]
        }

    norm_text = normalize_text(raw_text)

    # Boundary / Out-of-Scope Detection
    for trigger in OUT_OF_SCOPE_TRIGGERS:
        if re.search(trigger, norm_text):
            return {
                "intent": "OUT_OF_SCOPE",
                "category": "UNSUPPORTED",
                "confidence": 1.0,
                "matched_rules": [f"OUT_OF_SCOPE: {trigger}"]
            }

    # Determine Need Category (Score hits across categories)
    category_scores = {}
    matched_patterns = []

    for cat, patterns in CATEGORY_TRIGGERS.items():
        score = 0
        for pat in patterns:
            if re.search(pat, norm_text):
                score += 1
                matched_patterns.append(f"{cat}:{pat}")
        if score > 0:
            category_scores[cat] = score

    # Check for Ambiguous / Multi-Need queries
    if len(category_scores) >= 2:
        detected_category = "AMBIGUOUS_MULTI_NEED"
    elif len(category_scores) == 1:
        detected_category = list(category_scores.keys())[0]
    else:
        detected_category = "NONE"

    # Determine Intent
    # A. Check if it's purely a Greeting
    is_greeting = any(re.search(g, norm_text) for g in GREETING_TRIGGERS)
    # "Hi, asa ko moadto?" is a question about where to go, not just a greeting.
    asks_something = any(re.search(p, norm_text) for p in REQUIREMENTS_TRIGGERS + LOCATION_TRIGGERS)
    if is_greeting and detected_category == "NONE" and not asks_something:
        return {
            "intent": "GREETING",
            "category": "NONE",
            "confidence": 0.95,
            "matched_rules": ["GREETING"]
        }

    # B. Check for Requirements inquiry
    for r_pat in REQUIREMENTS_TRIGGERS:
        if re.search(r_pat, norm_text):
            return {
                "intent": "CHECK_REQUIREMENTS",
                "category": detected_category,
                "confidence": 0.90,
                "matched_rules": matched_patterns + [f"REQ:{r_pat}"]
            }

    # C. Check for Location / Contact inquiry
    for l_pat in LOCATION_TRIGGERS:
        if re.search(l_pat, norm_text):
            return {
                "intent": "LOCATE_OFFICE",
                "category": detected_category,
                "confidence": 0.90,
                "matched_rules": matched_patterns + [f"LOC:{l_pat}"]
            }

    # D. Default Intent: Inquire Assistance
    confidence = 0.85 if detected_category != "NONE" else 0.50
    return {
        "intent": "INQUIRE_ASSISTANCE",
        "category": detected_category,
        "confidence": confidence,
        "matched_rules": matched_patterns
    }


# Self-test when run directly
if __name__ == "__main__":
    test_queries = [
        "Na-admit akong papa sa ospital unya indigent mi. Unsaon pagpangayo ug tabang?",
        "Unsay requirements para sa AICS medical assistance?",
        "Asa dapit ang PESO office diri sa Tagum?",
        "How do I renew my Philippine Passport for travel?",
        "Kailangan nako ug kwarta kay nasakit akong anak unya nawad-an sab ko ug trabaho.",
        "asdfghjkl 123456789 ???",
        "Maayong adlaw kaninyo."
    ]

    print("=== Testing Intent & Category Classifier ===")
    for query in test_queries:
        res = classify_intent_and_category(query)
        print(f"\nQuery:    {query}")
        print(f"Intent:   {res['intent']} | Category: {res['category']} | Confidence: {res['confidence']}")
        print(f"Rules:    {res['matched_rules']}")