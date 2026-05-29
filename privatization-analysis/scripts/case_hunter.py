#!/usr/bin/env python3
"""
Sub-agent 1: Case Hunter
- Discovers HK privatization cases from HKEX announcements
- Maintains a case index database
- Provides case data for downstream analysis
"""
import sys
import io

import json
import os
from datetime import datetime, date

# Case index path
CASE_INDEX_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "case_index.json")

# Known test cases with research data
KNOWN_CASES = {
    "01880": {
        "stock_code": "01880",
        "company_name": "Belle International Holdings Limited",
        "company_name_cn": "百丽国际控股有限公司",
        "industry": "零售/鞋类",
        "offeror": "Muse Holdings-B Inc. (Hillhouse Capital + CDH Investments + Management)",
        "announcement_date": "2017-04-28",
        "suspension_date": "2017-04-18",
        "court_meeting_date": "2017-07-17",
        "effective_date": "2017-07-25",
        "delisting_date": "2017-07-27",
        "offer_price_hkd": 6.30,
        "last_close_price_hkd": 5.27,
        "premium_pct": 19.5,
        "total_value_hkd_billion": 531.35,
        "method": "Scheme of Arrangement (Section 86, Companies Law of Cayman Islands)",
        "status": "Completed",
        "voting_approval_pct": 98.0,
        "conditions": "Approval by 75% of independent shareholders; not more than 10% of votes反对",
        "pdfs": {
            "Joint Announcement": "https://www1.hkexnews.hk/listedco/listconews/sehk/2017/0428/ltn20170428843.pdf",
            "Scheme Document": "https://www1.hkexnews.hk/listedco/listconews/sehk/2017/0628/ltn20170628381.pdf",
        },
        "notes": "One of the largest privatizations in HK history. ~98% approval from independent shareholders."
    },
    "01169": {
        "stock_code": "01169",
        "company_name": "Haier Electronics Group Co., Ltd.",
        "company_name_cn": "海尔电器集团有限公司",
        "industry": "家电/制造",
        "offeror": "Haier Smart Home Co., Ltd. (海尔智家, 600690.SH / 06690.HK)",
        "announcement_date": "2020-07-31",
        "suspension_date": "2020-07-30",
        "court_meeting_date": "2020-12-18",
        "effective_date": "2020-12-21",
        "delisting_date": "2020-12-23",
        "offer_price_hkd": None,
        "offer_detail_cn": "换股方案：每股海尔电器换取1.60股海尔智家H股 + 现金HK$1.95",
        "last_close_price_hkd": 26.25,
        "premium_pct": 17.35,
        "total_value_hkd_billion": 440.73,
        "method": "Scheme of Arrangement (Section 99, Companies Act of Bermuda)",
        "status": "Completed",
        "voting_approval_pct": 99.0,
        "conditions": "Approval by 75% of independent shareholders; Bermuda Supreme Court approval",
        "pdfs": {},
        "notes": "Restructuring: Haier Smart Home listed on HKEX (06690.HK). Share swap + cash consideration."
    },
    "01337": {
        "stock_code": "01337",
        "company_name": "Razer Inc.",
        "company_name_cn": "雷蛇",
        "industry": "游戏外设/科技",
        "offeror": "Ouroboros (I) Inc. (led by CEO Min-Liang Tan)",
        "announcement_date": "2021-12-02",
        "suspension_date": "2021-12-01",
        "court_meeting_date": "2022-04-26",
        "effective_date": "2022-05-11",
        "delisting_date": "2022-05-13",
        "offer_price_hkd": 2.82,
        "last_close_price_hkd": 2.67,
        "premium_pct": 5.6,
        "total_value_hkd_billion": 10.7,
        "method": "Scheme of Arrangement (Section 86, Companies Act of Cayman Islands)",
        "status": "Completed",
        "voting_approval_pct": None,
        "conditions": "Approval by 75% of independent shareholders; ≤10% opposition",
        "pdfs": {
            "Scheme Document Delay": "https://www1.hkexnews.hk/listedco/listconews/sehk/2021/1222/2021122201175.pdf",
        },
        "notes": "Low premium (5.6%) compared to typical HK privatizations (15-30%)."
    }
}


