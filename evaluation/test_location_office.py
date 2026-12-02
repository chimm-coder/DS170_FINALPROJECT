"""Location recognition and office recommendation tests.
Run: python -m unittest evaluation.test_location_office -v

Covers: location-only messages, location plus a concern, "where should I go?" in English and Bisaya,
PESO lookups when the classifier category is NONE, a place given in an earlier turn, a changed place,
unknown or ambiguous places, and all eight programs.
"""
import json, os, re, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from inference.decision_handler import process_turn, get_engine
from inference.fact_manager import FactManager
from inference.office_guidance import OFFICE_GROUP, identify_programs, group_programs
from nlp.attribute_extractor import extract_location_details, load_attribute_dictionary
from nlp.intent_classifier import classify_intent_and_category
from response.response_generator import generate
from response.response_templates import LOCAL_POINT

ROUTING = load_attribute_dictionary()["location_routing"]
ENGINE = get_engine()
ALL_SERVICES = list(ENGINE.services)


def talk(*msgs, lang="en"):
    """Run messages through one conversation. Returns (fact manager, [(decision, reply), ...])."""
    fm, out = FactManager(), []
    for m in msgs:
        d = process_turn(m, fm)
        out.append((d, generate(d, lang)))
    return fm, out


def last(*msgs, lang="en"):
    return talk(*msgs, lang=lang)[1][-1]


def regional(d):
    return [o["office"] for o in d["offices"]]


def local_groups(d):
    return [e["group"] for e in (d.get("office_guidance") or {}).get("entries", [])]


GENERIC = "I need a little more detail before I can point to a program."


class LocationOnly(unittest.TestCase):
    def test_reported_case_1_acknowledges_city_and_region(self):
        d, r = last("I am from Tagum City.")
        self.assertEqual(d["response_kind"], "location_ack")
        self.assertIn("Tagum City", r["text"])
        self.assertIn("Region XI", r["text"]); self.assertIn("Davao Region", r["text"])
        self.assertNotIn(GENERIC, r["text"])

    def test_location_is_not_a_program_request(self):
        d, r = last("I am from Tagum City.")
        self.assertEqual(d["candidate_services"], []); self.assertIsNone(d["primary_service"])
        self.assertEqual(r["candidate_services"], []); self.assertEqual(r["offices"], [])

    def test_asks_what_assistance_is_needed(self):
        d, r = last("I am from Tagum City.")
        self.assertEqual([q["question_id"] for q in r["questions"]], ["Q_NEED_TYPE"])
        self.assertIn("What kind of help do you need", r["text"])

    def test_named_cities_from_the_brief(self):
        for text, region, label in [("I am from Tagum City.", "REGION_XI", "Region XI"),
                                    ("I am from General Santos.", "REGION_XII", "Region XII"),
                                    ("I am from Iligan.", "REGION_X", "Region X"),
                                    ("I am from Butuan.", "CARAGA", "Caraga")]:
            fm, out = talk(text)
            self.assertEqual(fm.region, region, text)
            self.assertIn(label, out[0][1]["text"], text)

    def test_every_known_place_is_acknowledged_without_assuming_a_program(self):
        for region, places in ROUTING.items():
            for place in places:
                fm, out = talk(f"I am from {place}.")
                d, r = out[0]
                self.assertEqual(fm.region, region, place)
                self.assertEqual(d["candidate_services"], [], place)
                self.assertEqual(d["response_kind"], "location_ack", place)

    def test_bisaya_location_only(self):
        d, r = last("Taga-Tagum ko.", lang="ceb")
        self.assertEqual(d["response_kind"], "location_ack")
        self.assertIn("Tagum", r["text"]); self.assertIn("Davao Region", r["text"])
        self.assertIn("Unsa nga klase sa tabang", r["text"])
        self.assertEqual(r["language"], "ceb")


