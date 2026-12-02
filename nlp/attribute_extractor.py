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
from preprocessing import normalize_text

ATTRIBUTES_FILE = os.path.join(os.path.dirname(__file__), "data", "attributes.json")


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
    """
    norm = normalize_text(text)
    for region_id, place_keywords in location_routing.items():
        for place in place_keywords:
            # Word-boundary matching to prevent false sub-string matches
            pattern = rf"\b{re.escape(place)}\b"
            if re.search(pattern, norm):
                return region_id
    return None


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
    detected_region = extract_location(raw_text, location_routing)
    if detected_region:
        facts["user_region"] = detected_region

    return {
        "facts": facts,
        "user_region": detected_region,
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