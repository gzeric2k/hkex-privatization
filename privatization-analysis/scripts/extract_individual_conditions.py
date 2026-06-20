#!/usr/bin/env python3
"""
Extract individual ministry approval dates from HKEX privatization
condition-fulfillment announcement PDFs.

Key insight: The "達成全部先決條件" announcement typically states:
  "要約人已分別於XX年X月X日及XX年X月X日取得商務部及發改委之相關批准，
   並已於XX年X月X日完成在外管局的登記"

This script:
1. Finds the condition-fulfillment announcement for each case
2. Downloads the PDF (if not already cached)
3. Parses the body text to extract each ministry's specific approval date
4. Outputs structured data to data/individual_conditions.json
5. Updates case_timelines.json with individual condition details
"""
import json, re, sys, os, urllib.request, time
import fitz  # PyMuPDF

sys.stdout.reconfigure(encoding='utf-8')

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF_DIR = os.path.join(BASE_DIR, 'data', 'condition_pdfs')
os.makedirs(PDF_DIR, exist_ok=True)

# ============ Ministry approval patterns for PDF body scanning ============
# The typical format: "已分別於2021年3月10日及2021年3月11日取得商務部及發改委之相關批准，並已於2021年3月19日完成在外管局的登記"
# Or: "已於2021年3月10日取得商務部的相關批准"

MINISTRY_INFO = {
    "国资委审批": {
        "names": ["国资委", "国务院国资委", "國資委", "國務院國資委",
                   "国有资产监督管理委员会", "國有資產監督管理委員會", "SASAC"],
    },
    "发改委审批": {
        "names": ["发改委", "發改委", "国家发展和改革委员会", "國家發展和改革委員會",
                   "NDRC", "发展改革委", "發展改革委"],
    },
    "商务部审批": {
        "names": ["商务部", "商務部", "中华人民共和国商务部", "中華人民共和國商務部",
                   "MOFCOM", "商务厅", "商務廳"],
    },
    "外管局审批": {
        "names": ["外管局", "国家外汇管理局", "國家外匯管理局", "SAFE"],
    },
    "反垄断审批(市场监管总局)": {
        "names": ["反垄断", "反垄断局", "市场监管总局", "市場監管總局", "SAMR",
                   "国家市场监督管理总局", "國家市場監督管理總局"],
    },
    "证监会审批": {
        "names": ["证监会", "證監會", "CSRC", "中国证监会", "中國證監會",
                   "证券及期货事务监察委员会", "證券及期貨事務監察委員會"],
    },
}

# Chinese date patterns
DATE_PAT_CHINESE = re.compile(
    r'(?:于|於|在|从|由|自|至|到|截至)\s*'
    r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日'
)
DATE_PAT_ISO = re.compile(r'(\d{4})[-/](\d{1,2})[-/](\d{1,2})')

# === STEP 1: Find condition-fulfillment announcements from JSON ===
def get_cond_fulfillment_anns():
    """Get all condition-fulfillment announcements."""
    json_path = os.path.join(BASE_DIR, 'data', 'all_privatization_cases.json')
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Load conditions data
    md_path = os.path.join(BASE_DIR, 'output', 'reports', 'precedent_conditions.md')
    with open(md_path, 'r', encoding='utf-8') as f:
        md = f.read()
    
    # Parse case conditions
    case_conditions = {}
    for line in md.split('\n'):
        m = re.match(r'\|\s*(\d{5}(?:<br/>\d{5})?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|', line)
        if m:
            code = m.group(1).split('<br/>')[0]
            conds = m.group(4).strip()
            case_conditions[code] = [c.strip() for c in conds.split(',') if c.strip()]
    
    ministry_keys = list(MINISTRY_INFO.keys())
    
    targets = []
    for c in data['cases']:
        code = c.get('stock_code', '')
        name = c.get('stock_name', '') or c.get('company_name', '') or '?'
        anns = c.get('announcements', [])
        conds = case_conditions.get(code, [])
        
        has_ministry = any(mk in conds for mk in ministry_keys)
        if not has_ministry:
            continue
        
        cond_anns = []
        for a in anns:
            t = a.get('title', '')
            t_clean = re.sub(r'[\r\n]+', ' ', t)
            is_cond = bool(re.search(
                r'先決條件.*達成|前提條件.*達成|條件.*達成|'
                r'獲.*批准.*先決|全部.*條件.*已獲|'
                r'達成.*條件.*最新|條件達成.*最新|'
                r'前提條件.*最新|達成一項先決|'
                r'條件已獲達成',
                t_clean
            ))
            is_initial = bool(re.search(r'之建議|之附帶先決條件之建議|之附前提條件之建議', t_clean))
            
            if is_cond and not is_initial:
                cond_anns.append({
                    'date': a.get('date', ''),
                    'title': t_clean[:150],
                    'link': a.get('link', ''),
                })
        
        # For cases with individual "达成一项先决条件" announcements, include those too
        for a in anns:
            t = a.get('title', '')
            t_clean = re.sub(r'[\r\n]+', ' ', t)
            if re.search(r'達成一項先決條件', t_clean):
                if not any(ca['link'] == a.get('link','') for ca in cond_anns):
                    cond_anns.append({
                        'date': a.get('date', ''),
                        'title': t_clean[:150],
                        'link': a.get('link', ''),
                    })
        
        if cond_anns:
            targets.append({
                'code': code,
                'name': name,
                'conditions': conds,
                'announcements': cond_anns,
            })
    
    return targets


