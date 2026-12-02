"""Static checks on data/rules.json, data/sources.json and data/services.json.
Run:  python evaluation/validate_rules.py [--report docs/POLICY_VALIDATION_REPORT_TABLE.md]
Exit code 1 when a hard check fails. Provisional rules are reported, not failed."""
import json, os, sys, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ld = lambda n: json.load(open(os.path.join(ROOT, "data", n), encoding="utf-8"))
rules_doc, src_doc, services = ld("rules.json"), ld("sources.json"), ld("services.json")
rules, facts = rules_doc["rules"], rules_doc["fact_definitions"]
src_ids = {s["source_id"] for s in src_doc["sources"]}
svc_ids = {s["service_id"] for s in services}
errors, warns = [], []
def err(m): errors.append(m)

seen = set()
for r in rules:
    rid = r["rule_id"]
    if rid in seen: err(f"duplicate rule id {rid}")
    seen.add(rid)
    for k in ("rule_id","service_id","rule_type","conditions","expected_conclusion","explanation","source_refs","verification_status"):
        if k not in r: err(f"{rid}: missing {k}")
    if r["rule_type"] not in rules_doc["rule_types"]: err(f"{rid}: bad rule_type")
    if r["service_id"] != "GENERAL" and r["service_id"] not in svc_ids: err(f"{rid}: unknown service")
    if r["verification_status"] not in ("VERIFIED_OFFICIAL","PROVISIONAL","UNVERIFIED"): err(f"{rid}: bad status")
    for s in r["source_refs"]:
        if s not in src_ids: err(f"{rid}: unknown source {s}")
    if r["verification_status"] == "VERIFIED_OFFICIAL" and not r["source_refs"]: err(f"{rid}: verified but no source")
    for grp in ("all","any","unknown"):
        for c in r["conditions"].get(grp, []):
            f = c["fact"] if isinstance(c, dict) else c
            if f not in facts: err(f"{rid}: undefined fact {f}")
    for f in r["conditions"].get("unknown", []):
        if f not in facts: err(f"{rid}: undefined fact {f}")
    eff = r["expected_conclusion"].get("effect")
    if r["rule_type"] == "RESTRICTION" and r["verification_status"] != "VERIFIED_OFFICIAL" and eff == "not_matched":
        err(f"{rid}: unverified restriction may not hard-reject")
    if not r["explanation"].get("en") or not r["explanation"].get("ceb"): err(f"{rid}: missing bilingual explanation")

# policy guards from the project brief
for r in rules:
    used = {c["fact"] for g in ("all","any") for c in r["conditions"].get(g, [])}
    if "is_indigent" in used and r["expected_conclusion"].get("blocking", False): err(f"{r['rule_id']}: is_indigent must not be blocking")
    if "is_currently_beneficiary_of_4Ps" in used: err(f"{r['rule_id']}: 4Ps must not be used in a rule")
    if r["service_id"] == "CHED_TDP" and "is_indigent_or_low_income" in used: err(f"{r['rule_id']}: TDP low income not universal")
    if r["service_id"] == "DOLE_TUPAD" and "is_displaced_or_underemployed" in used and r["rule_type"]=="MATCHING":
        pass
for sid in svc_ids:
    kinds = collections.Counter(r["rule_type"] for r in rules if r["service_id"] == sid)
    for need in ("MATCHING","ELIGIBILITY","DOCUMENT"):
        if kinds[need] == 0: err(f"{sid}: no {need} rule")
    if kinds["RESTRICTION"] + kinds["CLARIFICATION"] == 0: warns.append(f"{sid}: no restriction/clarification rule")
for f, d in facts.items():
    if d.get("extractor_key") and d["extractor_key"] not in ld("attributes.json")["attributes"]:
        err(f"fact {f}: extractor_key {d['extractor_key']} not in attributes.json")

qs = rules_doc["questions"]
for r in rules:
    c = r["expected_conclusion"]
    for qid in (c.get("on_unknown_ask"), c.get("question_id")):
        if qid and qid not in qs: err(f"{r['rule_id']}: unknown question {qid}")
for qid, q in qs.items():
    for f in q["asks"]:
        if f not in facts: err(f"question {qid}: undefined fact {f}")
print(f"rules={len(rules)} sources={len(src_ids)} services={len(svc_ids)}")
by = collections.Counter(r["verification_status"] for r in rules)
print("verification:", dict(by))
for w in warns: print("WARN", w)
for e in errors: print("ERROR", e)
print("RESULT:", "FAIL" if errors else "PASS (structure and policy guards)")

if "--report" in sys.argv:
    out = sys.argv[sys.argv.index("--report")+1]
    L = ["| Rule | Service | Type | Status | Open question |", "|---|---|---|---|---|"]
    for r in rules:
        if r["verification_status"] != "VERIFIED_OFFICIAL":
            L.append(f"| {r['rule_id']} | {r['service_id']} | {r['rule_type']} | {r['verification_status']} | {r['notes'] or 'Full official text not read'} |")
    open(os.path.join(ROOT, out), "w", encoding="utf-8").write("\n".join(L) + "\n")
sys.exit(1 if errors else 0)
