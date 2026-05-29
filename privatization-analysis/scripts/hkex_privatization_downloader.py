#!/usr/bin/env python3
"""
HKEX Privatization Announcement Downloader
- Handles delisted/reassigned stock codes
- Searches market-wide for privatization announcements
- Downloads and organizes by case

HKEX Category Reference:
Based on HKEX Headline Categories Index (official PDF):
  http://www2.hkexnews.hk/-/media/HKEXnews/Homepage/Listed-Company-Publications/Search-Guide/HeadlineCategoriesIndex_c.pdf

  Privatization-related headline categories (under 重组/股权变动/上市地位):
  - Category 3: 私有化/撤销或取消证券上市 → doc_type=10000 (公告及通告)
  - Category 3: 私有化/撤销证券上市 → doc_type=18000 (通函)
  - Category 3: 《收购守则》所指的受要约公司刊发的公告 → doc_type=10000
  - Category 3: 《收购守则》所指的要约公司刊发的公告 → doc_type=10000
  - Category 3: 集团重组或协议安排 → doc_type=10000
"""
import requests
import json
import os
import sys
import io
import re
from datetime import datetime, date


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/101.0.4951.67 Safari/537.36"
}


def search_market_privatization(start_date, end_date, row_range=200, lang="ZH"):
    """
    Market-wide search for privatization announcements using HKEX category codes.

    Uses t1code=10000 (corporate actions), t2Gcode=7 (privatization), t2code=17600
    """
    start_str = start_date.strftime("%Y%m%d")
    end_str = end_date.strftime("%Y%m%d")

    url = (
        f"https://www1.hkexnews.hk/search/titleSearchServlet.do"
        f"?sortDir=0&sortByOptions=DateTime&category=0&market=SEHK"
        f"&stockId=-1&documentType=-1"
        f"&fromDate={start_str}&toDate={end_str}"
        f"&title=&searchType=1"
        f"&t1code=10000&t2Gcode=7&t2code=17600"
        f"&rowRange={row_range}&lang={lang}"
    )

    resp = requests.get(url, headers=HEADERS, timeout=30)
    return _parse_response(resp.text)


def search_market_all(start_date, end_date, stock_name=None, row_range=200, lang="ZH"):
    """
    Market-wide search for ALL announcements, optionally filtered by stock name.
    Used when privatization codes don't capture the announcement.
    """
    start_str = start_date.strftime("%Y%m%d")
    end_str = end_date.strftime("%Y%m%d")

    url = (
        f"https://www1.hkexnews.hk/search/titleSearchServlet.do"
        f"?sortDir=0&sortByOptions=DateTime&category=0&market=SEHK"
        f"&stockId=-1&documentType=-1"
        f"&fromDate={start_str}&toDate={end_str}"
        f"&title=&searchType=0"
        f"&t1code=-2&t2Gcode=-2&t2code=-2"
        f"&rowRange={row_range}&lang={lang}"
    )

    resp = requests.get(url, headers=HEADERS, timeout=30)
    results = _parse_response(resp.text)

    # If no stock_name filter, return all
    if stock_name is None or not results:
        return results or []

    # Filter by stock name or old stock code
    filtered = []
    for r in results:
        code = r.get("STOCK_CODE", "")
        name = r.get("STOCK_NAME", "")
        title = r.get("TITLE", "")
        combined = f"{code} {name} {title}"
        if stock_name.lower() in combined.lower():
            filtered.append(r)
    return filtered


def search_by_company_name(company_keywords, start_date, end_date, row_range=200, lang="ZH"):
    """
    Search privatization announcements by company name keyword.
    Since stock codes for delisted companies get reassigned, we search
    market-wide privatization announcements and filter by company name.

    Returns announcements matching any of the keywords.
    """
    results = search_market_privatization(start_date, end_date, row_range, lang)
    if not results:
        return []

    matching = []
    for r in results:
        code = r.get("STOCK_CODE", "")
        name = r.get("STOCK_NAME", "")
        title = r.get("TITLE", "")
        combined = f"{code} {name} {title}"
        for kw in company_keywords:
            if kw.lower() in combined.lower():
                matching.append(r)
                break
    return matching


def _parse_response(response_text):
    """Parse the double-encoded JSON response from HKEX API."""
    t = response_text.strip()

    # Handle case where the whole response is a JSON string containing another JSON
    if t.startswith('"') and t.endswith('"'):
        try:
            t = json.loads(t)
        except:
            pass

    # Parse the outer JSON
    try:
        obj = json.loads(t) if isinstance(t, str) else t
    except:
        return []

    result = obj.get("result", "[]")
    if isinstance(result, str):
        # Clean up escaped JSON
        result = result.replace('"[{', "[{").replace('}]"', "}]").replace('\\"', '"')
        # Remove remaining backslash escaping issues
        result = result.replace("\\u2013", "-").replace("\\u0026", "-")
        result = result.replace('\\"', '"')
        try:
            result = json.loads(result)
        except:
            return []

    if not isinstance(result, list):
        return []

    # Normalize to our format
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


