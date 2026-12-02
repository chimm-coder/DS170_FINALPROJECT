"""
SerbisyoDali - Decision handler

Turns classifier output + rule-engine output into one of the five application statuses:

    POTENTIAL_MATCH | NEEDS_CLARIFICATION | NOT_MATCHED_BASED_ON_STATED_RULES
    UNSUPPORTED | UNINTELLIGIBLE

It never produces "eligible", "approved" or "guaranteed". `response_kind` says how the
reply should be shaped (greeting, potential_match, needs_clarification, multi_choice, ...).

process_turn() is the per-message pipeline used by the Flask route:
    classify -> fact manager -> rule engine -> decision
and it keeps conversation state (pending questions, candidate list, chosen focus)
on the FactManager so short follow-ups like "oo", "18" or "the medical one" work.
"""

import re

try:
    from nlp.intent_classifier import classify_intent_and_category
    from nlp.preprocessing import normalize_text
except ImportError:  # pragma: no cover
    from intent_classifier import classify_intent_and_category
    from preprocessing import normalize_text

from inference.rule_engine import RuleEngine, POTENTIAL_MATCH, NEEDS_CLARIFICATION, NOT_MATCHED
from inference.office_guidance import identify_programs, group_programs
from response.response_templates import PROGRAM_NAME_OVERRIDE

S_PM = "POTENTIAL_MATCH"
S_NC = "NEEDS_CLARIFICATION"
S_NM = "NOT_MATCHED_BASED_ON_STATED_RULES"
S_UNSUPPORTED = "UNSUPPORTED"
S_UNINTEL = "UNINTELLIGIBLE"

_ENGINE = None

# Partner 1's classifier knows a short list of out-of-scope services. This supplement covers other common
# requests we cannot help with. It is used ONLY when no program matched, so it can never hide a real need.
OUT_OF_SCOPE_EXTRA = re.compile(
    r"\b(?:phil ?health|sss|gsis|pag ?ibig|pension|senior citizens?|barangay clearance|barangay id|postal id|birth certificate|"
    r"marriage (?:certificate|license)|umid|fisherfolk|fisher folk|fisherm[ae]n|mangingisda|bfar)\b"
    r"|\b(?:apply|enroll|join|get|kuha|pagkuha|apil|mag apply)\b.{0,20}\b4ps\b|\b4ps\b.{0,20}\b(?:application|enrollment|registration)\b")
GREETING_WORDS = {"hi", "hello", "hey", "helo", "hola", "kumusta", "musta"}


def get_engine():
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = RuleEngine()
    return _ENGINE


# ---------------------------------------------------------------- choosing a concern
FOCUS_WORDS = {
    "DSWD_AICS_MED": r"medical|ospital|hospital|tambal|medicine|sakit|aics",
    "DSWD_AICS_BURIAL": r"burial|funeral|lungon|lubong|namatay|punerarya",
    "DSWD_AICS_TRANSPO": r"transport|travel|fare|pasahe|plete|stranded|pauli",
    "DOLE_TUPAD": r"tupad|trabaho|work|job|emergency|displaced",
    "DSWD_SLP": r"slp|negosyo|business|livelihood|puhunan|seed|capital",
    "CHED_TDP": r"tdp|ched|scholar|tulong dunong|tuition|college|kolehiyo|eskwela|school",
    "DOLE_SPES": r"spes|summer|student job",
    "DA_RFFA": r"rffa|farmer|farm|rsbsa|humay|palay|uma|mag uuma",
}
ORDINALS = [r"\b(?:first|una|ang una|1)\b", r"\b(?:second|ikaduha|2)\b", r"\b(?:third|ikatulo|3)\b"]


def resolve_focus(text, candidate_ids):
    """Which of the offered concerns did the user pick? Returns a service id or None."""
    norm = normalize_text(text)
    if not norm or len(norm.split()) > 10 or len(candidate_ids) < 2:
        return None
    hits = [sid for sid in candidate_ids if re.search(rf"\b(?:{FOCUS_WORDS.get(sid, '^$')})\b", norm)]
    if len(hits) == 1:
        return hits[0]
    for i, pat in enumerate(ORDINALS):
        if i < len(candidate_ids) and re.search(pat, norm):
            return candidate_ids[i]
    return None


# ---------------------------------------------------------------- contacts
_PLACEHOLDER = re.compile(r"1234|0000")


