"""Rule-engine evaluation against data/test_cases_corrected.json.
Pipeline: Partner 1 classifier -> FactManager -> RuleEngine. Results go to evaluation/results/.
Compares: candidate services, service status for single-candidate cases, missing facts for NEEDS_CLARIFICATION,
caution flag. Out-of-scope and unintelligible cases must produce no candidates."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from nlp.intent_classifier import classify_intent_and_category
from inference.fact_manager import FactManager
from inference.rule_engine import RuleEngine

cases = json.load(open(os.path.join(ROOT, "data", "test_cases_corrected.json"), encoding="utf-8"))["cases"]
eng = RuleEngine()
rows, bad = [], []
for tc in cases:
    exp = tc["expected_decision"]
    cls = classify_intent_and_category(tc["input_query"])
    intent = cls["intent"]
    if intent in ("OUT_OF_SCOPE", "UNINTELLIGIBLE"):
        got = {"candidates": [], "services": {}, "general_clarification": None}
        snap = {}
    else:
        fm = FactManager(); fm.ingest(tc["input_query"]); snap = fm.snapshot()
        got = eng.evaluate(snap, intent=intent)
    exp_c, got_c = sorted(exp["candidate_services"]), sorted(got["candidates"])
    ok_c = exp_c == got_c
    ok_status = ok_missing = ok_caution = True
    if len(exp_c) == 1 and exp["status"] in ("POTENTIAL_MATCH", "NEEDS_CLARIFICATION"):
        s = got["services"].get(exp_c[0])
        ok_status = bool(s) and s["status"] == exp["status"]
        if exp["status"] == "NEEDS_CLARIFICATION":
            miss = {f for m in s["missing"] if m["blocking"] for f in m["facts"]} if s else set()
            ok_missing = miss == set(exp["expected_missing_facts"])
        ok_caution = (bool(s and s["cautions"]) == exp["expected_caution"]) if s else False
    elif len(exp_c) > 1:
        # several concerns: each listed service must be present; status per service not fixed by the label
        pass
    if exp["status"] == "NEEDS_CLARIFICATION" and not exp_c:
        ok_missing = bool(got["general_clarification"])
    ok = ok_c and ok_status and ok_missing and ok_caution
    if not ok: bad.append(tc["test_id"])
    rows.append({"id": tc["test_id"], "pass": ok, "expected_candidates": exp_c, "got_candidates": got_c,
                 "expected_status": exp["status"],
                 "got_status": {k: v["status"] for k, v in got["services"].items()} or ("GENERAL_Q" if got["general_clarification"] else "-"),
                 "checks": {"candidates": ok_c, "status": ok_status, "missing": ok_missing, "caution": ok_caution}})
n = len(rows); p = sum(r["pass"] for r in rows)
print(f"RULE ENGINE vs corrected labels: {p}/{n} cases pass")
for r in rows:
    print(f"{r['id']} {'PASS' if r['pass'] else 'FAIL'} exp={r['expected_candidates']} got={r['got_candidates']} status={r['got_status']}" if not r["pass"] else f"{r['id']} PASS")
os.makedirs(os.path.join(ROOT, "evaluation", "results"), exist_ok=True)
json.dump({"passed": p, "total": n, "failed_ids": bad, "rows": rows}, open(os.path.join(ROOT, "evaluation", "results", "rule_engine_eval.json"), "w"), indent=2)
