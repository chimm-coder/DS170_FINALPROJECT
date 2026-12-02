# SerbisyoDali

A multilingual (English / Bisaya), rule-based assistance navigator for people in Mindanao. It helps a person find out which of **eight** government assistance programs may fit their situation, what to ask the agency, and which documents are commonly needed.

SerbisyoDali gives information only. It does **not** decide eligibility, approve anything, or guarantee assistance. The agency decides after it assesses an application.

Programs covered: DSWD AICS (Medical, Burial, Transportation), DOLE TUPAD, DSWD Sustainable Livelihood Program - Seed Capital Fund, CHED Tulong Dunong Program, DOLE SPES, DA Rice Farmers Financial Assistance (RFFA).

> **Project status: all eight phases are done.** The system runs, the tests pass, and the limitations are written down in [`docs/LIMITATIONS_AND_OPEN_QUESTIONS.md`](docs/LIMITATIONS_AND_OPEN_QUESTIONS.md). It is **not** ready for public release: several policy rules are provisional, the Bisaya text is an unreviewed draft, accuracy has only been measured on small author-written sets, and nobody outside the team has tested it.

## Requirements
Python 3.10 or newer (developed on 3.12), on macOS or Windows. No database and no API keys are needed.

## Install

**macOS / Linux**
```bash
cd SerbisyoDali
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell)**
```powershell
cd SerbisyoDali
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first, or use `.venv\Scripts\activate.bat` in Command Prompt.

Optional: copy `.env.example` to `.env` to change limits. Every setting has a default.

## Run
```bash
python app.py
```
Open http://127.0.0.1:5000/ for the website, or http://127.0.0.1:5000/health to check that it is running. Equivalent: `python -m flask --app app run`.
(Installation and both start commands were verified on Linux in a clean environment. They have not yet been run on macOS or Windows.)

## API

### `POST /chat`
```json
{"message": "Na-admit akong papa sa ospital", "language": "ceb", "session_id": "<from previous reply>"}
```
- `message` required, up to 1000 characters. English, Bisaya or mixed.
- `language` optional, `"en"` (default) or `"ceb"`. This is the **reply** language only; the person may write in any language, and may change `language` on any turn.
- `choice` optional. A `service_id` taken from a previous reply's `choices`; used when the person clicks one of several offered programs.
- `session_id` optional. Send back the value from the previous reply so follow-ups like "oo" or "18" are understood. Without it, each message starts a new conversation.

The reply includes: `text`, `decision_status`, `response_kind`, `detected_intent`, `candidate_services`, `choices` (when several programs may apply), `questions` (at most two), `missing_information`, `explanation`, `cautions`, `required_documents`, `application_instructions`, `official_sources` (government sources only), `offices`, `disclaimer`, `preferred_language`, `language_review`, `understood_facts`, `session_id`, `turn`.

`decision_status` is always one of `POTENTIAL_MATCH`, `NEEDS_CLARIFICATION`, `NOT_MATCHED_BASED_ON_STATED_RULES`, `UNSUPPORTED`, `UNINTELLIGIBLE`. Errors return `{"error": {"code", "message"}}` with status 400, 413, 429 or 500.

### Other routes
- `GET /health` - status plus counts of loaded services, rules and sources.
- `POST /reset` with `{"session_id": "..."}` - forget a conversation.
- `GET /` - the website (chat, language selector, program list, disclaimer).

## How it works
```
message -> nlp/preprocessing + intent_classifier + attribute_extractor        (Partner 1, unchanged logic)
        -> inference/fact_manager     TRUE / FALSE / UNKNOWN facts, negation, ages, hectares, contradictions
        -> inference/rule_engine      custom engine over data/rules.json (47 rules)
        -> inference/decision_handler five application statuses, "which concern first"
        -> response/response_generator + response_templates   English / Bisaya
```
- Missing information never counts as "no": it produces a question.
- Facts and rules decide the result. There are no hardcoded answers for test cases.
- Program names, document names, acronyms and links are not translated.

## Website
`templates/index.html`, `static/css/style.css`, `static/js/chat.js`. Features: branded header and navigation, English / Bisaya selector (kept in the browser and used for every reply), clickable suggested questions, service cards, Yes/No answer buttons, collapsible document lists, application instructions, official links, a visible disclaimer, and a footer. Notes:
- Layout is plain CSS with no framework, so the page stays usable if the font or icon CDNs are blocked (icons and fonts degrade gracefully). Fonts: Google Fonts (Public Sans, Source Serif 4). Icons: Lucide, pinned to 0.469.0 via jsDelivr (that version and every icon used were checked in the npm package).
- Server text is inserted as plain text, never parsed as markup. There are no inline scripts or styles, so the page works under its content-security policy.
- The browser stores only the language choice (localStorage) and the session id (sessionStorage, cleared when the tab closes). Messages are not stored.

