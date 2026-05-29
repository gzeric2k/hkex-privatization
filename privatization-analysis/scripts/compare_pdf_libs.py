#!/usr/bin/env python3
"""
Compare pdfplumber vs PyMuPDF (fitz) for Chinese PDF text extraction.
Tests on Belle (01880) PDF where regex extraction failed.
"""
import sys, re, json

PDF_DIR = "G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data/announcements_pdf"

def try_pdfplumber(pdf_path):
    """Extract with pdfplumber."""
    import pdfplumber
    text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text += t + "\n"
        return text
    except:
        return ""

def try_pymupdf(pdf_path):
    """Extract with PyMuPDF (fitz)."""
    import fitz
    text = ""
    try:
        doc = fitz.open(pdf_path)
        for page in doc:
            t = page.get_text()
            if t:
                text += t + "\n"
        doc.close()
        return text
    except:
        return ""

def find_price_data(text, label):
    """Search for price-related info in extracted text."""
    patterns = {
        "HK$ per share": r'HK\s*\$[\s]*([\d,]+\.?\d*)',
        "每股作價": r'每股[\s]*作價',
        "要約價": r'要約價[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)',
        "溢價": r'溢價[\s]*約[\s]*([\d,]+\.?\d*)\s*%',
        "收市價": r'收市價[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)',
        "註銷價": r'註銷價[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)',
        "6.30": r'6\.30',
        "每股6": r'每股.*6[\.\s]*30',
    }
    
    print(f"\n=== {label} ===")
    print(f"Text length: {len(text)} chars")
    
    for name, pat in patterns.items():
        m = re.search(pat, text)
        if m:
            # Find context around match
            start = max(0, m.start() - 30)
            end = min(len(text), m.end() + 50)
            ctx = text[start:end].replace('\n', ' ').strip()
            print(f"  [{name}] FOUND: ...{ctx}...")
    
    # Print lines with price keywords
    for line in text.split('\n'):
        line_s = line.strip()
        if any(kw in line_s for kw in ['HK$', '6.30', '6 . 3 0', '每股', '溢價', '要約價']):
            print(f"  LINE: {line_s[:120]}")


# Test files
test_files = [
    ("01880 (Belle)", "01880_2017-07-26.pdf"),
    ("01169 (Haier)", "01169_2020-12-20.pdf"),
    ("01337 (Razer)", "01337_2021-12-02.pdf"),
    ("00606 (China Grain)", "00606_2020-02-28.pdf"),
    ("00161 (AVIC)", "00161_2020-04-17.pdf"),
]

for name, fname in test_files:
    path = f"{PDF_DIR}/{fname}"
    print(f"\n{'='*60}")
    print(f"TESTING: {name}")
    print(f"{'='*60}")
    
    p_text = try_pdfplumber(path)
    f_text = try_pymupdf(path)
    
    find_price_data(p_text, "PDFPLUMBER")
    find_price_data(f_text, "PYMuPDF")
    
    # Compare extracted text quality for first 500 chars
    print(f"\n  pdfplumber first 500: {p_text[:500][:100]}...")
    print(f"  PyMuPDF first 500:    {f_text[:500][:100]}...")
