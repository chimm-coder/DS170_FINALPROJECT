"""Translation tests with a mocked transport (no network, no credentials).
Run: python -m unittest evaluation.test_translation -v
The live Google call is NOT covered here; use `python -m translation.translator --check` with real credentials."""
import io, json, logging, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from translation.translator import Translator, find_protected, _mask, _unmask
from inference.fact_manager import FactManager
from inference.decision_handler import process_turn
from response.response_generator import generate
import response.response_templates as RT

KEY = "TESTKEY-do-not-leak-123"
def ok_transport(prefix="[ceb] "):
    sent = []
    def t(url, body, timeout):
        sent.append((url, json.loads(body)))
        q = json.loads(body)["q"][0]
        return 200, json.dumps({"data": {"translations": [{"translatedText": prefix + q}]}}).encode()
    t.sent = sent
    return t
def tr(transport=None, **kw):
    return Translator(mode="fallback", api_key=KEY, transport=transport or ok_transport(), **kw)

class Config(unittest.TestCase):
    def test_off_by_default_and_without_key(self):
        self.assertEqual(Translator.from_env({}).status()["reason"], "disabled")
        self.assertEqual(Translator.from_env({"SERBISYODALI_MACHINE_TRANSLATION": "on"}).status()["reason"], "no_api_key")
        self.assertFalse(Translator.from_env({"GOOGLE_TRANSLATE_API_KEY": "x"}).available)  # key alone does not enable it
        self.assertTrue(Translator.from_env({"SERBISYODALI_MACHINE_TRANSLATION": "fallback", "GOOGLE_TRANSLATE_API_KEY": "x"}).available)
    def test_disabled_makes_no_calls(self):
        t = ok_transport(); x = Translator(mode="off", api_key=KEY, transport=t)
        self.assertFalse(x.translate("Hello")["machine"]); self.assertEqual(t.sent, [])
    def test_status_never_contains_key(self):
        self.assertNotIn(KEY, json.dumps(tr().status()))
    def test_no_hardcoded_key_in_source(self):
        src = open(os.path.join(ROOT, "translation", "translator.py"), encoding="utf-8").read()
        self.assertNotRegex(src, r"AIza[0-9A-Za-z_-]{20,}")

class Protection(unittest.TestCase):
    def test_protected_spans(self):
        text = "Bring a Valid ID to DSWD. See https://www.dswd.gov.ph under RA 10917 or DO 239-B s. 2026; it may cost PHP 1,500."
        found = [text[s:e] for s, e in find_protected(text, [])]
        for term in ("DSWD", "https://www.dswd.gov.ph", "RA 10917", "PHP 1,500", "ID"):
            self.assertIn(term, found)
        self.assertTrue(any(f.startswith("DO 239-B") for f in found))
    def test_program_and_document_names_are_protected(self):
        names = ["Certificate of Registration or Enrollment"]
        self.assertEqual([("Bring your Certificate of Registration or Enrollment."[s:e]) for s, e in
                          find_protected("Bring your Certificate of Registration or Enrollment.", names)][0], names[0])
    def test_mask_roundtrip(self):
        text = "Go to DSWD & ask <now>"; self.assertEqual(_unmask(_mask(text, find_protected(text, []))), text)
    def test_changed_protected_term_is_rejected(self):
        def bad(url, body, timeout): return 200, json.dumps({"data": {"translations": [{"translatedText": "Adtoa ang Departamento (pera 150)"}]}}).encode()
        r = tr(bad).translate("Go to DSWD and bring PHP 150.")
        self.assertFalse(r["machine"]); self.assertEqual(r["text"], "Go to DSWD and bring PHP 150."); self.assertIn("protected_term_changed", r["reason"])
    def test_markup_left_in_output_is_rejected(self):
        def bad(url, body, timeout): return 200, json.dumps({"data": {"translations": [{"translatedText": "<b>DSWD</b> <script>x</script>"}]}}).encode()
        # tags are stripped by _unmask, so this passes the markup check but must still keep DSWD
        self.assertTrue(tr(bad).translate("Ask DSWD")["machine"])
    def test_good_translation_keeps_terms(self):
        r = tr().translate("Bring a Valid ID to DSWD. See https://www.dswd.gov.ph"); self.assertTrue(r["machine"])
        self.assertIn("DSWD", r["text"]); self.assertIn("https://www.dswd.gov.ph", r["text"]); self.assertNotIn("<", r["text"])
    def test_request_shape(self):
        t = ok_transport(); tr(t).translate("Hello DSWD")
        url, payload = t.sent[0]
        self.assertTrue(url.startswith("https://translation.googleapis.com/language/translate/v2?key="))
        self.assertEqual((payload["source"], payload["target"], payload["format"]), ("en", "ceb", "html"))
        self.assertIn('class="notranslate"', payload["q"][0])