class LocationPlusConcern(unittest.TestCase):
    def test_reported_case_4_medical_in_tagum(self):
        d, r = last("I am from Tagum City and I need medical assistance.")
        self.assertEqual(d["response_kind"], "potential_match")
        self.assertEqual(d["primary_service"], "DSWD_AICS_MED")
        self.assertEqual(local_groups(d), ["CSWDO"])
        self.assertEqual(regional(d), [ENGINE.services["DSWD_AICS_MED"]["regional_offices"]["REGION_XI"]["office"]])
        self.assertIn("CSWDO/MSWDO", r["text"]); self.assertIn("DSWD Field Office XI", r["text"])
        self.assertIn("Tagum City", r["text"])

    def test_no_second_question_needed(self):
        d, r = last("I am from Tagum City and I need medical assistance.")
        self.assertTrue(r["offices"])
        self.assertNotIn("Where should I go", r["text"])

    def test_still_not_an_approval(self):
        d, r = last("I am from Tagum City and I need medical assistance.")
        self.assertIn("This is not an approval", r["text"])
        self.assertNotRegex(r["text"].lower(), r"\byou are eligible\b|\bapproved\b(?! )")

    def test_no_location_means_no_office_block(self):
        d, r = last("I need medical assistance.")
        self.assertEqual(d["offices"], []); self.assertNotIn("Where to start", r["text"])


class OfficeQuestionIntent(unittest.TestCase):
    ENGLISH = ["Where should I go?", "Where can I apply?", "Which office should I visit?",
               "Where is the nearest office?", "Where do I go for help?", "Where to apply?"]
    BISAYA = ["Asa ko moadto?", "Asa ko mag-apply?", "Asa dapit ang opisina?", "Unsa nga opisina akong adtoan?",
              "Asa man ang opisina?", "Unsang opisina akong adtoan?", "Asa pwede mag-apply?"]

    def test_english_phrases(self):
        for q in self.ENGLISH:
            self.assertEqual(classify_intent_and_category(q)["intent"], "LOCATE_OFFICE", q)

    def test_bisaya_phrases(self):
        for q in self.BISAYA:
            self.assertEqual(classify_intent_and_category(q)["intent"], "LOCATE_OFFICE", q)

    def test_reported_case_2(self):
        self.assertEqual(classify_intent_and_category("I am from Tagum City. Where should I go?")["intent"], "LOCATE_OFFICE")

    def test_greeting_plus_question_is_not_just_a_greeting(self):
        self.assertEqual(classify_intent_and_category("Hi, asa ko moadto?")["intent"], "LOCATE_OFFICE")
        self.assertEqual(classify_intent_and_category("Hello")["intent"], "GREETING")

    def test_existing_intents_are_unchanged(self):
        self.assertEqual(classify_intent_and_category("What are the requirements for AICS medical?")["intent"], "CHECK_REQUIREMENTS")
        self.assertEqual(classify_intent_and_category("How to apply for TUPAD?")["intent"], "CHECK_REQUIREMENTS")
        self.assertEqual(classify_intent_and_category("I need help with a hospital bill")["intent"], "INQUIRE_ASSISTANCE")

    def test_where_should_i_go_asks_for_program_and_place(self):
        d, r = last("Where should I go?")
        self.assertEqual(d["response_kind"], "locate_office")
        self.assertTrue(d["needs_program"]); self.assertTrue(d["needs_region"])
        self.assertEqual([q["question_id"] for q in r["questions"]], ["Q_OFFICE_PROGRAM", "Q_REGION"])
        self.assertIn("city or municipality", r["text"])

    def test_known_place_unknown_program_asks_which_program(self):
        d, r = last("I am from Tagum City. Where should I go?")
        self.assertEqual(d["response_kind"], "locate_office")
        self.assertTrue(d["needs_program"]); self.assertFalse(d["needs_region"])
        self.assertEqual([q["question_id"] for q in r["questions"]], ["Q_OFFICE_PROGRAM"])
        self.assertIn("Tagum City", r["text"]); self.assertEqual(d["offices"], [])

    def test_known_program_unknown_place_asks_for_city_and_still_names_local_office(self):
        d, r = last("Where do I apply for TUPAD?")
        self.assertTrue(d["needs_region"]); self.assertFalse(d["needs_program"])
        self.assertEqual([q["question_id"] for q in r["questions"]], ["Q_REGION"])
        self.assertIn("Public Employment Service Office (PESO)", r["text"])
        self.assertEqual(d["offices"], [])

    def test_bisaya_where_to_apply_asks_in_bisaya(self):
        d, r = last("Asa ko mag-apply?", lang="ceb")
        self.assertIn("Unsa nga programa", r["text"]); self.assertIn("Unsang siyudad o munisipyo", r["text"])


