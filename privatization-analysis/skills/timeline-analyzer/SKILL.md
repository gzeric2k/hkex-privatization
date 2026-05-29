---
title: "Timeline Analyzer Skill"
summary: "Analyze privatization timeline and outcomes"
---

# Timeline Analyzer

**Purpose:** Analyze privatization announcements to extract key timeline events and determine if the privatization passed or failed.

## Key Analysis Points

1. **Pre-announcement Phase**: Trading suspension dates, rumor periods
2. **Announcement Phase**: Initial proposal filing, public disclosure
3. **Shareholder Vote Phase**: Court Meeting, EGM dates, voting results
4. **Completion Phase**: Court sanction, effective date, delisting date
5. **Duration**: Total days from announcement to completion

## Failure Reasons

- Voting threshold not met (<75% approval or >10% opposition)
- Conditions precedent not satisfied
- Court declined to sanction the scheme
- Regulatory issues
- Withdrawal by offeror

## Commands

```bash
python scripts/timeline_analyzer.py --stock 01880 --output ./output/reports
```

## Output Format

Structured timeline with phases, key dates, and a Passed/Failed determination with reasons.