def load_case_index():
    """Load the case index from disk."""
    if os.path.exists(CASE_INDEX_PATH):
        with open(CASE_INDEX_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_case_index(index):
    """Save the case index to disk."""
    os.makedirs(os.path.dirname(CASE_INDEX_PATH), exist_ok=True)
    with open(CASE_INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)


def init_known_cases():
    """Initialize the case index with known test cases."""
    index = load_case_index()
    for code, case in KNOWN_CASES.items():
        if code not in index:
            index[code] = case
    save_case_index(index)
    return index


def discover_cases(start_date, end_date, output_dir=None):
    """
    Discover privatization cases from HKEX in a date range.
    Uses market-wide privatization category search.
    
    Returns dict of {stock_code: case_info}
    """
    from hkex_privatization_downloader import search_by_company_name, _parse_response, search_market_privatization
    import requests
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/101.0.4951.67 Safari/537.36"
    }
    
    # Search via privatization category
    results = search_market_privatization(start_date, end_date)
    
    cases = {}
    if results:
        print(f"  Found {len(results)} announcements via privatization category")
        for r in results:
            code = r.get("stock_code", "")
            name = r.get("stock_name", "")
            if code and name and code not in cases:
                cases[code] = {
                    "stock_code": code,
                    "stock_name": name,
                    "announcements": [r],
                    "source": "hkex_privatization_category",
                }
            elif code in cases:
                cases[code]["announcements"].append(r)
    
    return cases


def get_case_info(stock_code):
    """Get detailed case info for a stock code."""
    index = load_case_index()
    return index.get(stock_code)


def list_all_cases():
    """List all cases in the index."""
    index = load_case_index()
    return index


def summarize_cases(case_codes=None):
    """Produce a summary table of cases."""
    index = load_case_index()
    if case_codes:
        cases = {k: v for k, v in index.items() if k in case_codes}
    else:
        cases = index
    
    rows = []
    for code, case in cases.items():
        rows.append({
            "stock_code": code,
            "company": case.get("company_name_cn", ""),
            "offeror": case.get("offeror", "")[:30],
            "announce_date": case.get("announcement_date", ""),
            "effective_date": case.get("effective_date", ""),
            "offer_price": case.get("offer_price_hkd", ""),
            "premium": f"{case.get('premium_pct', '')}%",
            "status": case.get("status", ""),
        })
    return rows


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Case Hunter - HK Privatization Cases")
    parser.add_argument("--init", action="store_true", help="Initialize case index with known cases")
    parser.add_argument("--list", action="store_true", help="List all cases")
    parser.add_argument("--show", help="Show details for a stock code")
    parser.add_argument("--discover", help="Discover cases in period: YYYY-MM-DD,YYYY-MM-DD")
    args = parser.parse_args()
    
    if args.init:
        init_known_cases()
        print(f"Initialized case index with {len(KNOWN_CASES)} known cases.")
    
    if args.list:
        cases = list_all_cases()
        print(f"\n{'Code':<8} {'Company':<25} {'Announce':<12} {'Effective':<12} {'Premium':<8} {'Status':<12}")
        print("-" * 80)
        for code, case in cases.items():
            print(f"{code:<8} {case.get('company_name_cn',''):<25} "
                  f"{case.get('announcement_date',''):<12} {case.get('effective_date',''):<12} "
                  f"{case.get('premium_pct',''):<8} {case.get('status',''):<12}")
    
    if args.show:
        case = get_case_info(args.show)
        if case:
            print(json.dumps(case, ensure_ascii=False, indent=2))
        else:
            print(f"Case not found: {args.show}")
    
    if args.discover:
        start_str, end_str = args.discover.split(",")
        start = datetime.strptime(start_str.strip(), "%Y-%m-%d")
        end = datetime.strptime(end_str.strip(), "%Y-%m-%d")
        cases = discover_cases(start, end)
        print(f"Discovered {len(cases)} cases:")
        for code, info in cases.items():
            print(f"  {code}: {info.get('stock_name', info.get('company_name_cn', 'Unknown'))}")
