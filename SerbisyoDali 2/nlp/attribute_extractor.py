"""
SerbisyoDali: Attribute and Fact Extractor (attribute_extractor.py)

Description:
    This module serves as the primary feature/slot extractor in the NLP pipeline.
    It bridges unstructured natural language text (English and Cebuano/Bisaya)
    and the expert system's symbolic working memory.

"""

import json
import os
import re
try:
    from nlp.preprocessing import normalize_text
except ImportError:  # run directly from nlp/
    from preprocessing import normalize_text

ATTRIBUTES_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "attributes.json")


def load_attribute_dictionary():
    """Loads conditions, keywords, and location routing from attributes.json."""
    if not os.path.exists(ATTRIBUTES_FILE):
        raise FileNotFoundError(f"Missing attributes dictionary at: {ATTRIBUTES_FILE}")
    with open(ATTRIBUTES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def extract_location(text: str, location_routing: dict) -> str | None:
    """
    Identifies geographic entities (cities, towns, provinces) in the user's query
    and maps them to one of the six Mindanao administrative regions:
        - REGION_IX  (Zamboanga Peninsula)
        - REGION_X   (Northern Mindanao)
        - REGION_XI  (Davao Region)
        - REGION_XII (SOCCSKSARGEN)
        - CARAGA     (Caraga Administrative Region)
        - BARMM      (Bangsamoro Autonomous Region)

    Kept for backward compatibility: it returns the first region (in file order) that matches.
    New code should use extract_location_details(), which also reports the place that matched
    and whether the message names places from more than one region.
    """
    norm = normalize_text(text)
    for region_id, place_keywords in location_routing.items():
        for place in place_keywords:
            # Word-boundary matching to prevent false sub-string matches.
            # The keyword is normalised the same way as the text ("tawi-tawi" -> "tawi tawi").
            pattern = rf"\b{re.escape(normalize_text(place))}\b"
            if re.search(pattern, norm):
                return region_id
    return None


# ---------------------------------------------------------------- location details
# Names that are shared by more than one place. They are only reported as ambiguous when nothing
# in the message could be mapped, so "stranded in Davao ... fare to Cotabato" still resolves to Davao.
AMBIGUOUS_PLACES = {
    "cotabato": {"pattern": r"(?<!north )(?<!south )\bcotabato\b(?! city| province)",
                 "options": ["Cotabato City", "Cotabato Province"]},
    "lanao": {"pattern": r"\blanao\b(?! del norte| del sur)",
              "options": ["Lanao del Norte", "Lanao del Sur"]},
    "isabela": {"pattern": r"\bisabela\b(?! city)",
                "options": ["Isabela City (Basilan)", "Isabela province (Luzon)"]},
}

# "I am from X", "taga-X", "gikan ko sa X": a statement about where the person lives.
_RESIDENCE_TRIGGER = (r"(?i:\b(?:i am from|i m from|im from|we are from|we re from|i live in|we live in|i stay in|"
                      r"i reside in|i am living in|resident of|taga ?|gikan (?:ko|mi|me|ako|kami) sa|"
                      r"nagpuyo (?:ko|mi|me|ako|kami) (?:diri |dinhi )?sa|dinhi (?:ko|mi) sa)\s*)")
_PLACE_CAPTURE = re.compile(_RESIDENCE_TRIGGER + r"((?:[A-Z][\w'.-]*)(?:\s+(?:(?:de|del|ng|of|sa)\s+)?[A-Z][\w'.-]*){0,3})")
_RESIDENCE_ONLY = re.compile(_RESIDENCE_TRIGGER)
# Capitalised words that are not places.
_NOT_A_PLACE = {"i", "i'm", "i'll", "the", "a", "an", "my", "our", "dswd", "dole", "ched", "da", "peso", "tupad", "spes",
                "aics", "slp", "rffa", "tdp", "cswdo", "mswdo", "philippines", "pilipinas", "hello", "hi"}
_DISPLAY_FIX = {"cdo": "CDO", "gensan": "GenSan", "barmm": "BARMM"}
_LOWER_WORDS = {"de", "del", "of"}


def _display_place(keyword: str, with_city: bool = False) -> str:
    """'general santos' -> 'General Santos', 'tawi-tawi' -> 'Tawi-Tawi', 'cdo' -> 'CDO'."""
    if keyword in _DISPLAY_FIX:
        return _DISPLAY_FIX[keyword]
    words = []
    for i, w in enumerate(keyword.split(" ")):
        words.append(w if (w in _LOWER_WORDS and i > 0) else "-".join(x.capitalize() for x in w.split("-")))
    name = " ".join(words)
    return name + " City" if with_city and not name.lower().endswith("city") else name


def extract_location_details(text: str, location_routing: dict) -> dict:
    """
    Like extract_location(), but also says WHICH place matched and how sure we can be.

    Returns:
        {
          "region":       first matching region id (same as extract_location) or None,
          "regions":      every distinct region id found, in order of appearance,
          "places":       [{"name": "Tagum City", "keyword": "tagum", "region": "REGION_XI"}, ...],
          "conflict":     True when the message names places in more than one region,
          "ambiguous":    {"name": "Cotabato", "options": [...]} when only a shared name was found, else None,
          "unrecognized": a capitalised place the person said they live in that is not in the mapping, else None,
          "residence_statement": True when the message says where the person lives ("I am from ...")
        }
    Nothing is guessed: a place that is not in the routing table never produces a region.
    """
    norm = normalize_text(text)
    hits = []   # (start, end, keyword, region)
    for region_id, place_keywords in location_routing.items():
        for place in place_keywords:
            for m in re.finditer(rf"\b{re.escape(normalize_text(place))}\b", norm):
                hits.append((m.start(), m.end(), place, region_id))
    # keep the longest match when one place name sits inside another ("davao" inside "davao del sur")
    hits.sort(key=lambda h: (h[0], -(h[1] - h[0])))
    kept = []
    for h in hits:
        if any(k[0] <= h[0] and h[1] <= k[1] for k in kept):
            continue
        kept.append(h)
    places, regions = [], []
    for start, end, kw, rid in kept:
        with_city = norm[end:end + 5] == " city" and not kw.endswith("city")
        name = _display_place(kw, with_city)
        if name not in [p["name"] for p in places]:
            places.append({"name": name, "keyword": kw, "region": rid})
        if rid not in regions:
            regions.append(rid)

    ambiguous = None
    if not places:
        for key, info in AMBIGUOUS_PLACES.items():
            if re.search(info["pattern"], norm):
                ambiguous = {"name": key.capitalize(), "options": list(info["options"])}
                break

    residence = bool(_RESIDENCE_ONLY.search(text or ""))
    unrecognized = None
    if residence and not places and not ambiguous:
        m = _PLACE_CAPTURE.search(text or "")
        if m:
            words = m.group(1).rstrip(".,;:!?").split()
            while words and words[-1].lower() in _NOT_A_PLACE:
                words.pop()
            if words and words[0].lower() not in _NOT_A_PLACE:
                unrecognized = " ".join(words)

    return {"region": extract_location(text, location_routing), "regions": regions, "places": places,
            "conflict": len(regions) > 1, "ambiguous": ambiguous, "unrecognized": unrecognized,
            "residence_statement": residence}


def extract_attributes_and_facts(raw_text: str) -> dict:
    """
    Extracts working memory facts, disqualifiers, and user region.
    Returns:
        dict: {
            "facts": { "is_indigent": True, "has_medical_emergency": True, ... },
            "user_region": "REGION_XI",
            "matched_keywords": { ... }
        }
    """
    dict_data = load_attribute_dictionary()
    attributes = dict_data.get("attributes", {})
    location_routing = dict_data.get("location_routing", {})

    norm = normalize_text(raw_text)

    facts = {}
    matched_keywords = {}

    # 1. Match attributes against English and Cebuano keywords
    for attr_key, attr_info in attributes.items():
        ceb_words = attr_info.get("keywords_cebuano", [])
        eng_words = attr_info.get("keywords_english", [])
        all_keywords = ceb_words + eng_words

        for kw in all_keywords:
            clean_kw = normalize_text(kw)
            pattern = rf"\b{re.escape(clean_kw)}\b"

            if re.search(pattern, norm):
                facts[attr_key] = True
                if attr_key not in matched_keywords:
                    matched_keywords[attr_key] = []
                matched_keywords[attr_key].append(kw)
                break  # Matched this attribute, move to next attribute

    # 2. Extract Geographic Region
    location = extract_location_details(raw_text, location_routing)
    detected_region = location["region"]
    if detected_region:
        facts["user_region"] = detected_region

    return {
        "facts": facts,
        "user_region": detected_region,
        "location": location,
        "matched_keywords": matched_keywords
    }


# Self-test when run directly
if __name__ == "__main__":
    sample_queries = [
        "Maayong adlaw, na-admit akong papa sa ospital diri sa Tagum unya indigent mi.",
        "Permanente ko nga kawani sa munisipyo apan gusto ko moapil sa TUPAD.",
        "Usa ko ka mag-uuma ug humay sa Midsayap nga nakalista sa RSBSA unya usa ra ka ektarya akong yuta.",
        "Tabang tambal palihog."
    ]

    print("=== Testing Attribute & Fact Extractor ===")
    for q in sample_queries:
        result = extract_attributes_and_facts(q)
        print(f"\nQuery: {q}")
        print(f"Detected Region: {result['user_region']}")
        print(f"Extracted Facts: {result['facts']}")
        print(f"Matched Words:   {result['matched_keywords']}")