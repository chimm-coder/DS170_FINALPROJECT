"""Flask layer tests (no server needed). Run: python -m unittest evaluation.test_app -v"""
import io, json, logging, os, re, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app import create_app, SessionStore, RateLimiter

def client(**cfg):
    app = create_app({"TESTING": True, "RATE_LIMIT_PER_MIN": 1000, **cfg})
    return app, app.test_client()
def chat(c, message, **kw):
    return c.post("/chat", json={"message": message, **kw})

class Routes(unittest.TestCase):
    def setUp(self): self.app, self.c = client()
    def test_index(self):
        r = self.c.get("/"); self.assertEqual(r.status_code, 200); self.assertIn(b"SerbisyoDali", r.data)
    def test_health(self):
        j = self.c.get("/health").get_json()
        self.assertEqual((j["status"], j["services"]), ("ok", 8)); self.assertGreaterEqual(j["rules"], 40)
    def test_unknown_route_and_method_are_json(self):
        self.assertEqual(self.c.get("/nope").get_json()["error"]["code"], "not_found")
        self.assertEqual(self.c.get("/chat").status_code, 405)

class ChatContract(unittest.TestCase):
    def setUp(self): self.app, self.c = client()
    def test_required_fields_present(self):
        j = chat(self.c, "Na-admit akong papa sa ospital unya indigent mi", language="en").get_json()
        for k in ("text", "detected_intent", "candidate_services", "decision_status", "missing_information", "explanation",
                  "required_documents", "application_instructions", "official_sources", "preferred_language", "session_id",
                  "questions", "disclaimer", "language"):
            self.assertIn(k, j, k)
        self.assertEqual(j["decision_status"], "POTENTIAL_MATCH")
        self.assertEqual(j["candidate_services"][0]["service_id"], "DSWD_AICS_MED")
        self.assertTrue(j["required_documents"][0]["documents"]); self.assertTrue(j["official_sources"])
    def test_all_five_statuses_reachable_over_http(self):
        seen = {chat(self.c, m).get_json()["decision_status"] for m in
                ["Na-admit akong papa sa ospital", "I want scholarship for college", "I am 17 years old and I lost my job",
                 "How do I renew my passport", "asdfghjkl 123456789 ???"]}
        self.assertEqual(seen, {"POTENTIAL_MATCH", "NEEDS_CLARIFICATION", "NOT_MATCHED_BASED_ON_STATED_RULES", "UNSUPPORTED", "UNINTELLIGIBLE"})
    def test_language_selection(self):
        en = chat(self.c, "hello", language="en").get_json(); ceb = chat(self.c, "hello", language="ceb").get_json()
        self.assertEqual((en["preferred_language"], ceb["preferred_language"]), ("en", "ceb")); self.assertNotEqual(en["text"], ceb["text"])
        self.assertEqual(chat(self.c, "hello").get_json()["language"], "en")   # default
    def test_unicode_roundtrip(self):
        r = chat(self.c, "Gusto ko ug tabang sa lungon — salamat 🙏", language="ceb"); self.assertEqual(r.status_code, 200)
    def test_no_internal_trace_or_evidence_leaks(self):
        raw = chat(self.c, "Na-admit akong papa sa ospital").get_data(as_text=True)
        for bad in ("\"trace\"", "facts_used", "evidence", "previous_evidence"): self.assertNotIn(bad, raw)

class Sessions(unittest.TestCase):
    def setUp(self): self.app, self.c = client()
    def test_follow_up_uses_session(self):
        a = chat(self.c, "I want scholarship for college").get_json()
        self.assertEqual(a["decision_status"], "NEEDS_CLARIFICATION"); self.assertTrue(a["new_session"])
        b = chat(self.c, "oo", session_id=a["session_id"], language="ceb").get_json()
        self.assertEqual((b["decision_status"], b["session_id"], b["new_session"], b["language"]), ("POTENTIAL_MATCH", a["session_id"], False, "ceb"))
    def test_without_session_id_follow_up_does_not_carry_over(self):
        chat(self.c, "I want scholarship for college"); b = chat(self.c, "oo").get_json()
        self.assertNotEqual(b["decision_status"], "POTENTIAL_MATCH")
    def test_sessions_are_isolated(self):
        a = chat(self.c, "I lost my job and I am 17 years old").get_json()
        b = chat(self.c, "I lost my job").get_json()
        self.assertEqual(a["decision_status"], "NOT_MATCHED_BASED_ON_STATED_RULES"); self.assertEqual(b["decision_status"], "NEEDS_CLARIFICATION")
        self.assertNotEqual(a["session_id"], b["session_id"])
    def test_language_can_change_each_turn(self):
        a = chat(self.c, "I want scholarship for college", language="en").get_json()
        b = chat(self.c, "oo", session_id=a["session_id"], language="ceb").get_json()
        self.assertEqual((a["language"], b["language"]), ("en", "ceb"))
    def test_malformed_session_id_starts_fresh(self):
        j = chat(self.c, "hello", session_id="../../etc/passwd").get_json(); self.assertTrue(re.fullmatch(r"[0-9a-f]{32}", j["session_id"]))
    def test_reset_forgets(self):
        a = chat(self.c, "I want scholarship for college").get_json()
        self.assertTrue(self.c.post("/reset", json={"session_id": a["session_id"]}).get_json()["had_session"])
        self.assertTrue(chat(self.c, "oo", session_id=a["session_id"]).get_json()["new_session"])
    def test_ttl_expiry_and_cap(self):
        t = [0.0]; s = SessionStore(ttl_seconds=10, max_sessions=3, clock=lambda: t[0])
        sid, _ = s.get(None); t[0] = 11; self.assertNotEqual(s.get(sid)[0], sid)
        ids = []
        for i in range(5): t[0] += 1; ids.append(s.get(None)[0])
        self.assertLessEqual(len(s), 3)
        self.assertNotEqual(s.get(ids[0])[0], ids[0])      # oldest was evicted, so asking for it starts fresh
        t[0] += 1; newest = s.get(None)[0]; self.assertEqual(s.get(newest)[0], newest)   # recent ones are kept
    def test_conflict_over_http(self):
        a = chat(self.c, "I lost my job and I am 17 years old").get_json()
        b = chat(self.c, "sorry, I am 25 years old", session_id=a["session_id"]).get_json()
        self.assertEqual(b["decision_status"], "POTENTIAL_MATCH"); self.assertIn("latest", b["text"])

