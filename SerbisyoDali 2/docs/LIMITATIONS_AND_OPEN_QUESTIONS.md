# SerbisyoDali - Known limitations and open questions

Written at the end of Phase 8. Everything here is something a reader should know before relying on, demoing, or publishing the system.

## 1. How far the numbers can be trusted
- **The 30 original cases are not evidence of accuracy.** Partner 1's keyword lists and my corrected labels were written while looking at those same cases. They all pass (30/30), which only shows nothing regressed.
- **Held-out set (44 cases, `data/heldout_cases.json`).** Written before the first run, with expected outcomes taken from the policy report. First run, before any fix: **28/44 fully correct, status accuracy 65.9%, candidate exact match 88.6%** (`evaluation/frozen_results/heldout_initial.md`). That first run is the honest generalisation estimate.
- I then fixed the bugs and vocabulary gaps those failures revealed (decimal hectares, contradictory ages, lost pending questions, "hi", missing words, other-agency requests). After the fixes the same set gives 43/44, but **it is no longer independent** because its failures guided the fixes. One failure remains (H18: "I'm in the RSBSA" is not recognised as registered) and I did not tune to it.
- **Both sets were written by the developer who built the rules.** Neither is independent of the team. An outside reviewer should write new cases, ideally real messages from people in the target communities, and the system should be run on them before any claim of accuracy.
- The sets are small (44 and 30 cases, 9 multi-turn scenarios). No real user has tried the system. No pilot was done.
- Partner 1's own intent classifier scores 86.4% on the held-out intents. Its misses are requests outside the eight programs that its list does not know, and "hi". The decision layer now covers these, but the classifier file itself is unchanged.

## 2. Keyword baseline comparison
| Set | System | Status accuracy | Candidate exact match | Precision | Recall |
|---|---|---|---|---|---|
| corrected | keyword baseline | 70.0% | 70.0% | 100.0% | 66.7% |
| corrected | expert system | 100.0% | 100.0% | 100.0% | 100.0% |
| heldout | keyword baseline | 54.5% | 65.9% | 95.7% | 59.5% |
| heldout | expert system | 97.7% | 100.0% | 100.0% | 100.0% |

On the held-out set before fixes, the expert system's status accuracy was 65.9% against 54.5% for the baseline. The baseline never asks a question, never rejects, never detects noise, and treats "not indigent" as indigent. These comparisons use the same author-written sets and the same vocabulary, so treat them as a demonstration of what the rule layer adds, not as a benchmark.

## 3. Unresolved policy questions (details in `docs/POLICY_VALIDATION_REPORT.md`)
Findings came from search excerpts, not full circular text. Of 47 rules, 27 are verified from official pages, 17 are provisional and 3 rest only on the supplied file.
1. **TUPAD, government employees.** Reported in DO 239 s. 2023 and in audit findings; the text of DO 239-B s. 2026 was not read. Shown as a caution, never a rejection. TC_28 depends on this.
2. **TUPAD, age 18 or older.** Based on news quoting the order. An under-18 result is flagged provisional.
3. **CHED TDP, other scholarships and income conditions.** UniFAST MC 02 s. 2026 was not read. TC_29 depends on this. The official link shown to users is the 2024 UniFAST page, which predates the 2026 circular.
4. **AICS.** Current circular number (MC 16 s. 2022 as amended by MC 6 s. 2023, from a third-party mirror) needs confirming on dswd.gov.ph, along with any case-study-report thresholds.
5. **RFFA.** Legal basis is the Rice Tariffication Law (RA 11203), not "RA 11598" as in the supplied file. Whether a payout cycle is open now, and the amounts, vary by region and year and are not stated by the system.
6. **SLP.** Which circular is current, and whether an unliquidated earlier grant is a real restriction (from the supplied file only).
7. **SPES.** Document lists vary by PESO. The "dependent of a displaced worker" route in the law is not supported by the extractor. Income is treated as non-blocking because a statement cannot prove a figure; confirm that is the intended behaviour.
8. **Office directory.** Addresses and contacts come only from the supplied file and are unverified. Numbers containing "1234" or "0000" (for example a BARMM landline) are withheld as placeholders; other numbers may be wrong too.