def office_info(engine, sid, region):
    """Directory entry for a service in a region. Missing fields are 'None', never a KeyError.
    Numbers that look like placeholders are withheld."""
    svc = engine.services.get(sid, {})
    off = svc.get("regional_offices", {}).get(region)
    if not off:
        return None
    withheld = []
    out = {"service_id": sid, "region_name": off.get("region_name"), "office": off.get("office"),
           "landline": off.get("landline"), "mobile_or_sms": off.get("mobile_or_sms"), "email": off.get("email")}
    for k in ("landline", "mobile_or_sms"):
        v = out[k]
        if v and _PLACEHOLDER.search(v):
            withheld.append(k)
            out[k] = None
    out["withheld_contacts"] = withheld
    return out



# ---------------------------------------------------------------- where to go
def _program_name(engine, sid):
    return PROGRAM_NAME_OVERRIDE.get(sid, engine.services.get(sid, {}).get("service_name", sid))


def build_office_guidance(engine, service_ids, region, place=None):
    """Where to start for these programs.

    One entry per kind of local office (PESO, CSWDO/MSWDO, ...), so programs that really share an office
    are shown once and programs that do not are shown separately. The local office is named by type only.
    The regional office is looked up only when `region` came from the location mapping, and comes only
    from data/services.json (placeholder numbers are withheld by office_info).
    """
    entries = []
    for group, sids in group_programs(service_ids):
        regional, seen = [], set()
        for sid in sids:
            o = office_info(engine, sid, region) if region else None
            if o and o["office"] not in seen:
                seen.add(o["office"])
                regional.append(o)
        entries.append({"group": group, "service_ids": sids,
                        "program_names": [_program_name(engine, x) for x in sids], "regional_offices": regional})
    return {"region": region, "place": place, "entries": entries}


def _attach_guidance(decision, engine, service_ids, region, place):
    """Add 'where to start' to an ordinary single-topic answer once the person's region is known."""
    if region and service_ids:
        g = build_office_guidance(engine, service_ids, region, place)
        decision["office_guidance"] = g
        decision["offices"] = [o for e in g["entries"] for o in e["regional_offices"]]
    return decision


def _office_lookup(base, engine, live, dead, explicit, region, place, event):
    """The 'where should I go?' decision. Returns None only when the original safeguard should apply
    (every program the facts point to already failed a stated rule), so the caller falls through to it.

    The program comes from, in this order: names in the message (program, agency or office type such as
    PESO), narrowed by what the facts say; otherwise the programs the conversation's facts point to
    (which already honours a concern the person picked). The place comes from the fact manager.
    """
    dead_ids = {s["service_id"] for s in dead}
    live_by_id = {s["service_id"]: s for s in live}
    if explicit:
        narrowed = [x for x in explicit if x in live_by_id]
        programs = narrowed or [x for x in explicit if x not in dead_ids]
        if not programs and any(x in dead_ids for x in explicit):
            return None     # the named program failed a stated rule: keep the not_matched answer
    else:
        programs = list(live_by_id)
        if not programs and dead:
            return None
    groups = group_programs(programs)
    kind = event["kind"] if event else None
    region_ok = region if kind not in ("conflict", "ambiguous", "unrecognized") else None

    questions, needs_program = [], False
    if not programs:
        needs_program = True
        questions.append({"question_id": "Q_OFFICE_PROGRAM", "facts": [], "services": []})
    elif len(groups) > 1:
        needs_program = True   # more than one kind of office could apply: do not guess
        questions.append({"question_id": "Q_OFFICE_PROGRAM", "facts": [], "services": []})
    if region_ok is None:
        questions.append({"question_id": "Q_REGION", "facts": [], "services": []})

    out = {**base, "response_kind": "locate_office", "needs_region": region_ok is None,
           "needs_program": needs_program, "questions": questions, "office_guidance": None, "offices": []}
    if programs and not needs_program:
        g = build_office_guidance(engine, programs, region_ok, place)
        out["office_guidance"] = g
        out["offices"] = [o for e in g["entries"] for o in e["regional_offices"]]
        out["primary_service"] = programs[0]
        out["service_details"] = [_details(engine, live_by_id[x]) for x in programs if x in live_by_id]
        out["status"] = S_PM if any(live_by_id.get(x, {}).get("status") == POTENTIAL_MATCH for x in programs) else S_NC
    else:
        out["status"] = S_NC
        if programs:   # several offices could apply: show them as the choices
            out["choices"] = []
            out["ambiguous_programs"] = [_program_name(engine, x) for x in programs]
    return out


# ---------------------------------------------------------------- decision
def _svc_summary(s):
    return {"service_id": s["service_id"], "service_name": PROGRAM_NAME_OVERRIDE.get(s["service_id"], s["service_name"]),
            "status": s["status"], "provisional": s["provisional"], "verification": s["verification"]}


