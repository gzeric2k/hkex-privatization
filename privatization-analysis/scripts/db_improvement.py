"""
Comprehensive DB improvement: Import announcements, backfill cases, unify PDFs, add tables.
Phase P0-P2 executed in a single pass.
"""
import sqlite3, json, os, re, sys, io, shutil
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis'
DB = os.path.join(BASE, 'data', 'privatization.db')

conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# ============================================================
# A1: IMPORT ANNOUNCEMENTS FROM JSON → DB
# ============================================================
print('=' * 60)
print('A1: Importing announcements to DB...')
print('=' * 60)

with open(os.path.join(BASE, 'data', 'all_privatization_cases.json'), 'r', encoding='utf-8') as f:
    all_data = json.load(f)

all_anns = all_data.get('all_announcements', [])
print(f'  Total announcements in JSON: {len(all_anns)}')

# Clear existing
cur.execute('DELETE FROM announcements')

imported = 0
for ann in all_anns:
    cur.execute('''INSERT INTO announcements (stock_code, date, title, link, stock_name, category)
                   VALUES (?, ?, ?, ?, ?, ?)''',
                (ann.get('stock_code', ''), ann.get('date', ''), ann.get('title', ''),
                 ann.get('link', ''), ann.get('stock_name', ''), ann.get('category', '')))
    imported += 1

print(f'  Imported: {imported} announcements')

# ============================================================
# A2: PDF REGISTRY — link downloaded PDFs to announcements
# ============================================================
print()
print('=' * 60)
print('A2: Building PDF registry...')
print('=' * 60)

pdf_dirs = [
    os.path.join(BASE, 'data', 'announcements_pdf'),
    os.path.join(BASE, 'data', 'announcements_pdf_v2'),
    os.path.join(BASE, 'data', 'announcements_pdf_v3'),
    os.path.join(BASE, 'data', 'announcements_vote_pdf'),
]

pdf_registry = []
for pdf_dir in pdf_dirs:
    if not os.path.isdir(pdf_dir):
        continue
    for f in os.listdir(pdf_dir):
        if f.endswith('.pdf'):
            full_path = os.path.join(pdf_dir, f)
            size = os.path.getsize(full_path)
            # Parse stock_code_YYYYMMDD from filename
            parts = f.replace('.pdf', '').split('_')
            if len(parts) >= 2:
                code = parts[0]
                date_str = parts[1] if len(parts[1]) == 8 else None
            else:
                code = ''
                date_str = None
            pdf_registry.append({
                'filename': f,
                'path': full_path,
                'dir': os.path.basename(pdf_dir),
                'stock_code': code,
                'date': date_str,
                'size': size
            })

print(f'  Total PDFs registered: {len(pdf_registry)}')
for d in pdf_dirs:
    dn = os.path.basename(d) if os.path.isdir(d) else ''
    count = sum(1 for p in pdf_registry if p['dir'] == dn)
    print(f'    {dn}: {count} PDFs')

# Add pdf_registry as a table
cur.execute('''CREATE TABLE IF NOT EXISTS pdf_registry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT,
    filepath TEXT,
    source_dir TEXT,
    stock_code TEXT,
    date TEXT,
    size_bytes INTEGER,
    has_text_extract INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now','localtime'))
)''')

# Clear and repopulate
cur.execute('DELETE FROM pdf_registry')
for p in pdf_registry:
    has_text = 0
    txt_path = p['path'].replace('.pdf', '_text.txt')
    if os.path.exists(txt_path):
        has_text = 1
    cur.execute('''INSERT INTO pdf_registry (filename, filepath, source_dir, stock_code, date, size_bytes, has_text_extract)
                   VALUES (?, ?, ?, ?, ?, ?, ?)''',
                (p['filename'], p['path'], p['dir'], p['stock_code'], p['date'], p['size'], has_text))

# Update announcements with pdf_local_path where matched
cur.execute('''UPDATE announcements SET pdf_local_path = 
    (SELECT filepath FROM pdf_registry 
     WHERE pdf_registry.stock_code = announcements.stock_code 
     AND pdf_registry.date = announcements.date 
     LIMIT 1)
''')
matched = cur.execute('SELECT COUNT(*) FROM announcements WHERE pdf_local_path IS NOT NULL').fetchone()[0]
print(f'  Matched PDFs to announcements: {matched}/{imported}')

