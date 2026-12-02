"""Static checks on the interface files. Run: python -m unittest evaluation.test_ui -v"""
import os, re, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app import create_app
rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()

class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = create_app({"TESTING": True}).test_client().get("/").get_data(as_text=True)
        cls.js, cls.css = rd("static", "js", "chat.js"), rd("static", "css", "style.css")
    def test_required_sections_present(self):
        for needle in ('class="site-header"', 'role="note"', 'name="lang"', 'id="log"', 'id="suggest"', 'id="msg"', 'id="send"',
                       'id="how"', 'id="programs"', "<footer", 'id="restart"', 'class="skip"'):
            self.assertIn(needle, self.html, needle)
    def test_disclaimer_visible_in_both_languages(self):
        self.assertIn("does not decide eligibility", self.html); self.assertIn("Dili kini mohukom sa eligibility", self.html)
    def test_all_eight_programs_listed_from_the_backend(self):
        self.assertEqual(self.html.count('<li><i data-lucide='), 8)
        for name in ("Medical", "Burial", "Transportation", "TUPAD", "Seed Capital Fund", "Tulong Dunong", "Special Program for Employment", "Rice Farmers"):
            self.assertIn(name, self.html, name)
    def test_csp_compatible_no_inline_code(self):
        self.assertNotRegex(self.html, r"<script(?![^>]*\bsrc=)[^>]*>\s*\S")        # no inline script bodies
        self.assertNotRegex(self.html, r"\son(?:click|load|error|submit|change)\s*=")  # no inline handlers
        self.assertNotRegex(self.html, r"<style")                                     # no inline style blocks
        self.assertNotRegex(self.html, r'style="')
    def test_only_allowed_external_hosts(self):
        hosts = set(re.findall(r"https?://([^/\"'\s)]+)", self.html + self.css))
        self.assertLessEqual(hosts, {"fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net"})
    def test_external_scripts_are_version_pinned(self):
        for src in re.findall(r'<script[^>]+src="(https://[^"]+)"', self.html): self.assertRegex(src, r"@\d+\.\d+\.\d+")
    def test_every_id_used_by_js_exists(self):
        for i in re.findall(r'\$\("([a-z-]+)"\)', self.js): self.assertIn(f'id="{i}"', self.html, i)
    def test_js_never_uses_innerhtml_or_eval(self):
        self.assertNotRegex(self.js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function")
    def test_js_has_no_secrets_and_only_calls_own_endpoints(self):
        self.assertNotRegex(self.js, r"api[_-]?key|AIza|translate\.googleapis|GOOGLE")
        self.assertEqual(sorted(set(re.findall(r'fetch\("(/[a-z]+)"', self.js))), ["/chat", "/reset"])
    def test_static_text_exists_in_both_languages(self):
        pairs = re.findall(r'data-en="([^"]*)"[^>]*?data-ceb="([^"]*)"', self.html)
        self.assertGreater(len(pairs), 15); self.assertTrue(all(en and ceb for en, ceb in pairs))
        self.assertEqual(sorted(re.findall(r"\b(\w+): \"", re.search(r"en: \{(.*?)\n    \},\n    ceb", self.js, re.S).group(1)))[:3],
                         sorted(re.findall(r"\b(\w+): \"", re.search(r"ceb: \{(.*?)\n    \}\n  \};", self.js, re.S).group(1)))[:3])
    def test_accessibility_basics(self):
        for needle in ('lang="en"', 'aria-live="polite"', 'role="log"', "<label", "viewport"): self.assertIn(needle, self.html + self.js)
        self.assertIn("prefers-reduced-motion", self.css); self.assertIn(":focus-visible", self.css)
        self.assertRegex(self.css, r"font-size:\s*16px")   # inputs at 16px avoid iOS zoom
    def test_palette_from_the_brief_is_used(self):
        for token in ("--forest", "--sage", "--paper", "--gold", "--ink"): self.assertIn(token, self.css)
        self.assertNotRegex(self.css, r"gradient|backdrop-filter|blur\(|box-shadow:[^;]*0 0 \d+px")   # none of the avoided effects
    def test_layout_does_not_depend_on_cdn(self):
        self.assertNotIn("bootstrap", self.html.lower())    # own CSS; works if CDNs are blocked
        self.assertRegex(self.css, r'--font:[^;]*system-ui'); self.assertRegex(self.css, r'--serif:[^;]*Georgia')
    def test_session_storage_holds_only_the_session_id_and_language(self):
        keys = set(re.findall(r'(?:local|session)\.(?:get|set|del)\("([^"]+)"', self.js)); self.assertEqual(keys, {"sd.lang", "sd.sid"})

class ChoiceEndpoint(unittest.TestCase):
    def test_clicked_choice_selects_that_program(self):
        c = create_app({"TESTING": True, "RATE_LIMIT_PER_MIN": 1000}).test_client()
        a = c.post("/chat", json={"message": "Kailangan nako ug kwarta kay nasakit akong anak unya nawad-an sab ko ug trabaho sa tindahan."}).get_json()
        self.assertEqual(a["response_kind"], "multi_choice")
        b = c.post("/chat", json={"message": a["choices"][1]["service_name"], "choice": a["choices"][1]["service_id"], "session_id": a["session_id"]}).get_json()
        self.assertEqual(b["candidate_services"][0]["service_id"], a["choices"][1]["service_id"]); self.assertNotEqual(b["response_kind"], "multi_choice")
    def test_choice_not_offered_is_ignored(self):
        c = create_app({"TESTING": True}).test_client()
        a = c.post("/chat", json={"message": "Na-admit akong papa sa ospital"}).get_json()
        b = c.post("/chat", json={"message": "hello", "choice": "DA_RFFA", "session_id": a["session_id"]}).get_json()
        self.assertNotIn("DA_RFFA", [x["service_id"] for x in b["candidate_services"]])
    def test_questions_carry_answer_type(self):
        c = create_app({"TESTING": True}).test_client()
        q = c.post("/chat", json={"message": "I want scholarship for college"}).get_json()["questions"][0]
        self.assertEqual((q["question_id"], q["answer_type"]), ("Q_ENROLLED", "bool"))

if __name__ == "__main__":
    unittest.main(verbosity=2)
