"""
SerbisyoDali - Fact manager (TRUE / FALSE / UNKNOWN working memory)

Wraps Partner 1's attribute extractor (which only ever reports True and has no
negation) and adds what the expert system needs:

  * three-valued facts with the user's own words kept as evidence
  * clause-level negation ("Dili mi kabus", "I am not indigent" -> FALSE)
  * numeric age and hectare parsing (replaces keyword guesses)
  * weak keywords ("unemployed", bare "kawani") stay UNKNOWN
  * topic facts (what the person is asking for), TRUE-only
  * short answers to pending questions ("yes", "oo", "18", "2 hectares")
  * contradiction detection and updating when the user corrects themselves

Nothing here decides eligibility, and nothing is invented: a fact is only ever
set from the user's text, a numeric parse of it, or an answer to a question.
"""

import copy
import json
import os
import re

try:
    from nlp.preprocessing import normalize_text
    from nlp.attribute_extractor import extract_attributes_and_facts, load_attribute_dictionary
except ImportError:  # pragma: no cover
    from preprocessing import normalize_text
    from attribute_extractor import extract_attributes_and_facts, load_attribute_dictionary

TRUE, FALSE, UNKNOWN = "TRUE", "FALSE", "UNKNOWN"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

with open(os.path.join(ROOT, "data", "rules.json"), encoding="utf-8") as _f:
    _RULES = json.load(_f)
FACT_DEFS = _RULES["fact_definitions"]
QUESTIONS = _RULES["questions"]

# Partner 1 attribute key -> fact name used by the rules
EXTRACTOR_TO_FACT = {d["extractor_key"]: name for name, d in FACT_DEFS.items() if d.get("extractor_key")}
# Facts derived only from numbers, not from Partner 1 keywords
NUMERIC_ONLY = {"age_between_15_and_30", "tills_two_hectares_or_less"}
# Keywords that on their own are not enough to set the fact (kept normalised)
WEAK_KEYWORDS = {
    "is_displaced_or_underemployed": {"unemployed", "out of work"},
    "is_regular_government_employee": {"kawani", "permanente"},
    "is_student_or_out_of_school_youth": {"youth"},
}

# Need facts: a missing item ("wala koy puhunan") signals the need, so negation must not flip them.
NEGATION_EXEMPT = {"intends_to_start_micro_enterprise", "is_stranded_or_emergency_travel", "is_at_least_18_years_old"}

NEGATORS = {
    "not", "no", "never", "without", "neither", "nor", "cannot",
    "isn", "aren", "wasn", "weren", "don", "didn", "doesn", "hasn", "haven", "wouldn", "couldn",
    "dili", "di", "wala", "walay", "ayaw", "hindi",
}
YES_WORDS = {"yes", "yeah", "yep", "yup", "oo", "uo", "opo", "sure", "correct", "tama", "husto", "mao", "naa", "meron"}
NO_WORDS = {"no", "nope", "dili", "hindi", "wala", "walay", "ayaw", "di"}

CLAUSE_SPLIT = re.compile(r"(?<!\d)[.]+|[.]+(?!\d)|[;!?,\n]+|\b(?:but|however|pero|apan|unya|tapos)\b", re.I)


def split_clauses(text):
    return [c.strip() for c in CLAUSE_SPLIT.split(text or "") if c and c.strip()]


# ------------------------------------------------------------------ patterns
def _p(*pats):
    return [re.compile(p) for p in pats]