# ============================================================
# A3: BACKFILL CASES TABLE from reports + voting_extraction
# ============================================================
print()
print('=' * 60)
print('A3: Backfilling cases table from reports...')
print('=' * 60)

# Load voting extraction data
voting_data = {}
voting_file = os.path.join(BASE, 'data', 'voting_extraction.json')
if os.path.exists(voting_file):
    with open(voting_file, 'r', encoding='utf-8') as f:
        voting_list = json.load(f)
    for v in voting_list:
        voting_data[v.get('code', '')] = v.get('voting_pct')

# Load pdf extraction v3 for pricing data
extract_data = {}
extract_file = os.path.join(BASE, 'data', 'pdf_extraction_v3.json')
if os.path.exists(extract_file):
    with open(extract_file, 'r', encoding='utf-8') as f:
        ext = json.load(f)
    for r in ext.get('results', []):
        code = r.get('stock_code', '')
        if code:
            extract_data[code] = r

# Parse all 210 reports for structured data
reports_dir = os.path.join(BASE, 'output', 'reports')
report_data = {}

for d in os.listdir(reports_dir):
    rpt_path = os.path.join(reports_dir, d, f'{d}_full_report.md')
    if not os.path.exists(rpt_path):
        continue
    
    with open(rpt_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    data = {}
    
    # Extract offeror
    m = re.search(r'要约人\s*\|\s*(.+?)\s*\|', content)
    if not m:
        m = re.search(r'Offeror[:\s]*([^\n]+)', content, re.IGNORECASE)
    if not m:
        m = re.search(r'要約人[：:]\s*(.+?)(?:\n|$)', content)
    if m:
        offeror = m.group(1).strip()
        if offeror and offeror not in ('...', '—', '待提取', '待確定'):
            data['offeror'] = offeror[:200]
    
    # Extract total value
    m = re.search(r'交易总额.*?HK\$\s*([\d.]+)\s*(B|亿|萬|M)', content)
    if m:
        try:
            val = float(m.group(1))
            unit = m.group(2)
            if unit in ('亿',):
                val = val / 10  # Convert 亿 to B (HK$)
            elif unit in ('萬',):
                val = val / 100000
            elif unit == 'M':
                val = val / 1000
            data['total_value_hkd_billion'] = val
        except:
            pass
    
    # Extract industry
    m = re.search(r'行业\s*\|\s*(.+?)\s*\|', content)
    if m:
        ind = m.group(1).strip()
        if ind and ind not in ('...', '—'):
            data['industry'] = ind[:100]
    
    # Extract conditions_text
    cond_section = None
    for section_name in ['CONDITIONS ANALYSIS', '條件分析', '条件分析']:
        idx = content.find(section_name)
        if idx > 0:
            # Extract up to next major section
            end_idx = content.find('\n=====', idx + 50)
            if end_idx < 0:
                end_idx = min(idx + 3000, len(content))
            cond_section = content[idx:end_idx]
            break
    
    if cond_section:
        data['conditions_text'] = cond_section[:2000]
    
    # Extract premium from pricing section
    m = re.search(r'溢价率.*?\|\s*\**([\d.]+)\s*%', content)
    if m:
        try:
            data['premium_pct'] = float(m.group(1))
        except:
            pass
    
    # Extract voting
    m = re.search(r'投票赞成率.*?\|\s*([\d.]+)\s*%', content)
    if m:
        try:
            data['voting_approval_pct'] = float(m.group(1))
        except:
            pass
    
    report_data[d] = data

# Apply backfills to DB
updates = {
    'offeror': 0, 'total_value_hkd_billion': 0, 'industry': 0,
    'conditions_text': 0, 'premium_pct': 0, 'voting_approval_pct': 0
}

for code, data in report_data.items():
    for field, value in data.items():
        if field in updates and value is not None:
            cur.execute(f'UPDATE cases SET [{field}] = ? WHERE stock_code = ?', (value, code))
            if cur.rowcount > 0:
                updates[field] += 1

# Also fill voting_pct from voting_extraction.json
for code, pct in voting_data.items():
    cur.execute('UPDATE cases SET voting_approval_pct = ? WHERE stock_code = ? AND voting_approval_pct IS NULL', (pct, code))
    if cur.rowcount > 0:
        updates['voting_approval_pct'] += 1

print(f'  Backfill results:')
for field, count in updates.items():
    print(f'    {field}: {count} updated')

# ============================================================
# A4: NEW TABLES — case_conditions, case_parties, fts
# ============================================================
print()
print('=' * 60)
print('A4: Creating new tables...')
print('=' * 60)

# case_conditions table (structured conditions per case)
cur.execute('''CREATE TABLE IF NOT EXISTS case_conditions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_code TEXT NOT NULL,
    condition_id TEXT,
    condition_text TEXT,
    is_waivable INTEGER DEFAULT 0,
    is_pre_condition INTEGER DEFAULT 0,
    status TEXT,
    achieved_date TEXT,
    FOREIGN KEY (stock_code) REFERENCES cases(stock_code)
)''')
print('  Created: case_conditions')

# case_parties table
cur.execute('''CREATE TABLE IF NOT EXISTS case_parties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_code TEXT NOT NULL,
    party_role TEXT,
    party_name TEXT,
    party_type TEXT,
    FOREIGN KEY (stock_code) REFERENCES cases(stock_code)
)''')
print('  Created: case_parties')

# FTS on announcements
cur.execute('''CREATE VIRTUAL TABLE IF NOT EXISTS announcements_fts USING fts5(
    stock_code, date, title, content='announcements', content_rowid='id'
)''')

# Populate FTS
cur.execute('INSERT INTO announcements_fts(announcements_fts) VALUES(\'rebuild\')')
print('  Created: announcements_fts (full-text search)')

# ============================================================
# A5: FILL case_conditions + case_parties from reports
# ============================================================
print()
print('=' * 60)
print('A5: Populating case_conditions and case_parties...')
print('=' * 60)

conditions_added = 0
parties_added = 0
odi_cases = []

for code, data in report_data.items():
    # Extract conditions from reports for key cases
    cond_text = data.get('conditions_text', '')
    if not cond_text:
        continue
    
    # Parse conditions with IDs
    cond_lines = re.findall(r'\(([a-z\d]+)\)\s*\|\s*(.+?)\s*\|', cond_text)
    is_odi = 'ODI' in cond_text or '先決條件' in cond_text or '发改委' in cond_text or '商務廳' in cond_text
    
    for cond_id, cond_content in cond_lines:
        is_waivable = '可豁免' in cond_content
        is_pre = '先決' in cond_content or 'pre-condition' in cond_content.lower()
        cur.execute('''INSERT INTO case_conditions (stock_code, condition_id, condition_text, is_waivable, is_pre_condition)
                       VALUES (?, ?, ?, ?, ?)''',
                    (code, cond_id, cond_content[:500], int(is_waivable), int(is_pre)))
        conditions_added += 1
    
    if is_odi:
        odi_cases.append(code)
    
    # Extract offeror as party
    offeror = data.get('offeror', '')
    if offeror and len(offeror) > 1:
        cur.execute('''INSERT INTO case_parties (stock_code, party_role, party_name)
                       VALUES (?, 'Offeror', ?)''', (code, offeror[:200]))
        parties_added += 1

# Manually add ODI pre-conditions for known cases
odi_known = {
    '00570': ['发改委备案', '商务部备案', 'ODI审批', '外管局登记'],
    '02688': ['发改委审批', '商务部审批', 'ODI审批', '外管局审批'],
    '03991': ['绵阳市国资委', '四川省发改委', '四川省商务厅', '国家外管局'],
}
for code, conds in odi_known.items():
    for i, cond in enumerate(conds):
        cur.execute('''INSERT OR IGNORE INTO case_conditions (stock_code, condition_id, condition_text, is_waivable, is_pre_condition)
                       VALUES (?, ?, ?, 0, 1)''',
                    (code, f'ODI-{i+1}', cond))
        conditions_added += 1

print(f'  case_conditions added: {conditions_added}')
print(f'  case_parties added: {parties_added}')

# ============================================================
# A6: DATA VALIDATION VIEWS
# ============================================================
print()
print('=' * 60)
print('A6: Creating validation views...')
print('=' * 60)

# View: cases missing critical fields
cur.execute('''CREATE VIEW IF NOT EXISTS v_incomplete_cases AS
    SELECT stock_code, company_name, status,
        CASE WHEN offer_price_hkd IS NULL THEN 'MISSING' ELSE 'OK' END as price_status,
        CASE WHEN premium_pct IS NULL THEN 'MISSING' ELSE 'OK' END as premium_status,
        CASE WHEN total_value_hkd_billion IS NULL THEN 'MISSING' ELSE 'OK' END as total_value_status,
        CASE WHEN offeror IS NULL OR offeror = '' THEN 'MISSING' ELSE 'OK' END as offeror_status,
        CASE WHEN industry IS NULL OR industry = '' THEN 'MISSING' ELSE 'OK' END as industry_status,
        CASE WHEN voting_approval_pct IS NULL THEN 'MISSING' ELSE 'OK' END as voting_status
    FROM cases WHERE status != 'Excluded'
''')
print('  Created: v_incomplete_cases')

# View: PDF coverage
cur.execute('''CREATE VIEW IF NOT EXISTS v_pdf_coverage AS
    SELECT a.stock_code, COUNT(DISTINCT a.id) as total_announcements,
        COUNT(DISTINCT p.id) as downloaded_pdfs,
        SUM(CASE WHEN p.has_text_extract = 1 THEN 1 ELSE 0 END) as extracted_texts
    FROM announcements a
    LEFT JOIN pdf_registry p ON p.stock_code = a.stock_code AND p.date = a.date
    GROUP BY a.stock_code
''')
print('  Created: v_pdf_coverage')

# ============================================================
# FINAL SUMMARY
# ============================================================
print()
print('=' * 60)
print('IMPROVEMENT COMPLETE — Summary')
print('=' * 60)

# Re-audit case completeness
cur.execute('''SELECT 
    COUNT(*) as total,
    SUM(CASE WHEN offer_price_hkd IS NOT NULL THEN 1 ELSE 0 END) as with_price,
    SUM(CASE WHEN total_value_hkd_billion IS NOT NULL THEN 1 ELSE 0 END) as with_total_value,
    SUM(CASE WHEN offeror IS NOT NULL AND offeror != '' THEN 1 ELSE 0 END) as with_offeror,
    SUM(CASE WHEN industry IS NOT NULL AND industry != '' THEN 1 ELSE 0 END) as with_industry,
    SUM(CASE WHEN conditions_text IS NOT NULL AND conditions_text != '' THEN 1 ELSE 0 END) as with_conditions,
    SUM(CASE WHEN voting_approval_pct IS NOT NULL THEN 1 ELSE 0 END) as with_voting
FROM cases WHERE status != "Excluded"''')
row = cur.fetchone()

total = row[0]
print(f'\n  cases table (non-Excluded, {total} rows):')
print(f'    offer_price:      {row[1]}/{total} ({row[1]/total*100:.0f}%)')
print(f'    total_value:      {row[2]}/{total} ({row[2]/total*100:.0f}%)')
print(f'    offeror:          {row[3]}/{total} ({row[3]/total*100:.0f}%)')
print(f'    industry:         {row[4]}/{total} ({row[4]/total*100:.0f}%)')
print(f'    conditions_text:  {row[5]}/{total} ({row[5]/total*100:.0f}%)')
print(f'    voting_pct:       {row[6]}/{total} ({row[6]/total*100:.0f}%)')

# Other tables
for t in ['announcements', 'pdf_registry', 'case_conditions', 'case_parties']:
    cur.execute(f'SELECT COUNT(*) FROM [{t}]')
    print(f'    {t}: {cur.fetchone()[0]} rows')

conn.commit()
conn.close()

print(f'\n  ✅ All P0-P2 improvements applied.')
