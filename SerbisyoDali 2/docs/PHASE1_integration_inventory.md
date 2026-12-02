# SerbisyoDali – Phase 1: Integration Inventory & Findings

## 1. Files received and where they now live

| File | Purpose | Status | Used by |
|---|---|---|---|
| `services.json` → `data/` | 8 services: mandatory conditions, disqualifiers, documents, procedure, regional offices | Present. **Needs correction** (see §3) | rule base, decision handler, response generator |
| `attributes.json` → `data/` | Keyword dictionary for 15 attributes + region routing | Present. 4 rule attributes have no extractor definition | `attribute_extractor` |
| `training_data.csv` → `data/` | 49 labelled utterances (intent, category, language) | Present but **not used by any module**. Classifier is rule-based | baseline / future training only |
| `test_cases.json` → `data/` | 30 benchmark cases | Present. Several expected outcomes conflict with policy (see §4). Original kept untouched | evaluation scripts |
| `preprocessing.py` → `nlp/` | Normalise, expand Cebuano clitics, tokenise | Working, unchanged | classifier, extractor |
| `intent_classifier.py` → `nlp/` | Rule-based intent + category + out-of-scope + noise detection | Working; import line made package-safe only | `/chat` |
| `attribute_extractor.py` → `nlp/` | Keyword → facts, plus region detection | Working; import and data-path lines made package-safe only | fact manager |
| `nlp_eval.py` → `evaluation/evaluate_nlp.py` | Intent/category accuracy and macro-F1 | Working; paths made package-safe only | evaluation |
| `part1_notes.pdf` | Partner 1 screenshots and one note about missing contact fields | Read | contact handling |

**Not supplied** (needed for Part A items 2–3): the existing Flask MVP, the project proposal, the final project brief, and any `sources.json`. I have not assumed their contents. The source registry will be built from official documents I verify myself.

**Verified:** after the path patches, `evaluation/evaluate_nlp.py` reproduces Partner 1's result (intent 30/30, category 30/30, macro-F1 1.0000). Caveat: that benchmark is the same set the keyword lists were written against, so 100% is not evidence of generalisation.

## 2. Integration contract

- `classify_intent_and_category(text)` → `{intent, category, confidence, matched_rules}`. Intents: INQUIRE_ASSISTANCE, CHECK_REQUIREMENTS, LOCATE_OFFICE, GREETING, OUT_OF_SCOPE, UNINTELLIGIBLE. Categories: MEDICAL, BURIAL, LIVELIHOOD, EDUCATIONAL, SOCIAL, AMBIGUOUS_MULTI_NEED, NONE, UNSUPPORTED, UNKNOWN.
- `extract_attributes_and_facts(text)` → `{facts: {attr: True}, user_region, matched_keywords}`.
  The extractor **only ever emits True**. It has no False and no negation. Three-valued logic must therefore be created in the fact manager, which also needs its own negation and numeric-age handling (see §5).
- Contact fields: use `.get()` with fallback. Not every office has `mobile_or_sms`, `landline` or `email`.

## 3. Problems found in the supplied data

1. **Policy-wrong mandatory conditions** in `services.json`: `is_indigent` is mandatory for all three AICS services and SLP; `is_indigent_or_low_income` for CHED TDP; `parents_combined_income_below_poverty_threshold` for SPES.
2. **Policy-wrong disqualifiers**: `is_currently_beneficiary_of_4Ps` for TUPAD (no supporting rule found).
3. **Attributes referenced but never defined** in `attributes.json`: `is_indigent_or_low_income`, `parents_combined_income_below_poverty_threshold`, `has_unliquidated_previous_SLP_grant`, `non_rice_farmer`. These can never become TRUE, so those conditions are always UNKNOWN.
4. **Likely wrong citations**: AICS is cited as "MC 16 s. 2023"; sources I found describe MC 16 s. 2022 as amended by MC 6 s. 2023. CHED TDP is cited as "JMC 01 s. 2024"; the brief and my search point to UniFAST MC 02 s. 2026 (effective AY 2026-27). TUPAD is cited as DO 239 s. 2023; DOLE has since issued DO 239-B s. 2026.
5. **Suspicious contact data**: BARMM landline `(064) 421-1234` appears in four services and looks like a placeholder. It must not be shown to users until verified.
6. **Inconsistent contact data for the same office** across services (Region X landline and BARMM landline present in some services, absent in others).
7. Typo in `attributes.json`: `"agusan del del sur"`; `" stranded "` has padding spaces.
8. TC_05, TC_20 style inputs: "ubos ra kita" alone sets `is_indigent`, which is acceptable as a *stated* fact, but "unemployed" is also mapped to `is_displaced_or_underemployed`, which will be treated as TRUE for TUPAD. The brief says an unemployed person is not automatically a disadvantaged worker. This will be handled in the rule (needs corroboration or CLARIFICATION), not by editing Partner 1's keywords.

## 4. Policy findings from searches (this session)

| Topic | What the sources say | Consequence for rules |
|---|---|---|
| AICS | DSWD pages say a social worker's assessment is the basis for assistance; barangay certificate of residency, indigency, or "in need of assistance" is stated as "may be required". Target clients are "indigent, marginalized, vulnerable/disadvantaged or otherwise in crisis" | Indigency is **not** a universal mandatory condition. Certificate is a DOCUMENT rule with `may be required` wording |
| TUPAD | Reported DO 239 s. 2023 text: qualified beneficiaries are disadvantaged workers 18+, "except for government employees"; COA findings cite government employees as violations. DO 239-B s. 2026 amends it and widens coverage. I could not retrieve the 2026 text | Government-employee restriction is **PROVISIONAL**: reported in DO 239 s. 2023, not confirmed against the 2026 amendment. It yields a caution and a request to confirm with the DOLE office, not a hard rejection. 4Ps exclusion removed (no source found) |
| CHED TDP | MC 02 s. 2026 starts AY 2026-27. A secondary source states the PHP 400,000 income cap is not restated; older materials list non-recipient of other national StuFAPs. Documents listed include a barangay indigency certificate (secondary source) | No universal low-income condition. Prior-scholarship restriction is **PROVISIONAL** and stays UNKNOWN-sensitive until the circular text is read |
| SPES, RFFA, SLP | **Not yet verified this session** | Remain PROVISIONAL in Phase 2 until checked |

I have only read search snippets, not the full circulars. Every rule derived from them will carry `verification_status: PROVISIONAL` unless the text of an official document is read.

## 5. NLP issues the pipeline must work around (observed by running probes)

| Input | Extractor output | Problem |
|---|---|---|
| "I am **not** indigent but my father is in the hospital" | `is_indigent: True` | No negation handling |
| "**Dili** mi kabus, na-admit akong papa sa ospital" | `is_indigent: True` | Same, in Cebuano |
| "I am a **20-year-old** student…" | only the student fact | Hyphen normalisation turns it into "20 year old", which misses "20 years old". No numeric age extraction |
| "I am an unemployed 17 year old" | displaced = True | Underage not detected, unemployed treated as displaced |
| "I need cash assistance" | `{}`, category NONE | Correct to treat as underspecified |

Plan: add a small negation and age-parsing layer **inside `fact_manager.py`** (wrapping Partner 1's output) rather than rewriting Partner 1's modules.

## 6. Next
Phase 2: verify SPES, RFFA, SLP; build `data/sources.json` and `data/rules.json`; write the policy validation report and the corrected evaluation set (originals preserved).
