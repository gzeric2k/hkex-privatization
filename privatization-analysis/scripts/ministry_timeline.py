#!/usr/bin/env python3
"""
Extract ministry-level approval timelines for 21 MOFCOM cases.
Scans: 1) HKEX announcement titles (JSON)  2) PDF bodies for approval dates
"""
import json, re, sys, os, sqlite3
import fitz
sys.stdout.reconfigure(encoding='utf-8')

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Ministry keywords
MINISTRIES = {
    '国资委/SASAC': [r'国资委', r'國資委', r'SASAC'],
    '发改委/NDRC': [r'发改委', r'發改委', r'NDRC', r'發展和改革'],
    '商务部/MOFCOM': [r'商务厅', r'商務廳', r'商务部', r'商務部', r'MOFCOM'],
    '外管局/SAFE': [r'外管局', r'外汇', r'外匯', r'SAFE'],
    '反垄断/SAMR': [r'反垄断', r'反壟斷', r'市监总局', r'市場監管', r'SAMR'],
    '证监会/CSRC': [r'证监会', r'證監會', r'CSRC'],
}

MOFCOM_CODES = ['00489','00816','00906','00908','00958','01296','01381','01438',
                '01558','01639','01787','01829','02006','02115','02303','02688',
                '02698','02868','03378','03386','09977']

def find_all_pdfs(code):
    """Find all PDFs for a given stock code."""
    pdfs = []
    pdf_dirs = ['data/failed_pdfs', 'data/announcements_pdf_v3', 'data/announcements_pdf',
                'data/announcements_pdf_v2', 'data/announcements_extract', 'data/pdfs_initial']
    for d in pdf_dirs:
        path = os.path.join(BASE, d)
        if os.path.isdir(path):
            for f in os.listdir(path):
                if f.startswith(code + '_') and f.endswith('.pdf'):
                    pdfs.append(os.path.join(path, f))
    return pdfs

def scan_titles(announcements):
    """Scan announcement titles for ministry approval dates."""
    timeline = {}  # ministry -> [(date, snippet)]
    for a in announcements:
        title = a.get('title', '')
        date = a.get('date', '')
        title_clean = re.sub(r'[\r\n]+', ' ', title)
        
        for ministry, patterns in MINISTRIES.items():
            for pattern in patterns:
                m = re.search(pattern, title_clean)
                if m:
                    # Look for approval/完成/达成 keywords nearby
                    nearby = title_clean[max(0,m.start()-30):min(len(title_clean),m.end()+80)]
                    if any(kw in nearby for kw in ['批准', '完成', '达成', '達成', '備案', '备案', '獲', '获', '提交']):
                        if ministry not in timeline:
                            timeline[ministry] = []
                        timeline[ministry].append((date, nearby[:120]))
                    break
    return timeline

def scan_pdfs(code, max_pdfs=3):
    """Scan PDF bodies for ministry approval dates."""
    pdfs = find_all_pdfs(code)[:max_pdfs]
    findings = {}  # ministry -> [(pdf_date, snippet)]
    
    for pdf_path in pdfs:
        try:
            doc = fitz.open(pdf_path)
            text = ''
            for p in doc:
                text += p.get_text()[:3000]
            doc.close()
            
            # Extract PDF date from filename
            pdf_date = re.search(r'_(\d{4}-\d{2}-\d{2})', pdf_path)
            pdf_date = pdf_date.group(1) if pdf_date else ''
            
            for ministry, patterns in MINISTRIES.items():
                for pattern in patterns:
                    for m in re.finditer(pattern, text[:20000]):
                        ctx = text[max(0,m.start()-50):min(len(text),m.end()+100)]
                        ctx = re.sub(r'\s+', ' ', ctx)
                        if any(kw in ctx for kw in ['批准', '完成', '达成', '達成', '備案', '备案', '獲', '获', '通過']):
                            if ministry not in findings:
                                findings[ministry] = []
                            findings[ministry].append((pdf_date, ctx[:120]))
                            break
        except:
            pass
    
    return findings

# Load JSON data
with open(os.path.join(BASE, 'data', 'all_privatization_cases.json'), 'r', encoding='utf-8') as f:
    data = json.load(f)

# Run for all 21 cases
print("=" * 90)
print(f"{'代码':>6s} {'公司':16s} | 审批时间线")
print("=" * 90)

for code in MOFCOM_CODES:
    # Find case in JSON
    case_data = None
    for c in data['cases']:
        if c.get('stock_code') == code:
            case_data = c
            break
    
    if not case_data:
        print(f"\n{code}: NOT FOUND in JSON")
        continue
    
    name = case_data.get('stock_name', '?') or case_data.get('company_name', '?')
    name = re.sub(r'\s*N\d{4}.*', '', name)[:20]
    anns = case_data.get('announcements', [])
    
    # 1. Scan titles
    title_timeline = scan_titles(anns)
    
    # 2. If insufficient data, scan PDFs
    pdf_timeline = {}
    if len(title_timeline) < 3:
        pdf_timeline = scan_pdfs(code)
    
    # Merge
    merged = {}
    for src in [title_timeline, pdf_timeline]:
        for ministry, entries in src.items():
            if ministry not in merged:
                merged[ministry] = []
            merged[ministry].extend(entries)
    
    # Print
    print(f"\n{'─'*90}")
    print(f"  {code} — {name}")
    print(f"{'─'*90}")
    
    if not merged:
        print(f"    (审批日期未在公告标题或PDF中找到)")
        continue
    
    # Sort ministries by first approval date
    sorted_ministries = sorted(merged.items(), key=lambda x: min(e[0] for e in x[1]) if x[1] else '9999')
    
    for ministry, entries in sorted_ministries:
        # Deduplicate and sort by date
        unique = sorted(set((e[0], e[1][:80]) for e in entries))
        for date, snippet in unique:
            # Clean snippet
            snippet = re.sub(r'\s+', ' ', snippet).strip()
            print(f"    {date}  [{ministry}]  {snippet}")

print(f"\n{'='*90}")
print("完成")
