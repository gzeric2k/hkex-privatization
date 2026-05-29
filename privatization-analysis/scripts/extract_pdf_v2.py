#!/usr/bin/env python3
"""
PDF Data Extraction v2 — Using PyMuPDF (fitz)
Better regex patterns targeting HK privatization PDF standards:
- 註銷價 = cancellation price (the actual offer price in legal docs)
- 計劃股份 = scheme shares
- 收市價 = closing price
- 溢價 = premium
"""
import json
import os
import re
import glob
import sys
from datetime import datetime

PDF_DIR = "G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data/announcements_pdf"
SUMMARY_FILE = "G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data/pdf_extraction_v2.json"

def extract_with_pymupdf(pdf_path):
    """Extract text using PyMuPDF, fallback to pdfplumber."""
    text = ""
    try:
        import fitz
        doc = fitz.open(pdf_path)
        for page in doc:
            t = page.get_text()
            if t:
                text += t + "\n"
        doc.close()
    except:
        pass
    
    if len(text) < 100:
        try:
            import pdfplumber
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    t = page.extract_text()
                    if t:
                        text += t + "\n"
        except:
            pass
    
    return text


def extract_data(text):
    """Extract privatization data from text."""
    result = {}
    
    if len(text) < 100:
        result["scanned"] = True
        return result
    
    result["scanned"] = False
    result["text_len"] = len(text)
    
    # Normalize: remove excess whitespace
    t = re.sub(r'\s+', ' ', text)
    
    # 1. OFFER PRICE: Look for 註銷價 (cancellation price) - the legal term for offer price
    pat_offer = r'註銷價[^。]*?(\d[\d,]*\.?\d*)\s*港元'
    m = re.search(pat_offer, t)
    if m:
        result["price"] = float(m.group(1).replace(",", ""))
    
    # Also try: 每股.*?(\d[\d,]*\.?\d*)\s*港元
    if "price" not in result:
        pat2 = r'每股[^。]*?(\d[\d,]*\.?\d*)\s*港元'
        m = re.search(pat2, t)
        if m:
            result["price"] = float(m.group(1).replace(",", ""))
    
    # 2. PREMIUM: Look for premium percentage after 溢價
    # Razer format: "溢價約55.8%"
    pat_prem = r'溢價[^%]*?(\d[\d,]*\.?\d*)\s*%'
    matches = re.findall(pat_prem, t)
    if matches:
        # First match is usually the headline premium vs undisturbed date
        result["premium"] = float(matches[0].replace(",", ""))
        # Store all premiums found for reference
        result["premiums_all"] = [float(m.replace(",", "")) for m in matches[:5]]
    
    # 3. LAST CLOSE: Look for 收市價 after 最後交易日
    pat_close = r'最後交易日[^。]*?收市價[^.]*?(\d[\d,]*\.?\d*)'
    m = re.search(pat_close, t)
    if not m:
        pat_close2 = r'收市價[^。]*?(\d[\d,]*\.?\d*)\s*港元'
        m = re.search(pat_close2, t)
    if m:
        result["last_close"] = float(m.group(1).replace(",", ""))
    
    # 4. UNDISTURBED PRICE (pre-announcement reference)
    pat_undisturbed = r'不受干擾日期[^。]*?收市價[^.]*?(\d[\d,]*\.?\d*)'
    m = re.search(pat_undisturbed, t)
    if m:
        result["undisturbed_price"] = float(m.group(1).replace(",", ""))
    
    # 5. VOTING: Look for court meeting/EGM approval percentage
    pat_vote = r'([\d]+\.?\d{2})\s*%\s*.*?投[票資]'
    m = re.search(pat_vote, t)
    if not m:
        pat_vote2 = r'投票[^%]*?([\d]+\.?\d*)\s*%'
        m = re.search(pat_vote2, t)
    if m:
        try:
            result["voting_pct"] = float(m.group(1))
        except:
            pass
    
    # Also try format: "約99.78%贊成"
    if "voting_pct" not in result:
        pat_vote3 = r'約\s*([\d]+\.\d{2})\s*%\s*(贊成|通過)'
        m = re.search(pat_vote3, t)
        if m:
            result["voting_pct"] = float(m.group(1))
    
    # 6. OFFEROR NAME
    pat_offeror = r'由\s*([^，。]{3,60}?)\s*（.*?「\s*要約人\s*」'
    m = re.search(pat_offeror, t)
    if m:
        result["offeror"] = m.group(1).strip()[:80]
    if "offeror" not in result:
        pat_offeror2 = r'要約人\s*「\s*([^」]{3,60}?)」'
        m = re.search(pat_offeror2, t)
        if m:
            result["offeror"] = m.group(1).strip()[:80]
    
    # 7. LEGAL BASIS
    for pat, label in [
        (r'第\s*86\s*條', 'Section 86 (Cayman)'),
        (r'第\s*99\s*條', 'Section 99 (Bermuda)'),
        (r'第\s*673\s*條', 'Section 673 (HK CO)'),
        (r'第\s*674\s*條', 'Section 674 (HK CO)'),
    ]:
        if re.search(pat, t):
            result["legal"] = label
            break
    
    # 8. TOTAL VALUE
    pat_value = r'(?:總代價|交易金額)[^0-9]*?(\d[\d,]*\.?\d*)\s*(?:億|億港元|港幣)'
    m = re.search(pat_value, t)
    if m:
        result["total_value_bn"] = float(m.group(1).replace(",", ""))
    
    return result


