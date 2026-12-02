# SerbisyoDali – Policy Validation Report (Phase 2)

Prepared 2026-11-30. Method: web searches of official and secondary pages; **search excerpts only, not full circular text**. Nothing here is legal advice, and every item marked unresolved needs a person to read the document.

## 1. Corrections made to the supplied files

| Supplied assumption | Finding | Change in `rules.json` |
|---|---|---|
| `is_indigent` mandatory for AICS Medical, Burial, Transportation | DSWD pages: social worker assessment is the basis; barangay certificate of residency, indigency or need "may be required" | Not a condition. Certificate listed as `may_be_required`. Medical, burial or travel need is the required fact. |
| `is_indigent` mandatory for SLP | SLP tests poverty itself (Listahanan name-matching, SLP means test); 4Ps not required | Agency-assessment note only. SCF described as a modality, not free cash. |
| `is_indigent_or_low_income` mandatory for CHED TDP | A secondary source says the PHP 400,000 income cap is not restated in UniFAST MC 02 s. 2026 | Removed. Enrollment is the required fact. |
| 4Ps beneficiary is a TUPAD disqualifier | No source found | Removed. Fact kept as informational only. |
| Government employee disqualifies from TUPAD | Reported in DO 239 s. 2023 and COA findings; DO 239-B s. 2026 text not read | `caution` only (PROVISIONAL). |
| Missing documents imply ineligible | Not supported | Documents are advice, never a condition. |
| Unemployed = disadvantaged worker | Not supported | Needs displacement, informal or underemployed, or calamity evidence; "unemployed" alone triggers a question. |
| SPES requires parents' income below threshold | **Supplied rule is correct**: RA 10917 sets age 15 to 30 and the regional poverty threshold for a family of six | Kept, but non-blocking because a self-statement cannot prove a number. FALSE only if the user states income above it. |
| RFFA needs RSBSA, two hectares, rice | Confirmed by DA RCEF pages | Kept. Rice crop added as an explicit condition (replaces `non_rice_farmer`). |

## 2. Citations in `services.json` that look wrong or stale

| Service | Supplied citation | Finding |
|---|---|---|
| AICS (3 services) | DSWD MC 16 s. 2023 | Sources describe MC 16 s. 2022 as amended by MC 6 s. 2023. Confirm on dswd.gov.ph. |
| TUPAD | DO 239 s. 2023 | Amended by DO 239-B s. 2026. |
| CHED TDP | CHED-UniFAST JMC 01 s. 2024 | Brief names UniFAST MC 02 s. 2026 (from AY 2026-27). |
| DA RFFA | RA 11598 "Cash Assistance to Filipino Farmers Act" | DA pages cite the Rice Tariffication Law, RA 11203. RA 11598 not confirmed. |
| SLP | MC 22 s. 2019 | Appears in a mirrored copy; MC 14 s. 2018 also relevant. Confirm which is current. |
| BARMM office | landline `(064) 421-1234` | Looks like a placeholder. Not used in user output until verified. |

## 3. Unresolved or provisional rules

