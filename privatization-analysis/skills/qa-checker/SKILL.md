---
title: "QA Agent Skill"
summary: "Quality assurance validation for privatization analysis"
---

# QA Agent

**Purpose:** Validate and verify the outputs of all sub-agents before results are accepted. Strict mode — any error blocks the workflow.

## Validation Checks

| Check | What it validates | Failure blocks |
|-------|------------------|----------------|
| Case Data Integrity | Required fields, date ordering, price logic | Case discovery |
| Timeline Analysis | Key dates completeness, duration calculation | Timeline report |
| Conditions Analysis | Legal framework, voting thresholds | Conditions report |
| Pricing Analysis | Premium calculation consistency | Pricing report |
| Price Performance | Price history validity, data quality | Performance report |

## Voting Thresholds (hard-coded rules)

- 75% approval required from independent shareholders
- ≤10% opposition allowed (per HK Takeovers Code)
- Status=Completed requires voting_approval_pct >= 75%

## Commands

```bash
# Run full QA on a case
python scripts/qa_checker.py --stock 01880 --output ./output/qa-reports
```

## Integration

The coordinator (`main.py`) calls QA after each sub-agent completes. 
If QA fails, the workflow stops and errors are reported in the activity log.