def _details(engine, s):
    return {"service_id": s["service_id"],
            "service_name": PROGRAM_NAME_OVERRIDE.get(s["service_id"], s["service_name"]),
            "agency": engine.services.get(s["service_id"], {}).get("agency", ""),
            "documents": s["documents"], "instructions": s["instructions"],
            "document_rule": s.get("document_rule"), "notes": s["notes"], "cautions": s["cautions"],
            "sources": engine.user_visible_sources(s["source_refs"])}


def decide(intent, category, result, engine, region=None, focus=None, conflicts=None, weak=None,
           place=None, location_event=None, explicit_programs=None):
    base = {"intent": intent, "category": category, "candidate_services": [], "primary_service": None,
            "ask_which_first": False, "choices": [], "questions": [], "missing_facts": [], "explanation": [],
            "cautions": [], "failed": [], "not_matched_services": [], "provisional": False,
            "service_details": [], "offices": [], "needs_region": False, "conflicts": conflicts or [],
            "weak_evidence": weak or [], "sources": [], "response_kind": None, "status": None,
            "needs_program": False, "office_guidance": None, "location_event": location_event, "place": place}

    if intent == "UNINTELLIGIBLE":
        return {**base, "status": S_UNINTEL, "response_kind": "unintelligible"}
    if intent == "OUT_OF_SCOPE":
        return {**base, "status": S_UNSUPPORTED, "response_kind": "unsupported"}
    if intent == "GREETING":
        return {**base, "status": S_NC, "response_kind": "greeting",
                "questions": [{"question_id": "Q_NEED_TYPE", "facts": [], "services": []}]}

    services = result["services"]
    if focus and focus in services:
        services = {focus: services[focus]}
    base["candidate_services"] = [_svc_summary(s) for s in services.values()]

    live = [s for s in services.values() if s["status"] != NOT_MATCHED]
    dead = [s for s in services.values() if s["status"] == NOT_MATCHED]
    base["not_matched_services"] = [_svc_summary(s) for s in dead]

    # office lookup. This must come before the early returns below: the program for an office question
    # (PESO, "AICS", the concern chosen earlier) is often not something the rules matched, so `services`
    # can be empty while the question is perfectly answerable.
    if intent == "LOCATE_OFFICE":
        office = _office_lookup(base, engine, live, dead, explicit_programs or [], region, place, location_event)
        if office is not None:
            return office

    # a place and nothing else: acknowledge it, do not assume a program, ask what help is needed
    if not services and location_event and intent == "INQUIRE_ASSISTANCE":
        kind = location_event["kind"]
        qid = "Q_NEED_TYPE" if kind in ("set", "changed") else "Q_REGION"
        return {**base, "status": S_NC, "response_kind": "location_ack",
                "questions": [{"question_id": qid, "facts": [], "services": []}]}

    # nothing to point to
    if not services:
        return {**base, "status": S_NC, "response_kind": "needs_clarification",
                "questions": engine.select_questions(result)}

    # every candidate failed a stated rule
    if not live:
        failed = [f for s in dead for f in s["failed"]]
        return {**base, "status": S_NM, "response_kind": "not_matched", "primary_service": dead[0]["service_id"],
                "failed": failed, "provisional": any(s["provisional"] for s in dead),
                "explanation": [{"rule_id": f["rule_id"], "text": f["text"]} for f in failed],
                "service_details": [_details(engine, s) for s in dead[:1]]}

    # asking about requirements
    if intent == "CHECK_REQUIREMENTS":
        d = {**base, "status": S_PM if any(s["status"] == POTENTIAL_MATCH for s in live) else S_NC,
             "response_kind": "requirements", "primary_service": live[0]["service_id"],
             "service_details": [_details(engine, s) for s in live],
             "sources": [x for s in live for x in engine.user_visible_sources(s["source_refs"])]}
        return _attach_guidance(d, engine, [s["service_id"] for s in live], region, place)

    # several concerns: list them and ask which first
    if len(live) > 1:
        status = S_PM if any(s["status"] == POTENTIAL_MATCH for s in live) else S_NC
        return {**base, "status": status, "response_kind": "multi_choice", "ask_which_first": True,
                "choices": [s["service_id"] for s in live]}

    s = live[0]
    base.update({"primary_service": s["service_id"], "explanation": s["why"],
                 "cautions": s["cautions"], "provisional": s["provisional"]})
    if s["status"] == POTENTIAL_MATCH:
        d = _details(engine, s)
        out = {**base, "status": S_PM, "response_kind": "potential_match", "service_details": [d],
               "sources": d["sources"]}
        return _attach_guidance(out, engine, [s["service_id"]], region, place)
    qs = engine.select_questions(result, limit=2, focus=s["service_id"])
    out = {**base, "status": S_NC, "response_kind": "needs_clarification", "questions": qs,
           "missing_facts": sorted({f for m in s["missing"] if m["blocking"] for f in m["facts"]})}
    return _attach_guidance(out, engine, [s["service_id"]], region, place)


