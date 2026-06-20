"""
AI-powered industry classification for cases missing industry in DB.
Reads report content for business description cues, classifies into standard categories.
"""
import sqlite3, os, re, sys, io, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

DB = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\data\privatization.db'
REPORTS = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\output\reports'

conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# Get all cases without industry
cur.execute('''SELECT stock_code, company_name, offer_price_hkd, method, notes 
               FROM cases WHERE (industry IS NULL OR industry = '' OR industry = 'Privatization')
               AND status != "Excluded" ORDER BY stock_code''')
cases = [dict(r) for r in cur.fetchall()]
print(f'Cases to classify: {len(cases)}')

# Industry classification rules with keywords
INDUSTRY_RULES = [
    # (category, keywords, subcategory)
    ('金融/银行', ['银行', 'bank', 'BANK', '储蓄']),
    ('金融/证券', ['证券', '券商', 'securities', '期货', '经纪', '融资融券']),
    ('金融/保险', ['保险', 'insurance', 'INSURANCE']),
    ('金融/投资控股', ['投资', '控股', 'investment', 'holding', '资本', '金融', '基金', '资产管理', '信托']),
    ('房地产', ['地产', '房产', '置业', '物业发展', 'real estate', 'PROPERTY', '房托', '房地产信托', 'REIT', '公寓']),
    ('医药健康', ['医药', '药', '医疗', '生物', '制药', 'pharma', 'health', 'MEDICAL', '医院', '诊断', '器械', '基因']),
    ('科技/软件', ['科技', '软件', '网络', '数码', 'tech', 'SOFTWARE', '互联网', 'IT', '信息', '数据', '云', 'AI', '人工智能', '半导体', '芯片']),
    ('能源', ['能源', '油', '气', '煤', '发电', '电力', '风电', '光伏', '太阳能', 'ENERGY', 'POWER', '燃气', 'LNG', '油田', '天然气']),
    ('工业/制造', ['工业', '制造', '机械', '工程', '设备', '重工', '钢', '铁', '铝', '金属', '水泥', '建材', '化工', '玻璃', '电缆', '材料']),
    ('汽车/交通', ['汽车', '车', '交通', '运输', '物流', '港口', '机场', '航空', 'AUTO', 'TRANSPORT', '铁路', '船舶', '航运']),
    ('消费/零售', ['零售', '百货', '超市', '消费', '商业', '品牌', '食品', '饮料', '酒', '乳', '肉', '餐饮', 'RETAIL', 'FOOD', '服饰', '服装', '鞋', '纺织', '家电']),
    ('媒体/娱乐', ['媒体', '娱乐', '电影', '电视', '文化', '出版', '广告', '游戏', 'MEDIA', 'ENTERTAINMENT', '音乐', '体育']),
    ('电信', ['电信', '通讯', '电讯', 'TELECOM', '通信', '5G', '移动', '联通']),
    ('教育', ['教育', '学校', '培训', 'EDUCATION', '大学']),
    ('环保/新能源', ['环保', '清洁', '环境', '新能源', 'ENVIRONMENT', 'GREEN', '水处理', '垃圾', '再生']),
    ('建筑/基建', ['建筑', '基建', '建设', '施工', 'CONSTRUCTION', '工程']),
    ('矿业/资源', ['矿', '黄金', 'MINING', '资源', '开采', '铜', '煤炭', '煤业']),
    ('农业/渔业', ['农业', '渔业', '养殖', '种植', 'AGRICULTURE', '畜牧', '果业']),
    ('酒店/旅游', ['酒店', '旅游', 'HOTEL', 'TOURISM', '度假']),
    ('航空/航天', ['航空', '飞机', '航天', 'AVIATION', 'AEROSPACE', '机场']),
    ('物业服务', ['物业', '服务', '管理', 'PROPERTY MANAGEMENT']),
]

def classify_from_content(content, name='', notes=''):
    """Classify industry based on report content, company name, and notes."""
    search_text = (name + ' ' + notes + ' ' + content[:3000]).lower()
    
    scores = {}
    for category, keywords in INDUSTRY_RULES:
        score = 0
        for kw in keywords:
            if kw.lower() in search_text:
                score += 1
        if score > 0:
            scores[category] = score
    
    # Sort by score descending
    sorted_cats = sorted(scores.items(), key=lambda x: -x[1])
    
    if not sorted_cats:
        return None
    
    # If clear winner (score >= 2 more than runner-up), use it
    if len(sorted_cats) == 1 or sorted_cats[0][1] >= sorted_cats[1][1] + 1:
        return sorted_cats[0][0]
    
    # If '金融/投资控股' is the top hit, check if it's really investment
    if sorted_cats[0][0] == '金融/投资控股' and sorted_cats[0][1] >= 2:
        return sorted_cats[0][0]
    
    # Default to top hit
    return sorted_cats[0][0]

classified = 0
skipped = 0
results = []

for case in cases:
    code = case['stock_code']
    name = case['company_name'] or ''
    notes = case['notes'] or ''
    
    rpt_path = os.path.join(REPORTS, code, f'{code}_full_report.md')
    content = ''
    if os.path.exists(rpt_path):
        with open(rpt_path, 'r', encoding='utf-8') as f:
            content = f.read()
    
    industry = classify_from_content(content, name, notes)
    
    if industry:
        cur.execute('UPDATE cases SET industry = ? WHERE stock_code = ?', (industry, code))
        classified += 1
        results.append((code, name[:40] if name else '?', industry))
    else:
        skipped += 1

conn.commit()

print(f'\nClassified: {classified} cases')
print(f'Skipped (insufficient data): {skipped} cases')
print(f'\nIndustry distribution:')

cur.execute('''SELECT industry, COUNT(*) as cnt FROM cases 
               WHERE status != "Excluded" AND industry IS NOT NULL AND industry != ''
               GROUP BY industry ORDER BY cnt DESC''')
for r in cur.fetchall():
    print(f'  {r[0]:25s} {r[1]:3d}')

# Handle remaining unclassified
cur.execute('SELECT COUNT(*) FROM cases WHERE (industry IS NULL OR industry = \"\") AND status != \"Excluded\"')
remaining = cur.fetchone()[0]
print(f'\nStill unclassified: {remaining}')
if remaining > 0 and remaining <= 30:
    cur.execute('''SELECT stock_code, company_name FROM cases 
                   WHERE (industry IS NULL OR industry = \"\") AND status != \"Excluded\"''')
    for r in cur.fetchall():
        name = r[1][:50] if r[1] else '?'
        print(f'  {r[0]}: {name}')

conn.close()