# Facts Partner 1's keyword lists miss. Applied to normalised clauses. TRUE only.
SUPPLEMENTAL_TRUE = {
    "has_medical_emergency": _p(r"\b(?:na|gi)ospital", r"\bgiospital\b", r"\boperasyon\b"),
    "is_government_employee": _p(
        r"\b(?:municipal|city|provincial|barangay|government|public|lgu|national) (?:employee|worker|staff|official|personnel)s?\b",
        r"\bcivil serv(?:ant|ice)\b", r"\bplantilla\b", r"\bempleyado sa (?:gobyerno|munisipyo|lungsod|probinsya)\b"),
    "is_enrolled_college_student": _p(
        r"\bcollege (?:freshman|sophomore|junior|senior|student)s?\b",
        r"\b(?:1st|2nd|3rd|4th|first|second|third|fourth) year (?:college|student)\b",
        r"\bestudyante\b.{0,12}\b(?:kolehiyo|college|unibersidad|university)\b",
        r"\b(?:enrolled|studying|nag eskwela|nagaaral) (?:in|at|sa) (?:a |an |the )?(?:college|university|kolehiyo|unibersidad)\b"),
    "intends_to_start_micro_enterprise": _p(
        r"\bstart(?:ing)? (?:a |an |my own |our )?(?:\w+ ){0,3}(?:bakery|store|shop|business|carinderia|karenderya|panindahan|enterprise)\b",
        r"\blivelihood (?:capital|program|assistance|grant|project)\b", r"\b(?:panindahan|karenderya|karinderya)\b"),
    "has_deceased_dependent": _p(r"\bpag ?palubong\b", r"\bpalubong\b"),
    "is_stranded_or_emergency_travel": _p(
        r"\b(?:get|go|going) back home\b", r"\bmissed (?:my|the|our) (?:ferry|boat|bus|flight|ship)\b",
        r"\bpamasahe\b.{0,15}\bpauli\b", r"\bpauli\b.{0,15}\bpamasahe\b", r"\bwalay pamasahe\b"),
    "is_displaced_or_underemployed": _p(
        r"\bnawad an\b.{0,25}\btrabaho\b",
        r"\bnatangtang\b.{0,15}\btrabaho\b",
        r"\blost (?:my|our|his|her) (?:\w+ ){0,3}(?:job|work|livelihood)\b",
        r"\blaid off\b",
        r"\bnawala(?:an)?\b.{0,20}\b(?:tindahan|negosyo|trabaho|panginabuhian)\b"),
    "already_enjoying_full_scholarship_grant": _p(
        r"\b(?:dost|full|100)\b.{0,30}\bscholar(?:ship)?\b",
        r"\bdost scholar\b"),
    "seeks_work_or_emergency_employment": _p(
        r"\btupad\b",
        r"\bemergency (?:temporary |cash )?(?:work|employment|jobs?)\b",
        r"\btemporary (?:work|employment)\b",
        r"\bcash for work\b",
        r"\b(?:nangita|mangita|pangita|gipangita)\b.{0,15}\btrabaho\b",
        r"\blooking for (?:a )?(?:job|work)\b",
        r"\b(?:need|want) (?:a )?(?:job|work)\b",
        r"\bwala(?:y)? (?:ko |mi )?(?:ang |ug )?trabaho\b"),
    "seeks_student_job": _p(
        r"\bspes\b",
        r"\bsummer (?:job|jobs|work|employment)\b",
        r"\b(?:vacation|bakasyon) (?:job|jobs|work|employment)\b",
        r"\bearn(?:ing)? money (?:during|this|sa) (?:the )?(?:vacation|summer|bakasyon)\b",
        r"\bworking student\b",
        r"\bpart ?time (?:job|work)\b",
        r"\b(?:job|work|employment|trabaho)\b.{0,60}\b(?:this |karong )?summer\b",
        r"\b(?:this |karong )?summer\b.{0,60}\b(?:job|work|employment|trabaho)\b"),
    "seeks_education_aid": _p(
        r"\bscholarship\b", r"\btulong dunong\b", r"\bched\b", r"\btuition\b", r"\bmatrikula\b",
        r"\bschool fees?\b", r"\bnagpa eskwela\b", r"\bpa eskwela\b", r"\bpaeskwela\b",
        r"\btdp\b", r"\bunifast\b", r"\btes\b"),
    "seeks_farmer_aid": _p(r"\bfarmers?\b", r"\bmag uuma\b", r"\bmanunuma\b", r"\brsbsa\b"),
    "farms_rice": _p(
        r"\bhumay\b", r"\bpalay\b",
        r"\brice (?:farmers?|farm(?:ing)?|fields?|plots?|lands?|areas?)\b",
        r"\b(?:farm|plant|grow|till)(?:s|ing)? rice\b"),
    "has_unliquidated_previous_SLP_grant": _p(
        r"\bunliquidated\b", r"\bnot (?:yet )?liquidated\b", r"\bwala pa (?:ko |mi )?(?:na )?liquidat"),
    "household_member_availed_tupad_this_year": _p(
        r"\btupad\b.{0,40}\b(?:this year|karong tuiga|karong tuig)\b.{0,30}\b(?:already|got|received|nakadawat|nakakuha)\b",
        r"\b(?:already|got|received|nakadawat|nakakuha)\b.{0,30}\btupad\b.{0,30}\b(?:this year|karong tuiga|karong tuig)\b"),
    "household_income_within_spes_threshold": _p(
        r"\b(?:below|under|ubos sa) (?:the )?poverty (?:line|threshold)\b"),
}
SUPPLEMENTAL_FALSE = {
    "is_registered_in_RSBSA": _p(
        r"\b(?:wala|walay|dili|not|no|never|di)\b.{0,25}\brsbsa\b",
        r"\bunregistered\b.{0,20}\brsbsa\b"),
    "household_income_within_spes_threshold": _p(
        r"\b(?:above|over|labaw sa) (?:the )?poverty (?:line|threshold)\b"),
}
NEGATION_AWARE_SUPPLEMENTAL = {"is_enrolled_college_student", "is_government_employee",
                               "already_enjoying_full_scholarship_grant", "farms_rice", "is_displaced_or_underemployed"}
