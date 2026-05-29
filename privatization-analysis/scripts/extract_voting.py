#!/usr/bin/env python3
"""
Extract voting results from Court Meeting / EGM Results announcements.
These are typically separate from the initial proposal.
"""
import json, os, requests, time, sys, glob, re
import fitz

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from db_manager import get_conn, upsert_case

SCAN_FILE = "../data/all_privatization_cases.json"
VOTE_PDF_DIR = "../data/announcements_vote_pdf"
os.makedirs(VOTE_PDF_DIR, exist_ok=True)

# Get completed cases
conn = get_conn()
completed = {r["stock_code"] for r in conn.execute("SELECT stock_code FROM cases WHERE status='Unknown'").fetchall()}
conn.close()

with open(SCAN_FILE, "r", encoding="utf-8") as f:
    scan = json.load(f)

headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

vote_results = []
downloaded = 0
total = 0

for c in scan["cases"]:
    code = c["stock_code"].split("<br/>")[0]
    if code not in completed:
        continue
    
    anns = sorted(c.get("announcements", []), key=lambda x: x.get("date", ""))
    
    # Find voting result announcements (not the initial proposal)
    vote_anns = [a for a in anns if any(kw in a.get("title", "") for kw in ["結果", "通過", "批准"])]
    
    if not vote_anns:
        continue
    
    total += 1
    # Pick the first voting result announcement
    vote_ann = vote_anns[0]
    date = vote_ann["date"]
    link = vote_ann["link"]
    
    fname = f"{code}_{date}_vote.pdf"
    fpath = os.path.join(VOTE_PDF_DIR, fname)
    
    # Download if needed
    if not os.path.exists(fpath):
        try:
            resp = requests.get(link, headers=headers, timeout=30)
            if resp.status_code == 200 and len(resp.content) > 5000:
                with open(fpath, "wb") as f:
                    f.write(resp.content)
                downloaded += 1
        except:
            pass
        time.sleep(0.3)
    
    # Extract voting percentage
    if os.path.exists(fpath):
        try:
            text = ""
            doc = fitz.open(fpath)
            for page in doc:
                text += page.get_text() + "\n"
            doc.close()
            
            t = re.sub(r'\s+', ' ', text)
            
            # Try various patterns
            vote_pct = None
            
            # Pattern: "99.78%" near "贊成" or "通過"
            m = re.search(r'([\d]+\.\d{1,2})\s*%\s*.*?(?:贊成|通過|批准)', t)
            if m:
                v = float(m.group(1))
                if 50 <= v <= 100:
                    vote_pct = v
            
            # Pattern: "贊成.*票.*占.*[\d.]+%"
            if not vote_pct:
                m = re.search(r'贊成[^。]*?([\d]+\.?\d*)\s*%', t)
                if m:
                    v = float(m.group(1))
                    if 50 <= v <= 100:
                        vote_pct = v
            
            vote_results.append({"code": code, "voting_pct": vote_pct, "date": date, "file": fname})
            
            if vote_pct:
                case = {"stock_code": code, "voting_approval_pct": vote_pct}
                upsert_case(case)
                print(f"  {code}: vote={vote_pct}% (from {date})")
        except Exception as e:
            vote_results.append({"code": code, "voting_pct": None, "error": str(e)})

print(f"\nFound voting announcements for: {total} cases")
print(f"Downloaded: {downloaded} new PDFs")
print(f"Voting extracted: {sum(1 for r in vote_results if r['voting_pct'])}/{total}")

# Save
with open("../data/voting_extraction.json", "w", encoding="utf-8") as f:
    json.dump(vote_results, f, ensure_ascii=False, indent=2)