class PesoLookupWithCategoryNone(unittest.TestCase):
    Q = "Asa dapit ang PESO office diri sa Tagum?"

    def test_reported_case_3_classifier_state(self):
        c = classify_intent_and_category(self.Q)
        self.assertEqual((c["intent"], c["category"]), ("LOCATE_OFFICE", "NONE"))

    def test_office_lookup_is_not_blocked_by_empty_services(self):
        d, r = last(self.Q)
        self.assertEqual(d["response_kind"], "locate_office")
        self.assertEqual(d["candidate_services"], [])
        self.assertNotIn(GENERIC, r["text"])
        self.assertEqual(local_groups(d), ["PESO"])
        self.assertIn("Public Employment Service Office (PESO)", r["text"])

    def test_peso_means_tupad_and_spes_with_one_regional_office(self):
        d, r = last(self.Q)
        names = d["office_guidance"]["entries"][0]["service_ids"]
        self.assertEqual(sorted(names), ["DOLE_SPES", "DOLE_TUPAD"])
        self.assertEqual(regional(d), ["DOLE Regional Office XI, Quimpo Blvd., Matina Crossing, Davao City"])

    def test_same_question_in_english(self):
        d, r = last("Where is the PESO office in Tagum?")
        self.assertEqual(local_groups(d), ["PESO"]); self.assertEqual(len(d["offices"]), 1)

    def test_peso_without_location_asks_for_city(self):
        d, r = last("Asa dapit ang PESO office?")
        self.assertEqual(local_groups(d), ["PESO"]); self.assertTrue(d["needs_region"]); self.assertEqual(d["offices"], [])

    def test_peso_in_bisaya_reply(self):
        d, r = last(self.Q, lang="ceb")
        self.assertIn("Public Employment Service Office (PESO)", r["text"])
        self.assertIn("Rehiyonal nga opisina: DOLE Regional Office XI", r["text"])

    def test_named_office_beats_the_current_topic(self):
        d, r = last("I am from Tagum City and I need medical assistance.", "Where is the PESO office?")[0:2]
        self.assertEqual(local_groups(d), ["PESO"])

    def test_dswd_alone_is_ambiguous_so_the_program_is_asked(self):
        d, r = last("I am from Tagum City. Where is the DSWD office?")
        self.assertTrue(d["needs_program"]); self.assertEqual(d["offices"], [])


class PlaceFromAnEarlierTurn(unittest.TestCase):
    def test_location_persists_to_the_concern(self):
        fm, out = talk("I am from Tagum City.", "I need medical assistance.")
        d, r = out[1]
        self.assertEqual(fm.region, "REGION_XI")
        self.assertEqual(d["primary_service"], "DSWD_AICS_MED")
        self.assertIn("DSWD Field Office XI", r["text"]); self.assertIn("Tagum City", r["text"])

    def test_location_persists_to_where_should_i_go(self):
        fm, out = talk("I am from Tagum City.", "I need medical assistance.", "Where should I go?")
        d, r = out[2]
        self.assertEqual(local_groups(d), ["CSWDO"])
        self.assertEqual(d["offices"][0]["office"].split(",")[0], "DSWD Field Office XI")

    def test_concern_first_then_place_then_question(self):
        fm, out = talk("I need help with a hospital bill.", "I live in Davao City.", "Asa ko moadto?")
        d, r = out[2]
        self.assertEqual(fm.region, "REGION_XI"); self.assertEqual(local_groups(d), ["CSWDO"])
        self.assertTrue(d["offices"])

    def test_place_then_where_then_program_answer(self):
        fm, out = talk("I am from Tagum City.", "Where should I go?", "TUPAD")
        d, r = out[2]
        self.assertEqual(local_groups(d), ["PESO"]); self.assertIn("DOLE Regional Office XI", r["text"])

    def test_where_then_place_then_program(self):
        fm, out = talk("Where should I go?", "Tagum", "AICS")
        self.assertTrue(out[0][0]["needs_program"] and out[0][0]["needs_region"])
        self.assertTrue(out[1][0]["needs_program"] and not out[1][0]["needs_region"])
        d, r = out[2]
        self.assertEqual(local_groups(d), ["CSWDO"]); self.assertIn("DSWD Field Office XI", r["text"])

    def test_open_office_question_expires_after_one_message(self):
        fm, out = talk("Where should I go?", "thanks", "Tagum")
        self.assertEqual(out[2][0]["response_kind"], "location_ack")

    def test_selected_concern_is_used_for_the_office(self):
        fm, out = talk("I am from Tagum City. My father is in the hospital and he died, and I am stranded.",
                       "the medical one", "Where should I go?")
        d = out[2][0]
        self.assertEqual(d["response_kind"], "locate_office"); self.assertEqual(local_groups(d), ["CSWDO"])

    def test_two_different_concerns_without_a_choice_ask_which(self):
        fm, out = talk("I am from Tagum City. I need hospital bill help and I want to join TUPAD.", "Where should I go?")
        self.assertEqual(sorted(c["service_id"] for c in out[0][0]["candidate_services"]), ["DOLE_TUPAD", "DSWD_AICS_MED"])
        d = out[1][0]
        self.assertTrue(d["needs_program"]); self.assertEqual(d["offices"], [])


