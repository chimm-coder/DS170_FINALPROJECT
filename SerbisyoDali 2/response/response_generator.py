"""
SerbisyoDali - response generator

generate(decision, lang) -> dict with the reply text and the structured pieces the interface
renders (candidate cards, questions, documents, instructions, sources, disclaimer).

All wording comes from response_templates.py (reviewed-template route) and from the
bilingual rule explanations in data/rules.json. Nothing here calls an external service.
The final reply text is the only thing a machine-translation step may later touch, and
program names, document names, acronyms and URLs are never altered.
"""

import json
import os

from response.response_templates import (
    BLURB, CEB_REVIEW_STATUS, DOC_LEVEL, EN_REVIEW_STATUS, FACT_LABEL, INSTRUCTIONS_CEB,
    LANGS, LOCAL_POINT, PROGRAM_NAME_OVERRIDE, QUESTIONS, REGION_LABEL, SHORT_LABEL, T, question_text, t,
)


_RULES_QUESTIONS = None


def _answer_type(qid):
    global _RULES_QUESTIONS
    if _RULES_QUESTIONS is None:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "data", "rules.json"), encoding="utf-8") as f:
            _RULES_QUESTIONS = json.load(f)["questions"]
    return _RULES_QUESTIONS.get(qid, {}).get("answer_type", "free_text")


class _Ctx:
    """Per-reply context: optional machine translation for text with no reviewed Cebuano version."""

    def __init__(self, translator, lang):
        self.translator, self.lang, self.machine_segments = translator, lang, 0

    def fill(self, en, reviewed):
        """Reviewed text if it exists. Otherwise, only for Cebuano, a checked machine translation."""
        if reviewed or self.lang != "ceb" or not en or self.translator is None:
            return reviewed or en
        text, used = self.translator.supplement(en, None)
        self.machine_segments += int(used)
        return text


def _lang(lang):
    return lang if lang in LANGS else "en"


def _pick(d, lang, ctx=None):
    """A {en, ceb} dict -> string in lang (machine-translated only if no reviewed text exists)."""
    if ctx is not None and lang == "ceb":
        return ctx.fill(d.get("en") or "", d.get("ceb"))
    return d.get(lang) or d.get("en") or ""


def _name(sid, fallback=""):
    return PROGRAM_NAME_OVERRIDE.get(sid, fallback or sid)


def _agency(detail_or_none):
    return (detail_or_none or {}).get("agency") or "the agency"


def _documents(details, lang):
    out = []
    for d in details:
        out.append({"service_id": d["service_id"], "service_name": d["service_name"],
                    "documents": [{"name": x["name"], "level": x["level"], "level_label": _pick(DOC_LEVEL[x["level"]], lang)}
                                  for x in d["documents"]]})
    return out


def _instructions(details, lang, ctx=None):
    out = []
    for d in details:
        if not d.get("instructions"):
            continue
        rid = (d.get("document_rule") or {}).get("rule_id")
        text = ctx.fill(d["instructions"], INSTRUCTIONS_CEB.get(rid)) if (lang == "ceb" and ctx) else \
            (INSTRUCTIONS_CEB.get(rid, d["instructions"]) if lang == "ceb" else d["instructions"])
        out.append({"service_id": d["service_id"], "service_name": d["service_name"], "text": text})
    return out


def _questions(qs, lang, ctx=None):
    out = []
    for q in qs:
        qid = q["question_id"]
        reviewed = QUESTIONS.get(qid, {}).get(lang)
        text = ctx.fill(QUESTIONS.get(qid, {}).get("en", qid), reviewed) if (ctx and lang == "ceb") else question_text(qid, lang)
        out.append({"question_id": qid, "text": text, "answer_type": _answer_type(qid)})
    return out


def _conflict_lines(conflicts, lang):
    lines = []
    for c in conflicts:
        label = _pick(FACT_LABEL.get(c["fact"], {"en": c["fact"].replace("_", " ")}), lang)
        unclear = "UNKNOWN" in c["resolution"] and c["new_value"] == "UNKNOWN"
        lines.append(t("conflict_unclear" if unclear else "conflict_updated", lang, label=label))
    return lines


def _caution_lines(cautions, lang, ctx=None):
    return [_pick(c["text"], lang, ctx) for c in cautions]


def _region_label(region):
    return REGION_LABEL.get(region, region or "")


def _where(guidance):
    """'Tagum City, Region XI (Davao Region)' - the place as the person said it, plus the mapped region."""
    region = _region_label(guidance.get("region"))
    place = guidance.get("place")
    return f"{place}, {region}" if place and region else (place or region)


