"""Full system evaluation. Deterministic. Writes evaluation/results/system_eval.json and system_eval.md.
Run:  python evaluation/evaluate_system.py [--tag NAME]        (tag is stored in the output; default 'run')
Sections: A rule engine on direct fact tables (no NLP) | B end-to-end on corrected labels and held-out cases |
C clarification behaviour | D unsupported handling | E response-language selection | F keyword baseline |
G multi-turn scenarios | H translation failure / missing credentials | I NLP intent on held-out cases."""
import json, os, re, sys, collections, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from nlp.intent_classifier import classify_intent_and_category
from inference.fact_manager import FactManager, FACT_DEFS
from inference.rule_engine import RuleEngine
from inference.decision_handler import process_turn
from response.response_generator import generate
from translation.translator import Translator
import response.response_templates as RT
from evaluation import baseline

ld = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding="utf-8"))
TAG = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else "run"
ENG = RuleEngine()
PM, NC, NM = "POTENTIAL_MATCH", "NEEDS_CLARIFICATION", "NOT_MATCHED_BASED_ON_STATED_RULES"
SVC = {"MED": "DSWD_AICS_MED", "BUR": "DSWD_AICS_BURIAL", "TRA": "DSWD_AICS_TRANSPO", "TUP": "DOLE_TUPAD",
       "SLP": "DSWD_SLP", "TDP": "CHED_TDP", "SPE": "DOLE_SPES", "RFF": "DA_RFFA"}