class ChangingLocation(unittest.TestCase):
    def test_new_place_replaces_old_and_says_so(self):
        fm, out = talk("I am from Tagum City.", "Actually I live in Iligan now.")
        self.assertEqual((fm.region, fm.place), ("REGION_X", "Iligan"))
        t = out[1][1]["text"]
        self.assertIn("changed your location", t); self.assertIn("Tagum City", t); self.assertIn("Iligan", t)

    def test_office_follows_the_new_place(self):
        fm, out = talk("I am from Tagum City and I need medical assistance.", "I moved to Iligan.", "Where should I go?")
        d, r = out[2]
        self.assertIn("DSWD Field Office X,", r["text"]); self.assertNotIn("Field Office XI", r["text"])
        self.assertIn("Region X - Northern Mindanao", r["text"])

    def test_change_during_a_concern_is_reported_and_used(self):
        fm, out = talk("I am from Tagum City.", "I am from Butuan and I need medical assistance.")
        d, r = out[1]
        self.assertEqual(fm.region, "CARAGA"); self.assertIn("DSWD Field Office Caraga", r["text"])
        self.assertIn("changed your location", r["text"])

    def test_same_place_again_is_not_reported_as_a_change(self):
        fm, out = talk("I am from Tagum City.", "I live in Tagum.")
        self.assertNotIn("changed your location", out[1][1]["text"])


class UnknownAndAmbiguousPlaces(unittest.TestCase):
    def test_unknown_city_is_not_guessed(self):
        fm, out = talk("I am from Manila.")
        d, r = out[0]
        self.assertIsNone(fm.region); self.assertEqual(d["offices"], [])
        self.assertIn("could not match", r["text"]); self.assertIn("Manila", r["text"])
        self.assertEqual([q["question_id"] for q in r["questions"]], ["Q_REGION"])

    def test_unknown_place_drops_the_old_one(self):
        fm, out = talk("I am from Tagum City.", "I am from Manila.", "I need medical assistance.")
        self.assertIsNone(fm.region)
        self.assertEqual(out[2][0]["offices"], []); self.assertNotIn("Field Office XI", out[2][1]["text"])

    def test_shared_name_is_ambiguous(self):
        fm, out = talk("I am from Cotabato.")
        d, r = out[0]
        self.assertIsNone(fm.region); self.assertIn("could mean more than one place", r["text"])
        self.assertIn("Cotabato City", r["text"]); self.assertIn("Cotabato Province", r["text"])

    def test_cotabato_city_and_province_are_not_ambiguous(self):
        self.assertEqual(talk("I am from Cotabato City.")[0].region, "BARMM")
        self.assertEqual(talk("I am from Cotabato Province.")[0].region, "REGION_XII")

    def test_other_shared_names(self):
        for name in ("Lanao", "Isabela"):
            fm, out = talk(f"I live in {name}.")
            self.assertIsNone(fm.region, name); self.assertIn("could mean more than one place", out[0][1]["text"], name)

    def test_places_in_two_regions_are_not_resolved_silently(self):
        fm, out = talk("I'm from Tagum but my mother is in Butuan.")
        d, r = out[0]
        self.assertIsNone(fm.region); self.assertIn("different regions", r["text"])

    def test_resolved_place_wins_over_a_shared_name(self):
        fm = talk("I am stranded in Davao and I can't pay the bus fare to Cotabato.")[0]
        self.assertEqual(fm.region, "REGION_XI")

    def test_answering_the_ambiguity_resolves_it(self):
        fm, out = talk("I am from Cotabato.", "Cotabato City", "I need help with a hospital bill.")
        self.assertEqual(fm.region, "BARMM"); self.assertIn("MSSD BARMM", out[2][1]["text"])

    def test_office_question_with_unclear_place_asks_not_answers(self):
        d, r = last("I am from Manila.", "Where is the PESO office?")
        self.assertTrue(d["needs_region"]); self.assertEqual(d["offices"], [])
        self.assertIn("Public Employment Service Office (PESO)", r["text"])

    def test_program_answer_explains_why_no_office_was_added(self):
        d, r = last("I am from Tagum but my mother is in Butuan and I need medical assistance.")
        self.assertEqual(d["response_kind"], "potential_match"); self.assertEqual(d["offices"], [])
        self.assertIn("different regions", r["text"])

    def test_lowercase_or_odd_text_does_not_crash(self):
        for m in ("i am from", "taga", "I am from 12345", "I am from !!!", "I am from The"):
            talk(m)