| Rule | Service | Type | Status | Open question |
|---|---|---|---|---|
| R-TUP-MATCH-01 | DOLE_TUPAD | MATCHING | PROVISIONAL | Full official text not read |
| R-TUP-ELIG-01 | DOLE_TUPAD | ELIGIBILITY | PROVISIONAL | Order text not read; groups reported as widened by DO 239-B s. 2026. |
| R-TUP-ELIG-02 | DOLE_TUPAD | ELIGIBILITY | PROVISIONAL | Full official text not read |
| R-TUP-RESTR-01 | DOLE_TUPAD | RESTRICTION | PROVISIONAL | Unresolved: read DO 239 s. 2023 and DO 239-B s. 2026 text. Do not convert to not_matched until confirmed. |
| R-TUP-RESTR-02 | DOLE_TUPAD | RESTRICTION | PROVISIONAL | Fact is not extractable from text; stays UNKNOWN unless the user states it. |
| R-TUP-DOC-01 | DOLE_TUPAD | DOCUMENT | UNVERIFIED | Document list comes from the supplied services.json only. |
| R-SLP-ELIG-02 | DSWD_SLP | ELIGIBILITY | PROVISIONAL | Based on mirrored circulars; confirm on dswd.gov.ph. |
| R-SLP-RESTR-01 | DSWD_SLP | RESTRICTION | UNVERIFIED | Taken from supplied services.json only; no source found. |
| R-SLP-DOC-01 | DSWD_SLP | DOCUMENT | UNVERIFIED | Document list comes from supplied services.json and a mirrored circular. |
| R-TDP-MATCH-01 | CHED_TDP | MATCHING | PROVISIONAL | Full official text not read |
| R-TDP-ELIG-01 | CHED_TDP | ELIGIBILITY | PROVISIONAL | UniFAST MC 02 s. 2026 text not read. |
| R-TDP-ELIG-02 | CHED_TDP | ELIGIBILITY | PROVISIONAL | Full official text not read |
| R-TDP-RESTR-01 | CHED_TDP | RESTRICTION | PROVISIONAL | Unresolved: read UniFAST MC 02 s. 2026. |
| R-TDP-DOC-01 | CHED_TDP | DOCUMENT | PROVISIONAL | From a secondary summary only. |
| R-SPE-DOC-01 | DOLE_SPES | DOCUMENT | PROVISIONAL | Lists vary by PESO; compiled from search excerpts. |
| R-RFF-ELIG-04 | DA_RFFA | ELIGIBILITY | PROVISIONAL | Current cycle and amounts differ by region and year; not stated as a fact to users. |
| R-RFF-DOC-01 | DA_RFFA | DOCUMENT | PROVISIONAL | Landholding certification is from supplied services.json only. |
| R-GEN-CLAR-01 | GENERAL | CLARIFICATION | PROVISIONAL | System behaviour rule from the project brief (do not infer a service from a bare cash request), not an agency rule. |
| R-TUP-CLAR-01 | DOLE_TUPAD | CLARIFICATION | PROVISIONAL | Full official text not read |
| R-TUP-CLAR-02 | DOLE_TUPAD | CLARIFICATION | PROVISIONAL | Full official text not read |

Open items needing a human, in priority order:
1. Read DOLE DO 239-B s. 2026 for the government-employee exclusion and the age rule. Decides whether TC_28 becomes a hard NOT_MATCHED.
2. Read UniFAST MC 02 s. 2026 for the other-scholarship exclusion, income conditions and document list (decides TC_29).
3. Confirm the current AICS circular number and whether any threshold for the case study report applies.
4. Confirm whether RFFA has a current payout cycle for each Mindanao region, and the current legal basis after 2024.
5. Confirm which SLP circular is current and whether an unliquidated previous grant is a real restriction.
6. Confirm SPES document lists with a PESO, and add the "dependent of a displaced worker" route if wanted.
7. Cebuano text in `rules.json` is a draft. A native speaker should review it before release.
8. Replace the unverified contact numbers in `services.json` with official ones.

## 4. Design decisions that affect results (please confirm)
- A restriction only blocks a match when its status is VERIFIED_OFFICIAL. Otherwise the answer shows a caution and tells the person to ask the agency.
- SPES income is non-blocking; every other statutory condition is blocking when FALSE.
- Several concerns in one message produce a list of programs and a question about which to start with.

## 5. Test labels
`data/test_cases.json` is untouched. `data/test_cases_corrected.json` adds decision labels in the five application statuses. 17 cases carry a written reason for a changed label (TC_02, 04, 05, 06, 07, 08, 09, 10, 15, 17, 20, 22, 23, 24, 25, 28, 29). TC_28 and TC_29 are labelled NEEDS_CLARIFICATION with a caution flag, pending items 1 and 2 above.