# === STEP 2: Download PDF ===
def download_pdf(url, code, date, label=""):
    if not url:
        return None
    if label:
        fname = f"{code}_{date}_{label}.pdf"
    else:
        fname = f"{code}_{date}.pdf"
    fname = fname.replace(' ','_').replace('/','_').replace(':','_')
    out_path = os.path.join(PDF_DIR, fname)
    if os.path.exists(out_path):
        return out_path
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        })
        urllib.request.urlretrieve(url, out_path)
        time.sleep(0.3)
        return out_path
    except Exception as e:
        return None


# === STEP 3: Check existing PDFs ===
def find_local_pdf(code, date_str, label=""):
    """Search in all known PDF directories for a specific PDF."""
    search_dirs = [
        PDF_DIR,
        os.path.join(BASE_DIR, 'data', 'mofcom_pdfs'),
        os.path.join(BASE_DIR, 'data', 'announcements_pdf'),
        os.path.join(BASE_DIR, 'data', 'announcements_pdf_v2'),
        os.path.join(BASE_DIR, 'data', 'announcements_pdf_v3'),
        os.path.join(BASE_DIR, 'data', 'failed_pdfs'),
    ]
    for d in search_dirs:
        if os.path.isdir(d):
            for f in os.listdir(d):
                if f.startswith(f"{code}_{date_str}") and f.endswith('.pdf'):
                    return os.path.join(d, f)
    return None


# === STEP 4: Parse PDF text for condition dates ===
def extract_condition_dates_from_text(text, ann_date):
    """
    Parse the condition-fulfillment text for specific dates per ministry.
    
    Expected pattern variants:
    1. "已分別於X年X月X日及X年X月X日取得ministry1及ministry2之相關批准"
    2. "已分別於X年X月X日取得ministry1及ministry2之相關批准"
    3. "已於X年X月X日取得ministry1的相關批准"
    4. "已完成在ministry1的登記"
    5. "已於X年X月X日完成ministry1登記"
    """
    findings = {}
    
    # Find all dates in the text first
    all_dates = []
    for m in DATE_PAT_CHINESE.finditer(text):
        y, mo, d = m.group(1), m.group(2), m.group(3)
        all_dates.append((m.start(), f"{y}-{mo.zfill(2)}-{d.zfill(2)}"))
    
    # Strategy 1: Find "已分別於...及...取得...及...之相關批准" (two dates, two ministries)
    # Pattern: 已分別於 date1 及 date2 取得 ministry1 及 ministry2 之相關批准
    pattern1 = re.compile(
        r'已[分分]別[於于]\s*'
        r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日'
        r'\s*及\s*'
        r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日'
        r'\s*(?:取得|完成)\s*'
        r'(.{1,50}?)\s*及\s*'
        r'(.{1,50}?)'
        r'(?:之|等)[相相]?[關关]?(?:批准|授權|備案|登記)'
    )
    
    for m in pattern1.finditer(text[:30000]):
        y1, mo1, d1, y2, mo2, d2 = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
        min_text1 = m.group(7)
        min_text2 = m.group(8)
        date1 = f"{y1}-{mo1.zfill(2)}-{d1.zfill(2)}"
        date2 = f"{y2}-{mo2.zfill(2)}-{d2.zfill(2)}"
        
        # Map ministry text to categories
        for min_txt, d_val in [(min_text1, date1), (min_text2, date2)]:
            for mkey, minfo in MINISTRY_INFO.items():
                for name in minfo["names"]:
                    if name in min_txt:
                        if mkey not in findings or d_val < findings[mkey]['date']:
                            findings[mkey] = {'date': d_val, 'context': min_txt[:80]}
                        break
    
    # Strategy 2: Find "並已於 date 完成在 ministry 的登記" (additional single entry)
    pattern2 = re.compile(
        r'並已[於于]\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日'
        r'\s*(?:完成|取得)\s*[在向].{0,30}?'
        r'(.{1,40}?)'
        r'(?:之|等|的)?[相相]?[關关]?(?:批准|授權|備案|登記)'
    )
    
    for m in pattern2.finditer(text[:30000]):
        y, mo, d = m.group(1), m.group(2), m.group(3)
        min_txt = m.group(4)
        date_val = f"{y}-{mo.zfill(2)}-{d.zfill(2)}"
        
        for mkey, minfo in MINISTRY_INFO.items():
            for name in minfo["names"]:
                if name in min_txt:
                    if mkey not in findings or date_val < findings[mkey]['date']:
                        findings[mkey] = {'date': date_val, 'context': min_txt[:80]}
                    break
    
    # Strategy 3: Find single "已於 date 取得 ministry 批准" 
    pattern3 = re.compile(
        r'(?:[已已]|並*)\s*[於于]\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日'
        r'\s*(?:已)?(?:取得|完成|獲得|完成|办妥|辦妥)'
        r'.{0,40}?'
        r'(.{1,40}?)'
        r'(?:之|的|等)?(?:[相相]?[關关]?)?(?:批准|授權|備案|登記)'
    )
    
    for m in pattern3.finditer(text[:30000]):
        y, mo, d, min_txt = m.group(1), m.group(2), m.group(3), m.group(4)
        date_val = f"{y}-{mo.zfill(2)}-{d.zfill(2)}"
        
        for mkey, minfo in MINISTRY_INFO.items():
            for name in minfo["names"]:
                if name in min_txt:
                    if mkey not in findings or date_val < findings[mkey]['date']:
                        findings[mkey] = {'date': date_val, 'context': min_txt[:80]}
                    break
    
    return findings


