"""
SerbisyoDali Text Preprocessing Module
Handles text cleaning, clitic expansion, normalization, and tokenization
for Cebuano/Bisaya, English, and Taglish/Bislish inputs.
"""

import re
import string

# Common Cebuano clitic/contraction expansion dictionary
CEBUANO_CONTRACTIONS = {
    r"\bko'g\b": "ko ug",
    r"\bkog\b": "ko ug",
    r"\bka'g\b": "ka ug",
    r"\bkag\b": "ka ug",
    r"\bko'y\b": "ko ang",
    r"\bka'y\b": "ka ang",
    r"\bmo'g\b": "mo ug",
    r"\bmi'g\b": "mi ug",
    r"\bmig\b": "mi ug",
    r"\bmangayo'g\b": "mangayo ug",
    r"\bmangayog\b": "mangayo ug",
    r"\bnaa'y\b": "naa ang",
    r"\bnaay\b": "naa ang",
    r"\bwa'y\b": "wala ang",
    r"\bway\b": "wala ang",
    r"\bwa\b": "wala",
}

# Stopwords for keyword filtering (keeps meaningful content words)
CEBUANO_STOPWORDS = {
    "ang", "ug", "sa", "mga", "kay", "nga", "ni", "si", "og",
    "ug", "para", "diri", "didto", "unta", "man", "ba", "ka"
}

ENGLISH_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "to", "for",
    "of", "in", "on", "at", "by", "from", "and", "or", "so"
}

STOPWORDS = CEBUANO_STOPWORDS.union(ENGLISH_STOPWORDS)


def normalize_text(text: str) -> str:
    """
    Lowercase text, expand common contractions, remove URLs/special symbols,
    and normalize repeated punctuation.
    """
    if not isinstance(text, str):
        return ""

    # Lowercase
    cleaned = text.lower().strip()

    # Expand Cebuano contractions
    for pattern, replacement in CEBUANO_CONTRACTIONS.items():
        cleaned = re.sub(pattern, replacement, cleaned)

    # Normalize hyphens (e.g., 'na-admit' -> 'na admit', 'mag-uuma' -> 'mag uuma')
    # but keep alphanumeric tokens intact
    cleaned = re.sub(r"(\w+)-(\w+)", r"\1 \2", cleaned)

    # Remove punctuation except standard word boundaries
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)

    # Collapse extra spaces
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    return cleaned


def tokenize(text: str) -> list[str]:
    """
    Converts normalized text into a list of word tokens.
    """
    cleaned = normalize_text(text)
    if not cleaned:
        return []
    return cleaned.split()


def extract_keywords(text: str, remove_stopwords: bool = True) -> list[str]:
    """
    Returns unique meaningful tokens from input text.
    """
    tokens = tokenize(text)
    if remove_stopwords:
        tokens = [t for t in tokens if t not in STOPWORDS and len(t) > 1]
    return tokens


# Quick self-test to verify preprocessing works directly
if __name__ == "__main__":
    sample_queries = [
        "Maayong adlaw, na-admit akong papa sa ospital diri sa Tagum unya indigent mi... ???",
        "Kailangan nako ug kwarta kay nawad-an kog trabaho sa tindahan!",
        "Mag-uuma ko sa Midsayap nga nakalista sa RSBSA."
    ]

    print("=== Testing Preprocessing Pipeline ===")
    for query in sample_queries:
        print(f"\nOriginal:   {query}")
        print(f"Normalized: {normalize_text(query)}")
        print(f"Tokens:     {tokenize(query)}")
        print(f"Keywords:   {extract_keywords(query)}")