"""
Batch report generator for Completed privatization cases.
Generates structured reports from DB data + enriched_cases + all_privatization_cases.
"""
import sqlite3
import json
import os
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis'
DB_PATH = os.path.join(BASE, 'data', 'privatization.db')
ENRICHED_PATH = os.path.join(BASE, 'data', 'enriched_cases.json')
ALL_CASES_PATH = os.path.join(BASE, 'data', 'all_privatization_cases.json')
OUTPUT_DIR = os.path.join(BASE, 'output', 'reports')

# Already reported cases (skip these)
SKIP_CODES = {
    '01169', '01337', '01880',  # Previously completed
    '00053', '00113', '00118', '00127', '00128', '00422', '00533',  # Failed batch 1
    '00570', '00579', '00743', '00825', '00878', '01028', '01133',  # Failed batch 2
    '01300', '01970', '02136', '02196', '02688', '02696', '03813', '06896',  # Failed batch 3
    '00751', '01143', '01793', '03991',  # In Progress
}

# Standard conditions by scheme type
STANDARD_CONDITIONS = {
    'Cayman Islands Companies Act Section 86': [
        ('a', '法院会议：≥75% 计划股份价值批准（投票表决）', '不可豁免'),
        ('b', '人头测试：独立股东 ≥75% 赞成 AND 反对 ≤10%', '不可豁免'),
        ('c', '股东特别大会：特别决议案 ≥75% 赞成', '不可豁免'),
        ('d', '开曼群岛大法院批准 + 向公司注册处登记', '不可豁免'),
        ('e', '所有监管/政府批准（适用法律、牌照、合约责任）', '部分可豁免'),
        ('f', '无监管机构采取阻止行动', '可豁免'),
        ('g', '所有适用法律已获遵守', '可豁免'),
        ('h', '无重大不利变动（MAE）', '可豁免'),
    ],
    'Bermuda Companies Act Section 99': [
        ('a', '法院会议：≥75% 计划股份价值批准（投票表决）', '不可豁免'),
        ('b', '人头测试：独立股东 ≥75% 赞成 AND 反对 ≤10%', '不可豁免'),
        ('c', '股东特别大会：特别决议案 ≥75% 赞成', '不可豁免'),
        ('d', '百慕達最高法院批准 + 向公司注册处登记', '不可豁免'),
        ('e', '所有监管/政府批准', '部分可豁免'),
        ('f', '无监管机构采取阻止行动', '可豁免'),
        ('g', '联交所批准撤销上市地位', '可豁免'),
        ('h', '无重大不利变动（MAE）', '可豁免'),
    ],
    'Voluntary General Offer': [
        ('1', '要约接纳达到 90% 独立股东持股', '不可豁免'),
        ('2', '获得所有必要监管批准', '不可豁免'),
        ('3', '无重大不利变动', '可豁免'),
        ('4', '联交所批准撤销上市地位', '可豁免'),
    ],
    'Scheme of Arrangement': [
        ('a', '法院会议：≥75% 计划股份价值批准', '不可豁免'),
        ('b', '人头测试：独立股东 ≥75% 赞成 AND 反对 ≤10%', '不可豁免'),
        ('c', '股东特别大会批准', '不可豁免'),
        ('d', '法院批准', '不可豁免'),
        ('e', '监管批准', '部分可豁免'),
        ('f', '无重大不利变动', '可豁免'),
    ],
    'Merger by Absorption': [
        ('1', '股东大会批准合并决议', '不可豁免'),
        ('2', 'H股类别股东大会批准', '不可豁免'),
        ('3', '所有监管批准（包括中国证监会、国资委等）', '不可豁免'),
        ('4', '联交所批准撤销上市地位', '可豁免'),
    ],
}

