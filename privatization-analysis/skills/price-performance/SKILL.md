---
title: "Price Performance Skill"
summary: "Track stock price changes during privatization periods"
---

# Price Performance Analyzer

**Purpose:** Track and analyze stock price changes from announcement to completion, identifying arbitrage opportunities.

## Key Analysis Points

1. **Price Impact**: Change from pre-announcement level through completion
2. **Spread Analysis**: Difference between market price and offer price over time
3. **Volatility**: Price fluctuations during the privatization process
4. **Arbitrage Assessment**: Evaluate risk-adjusted arbitrage return
5. **Success/Completion Probability**: Market-implied probability of deal completion

## Data Sources

- **Reference price data**: Built-in for known cases
- **westock-data skill**: For live/currently listed stocks
- **Thsi Finance MCP**: Alternative data source

## Commands

```bash
python scripts/price_performance.py --stock 01880 --output ./output/reports
```
