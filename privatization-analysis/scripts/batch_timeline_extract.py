#!/usr/bin/env python3
"""
批量提取所有案例的详细时间线里程碑，更新数据库。
从HKEX公告标题中识别：首次公告、停牌、法院会议、条件达成、寄发文件、生效、退市等关键日期。
"""
import json, re, sys, os, sqlite3
sys.stdout.reconfigure(encoding='utf-8')

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, 'data', 'privatization.db')
JSON = os.path.join(BASE, 'data', 'all_privatization_cases.json')

# Milestone patterns in announcement titles
MILESTONES = {
    'suspension_date': [
        r'暫停買賣|暂停买卖|停牌',
    ],
    'conditions_met_date': [
        r'先決條件.*達成|前提條件.*達成|先决条件.*达成|前提条件.*达成',
        r'條件.*達成|条件.*达成',  
        r'達成一項.*先決|达成一项.*先决',
        r'先決條件獲達成|先决条件获达成',
    ],
    'scheme_doc_date': [
        r'寄發.*計劃文件|寄发.*计划文件|寄發.*綜合文件|寄发.*综合文件',
        r'計劃文件.*寄發|计划文件.*寄发',
    ],
    'court_meeting_date': [
        r'法院會議.*通告|法院会议.*通告|法院會議.*結果|法院会议.*结果',
        r'股東特別大會.*通告|股东特别大会.*通告',
        r'高等法院.*批准|大法院.*批准|法院.*聆訊|法院.*聆讯',
    ],
    'effective_date': [
        r'計劃生效|计划生效|協議安排生效|协议安排生效',
        r'生效日期|实施合并',
    ],
    'delisting_date': [
        r'撤[銷销].*上市|撤回.*上市|取消上市|除牌',
        r'自願退市|自愿退市|退市',
    ],
}

def extract_milestones(announcements):
    """Extract milestone dates. For delisting/effective: use last non-proposal match."""
    milestones = {}
    last_match_milestones = {'delisting_date', 'effective_date'}
    proposal_kw = r'私有化.*之建議|之附帶?先決條件|之附前提條件'  # obvious proposal titles
    
    for a in sorted(announcements, key=lambda x: x.get('date','')):
        title = a.get('title','')
        title_clean = re.sub(r'[\r\n]+', ' ', title)
        date = a.get('date','')
        is_proposal = bool(re.search(proposal_kw, title_clean))
        
        for milestone, patterns in MILESTONES.items():
            use_last = milestone in last_match_milestones
            
            # For completion milestones, skip proposal titles
            if use_last and is_proposal:
                continue
                
            if not use_last and milestone in milestones:
                continue
                
            for pattern in patterns:
                if re.search(pattern, title_clean):
                    milestones[milestone] = date
                    break
    
    return milestones

# Load JSON
with open(JSON, 'r', encoding='utf-8') as f:
    data = json.load(f)

conn = sqlite3.connect(DB)
c = conn.cursor()

# Track what we update
updates = {'suspension': 0, 'conditions': 0, 'scheme_doc': 0, 'court': 0, 'effective': 0, 'delisting': 0}
total = 0

print(f"{'代码':>6s} {'公司':20s} {'首次':>10s} {'停牌':>10s} {'条件达成':>10s} {'寄发文件':>10s} {'法院会议':>10s} {'生效':>10s} {'退市':>10s}")
print("=" * 110)

timeline_data = {}

for case in data['cases']:
    code = case.get('stock_code','')
    name = (case.get('stock_name','') or case.get('company_name',''))[:19]
    anns = case.get('announcements', [])
    
    if not anns:
        continue
    
    total += 1
    ann_date = case.get('first_date','') or (anns[0].get('date','') if anns else '')
    
    ms = extract_milestones(anns)
    
    # Store
    timeline_data[code] = {
        'name': name,
        'announcement': ann_date,
        **ms
    }
    
    # Update DB
    if ms.get('suspension_date'):
        c.execute("UPDATE cases SET suspension_date=? WHERE stock_code=? AND suspension_date IS NULL",
                  (ms['suspension_date'], code))
        if c.rowcount > 0: updates['suspension'] += 1
    
    if ms.get('court_meeting_date'):
        c.execute("UPDATE cases SET court_meeting_date=? WHERE stock_code=? AND court_meeting_date IS NULL",
                  (ms['court_meeting_date'], code))
        if c.rowcount > 0: updates['court'] += 1
    
    if ms.get('effective_date'):
        c.execute("UPDATE cases SET effective_date=? WHERE stock_code=? AND effective_date IS NULL",
                  (ms['effective_date'], code))
        if c.rowcount > 0: updates['effective'] += 1
    
    if ms.get('delisting_date'):
        c.execute("UPDATE cases SET delisting_date=? WHERE stock_code=? AND delisting_date IS NULL",
                  (ms['delisting_date'], code))
        if c.rowcount > 0: updates['delisting'] += 1

conn.commit()

# Print sample
for code in sorted(list(timeline_data.keys()))[:30]:
    td = timeline_data[code]
    a = td.get('announcement','-')[:10]
    s = td.get('suspension_date','-')[:10]
    c_met = td.get('conditions_met_date','-')[:10]
    doc = td.get('scheme_doc_date','-')[:10]
    court = td.get('court_meeting_date','-')[:10]
    eff = td.get('effective_date','-')[:10]
    dl = td.get('delisting_date','-')[:10]
    print(f"{code:>6s} {td['name']:20s} {a:>10s} {s:>10s} {c_met:>10s} {doc:>10s} {court:>10s} {eff:>10s} {dl:>10s}")

# Save timeline data as JSON for reports
timeline_path = os.path.join(BASE, 'data', 'case_timelines.json')
with open(timeline_path, 'w', encoding='utf-8') as f:
    json.dump(timeline_data, f, ensure_ascii=False, indent=2)

# Stats
print(f"\n{'='*110}")
print(f"处理案例: {total}")
print(f"DB更新:")
for k, v in updates.items():
    print(f"  {k}: {v} 条")

# Coverage
covered = {}
for field in ['suspension_date','conditions_met_date','scheme_doc_date','court_meeting_date','effective_date','delisting_date']:
    count = sum(1 for v in timeline_data.values() if v.get(field))
    covered[field] = count
    print(f"  {field}: {count}/{total} ({100*count//total}%)")

conn.close()
print(f"\nTimeline data saved to: {timeline_path}")
