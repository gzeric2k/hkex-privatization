"""Generate comprehensive failed cases report with timelines, conditions, and jurisdiction"""
import sys, json
from datetime import datetime
sys.path.insert(0, r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\scripts')
from db_manager import get_conn

conn = get_conn()
failed = conn.execute('SELECT stock_code, company_name, status, method, notes FROM cases WHERE status=? ORDER BY stock_code', ('Failed/Withdrawn',)).fetchall()
conn.close()

# Load scan data for announcements
with open(r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\data\all_privatization_cases.json', 'r', encoding='utf-8') as f:
    scan = json.load(f)

scan_map = {}
for c in scan['cases']:
    for code in c['stock_code'].split('<br/>'):
        code = code.strip()
        if code not in scan_map:
            scan_map[code] = []
        scan_map[code].extend(c.get('announcements', []))

# Jurisdiction mapping based on method/legal basis
def get_jurisdiction(method):
    if not method:
        return '待确认'
    if 'Cayman' in method:
        return '开曼群岛'
    if 'Bermuda' in method:
        return '百慕大'
    if '673' in method or '674' in method:
        return '香港'
    return '待确认'

lines = []
lines.append('# 港股私有化失败/撤回案例详细分析报告')
lines.append('')
lines.append(f'生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M")}')
lines.append(f'')
lines.append(f'总计: {len(failed)} 个失败/撤回案例')
lines.append('')
lines.append('---')
lines.append('')

for r in failed:
    code = r[0]
    name = r[1].replace('<br/>','')[:35] if r[1] else '?'
    method = r[3] or ''
    notes = r[2] or ''
    db_notes = r[4] or ''
    
    jurisdiction = get_jurisdiction(method)
    
    anns = sorted(scan_map.get(code, []), key=lambda x: x.get('date',''))
    
    lines.append(f'## {code} — {name}')
    lines.append('')
    lines.append(f'| 字段 | 值 |')
    lines.append(f'|------|-----|')
    lines.append(f'| 状态 | {notes} |')
    lines.append(f'| 注册地 | {jurisdiction} |')
    lines.append(f'| 法律基础 | {method or "未识别"} |')
    lines.append(f'| 备注 | {db_notes or "-"} |')
    lines.append('')
    
    if anns:
        d1 = anns[0]['date']
        d2 = anns[-1]['date']
        try:
            days = (datetime.strptime(d2, '%Y-%m-%d') - datetime.strptime(d1, '%Y-%m-%d')).days
        except:
            days = '?'
        lines.append(f'### 时间线 ({len(anns)}条公告, {d1} ~ {d2}, {days}天)')
        lines.append('')
        lines.append('| 日期 | 标题 |')
        lines.append('|------|------|')
        for a in anns:
            t = a.get('title','')[:120].replace('\n',' ').replace('|','/')
            lines.append(f'| {a["date"]} | {t} |')
    else:
        lines.append('*(无公告数据)*')
    
    # Determine failure reason from last announcement
    if anns:
        last_t = anns[-1].get('title','')
        failure_reason = ''
        if '失效' in last_t:
            failure_reason = '方案失效'
        elif '撤回' in last_t:
            failure_reason = '方案撤回'
        elif '終止' in last_t or '终止' in last_t:
            failure_reason = '方案终止'
        elif '反對' in last_t or '反对' in last_t:
            failure_reason = '投票反对，方案未通过'
        elif '未獲批准' in last_t or '不獲批准' in last_t:
            failure_reason = '未获批准'
        elif '條件' in last_t and '未' in last_t:
            failure_reason = '先决条件未满足'
        elif db_notes:
            failure_reason = db_notes[:60]
        else:
            failure_reason = '需进一步分析'
        
        lines.append('')
        lines.append(f'**失败原因**: {failure_reason}')
    
    lines.append('')
    lines.append('---')
    lines.append('')

path = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\output\reports\failed_cases_detailed.md'
with open(path, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))

print(f'Report saved: {path}')
print(f'Cases: {len(failed)}')
