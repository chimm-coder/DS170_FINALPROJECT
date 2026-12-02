"""End-to-end decision evaluation (classifier -> facts -> rules -> decision -> response text).
Uses data/test_cases_corrected.json. Writes evaluation/results/decision_eval.json."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from inference.fact_manager import FactManager
from inference.decision_handler import process_turn
from response.response_generator import generate

cases = json.load(open(os.path.join(ROOT, "data", "test_cases_corrected.json"), encoding="utf-8"))["cases"]
rows, bad = [], []
for tc in cases:
    exp = tc["expected_decision"]
    fm = FactManager()
    d = process_turn(tc["input_query"], fm)
    got_c = sorted(c["service_id"] for c in d["candidate_services"])
    exp_c = sorted(exp["candidate_services"])
    checks = {"status": d["status"] == exp["status"], "candidates": got_c == exp_c,
              "ask_first": d["ask_which_first"] == exp["must_ask_which_first"]}
    if exp["status"] == "NEEDS_CLARIFICATION" and len(exp_c) == 1:
        checks["missing"] = set(d["missing_facts"]) == set(exp["expected_missing_facts"])
        checks["caution"] = bool(d["cautions"]) == exp["expected_caution"]
    if exp["status"] == "NEEDS_CLARIFICATION" and not exp_c:
        checks["general_question"] = [q["question_id"] for q in d["questions"]] == ["Q_NEED_TYPE"]
    for lang in ("en", "ceb"):
        r = generate(d, lang)
        checks[f"text_{lang}"] = bool(r["text"]) and r["language"] == lang
    ok = all(checks.values())
    if not ok: bad.append(tc["test_id"])
    rows.append({"id": tc["test_id"], "pass": ok, "expected": exp["status"], "got": d["status"],
                 "kind": d["response_kind"], "candidates": got_c, "failed_checks": [k for k, v in checks.items() if not v]})
p = sum(r["pass"] for r in rows)
print(f"END-TO-END DECISIONS vs corrected labels: {p}/{len(rows)}")
for r in rows:
    if not r["pass"]: print("FAIL", r)
os.makedirs(os.path.join(ROOT, "evaluation", "results"), exist_ok=True)
json.dump({"passed": p, "total": len(rows), "failed_ids": bad, "rows": rows}, open(os.path.join(ROOT, "evaluation", "results", "decision_eval.json"), "w"), indent=2)