def load_enriched():
    with open(ENRICHED_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
    enriched = {}
    for c in data:
        code = c.get('stock_code', '')
        if code:
            enriched[code] = c
    return enriched

def load_all_announcements():
    with open(ALL_CASES_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
    cases = data.get('cases', [])
    ann_map = {}
    for c in cases:
        code = c.get('stock_code', '')
        if code:
            ann_map[code] = c.get('announcements', [])
    return ann_map

def get_conditions_for_method(method):
    """Get standard conditions based on method description."""
    if not method:
        return STANDARD_CONDITIONS.get('Scheme of Arrangement', [])
    
    method_lower = method.lower()
    if 'cayman' in method_lower or 'section 86' in method_lower or 's86' in method_lower or 's.86' in method_lower:
        return STANDARD_CONDITIONS['Cayman Islands Companies Act Section 86']
    elif 'bermuda' in method_lower or 'section 99' in method_lower or 's99' in method_lower or 's.99' in method_lower:
        return STANDARD_CONDITIONS['Bermuda Companies Act Section 99']
    elif 'voluntary' in method_lower or 'general offer' in method_lower or 'vgo' in method_lower:
        return STANDARD_CONDITIONS['Voluntary General Offer']
    elif 'merger' in method_lower or 'absorption' in method_lower:
        return STANDARD_CONDITIONS['Merger by Absorption']
    else:
        return STANDARD_CONDITIONS.get('Scheme of Arrangement', [])

def generate_report(db_row, enriched, announcements):
    """Generate a full report markdown for a single case."""
    code = db_row['stock_code']
    name = db_row['company_name'] or ''
    name_cn = db_row['company_name_cn'] or name
    
    # Get enriched data
    enr = enriched.get(code, {})
    
    # Get method
    method = db_row.get('method') or enr.get('method', 'Scheme of Arrangement')
    
    # Pricing
    offer_price = db_row.get('offer_price_hkd')
    premium = db_row.get('premium_pct')
    total_value = db_row.get('total_value_hkd_billion')
    
    # Dates
    ann_date = db_row.get('announcement_date') or ''
    court_date = db_row.get('court_meeting_date') or ''
    effective_date = db_row.get('effective_date') or ''
    delisting_date = db_row.get('delisting_date') or ''
    suspension_date = db_row.get('suspension_date') or ''
    
    # Voting
    voting_pct = db_row.get('voting_approval_pct')
    
    # Other fields
    industry = db_row.get('industry') or enr.get('industry', '')
    offeror = db_row.get('offeror') or enr.get('offeror', '')
    notes = db_row.get('notes') or ''
    
    # Conditions
    conditions = get_conditions_for_method(method)
    
    # Announcements from all_privatization_cases
    anns = announcements.get(code, [])
    
    # Determine if ODI case
    is_odi = 'ODI' in (notes or '') or '先決條件' in (notes or '')
    
    # Build report
    lines = []
    lines.append(f'# 港股私有化案例深度分析报告')
    lines.append(f'## {code} — {name_cn}')
    lines.append('')
    lines.append(f'**生成时间:** 2026-06-20')
    lines.append(f'**数据来源:** 数据库 + 披露易公告')
    lines.append(f'**状态:** Completed（已完成）')
    lines.append('')
    lines.append('============================================================')
    lines.append('## 案例概览')
    lines.append('============================================================')
    lines.append('')
    lines.append('| 项目 | 内容 |')
    lines.append('|------|------|')
    lines.append(f'| 公司名称 | {name_cn} |')
    lines.append(f'| 股票代码 | {code} |')
    if industry:
        lines.append(f'| 行业 | {industry} |')
    if offeror:
        lines.append(f'| 要约人 | {offeror} |')
    lines.append(f'| 私有化方式 | {method} |')
    lines.append(f'| 状态 | Completed ✅ |')
    lines.append('')
    
    # Timeline
    lines.append('============================================================')
    lines.append('## TIMELINE ANALYSIS')
    lines.append('============================================================')
    lines.append('')
    lines.append('| 事件 | 日期 | 说明 |')
    lines.append('|------|------|------|')
    if suspension_date:
        lines.append(f'| 停牌 | {suspension_date} | 公告前停牌 |')
    if ann_date:
        lines.append(f'| 公告日 | {ann_date} | 私有化方案公布 |')
    if court_date:
        lines.append(f'| 法院会议/股东大会 | {court_date} | 投票表决 |')
    if effective_date:
        lines.append(f'| 生效日 | {effective_date} | 私有化方案生效 |')
    if delisting_date:
        lines.append(f'| 退市日 | {delisting_date} | 撤销上市地位 |')
    lines.append('')
    
    # Pricing
    lines.append('============================================================')
    lines.append('## PRICING ANALYSIS')
    lines.append('============================================================')
    lines.append('')
    lines.append('| 指标 | 数值 |')
    lines.append('|------|------|')
    if offer_price is not None:
        lines.append(f'| 要约价 | **HK${offer_price:.2f}/股** |')
    if premium is not None:
        lines.append(f'| 溢价率 | **{premium:.1f}%** |')
    if total_value is not None:
        lines.append(f'| 交易总额 | 约 HK${total_value:.2f}B |')
    lines.append(f'| 对价方式 | 现金 |')
    if voting_pct is not None:
        lines.append(f'| 投票赞成率 | {voting_pct:.1f}% |')
    lines.append('')
    
    # Conditions
    lines.append('============================================================')
    lines.append('## CONDITIONS ANALYSIS')
    lines.append('============================================================')
    lines.append('')
    lines.append('| 编号 | 条件内容 | 可豁免性 |')
    lines.append('|:----:|------|:--:|')
    for cond_id, cond_text, waiver in conditions:
        lines.append(f'| ({cond_id}) | {cond_text} | {waiver} |')
    lines.append('')
    
    if is_odi:
        lines.append('**⚠️ 本案例涉及境外直接投资（ODI）先决条件**')
        lines.append('')
    
    # Announcement log
    lines.append('============================================================')
    lines.append('## ANNOUNCEMENT LOG')
    lines.append('============================================================')
    lines.append('')
    if anns:
        lines.append(f'公告总数: {len(anns)} | {anns[0].get("date","")} ~ {anns[-1].get("date","")}')
        lines.append('')
        lines.append('| 日期 | 标题 |')
        lines.append('|------|------|')
        for a in anns:
            title = a.get('title', '')[:100]
            date = a.get('date', '')
            lines.append(f'| {date} | {title} |')
    else:
        lines.append('_公告数据待补充_')
    lines.append('')
    
    # Structure overview
    lines.append('============================================================')
    lines.append('## STRUCTURE OVERVIEW')
    lines.append('============================================================')
    lines.append('')
    lines.append(f'- **法律依据:** {method}')
    if offeror:
        lines.append(f'- **要约人:** {offeror}')
    if voting_pct is not None:
        lines.append(f'- **投票结果:** {voting_pct:.1f}% 赞成')
    lines.append('')
    
    # Notes
    if notes:
        lines.append('============================================================')
        lines.append('## 备注')
        lines.append('============================================================')
        lines.append('')
        lines.append(notes)
        lines.append('')
    
    lines.append('---')
    lines.append('')
    lines.append(f'*报告生成时间: 2026-06-20*')
    lines.append(f'*数据来源: privatization-analysis 数据库 + 披露易公告*')
    
    return '\n'.join(lines)

def main():
    # Load external data
    print('Loading enriched cases...')
    enriched = load_enriched()
    print(f'  Loaded {len(enriched)} enriched cases')
    
    print('Loading all announcements...')
    all_anns = load_all_announcements()
    print(f'  Loaded {len(all_anns)} case announcement sets')
    
    # Query DB
    print('Querying database...')
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute('''SELECT * FROM cases WHERE status="Completed" ORDER BY stock_code''')
    rows = cur.fetchall()
    conn.close()
    print(f'  Found {len(rows)} Completed cases')
    
    # Generate reports
    generated = 0
    skipped = 0
    for row in rows:
        code = row['stock_code']
        if code in SKIP_CODES:
            skipped += 1
            continue
        
        # Create directory
        case_dir = os.path.join(OUTPUT_DIR, code)
        os.makedirs(case_dir, exist_ok=True)
        
        # Generate report
        report = generate_report(dict(row), enriched, all_anns)
        
        # Write file
        report_path = os.path.join(case_dir, f'{code}_full_report.md')
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
        
        generated += 1
        if generated % 20 == 0:
            print(f'  Generated {generated} reports...')
    
    print(f'\nDone! Generated: {generated}, Skipped: {skipped}')

if __name__ == '__main__':
    main()