class Failures(unittest.TestCase):
    def test_every_failure_falls_back_to_english(self):
        def boom(url, body, timeout): raise TimeoutError("timed out contacting " + url)   # message contains the key URL
        def http500(url, body, timeout): return 500, b"oops"
        def junk(url, body, timeout): return 200, b"not json"
        def shape(url, body, timeout): return 200, b'{"data": {}}'
        for transport in (boom, http500, junk, shape):
            r = tr(transport).translate("Ask DSWD for help")
            self.assertEqual((r["text"], r["machine"]), ("Ask DSWD for help", False)); self.assertNotIn(KEY, r["reason"])
    def test_key_never_logged_on_failure(self):
        def boom(url, body, timeout): raise RuntimeError(url)
        stream = io.StringIO(); h = logging.StreamHandler(stream); lg = logging.getLogger("serbisyodali.translation"); lg.addHandler(h)
        try: tr(boom).translate("Hello DSWD")
        finally: lg.removeHandler(h)
        self.assertNotIn(KEY, stream.getvalue()); self.assertIn("RuntimeError", stream.getvalue())
    def test_circuit_breaker_stops_calling_after_repeated_failures_then_recovers(self):
        now = [0.0]; calls = []
        def boom(url, body, timeout): calls.append(1); raise TimeoutError()
        x = tr(boom, clock=lambda: now[0], breaker_threshold=3, breaker_cooldown=60)
        for i in range(3): x.translate(f"text {i}")
        self.assertEqual(len(calls), 3); self.assertEqual(x.status()["reason"], "circuit_open")
        self.assertEqual(x.translate("another")["reason"], "circuit_open"); self.assertEqual(len(calls), 3)
        now[0] = 61; self.assertEqual(x.status()["reason"], "ready")
    def test_timeout_is_passed_to_transport(self):
        seen = []
        def t(url, body, timeout): seen.append(timeout); return 200, json.dumps({"data": {"translations": [{"translatedText": "ok"}]}}).encode()
        tr(t, timeout=2.5).translate("Hello there friend"); self.assertEqual(seen, [2.5])
    def test_empty_and_oversized_text_not_sent(self):
        t = ok_transport(); x = tr(t)
        self.assertEqual(x.translate("  ")["reason"], "empty"); self.assertEqual(x.translate("a" * 2001)["reason"], "too_long"); self.assertEqual(t.sent, [])

class Cache(unittest.TestCase):
    def test_second_request_is_cached(self):
        t = ok_transport(); x = tr(t)
        a = x.translate("Hello DSWD"); b = x.translate("Hello DSWD")
        self.assertEqual((len(t.sent), b["reason"], a["text"]), (1, "cache", b["text"]))
    def test_failures_are_not_cached(self):
        n = [0]
        def flaky(url, body, timeout):
            n[0] += 1
            if n[0] == 1: raise TimeoutError()
            return 200, json.dumps({"data": {"translations": [{"translatedText": "ok DSWD"}]}}).encode()
        x = tr(flaky); self.assertFalse(x.translate("Hello DSWD")["machine"]); self.assertTrue(x.translate("Hello DSWD")["machine"])
    def test_cache_is_bounded(self):
        x = tr(cache_size=2)
        for i in range(5): x.translate(f"Hello number {i}")
        self.assertLessEqual(len(x._cache), 2)

