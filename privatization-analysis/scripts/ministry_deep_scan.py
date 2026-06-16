#!/usr/bin/env python3
"""
Deep scan: read PDF bodies of condition-fulfillment announcements to find 
specific ministry approval dates for all 21 MOFCOM cases.
"""
import json, re, sys, os, urllib.request, time
import fitz
sys.stdout.reconfigure(encoding='utf-8')

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Ministry patterns for PDF body scanning
MINISTRY_PATTERNS = {
    '国资委': [r'(?:绵阳市|四川省|山东省|广东省|福建省|國務院)?\s*国[资資]委', r'SASAC'],
    '发改委': [r'(?:国家|中國|四川省|山东省|广东省|福建省)?\s*发[展發]改[委會]', r'NDRC'],
    '商务部/商务厅': [r'(?:国家|中國|四川省|山东省|广东省|福建省)?\s*商[务務][部廳]', r'MOFCOM'],
    '外管局': [r'(?:国家|中國|四川省|山东省|广东省|福建省)?\s*外[汇匯]管[理局]', r'SAFE'],
    '反垄断局': [r'(?:国家|市場|市场)监[管督].*总[局署]', r'SAMR'],
    '证监会': [r'(?:中国|中國)?\s*证[监監]会', r'CSRC'],
}

APPROVAL_KW = ['完成', '批准', '獲批', '获批', '備案', '备案', '登记', '登記', '達成', '达成', '取得', '出具']

def download_pdf(url, code, date):
    """Download a specific PDF."""
    out_dir = os.path.join(BASE, 'data', 'mofcom_pdfs')
    os.makedirs(out_dir, exist_ok=True)
    fname = f"{code}_{date}.pdf"
    out_path = os.path.join(out_dir, fname)
    if os.path.exists(out_path):
        return out_path
    try:
        urllib.request.urlretrieve(url, out_path)
        time.sleep(0.3)
        return out_path
    except:
        return None

def extract_approval_dates(text, pdf_date_hint):
    """Extract specific ministry approval dates from PDF text."""
    findings = {}
    
    # Look for date patterns near ministry mentions
    date_pattern = r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日'
    date_pattern2 = r'(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})[日]?'
    date_pattern3 = r'於\s*(\d{4})\s*年\s*(\d{1,2})\s*月'
    
    for ministry, patterns in MINISTRY_PATTERNS.items():
        for pattern in patterns:
            for m in re.finditer(pattern, text[:30000]):
                ctx_start = max(0, m.start() - 200)
                ctx_end = min(len(text), m.end() + 150)
                ctx = text[ctx_start:ctx_end]
                ctx = re.sub(r'\s+', ' ', ctx)
                
                # Check if this is about approval (not just listing requirements)
                has_approval = any(kw in ctx for kw in APPROVAL_KW)
                
                if has_approval:
                    # Try to find a date in the context
                    dates_found = []
                    for dp in [date_pattern, date_pattern2, date_pattern3]:
                        for dm in re.finditer(dp, ctx):
                            try:
                                y, mo, d = dm.groups()
                                if len(d) <= 2:  # validate
                                    dates_found.append(f"{y}-{mo.zfill(2)}-{d.zfill(2)}")
                            except:
                                pass
                    
                    date_str = dates_found[0] if dates_found else pdf_date_hint
                    
                    if ministry not in findings:
                        findings[ministry] = []
                    findings[ministry].append((date_str, ctx[:150]))
    
    return findings

# Load JSON data
with open(os.path.join(BASE, 'data', 'all_privatization_cases.json'), 'r', encoding='utf-8') as f:
    data = json.load(f)

MOFCOM_CODES = ['00489','00816','00906','00908','00958','01296','01381','01438',
                '01558','01639','01787','01829','02006','02115','02303','02688',
                '02698','02868','03378','03386','09977']

# Process each case
results = {}

for c in data['cases']:
    code = c.get('stock_code','')
    if code not in MOFCOM_CODES:
        continue
    
    name = c.get('stock_name','?') or c.get('company_name','?')
    name = re.sub(r'\s*N\d{4}.*', '', name)[:25]
    anns = sorted(c.get('announcements',[]), key=lambda x: x.get('date',''))
    
    print(f"\n{'='*60}")
    print(f"  {code} — {name}")
    print(f"{'='*60}")
    
    # Strategy: find key PDFs to scan
    pdfs_to_scan = []
    
    # 1. Initial proposal (lists requirements)
    initial = None
    for a in anns:
        t = a.get('title','')
        if re.search(r'私有化|聯合公告.*第\d+條|先決條件', t) and not re.search(r'更新|進展|延迟|延遲|每月', t):
            initial = a
            break
    if initial:
        pdfs_to_scan.append(('initial', initial))
    
    # 2. Condition fulfillment announcements  
    for a in anns:
        t = a.get('title','')
        if re.search(r'先決條件.*達成|前提條件.*達成|條件.*達成|獲.*批准.*先決', t):
            pdfs_to_scan.append(('fulfilled', a))
    
    # 3. Last few monthly updates (may contain approval dates)
    monthly_updates = [a for a in anns if re.search(r'每月|更新|進展|最新', a.get('title',''))]
    if monthly_updates:
        for a in monthly_updates[-2:]:  # last 2
            pdfs_to_scan.append(('update', a))
    
    all_findings = {}
    
    for ptype, a in pdfs_to_scan[:5]:  # max 5 PDFs
        date = a.get('date','')
        link = a.get('link','')
        title = re.sub(r'[\r\n]+', ' ', a.get('title',''))[:100]
        
        if not link:
            continue
        
        pdf_path = download_pdf(link, code, date)
        if not pdf_path:
            continue
        
        try:
            doc = fitz.open(pdf_path)
            text = ''
            for p in doc:
                text += p.get_text()[:5000]
            doc.close()
            
            findings = extract_approval_dates(text, date)
            
            if findings:
                print(f"  [{ptype}] {date} {title[:80]}")
                for ministry, entries in findings.items():
                    for entry_date, snippet in entries:
                        # Only show unique entries
                        print(f"    {entry_date}  [{ministry}]  {snippet[:100]}")
                        all_findings[ministry] = entry_date
        
        except Exception as e:
            pass
    
    results[code] = {'name': name, 'findings': all_findings}

# Summary
print(f"\n{'='*80}")
print(f"SUMMARY: Ministry approval timelines")
print(f"{'='*80}")
print(f"{'代码':>6s} {'公司':22s} {'国资委':>10s} {'发改委':>10s} {'商务部':>10s} {'外管局':>10s} {'反垄断':>10s}")
print("-" * 80)

for code in MOFCOM_CODES:
    r = results.get(code, {})
    name = r.get('name', '?')[:21]
    f = r.get('findings', {})
    print(f"{code:>6s} {name:22s} {f.get('国资委','-'):>10s} {f.get('发改委','-'):>10s} {f.get('商务部/商务厅','-'):>10s} {f.get('外管局','-'):>10s} {f.get('反垄断局','-'):>10s}")

print("\nDone!")