class Validation(unittest.TestCase):
    def setUp(self): self.app, self.c = client()
    def code(self, resp): return resp.get_json()["error"]["code"]
    def test_bad_inputs(self):
        self.assertEqual(self.code(self.c.post("/chat", data="not json", content_type="text/plain")), "bad_request")
        self.assertEqual(self.code(self.c.post("/chat", json=["x"])), "bad_request")
        self.assertEqual(self.code(chat(self.c, 123)), "bad_request")
        self.assertEqual(self.code(chat(self.c, "   \n ")), "empty_message")
        self.assertEqual(self.code(chat(self.c, "hello", language="tl")), "bad_language")
        self.assertEqual(self.code(chat(self.c, "hello", session_id=5)), "bad_request")
        self.assertEqual(self.code(self.c.post("/chat", json={})), "bad_request")
    def test_length_limit(self):
        self.assertEqual(self.code(chat(self.c, "a" * 1001)), "message_too_long"); self.assertEqual(chat(self.c, "ospital " * 100).status_code, 200)
    def test_oversized_body(self):
        self.assertEqual(self.c.post("/chat", data=b"x" * 20000, content_type="application/json").status_code, 413)
    def test_control_characters_are_stripped(self):
        self.assertEqual(chat(self.c, "na-admit\x00 akong papa sa\x07 ospital").get_json()["decision_status"], "POTENTIAL_MATCH")
    def test_errors_are_json_without_stack_traces(self):
        r = chat(self.c, "hello", language="zz"); self.assertNotIn("Traceback", r.get_data(as_text=True))
    def test_rate_limit_cannot_be_bypassed_with_forged_header(self):
        app, c = client(RATE_LIMIT_PER_MIN=2)
        codes = [c.post("/chat", json={"message": "hello"}, headers={"X-Forwarded-For": f"10.0.0.{i}"}).status_code for i in range(4)]
        self.assertEqual(codes, [200, 200, 429, 429])
    def test_rate_limit(self):
        app, c = client(RATE_LIMIT_PER_MIN=3)
        codes = [chat(c, "hello").status_code for _ in range(5)]; self.assertEqual(codes, [200, 200, 200, 429, 429])

class Hardening(unittest.TestCase):
    def setUp(self): self.app, self.c = client()
    def test_security_headers(self):
        h = self.c.get("/").headers
        self.assertEqual(h["X-Content-Type-Options"], "nosniff"); self.assertEqual(h["X-Frame-Options"], "DENY")
        self.assertIn("default-src 'self'", h["Content-Security-Policy"]); self.assertEqual(self.c.get("/health").headers["Cache-Control"], "no-store")
    def test_internal_error_hides_details(self):
        import app as appmod
        orig = appmod.process_turn
        appmod.process_turn = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("secret internal detail"))
        try:
            r = chat(self.c, "hello"); self.assertEqual(r.status_code, 500); self.assertNotIn("secret", r.get_data(as_text=True))
        finally: appmod.process_turn = orig
    def test_message_text_is_never_logged(self):
        stream = io.StringIO(); h = logging.StreamHandler(stream); lg = logging.getLogger("serbisyodali"); lg.addHandler(h); lg.setLevel(logging.INFO)
        try:
            chat(self.c, "Na-admit akong papa sa ospital sa Tagum unique-marker-xyz")
            out = stream.getvalue(); self.assertIn("chat session=", out); self.assertNotIn("unique-marker-xyz", out); self.assertNotIn("papa", out)
        finally: lg.removeHandler(h)
    def test_no_secrets_shipped_to_browser(self):
        for base in ("templates", "static"):
            for root, _, files in os.walk(os.path.join(ROOT, base)):
                for f in files:
                    if f.endswith((".html", ".js", ".css")):
                        txt = open(os.path.join(root, f), encoding="utf-8").read()
                        self.assertNotRegex(txt, r"AIza[0-9A-Za-z_-]{20,}|GOOGLE_TRANSLATE|api[_-]?key\s*[:=]", f)
    def test_env_example_has_no_real_key(self):
        txt = open(os.path.join(ROOT, ".env.example"), encoding="utf-8").read()
        self.assertIn("GOOGLE_TRANSLATE_API_KEY=\n", txt)

if __name__ == "__main__":
    unittest.main(verbosity=2)
