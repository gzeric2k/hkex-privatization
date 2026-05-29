#!/usr/bin/env python3
"""
Step 1: For all 126 completed privatization cases, find the best announcement
(Prioritize the initial privatization proposal which contains price/offeror detail)
Then download PDFs and extract data.
"""
import json
import os
import re
import sys
import requests
import time
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from db_manager import get_conn, init_db, upsert_case, save_analysis_run

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCAN_FILE = os.path.join(BASE_DIR, "data", "all_privatization_cases.json")
PDF_DIR = os.path.join(BASE_DIR, "data", "announcements_pdf")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/101.0.4951.67 Safari/537.36"
}

# — Step 1: Find the best announcement for each case —


def find_best_announcements():
    """
    For each completed case, find the announcement most likely to contain
    privatization details (price, offeror, method).
    
    Priority:
    1. Has HK$ price in title (e.g. "每股作價HK$6.30")
    2. Contains "私有化" + "聯合公告" (initial proposal)
    3. Has the most informative title
    """
    with open(SCAN_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Get completed cases from DB
    conn = get_conn()
    completed = conn.execute(
        "SELECT stock_code, company_name FROM cases WHERE status = 'Completed'"
    ).fetchall()
    conn.close()
    
    completed_codes = {r["stock_code"]: r["company_name"] for r in completed}
    print(f"Total completed cases in DB: {len(completed_codes)}")

    # For each completed case, find all announcements
    cases_data = {}
    for c in data.get("cases", []):
        code = c["stock_code"]
        # Handle multi-code entries
        primary_code = code.split("<br/>")[0]
        if primary_code in completed_codes:
            if primary_code not in cases_data:
                cases_data[primary_code] = {
                    "stock_code": primary_code,
                    "company_name": completed_codes[primary_code],
                    "all_announcements": [],
                }
            cases_data[primary_code]["all_announcements"].extend(c.get("announcements", []))

    print(f"Cases with announcements found: {len(cases_data)}")

    # Score and select best announcement for each
    selected = []
    for code, info in sorted(cases_data.items()):
        anns = info["all_announcements"]
        if not anns:
            continue

        # Score each announcement
        scored = []
        for a in anns:
            title = a.get("title", "")
            score = 0
            # +5: has HK$ price in title
            if re.search(r'HK\$[\d.]+', title):
                score += 5
            if re.search(r'每股.*作價.*[\d.]+', title):
                score += 5
            if re.search(r'[\d.]+港元', title):
                score += 3
            # +3: has "私有化" AND "聯合公告" (initial proposal)
            if "私有化" in title and "聯合公告" in title:
                score += 3
            # +2: has "私有化" 
            if "私有化" in title:
                score += 2
            # +1: has "建議" (proposal)
            if "建議" in title:
                score += 1
            # -2: is just a delay/reminder notice
            if "延遲" in title:
                score -= 2
            if "寄發" in title:
                score -= 1
            if "獨立財務顧問" in title:
                score -= 1
            
            scored.append((score, a))

        # Get the best announcement
        scored.sort(key=lambda x: -x[0])
        best = scored[0][1]

        # Try to extract price from title
        price = extract_price_from_title(best.get("title", ""))

        selected.append({
            "stock_code": code,
            "company": info["company_name"],
            "best_date": best.get("date", ""),
            "best_title": best.get("title", ""),
            "best_link": best.get("link", ""),
            "extracted_price": price,
            "score": scored[0][0],
            "total_anns": len(anns),
        })

    return selected


def extract_price_from_title(title):
    """Try to extract offer price from announcement title."""
    patterns = [
        r'HK\$[\s]*([\d,]+\.?\d*)',
        r'每股[\s]*作價[\s]*HK\$[\s]*([\d,]+\.?\d*)',
        r'每股[\s]*([\d,]+\.?\d*)[\s]*港元',
        r'([\d,]+\.?\d*)[\s]*港元[\s]*每股',
    ]
    for pat in patterns:
        m = re.search(pat, title)
        if m:
            return float(m.group(1).replace(",", ""))
    return None


# — Step 2: Download PDFs —


def download_best_pdfs(selected, max_downloads=126):
    """Download the best PDF for each case."""
    os.makedirs(PDF_DIR, exist_ok=True)
    results = []

    for i, s in enumerate(selected[:max_downloads]):
        code = s["stock_code"]
        link = s["best_link"]
        if not link:
            continue

        fname = f"{code}_{s['best_date']}.pdf"
        fpath = os.path.join(PDF_DIR, fname)

        if os.path.exists(fpath):
            print(f"  [{i+1}/{max_downloads}] {code} EXISTS")
            results.append({**s, "pdf_path": fpath, "status": "exists"})
            continue

        try:
            resp = requests.get(link, headers=HEADERS, timeout=30)
            if resp.status_code == 200 and len(resp.content) > 10000:
                with open(fpath, "wb") as f:
                    f.write(resp.content)
                print(f"  [{i+1}/{max_downloads}] {code} OK ({len(resp.content)//1024}KB)")
                results.append({**s, "pdf_path": fpath, "status": "success"})
            else:
                print(f"  [{i+1}/{max_downloads}] {code} FAIL (HTTP {resp.status_code})")
                results.append({**s, "pdf_path": None, "status": "failed"})
        except Exception as e:
            print(f"  [{i+1}/{max_downloads}] {code} ERROR ({e})")
            results.append({**s, "pdf_path": None, "status": "error"})

        time.sleep(0.3)

    return results


# — Step 3: Summary Report —


def print_summary(selected):
    """Print a summary of what we found."""
    with_price = [s for s in selected if s["extracted_price"]]
    without_price = [s for s in selected if not s["extracted_price"]]

    print(f"\n{'='*60}")
    print(f"ANNOUNCEMENT ANALYSIS SUMMARY")
    print(f"{'='*60}")
    print(f"Total completed cases:     {len(selected)}")
    print(f"Price extractable from title: {len(with_price)} ({len(with_price)/len(selected)*100:.1f}%)")
    print(f"Price NOT in title:        {len(without_price)} (need PDF extraction)")
    print()

    # Save summary
    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(selected),
        "with_price_in_title": len(with_price),
        "need_pdf_extraction": len(without_price),
        "cases": selected,
    }

    summary_path = os.path.join(BASE_DIR, "data", "best_announcements.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"Saved: {summary_path}")
    print()

    # Print cases with prices already found
    print(f"=== CASES WITH PRICE IN TITLE ({len(with_price)}) ===")
    for s in sorted(with_price, key=lambda x: x["stock_code"]):
        print(f"  {s['stock_code']:<8} {s['extracted_price']:<8} {s['company'][:30]}")

    print(f"\n=== CASES NEEDING PDF EXTRACTION ({len(without_price)}) ===")
    for s in sorted(without_price, key=lambda x: x["stock_code"]):
        print(f"  {s['stock_code']:<8} {s['company'][:30]} (score={s['score']}) [{s['best_title'][:60]}]")


if __name__ == "__main__":
    print("Step 1: Finding best announcements for 126 completed cases...")
    print("=" * 60)

    selected = find_best_announcements()
    print_summary(selected)

    print(f"\n{'='*60}")
    print("Step 2: Downloading PDFs (best announcement per case)...")
    print("=" * 60)

    download_results = download_best_pdfs(selected)

    success = sum(1 for r in download_results if r["status"] == "success")
    exists = sum(1 for r in download_results if r["status"] == "exists")
    failed = sum(1 for r in download_results if r["status"] in ("failed", "error"))

    print(f"\nDownload complete: {success} new, {exists} existed, {failed} failed")
    print(f"PDFs saved to: {PDF_DIR}")
