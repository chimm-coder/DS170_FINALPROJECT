# System evaluation (FIRST RUN, before any fixes)
Generated 2026-11-30 23:13 UTC. Deterministic; rerun with `python evaluation/evaluate_system.py`.

| Section | Result |
|---|---|
| A. Rule engine on fact tables (no NLP) | 39/39 |
| B. End-to-end, corrected labels (written alongside the rules, NOT independent) | 30/30 all checks; status 100.0% |
| B. End-to-end, held-out cases | 28/44 all checks; status 65.9%; candidates exact 88.6%, F1 92.8% |
| G. Multi-turn scenarios | 6/9 |
| E. Reply-language checks (both languages per case) | 74/74 |
| H. Translation failure / no credentials | 4/4 |
| I. Partner 1 intent classifier on held-out | 86.4% of 44 |

## Keyword baseline vs expert system
| Set | System | Status acc. | Candidate exact | Precision | Recall |
|---|---|---|---|---|---|
| corrected | keyword baseline | 70.0% | 70.0% | 100.0% | 66.7% |
| corrected | expert system | 100.0% | 100.0% | 100.0% | 100.0% |
| heldout | keyword baseline | 54.5% | 65.9% | 95.7% | 59.5% |
| heldout | expert system | 65.9% | 88.6% | 100.0% | 86.5% |

## Clarification and unsupported handling
```
{
 "cases_expecting_clarification": 14,
 "returned_clarification": 13,
 "false_rejections (expected not NM, got NM)": 1,
 "replies_with_more_than_2_questions": 0,
 "multi_concern_cases": 8,
 "multi_concern_asked_which_first": 7
}
{
 "expected_unsupported": 10,
 "recall": 50.0,
 "precision": 100.0,
 "false_unsupported": 0,
 "unsupported_missed": [
  "H22",
  "H23",
  "H24",
  "H25",
  "H26"
 ],
 "unintelligible_recall": 100.0
}
```

## Held-out failures
| ID | Expected | Got | Expected services | Got services |
|---|---|---|---|---|
| H02 | POTENTIAL_MATCH | NEEDS_CLARIFICATION | DSWD_AICS_MED | - |
| H06 | POTENTIAL_MATCH | NEEDS_CLARIFICATION | DSWD_AICS_TRANSPO | - |
| H10 | POTENTIAL_MATCH | NEEDS_CLARIFICATION | DSWD_SLP | - |
| H13 | POTENTIAL_MATCH | NEEDS_CLARIFICATION | CHED_TDP | CHED_TDP |
| H14 | POTENTIAL_MATCH | NEEDS_CLARIFICATION | CHED_TDP | CHED_TDP |
| H17 | POTENTIAL_MATCH | NEEDS_CLARIFICATION | DOLE_SPES | - |
| H18 | POTENTIAL_MATCH | NOT_MATCHED_BASED_ON_STATED_RULES | DA_RFFA | DA_RFFA |
| H22 | UNSUPPORTED | NEEDS_CLARIFICATION | - | - |
| H23 | UNSUPPORTED | NEEDS_CLARIFICATION | - | - |
| H24 | UNSUPPORTED | NEEDS_CLARIFICATION | - | - |
| H25 | UNSUPPORTED | NEEDS_CLARIFICATION | - | - |
| H26 | UNSUPPORTED | NEEDS_CLARIFICATION | - | - |
| H29 | NEEDS_CLARIFICATION | UNINTELLIGIBLE | - | - |
| H34 | NEEDS_CLARIFICATION | NEEDS_CLARIFICATION | DOLE_TUPAD | DOLE_TUPAD |
| H38 | POTENTIAL_MATCH | NEEDS_CLARIFICATION | CHED_TDP, DOLE_SPES | CHED_TDP |
| H40 | NOT_MATCHED_BASED_ON_STATED_RULES | NEEDS_CLARIFICATION | DOLE_TUPAD | DOLE_TUPAD |
