#!/usr/bin/env python3
"""Generate interactive HTML timeline report with ministry filter."""
import json, re, os
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(BASE, 'output', 'reports', 'timeline_report.html')

# ---- Load data ----
with open(os.path.join(BASE, 'data', 'case_timelines.json'), 'r', encoding='utf-8') as f:
    timeline_data = json.load(f)
with open(os.path.join(BASE, 'data', 'all_privatization_cases.json'), 'r', encoding='utf-8') as f:
    raw = json.load(f)

anns_by_code = {}
for c in raw['cases']:
    code = c.get('stock_code','')
    anns = []
    for a in sorted(c.get('announcements',[]), key=lambda x: x.get('date','')):
        t = re.sub(r'[\r\n]+', ' ', a.get('title',''))
        t = re.sub(r'\s{2,}', ' ', t).strip()
        anns.append({'date': a.get('date',''), 'title': t[:200]})
    if code: anns_by_code[code] = anns

import sqlite3
conn = sqlite3.connect(os.path.join(BASE, 'data', 'privatization.db'))
c = conn.cursor()
c.execute("SELECT stock_code, company_name, status, offer_price_hkd, premium_pct FROM cases")
db_data = {r[0]: r for r in c.fetchall()}
conn.close()

# ---- Load ministry/conditions data ----
with open(os.path.join(BASE, 'output', 'reports', 'precedent_conditions.md'), 'r', encoding='utf-8') as f:
    pc = f.read()
ministry_map = {}
for line in pc.split('\n'):
    m = re.match(r'\|\s*(\d{5})(?:<br/>.*?)?\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|', line)
    if m:
        code = m.group(1)
        conds = m.group(4)
        mins = []
        for kw, label in [
            ('国资委审批','国资委'),('发改委审批','发改委'),('商务部审批','商务部'),
            ('外管局审批','外管局'),('境外直接投资','ODI'),('反垄断审批','反垄断'),
            ('证监会审批','证监会'),('外商投资审批','外商投资'),('银保监会审批','银保监会'),
        ]:
            if kw in conds: mins.append(label)
        if mins: ministry_map[code] = mins

# ---- Build cases ----
cases = []
for code, td in timeline_data.items():
    db = db_data.get(code)
    if not db: continue
    status = db[2]
    if status not in ('Completed', 'In Progress', 'Failed/Withdrawn'): continue
    name = (db[1] or td.get('name','?')).replace('<br/>', ' ').replace('\n','')[:35]
    a = td.get('announcement','')
    dl = td.get('delisting_date','')
    eff = td.get('effective_date','')
    dur = 0
    if a and (dl or eff):
        try:
            d1 = datetime.strptime(a[:10], '%Y-%m-%d')
            d2 = datetime.strptime((dl or eff)[:10], '%Y-%m-%d')
            dur = (d2-d1).days
        except: pass

    def doff(ms):
        if not a or not ms: return None
        try: return (datetime.strptime(ms[:10],'%Y-%m-%d') - datetime.strptime(a[:10],'%Y-%m-%d')).days
        except: return None

    # Individual condition dates
    ind_conds = td.get('individual_conditions', {})
    ind_conds_list = [{'type': k, 'date': v} for k, v in sorted(ind_conds.items())] if ind_conds else []

    cases.append({
        'code': code, 'name': name, 'status': status,
        'ministries': ministry_map.get(code, []),
        'announcement': a[:10] if a else '',
        'conditions_met': td.get('conditions_met_date','')[:10],
        'court_meeting': td.get('court_meeting_date','')[:10],
        'effective': eff[:10] if eff else '',
        'delisting': dl[:10] if dl else '',
        'duration': dur, 'price': db[3], 'premium': db[4],
        'off_cond': doff(td.get('conditions_met_date','')),
        'off_court': doff(td.get('court_meeting_date','')),
        'off_eff': doff(eff),
        'off_dl': doff(dl),
        'anns': anns_by_code.get(code, []),
        'individual_conditions': ind_conds_list
    })

cases.sort(key=lambda x: x['announcement'])
cases_json = json.dumps(cases, ensure_ascii=False)

# Stats
with_ministries = sum(1 for c in cases if c['ministries'])
print(f"Cases: {len(cases)} | With ministry data: {with_ministries} | With anns: {sum(1 for c in cases if c['anns'])}")

# ---- Generate HTML ----
with open(os.path.join(BASE, 'scripts', 'report_template.html'), 'r', encoding='utf-8') as f:
    template = f.read()
html = template.replace('__CASES_JSON__', cases_json)
with open(OUT_PATH, 'w', encoding='utf-8') as f:
    f.write(html)
print(f"Generated: {OUT_PATH}")
