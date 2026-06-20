"""
Backfill pricing data from DB into all Completed case reports.
Fixes: missing pricing, missing company names, 01880 data error.
"""
import os, sys, io, re, sqlite3
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\output\reports'
DB = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\data\privatization.db'

conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
cur = conn.cursor()
cur.execute('SELECT * FROM cases')
db_rows = {r['stock_code']: dict(r) for r in cur.fetchall()}
conn.close()

fixed_price = 0
fixed_name = 0
fixed_stub = 0
fixed_01880 = False

dirs = sorted([d for d in os.listdir(BASE) if os.path.isdir(os.path.join(BASE, d))])

for d in dirs:
    rpt = os.path.join(BASE, d, f'{d}_full_report.md')
    if not os.path.exists(rpt):
        continue
    
    with open(rpt, 'r', encoding='utf-8') as f:
        content = f.read()
    
    db = db_rows.get(d, {})
    if not db:
        continue
    
    modified = False
    db_price = db.get('offer_price_hkd')
    db_premium = db.get('premium_pct')
    db_total = db.get('total_value_hkd_billion')
    db_name = db.get('company_name') or db.get('company_name_cn') or ''
    db_method = db.get('method') or ''
    db_ann_date = db.get('announcement_date') or ''
    db_court_date = db.get('court_meeting_date') or ''
    db_eff_date = db.get('effective_date') or ''
    db_delist_date = db.get('delisting_date') or ''
    db_voting = db.get('voting_approval_pct')
    db_status = db.get('status') or ''
    
    # Fix 1: Add company name if missing
    if db_name and not re.search(r'\|\s*公司名称\s*\|\s*\S', content):
        # Insert company name in the overview table
        old = '| 股票代码 |'
        new = f'| 公司名称 | {db_name} |\n| 股票代码 |'
        if old in content:
            content = content.replace(old, new)
            modified = True
            fixed_name += 1
    
    # Fix 2: Backfill pricing if missing
    has_price = bool(re.search(r'HK\$\s*\d+\.?\d*', content))
    if not has_price and db_price is not None:
        # Find and replace the pricing section
        pricing_section = r'(=====+\n## PRICING ANALYSIS\n=====+\n.*?)(\n=====+|\n## )'
        pricing_match = re.search(pricing_section, content, re.DOTALL)
        if pricing_match:
            new_pricing = f"""============================================================
## PRICING ANALYSIS
============================================================

| 指标 | 数值 |
|------|------|
| 要约价 | **HK${db_price:.2f}/股**（现金） |"""
            if db_premium is not None:
                new_pricing += f'\n| 溢价率 | **{db_premium:.1f}%** |'
            if db_total is not None:
                new_pricing += f'\n| 交易总额 | 约 HK${db_total:.2f}B |'
            if db_voting is not None:
                new_pricing += f'\n| 投票赞成率 | {db_voting:.1f}% |'
            new_pricing += '\n| 对价方式 | 现金 |'
            if db_method:
                new_pricing += f'\n| 方案类型 | {db_method} |'
            new_pricing += '\n\n'
            
            content = content[:pricing_match.start()] + new_pricing + content[pricing_match.end():]
            modified = True
            fixed_price += 1
    
    # Fix 3: 01880 data error (HK$531.35B -> HK$53.1B)
    if d == '01880' and '531.35' in content:
        content = content.replace('HK$531.35B', 'HK$53.1B')
        modified = True
        fixed_01880 = True
    
    # Fix 4: Add timeline dates if missing
    has_timeline = 'TIMELINE' in content.upper()
    timeline_empty = content.count('|------|------|------|') <= 1 and has_timeline
    if timeline_empty and db_ann_date:
        old_timeline = '## TIMELINE ANALYSIS\n============================================================\n'
        new_timeline = f"""## TIMELINE ANALYSIS
============================================================

| 事件 | 日期 | 说明 |
|------|------|------|
| 公告日 | {db_ann_date} | 私有化方案公布 |"""
        if db_court_date:
            new_timeline += f'\n| 法院会议/股东大会 | {db_court_date} | 投票表决 |'
        if db_eff_date:
            new_timeline += f'\n| 生效日 | {db_eff_date} | 私有化方案生效 |'
        if db_delist_date:
            new_timeline += f'\n| 退市日 | {db_delist_date} | 撤销上市地位 |'
        new_timeline += '\n'
        if old_timeline in content:
            content = content.replace(old_timeline, new_timeline)
            modified = True
            fixed_stub += 1
    
    if modified:
        with open(rpt, 'w', encoding='utf-8') as f:
            f.write(content)

print(f'Backfill complete!')
print(f'  Added pricing to: {fixed_price} reports')
print(f'  Added company name to: {fixed_name} reports')
print(f'  Fixed timeline in: {fixed_stub} reports')
print(f'  Fixed 01880 error: {fixed_01880}')