def download_pdf(announcement, save_dir):
    """Download a single PDF announcement."""
    os.makedirs(save_dir, exist_ok=True)

    # Create safe filename
    fname = f"{announcement['date']}_{announcement['stock_code']}_{_sanitize(announcement['title'][:60])}.pdf"
    fpath = os.path.join(save_dir, fname)

    if os.path.exists(fpath):
        return {"status": "exists", "filepath": fpath}

    try:
        resp = requests.get(announcement["link"], headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            return {"status": "failed", "error": f"HTTP {resp.status_code}"}

        with open(fpath, "wb") as f:
            f.write(resp.content)
        return {"status": "success", "filepath": fpath}
    except Exception as e:
        return {"status": "failed", "error": str(e)}


def _sanitize(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name)[:60]


# Pre-defined test cases with known announcement URLs
TEST_CASES = {
    "Belle International (01880.HK)": {
        "stock_code_old": "01880",
        "company_keywords": ["01880", "百丽", "Belle", "Muse"],
        "announcement_period": ("2017-04-01", "2017-08-31"),
        "known_urls": [
            # Joint announcement of privatization proposal - April 28, 2017
            "https://www1.hkexnews.hk/listedco/listconews/sehk/2017/0428/ltn20170428843.pdf",
            # Another key announcement
            "https://www1.hkexnews.hk/listedco/listconews/sehk/2017/0518/ltn201705181073.pdf",
            # Court meeting / EGM results
            "https://www1.hkexnews.hk/listedco/listconews/sehk/2017/0623/ltn201706231038.pdf",
        ],
    },
    "Haier Electronics (01169.HK)": {
        "stock_code_old": "01169",
        "company_keywords": ["01169", "海尔电器", "Haier Electronics", "海爾電器"],
        "announcement_period": ("2020-01-01", "2020-12-31"),
        "known_urls": [],
    },
    "Razer (01337.HK)": {
        "stock_code_old": "01337",
        "company_keywords": ["01337", "雷蛇", "Razer", "Ouroboros"],
        "announcement_period": ("2021-06-01", "2022-06-30"),
        "known_urls": [],
    },
}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="HKEX Privatization Announcement Downloader")
    parser.add_argument("--case", help="Test case name (or 'all')", default="all")
    parser.add_argument("--output", default="../data/announcements")
    parser.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()
    base_dir = os.path.join(os.path.dirname(__file__), args.output)

    cases = TEST_CASES if args.case == "all" else {args.case: TEST_CASES.get(args.case)}
    if not cases:
        print(f"Unknown case: {args.case}")
        sys.exit(1)

    for case_name, case_info in cases.items():
        print(f"\n{'='*60}")
        print(f"Case: {case_name}")
        print(f"{'='*60}")

        save_dir = os.path.join(base_dir, case_info["stock_code_old"])
        os.makedirs(save_dir, exist_ok=True)

        # 1. Search via privatization category
        start_dt = datetime.strptime(case_info["announcement_period"][0], "%Y-%m-%d")
        end_dt = datetime.strptime(case_info["announcement_period"][1], "%Y-%m-%d")

        print(f"\n[Method 1] Searching privatization category...")
        results = search_by_company_name(
            case_info["company_keywords"], start_dt, end_dt
        )
        print(f"  Found {len(results)} privatization announcements")

        # 2. Download via known URLs (most reliable for delisted stocks)
        if case_info["known_urls"]:
            print(f"\n[Method 2] Downloading known announcement URLs...")
            for url in case_info["known_urls"]:
                ann = {
                    "date": "unknown",
                    "title": url.split("/")[-1],
                    "link": url,
                    "stock_code": case_info["stock_code_old"],
                    "stock_name": case_name,
                }
                print(f"  URL: {url}")
                if not args.dry_run:
                    result = download_pdf(ann, save_dir)
                    print(f"    -> {result['status']}")

        # 3. Download any found announcements
        if results:
            print(f"\n[Download] {len(results)} announcements found:")
            for r in results:
                print(f"  {r['date']} [{r.get('stock_code','')} {r.get('stock_name','')[:30]}] {r['title'][:80]}")
                if not args.dry_run:
                    result = download_pdf(r, save_dir)

        # Save index
        if results:
            idx_path = os.path.join(save_dir, "_index.json")
            with open(idx_path, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            print(f"\n  Index saved: {idx_path}")
