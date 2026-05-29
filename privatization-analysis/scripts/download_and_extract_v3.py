#!/usr/bin/env python3
"""
Download initial proposal PDFs (earliest with '私有化' + '聯合公告')
Then extract data and update database.
"""
import json, os, requests, time, sys, glob, re
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from db_manager import get_conn, upsert_case

SCAN_FILE = "../data/all_privatization_cases.json"
PDF_DIR = "../data/announcements_pdf_v3"
SUMMARY_FILE = "../data/pdf_extraction_v3.json"

os.makedirs(PDF_DIR, exist_ok=True)

# Step 1: Identify correct initial proposals
conn = get_conn()
completed = {r["stock_code"] for r in conn.execute("SELECT stock_code FROM cases WHERE status='Unknown'").fetchall()}
conn.close()

with open(SCAN_FILE, "r", encoding="utf-8") as f:
    scan = json.load(f)

selected = {}
for c in scan["cases"]:
    code = c["stock_code"].split("<br/>")[0]
    if code not in completed:
        continue
    anns = c.get("announcements", [])
    if not anns:
        continue
    sorted_anns = sorted(anns, key=lambda x: x.get("date", ""))
    
    found = None
    # Primary: earliest with '私有化' + '聯合公告'
    for a in sorted_anns:
        t = a.get("title", "")
        if "私有化" in t and "聯合公告" in t:
            found = a
            break
    # Fallback 1: earliest with '私有化'
    if not found:
        for a in sorted_anns:
            if "私有化" in a.get("title", ""):
                found = a
                break
    # Fallback 2: earliest with '撤銷' + '上市'
    if not found:
        for a in sorted_anns:
            t = a.get("title", "")
            if "撤銷" in t and "上市" in t:
                found = a
                break
    if found:
        selected[code] = found

print(f"Cases: {len(selected)}")
print(f"With '私有化'+'聯合公告': {sum(1 for v in selected.values() if '私有化' in v.get('title','') and '聯合公告' in v.get('title',''))}")
print()

# Step 2: Download
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
downloaded = 0

for i, (code, ann) in enumerate(sorted(selected.items())):
    date = ann["date"]
    link = ann["link"]
    fname = f"{code}_{date}.pdf"
    fpath = os.path.join(PDF_DIR, fname)
    
    if os.path.exists(fpath):
        continue
    
    try:
        resp = requests.get(link, headers=headers, timeout=30)
        if resp.status_code == 200 and len(resp.content) > 10000:
            with open(fpath, "wb") as f:
                f.write(resp.content)
            downloaded += 1
    except:
        pass
    time.sleep(0.3)

print(f"Downloaded: {downloaded} new")
total_pdfs = len(glob.glob(os.path.join(PDF_DIR, "*.pdf")))
print(f"Total files: {total_pdfs}")
print()

# Step 3: Extract with PyMuPDF
try:
    import fitz
except:
    print("PyMuPDF not available")
    sys.exit(1)

results = []
for i, fname in enumerate(sorted(glob.glob(os.path.join(PDF_DIR, "*.pdf")))):
    code = os.path.basename(fname).split("_")[0]
    
    text = ""
    doc = fitz.open(fname)
    for page in doc:
        text += page.get_text() + "\n"
    doc.close()
    
    t = re.sub(r'\s+', ' ', text)
    r = {"code": code, "text_len": len(text)}
    
    # Price: 註銷價 or 每股 HK$
    m = re.search(r'註銷價[^。]*?(\d[\d,]*\.?\d*)\s*港元', t)
    if m: r["price"] = float(m.group(1).replace(",",""))
    if "price" not in r:
        m = re.search(r'每股[^。]*?(\d[\d,]*\.?\d*)\s*港元', t)
        if m: r["price"] = float(m.group(1).replace(",",""))
    
    # Premium
    m = re.search(r'溢價[^%]*?(\d[\d,]*\.?\d*)\s*%', t)
    if m: r["premium"] = float(m.group(1).replace(",",""))
    
    # Last close
    m = re.search(r'最後交易日[^。]*?收市價[^.]*?(\d[\d,]*\.?\d*)', t)
    if m: r["last_close"] = float(m.group(1).replace(",",""))
    
    # Voting
    m = re.search(r'([\d]+\.\d{1,2})\s*%\s*(?:的)*[投票]', t)
    if m:
        v = float(m.group(1))
        if 50 <= v <= 100:
            r["voting"] = v
    
    # Legal basis
    for pat, label in [(r'第\s*86\s*條', 'Section 86 (Cayman)'),
                        (r'第\s*99\s*條', 'Section 99 (Bermuda)'),
                        (r'第\s*673\s*條', 'Section 673 (HK CO)')]:
        if re.search(pat, t):
            r["legal"] = label
            break
    
    # Offeror
    m = re.search(r'由\s*([^，。]{3,60}?)\s*[（(].*?[」」]?\s*要約人', t)
    if m: r["offeror"] = m.group(1).strip()[:60]
    
    results.append(r)

# Stats
stats = {"price": 0, "premium": 0, "close": 0, "voting": 0, "legal": 0}
for r in results:
    if r.get("price"): stats["price"] += 1
    if r.get("premium"): stats["premium"] += 1
    if r.get("last_close"): stats["close"] += 1
    if r.get("voting"): stats["voting"] += 1
    if r.get("legal"): stats["legal"] += 1

print(f"Extraction results:")
print(f"  Price:   {stats['price']}/{len(results)}")
print(f"  Premium: {stats['premium']}/{len(results)}")
print(f"  Close:   {stats['close']}/{len(results)}")
print(f"  Voting:  {stats['voting']}/{len(results)}")
print(f"  Legal:   {stats['legal']}/{len(results)}")

# Save
with open(SUMMARY_FILE, "w", encoding="utf-8") as f:
    json.dump({"total": len(results), "stats": stats, "results": results}, f, ensure_ascii=False, indent=2)

# Update DB
db_updated = 0
for r in results:
    code = r["code"]
    case = {"stock_code": code}
    
    if r.get("price") and 0.01 <= r["price"] <= 100:
        case["offer_price_hkd"] = r["price"]
    if r.get("premium") and 1 <= r["premium"] <= 200:
        case["premium_pct"] = r["premium"]
    if r.get("last_close"):
        case["last_close_price_hkd"] = r["last_close"]
    if r.get("voting"):
        case["voting_approval_pct"] = r["voting"]
    if r.get("legal"):
        lb = r["legal"]
        if "Cayman" in lb: case["method"] = "Scheme of Arrangement (Section 86, Cayman Islands)"
        elif "Bermuda" in lb: case["method"] = "Scheme of Arrangement (Section 99, Bermuda)"
        elif "HK CO" in lb: case["method"] = "Scheme of Arrangement (Section 673/674, HK CO)"
    if r.get("offeror"):
        case["offeror"] = r["offeror"][:80]
    
    upsert_case(case)
    db_updated += 1

print(f"DB updated: {db_updated} cases")