OTHER_CROP = re.compile(r"\b(?:corn|mais|vegetables?|gulay|coconut|niyog|banana|saging|cacao|coffee|sugarcane|tubo|abaca|rubber|mango|durian)\b")
FARM_CONTEXT = re.compile(r"\b(?:farmers?|farm|farming|mag uuma|uma|tanom|plantation|grower)\b")

# ------------------------------------------------------------------ numbers
POSSESSIVES = {"my", "our", "akong", "among", "iyang", "ilang"}
RELATION = {
    "anak", "son", "daughter", "child", "kid", "baby", "papa", "mama", "nanay",
    "tatay", "lolo", "lola", "asawa", "husband", "wife", "brother", "sister", "manghod", "igsoon", "father",
    "mother", "friend", "ginikanan", "parents", "uncle", "tiyo", "tiya", "grandson", "granddaughter", "apo",
}
AGE_PATTERNS = _p(
    r"\b(\d{1,2})\s+pa lang\b",
    r"\b(\d{1,2})\s*(?:years?|yrs?|yr)\s*old\b",
    r"\b(\d{1,2})\s*(?:anyos|ka tuig|tuig)\b",
    r"\bedad\s*(?:nako |ko |ay |is |nga )?(\d{1,2})\b",
    r"\bage(?:d)?\s*(?:is |of )?(\d{1,2})\b",
    r"\bi (?:am|m) (\d{1,2})\b",
)
NUMWORDS = {"usa": 1, "isa": 1, "one": 1, "duha": 2, "two": 2, "tulo": 3, "three": 3, "upat": 4, "four": 4,
            "lima": 5, "five": 5, "unom": 6, "six": 6, "pito": 7, "walo": 8, "siyam": 9, "napulo": 10, "ten": 10}
_NUM = r"(\d+(?:point\d+)?|" + "|".join(NUMWORDS) + r")"
AREA_RE = re.compile(_NUM + r"(?:\s+(?:ra|lang|only))?(?:\s+ka)?(?:\s+(?:a|ug|og))?\s*(?:hectares?|has?|ektarya|ektaryang)\b")
HALF_RE = re.compile(r"\b(?:tunga|half)(?:\s+(?:sa|of a|of|a))?\s*(?:hectare|ektarya)\b")
ANY_AREA_WORD = re.compile(r"\b(?:hectares?|ektarya)\b")
LE_CUES = ("dili molapas", "not more than", "not exceed", "not exceeding", "less than", "ubos sa", "up to", "at most", "maximum")
GT_CUES = ("more than", "over", "above", "labaw sa", "molapas sa", "exceeds")


def _tok(s):
    return s.split()


def parse_age(norm_clause):
    """Return the speaker's age, or None. Ignores ages of relatives."""
    ages = parse_ages(norm_clause)
    return ages[0] if ages else None


def parse_ages(norm_clause):
    """Every age the speaker states about themselves in this clause (in order, duplicates removed)."""
    found = []
    for pat in AGE_PATTERNS:
        for m in pat.finditer(norm_clause):
            toks_before = _tok(norm_clause[:m.start()])
            before = toks_before[-3:]
            after = _tok(norm_clause[m.end():])[:2]
            # "my 5 year old", "akong anak 5 anyos", "a 17 year old son" are about someone else.
            # A possessive earlier in the sentence ("I lost my job and I am 30") is not.
            if (toks_before and toks_before[-1] in POSSESSIVES) or any(t in RELATION for t in before) \
                    or any(t in RELATION for t in after):
                continue
            age = int(m.group(1))
            if 0 < age < 120 and age not in found:
                found.append(age)
    return found


