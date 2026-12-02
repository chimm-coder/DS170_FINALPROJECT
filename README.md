# SerbisyoDali

SerbisyoDali is a multilingual (English and Bisaya) assistance navigator for people in Mindanao. It helps users identify which of eight government assistance programs may fit their situation, understand what to ask the agency, and learn which documents are commonly required.

SerbisyoDali provides information only. It does not determine eligibility, approve applications, or guarantee assistance. The concerned government agency makes the final assessment.

## Programs Covered

- DSWD Assistance to Individuals in Crisis Situations (AICS): Medical, Burial, and Transportation
- DOLE Tulong Panghanapbuhay sa Ating Disadvantaged/Displaced Workers (TUPAD)
- DSWD Sustainable Livelihood Program (SLP) – Seed Capital Fund
- CHED Tulong Dunong Program (TDP)
- DOLE Special Program for Employment of Students (SPES)
- DA Rice Farmers Financial Assistance (RFFA)

## Requirements

- Python 3.10 or newer
- macOS, Linux, or Windows
- No database or API key is required for the basic application

## Installation

**macOS / Linux**

```bash
cd DS170_FINALPROJECT
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
cd DS170_FINALPROJECT
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks virtual-environment activation, run:

```powershell
Set-ExecutionPolicy -Scope Process RemoteSigned
```

Then activate the environment again.

## Run the Application

```bash
python app.py
```

Open the following address in your browser:

- Website: http://127.0.0.1:5000/
- Health check: http://127.0.0.1:5000/health

## How to Use

1. Open the website.
2. Choose English or Bisaya.
3. Enter your concern in the chat box. You may also select one of the suggested questions.
4. Answer any follow-up questions so the system can better understand your situation.
5. Review the possible assistance programs, reminders, required documents, and application guidance.
6. Contact or visit the appropriate government office to confirm current requirements and application procedures.

## API

### `POST /chat`

Example request:

```json
{
  "message": "Na-admit akong papa sa ospital",
  "language": "ceb",
  "session_id": "optional-session-id"
}
```

**Parameters:**

- `message` (required): The user's message. Maximum of 1,000 characters.
- `language` (optional): Reply language — `en` for English or `ceb` for Bisaya. Defaults to `en`.
- `choice` (optional): A `service_id` from a previous response, used when selecting one of the suggested programs.
- `session_id` (optional): The session ID returned by the previous response. Include it to continue a conversation.

**Response:**

**Response:**

The response returns the chatbot's generated reply (`text`), decision status (`decision_status`), identified assistance programs (`candidate_services`), follow-up questions (`questions`), missing information (`missing_information`), required documents (`required_documents`), application instructions (`application_instructions`), official references (`official_sources`), and disclaimer (`disclaimer`). It also includes the conversation's `session_id` for continuing the interaction.

Possible `decision_status` values:

- `POTENTIAL_MATCH`
- `NEEDS_CLARIFICATION`
- `NOT_MATCHED_BASED_ON_STATED_RULES`
- `UNSUPPORTED`
- `UNINTELLIGIBLE`

### Other Routes

- `GET /health` – Checks the application status and loaded data.
- `POST /reset` – Resets a conversation using its `session_id`.
- `GET /` – Opens the website.

## How It Works

The system processes a user's message, identifies relevant information, and applies rules to determine which assistance programs may be relevant.

- Missing information is treated as unknown, not as a negative answer. The system asks follow-up questions when needed.
- Program recommendations are based on the facts provided and the rules in the project's data files.
- The system provides guidance only. Government agencies determine actual eligibility and approval.
- Program names, document names, acronyms, and official links are kept in their original form.

## Languages

The interface supports English and Bisaya. Users can select their preferred reply language on the website.

An optional Google Cloud Translation fallback is available for text that does not have a prepared Bisaya version. It is disabled by default and requires Google Cloud Translation credentials. The basic application does not require this feature.

## Privacy

Conversation data is held temporarily in server memory
and is removed after 30 minutes of inactivity. Messages
are not stored on disk or written to application logs.
The browser stores the selected language and a temporary
session ID.

## Running Tests

Run the automated tests from the project directory:

```bash
python -m unittest evaluation.test_inference evaluation.test_response evaluation.test_app evaluation.test_translation evaluation.test_ui evaluation.test_location_office
```

Additional validation and evaluation scripts are available in the `evaluation/` directory.

## Project Structure

```text
DS170_FINALPROJECT/
├── app.py
├── requirements.txt
├── README.md
│
├── data/
│   ├── attributes.json
│   ├── heldout_cases.json
│   ├── rules.json
│   ├── services.json
│   ├── sources.json
│   ├── test_cases.json
│   ├── test_cases_corrected.json
│   └── training_data.csv
│
├── evaluation/
│   ├── __init__.py
│   ├── baseline.py
│   ├── evaluate_decisions.py
│   ├── evaluate_nlp.py
│   ├── evaluate_rules.py
│   ├── evaluate_system.py
│   ├── generate_location_samples.py
│   ├── screenshots.js
│   ├── test_app.py
│   ├── test_inference.py
│   ├── test_location_office.py
│   ├── test_response.py
│   ├── test_translation.py
│   ├── test_ui.py
│   ├── ui_smoke.js
│   ├── validate_rules.py
│   ├── frozen_results/
│   └── results/
│
├── inference/
│   ├── __init__.py
│   ├── decision_handler.py
│   ├── fact_manager.py
│   ├── office_guidance.py
│   └── rule_engine.py
│
├── nlp/
│   ├── __init__.py
│   ├── attribute_extractor.py
│   ├── intent_classifier.py
│   ├── nlp_eval.py
│   └── preprocessing.py
│
├── response/
│   ├── __init__.py
│   ├── response_generator.py
│   └── response_templates.py
│
├── static/
│
├── templates/
│   └── index.html
│
├── translation/
│   ├── __init__.py
│   └── translator.py
│
└── PDF REPORTS/
    ├── AI_Use_Declaration.pdf
    ├── Contribution_Log.pdf
    └── Short_Report.pdf
```



## Disclaimer

SerbisyoDali is an academic project and an information-support tool. Its results are not an official determination of eligibility. Program guidelines, funding availability, required documents, and application procedures may change. Always verify information with the responsible government agency or its official channels.