## Machine translation (optional)
Off by default. Every system message already has a reviewed-style Bisaya version, so translation is only a **fallback** for text that has none. It uses Google Cloud Translation Basic (v2, code `ceb`), an external neural service, not a model trained by this project.
```
SERBISYODALI_MACHINE_TRANSLATION=fallback     # in .env
GOOGLE_TRANSLATE_API_KEY=<your key>           # server-side only, never sent to the browser
python -m translation.translator --check      # live test with your credentials
```
Only final reply text is sent, never the person's message, facts or session. Program names, document names, acronyms, URLs, amounts and legal citations are protected and checked in the output; if any changed, the machine text is discarded. There is a timeout, a cache, and a circuit breaker; any failure falls back to the reviewed or English text. `/health` shows the status without the key. **The live Google call has not been tested** (no credentials were available); everything else is tested with a mocked service.

## Privacy
Conversations live in server memory only, under a random session id, and are dropped after 30 minutes without activity (`SERBISYODALI_SESSION_TTL_MIN`). Nothing is stored on disk. Message text is never written to logs. No credentials are sent to the browser.

## Tests and checks
```bash
python -m unittest evaluation.test_inference evaluation.test_response evaluation.test_app evaluation.test_translation evaluation.test_ui evaluation.test_location_office
python evaluation/validate_rules.py       # structure and policy guards on the rule base
python evaluation/evaluate_nlp.py         # Partner 1's NLP benchmark (original labels)
python evaluation/evaluate_rules.py       # rule engine vs corrected labels
python evaluation/evaluate_decisions.py   # end-to-end decisions vs corrected labels
python evaluation/evaluate_system.py      # full evaluation: writes evaluation/results/system_eval.md and .json
```
Optional, need Node (`npm install jsdom puppeteer-core @sparticuz/chromium lucide@0.469.0` in any folder, server running):
`NODE_PATH=<folder>/node_modules node evaluation/ui_smoke.js` (behaviour of the real `chat.js` in a simulated browser) and `node evaluation/screenshots.js` (regenerates `docs/screenshots/`).

## Evaluation results (last run, Linux, Python 3.12)
- **217 unit tests pass** (145 original + 72 for location and office guidance, see `docs/LOCATION_OFFICE_SAMPLES.md`). 19 of 19 simulated-browser checks pass. The rule-base validator passes.
- **Rule engine on fact tables, no NLP involved:** 39/39.
- **Multi-turn scenarios** (follow-ups, corrections, contradictions, noise in the middle): 9/9.
- **Reply language** (every case rendered in English and Bisaya, decision unchanged, names and links identical): 74/74. **Translation failure or no credentials:** 4/4 (mocked service only; the live Google call is untested).
- **Held-out set (44 cases written before the first run):** first run **28/44 fully correct, status accuracy 65.9%**. After I fixed the bugs and vocabulary gaps it revealed: 43/44, status 97.7%. The second figure is **not independent**, because the failures guided the fixes. First-run results are kept in `evaluation/frozen_results/`.
- **Original 30 cases: 30/30 on every script.** These labels were written alongside the rules, so this shows nothing regressed, not that accuracy is 100%.
- **Keyword baseline** (same sets): on the held-out set before fixes, status accuracy 65.9% vs 54.5%; see the limitations document for the full table.

Both case sets were written by the developer who built the rules. Treat all of this as a development check, not a benchmark.

## Screenshots
Real captures of the running site (headless Chromium, Linux; web fonts could not load in that environment, so fallback fonts appear):

| | |
|---|---|
| ![Desktop home](docs/screenshots/01-desktop-home-english.png) | ![Potential match](docs/screenshots/02-desktop-potential-match.png) |
| ![Several concerns](docs/screenshots/03-desktop-several-concerns.png) | ![Mobile home](docs/screenshots/04-mobile-home-english.png) |
| ![Mobile Bisaya question](docs/screenshots/05-mobile-bisaya-clarification.png) | ![Mobile Bisaya match](docs/screenshots/06-mobile-bisaya-potential-match.png) |

## Project layout
```
app.py                  Flask app (routes, sessions, validation)
data/                   services, attributes, rules, sources, test cases (original + corrected), training data
nlp/                    Partner 1 modules
inference/              fact_manager, rule_engine, decision_handler
response/               response_generator, response_templates
translation/            optional Google Cloud Translation fallback
evaluation/             validators, unit tests, evaluation scripts, results/
templates/, static/     website
docs/                   integration inventory, policy validation report, limitations, screenshots
```

## Known limitations (summary)
Full list: [`docs/LIMITATIONS_AND_OPEN_QUESTIONS.md`](docs/LIMITATIONS_AND_OPEN_QUESTIONS.md). The ones that matter most:
- **Policy rules are partly provisional.** 17 of 47 rules rest on secondary sources and 3 on the supplied file only. TUPAD's government-employee exclusion and CHED TDP's other-scholarship exclusion are shown as cautions, not rejections, until the 2026 circulars are read ([`docs/POLICY_VALIDATION_REPORT.md`](docs/POLICY_VALIDATION_REPORT.md)).
- **Bisaya text is a draft** and needs review by a native speaker. Every reply reports `language_review`.
- **Accuracy is only measured on small author-written sets.** No real user or agency staff member has tested it.
- **Recognition is keyword-based.** Unfamiliar wording falls back to asking what the person needs.
- **Office contact data is unverified**; numbers that look like placeholders are withheld.
- **Sessions are in memory** (a restart ends conversations); the built-in server is for development only.
- **Not tested on Windows, macOS, a physical phone, or with a screen reader.**