# message that names the program with location, and a message that only asks where to go
PROGRAMS = {
    "DOLE_TUPAD": ("I am from Tagum City and I want to join TUPAD.", "Where do I apply for TUPAD? I am from Tagum City.",
                   "PESO", "DOLE Regional Office XI"),
    "DOLE_SPES": ("I am from Tagum City and I want a summer job through SPES.", "Where do I apply for SPES? I am from Tagum City.",
                  "PESO", "DOLE Regional Office XI"),
    "DSWD_AICS_MED": ("I am from Tagum City and I need medical assistance.", "I am from Tagum City. My father is in the hospital. Where should I go?",
                      "CSWDO", "DSWD Field Office XI"),
    "DSWD_AICS_BURIAL": ("I am from Tagum City and my father died, I need help with the funeral costs.",
                         "I am from Tagum City. My father died and I need funeral help. Where should I go?", "CSWDO", "DSWD Field Office XI"),
    "DSWD_AICS_TRANSPO": ("I am from Tagum City and I am stranded, I need fare to go back home.",
                          "I am from Tagum City, I am stranded and need fare to go back home. Where should I go?", "CSWDO", "DSWD Field Office XI"),
    "DSWD_SLP": ("I am from Tagum City and I want to start a small store, I need seed capital.",
                 "I am from Tagum City and I want SLP seed capital for a small store. Where should I go?", "SLP", "DSWD Field Office XI"),
    "CHED_TDP": ("I am from Tagum City and I need a scholarship for college through CHED Tulong Dunong.",
                 "I am from Tagum City. Where do I apply for CHED Tulong Dunong?", "HEI", "CHED Regional Office XI"),
    "DA_RFFA": ("I am from Tagum City and I am a rice farmer registered in RSBSA.",
                "I am from Tagum City and I farm rice. Where should I go?", "CAO", "DA Regional Field Office XI"),
}


