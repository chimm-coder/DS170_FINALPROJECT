"""Keyword baseline: what a naive lookup would do with the same vocabulary.
Uses Partner 1's keyword lists (data/attributes.json) mapped straight to a program. It has no negation,
no three-valued facts, no rules, no questions and no out-of-scope or noise detection: any hit = POTENTIAL_MATCH,
no hit = UNSUPPORTED. It exists only to show what the expert system adds."""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from nlp.preprocessing import normalize_text

ATTR_TO_SERVICE = {
    "has_medical_emergency": "DSWD_AICS_MED", "has_deceased_dependent": "DSWD_AICS_BURIAL",
    "is_stranded_or_emergency_travel": "DSWD_AICS_TRANSPO", "is_displaced_or_underemployed": "DOLE_TUPAD",
    "intends_to_start_micro_enterprise": "DSWD_SLP", "is_enrolled_college_student": "CHED_TDP",
    "is_student_or_out_of_school_youth": "DOLE_SPES", "is_registered_in_RSBSA": "DA_RFFA",
    "tills_two_hectares_or_less": "DA_RFFA",
}
with open(os.path.join(ROOT, "data", "attributes.json"), encoding="utf-8") as f:
    _ATTRS = json.load(f)["attributes"]


def predict(query):
    norm, hits = normalize_text(query), []
    for attr, sid in ATTR_TO_SERVICE.items():
        info = _ATTRS[attr]
        for kw in info["keywords_cebuano"] + info["keywords_english"]:
            k = normalize_text(kw)
            if k and re.search(rf"\b{re.escape(k)}\b", norm):
                if sid not in hits:
                    hits.append(sid)
                break
    return {"status": "POTENTIAL_MATCH" if hits else "UNSUPPORTED", "candidates": hits}
