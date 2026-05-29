---
title: "Conditions Analyzer Skill"
summary: "Analyze privatization prerequisites and legal conditions"
---

# Conditions Analyzer

**Purpose:** Analyze the pre-conditions required for a successful HK privatization, covering regulatory, shareholder, and legal requirements.

## Three Voting Thresholds (HK Takeovers Code)

For **Scheme of Arrangement**:
1. **75% Approval**: At least 75% of votes cast by independent shareholders must approve
2. **10% Opposition**: No more than 10% of votes cast by independent shareholders may oppose
3. **Court Sanction**: The court must approve the scheme as fair and reasonable

For **Voluntary Offer**:
- 90% acceptance threshold for compulsory acquisition

## Legal Framework

- Cayman Islands companies: Section 86, Companies Act
- Bermuda companies: Section 99, Companies Act
- Hong Kong companies: Section 674, Companies Ordinance

## Commands

```bash
python scripts/conditions_analyzer.py --stock 01880 --output ./output/reports
```