# ---------------------------------------------------------------- per message pipeline
def process_turn(text, fm, engine=None, classify=None, choice=None):
    """Run one user message through the whole expert-system pipeline and update `fm`."""
    engine = engine or get_engine()
    classify = classify or classify_intent_and_category
    cls = classify(text)
    pending = list(fm.pending_questions)
    offered = list(fm.last_candidates) if len(fm.last_candidates) > 1 else []
    summary = fm.ingest(text, pending_questions=pending)

    intent, category = cls["intent"], cls["category"]
    norm_text = normalize_text(text)
    tokens = norm_text.split()
    if intent == "UNINTELLIGIBLE" and norm_text in GREETING_WORDS:
        intent = "GREETING"   # the classifier rejects anything under 3 characters, including "hi"

    # picking one of the offered concerns
    picked = resolve_focus(text, offered) if offered and fm.focus_service is None else None
    if choice and choice in fm.last_candidates and len(fm.last_candidates) > 1:
        picked = choice  # the person clicked one of the offered concerns
    if picked:
        fm.focus_service = picked

    # short reply to a question we just asked (the classifier calls "oo" or "18" unintelligible)
    is_followup = bool(pending or picked) and len(tokens) <= 8 and intent in ("UNINTELLIGIBLE", "GREETING", "INQUIRE_ASSISTANCE")
    if is_followup and (summary["set"] or picked):
        intent = "INQUIRE_ASSISTANCE"

    result = engine.evaluate(fm.snapshot(), intent=intent)

    # where-to-go questions: programs named in this message, and answers to an office question left open
    explicit = identify_programs(text)
    event = fm.location_event
    gave_place = bool(event and event["kind"] in ("set", "changed"))
    waiting = fm.office_pending_turn is not None and fm.office_pending_turn == fm.turn - 1
    if (waiting and len(tokens) <= 12 and intent in ("UNINTELLIGIBLE", "GREETING", "INQUIRE_ASSISTANCE")
            and (gave_place or explicit or summary["set"])):
        intent = "LOCATE_OFFICE"   # "Tagum" or "TUPAD" answering "which program / where are you?"
    elif (intent == "INQUIRE_ASSISTANCE" and explicit and not result["candidates"] and fm.region
          and not OUT_OF_SCOPE_EXTRA.search(norm_text)):
        intent = "LOCATE_OFFICE"   # a named program plus a known place: the useful answer is where to start

    # An unsupported service stays unsupported, whether it was asked about plainly or as "where can I get ...".
    if (not result["candidates"] and not explicit and intent in ("INQUIRE_ASSISTANCE", "LOCATE_OFFICE")
            and OUT_OF_SCOPE_EXTRA.search(norm_text)):
        intent = "OUT_OF_SCOPE"
    new_services = [c for c in result["candidates"] if c not in fm.seen_candidates]
    if fm.focus_service and (fm.focus_service not in result["candidates"] or new_services):
        fm.focus_service = None  # the topic changed; stop forcing the old choice
    fm.seen_candidates = list(dict.fromkeys(fm.seen_candidates + result["candidates"]))

    new_conflicts = [c for c in fm.conflicts if c["turn"] == fm.turn]
    decision = decide(intent, category, result, engine, region=fm.region, focus=fm.focus_service,
                      conflicts=new_conflicts, weak=[w for w in fm.weak_evidence if w["turn"] == fm.turn],
                      place=fm.place, location_event=event, explicit_programs=explicit)
    decision["turn"] = fm.turn
    decision["region"] = fm.region
    decision["place"] = fm.place
    # an office question that could not be answered yet stays open for exactly one more message
    asked_office = decision["response_kind"] == "locate_office" and (decision.get("needs_region") or decision.get("needs_program"))
    fm.office_pending_turn = fm.turn if asked_office else None

    # remember what we asked, so the next short reply is read against it
    # Noise or an off-topic question must not make us forget what we were waiting for.
    if decision["status"] not in ("UNINTELLIGIBLE", "UNSUPPORTED"):
        fm.pending_questions = [q["question_id"] for q in decision["questions"]]
    if decision["response_kind"] == "multi_choice":
        fm.last_candidates = list(decision["choices"])
        fm.focus_service = None
    elif decision["candidate_services"]:
        fm.last_candidates = [c["service_id"] for c in decision["candidate_services"]]
    return decision
