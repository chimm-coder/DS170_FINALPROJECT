# System evaluation (run)
Generated 2026-12-01 09:36 UTC. Deterministic; rerun with `python evaluation/evaluate_system.py`.

| Section | Result |
|---|---|
| A. Rule engine on fact tables (no NLP) | 39/39 |
| B. End-to-end, corrected labels (written alongside the rules, NOT independent) | 30/30 all checks; status 100.0% |
| B. End-to-end, held-out cases | 43/44 all checks; status 97.7%; candidates exact 100.0%, F1 100.0% |
| G. Multi-turn scenarios | 9/9 |
| E. Reply-language checks (both languages per case) | 74/74 |
| H. Translation failure / no credentials | 4/4 |
| I. Partner 1 intent classifier on held-out | 86.4% of 44 |

## Keyword baseline vs expert system
| Set | System | Status acc. | Candidate exact | Precision | Recall |
|---|---|---|---|---|---|
| corrected | keyword baseline | 70.0% | 70.0% | 100.0% | 66.7% |
| corrected | expert system | 100.0% | 100.0% | 100.0% | 100.0% |
| heldout | keyword baseline | 54.5% | 65.9% | 95.7% | 59.5% |
| heldout | expert system | 97.7% | 100.0% | 100.0% | 100.0% |

## Clarification and unsupported handling
```
{
 "cases_expecting_clarification": 14,
 "returned_clarification": 14,
 "false_rejections (expected not NM, got NM)": 0,
 "replies_with_more_than_2_questions": 0,
 "multi_concern_cases": 8,
 "multi_concern_asked_which_first": 8
}
{
 "expected_unsupported": 10,
 "recall": 100.0,
 "precision": 100.0,
 "false_unsupported": 0,
 "unsupported_missed": [],
 "unintelligible_recall": 100.0
}
```

## Held-out failures
| ID | Expected | Got | Expected services | Got services |
|---|---|---|---|---|
| H18 | POTENTIAL_MATCH | NEEDS_CLARIFICATION | DA_RFFA | DA_RFFA |