out = {"tag": TAG, "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
pct = lambda a, b: round(100.0 * a / b, 1) if b else None

# ------------------------------------------------------------------ A. rule engine on facts (no NLP involved)
T, F, U = "TRUE", "FALSE", "UNKNOWN"
def facts(**kw): return kw
RULE_TABLE = [  # (name, facts, service, expected service status, expect_caution)
 ("AICS medical, need stated", facts(has_medical_emergency=T), "MED", "POTENTIAL_MATCH", False),
 ("AICS medical, explicitly NOT indigent", facts(has_medical_emergency=T, is_indigent=F), "MED", "POTENTIAL_MATCH", False),
 ("AICS burial", facts(has_deceased_dependent=T), "BUR", "POTENTIAL_MATCH", False),
 ("AICS transport", facts(is_stranded_or_emergency_travel=T), "TRA", "POTENTIAL_MATCH", False),
 ("TUPAD adult displaced", facts(is_displaced_or_underemployed=T, is_at_least_18_years_old=T), "TUP", "POTENTIAL_MATCH", False),
 ("TUPAD under 18", facts(is_displaced_or_underemployed=T, is_at_least_18_years_old=F), "TUP", "NOT_MATCHED", False),
 ("TUPAD age unknown", facts(is_displaced_or_underemployed=T), "TUP", "NEEDS_CLARIFICATION", False),
 ("TUPAD asks for work, status unknown", facts(seeks_work_or_emergency_employment=T), "TUP", "NEEDS_CLARIFICATION", False),
 ("TUPAD government employee = caution only", facts(is_displaced_or_underemployed=T, is_at_least_18_years_old=T, is_government_employee=T), "TUP", "POTENTIAL_MATCH", True),
 ("TUPAD 4Ps beneficiary is not a bar", facts(is_displaced_or_underemployed=T, is_at_least_18_years_old=T, is_currently_beneficiary_of_4Ps=T), "TUP", "POTENTIAL_MATCH", False),
 ("SLP plan stated", facts(intends_to_start_micro_enterprise=T), "SLP", "POTENTIAL_MATCH", False),
 ("SLP, not 4Ps and not indigent", facts(intends_to_start_micro_enterprise=T, is_currently_beneficiary_of_4Ps=F, is_indigent=F), "SLP", "POTENTIAL_MATCH", False),
 ("SLP unliquidated earlier grant = caution", facts(intends_to_start_micro_enterprise=T, has_unliquidated_previous_SLP_grant=T), "SLP", "POTENTIAL_MATCH", True),
 ("TDP enrolled", facts(seeks_education_aid=T, is_enrolled_college_student=T), "TDP", "POTENTIAL_MATCH", False),
 ("TDP enrolled, NOT low income", facts(seeks_education_aid=T, is_enrolled_college_student=T, is_indigent=F), "TDP", "POTENTIAL_MATCH", False),
 ("TDP enrollment unknown", facts(seeks_education_aid=T), "TDP", "NEEDS_CLARIFICATION", False),
 ("TDP not enrolled", facts(seeks_education_aid=T, is_enrolled_college_student=F), "TDP", "NOT_MATCHED", False),
 ("TDP other scholarship = caution", facts(seeks_education_aid=T, is_enrolled_college_student=T, already_enjoying_full_scholarship_grant=T), "TDP", "POTENTIAL_MATCH", True),
 ("SPES eligible-looking youth", facts(seeks_student_job=T, is_student_or_out_of_school_youth=T, age_between_15_and_30=T), "SPE", "POTENTIAL_MATCH", False),
 ("SPES age 31+", facts(seeks_student_job=T, is_student_or_out_of_school_youth=T, age_between_15_and_30=F), "SPE", "NOT_MATCHED", False),
 ("SPES not a student", facts(seeks_student_job=T, is_student_or_out_of_school_youth=F, age_between_15_and_30=T), "SPE", "NOT_MATCHED", False),
 ("SPES income above threshold", facts(seeks_student_job=T, is_student_or_out_of_school_youth=T, age_between_15_and_30=T, household_income_within_spes_threshold=F), "SPE", "NOT_MATCHED", False),
 ("SPES income unknown stays a potential match", facts(seeks_student_job=T, is_student_or_out_of_school_youth=T, age_between_15_and_30=T), "SPE", "POTENTIAL_MATCH", False),
 ("RFFA all conditions", facts(is_registered_in_RSBSA=T, tills_two_hectares_or_less=T, farms_rice=T), "RFF", "POTENTIAL_MATCH", False),
 ("RFFA not in RSBSA", facts(is_registered_in_RSBSA=F, tills_two_hectares_or_less=T, farms_rice=T), "RFF", "NOT_MATCHED", False),
 ("RFFA more than 2 ha", facts(is_registered_in_RSBSA=T, tills_two_hectares_or_less=F, farms_rice=T), "RFF", "NOT_MATCHED", False),
 ("RFFA not rice", facts(is_registered_in_RSBSA=T, tills_two_hectares_or_less=T, farms_rice=F), "RFF", "NOT_MATCHED", False),
 ("RFFA crop unknown", facts(is_registered_in_RSBSA=T, tills_two_hectares_or_less=T), "RFF", "NEEDS_CLARIFICATION", False),
 ("RFFA farmer, nothing else known", facts(seeks_farmer_aid=T), "RFF", "NEEDS_CLARIFICATION", False),
]
rows = []
for name, fx, key, exp, caution in RULE_TABLE:
    r = ENG.evaluate(fx, intent="INQUIRE_ASSISTANCE"); s = r["services"].get(SVC[key])
    ok = bool(s) and s["status"] == exp and bool(s["cautions"]) == caution
    rows.append({"case": name, "ok": ok, "got": s["status"] if s else "not a candidate"})
# unknown must never reject: only the matching fact is TRUE, every other fact UNKNOWN
never_reject = []
for key, sid in SVC.items():
    match_facts = {c["fact"]: T for r in ENG.rules if r["service_id"] == sid and r["rule_type"] == "MATCHING" for c in r["conditions"]["any"][:1] + r["conditions"]["all"]}
    s = ENG.evaluate(match_facts)["services"].get(sid)
    never_reject.append({"case": f"{key}: only the topic is known", "ok": bool(s) and s["status"] != "NOT_MATCHED", "got": s["status"] if s else "not a candidate"})
rows += never_reject
two = ENG.evaluate(facts(has_medical_emergency=T, has_deceased_dependent=T))
rows.append({"case": "two needs -> two candidates", "ok": sorted(two["candidates"]) == ["DSWD_AICS_BURIAL", "DSWD_AICS_MED"], "got": two["candidates"]})
rows.append({"case": "no facts -> asks what the need is", "ok": ENG.evaluate({})["general_clarification"] is not None, "got": ""})
out["A_rule_engine"] = {"passed": sum(r["ok"] for r in rows), "total": len(rows), "failures": [r for r in rows if not r["ok"]]}

# ------------------------------------------------------------------ B. end-to-end on case sets
def run_one(q):
    fm = FactManager(); d = process_turn(q, fm); return d
def load_sets():
    c = ld("data", "test_cases_corrected.json")["cases"]
    corrected = [{"id": t["test_id"], "language": t["language"], "query": t["input_query"], "expected_intent": t["expected_intent"],
                  "expected_status": t["expected_decision"]["status"], "expected_candidates": t["expected_decision"]["candidate_services"],
                  "must_ask_which_first": t["expected_decision"]["must_ask_which_first"], "expected_caution": t["expected_decision"]["expected_caution"] if t["expected_decision"]["status"] == NC and len(t["expected_decision"]["candidate_services"]) == 1 else None}
                 for t in c]
    return {"corrected": corrected, "heldout": ld("data", "heldout_cases.json")["cases"]}
SETS = load_sets()

def score(cases):
    rows = []
    for c in cases:
        d = run_one(c["query"]); got_c = sorted(x["service_id"] for x in d["candidate_services"]); exp_c = sorted(c["expected_candidates"])
        ok_status = d["status"] == c["expected_status"]; ok_c = got_c == exp_c; ok_ask = d["ask_which_first"] == c["must_ask_which_first"]
        ok_caut = True if c.get("expected_caution") is None else bool(d["cautions"]) == c["expected_caution"]
        rows.append({"id": c["id"], "language": c["language"], "expected": c["expected_status"], "got": d["status"], "exp_c": exp_c, "got_c": got_c,
                     "status_ok": ok_status, "cands_ok": ok_c, "ask_ok": ok_ask, "caution_ok": ok_caut, "all_ok": ok_status and ok_c and ok_ask and ok_caut,
                     "n_questions": len(d["questions"]), "kind": d["response_kind"], "query": c["query"]})
    return rows
def summarize(rows):
    n = len(rows); tp = sum(len(set(r["exp_c"]) & set(r["got_c"])) for r in rows); fp = sum(len(set(r["got_c"]) - set(r["exp_c"])) for r in rows); fn = sum(len(set(r["exp_c"]) - set(r["got_c"])) for r in rows)
    p, rc = (tp / (tp + fp) if tp + fp else 0), (tp / (tp + fn) if tp + fn else 0)
    return {"n": n, "all_checks_pass": sum(r["all_ok"] for r in rows), "status_accuracy": pct(sum(r["status_ok"] for r in rows), n),
            "candidate_exact_match": pct(sum(r["cands_ok"] for r in rows), n), "candidate_precision": round(100 * p, 1), "candidate_recall": round(100 * rc, 1),
            "candidate_f1": round(100 * 2 * p * rc / (p + rc), 1) if p + rc else 0}
E2E = {name: score(cases) for name, cases in SETS.items()}
out["B_end_to_end"] = {name: {"summary": summarize(rows), "failures": [{k: r[k] for k in ("id", "query", "expected", "got", "exp_c", "got_c", "caution_ok", "ask_ok")} for r in rows if not r["all_ok"]]} for name, rows in E2E.items()}
byl = collections.defaultdict(lambda: [0, 0])
for r in E2E["heldout"]: byl[r["language"]][0] += r["all_ok"]; byl[r["language"]][1] += 1
out["B_end_to_end"]["heldout_by_input_language"] = {k: f"{a}/{b}" for k, (a, b) in byl.items()}

# ------------------------------------------------------------------ C. clarification behaviour / D. unsupported
allrows = E2E["corrected"] + E2E["heldout"]
exp_nc = [r for r in allrows if r["expected"] == NC]; exp_not_nm = [r for r in allrows if r["expected"] != NM]
out["C_clarification"] = {
    "cases_expecting_clarification": len(exp_nc), "returned_clarification": sum(r["got"] == NC for r in exp_nc),
    "false_rejections (expected not NM, got NM)": sum(r["got"] == NM for r in exp_not_nm),
    "replies_with_more_than_2_questions": sum(r["n_questions"] > 2 for r in allrows),
    "multi_concern_cases": sum(1 for r in allrows if len(r["exp_c"]) > 1), "multi_concern_asked_which_first": sum(1 for r in allrows if len(r["exp_c"]) > 1 and r["ask_ok"] and r["got_c"] == r["exp_c"])}
U_ = "UNSUPPORTED"; tp = sum(r["expected"] == U_ and r["got"] == U_ for r in allrows); fp = sum(r["expected"] != U_ and r["got"] == U_ for r in allrows); fn = sum(r["expected"] == U_ and r["got"] != U_ for r in allrows)
un = [r for r in allrows if r["expected"] == "UNINTELLIGIBLE"]
out["D_unsupported"] = {"expected_unsupported": tp + fn, "recall": pct(tp, tp + fn), "precision": pct(tp, tp + fp), "false_unsupported": fp,
                        "unsupported_missed": [r["id"] for r in allrows if r["expected"] == U_ and r["got"] != U_],
                        "unintelligible_recall": pct(sum(r["got"] == "UNINTELLIGIBLE" for r in un), len(un))}

# ------------------------------------------------------------------ E. response-language selection
BANNED = re.compile(r"\byou (?:are|will be|would be) (?:eligible|qualified|approved)\b|\byou qualify\b|\bguaranteed\b|\bcongratulations\b", re.I)
lang_rows, n_ok = [], 0
cell = collections.defaultdict(lambda: [0, 0])
for name in ("corrected", "heldout"):
    for c in SETS[name]:
        d = run_one(c["query"]); en, ceb = generate(d, "en"), generate(d, "ceb")
        names_same = [x["service_name"] for x in en["candidate_services"]] == [x["service_name"] for x in ceb["candidate_services"]]
        docs_same = [[y["name"] for y in x["documents"]] for x in en["required_documents"]] == [[y["name"] for y in x["documents"]] for x in ceb["required_documents"]]
        urls_same = [s["url"] for s in en["official_sources"]] == [s["url"] for s in ceb["official_sources"]]
        ok = (en["language"] == "en" and ceb["language"] == "ceb" and en["decision_status"] == ceb["decision_status"] and en["text"] != ceb["text"]
              and names_same and docs_same and urls_same and not BANNED.search(en["text"]) and en["text"].strip() and ceb["text"].strip())
        n_ok += bool(ok)
        for out_lang in ("en", "ceb"):
            cell[(c["language"], out_lang)][0] += bool(ok); cell[(c["language"], out_lang)][1] += 1
        if not ok: lang_rows.append(c["id"])
tot = sum(len(v) for v in SETS.values())
out["E_language"] = {"cases_checked_in_both_output_languages": tot, "passed": n_ok, "failed_ids": lang_rows,
                     "input_x_output_matrix": {f"input={a}, reply={b}": f"{x}/{y}" for (a, b), (x, y) in sorted(cell.items())}}

# ------------------------------------------------------------------ F. keyword baseline vs system (same cases, same checks that apply to it)
def base_score(cases):
    n = len(cases); ok_s = ok_c = exact = 0; fp = tp = fn = 0
    for c in cases:
        b = baseline.predict(c["query"]); exp_c = set(c["expected_candidates"]); got_c = set(b["candidates"])
        ok_s += b["status"] == c["expected_status"]; ok_c += got_c == exp_c
        tp += len(exp_c & got_c); fp += len(got_c - exp_c); fn += len(exp_c - got_c)
    p, r = tp / (tp + fp) if tp + fp else 0, tp / (tp + fn) if tp + fn else 0
    return {"status_accuracy": pct(ok_s, n), "candidate_exact_match": pct(ok_c, n), "candidate_precision": round(100 * p, 1), "candidate_recall": round(100 * r, 1)}
out["F_baseline_vs_system"] = {name: {"keyword_baseline": base_score(SETS[name]), "expert_system": {k: out["B_end_to_end"][name]["summary"][k] for k in ("status_accuracy", "candidate_exact_match", "candidate_precision", "candidate_recall")}} for name in SETS}

# ------------------------------------------------------------------ G. multi-turn scenarios
SCEN = [
 ("scholarship, then 'oo'", ["I want scholarship for college", "oo"], [NC, PM]),
 ("two concerns, then pick one by keyword", ["Kailangan nako ug kwarta kay nasakit akong anak unya nawad-an sab ko ug trabaho sa tindahan.", "ospital"], [PM, PM]),
 ("age correction updates the answer", ["I lost my job and I am 17 years old", "sorry, I am 25 years old"], [NM, PM]),
 ("contradiction in one message is not guessed", ["I am 17 years old and I am 30 years old and I lost my job"], [NC]),
 ("answering the age question", ["I lost my job", "30"], [NC, PM]),
 ("'no' to enrollment stops the match, not rejects blindly", ["I want scholarship for college", "no"], [NC, NM]),
 ("noise in the middle keeps the pending question", ["I want scholarship for college", "asdfghjkl 123456789 ???", "oo"], [NC, "UNINTELLIGIBLE", PM]),
 ("unsupported question in the middle keeps the pending question", ["I want scholarship for college", "How do I renew my passport", "oo"], [NC, "UNSUPPORTED", PM]),
 ("facts carry over: topic first, details later", ["I want to join TUPAD", "I lost my job and I am 30"], [NC, PM]),
]
srows = []
for name, msgs, exp in SCEN:
    fm = FactManager(); got = [process_turn(m, fm)["status"] for m in msgs]
    srows.append({"scenario": name, "ok": got == exp, "expected": exp, "got": got})
out["G_multi_turn"] = {"passed": sum(r["ok"] for r in srows), "total": len(srows), "failures": [r for r in srows if not r["ok"]]}

# ------------------------------------------------------------------ H. translation failure and missing credentials
def mt_scenario(translator):
    saved = RT.INSTRUCTIONS_CEB.pop("R-MED-DOC-01")   # force a segment with no reviewed Bisaya text
    try:
        d = run_one("Na-admit akong papa sa ospital"); r = generate(d, "ceb", translator=translator)
    finally: RT.INSTRUCTIONS_CEB["R-MED-DOC-01"] = saved
    return r
def down(url, body, timeout): raise ConnectionError(url)
h = []
for name, tr, expect_machine in [("no translator object", None, 0), ("disabled (default)", Translator(mode="off"), 0),
                                 ("enabled, no API key", Translator(mode="fallback", api_key=None), 0),
                                 ("enabled, service down", Translator(mode="fallback", api_key="k", transport=down), 0)]:
    r = mt_scenario(tr)
    h.append({"case": name, "ok": r["decision_status"] == PM and r["machine_translated_segments"] == expect_machine and r["application_instructions"][0]["text"].startswith("Bring the documents")
                                 and r["language_review"] == "DRAFT_NEEDS_NATIVE_REVIEW", "got": r["language_review"]})
out["H_translation_failure"] = {"passed": sum(x["ok"] for x in h), "total": len(h), "failures": [x for x in h if not x["ok"]],
                                "note": "The live Google call is not covered: no credentials were available. Mock transport only."}

# ------------------------------------------------------------------ I. NLP intent on held-out
irows = [(c["id"], classify_intent_and_category(c["query"])["intent"], c["expected_intent"]) for c in SETS["heldout"]]
out["I_nlp_intent_heldout"] = {"accuracy": pct(sum(g == e for _, g, e in irows), len(irows)), "n": len(irows), "misses": [{"id": i, "got": g, "expected": e} for i, g, e in irows if g != e]}

# ------------------------------------------------------------------ write
os.makedirs(os.path.join(ROOT, "evaluation", "results"), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, "evaluation", "results", "system_eval.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
b, f = out["B_end_to_end"], out["F_baseline_vs_system"]
md = [f"# System evaluation ({TAG})", f"Generated {out['generated']}. Deterministic; rerun with `python evaluation/evaluate_system.py`.", "",
      "| Section | Result |", "|---|---|",
      f"| A. Rule engine on fact tables (no NLP) | {out['A_rule_engine']['passed']}/{out['A_rule_engine']['total']} |",
      f"| B. End-to-end, corrected labels (written alongside the rules, NOT independent) | {b['corrected']['summary']['all_checks_pass']}/{b['corrected']['summary']['n']} all checks; status {b['corrected']['summary']['status_accuracy']}% |",
      f"| B. End-to-end, held-out cases | {b['heldout']['summary']['all_checks_pass']}/{b['heldout']['summary']['n']} all checks; status {b['heldout']['summary']['status_accuracy']}%; candidates exact {b['heldout']['summary']['candidate_exact_match']}%, F1 {b['heldout']['summary']['candidate_f1']}% |",
      f"| G. Multi-turn scenarios | {out['G_multi_turn']['passed']}/{out['G_multi_turn']['total']} |",
      f"| E. Reply-language checks (both languages per case) | {out['E_language']['passed']}/{out['E_language']['cases_checked_in_both_output_languages']} |",
      f"| H. Translation failure / no credentials | {out['H_translation_failure']['passed']}/{out['H_translation_failure']['total']} |",
      f"| I. Partner 1 intent classifier on held-out | {out['I_nlp_intent_heldout']['accuracy']}% of {out['I_nlp_intent_heldout']['n']} |", "",
      "## Keyword baseline vs expert system", "| Set | System | Status acc. | Candidate exact | Precision | Recall |", "|---|---|---|---|---|---|"]
for name in SETS:
    for who, k in (("keyword baseline", "keyword_baseline"), ("expert system", "expert_system")):
        v = f[name][k]; md.append(f"| {name} | {who} | {v['status_accuracy']}% | {v['candidate_exact_match']}% | {v['candidate_precision']}% | {v['candidate_recall']}% |")
md += ["", "## Clarification and unsupported handling", "```", json.dumps(out["C_clarification"], indent=1), json.dumps(out["D_unsupported"], indent=1), "```",
       "", "## Held-out failures", "| ID | Expected | Got | Expected services | Got services |", "|---|---|---|---|---|"]
md += [f"| {x['id']} | {x['expected']} | {x['got']} | {', '.join(x['exp_c']) or '-'} | {', '.join(x['got_c']) or '-'} |" for x in b["heldout"]["failures"]]
open(os.path.join(ROOT, "evaluation", "results", "system_eval.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
print(open(os.path.join(ROOT, "evaluation", "results", "system_eval.md"), encoding="utf-8").read())
