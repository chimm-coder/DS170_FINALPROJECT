"""Conversation, language and wording tests. Run: python -m unittest evaluation.test_response -v"""
import json, os, re, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from inference.fact_manager import FactManager
from inference.decision_handler import process_turn
from response.response_generator import generate

def talk(*msgs):
    fm = FactManager(); out = []
    for m in msgs: out.append(process_turn(m, fm))
    return fm, out

BANNED_EN = re.compile(r"\byou (?:are|will be|would be) (?:eligible|qualified|approved)\b|\byou qualify\b|\bguaranteed\b|\bapproved for\b|\bcongratulations\b", re.I)
BANNED_CEB = re.compile(r"\b(?:aprobado ka|garantisado|gigarantiya)\b", re.I)

class Conversation(unittest.TestCase):
    def test_followup_yes_completes_match(self):
        fm, (a, b) = talk("I want scholarship for college", "oo")
        self.assertEqual((a["status"], [q["question_id"] for q in a["questions"]]), ("NEEDS_CLARIFICATION", ["Q_ENROLLED"]))
        self.assertEqual(b["status"], "POTENTIAL_MATCH")
    def test_follow_up_no_does_not_reject_unfairly_but_stops_match(self):
        fm, (a, b) = talk("I want scholarship for college", "no")
        self.assertEqual(b["status"], "NOT_MATCHED_BASED_ON_STATED_RULES"); self.assertTrue(b["provisional"])
    def test_multi_choice_then_pick_by_keyword(self):
        fm, (a, b) = talk("Kailangan nako ug kwarta kay nasakit akong anak unya nawad-an sab ko ug trabaho sa tindahan.", "ospital")
        self.assertTrue(a["ask_which_first"]); self.assertEqual(sorted(a["choices"]), ["DOLE_TUPAD", "DSWD_AICS_MED"])
        self.assertEqual((b["status"], b["primary_service"]), ("POTENTIAL_MATCH", "DSWD_AICS_MED"))
        self.assertTrue(b["service_details"][0]["documents"])
    def test_multi_choice_pick_second_then_answer_age(self):
        fm, (a, b, c) = talk("Kailangan nako ug kwarta kay nasakit akong anak unya nawad-an sab ko ug trabaho sa tindahan.", "trabaho", "25")
        self.assertEqual((b["primary_service"], b["status"], [q["question_id"] for q in b["questions"]]), ("DOLE_TUPAD", "NEEDS_CLARIFICATION", ["Q_AGE"]))
        self.assertEqual(c["status"], "POTENTIAL_MATCH")
    def test_pick_by_ordinal(self):
        fm, (a, b) = talk("I am a 20-year-old student who wants to earn money during vacation to support my tuition fees.", "the second")
        self.assertEqual(b["primary_service"], a["choices"][1])
    def test_correction_updates_and_notes_it(self):
        fm, (a, b) = talk("I lost my job and I am 17 years old", "sorry, I am 25 years old")
        self.assertEqual(a["status"], "NOT_MATCHED_BASED_ON_STATED_RULES"); self.assertEqual(b["status"], "POTENTIAL_MATCH")
        self.assertTrue(b["conflicts"]); self.assertIn("latest", generate(b, "en")["text"])
    def test_contradiction_in_one_message_asks_again(self):
        fm, (a,) = talk("I am 17 years old and I am 30 years old and I lost my job")
        r = generate(a, "en"); self.assertTrue(a["conflicts"] or a["status"] != "POTENTIAL_MATCH")
    def test_facts_persist_across_turns(self):
        fm, (a, b) = talk("I want to join TUPAD", "I lost my job and I am 30")
        self.assertEqual(b["status"], "POTENTIAL_MATCH")
    def test_new_topic_after_focus_is_not_forced_into_old_choice(self):
        fm, (a, b, c) = talk("Kailangan nako ug kwarta kay nasakit akong anak unya nawad-an sab ko ug trabaho sa tindahan.", "ospital", "Namatay akong lola, naa bay tabang sa lungon?")
        self.assertIn("DSWD_AICS_BURIAL", [x["service_id"] for x in c["candidate_services"]])