# === STEP 5: Process all cases ===
def main():
    print("=" * 70)
    print("INDIVIDUAL CONDITION DATE EXTRACTION")
    print("Extracting per-ministry approval dates from condition-fulfillment PDFs")
    print("=" * 70)
    
    targets = get_cond_fulfillment_anns()
    print(f"\nFound {len(targets)} cases with condition-fulfillment announcements\n")
    
    all_results = {}
    downloaded = 0
    scanned = 0
    
    for t in targets:
        code = t['code']
        if code not in all_results:
            all_results[code] = {
                'name': t['name'],
                'conditions': t['conditions'],
                'individual_dates': {},
                'announcements_scanned': [],
            }
        
        for a in t['announcements']:
            ann_date = a['date']
            link = a['link']
            title = a['title'][:80]
            
            print(f"\n[{code}] {t['name'][:20]:20s} | {ann_date}")
            print(f"  {title}")
            
            # Look for local PDF first
            pdf_path = find_local_pdf(code, ann_date)
            
            # If not found, try to download
            if not pdf_path and link:
                pdf_path = download_pdf(link, code, ann_date, 'cond')
                if pdf_path:
                    downloaded += 1
            
            if not pdf_path:
                print(f"  NO PDF - skipping")
                all_results[code]['announcements_scanned'].append({
                    'date': ann_date,
                    'status': 'no_pdf',
                    'title': title,
                })
                continue
            
            # Scan PDF
            try:
                doc = fitz.open(pdf_path)
                text = ''
                for p in doc:
                    text += p.get_text()
                doc.close()
            except:
                print(f"  PDF read error - skipping")
                continue
            
            scanned += 1
            findings = extract_condition_dates_from_text(text[:50000], ann_date)
            
            if findings:
                print(f"  Found INDIVIDUAL dates:")
                for mkey, info in findings.items():
                    print(f"    {mkey:30s}: {info['date']}  ({info['context'][:50]})")
                    # Keep earliest date per ministry
                    if mkey not in all_results[code]['individual_dates'] or \
                       info['date'] < all_results[code]['individual_dates'][mkey]['date']:
                        all_results[code]['individual_dates'][mkey] = info
            else:
                print(f"  No individual dates found (only combined date)")
            
            all_results[code]['announcements_scanned'].append({
                'date': ann_date,
                'status': 'scanned' if findings else 'no_dates',
                'title': title,
            })
    
    # Save results
    out_path = os.path.join(BASE_DIR, 'data', 'individual_conditions.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    
    # Summary
    print(f"\n{'='*70}")
    print("SUMMARY")
    print(f"{'='*70}")
    cases_with_dates = sum(1 for r in all_results.values() if r['individual_dates'])
    print(f"Cases with condition-fulfillment announcements: {len(all_results)}")
    print(f"PDFs downloaded: {downloaded}")
    print(f"PDFs scanned: {scanned}")
    print(f"Cases with individual dates extracted: {cases_with_dates}")
    
    print(f"\n{'Code':>6s} {'Name':22s} {'#Dates':>6s} {'Individual Dates'}")
    print("-" * 70)
    for code in sorted(all_results.keys()):
        r = all_results[code]
        dates = r['individual_dates']
        if dates:
            d_parts = [f"{v['date']}({k[:3]})" for k, v in sorted(dates.items())]
            print(f"{code:>6s} {r['name'][:21]:22s} {len(dates):>3d}    {' | '.join(d_parts)[:55]}")
        else:
            print(f"{code:>6s} {r['name'][:21]:22s} {'--':>6s}")
    
    # Also check which cases have individual dates but we couldn't scan
    no_pdf = []
    for code, r in all_results.items():
        has_any = any(a['status'] == 'no_pdf' for a in r['announcements_scanned'])
        no_dates = all(a['status'] == 'no_dates' for a in r['announcements_scanned']) if r['announcements_scanned'] else True
        if has_any and no_dates:
            no_pdf.append(code)
    
    if no_pdf:
        print(f"\nCases needing PDF download (no local PDF found): {len(no_pdf)}")
        for code in no_pdf[:10]:
            r = all_results[code]
            print(f"  {code} {r['name'][:20]}")
    
    print(f"\nResults saved to: {out_path}")


if __name__ == '__main__':
    main()