class AllEightPrograms(unittest.TestCase):
    def test_table_covers_every_program(self):
        self.assertEqual(sorted(PROGRAMS), sorted(ALL_SERVICES))

    def test_normal_answer_includes_local_and_regional_office(self):
        for sid, (normal, _locate, group, regional_prefix) in PROGRAMS.items():
            d, r = last(normal)
            self.assertIn(sid, [c["service_id"] for c in d["candidate_services"]], sid)
            self.assertIn(group, local_groups(d), sid)
            self.assertTrue(any(o.startswith(regional_prefix) for o in regional(d)), (sid, regional(d)))
            self.assertIn(regional_prefix, r["text"], sid)
            self.assertIn(LOCAL_POINT[group]["en"], r["text"], sid)

    def test_office_question_returns_the_program_office(self):
        for sid, (_normal, locate, group, regional_prefix) in PROGRAMS.items():
            d, r = last(locate)
            self.assertEqual(d["response_kind"], "locate_office", sid)
            self.assertEqual(local_groups(d), [group], sid)
            self.assertTrue(any(o.startswith(regional_prefix) for o in regional(d)), (sid, regional(d)))

    def test_office_question_in_bisaya_for_every_program(self):
        for sid, (_n, locate, group, regional_prefix) in PROGRAMS.items():
            d, r = last(locate, lang="ceb")
            self.assertIn(LOCAL_POINT[group]["ceb"], r["text"], sid)
            self.assertIn(regional_prefix, r["text"], sid)

    def test_school_office_is_not_pointed_at_city_hall(self):
        d, r = last(PROGRAMS["CHED_TDP"][0])
        self.assertIn("please ask the school", r["text"]); self.assertNotIn("city or municipal hall. The regional", r["text"])
        d2, r2 = last(PROGRAMS["DOLE_TUPAD"][0])
        self.assertIn("ask at your city or municipal hall", r2["text"])

    def test_programs_do_not_all_share_one_office(self):
        self.assertEqual(sorted(set(OFFICE_GROUP.values())), ["CAO", "CSWDO", "HEI", "PESO", "SLP"])
        self.assertEqual(OFFICE_GROUP["DOLE_TUPAD"], OFFICE_GROUP["DOLE_SPES"])
        self.assertNotEqual(OFFICE_GROUP["DOLE_TUPAD"], OFFICE_GROUP["DSWD_AICS_MED"])
        self.assertNotEqual(OFFICE_GROUP["DSWD_SLP"], OFFICE_GROUP["DSWD_AICS_MED"])
        self.assertNotEqual(OFFICE_GROUP["CHED_TDP"], OFFICE_GROUP["DA_RFFA"])

    def test_expected_local_office_wording(self):
        want = {"PESO": "Public Employment Service Office (PESO)", "CSWDO": "CSWDO/MSWDO",
                "SLP": "Project Development Officer", "HEI": "scholarship or financial assistance office",
                "CAO": "Agriculture Office"}
        for g, phrase in want.items():
            self.assertIn(phrase, LOCAL_POINT[g]["en"])

    def test_local_point_agrees_with_the_services_data(self):
        key = {"PESO": "PESO", "CSWDO": "CSWDO", "SLP": "SLP", "HEI": "Scholarship", "CAO": "Agriculture Office"}
        for sid, g in OFFICE_GROUP.items():
            self.assertIn(key[g], ENGINE.services[sid]["grassroots_intake"], sid)

    def test_aics_named_generally_is_not_split_into_three(self):
        d, r = last("I am from Tagum City. Where do I apply for AICS?")
        self.assertEqual(local_groups(d), ["CSWDO"]); self.assertEqual(len(d["offices"]), 1)
        self.assertIn("DSWD AICS", r["text"])

    def test_agency_and_office_type_names(self):
        self.assertEqual(identify_programs("Where is the DOLE office?"), ["DOLE_TUPAD", "DOLE_SPES"])
        self.assertEqual(identify_programs("asa ang CSWDO"), ["DSWD_AICS_MED", "DSWD_AICS_BURIAL", "DSWD_AICS_TRANSPO", "DSWD_SLP"])
        self.assertEqual(identify_programs("Where is the City Agriculture Office?"), ["DA_RFFA"])
        self.assertEqual(identify_programs("the DA office"), ["DA_RFFA"])
        self.assertEqual(identify_programs("I said da, mao na"), [])
        self.assertEqual(group_programs(["DOLE_TUPAD", "DOLE_SPES", "DA_RFFA"]), [("PESO", ["DOLE_TUPAD", "DOLE_SPES"]), ("CAO", ["DA_RFFA"])])