class Phase8Regressions(unittest.TestCase):
    def test_noise_or_offtopic_does_not_erase_the_pending_question(self):
        for middle, status in (("asdfghjkl 123456789 ???", "UNINTELLIGIBLE"), ("How do I renew my passport", "UNSUPPORTED")):
            fm, out = talk("I want scholarship for college", middle, "oo")
            self.assertEqual([o["status"] for o in out], ["NEEDS_CLARIFICATION", status, "POTENTIAL_MATCH"])
    def test_hi_is_a_greeting(self):
        fm, (d,) = talk("hi"); self.assertEqual((d["response_kind"], d["status"]), ("greeting", "NEEDS_CLARIFICATION"))
    def test_other_agency_requests_are_unsupported_only_when_no_program_matches(self):
        for q in ("How do I apply for a PhilHealth card?", "Where can I get a barangay clearance?", "I'm a fisherman. Is there government help?", "Unsaon pagkuha ug 4Ps?"):
            self.assertEqual(talk(q)[1][0]["status"], "UNSUPPORTED", q)
        fm, (d,) = talk("I'm a fisherman and my wife is in the hospital")      # a real need is never hidden
        self.assertIn("DSWD_AICS_MED", [c["service_id"] for c in d["candidate_services"]])
        fm, (d,) = talk("I am a 4Ps member and I lost my job and I am 30")
        self.assertEqual(d["status"], "POTENTIAL_MATCH")
    def test_contradictory_ages_ask_instead_of_guessing(self):
        fm, (d,) = talk("I am 17 years old and I am 30 years old and I lost my job"); self.assertEqual(d["status"], "NEEDS_CLARIFICATION")

class Language(unittest.TestCase):
    CASES = ["Na-admit akong papa sa ospital unya indigent mi", "My father is in the hospital and I cannot pay the bill",
             "Kailangan nako ug scholarship for college", "Unsaon pagkuha ug passport?", "asdfghjkl 123456789 ???"]
    def test_four_input_output_combinations(self):
        for msg in self.CASES:
            fm = FactManager(); d = process_turn(msg, fm)
            en, ceb = generate(d, "en"), generate(d, "ceb")
            self.assertEqual((en["language"], ceb["language"]), ("en", "ceb"))
            self.assertNotEqual(en["text"], ceb["text"])
            self.assertEqual(en["decision_status"], ceb["decision_status"])   # language never changes the decision
            self.assertEqual([c["service_id"] for c in en["candidate_services"]], [c["service_id"] for c in ceb["candidate_services"]])
    def test_protected_text_is_unchanged_in_bisaya(self):
        fm = FactManager(); d = process_turn("Na-admit akong papa sa ospital", fm)
        en, ceb = generate(d, "en"), generate(d, "ceb")
        self.assertEqual(en["candidate_services"][0]["service_name"], ceb["candidate_services"][0]["service_name"])
        self.assertIn("DSWD", ceb["text"])
        self.assertEqual([x["documents"][0]["name"] for x in en["required_documents"]], [x["documents"][0]["name"] for x in ceb["required_documents"]])
        self.assertEqual([s["url"] for s in en["official_sources"]], [s["url"] for s in ceb["official_sources"]])
    def test_language_can_change_mid_conversation(self):
        fm = FactManager(); a = process_turn("I want scholarship for college", fm); b = process_turn("oo", fm)
        self.assertEqual(generate(a, "en")["language"], "en"); self.assertEqual(generate(b, "ceb")["language"], "ceb")
        self.assertEqual(b["status"], "POTENTIAL_MATCH")
    def test_bisaya_review_status_is_reported(self):
        fm = FactManager(); d = process_turn("hello", fm)
        self.assertEqual(generate(d, "ceb")["language_review"], "DRAFT_NEEDS_NATIVE_REVIEW")
    def test_unknown_language_falls_back_to_english(self):
        fm = FactManager(); d = process_turn("hello", fm); self.assertEqual(generate(d, "xx")["language"], "en")