def _num(tok):
    return float(tok.replace("point", ".")) if re.match(r"^\d", tok) else float(NUMWORDS[tok])


def parse_hectares(norm_clause):
    """Return (state, total_hectares_or_None). state in TRUE/FALSE/UNKNOWN for '<= 2 ha'."""
    values, state_hint = [], None
    for m in HALF_RE.finditer(norm_clause):
        values.append(0.5)
    for m in AREA_RE.finditer(norm_clause):
        n = _num(m.group(1))
        before = " ".join(_tok(norm_clause[:m.start()])[-3:])
        if any(c in before for c in LE_CUES):
            state_hint = "LE"
        elif any(c in before for c in GT_CUES):
            state_hint = "GT"
        values.append(n)
    if not values:
        return (UNKNOWN, None) if ANY_AREA_WORD.search(norm_clause) else (None, None)
    total = sum(values)
    if state_hint == "GT":
        return (FALSE if total >= 2 else UNKNOWN, total)
    if state_hint == "LE":
        return (TRUE if total <= 2 else UNKNOWN, total)
    return (TRUE if total <= 2 else FALSE, total)


# ------------------------------------------------------------------ store
class FactManager:
    """Holds the conversation's facts. One instance per conversation."""

    def __init__(self):
        self.turn = 0
        self.facts = {}            # name -> {"value", "evidence": [...], "updated_turn"}
        self.conflicts = []        # every contradiction seen
        self.weak_evidence = []    # keywords noticed but not enough to set a fact
        self.region = None
        self.place = None            # how the person named their place, e.g. "Tagum City" (kept across turns)
        self.place_key = None        # the matched place names, so "Tagum" after "Tagum City" is not a change
        self.location_event = None   # what this turn did to the location (see _update_location); reset every turn
        self.office_pending_turn = None   # turn in which an office question was left waiting for a place or program
        self.messages = []         # last few raw messages (context for follow-ups)
        self.pending_questions = []
        self.focus_service = None
        self.last_candidates = []
        self.seen_candidates = []   # every service the facts have ever pointed to
        self.age = None
        self._attrs = load_attribute_dictionary()["attributes"]

    # ---- public API
    def ingest(self, text, pending_questions=None, nlp_output=None):
        """Read one user message. Returns a summary of what changed."""
        self.turn += 1
        self.messages = (self.messages + [text])[-8:]
        pending = list(pending_questions if pending_questions is not None else self.pending_questions)
        obs = []  # (fact, value, evidence_text, source)
        p1 = nlp_output or extract_attributes_and_facts(text)
        self._update_location(p1)

        for clause in split_clauses(text):
            norm = normalize_text(clause)
            if not norm:
                continue
            obs += self._scan_partner1(clause, norm, p1.get("facts", {}))
            obs += self._scan_supplemental(clause, norm)
            obs += self._scan_numbers(clause, norm)
        obs += self._pending_answers(text, pending)

        summary = {"turn": self.turn, "set": [], "conflicts": [], "weak": []}
        self._apply(obs, summary)
        return summary

    def _update_location(self, p1):
        """Keep the person's place across turns and note what this turn did to it.

        self.location_event is None when the message said nothing about a place, otherwise a dict with
        kind = "set" | "changed" | "conflict" | "ambiguous" | "unrecognized". A place is never guessed:
        a name that is not in the routing table, or that belongs to two regions, clears nothing and
        sets nothing unless the person was clearly stating where they live, in which case the old
        place is dropped (it would be stale) and the person is asked again.
        """
        self.location_event = None
        loc = p1.get("location")
        if loc is None:   # caller supplied its own NLP output without place details: legacy behaviour
            if p1.get("user_region"):
                self.region = p1["user_region"]
            return
        names = [p["name"] for p in loc.get("places", [])]
        if loc.get("conflict"):
            self.region, self.place, self.place_key = None, None, None
            self.location_event = {"turn": self.turn, "kind": "conflict", "places": names,
                                   "regions": list(loc["regions"])}
        elif loc.get("places"):
            label = ", ".join(names[:2])
            region = loc["places"][0]["region"]
            key = [p["keyword"] for p in loc["places"][:2]]
            changed = self.region is not None and (region != self.region or key != self.place_key)
            self.location_event = {"turn": self.turn, "kind": "changed" if changed else "set", "place": label,
                                   "region": region, "previous_place": self.place if changed else None,
                                   "previous_region": self.region if changed else None}
            self.region, self.place, self.place_key = region, label, key
        elif loc.get("ambiguous"):
            if loc.get("residence_statement"):
                self.region, self.place, self.place_key = None, None, None
            self.location_event = {"turn": self.turn, "kind": "ambiguous", **loc["ambiguous"]}
        elif loc.get("unrecognized"):
            self.region, self.place, self.place_key = None, None, None
            self.location_event = {"turn": self.turn, "kind": "unrecognized", "name": loc["unrecognized"]}

    def snapshot(self):
        """fact name -> TRUE / FALSE / UNKNOWN for every fact the rules know."""
        return {name: self.facts.get(name, {}).get("value", UNKNOWN) for name in FACT_DEFS}

    def evidence(self, fact):
        return list(self.facts.get(fact, {}).get("evidence", []))

    def to_dict(self):
        d = {k: copy.deepcopy(v) for k, v in self.__dict__.items() if k != "_attrs"}
        return d

    @classmethod
    def from_dict(cls, d):
        fm = cls()
        for k, v in d.items():
            setattr(fm, k, v)
        return fm

    # ---- extraction
    def _scan_partner1(self, clause, norm, p1_facts):
        out = []
        for key, fact in EXTRACTOR_TO_FACT.items():
            if not p1_facts.get(key) or fact in NUMERIC_ONLY:
                continue
            info = self._attrs.get(key, {})
            kws = info.get("keywords_cebuano", []) + info.get("keywords_english", [])
            pos, neg, weak = [], [], []
            for kw in kws:
                ck = normalize_text(kw)
                if not ck:
                    continue
                for m in re.finditer(rf"\b{re.escape(ck)}\b", norm):
                    negated = fact not in NEGATION_EXEMPT and any(t in NEGATORS for t in _tok(norm[:m.start()])[-3:])
                    if ck in WEAK_KEYWORDS.get(key, set()):
                        (weak if not negated else []).append(ck)
                    else:
                        (neg if negated else pos).append(ck)
            if pos and neg:
                out.append((fact, "CONFLICT", clause, "keyword:" + (pos + neg)[0]))
            elif pos:
                out.append((fact, TRUE, clause, "keyword:" + pos[0]))
            elif neg:
                out.append((fact, FALSE, clause, "negated:" + neg[0]))
            elif weak:
                out.append((fact, "WEAK", clause, "weak:" + weak[0]))
        return out

    def _scan_supplemental(self, clause, norm):
        out = []
        for fact, pats in SUPPLEMENTAL_TRUE.items():
            for p in pats:
                m = p.search(norm)
                if m:
                    negated = fact in NEGATION_AWARE_SUPPLEMENTAL and any(t in NEGATORS for t in _tok(norm[:m.start()])[-3:])
                    out.append((fact, FALSE if negated else TRUE, clause, ("negated:" if negated else "pattern:") + p.pattern[:40]))
                    break
        for fact, pats in SUPPLEMENTAL_FALSE.items():
            for p in pats:
                if p.search(norm):
                    out.append((fact, FALSE, clause, "pattern:" + p.pattern[:40]))
                    break
        if OTHER_CROP.search(norm) and FARM_CONTEXT.search(norm) and not any(
                p.search(norm) for p in SUPPLEMENTAL_TRUE["farms_rice"]):
            out.append(("farms_rice", FALSE, clause, "other_crop"))
        return out

    def _scan_numbers(self, clause, norm):
        out = []
        ages = parse_ages(norm)
        if len(ages) > 1:  # "I am 17 and I am 30": do not guess
            out.append(("is_at_least_18_years_old", "CONFLICT", clause, "ages:" + ",".join(map(str, ages))))
            out.append(("age_between_15_and_30", "CONFLICT", clause, "ages:" + ",".join(map(str, ages))))
        age = ages[0] if len(ages) == 1 else None
        if age is not None:
            self.age = age
            out.append(("is_at_least_18_years_old", TRUE if age >= 18 else FALSE, clause, f"age:{age}"))
            out.append(("age_between_15_and_30", TRUE if 15 <= age <= 30 else FALSE, clause, f"age:{age}"))
        decimal_safe = normalize_text(re.sub(r"(\d)\.(\d)", r"\1point\2", clause))   # the cleaner would turn 1.5 into "1 5"
        state, total = parse_hectares(decimal_safe)
        if state is not None:
            if state == UNKNOWN:
                self.weak_evidence.append({"turn": self.turn, "fact": "tills_two_hectares_or_less",
                                           "text": clause, "note": "area mentioned without a usable number"})
            else:
                out.append(("tills_two_hectares_or_less", state, clause, f"hectares:{total}"))
        return out

    def _pending_answers(self, text, pending):
        """Apply a short reply to the question the assistant just asked."""
        out = []
        if not pending:
            return out
        norm = normalize_text(text)
        toks = _tok(norm)
        if not toks or len(toks) > 8:
            return out
        bool_qs = [q for q in pending if QUESTIONS.get(q, {}).get("answer_type") == "bool"]
        has_yes = bool(set(toks) & YES_WORDS)
        has_no = bool(set(toks) & NO_WORDS)
        for qid in pending:
            q = QUESTIONS.get(qid)
            if not q or not q["asks"]:
                continue
            fact, kind = q["asks"][0], q["answer_type"]
            if kind == "bool" and len(bool_qs) == 1 and has_yes != has_no:
                out.append((fact, TRUE if has_yes else FALSE, text, f"answer:{qid}"))
            elif kind == "age":
                m = re.fullmatch(r"(?:ako |ko |i am |im )?(\d{1,2})(?: anyos| years old| year old| yrs old)?", norm.strip())
                if m and 0 < int(m.group(1)) < 120:
                    age = int(m.group(1))
                    self.age = age
                    out.append(("is_at_least_18_years_old", TRUE if age >= 18 else FALSE, text, f"answer:{qid}"))
                    out.append(("age_between_15_and_30", TRUE if 15 <= age <= 30 else FALSE, text, f"answer:{qid}"))
            elif kind == "hectares":
                m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(?:ha|hectares?|ektarya)?", text.strip().lower())
                if m:
                    n = float(m.group(1).replace(",", "."))
                    out.append((fact, TRUE if n <= 2 else FALSE, text, f"answer:{qid}"))
        return out

    # ---- applying observations
    def _apply(self, obs, summary):
        by_fact = {}
        for fact, value, ev, src in obs:
            by_fact.setdefault(fact, []).append((value, ev, src))
        for fact, items in by_fact.items():
            values = {v for v, _, _ in items if v in (TRUE, FALSE, "CONFLICT")}
            if not values:  # only weak evidence
                for _, ev, src in items:
                    self.weak_evidence.append({"turn": self.turn, "fact": fact, "text": ev, "note": src})
                    summary["weak"].append(fact)
                continue
            ev_text = items[0][1]
            if "CONFLICT" in values or values == {TRUE, FALSE}:
                self._conflict(fact, UNKNOWN, ev_text, "contradiction within one message", summary, items)
                continue
            value = values.pop()
            self._set(fact, value, ev_text, items[0][2], summary)

    def _set(self, fact, value, evidence, source, summary):
        cur = self.facts.get(fact)
        entry = {"turn": self.turn, "text": evidence, "source": source}
        if cur is None or cur["value"] == UNKNOWN:
            self.facts[fact] = {"value": value, "evidence": (cur["evidence"] if cur else []) + [entry],
                                "updated_turn": self.turn}
            summary["set"].append(fact)
        elif cur["value"] == value:
            cur["evidence"].append(entry)
        else:
            self.conflicts.append({"fact": fact, "turn": self.turn, "previous_value": cur["value"],
                                   "previous_evidence": cur["evidence"][-1]["text"], "new_value": value,
                                   "new_evidence": evidence, "resolution": "latest statement used"})
            summary["conflicts"].append(fact)
            self.facts[fact] = {"value": value, "evidence": cur["evidence"] + [entry], "updated_turn": self.turn}
            summary["set"].append(fact)

    def _conflict(self, fact, value, evidence, why, summary, items):
        self.conflicts.append({"fact": fact, "turn": self.turn, "previous_value": self.facts.get(fact, {}).get("value", UNKNOWN),
                               "previous_evidence": None, "new_value": value, "new_evidence": evidence,
                               "resolution": why + "; set to UNKNOWN until confirmed"})
        self.facts[fact] = {"value": UNKNOWN, "evidence": self.facts.get(fact, {}).get("evidence", []) +
                            [{"turn": self.turn, "text": evidence, "source": "conflict"}], "updated_turn": self.turn}
        summary["conflicts"].append(fact)
