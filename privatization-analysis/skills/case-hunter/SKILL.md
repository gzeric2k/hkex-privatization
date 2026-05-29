---
title: "Case Hunter Skill"
summary: "HK privatization case discovery from HKEX announcements"
---

# Case Hunter

**Purpose:** Discover historical HK privatization cases from HKEX announcements and maintain a structured case index.

## Workflow

1. **Initialize case index**: Run `python main.py --init` to load known cases
2. **Search HKEX API**: Use market-wide privatization category search (t1code=10000, t2Gcode=7, t2code=17600)
3. **Handle delisted stocks**: For delisted stocks whose codes have been reassigned, use company name keywords with market-wide search, or look up specific PDF URLs from research
4. **Download announcements**: Use `hkex_privatization_downloader.py` to download PDFs
5. **Update case index**: Save structured case data to `data/case_index.json`

## Key Commands

```bash
# Initialize with known cases
python main.py --init

# List all cases
python main.py --list

# Search for new cases via HKEX API
python scripts/case_hunter.py --discover 2020-01-01,2020-12-31
```

## Data Model

Each case in the index contains:
- stock_code, company_name, company_name_cn, industry
- offeror, announcement_date, suspension_date
- court_meeting_date, effective_date, delisting_date
- offer_price_hkd, last_close_price_hkd, premium_pct
- total_value_hkd_billion, method, status
- voting_approval_pct, conditions
- PDF URLs, notes

## Known Limitation

Delisted HK stocks have their stock codes reassigned to new listings. The HKEX prefix API returns only currently listed companies. Use company name keyword matching in market-wide searches or pre-researched PDF URLs.