class Wording(unittest.TestCase):
    def test_no_reply_claims_eligibility(self):
        cases = json.load(open(os.path.join(ROOT, "data", "test_cases_corrected.json"), encoding="utf-8"))["cases"]
        for tc in cases:
            fm = FactManager(); d = process_turn(tc["input_query"], fm)
            self.assertFalse(BANNED_EN.search(generate(d, "en")["text"]), tc["test_id"])
            self.assertFalse(BANNED_CEB.search(generate(d, "ceb")["text"]), tc["test_id"])
    def test_status_is_always_one_of_five(self):
        ok = {"POTENTIAL_MATCH", "NEEDS_CLARIFICATION", "NOT_MATCHED_BASED_ON_STATED_RULES", "UNSUPPORTED", "UNINTELLIGIBLE"}
        for m in ["hello", "asdfgh", "passport", "I need cash", "oo", "18", "tabang tambal"]:
            fm = FactManager(); self.assertIn(process_turn(m, fm)["status"], ok, m)
    def test_potential_match_always_says_agency_decides(self):
        fm = FactManager(); r = generate(process_turn("Na-admit akong papa sa ospital", fm), "en")
        self.assertIn("not an approval", r["text"]); self.assertTrue(r["disclaimer"])
    def test_clarification_asks_at_most_two_questions(self):
        fm = FactManager(); d = process_turn("Are there cash subsidies available for local farmers?", fm)
        self.assertLessEqual(len(d["questions"]), 2)
    def test_cash_only_does_not_recommend_medical(self):
        fm = FactManager(); d = process_turn("I am a high-earning government employee earning 150,000 monthly, give me free DSWD cash aid now.", fm)
        self.assertEqual((d["status"], d["candidate_services"]), ("NEEDS_CLARIFICATION", []))

class Readability(unittest.TestCase):
    def test_no_internal_ids_in_any_reply(self):
        cases = json.load(open(os.path.join(ROOT, "data", "test_cases_corrected.json"), encoding="utf-8"))["cases"]
        for tc in cases:
            fm = FactManager(); d = process_turn(tc["input_query"], fm)
            for lang in ("en", "ceb"):
                self.assertFalse(re.search(r"\b[A-Z]{2,}_[A-Z_]+\b|\bQ_[A-Z_]+\b|\bR-[A-Z]{3}-", generate(d, lang)["text"]), (tc["test_id"], lang))
    def test_caution_comes_before_questions(self):
        fm = FactManager(); r = generate(process_turn("Permanente ko nga kawani sa munisipyo apan gusto ko moapil sa TUPAD", fm), "en")["text"]
        self.assertLess(r.index("Please note"), r.index("How old are you"))
    def test_potential_match_text_is_short(self):
        fm = FactManager(); r = generate(process_turn("Na-admit akong papa sa ospital", fm), "en")["text"]
        self.assertLess(len(r.split()), 90)

class Contacts(unittest.TestCase):
    def test_placeholder_numbers_withheld_and_missing_fields_safe(self):
        from inference.decision_handler import office_info, get_engine
        eng = get_engine(); seen = 0
        for sid, svc in eng.services.items():
            for region in svc["regional_offices"]:
                o = office_info(eng, sid, region); seen += 1
                for k in ("landline", "mobile_or_sms"):
                    self.assertFalse(o[k] and re.search(r"1234|0000", o[k]))
        self.assertEqual(seen, 48)
    def test_office_lookup_response_without_region_asks_for_it(self):
        fm = FactManager(); d = process_turn("Asa dapit ang opisina para sa tabang sa ospital?", fm)
        self.assertEqual(d["response_kind"], "locate_office"); self.assertTrue(d["needs_region"])
    def test_office_lookup_with_region(self):
        fm = FactManager(); d = process_turn("Asa dapit ang opisina para sa tabang sa ospital diri sa Marawi?", fm)
        r = generate(d, "en"); self.assertTrue(d["offices"]); self.assertNotIn("1234", r["text"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
