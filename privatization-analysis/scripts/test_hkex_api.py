#!/usr/bin/env python3
"""Test HKEX API for privatization announcements."""
import requests
import json
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/101.0.4951.67 Safari/537.36"
}

def parse_hkex_results(response_text):
    """Parse HKEX double-encoded JSON response."""
    t = response_text.strip()
    # First level: parse outer JSON
    obj = json.loads(t)
    result_str = obj.get("result", "[]")

    if isinstance(result_str, list):
        return result_str

    # result_str is a string containing JSON array
    # Unescape and parse
    s = result_str
    # Replace double-escaped chars
    s = s.replace('\\u2013', '-').replace('\\u0026', '-')
    s = s.replace('\\n', ' ').replace('\\r', ' ')
    s = s.replace('\\\\', '\\')

    # Try parsing directly
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass

    # Try removing outer quotes if present
    if s.startswith('"') and s.endswith('"'):
        s = s[1:-1]
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass

    # More aggressive: unescape the string
    try:
        s = s.encode('raw_unicode_escape').decode('unicode_escape')
        return json.loads(s)
    except:
        pass

    return []


# Test: Razer period
url = (
    "https://www1.hkexnews.hk/search/titleSearchServlet.do"
    "?sortDir=0&sortByOptions=DateTime&category=0&market=SEHK"
    "&stockId=-1&documentType=-1"
    "&fromDate=20211201&toDate=20220531"
    "&title=&searchType=1&t1code=10000&t2Gcode=7&t2code=17600"
    "&rowRange=100&lang=ZH"
)

resp = requests.get(url, headers=HEADERS, timeout=30)
results = parse_hkex_results(resp.text)

print(f"Total privatization announcements (Dec 2021 - May 2022): {len(results)}")
for r in results:
    code = r.get("STOCK_CODE", "")
    name = r.get("STOCK_NAME", "")
    dt = r.get("DATE_TIME", "")
    title = r.get("TITLE", "")
    link = r.get("FILE_LINK", "")
    print(f"  {dt[:10]} | {code} {name[:25]} | {title[:80]}")

# Also test for Belle (2017) and Haier (2020)
print("\n" + "=" * 60)
print("Belle period (Apr-Aug 2017):")
url2 = (
    "https://www1.hkexnews.hk/search/titleSearchServlet.do"
    "?sortDir=0&sortByOptions=DateTime&category=0&market=SEHK"
    "&stockId=-1&documentType=-1"
    "&fromDate=20170401&toDate=20170831"
    "&title=&searchType=1&t1code=10000&t2Gcode=7&t2code=17600"
    "&rowRange=200&lang=ZH"
)
resp2 = requests.get(url2, headers=HEADERS, timeout=30)
results2 = parse_hkex_results(resp2.text)
print(f"Total: {len(results2)}")
for r in results2:
    code = r.get("STOCK_CODE", "")
    name = r.get("STOCK_NAME", "")
    dt = r.get("DATE_TIME", "")
    title = r.get("TITLE", "")
    if "01880" in code or "百丽" in name or "Belle" in name:
        print(f"  >>> {dt[:10]} | {code} {name[:25]} | {title[:80]}")

print("\n" + "=" * 60)
print("Haier period (Jan-Dec 2020):")
url3 = (
    "https://www1.hkexnews.hk/search/titleSearchServlet.do"
    "?sortDir=0&sortByOptions=DateTime&category=0&market=SEHK"
    "&stockId=-1&documentType=-1"
    "&fromDate=20200101&toDate=20201231"
    "&title=&searchType=1&t1code=10000&t2Gcode=7&t2code=17600"
    "&rowRange=200&lang=ZH"
)
resp3 = requests.get(url3, headers=HEADERS, timeout=30)
results3 = parse_hkex_results(resp3.text)
print(f"Total: {len(results3)}")
for r in results3:
    code = r.get("STOCK_CODE", "")
    name = r.get("STOCK_NAME", "")
    dt = r.get("DATE_TIME", "")
    title = r.get("TITLE", "")
    if "01169" in code or "海尔" in name or "Haier" in name:
        print(f"  >>> {dt[:10]} | {code} {name[:25]} | {title[:80]}")
