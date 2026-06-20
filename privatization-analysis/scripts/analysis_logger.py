"""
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