def process_all():
    pdfs = sorted(glob.glob(os.path.join(PDF_DIR, "*.pdf")))
    print(f"Processing {len(pdfs)} PDFs with PyMuPDF v2...\n")
    
    results = []
    stats = {"price": 0, "premium": 0, "close": 0, "voting": 0, "offeror": 0, "legal": 0, "scanned": 0}
    
    for i, path in enumerate(pdfs):
        code = os.path.basename(path).split("_")[0]
        text = extract_with_pymupdf(path)
        data = extract_data(text)
        data["code"] = code
        
        results.append(data)
        
        if data.get("scanned"):
            stats["scanned"] += 1
            print(f"  [{i+1}/{len(pdfs)}] {code} SCANNED (0 text)")
        else:
            p = data.get("price")
            pr = data.get("premium")
            v = data.get("voting_pct")
            l = data.get("legal", "")
            
            if p: stats["price"] += 1
            if pr: stats["premium"] += 1
            if data.get("last_close"): stats["close"] += 1
            if v: stats["voting"] += 1
            if data.get("offeror"): stats["offeror"] += 1
            if l: stats["legal"] += 1
            
            p_str = f"HK${p}" if p else "?"
            pr_str = f"prem={pr}%" if pr else ""
            v_str = f"vote={v}%" if v else ""
            print(f"  [{i+1}/{len(pdfs)}] {code} price={p_str} {pr_str} {v_str} legal={l[:20]}")
    
    # Save
    output = {
        "extracted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(results),
        "stats": stats,
        "results": results,
    }
    with open(SUMMARY_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    
    print(f"\n{'='*60}")
    print(f"EXTRACTION V2 SUMMARY")
    print(f"{'='*60}")
    print(f"Total:        {stats['price']}/{len(pdfs)} price")
    print(f"Premium:      {stats['premium']}/{len(pdfs)}")
    print(f"Last Close:   {stats['close']}/{len(pdfs)}")
    print(f"Voting:       {stats['voting']}/{len(pdfs)}")
    print(f"Offeror:      {stats['offeror']}/{len(pdfs)}")
    print(f"Legal Basis:  {stats['legal']}/{len(pdfs)}")
    print(f"Scanned (OCR needed): {stats['scanned']}/{len(pdfs)}")
    print(f"\nSaved: {SUMMARY_FILE}")


if __name__ == "__main__":
    process_all()
