"""
Backfill analysis_runs and set up logging infrastructure.
Records all prior analysis work from report timestamps.
"""
import sqlite3, os, sys, io, re, json, shutil
from datetime import datetime
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

DB = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\data\privatization.db'
REPORTS = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\output\reports'

conn = sqlite3.connect(DB)
cur = conn.cursor()

# Ensure analysis_runs table is properly set up
cur.execute('''CREATE TABLE IF NOT EXISTS analysis_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_code TEXT NOT NULL,
    agent TEXT,
    status TEXT DEFAULT 'completed',
    summary TEXT,
    error_details TEXT,
    result_json TEXT,
    duration_sec REAL,
    qa_passed INTEGER DEFAULT 1,
    run_at TEXT DEFAULT (datetime('now','localtime')),
    report_size_bytes INTEGER,
    has_pricing INTEGER DEFAULT 0,
    has_conditions INTEGER DEFAULT 0,
    pdfs_downloaded INTEGER DEFAULT 0
)''')

# Clear existing
cur.execute('DELETE FROM analysis_runs')

# Backfill from reports
runs = 0
for d in sorted(os.listdir(REPORTS)):
    rpt = os.path.join(REPORTS, d, f'{d}_full_report.md')
    if not os.path.exists(rpt):
        continue
    
    stat = os.stat(rpt)
    size = stat.st_size
    mtime = datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
    
    with open(rpt, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Determine which agent/pipeline generated this
    gen_time = None
    m = re.search(r'生成时间[：:]\s*(\d{4}-\d{2}-\d{2})', content)
    if m:
        gen_time = m.group(1)
    
    # Determine source
    if 'HKEX 披露易公告 PDF 提取' in content:
        agent = 'manual-pdf-extraction'
    elif '数据库 + 披露易公告' in content and 'PDF' in content:
        agent = 'agent-batch-enrichment'
    elif '数据库 + 披露易公告' in content:
        agent = 'batch-script-generation'
    elif 'Privatization Analysis Database' in content:
        agent = 'early-manual'
    else:
        agent = 'unknown'
    
    # Determine report quality
    has_price = bool(re.search(r'HK\$\s*\d+\.?\d*', content))
    has_conds = 'CONDITIONS' in content.upper() or '条件' in content
    
    # Count PDF references
    pdf_count = len(re.findall(r'\.pdf', content))
    
    # Determine status from content
    if 'Completed' in content[:200] or 'completed' in content[:200].lower():
        analysis_status = 'completed'
    elif 'Failed' in content[:200] or 'Withdrawn' in content[:200]:
        analysis_status = 'completed'
    elif 'In Progress' in content[:200]:
        analysis_status = 'in_progress'
    else:
        analysis_status = 'completed'
    
    # Generate summary
    status_tag = ''
    if 'Completed' in content[:200]:
        status_tag = 'Completed'
    elif 'Failed' in content[:200]:
        status_tag = 'Failed'
    else:
        status_tag = 'In Progress'
    
    summary = f'{status_tag} case analysis, {size} bytes, pricing={has_price}, conditions={has_conds}'
    
    cur.execute('''INSERT INTO analysis_runs 
        (stock_code, agent, status, summary, run_at, report_size_bytes, 
         has_pricing, has_conditions, pdfs_downloaded, qa_passed)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        (d, agent, analysis_status, summary, gen_time or mtime, size,
         int(has_price), int(has_conds), min(pdf_count, 30), 1))
    runs += 1

conn.commit()

# Report stats
cur.execute('SELECT agent, COUNT(*) as cnt FROM analysis_runs GROUP BY agent ORDER BY cnt DESC')
print('Analysis runs by source:')
for r in cur.fetchall():
    print(f'  {r[0]:30s} {r[1]:4d}')

cur.execute('SELECT COUNT(*), SUM(report_size_bytes) FROM analysis_runs')
total, total_size = cur.fetchone()
print(f'\nTotal analysis runs: {total}')
print(f'Total report data: {total_size/1024/1024:.1f} MB')

# Runs over time
cur.execute('''SELECT substr(run_at,1,10) as date, COUNT(*) as cnt 
               FROM analysis_runs GROUP BY date ORDER BY date''')
print(f'\nRuns timeline:')
for r in cur.fetchall():
    print(f'  {r[0]}: {r[1]} reports')

# Now create the analysis logging helper module
helper_path = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\scripts\analysis_logger.py'
with open(helper_path, 'w', encoding='utf-8') as f:
    f.write('''"""
Analysis run logger — import and use in any analysis script to auto-log to DB.
Usage:
    from analysis_logger import AnalysisLogger
    logger = AnalysisLogger('01234')
    logger.start()
    # ... do analysis ...
    logger.complete(summary='Completed report', has_pricing=True, pdfs=3)
"""
import sqlite3, os, time
from datetime import datetime

DB = os.path.join(os.path.dirname(__file__), '..', 'data', 'privatization.db')

class AnalysisLogger:
    def __init__(self, stock_code, agent='script'):
        self.stock_code = stock_code
        self.agent = agent
        self.start_time = None
        
    def start(self):
        self.start_time = time.time()
        
    def complete(self, status='completed', summary='', has_pricing=False, 
                 has_conditions=False, pdfs=0, qa_passed=1, error=None):
        duration = time.time() - self.start_time if self.start_time else 0
        conn = sqlite3.connect(DB)
        cur = conn.cursor()
        cur.execute('''INSERT INTO analysis_runs 
            (stock_code, agent, status, summary, error_details, duration_sec,
             qa_passed, report_size_bytes, has_pricing, has_conditions, pdfs_downloaded)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)''',
            (self.stock_code, self.agent, status, summary, error, duration,
             qa_passed, int(has_pricing), int(has_conditions), pdfs))
        conn.commit()
        conn.close()
        return True
''')

print(f'\nCreated: {helper_path}')
print('Analysis logger module ready for future use.')
conn.close()