def _office_block(guidance, lang, ctx=None):
    """The 'where to start' text: local first point of inquiry, then the regional office if the region is known."""
    entries = guidance.get("entries") or []
    if not entries:
        return ""
    na = t("not_available", lang)
    one = len(entries) == 1
    lines = []
    if guidance.get("region"):
        where = _where(guidance)
        lines.append(t("office_head_one", lang, programs=_programs_label(entries[0]), where=where) if one
                     else t("office_head_many", lang, where=where))
    else:
        lines.append(t("office_head_one", lang, programs=_programs_label(entries[0]), where="").replace(" ()", "") if one else "")
    for e in entries:
        prefix = "" if one else t("office_prefix", lang, programs=_programs_label(e))
        local = _pick(LOCAL_POINT[e["group"]], lang, ctx)
        lines.append("- " + prefix + t("office_local", lang, local=local))
        for o in e.get("regional_offices", []):
            lines.append("- " + prefix + t("office_regional", lang, office=o.get("office") or na,
                                           landline=o.get("landline") or na, mobile=o.get("mobile_or_sms") or na,
                                           email=o.get("email") or na))
        if guidance.get("region") and not e.get("regional_offices"):
            lines.append("- " + prefix + t("locate_none", lang))
    return "\n".join(l for l in lines if l)


def _confirm_line(guidance, lang):
    """Closing note: what the directory does not have, and that regional details are unverified."""
    school = all(e["group"] == "HEI" for e in guidance["entries"])
    has_regional = any(e["regional_offices"] for e in guidance["entries"])
    key = ("office_confirm_school" if school else "office_confirm") if has_regional else \
          ("office_confirm_school_local_only" if school else "office_confirm_local_only")
    return t(key, lang)


def _programs_label(entry):
    ids = entry["service_ids"]
    names = [SHORT_LABEL.get(x, n) for x, n in zip(ids, entry["program_names"])]
    if all(x in ids for x in ("DSWD_AICS_MED", "DSWD_AICS_BURIAL", "DSWD_AICS_TRANSPO")):   # say AICS once
        names = ["DSWD AICS"] + [SHORT_LABEL.get(x, n) for x, n in zip(ids, entry["program_names"]) if "AICS" not in x]
    return " / ".join(names)


def _location_notice(decision, lang, for_office_or_ack=False):
    """One line about what happened to the person's place this turn, or ''."""
    ev = decision.get("location_event")
    if not ev:
        return ""
    k = ev["kind"]
    if k == "changed":
        return t("loc_changed", lang, previous=ev.get("previous_place") or "", place=ev["place"],
                 previous_region=_region_label(ev.get("previous_region")), region=_region_label(ev["region"]))
    if k == "conflict":
        return t("loc_conflict", lang, places=", ".join(ev["places"]))
    if k == "ambiguous":
        return t("loc_ambiguous", lang, name=ev["name"], options=" / ".join(ev["options"]))
    if k == "unrecognized":
        return t("loc_unrecognized", lang, name=ev["name"])
    return ""


