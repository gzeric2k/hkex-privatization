"""A+H Share Privatization Analysis"""
import sys
from datetime import datetime
sys.path.insert(0, r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\scripts')
from db_manager import get_conn

conn = get_conn()
rows = conn.execute('''
    SELECT stock_code, company_name, status, method, offer_price_hkd, 
           premium_pct, voting_approval_pct, 
           announcement_date, delisting_date, notes
    FROM cases 
    WHERE status IN ('Completed', 'Failed/Withdrawn')
    ORDER BY stock_code
''').fetchall()

# Identify A+H cases
ah_codes = set()
for r in rows:
    method = r[3] or ''
    if any(kw in method for kw in ['H股', 'Absorption', 'Share', 'Repurchase']):
        ah_codes.add(r[0])

# Known A+H companies
known_ah = ['00161','00489','00549','00816','01025','01169','01296','01533',
            '01558','01649','01743','01787','01829','01839','02006','02308',
            '02606','02611','02698','02868','03355','03378','03636','03948',
            '06098','06837','06887','08236','09977','84490','00416','02196','02696',
            '00579','01133','01300','02448','03344','06122']
for c in known_ah:
    ah_codes.add(c)

completed = []
failed = []
for r in rows:
    if r[0] not in ah_codes:
        continue
    name = r[1].replace('<br/>','')[:25] if r[1] else '?'
    price = f'HK${r[4]}' if r[4] else '-'
    prem = f'{r[5]}%' if r[5] else '-'
    vote = f'{r[6]}%' if r[6] else '-'
    ann = r[7] or '?'
    delist = r[8] or '?'
    try:
        d1 = datetime.strptime(ann, '%Y-%m-%d')
        d2 = datetime.strptime(delist, '%Y-%m-%d')
        days = (d2 - d1).days
    except:
        days = None
    entry = (r[0], name, price, prem, vote, days, r[3] or '-')
    if r[2] == 'Completed':
        completed.append(entry)
    elif r[2] == 'Failed/Withdrawn':
        failed.append(entry)

conn.close()

print(f'A+H 私有化分析')
print(f'')
print(f'已完成:     {len(completed)}')
print(f'失败/撤回:  {len(failed)}')
print(f'总计:       {len(completed) + len(failed)}')
print()

durations = [c[5] for c in completed if c[5]]
if durations:
    durations.sort()
    print(f'--- 已完成 A+H 私有化时间统计 ---')
    print(f'  案例数:  {len(durations)}')
    print(f'  最短:    {min(durations)} 天')
    print(f'  最长:    {max(durations)} 天')
    print(f'  中位数:  {durations[len(durations)//2]} 天')
    avg = sum(durations) // len(durations)
    print(f'  平均:    {avg} 天')
    print()
    print(f'时间分布:')
    buckets = {'<60天':0, '61-90天':0, '91-120天':0, '121-180天':0, '181-365天':0, '>365天':0}
    for d in durations:
        if d <= 60: buckets['<60天'] += 1
        elif d <= 90: buckets['61-90天'] += 1
        elif d <= 120: buckets['91-120天'] += 1
        elif d <= 180: buckets['121-180天'] += 1
        elif d <= 365: buckets['181-365天'] += 1
        else: buckets['>365天'] += 1
    for k, v in buckets.items():
        if v > 0:
            pct = v * 100 // len(durations)
            bar = '#' * (v * 40 // max(buckets.values()))
            print(f'  {k:>10}: {v:>2}  {bar}')
    print()
    print(f'对比全部私有化:')
    print(f'  全部 中位数=124d 平均=154d')
    print(f'  A+H 中位数={durations[len(durations)//2]}d 平均={avg}d')

print()
print(f'{"代码":<8} {"公司":<25} {"价格":<10} {"溢价":<8} {"投票":<8} {"历时":<10} {"类型"}')
print('-' * 80)
for c in sorted(completed, key=lambda x: x[5] or 0):
    code, name, price, prem, vote, days, method = c
    dur = f'{days}d' if days else '-'
    m_short = method[:20] if method != '-' else '-'
    print(f'{code:<8} {name:<25} {price:<10} {prem:<8} {vote:<8} {dur:<10} {m_short}')

if failed:
    print(f'\n--- 失败/撤回 A+H 私有化 ({len(failed)}) ---')
    for c in sorted(failed, key=lambda x: x[0]):
        code, name, price, prem, vote, days, method = c
        dur = f'{days}d' if days else '-'
        print(f'{code:<8} {name:<25} {dur:<10} {method[:25]}')
