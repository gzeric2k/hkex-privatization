#!/usr/bin/env python3
"""Export timeline for all MOFCOM (商务部) privatization cases"""
import sqlite3, re, json, sys
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

conn = sqlite3.connect('data/privatization.db')
c = conn.cursor()

# Load names
name_map = {}
with open('output/reports/conditions_summary.md', 'r', encoding='utf-8') as f:
    for line in f:
        m = re.match(r'\|\s*(\d{5})\s*\|\s*(.+?)\s*\|', line)
        if m:
            n = m.group(2).strip()
            if n and n != '?':
                name_map[m.group(1)] = n

with open('data/all_privatization_cases.json', 'r', encoding='utf-8') as f:
    data = json.load(f)
for case in data['cases']:
    code = case.get('stock_code','')
    if code not in name_map:
        n = case.get('stock_name','') or case.get('company_name','')
        if n:
            name_map[code] = re.sub(r'\s*N\d{4}.*', '', n).strip()

codes = ['00489','00816','00906','00908','00958','01296','01381','01438',
         '01558','01639','01787','01829','02006','02115','02303','02688',
         '02698','02868','03378','03386','09977']

phs = ','.join(['?'] * len(codes))
c.execute(f'SELECT stock_code, status, announcement_date, effective_date, offer_price_hkd, premium_pct FROM cases WHERE stock_code IN ({phs})', codes)
db = {r[0]: r for r in c.fetchall()}

today = datetime.now().date()

print(f"{'代码':>6s} {'公司':24s} {'状态':16s} {'首次公告':>10s} {'完成/失效':>10s} {'耗时':>10s} {'要约价':>10s} {'溢价':>8s}")
print("=" * 108)

stats = {}
for code in codes:
    name = name_map.get(code, "?")[:23]
    r = db.get(code)
    stat = r[1] if r else "?"
    a = r[2][:10] if r and r[2] else "-"
    e = r[3][:10] if r and r[3] else "-"
    dur = "-"
    if r and r[2] and r[3]:
        d1 = datetime.strptime(a, "%Y-%m-%d").date()
        d2 = datetime.strptime(e, "%Y-%m-%d").date()
        dur = f"{(d2-d1).days}天"
    elif r and r[2] and (r[1] or "") == "In Progress":
        d1 = datetime.strptime(a, "%Y-%m-%d").date()
        dur = f"{(today-d1).days}天(进行中)"
    p = f"HKD {r[4]}" if r and r[4] else "-"
    pm = f"{r[5]:.1f}%" if r and r[5] else "-"
    print(f"{code:>6s} {name:24s} {stat:16s} {a:>10s} {e:>10s} {dur:>10s} {p:>10s} {pm:>8s}")
    stats[stat] = stats.get(stat, 0) + 1

conn.close()

print("=" * 108)
print(f"\n状态分布: ", end="")
for k, v in sorted(stats.items()):
    print(f"{k}: {v}  ", end="")
print(f"\n共计: {len(codes)} 个案例需要商务部/商务厅审批")