def generate(decision, lang="en", translator=None):
    lang = _lang(lang)
    ctx = _Ctx(translator, lang)
    kind = decision["response_kind"]
    details = decision.get("service_details", [])
    primary = details[0] if details else None
    cand_names = {c["service_id"]: c["service_name"] for c in decision.get("candidate_services", [])}
    sid0 = decision.get("primary_service") or ""
    program = _name(sid0, (primary or {}).get("service_name") or cand_names.get(sid0) or "")
    agency = _agency(primary)
    parts = []
    parts += _conflict_lines(decision.get("conflicts", []), lang)

    cards = [{"service_id": c["service_id"], "service_name": c["service_name"], "status": c["status"],
              "blurb": _pick(BLURB.get(c["service_id"], {"en": ""}), lang, ctx), "provisional": c["provisional"]}
             for c in decision.get("candidate_services", [])]

    if kind == "greeting":
        parts.append(t("greeting", lang))
    elif kind == "unsupported":
        parts.append(t("unsupported", lang))
    elif kind == "unintelligible":
        parts.append(t("unintelligible", lang))

    elif kind == "needs_clarification":
        if not decision.get("candidate_services"):
            parts.append(t("need_more", lang))
        else:
            parts.append(t("nc_intro", lang, program=program))
        if decision.get("cautions"):
            parts.insert(len(parts) - (1 if decision.get("candidate_services") else 1),
                         t("caution_label", lang) + " " + " ".join(_caution_lines(decision["cautions"], lang, ctx)))
        parts += [q["text"] for q in _questions(decision["questions"], lang, ctx)]

    elif kind == "potential_match":
        parts.append(t("pm_lead", lang, program=program))
        why = [_pick(w["text"], lang, ctx) for w in decision.get("explanation", []) if "-MATCH-" in w["rule_id"]][:1]
        parts += why
        parts += [_pick(n["text"], lang, ctx) for n in (primary or {}).get("notes", [])][:1]
        if decision.get("cautions"):
            parts.append(t("caution_label", lang) + " " + " ".join(_caution_lines(decision["cautions"], lang, ctx)))
        parts.append(t("pm_close", lang, agency=agency))

    elif kind == "multi_choice":
        lines = [t("multi_intro", lang)]
        for c in cards:
            state = t("multi_item_ready" if c["status"] == "POTENTIAL_MATCH" else "multi_item_more", lang)
            lines.append(f"- {c['service_name']}: {c['blurb']} ({state})")
        parts.append("\n".join(lines))
        if decision.get("not_matched_services"):
            parts.append(t("multi_not_matched", lang, programs=", ".join(c["service_name"] for c in decision["not_matched_services"])))
        parts.append(t("multi_ask", lang))

    elif kind == "not_matched":
        parts.append(t("nm_lead", lang, program=program))
        parts += [_pick(f["text"], lang, ctx) for f in decision.get("explanation", [])][:2]
        if decision.get("provisional"):
            parts.append(t("nm_provisional", lang, agency=agency))
        parts.append(t("nm_close", lang))

    elif kind == "requirements":
        parts.append(t("requirements_lead", lang, program=program))
        parts += _caution_lines(decision.get("cautions", []), lang, ctx)

    elif kind == "locate_office":
        guidance = decision.get("office_guidance")
        notice = _location_notice(decision, lang)
        if notice:
            parts.append(notice)
        if (not guidance) and decision.get("place") and decision.get("region") and not notice:
            parts.append(t("loc_have", lang, place=decision["place"], region=_region_label(decision["region"])))
        if guidance:
            parts.append(_office_block(guidance, lang, ctx))
        qs = _questions(decision.get("questions", []), lang, ctx)
        parts += [q["text"] for q in qs]
        if guidance:
            parts.append(_confirm_line(guidance, lang))

    elif kind == "location_ack":
        notice = _location_notice(decision, lang)
        ev = decision.get("location_event") or {}
        if ev.get("kind") in ("set", "changed"):
            parts.append(notice or t("loc_ack", lang, place=ev["place"], region=_region_label(ev["region"])))
        else:
            parts.append(notice)
        parts += [q["text"] for q in _questions(decision.get("questions", []), lang, ctx)]

    # ordinary answers: add "where to start" once the region is known, or say why it could not be added
    if kind in ("potential_match", "needs_clarification", "requirements") and decision.get("candidate_services"):
        notice = _location_notice(decision, lang)
        ev = decision.get("location_event") or {}
        if notice and ev.get("kind") == "changed":
            parts.insert(0, notice)
        guidance = decision.get("office_guidance")
        if guidance:
            parts.append(_office_block(guidance, lang, ctx))
            parts.append(_confirm_line(guidance, lang))
        elif notice and ev.get("kind") in ("conflict", "ambiguous", "unrecognized"):
            parts.append(notice + " " + t("loc_tell_me", lang))

    text = "\n\n".join(p for p in parts if p)

    sources = decision.get("sources") or [s for d in details for s in d.get("sources", [])]
    seen, uniq = set(), []
    for s in sources:
        if s["source_id"] not in seen:
            seen.add(s["source_id"])
            uniq.append({"source_id": s["source_id"], "title": s["title"], "issuer": s["issuer"], "url": s["url"]})

    show_details = kind in ("potential_match", "requirements", "locate_office", "not_matched")
    out = {
        "text": text,
        "language": lang,
        "decision_status": decision["status"],
        "response_kind": kind,
        "detected_intent": decision["intent"],
        "candidate_services": cards,
        "choices": [c for c in cards if c["service_id"] in decision.get("choices", [])],
        "questions": _questions(decision.get("questions", []), lang, ctx),
        "missing_information": decision.get("missing_facts", []),
        "explanation": [{"rule_id": e["rule_id"], "text": _pick(e["text"], lang, ctx)} for e in decision.get("explanation", [])],
        "cautions": [{"rule_id": c["rule_id"], "text": _pick(c["text"], lang, ctx)} for c in decision.get("cautions", [])],
        "required_documents": _documents(details, lang) if show_details and kind != "not_matched" else [],
        "application_instructions": _instructions(details, lang, ctx) if show_details and kind != "not_matched" else [],
        "offices": decision.get("offices", []),
        "official_sources": uniq if show_details or kind == "requirements" else [],
        "disclaimer": t("disclaimer", lang),
        "preferred_language": lang,
    }
    # Set after every field above is built: machine-translated parts are counted while they are produced.
    out["machine_translated_segments"] = ctx.machine_segments
    out["language_review"] = (("DRAFT_PLUS_MACHINE_TRANSLATED_PARTS" if ctx.machine_segments else CEB_REVIEW_STATUS)
                              if lang == "ceb" else EN_REVIEW_STATUS)
    return out
