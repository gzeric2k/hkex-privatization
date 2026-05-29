#!/usr/bin/env python3
"""
HKEX Privatization Case Hunter — Search 10 years of data
Uses multiple API strategies to capture all privatization-related announcements.
"""
import requests
import json
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "data"))
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "all_privatization_cases.json")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/101.0.4951.67 Safari/537.36"
}


def _parse_response(response_text):
    """Parse HKEX double-encoded JSON."""
    t = response_text.strip()
    if t.startswith('"') and t.endswith('"'):
        try:
            t = json.loads(t)
        except:
            pass
    try:
        obj = json.loads(t) if isinstance(t, str) else t
    except:
        return []
    result = obj.get("result", "[]")
    if isinstance(result, str):
        s = result.replace('\\u2013', '-').replace('\\u0026', '-').replace('\\n', ' ')
        # Handle double escaping
        try:
            result = json.loads(s)
        except:
            try:
                s2 = s.replace('"[{', '[{').replace('}]"', '}]').replace('\\\\"', '"')
                result = json.loads(s2)
            except:
                return []
    if not isinstance(result, list):
        return []
    announcements = []
    for item in result:
        title = item.get("TITLE", "")
        file_link = item.get("FILE_LINK", "")
        date_raw = item.get("DATE_TIME", "")[:10].replace("/", "-")
        try:
            date_obj = datetime.strptime(date_raw, "%d-%m-%Y")
            formatted_date = date_obj.strftime("%Y-%m-%d")
        except:
            formatted_date = date_raw
        announcements.append({
            "date": formatted_date,
            "title": title,
            "link": "https://www1.hkexnews.hk" + file_link,
            "stock_code": item.get("STOCK_CODE", ""),
            "stock_name": item.get("STOCK_NAME", ""),
        })
    return announcements


def search_privatization_category(start_date, end_date, row_range=500):
    """Method 1: Privatization category code."""
    url = (
        f"https://www1.hkexnews.hk/search/titleSearchServlet.do"
        f"?sortDir=0&sortByOptions=DateTime&category=0&market=SEHK"
        f"&stockId=-1&documentType=-1"
        f"&fromDate={start_date.strftime('%Y%m%d')}&toDate={end_date.strftime('%Y%m%d')}"
        f"&title=&searchType=1"
        f"&t1code=10000&t2Gcode=7&t2code=17600"
        f"&rowRange={row_range}&lang=ZH"
    )
    resp = requests.get(url, headers=HEADERS, timeout=60)
    return _parse_response(resp.text)


def search_privatization_delisted(start_date, end_date, row_range=500):
    """
    Method 1B: Same privatization codes but with category=1 (delisted securities).
    This captures delisted companies whose stock codes have been reassigned.
    """
    url = (
        f"https://www1.hkexnews.hk/search/titleSearchServlet.do"
        f"?sortDir=0&sortByOptions=DateTime&category=1&market=SEHK"
        f"&stockId=-1&documentType=-1"
        f"&fromDate={start_date.strftime('%Y%m%d')}&toDate={end_date.strftime('%Y%m%d')}"
        f"&title=&searchType=1"
        f"&t1code=10000&t2Gcode=7&t2code=17600"
        f"&rowRange={row_range}&lang=ZH"
    )
    resp = requests.get(url, headers=HEADERS, timeout=60)
    return _parse_response(resp.text)


def search_broad_with_keyword(start_date, end_date, keyword, row_range=500):
    """Method 2: Broad search with specific stockId=100001 (example)."""
    # This only works for specific stocks, so we'll skip this for market-wide
    return []


# ── Main Search ─────────────────────────────────────────────────

YEARS = list(range(2016, 2027))  # 2016-2026

print("=" * 60)
print("HKEX Privatization Case Hunter — 10 Year Scan")
print(f"Period: 2016-01-01 to 2026-12-31")
print("=" * 60)

all_announcements = []
cases_by_stock = {}  # stock_code -> list of announcements

for year in YEARS:
    print(f"\n[{year}] Searching...", end=" ", flush=True)
    all_year_anns = []
    for cat_label, search_fn in [("current", search_privatization_category), ("delisted", search_privatization_delisted)]:
        try:
            start = datetime(year, 1, 1)
            end = datetime(year, 12, 31)
            anns = search_fn(start, end)
            print(f"{cat_label}={len(anns)}", end=" ", flush=True)
            all_year_anns.extend(anns)
            time.sleep(0.3)
        except Exception as e:
            print(f"{cat_label}=ERR:{e}", end=" ", flush=True)

    # Deduplicate by link
    seen_links = set()
    unique_anns = []
    for a in all_year_anns:
        if a.get("link") not in seen_links:
            seen_links.add(a.get("link"))
            unique_anns.append(a)

    print(f"→ {len(unique_anns)} unique")
    all_announcements.extend(unique_anns)

    # Group by stock code
    for a in unique_anns:
        code = a.get("stock_code", "")
        name = a.get("stock_name", "")
        if code:
            if code not in cases_by_stock:
                cases_by_stock[code] = {
                    "stock_code": code,
                    "stock_name": name,
                    "first_date": a["date"],
                    "last_date": a["date"],
                    "announcements": [],
                }
            cases_by_stock[code]["announcements"].append(a)
            if a["date"] < cases_by_stock[code]["first_date"]:
                cases_by_stock[code]["first_date"] = a["date"]
            if a["date"] > cases_by_stock[code]["last_date"]:
                cases_by_stock[code]["last_date"] = a["date"]

    time.sleep(0.5)  # Be nice to the API

# Compile results
print(f"\n{'='*60}")
print(f"Total announcements found: {len(all_announcements)}")
print(f"Unique stocks: {len(cases_by_stock)}")
print(f"{'='*60}")

# Sort by stock code
sorted_cases = sorted(cases_by_stock.values(), key=lambda x: x["stock_code"])

print(f"\n{'Code':<8} {'Company Name':<30} {'First Date':<14} {'Last Date':<14} {'Count':<6}")
print("-" * 75)
for c in sorted_cases:
    code = c["stock_code"]
    name = c.get("stock_name", "?")[:28]
    first = c.get("first_date", "")
    last = c.get("last_date", "")
    cnt = len(c.get("announcements", []))
    ann_types = set()
    for a in c.get("announcements", []):
        t = a.get("title", "")
        if "私有化" in t:
            ann_types.add("私有化")
        if "收購" in t or "收购" in t:
            ann_types.add("收购")
        if "撤銷" in t or "撤销" in t:
            ann_types.add("撤销上市")
    tags = "/".join(sorted(ann_types)) if ann_types else ""
    print(f"{code:<8} {name:<30} {first:<14} {last:<14} {cnt:<6} {tags}")

# Save full results
output = {
    "scan_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "total_announcements": len(all_announcements),
    "total_stocks": len(cases_by_stock),
    "cases": sorted_cases,
    "all_announcements": all_announcements,
}

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"\nFull results saved: {OUTPUT_FILE}")
print(f"File size: {os.path.getsize(OUTPUT_FILE) / 1024:.1f} KB")
