---
title: "Pricing Analyzer Skill"
summary: "Analyze privatization offer price, premium, and valuation"
---

# Pricing Analyzer

**Purpose:** Extract and analyze the privatization offer price, premium to market price, and implied valuation.

## Key Metrics

1. **Offer Price**: Per share price offered by the acquirer
2. **Premium to Last Close**: (Offer Price / Last Close - 1) × 100%
3. **Premium to VWAP**: Premium to volume-weighted average price over 30/60 days
4. **Total Consideration**: Total transaction value
5. **Consideration Type**: All cash, share swap, or mixed

## Premium Context

| Range | Assessment |
|-------|-----------|
| <10% | Low - often indicates pre-agreed or weak negotiation |
| 10-25% | Moderate - typical range for friendly deals |
| 25-50% | High - often contested or strategic value |
| >50% | Very High - usually hostile or auction scenario |

## Commands

```bash
# Single case analysis
python scripts/pricing_analyzer.py --stock 01880 --output ./output/reports

# Cross-case comparison
python scripts/pricing_analyzer.py --compare 01880 01169 01337 --output ./output/comparison
```
