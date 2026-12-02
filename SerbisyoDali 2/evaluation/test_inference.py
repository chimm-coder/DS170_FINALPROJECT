"""Unit tests for the fact manager and rule engine. Run: python -m unittest evaluation.test_inference -v"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from inference.fact_manager import FactManager, parse_age, parse_hectares
from inference.rule_engine import RuleEngine
from nlp.preprocessing import normalize_text as N

ENGINE = RuleEngine()
def facts_of(*msgs):
    fm = FactManager()
    for m in msgs: fm.ingest(m)
    return fm

class FactTests(unittest.TestCase):
    def test_negation_english(self):
        self.assertEqual(facts_of("I am not indigent but my father is in the hospital").snapshot()["is_indigent"], "FALSE")
    def test_negation_cebuano(self):
        s = facts_of("Dili mi kabus, na-admit akong papa sa ospital").snapshot()
        self.assertEqual(s["is_indigent"], "FALSE"); self.assertEqual(s["has_medical_emergency"], "TRUE")
    def test_walay_inside_keyword_is_not_negation(self):
        self.assertEqual(facts_of("walay ikabayad mi sa ospital").snapshot()["is_indigent"], "TRUE")
    def test_age_hyphen(self):
        s = facts_of("I am a 20-year-old student").snapshot()
        self.assertEqual((s["is_at_least_18_years_old"], s["age_between_15_and_30"]), ("TRUE", "TRUE"))
    def test_underage_is_false_not_unknown(self):
        s = facts_of("I am an unemployed 17 year old").snapshot()
        self.assertEqual(s["is_at_least_18_years_old"], "FALSE"); self.assertEqual(s["age_between_15_and_30"], "TRUE")
    def test_relative_age_ignored(self):
        self.assertEqual(facts_of("my 5 year old son is sick").snapshot()["is_at_least_18_years_old"], "UNKNOWN")
        self.assertEqual(facts_of("I have a 17 year old son").snapshot()["is_at_least_18_years_old"], "UNKNOWN")
    def test_unemployed_alone_is_weak(self):
        fm = facts_of("I am unemployed")
        self.assertEqual(fm.snapshot()["is_displaced_or_underemployed"], "UNKNOWN"); self.assertTrue(fm.weak_evidence)
    def test_possessive_earlier_in_sentence_is_not_a_relative(self):
        self.assertEqual(facts_of("I lost my job and I am 30").snapshot()["is_at_least_18_years_old"], "TRUE")
        self.assertEqual(facts_of("my 5 year old is sick").snapshot()["is_at_least_18_years_old"], "UNKNOWN")
        self.assertEqual(facts_of("akong anak 5 anyos nasakit").snapshot()["is_at_least_18_years_old"], "UNKNOWN")
    def test_hectares(self):
        self.assertEqual(parse_hectares(N("usa ra ka ektarya"))[0], "TRUE")
        self.assertEqual(parse_hectares(N("5 ka ektarya akong yuta"))[0], "FALSE")
        self.assertEqual(parse_hectares(N("dili molapas sa 2 ka ektarya"))[0], "TRUE")
        self.assertEqual(parse_hectares(N("more than 3 hectares"))[0], "FALSE")
        self.assertEqual(parse_hectares(N("gamay nga ektarya"))[0], "UNKNOWN")
        self.assertEqual(parse_hectares(N("tunga sa ektarya"))[0], "TRUE")
    def test_other_crop_not_rice(self):
        self.assertEqual(facts_of("I am a corn farmer").snapshot()["farms_rice"], "FALSE")
    def test_rsbsa_negative(self):
        self.assertEqual(facts_of("Dili ko nakalista sa RSBSA").snapshot()["is_registered_in_RSBSA"], "FALSE")
    def test_contradiction_across_turns_latest_wins_and_logged(self):
        fm = facts_of("I am indigent", "sorry, I am not indigent")
        self.assertEqual(fm.snapshot()["is_indigent"], "FALSE"); self.assertEqual(fm.conflicts[-1]["previous_value"], "TRUE")
    def test_contradiction_within_message_is_unknown(self):
        fm = facts_of("I am indigent but also not indigent")
        self.assertEqual(fm.snapshot()["is_indigent"], "UNKNOWN"); self.assertTrue(fm.conflicts)
    def test_short_answers(self):
        fm = FactManager(); fm.ingest("Gusto ko ug scholarship")
        fm.ingest("oo", pending_questions=["Q_ENROLLED"]); self.assertEqual(fm.snapshot()["is_enrolled_college_student"], "TRUE")
        fm2 = FactManager(); fm2.ingest("I need work", pending_questions=[]); fm2.ingest("18", pending_questions=["Q_AGE"])
        self.assertEqual(fm2.snapshot()["is_at_least_18_years_old"], "TRUE")
    def test_bare_yes_with_two_pending_is_ambiguous(self):
        fm = FactManager(); fm.ingest("yes", pending_questions=["Q_RSBSA", "Q_RICE_CROP"])
        self.assertEqual(fm.snapshot()["is_registered_in_RSBSA"], "UNKNOWN")
    def test_evidence_kept(self):
        self.assertIn("ospital", facts_of("na-admit akong papa sa ospital").evidence("has_medical_emergency")[0]["text"])

class VocabularyAndNegationFixes(unittest.TestCase):
    def test_no_capital_is_a_need_not_a_denial(self):
        self.assertEqual(facts_of("Wala koy puhunan para sa akong gamay nga karenderya").snapshot()["intends_to_start_micro_enterprise"], "TRUE")
    def test_contracted_age(self):
        self.assertEqual(facts_of("I'm 35 and laid off").snapshot()["is_at_least_18_years_old"], "TRUE")
    def test_spaceless_hospital(self):
        self.assertEqual(facts_of("Naa koy anak nga naospital").snapshot()["has_medical_emergency"], "TRUE")
    def test_burial_and_fare_vocabulary(self):
        self.assertEqual(facts_of("tabang sa pagpalubong sa akong lola").snapshot()["has_deceased_dependent"], "TRUE")
        self.assertEqual(facts_of("nawad-an kog pamasahe pauli").snapshot()["is_stranded_or_emergency_travel"], "TRUE")
    def test_summer_job_phrasing(self):
        self.assertEqual(facts_of("can I get a government job this summer?").snapshot()["seeks_student_job"], "TRUE")

class Phase8Regressions(unittest.TestCase):
    def test_decimal_hectares(self):
        self.assertEqual(facts_of("I own 1.5 hectares of rice land").snapshot()["tills_two_hectares_or_less"], "TRUE")
        self.assertEqual(facts_of("I own 2.5 hectares of rice land").snapshot()["tills_two_hectares_or_less"], "FALSE")
    def test_two_different_ages_are_a_conflict(self):
        fm = facts_of("I am 17 years old and I am 30 years old"); self.assertEqual(fm.snapshot()["is_at_least_18_years_old"], "UNKNOWN"); self.assertTrue(fm.conflicts)
    def test_same_age_twice_is_fine(self):
        self.assertEqual(facts_of("I am 17 years old, 17 anyos ko").snapshot()["is_at_least_18_years_old"], "FALSE")
    def test_pa_lang_age(self):
        self.assertEqual(facts_of("17 pa lang ko").snapshot()["is_at_least_18_years_old"], "FALSE")
    def test_municipal_employee_and_its_negation(self):
        self.assertEqual(facts_of("I am a regular municipal employee").snapshot()["is_government_employee"], "TRUE")
        self.assertEqual(facts_of("I am not a government employee").snapshot()["is_government_employee"], "FALSE")
    def test_college_phrasings_and_negation(self):
        self.assertEqual(facts_of("I am a college sophomore").snapshot()["is_enrolled_college_student"], "TRUE")
        self.assertEqual(facts_of("Estudyante ko sa kolehiyo").snapshot()["is_enrolled_college_student"], "TRUE")
        self.assertEqual(facts_of("I am not a college student").snapshot()["is_enrolled_college_student"], "FALSE")
        self.assertEqual(facts_of("I will enroll in college next month").snapshot()["is_enrolled_college_student"], "UNKNOWN")
    def test_business_and_travel_phrasings(self):
        self.assertEqual(facts_of("I want to start a small bakery").snapshot()["intends_to_start_micro_enterprise"], "TRUE")
        self.assertEqual(facts_of("I missed my ferry and cannot get back home").snapshot()["is_stranded_or_emergency_travel"], "TRUE")
        self.assertEqual(facts_of("gasto sa operasyon").snapshot()["has_medical_emergency"], "TRUE")
    def test_part_time_job_is_a_student_job_topic(self):
        self.assertEqual(facts_of("I want a part-time job").snapshot()["seeks_student_job"], "TRUE")

class EngineTests(unittest.TestCase):
    def run_msgs(self, *msgs, intent="INQUIRE_ASSISTANCE"):
        return ENGINE.evaluate(facts_of(*msgs).snapshot(), intent=intent)
    def test_unknown_is_not_false(self):
        r = self.run_msgs("I want a scholarship for college")
        self.assertEqual(r["services"]["CHED_TDP"]["status"], "NEEDS_CLARIFICATION"); self.assertFalse(r["services"]["CHED_TDP"]["failed"])
    def test_cash_request_alone_does_not_pick_medical(self):
        r = self.run_msgs("I need cash assistance")
        self.assertEqual(r["candidates"], []); self.assertEqual(r["general_clarification"]["question_id"], "Q_NEED_TYPE")
    def test_aics_has_no_indigency_requirement(self):
        r = self.run_msgs("na-admit akong papa sa ospital")
        self.assertEqual(r["services"]["DSWD_AICS_MED"]["status"], "POTENTIAL_MATCH")
    def test_not_indigent_does_not_reject_aics(self):
        r = self.run_msgs("I am not indigent but my father is in the hospital")
        self.assertEqual(r["services"]["DSWD_AICS_MED"]["status"], "POTENTIAL_MATCH")
    def test_4ps_not_a_tupad_bar(self):
        r = self.run_msgs("I am a 4Ps beneficiary, I lost my job and I am 30 years old")
        self.assertEqual(r["services"]["DOLE_TUPAD"]["status"], "POTENTIAL_MATCH")
    def test_gov_employee_is_caution_only(self):
        r = self.run_msgs("Permanente ko nga kawani sa munisipyo apan gusto ko moapil sa TUPAD")
        s = r["services"]["DOLE_TUPAD"]; self.assertTrue(s["cautions"]); self.assertFalse(s["failed"]); self.assertNotEqual(s["status"], "NOT_MATCHED")
    def test_underage_tupad_fails_and_is_flagged_provisional(self):
        r = self.run_msgs("I am 17 years old and I lost my job")
        s = r["services"]["DOLE_TUPAD"]; self.assertEqual(s["status"], "NOT_MATCHED"); self.assertTrue(s["provisional"])
    def test_spes_age_is_verified_hard_fail(self):
        r = self.run_msgs("I am a 35 year old student who wants a summer job")
        s = r["services"]["DOLE_SPES"]; self.assertEqual(s["status"], "NOT_MATCHED"); self.assertFalse(s["provisional"])
    def test_spes_income_not_blocking(self):
        r = self.run_msgs("I am a 19 year old student who wants a summer job")
        self.assertEqual(r["services"]["DOLE_SPES"]["status"], "POTENTIAL_MATCH")
    def test_rffa_big_farm_fails(self):
        r = self.run_msgs("Rice farmer ko, nakalista sa RSBSA, 5 ka ektarya akong humay")
        self.assertEqual(r["services"]["DA_RFFA"]["status"], "NOT_MATCHED")
    def test_corn_farmer_not_matched(self):
        r = self.run_msgs("I am a corn farmer registered in RSBSA with 1 hectare")
        self.assertEqual(r["services"]["DA_RFFA"]["status"], "NOT_MATCHED")
    def test_student_alone_does_not_trigger_spes(self):
        r = self.run_msgs("I am a student and my mother is in the hospital")
        self.assertNotIn("DOLE_SPES", r["candidates"])
    def test_question_limit_and_priority(self):
        r = self.run_msgs("Are there cash subsidies available for local farmers?")
        qs = ENGINE.select_questions(r, limit=2); self.assertEqual(len(qs), 2)
    def test_only_official_sources_visible(self):
        r = self.run_msgs("Permanente ko nga kawani sa munisipyo apan gusto ko moapil sa TUPAD")
        self.assertEqual(ENGINE.user_visible_sources(r["services"]["DOLE_TUPAD"]["source_refs"]), [])
    def test_no_hardcoded_case_answers(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "inference", "rule_engine.py"), encoding="utf-8") as fh: src = fh.read()
        self.assertNotRegex(src, r"TC_\d\d")

if __name__ == "__main__":
    unittest.main(verbosity=2)