## 4. Language
- **All Bisaya text is a draft** and needs review by a native speaker: templates, question wording, rule explanations, instructions, and the website copy. Every reply carries `language_review`.
- Mixed English/Bisaya input works only for words the system knows. There is no spelling-variant or typo handling beyond Partner 1's normaliser.
- The Google Cloud Translation integration has **not been tested live** (no credentials). It is tested with a mocked service only. I could not confirm that Google honours the do-not-translate markup, which is why every machine result is checked and discarded if a protected term changed. It is off by default, and with the current content it has nothing to translate.

## 5. Recognition and conversation
- Recognition is limited to a keyword vocabulary plus my additions. Unfamiliar wording falls back to asking what the person needs, which is safe but not helpful. `data/training_data.csv` (50 labelled sentences) is still unused.
- Facts accumulate within a conversation, so after one topic is answered, a new topic can bring the earlier one back as a choice. "Start over" clears it.
- Out-of-scope detection is a short list. Requests outside the eight programs that are not on it get a "what do you need" question instead of an "outside our programs" reply.
- The system never asks about indigency or income unless a rule needs it, so it will not collect or weigh a person's actual circumstances beyond what they volunteer.

## 6. Technical and deployment
- **Sessions are in server memory:** a restart ends conversations and several worker processes would not share them. The rate limiter is also per process.
- `python app.py` uses Flask's development server. For anything public, run behind a production server and set `SERBISYODALI_TRUST_PROXY=1` only if a proxy you control sets the forwarded address.
- There is no login, no database, and no audit trail by design. Nothing is stored after a session expires.
- The page loads Google Fonts and Lucide from external CDNs. That sends visitors' addresses to those hosts. The page works without them (fallback fonts, no icons). For community deployments, self-hosting both is recommended. CDN scripts are pinned to exact versions but have no integrity hashes.
- Windows and macOS were **not tested**. Installation and tests were run on Linux (Python 3.12) in a clean virtual environment.

## 7. Not done
- No review on a physical phone or with a screen reader. Screenshots in `docs/screenshots/` come from headless Chromium on Linux with fallback fonts (Google Fonts could not load in the sandbox), so real fonts will look different. Contrast and touch targets were designed to guidance but not measured.
- No usability test with people from the target communities, and no review by DSWD, DOLE, CHED or DA staff.

## Location and office guidance (added after the first location bug report)
- **Only regional offices are listed.** The local first point of inquiry (PESO, CSWDO/MSWDO, SLP Project Development Officer, school scholarship office, City/Municipal Agriculture Office) is named by type. The directory has no local addresses or numbers, and none are invented. The reply says so.
- **Regional office details are still unverified** (same as the directory limitation above). Replies say they "have not been checked against an official source".
- **Place recognition is a keyword list** (`location_routing` in `data/attributes.json`). It is incomplete: many municipalities and provinces are missing, so they are reported as "not found" rather than guessed. Examples noticed but not added because the mapping was outside this fix: Lanao del Norte, Lanao del Sur, North Cotabato, Compostela Valley. `valencia` is mapped to Region X although other Valencias exist outside Mindanao.
- **Shared names are asked about, not guessed**: bare "Cotabato", "Lanao" and "Isabela". A message naming places in two regions is also treated as unclear.
- **Unknown places are only caught after a residence phrase and a capital letter** ("I am from Manila"). "i am from manila" in lowercase is ignored and the user is simply asked for their city when an office is needed.
- **Any place named in a message sets the region**, including a hospital town or a destination, as before. Only a message that clearly says where the person lives clears an older place when the new one cannot be resolved.
- **The Bisaya wording of all new templates is an unreviewed draft** (same status as the rest of the Bisaya text).
- Fixed on the way: `"agusan del del sur"` typo in the place list, and hyphenated names such as "Tawi-Tawi" never matching.
