#!/usr/bin/env python3
"""
Download the EARLIEST announcement for each completed case.
The initial proposal announcement (earliest by date) contains full pricing details.
"""
import json, os, requests, time, re, sys, glob
from datetime import datetime

SCAN_FILE = "G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data/all_privatization_cases.json"
PDF_DIR = "G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data/announcements_pdf_v2"
SUMMARY_FILE = "G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data/earliest_announcements.json"

os.makedirs(PDF_DIR, exist_ok=True)

# Get completed cases
sys.path.insert(0, "G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/scripts")
from db_manager import get_conn
conn = get_conn()
completed = {r["stock_code"] for r in conn.execute("SELECT stock_code FROM cases WHERE status='Completed'").fetchall()}
conn.close()

print(f"Completed cases in DB: {len(completed)}")

# Load scan data
with open(SCAN_FILE, "r", encoding="utf-8") as f:
    scan = json.load(f)

# Find earliest announcement for each completed case
earliest_map = {}
for c in scan["cases"]:
    code = c["stock_code"].split("<br/>")[0]
    if code not in completed:
        continue
    
    anns = c.get("announcements", [])
    if not anns:
        continue
    
    sorted_anns = sorted(anns, key=lambda x: x.get("date", ""))
    earliest = sorted_anns[0]
    
    # Only use if it has a valid link and title contains privatization keywords
    if earliest.get("link") and ("私有化" in earliest.get("title", "") or "撤銷" in earliest.get("title", "")):
        earliest_map[code] = earliest

print(f"Earliest announcements found: {len(earliest_map)}")

# Download
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
downloaded = 0
failed = 0
results = []

for i, (code, ann) in enumerate(sorted(earliest_map.items())):
    date = ann.get("date", "")
    link = ann.get("link", "")
    title = ann.get("title", "")
    
    fname = f"{code}_{date}.pdf"
    fpath = os.path.join(PDF_DIR, fname)
    
    if os.path.exists(fpath):
        results.append({"code": code, "date": date, "status": "exists", "title": title[:60], "file": fname})
        continue
    
    try:
        resp = requests.get(link, headers=headers, timeout=30)
        if resp.status_code == 200 and len(resp.content) > 10000:
            with open(fpath, "wb") as f:
                f.write(resp.content)
            kb = len(resp.content) // 1024
            results.append({"code": code, "date": date, "status": "success", "file": fname, "kb": kb})
            downloaded += 1
            print(f"  [{i+1}/{len(earliest_map)}] {code} OK ({kb}KB) — {title[:60]}")
        else:
            results.append({"code": code, "date": date, "status": f"HTTP{resp.status_code}", "title": title[:60]})
            failed += 1
    except Exception as e:
        results.append({"code": code, "date": date, "status": f"error: {e}", "title": title[:60]})
        failed += 1
    
    time.sleep(0.3)

# Save summary
with open(SUMMARY_FILE, "w", encoding="utf-8") as f:
    json.dump({"total": len(results), "downloaded": downloaded, "failed": failed, "results": results}, f, ensure_ascii=False, indent=2)

print(f"\nDownload complete: {downloaded} new, {failed} failed")
print(f"Total files in {PDF_DIR}: {len(glob.glob(os.path.join(PDF_DIR, '*.pdf')))}")
