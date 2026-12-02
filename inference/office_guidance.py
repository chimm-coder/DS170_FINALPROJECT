"""
SerbisyoDali - office guidance helpers (which office is the right place to start?)

Pure functions, no state. They answer two questions for the decision handler:

  1. Which program does the person mean when they ask where to go?
     identify_programs(text) reads explicit program names (TUPAD, SPES, AICS, SLP, CHED TDP, RFFA),
     agency names (DSWD, DOLE, DA, CHED) and office types (PESO, CSWDO/MSWDO, SLP Project Development
     Officer, City/Municipal Agriculture Office, school scholarship office).
  2. Which programs share the same local office?
     OFFICE_GROUP says so. TUPAD and SPES both start at the PESO; the three AICS services and SLP start at
     the social welfare side; CHED TDP starts at the school; RFFA starts at the agriculture office.
     Programs are never assumed to use the same office unless they are in the same group.

Nothing here contains an address, phone number or jurisdiction. Local offices are named only by type
(the wording is in response_templates.LOCAL_POINT). Regional offices come from data/services.json and are
only looked up for a region the location mapping produced.
"""

import re

try:
    from nlp.preprocessing import normalize_text
except ImportError:  # pragma: no cover
    from preprocessing import normalize_text

AICS_ALL = ["DSWD_AICS_MED", "DSWD_AICS_BURIAL", "DSWD_AICS_TRANSPO"]

# service id -> the kind of local office a person should approach first
OFFICE_GROUP = {
    "DSWD_AICS_MED": "CSWDO",
    "DSWD_AICS_BURIAL": "CSWDO",
    "DSWD_AICS_TRANSPO": "CSWDO",
    "DSWD_SLP": "SLP",
    "DOLE_TUPAD": "PESO",
    "DOLE_SPES": "PESO",
    "CHED_TDP": "HEI",
    "DA_RFFA": "CAO",
}

# (pattern on normalised text, service ids, kind). Order only affects the order programs are listed in.
_ALIASES = [
    # program names
    (r"\btupad\b|\btulong panghanapbuhay\b", ["DOLE_TUPAD"], "program"),
    (r"\bspes\b|\bspecial program for (?:the )?employment of students\b", ["DOLE_SPES"], "program"),
    (r"\baics\b|\bassistance to individuals in crisis", AICS_ALL, "program"),
    (r"\bslp\b|\bsustainable livelihood\b", ["DSWD_SLP"], "program"),
    (r"\btdp\b|\btulong dunong\b|\bched\b|\bunifast\b", ["CHED_TDP"], "program"),
    (r"\brffa\b|\brice farmers? financial assistance\b|\brsbsa\b", ["DA_RFFA"], "program"),
    # office types
    (r"\bpeso\b|\bpublic employment service offices?\b", ["DOLE_TUPAD", "DOLE_SPES"], "office"),
    (r"\bcswdo\b|\bmswdo\b|\b(?:city|municipal) social welfare\b|\bsocial welfare (?:and development )?offices?\b",
     AICS_ALL + ["DSWD_SLP"], "office"),
    (r"\bproject development officer\b|\bslp pdo\b", ["DSWD_SLP"], "office"),
    (r"\b(?:city|municipal) agriculture offices?\b|\bagriculture offices?\b", ["DA_RFFA"], "office"),
    (r"\bscholarship (?:and financial assistance )?offices?\b|\bfinancial assistance offices?\b|\bstudent affairs\b",
     ["CHED_TDP"], "office"),
    # agencies
    (r"\bdswd\b|\bdepartment of social welfare\b", AICS_ALL + ["DSWD_SLP"], "agency"),
    (r"\bdole\b|\bdepartment of labor\b", ["DOLE_TUPAD", "DOLE_SPES"], "agency"),
    (r"\bdepartment of agriculture\b", ["DA_RFFA"], "agency"),
]
_ALIASES = [(re.compile(p), ids, kind) for p, ids, kind in _ALIASES]
# "DA" is only the Department of Agriculture when it is written in capitals; "da" is an ordinary syllable.
_DA_RAW = re.compile(r"\bDA\b")


def identify_programs(text):
    """Service ids named in `text` by program, office type or agency, in order of first appearance.

    Returns a list of unique service ids (possibly empty). A name that belongs to several programs
    (for example PESO -> TUPAD and SPES) returns all of them; the caller groups them by office.
    """
    norm = normalize_text(text)
    found = []   # (position, ids)
    for pat, ids, _kind in _ALIASES:
        m = pat.search(norm)
        if m:
            found.append((m.start(), ids))
    if _DA_RAW.search(text or ""):
        found.append((_DA_RAW.search(text).start(), ["DA_RFFA"]))
    out = []
    for _, ids in sorted(found, key=lambda x: x[0]):
        for sid in ids:
            if sid not in out:
                out.append(sid)
    return out


def group_programs(service_ids):
    """Split service ids into [(office_group, [service ids])] keeping first-seen order."""
    groups = []
    for sid in service_ids:
        g = OFFICE_GROUP.get(sid)
        if g is None:
            continue
        for existing in groups:
            if existing[0] == g:
                if sid not in existing[1]:
                    existing[1].append(sid)
                break
        else:
            groups.append((g, [sid]))
    return groups
