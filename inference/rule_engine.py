"""
SerbisyoDali - Custom rule engine

Reads data/rules.json and a snapshot of facts (TRUE / FALSE / UNKNOWN) and returns,
for every service the facts point to:

  * a service status: POTENTIAL_MATCH, NEEDS_CLARIFICATION or NOT_MATCHED
  * why (satisfied rules), what is missing, hard failures, cautions, notes
  * documents and application instructions
  * a trace of every rule that was evaluated

It never says anyone is eligible. UNKNOWN is never treated as FALSE: missing
information produces a question, not a rejection.

Policy of the engine (see docs/POLICY_VALIDATION_REPORT.md):
  * Candidates come only from MATCHING rules over facts (including topic facts).
  * A required condition that is FALSE ends the match; if its rule is not
    VERIFIED_OFFICIAL the result is flagged `provisional`.
  * A RESTRICTION blocks only when it is VERIFIED_OFFICIAL and says not_matched;
    otherwise it adds a caution and the match stands.
"""

import json
import os

TRUE, FALSE, UNKNOWN = "TRUE", "FALSE", "UNKNOWN"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

POTENTIAL_MATCH = "POTENTIAL_MATCH"
NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
NOT_MATCHED = "NOT_MATCHED"


def _norm(v):
    if v is True:
        return TRUE
    if v is False:
        return FALSE
    if v in (TRUE, FALSE):
        return v
    return UNKNOWN


def _and(vals):
    if any(v == FALSE for v in vals):
        return FALSE
    if all(v == TRUE for v in vals):
        return TRUE
    return UNKNOWN


def _or(vals):
    if any(v == TRUE for v in vals):
        return TRUE
    if vals and all(v == FALSE for v in vals):
        return FALSE
    return UNKNOWN


