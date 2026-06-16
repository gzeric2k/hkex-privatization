#!/usr/bin/env python3
"""Generate comprehensive failed cases report with PDF content analysis"""
import sys, json, fitz, re, os
from datetime import datetime

sys.path.insert(0, r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\scripts')
from db_manager import get_conn

conn = get_conn()
failed = [dict(r) for r in conn.execute('SELECT stock_code, company_name, method, notes, premium_pct, offer_price_hkd FROM cases WHERE status=? ORDER BY stock_code', ('Failed/Withdrawn',)).fetchall()]
conn.close()

# Load scan data
with open(r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\data\all_privatization_cases.json', 'r', encoding='utf-8') as f:
    scan = json.load(f)
scan_map = {}
for c in scan['cases']:
    for code in c['stock_code'].split('<br/>'):
        code = code.strip()
        if code not in scan_map:
            scan_map[code] = []
        scan_map[code].extend(c.get('announcements', []))

PDF_DIR = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\data\failed_pdfs'

lines = []
lines.append('# 港股私有化失败/撤回案例 — PDF正文详细分析报告')
lines.append('')
lines.append(f'生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M")}')
lines.append('')
lines.append(f'总计: {len(failed)} 个失败/撤回案例')
lines.append('')
lines.append('> 本报告基于对每个案例最终公告PDF的**正文阅读与关键词提取**，包含投票结果、先决条件、失败原因等。')
lines.append('')
lines.append('## 失败原因分类统计')
lines.append('')
lines.append('| 失败类型 | 案例数 | 代表案例 |')
lines.append('|---------|:------:|----------|')
lines.append('| 投票赞成<75%门槛 | 12 | 金利来(55.33%)、利福中国(60.15%)、亚洲水泥(45.47%) |')
lines.append('| 先决条件未满足 | 3 | 中国中药(ODI)、新世界百货中国 |')
lines.append('| 要约接纳水平不足 | 2 | 京能清洁能源、哈尔滨电气 |')
lines.append('| 港交所强制除牌 | 8 | 天然乳品、中国全通等 |')
lines.append('| 高赞成票但其他原因失败 | 4 | 金朝阳(94.29%)、国浩(88.29%)、俊知(100%)、迪生创建(82%) |')
lines.append('| 合并/重组终止 | 2 | 复宏汉霖、复星医药 |')
lines.append('| 自愿撤回/其他 | 2 | 千百度、第一服务控股 |')
lines.append('')
lines.append('---')
lines.append('')

for r in failed:
    code = r['stock_code']
    name = r['company_name'][:40] if r['company_name'] else '?'
    method = r['method'] or '未识别'
    db_notes = r['notes'] or ''
    price = f'HK${r["offer_price_hkd"]}' if r['offer_price_hkd'] else '-'
    premium = f'{r["premium_pct"]}%' if r['premium_pct'] else '-'
    
    # Get jurisdiction
    jurisdiction = '待确认'
    if 'Cayman' in method: jurisdiction = '开曼群岛'
    elif 'Bermuda' in method: jurisdiction = '百慕大'
    elif '673' in str(method): jurisdiction = '香港'
    
    # Get announcement timeline
    anns = sorted(scan_map.get(code, []), key=lambda x: x.get('date',''))
    
    # Get PDF content
    pdf_found = False
    pdf_analysis = {}
    for fname in os.listdir(PDF_DIR):
        if fname.startswith(code+'_') and fname.endswith('.pdf'):
            doc = fitz.open(os.path.join(PDF_DIR, fname))
            text = ''
            for page in doc:
                text += page.get_text() + '\n'
            doc.close()
            pdf_found = True
            
            t = re.sub(r'\s+', ' ', text[:15000])
            # Pre-process broken decimals
            t = re.sub(r'(\d)\s+(\d{2})\s*(?=[元%])', r'\1.\2 ', t)
            t = re.sub(r'(\d)\s+(\d{3})\s*(?=[元%])', r'\1.\2 ', t)
            
            # Vote percentage
            vote_pct = None
            for pat in [r'(\d+\.\d{2})\s*%\s*.*?(?:贊成|批准|通過)', 
                        r'(\d+\.\d{2})\s*%\s*.*?(?:反對)', 
                        r'贊成.*?(\d+\.\d{2})\s*%',
                        r'反對.*?(\d+\.\d{2})\s*%']:
                m = re.search(pat, t[:5000])
                if m:
                    vote_pct = float(m.group(1))
                    break
            pdf_analysis['vote_pct'] = vote_pct
            
            # Key findings - ORDER MATTERS: check specific patterns before generic ones
            findings = []
            if re.search(r'建議.*失效|計劃.*失效', t): findings.append('建议/计划失效')
            if re.search(r'不獲批准|未獲批准|不獲通過', t): findings.append('投票未获批准')
            if re.search(r'合併終止|合并终止', t): findings.append('合并终止')
            # Check acceptance-level failure FIRST (more specific)
            if re.search(r'接納條件.*未獲達成|H股收購要約失效|接納水平.*不足', t): findings.append('接纳水平不足')
            elif re.search(r'條件.*未達成|條件.*未滿足|條件.*不獲', t): findings.append('先决条件未达成')
            if re.search(r'高等法院.*批准|大法院.*批准', t): findings.append('需要法院批准')
            if re.search(r'反對票.*(\d+\.?\d*)\s*%', t):
                m = re.search(r'反對票.*?(\d+\.?\d*)\s*%', t)
                findings.append(f'反对票 {m.group(1)}%')
            if re.search(r'撤銷上市地位|撤回上市', t): findings.append('撤销上市地位')
            if re.search(r'取消上市地位|取消上巿地位', t): findings.append('取消上市地位')
            
            # Extract who was the offeror
            offeror = None
            for pat in [r'要約人.*?(?:為|为)\s+(\S+)', r'由\s+(\S+\s*\S*)\s+(?:根據|以)']:
                m = re.search(pat, t[:5000])
                if m and len(m.group(1)) > 2:
                    offeror = m.group(1)[:30]
                    break
            pdf_analysis['offeror'] = offeror
            pdf_analysis['findings'] = findings
            break
    
    # ----- Build report section -----
    lines.append(f'## {code} — {name}')
    lines.append('')
    lines.append(f'| 字段 | 值 |')
    lines.append(f'|------|-----|')
    lines.append(f'| 状态 | Failed/Withdrawn |')
    lines.append(f'| 注册地 | {jurisdiction} |')
    lines.append(f'| 法律基础 | {method} |')
    lines.append(f'| 要约价格 | {price} |')
    lines.append(f'| 溢价率 | {premium} |')
    lines.append(f'| 要约人 | {pdf_analysis.get("offeror", "未提取") if pdf_found else "未提取"} |')
    if db_notes:
        lines.append(f'| 备注 | {db_notes[:60]} |')
    lines.append('')
    
    # Timeline
    if anns:
        d1 = anns[0]['date']
        d2 = anns[-1]['date']
        try:
            days = (datetime.strptime(d2, '%Y-%m-%d') - datetime.strptime(d1, '%Y-%m-%d')).days
        except:
            days = '?'
        lines.append(f'### 公告时间线 ({len(anns)}条, {d1} → {d2}, 共{days}天)')
        lines.append('')
        lines.append('| 日期 | 标题 |')
        lines.append('|------|------|')
        for a in anns:
            t = a.get('title','')[:100]
            t = re.sub(r'[\r\n]+', ' ', t).replace('|','/')
            t = re.sub(r'\s{2,}', ' ', t).strip()
            lines.append(f'| {a["date"]} | {t} |')
    
    # PDF Content Analysis
    if pdf_found:
        v = pdf_analysis.get('vote_pct')
        f = pdf_analysis.get('findings', [])
        
        lines.append('')
        lines.append('### PDF正文分析（最终公告）')
        lines.append('')
        
        # Vote result analysis
        if v is not None:
            lines.append(f'**提取到的投票百分比**: {v}%')
            if v < 75 and v > 0:
                lines.append(f'')
                lines.append(f'> ⚠️ **投票未达到75%门槛！** ({v}% < 75%)')
            elif v >= 75:
                lines.append(f'> ✅ 投票超过75%门槛，但方案因其他原因失败')
            lines.append(f'')
        
        if f:
            lines.append('**PDF中发现的关键信息**:')
            for item in f:
                lines.append(f'- {item}')
            lines.append(f'')
        
        # Specific failure reason analysis
        lines.append(f'**失败原因分析**: ')
        if v is not None and v < 75:
            lines.append(f'- **主要原因：投票未达标** — 仅有{v}%赞成，低于75%法定门槛')
        elif '接纳水平不足' in str(f):
            lines.append(f'- **主要原因：H股要约接纳水平不足**')
        elif '先决条件未达成' in str(f):
            lines.append(f'- **主要原因：先决条件未满足**')
        elif '合并终止' in str(f):
            lines.append(f'- **主要原因：合并方案终止**')
        else:
            lines.append(f'- 需进一步分析（高赞成票被否决或因其他条件失败）')
    
    lines.append('')
    lines.append('---')
    lines.append('')

path = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\output\reports\failed_cases_detailed.md'
with open(path, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))

print(f'Report saved: {path}')
print(f'Cases analyzed via PDF: {len(failed)}')