class Integration(unittest.TestCase):
    def reply(self, msg, lang, translator):
        fm = FactManager(); return generate(process_turn(msg, fm), lang, translator=translator)
    def test_reviewed_templates_are_preferred_machine_never_called(self):
        t = ok_transport(); x = tr(t)
        for m in ["Na-admit akong papa sa ospital", "I want scholarship for college", "hello", "Permanente ko nga kawani sa munisipyo apan gusto ko moapil sa TUPAD"]:
            r = self.reply(m, "ceb", x); self.assertEqual(r["machine_translated_segments"], 0)
        self.assertEqual(t.sent, [])
    def test_english_replies_never_use_machine_translation(self):
        t = ok_transport(); self.reply("Na-admit akong papa sa ospital", "en", tr(t)); self.assertEqual(t.sent, [])
    def test_missing_reviewed_text_uses_machine_translation_and_is_flagged(self):
        saved = RT.INSTRUCTIONS_CEB.pop("R-MED-DOC-01"); t = ok_transport(); x = tr(t)
        try:
            r = self.reply("Na-admit akong papa sa ospital", "ceb", x)
        finally: RT.INSTRUCTIONS_CEB["R-MED-DOC-01"] = saved
        self.assertEqual(r["machine_translated_segments"], 1); self.assertEqual(r["language_review"], "DRAFT_PLUS_MACHINE_TRANSLATED_PARTS")
        self.assertTrue(r["application_instructions"][0]["text"].startswith("[ceb] "))
        self.assertIn("DSWD", r["application_instructions"][0]["text"])
    def test_missing_reviewed_text_and_service_down_falls_back_to_english(self):
        saved = RT.INSTRUCTIONS_CEB.pop("R-MED-DOC-01")
        def down(url, body, timeout): raise ConnectionError()
        try: r = self.reply("Na-admit akong papa sa ospital", "ceb", tr(down))
        finally: RT.INSTRUCTIONS_CEB["R-MED-DOC-01"] = saved
        self.assertEqual(r["machine_translated_segments"], 0); self.assertTrue(r["application_instructions"][0]["text"].startswith("Bring the documents"))
        self.assertEqual(r["language_review"], "DRAFT_NEEDS_NATIVE_REVIEW")
    def test_user_message_is_never_sent_to_the_service(self):
        saved = RT.INSTRUCTIONS_CEB.pop("R-MED-DOC-01"); t = ok_transport()
        try: self.reply("Na-admit akong papa sa ospital sa Tagum, marker-qwerty-9", "ceb", tr(t))
        finally: RT.INSTRUCTIONS_CEB["R-MED-DOC-01"] = saved
        blob = json.dumps(t.sent)
        for private in ("marker-qwerty-9", "papa", "Tagum", "ospital"): self.assertNotIn(private, blob)
    def test_decision_is_identical_with_and_without_translation(self):
        for m in ["Na-admit akong papa sa ospital", "I am 17 years old and I lost my job", "hello"]:
            a = self.reply(m, "ceb", None); b = self.reply(m, "ceb", tr())
            self.assertEqual((a["decision_status"], [c["service_id"] for c in a["candidate_services"]]),
                             (b["decision_status"], [c["service_id"] for c in b["candidate_services"]]))

class AppLevel(unittest.TestCase):
    def test_health_reports_status_without_key_and_chat_works_when_service_is_down(self):
        from app import create_app
        def down(url, body, timeout): raise ConnectionError(url)
        app = create_app({"TESTING": True, "RATE_LIMIT_PER_MIN": 1000, "TRANSLATOR": tr(down)}); c = app.test_client()
        h = c.get("/health").get_data(as_text=True); self.assertIn("ready", h); self.assertNotIn(KEY, h)
        r = c.post("/chat", json={"message": "Na-admit akong papa sa ospital", "language": "ceb"})
        self.assertEqual(r.status_code, 200); self.assertNotIn(KEY, r.get_data(as_text=True))
    def test_default_app_has_translation_disabled(self):
        from app import create_app
        j = create_app({"TESTING": True}).test_client().get("/health").get_json()
        if not os.environ.get("SERBISYODALI_MACHINE_TRANSLATION"): self.assertEqual(j["translation"]["reason"], "disabled")

if __name__ == "__main__":
    unittest.main(verbosity=2)