class RegionsAndSafeguards(unittest.TestCase):
    def test_regional_office_for_each_region_comes_from_the_directory(self):
        for region, places in ROUTING.items():
            fm, out = talk(f"I am from {places[0]}. Where do I apply for TUPAD?")
            d = out[-1][0]
            expected = ENGINE.services["DOLE_TUPAD"]["regional_offices"][region]["office"]
            self.assertEqual(regional(d), [expected], region)

    def test_placeholder_numbers_are_still_withheld(self):
        d, r = last("I live in Marawi. Where do I apply for SLP?")
        self.assertIn("MSSD BARMM", r["text"]); self.assertNotIn("1234", r["text"]); self.assertNotIn("1234", json.dumps(r["offices"]))

    def test_no_local_address_or_contact_is_invented(self):
        d, r = last("I am from Tagum City. Where is the PESO office?")
        allowed = {o["office"] for s in ENGINE.services.values() for o in s["regional_offices"].values()}
        self.assertTrue(set(regional(d)) <= allowed)
        self.assertIn("I do not have the address or phone number of your local office", r["text"])
        self.assertNotRegex(r["text"], r"City Hall,|Municipal Hall,|Brgy\.|Poblacion")
        self.assertEqual(len(re.findall(r"\(0\d{2}\)", r["text"])), 1)   # only the one regional landline

    def test_directory_is_not_called_verified(self):
        d, r = last("I am from Tagum City and I need medical assistance.")
        self.assertIn("have not been checked against an official source", r["text"])
        self.assertNotRegex(r["text"].lower(), r"(?<!not been )\bverified\b|\bofficial(ly)? confirmed\b")

    def test_failed_rule_still_blocks_the_office_pointer(self):
        # a stated rule fails (TUPAD is reported as 18 or older): the answer stays "does not appear to match"
        for msgs in (["I am from Tagum City. I am 17 years old and I want to join TUPAD. Where do I apply for TUPAD?"],
                     ["I am from Tagum City. I am 17 years old and I want to join TUPAD.", "Where should I go?"]):
            d, r = last(*msgs)
            self.assertEqual(d["response_kind"], "not_matched", msgs); self.assertEqual(d["offices"], [])
            self.assertNotIn("Where to start", r["text"])

    def test_unsupported_services_stay_unsupported(self):
        for q in ("Where can I get a barangay clearance?", "Asa ko mo-apply ug PhilHealth?", "Where do I apply for a passport?"):
            self.assertEqual(last(q)[0]["status"], "UNSUPPORTED", q)

    def test_reported_case_1_to_4_regression_set(self):
        self.assertEqual(last("I am from Tagum City.")[0]["response_kind"], "location_ack")
        self.assertEqual(classify_intent_and_category("I am from Tagum City. Where should I go?")["intent"], "LOCATE_OFFICE")
        self.assertTrue(last("Asa dapit ang PESO office diri sa Tagum?")[0]["offices"])
        self.assertTrue(last("I am from Tagum City and I need medical assistance.")[0]["offices"])

    def test_agusan_del_sur_and_tawi_tawi_now_resolve(self):
        self.assertEqual(extract_location_details("I live in Agusan del Sur", ROUTING)["region"], "CARAGA")
        self.assertEqual(extract_location_details("taga-Tawi-Tawi ko", ROUTING)["region"], "BARMM")

    def test_legacy_extractor_contract(self):
        from nlp.attribute_extractor import extract_location, extract_attributes_and_facts
        self.assertEqual(extract_location("sa Tagum", ROUTING), "REGION_XI")
        self.assertEqual(extract_attributes_and_facts("sa Tagum")["user_region"], "REGION_XI")

    def test_language_does_not_change_the_decision(self):
        for msg in ("I am from Tagum City.", "Asa dapit ang PESO office diri sa Tagum?",
                    "I am from Tagum City and I need medical assistance.", "I am from Manila."):
            en, ceb = last(msg), last(msg, lang="ceb")
            self.assertEqual((en[0]["response_kind"], en[0]["status"]), (ceb[0]["response_kind"], ceb[0]["status"]), msg)
            self.assertNotRegex(ceb[1]["text"], r"[{}]")
            self.assertEqual(ceb[1]["language"], "ceb")

    def test_program_names_survive_translation_wording(self):
        t = last("Asa dapit ang PESO office diri sa Tagum?", lang="ceb")[1]["text"]
        for protected in ("DOLE TUPAD", "DOLE SPES", "PESO", "DOLE Regional Office XI"):
            self.assertIn(protected, t)


class HttpLayer(unittest.TestCase):
    def test_place_and_office_over_chat_route(self):
        from app import create_app
        c = create_app({"TESTING": True, "RATE_LIMIT_PER_MIN": 1000}).test_client()
        a = c.post("/chat", json={"message": "I am from Tagum City."}).get_json()
        self.assertEqual((a["region"], a["place"], a["response_kind"]), ("REGION_XI", "Tagum City", "location_ack"))
        b = c.post("/chat", json={"message": "I need medical assistance.", "session_id": a["session_id"], "language": "ceb"}).get_json()
        self.assertEqual(b["region"], "REGION_XI"); self.assertTrue(b["offices"]); self.assertIn("DSWD Field Office XI", b["text"])
        self.assertEqual(b["language"], "ceb")


if __name__ == "__main__":
    unittest.main(verbosity=2)