class RuleEngine:
    def __init__(self, rules_path=None, services_path=None, sources_path=None):
        def load(p):
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
        self.doc = load(rules_path or os.path.join(ROOT, "data", "rules.json"))
        self.rules = self.doc["rules"]
        services = load(services_path or os.path.join(ROOT, "data", "services.json"))
        self.services = {s["service_id"]: s for s in services}
        self.sources = {s["source_id"]: s for s in
                        load(sources_path or os.path.join(ROOT, "data", "sources.json"))["sources"]}
        order = []
        for r in self.rules:
            if r["service_id"] != "GENERAL" and r["service_id"] not in order:
                order.append(r["service_id"])
        self.service_order = order

    # ------------------------------------------------------------ conditions
    def _cond(self, c, facts):
        v = facts.get(c["fact"], UNKNOWN)
        if v == UNKNOWN:
            return UNKNOWN
        return TRUE if (v == TRUE) == c["is"] else FALSE

    def _conditions(self, rule, facts):
        cond = rule["conditions"]
        parts = []
        if cond.get("all"):
            parts.append(_and([self._cond(c, facts) for c in cond["all"]]))
        if cond.get("any"):
            parts.append(_or([self._cond(c, facts) for c in cond["any"]]))
        if cond.get("unknown"):
            parts.append(TRUE if all(facts.get(f, UNKNOWN) == UNKNOWN for f in cond["unknown"]) else FALSE)
        return _and(parts) if parts else TRUE

    # ------------------------------------------------------------ evaluation
    def evaluate(self, facts, intent=None):
        facts = {k: _norm(v) for k, v in facts.items()}
        trace = []

        candidates = {}
        for r in self.rules:
            if r["rule_type"] == "MATCHING":
                res = self._conditions(r, facts)
                trace.append({"rule_id": r["rule_id"], "type": "MATCHING", "result": res})
                if res == TRUE:
                    candidates.setdefault(r["service_id"], []).append(r["rule_id"])

        services = {}
        for sid in self.service_order:
            if sid in candidates:
                services[sid] = self._evaluate_service(sid, facts, candidates[sid], trace)

        general = None
        if not services and intent in (None, "INQUIRE_ASSISTANCE"):
            g = next((r for r in self.rules if r["service_id"] == "GENERAL" and r["rule_type"] == "CLARIFICATION"), None)
            if g:
                general = {"rule_id": g["rule_id"], "question_id": g["expected_conclusion"]["question_id"],
                           "explanation": g["explanation"]}
        return {"candidates": list(services), "services": services, "general_clarification": general,
                "facts_used": facts, "trace": trace}

    def _evaluate_service(self, sid, facts, matched_ids, trace):
        svc = self.services.get(sid, {})
        res = {"service_id": sid, "service_name": svc.get("service_name", sid), "matched_rules": matched_ids,
               "why": [], "missing": [], "failed": [], "cautions": [], "notes": [], "documents": [],
               "instructions": None, "source_refs": [], "provisional": False, "status": POTENTIAL_MATCH}
        used_status = []
        order_index = 0

        def add_missing(fact_list, qid, blocking, priority, rule):
            for m in res["missing"]:
                if m["question_id"] == qid:
                    m["blocking"] = m["blocking"] or blocking
                    m["priority"] = min(m["priority"], priority)
                    for f in fact_list:
                        if f not in m["facts"]:
                            m["facts"].append(f)
                    if rule["rule_id"] not in m["rule_ids"]:
                        m["rule_ids"].append(rule["rule_id"])
                    return
            res["missing"].append({"question_id": qid, "facts": list(fact_list), "blocking": blocking,
                                   "priority": priority, "rule_ids": [rule["rule_id"]]})

        for r in self.rules:
            if r["service_id"] != sid:
                continue
            t, concl = r["rule_type"], r["expected_conclusion"]
            eff = concl.get("effect")
            used_status.append(r["verification_status"])
            for s in r["source_refs"]:
                if s not in res["source_refs"]:
                    res["source_refs"].append(s)

            if t == "MATCHING":
                if r["rule_id"] in matched_ids:
                    res["why"].append({"rule_id": r["rule_id"], "text": r["explanation"]})
            elif t == "ELIGIBILITY" and eff == "required_condition":
                order_index += 1
                result = self._conditions(r, facts)
                trace.append({"rule_id": r["rule_id"], "type": t, "result": result, "service": sid})
                facts_in = [c["fact"] for c in r["conditions"]["all"]]
                if result == TRUE:
                    res["why"].append({"rule_id": r["rule_id"], "text": r["explanation"]})
                elif result == FALSE:
                    if concl.get("on_false") == "NOT_MATCHED":
                        res["failed"].append({"rule_id": r["rule_id"], "facts": facts_in, "text": r["explanation"],
                                              "verification_status": r["verification_status"]})
                        if r["verification_status"] != "VERIFIED_OFFICIAL":
                            res["provisional"] = True
                else:
                    add_missing(facts_in, concl["on_unknown_ask"], bool(concl.get("blocking")), 10 + order_index, r)
            elif t == "ELIGIBILITY" and eff == "agency_assessment_note":
                res["notes"].append({"rule_id": r["rule_id"], "text": r["explanation"],
                                     "verification_status": r["verification_status"]})
            elif t == "RESTRICTION":
                result = self._conditions(r, facts)
                trace.append({"rule_id": r["rule_id"], "type": t, "result": result, "service": sid})
                if result == TRUE:
                    if eff == "not_matched" and r["verification_status"] == "VERIFIED_OFFICIAL":
                        res["failed"].append({"rule_id": r["rule_id"], "facts": [c["fact"] for c in r["conditions"]["all"]],
                                              "text": r["explanation"], "verification_status": r["verification_status"]})
                    else:
                        res["cautions"].append({"rule_id": r["rule_id"], "reason": concl.get("reason"),
                                                "text": r["explanation"], "verification_status": r["verification_status"]})
            elif t == "CLARIFICATION":
                result = self._conditions(r, facts)
                trace.append({"rule_id": r["rule_id"], "type": t, "result": result, "service": sid})
                if result == TRUE:
                    add_missing(r["conditions"].get("unknown", []), concl["question_id"],
                                bool(concl.get("blocking")), concl.get("priority", 5), r)
            elif t == "DOCUMENT":
                res["documents"] = concl["documents"]
                res["instructions"] = concl.get("instructions")
                res["document_rule"] = {"rule_id": r["rule_id"], "text": r["explanation"]}

        res["missing"].sort(key=lambda m: m["priority"])
        if res["failed"]:
            res["status"] = NOT_MATCHED
        elif any(m["blocking"] for m in res["missing"]):
            res["status"] = NEEDS_CLARIFICATION
        else:
            res["status"] = POTENTIAL_MATCH
        res["verification"] = ("UNVERIFIED" if "UNVERIFIED" in used_status else
                               "PROVISIONAL" if "PROVISIONAL" in used_status else "VERIFIED_OFFICIAL")
        return res

    # ------------------------------------------------------------ questions
    def select_questions(self, result, limit=2, focus=None):
        """Pick at most `limit` blocking questions, most important first.
        `focus` restricts the choice to one service after the user picked a concern."""
        if result.get("general_clarification") and not result["candidates"]:
            return [{"question_id": result["general_clarification"]["question_id"], "services": [], "facts": []}]
        pool = {}
        for sid, s in result["services"].items():
            if s["status"] == NOT_MATCHED or (focus and sid != focus):
                continue
            for m in s["missing"]:
                if not m["blocking"]:
                    continue
                cur = pool.get(m["question_id"])
                if cur is None:
                    pool[m["question_id"]] = {"question_id": m["question_id"], "facts": list(m["facts"]),
                                              "services": [sid], "priority": m["priority"]}
                else:
                    cur["priority"] = min(cur["priority"], m["priority"])
                    cur["services"].append(sid)
        ranked = sorted(pool.values(), key=lambda q: (q["priority"], self.service_order.index(q["services"][0])))
        return ranked[:limit]

    def user_visible_sources(self, source_ids):
        """Only official government sources may be shown to users as links."""
        return [self.sources[s] for s in source_ids if s in self.sources and self.sources[s].get("show_to_user")]
