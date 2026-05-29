"""Batch extract price/premium data from 156 privatization PDFs"""
import fitz, re, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
from db_manager import get_conn

PDF_DIR = r'G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\data\announcements_extract'

results = {}
for fname in sorted(os.listdir(PDF_DIR)):
    if not fname.endswith('.pdf'):
        continue
    code = fname.split('_')[0]
    fpath = os.path.join(PDF_DIR, fname)

    try:
        doc = fitz.open(fpath)
        text = ''
        for page in doc:
            text += page.get_text() + '\n'
        doc.close()
    except Exception as e:
        results[code] = {'price': None, 'premium': None, 'close': None, 'method': None, 'offeror': None}
        continue

    # Join lines to handle line breaks in the middle of sentences
    t = re.sub(r'\s+', ' ', text)

    # Pre-process: fix broken decimal numbers caused by PDF line breaks
    # e.g., "港幣1\n25元" -> "港幣1.25元"
    t = re.sub(r'(\d)\s+(\d{2})\s*(?=[元%$])', r'\1.\2 ', t)
    # Also handle "0 500" -> "0.500" (common in premium calculations)
    t = re.sub(r'(\d)\s+(\d{3})\s*(?=[元%$])', r'\1.\2 ', t)

    result = {'price': None, 'premium': None, 'close': None, 'method': None, 'offeror': None}

    # 1. PRICE patterns (expanded to catch more formats)
    pat_price = [
        # HK$ prefix patterns
        r'每股\s*([\d,]+\.\d{2})\s*港元',
        r'每股\s*作價\s*HK[\s$]*([\d,]+\.?\d*)',
        r'註銷價\s*HK[\s$]*([\d,]+\.?\d*)',
        r'HK[\s$]*([\d,]+\.?\d{2})\s*每',
        r'要約價\s*HK[\s$]*([\d,]+\.?\d*)',
        r'每股\s*價格\s*HK[\s$]*([\d,]+\.?\d*)',
        r'每股\s*註銷\s*([\d,]+\.\d{2})',
        r'每股\s*([\d,]+\.\d{2})\s*港',
        r'註銷\s*價格\s*HK[\s$]*([\d,]+\.?\d*)',
        r'每股\s*現金\s*HK[\s$]*([\d,]+\.?\d*)',
        # No HK$ prefix - "註銷價為X.XX港元" etc
        r'註銷價[為\s]*([\d,]+\.\d{2})\s*港',
        r'作價[為\s]*([\d,]+\.\d{2})\s*港',
        r'要約[價\s]*[為\s]*([\d,]+\.\d{2})\s*港',
        r'港[幣币]\s*([\d,]+\.?\d{2})\s*元(?!件)',
        r'每股[^.]*?([\d,]+\.\d{2})\s*港[元幣]',
        r'現金[^.]*?([\d,]+\.\d{2})\s*港[元幣]',
        r'對價[為\s]*([\d,]+\.\d{2})\s*港',
        r'價格[為\s]*([\d,]+\.\d{2})\s*港',
        # Fallback: integer prices like "3港元" (no decimal)
        r'註銷價[^.]*?(\d{1,2}(?:\.\d{1,2})?)\s*港[元幣]',
        r'每股[^.]*?(\d{1,2}(?:\.\d{1,2})?)\s*港[元幣]',
        r'([\d,]+\.?\d{2})\s*港[元幣]',
    ]
    for p in pat_price:
        m = re.search(p, t[:8000])
        if m:
            try:
                result['price'] = float(m.group(1).replace(',', ''))
                break
            except:
                pass

    # 2. PREMIUM
    pat_prem = [
        r'溢價.*?約\s*([\d]+\.?\d*)\s*%',
        r'溢價.*?([\d]+\.\d{2})\s*%',
    ]
    for p in pat_prem:
        m = re.search(p, t[:5000])
        if m:
            try:
                v = float(m.group(1))
                if 1 <= v <= 200:
                    result['premium'] = v
                    break
            except:
                pass

    # 3. LAST CLOSE
    pat_close = [
        r'收市價\s*HK[\s$]*([\d,]+\.?\d*)',
        r'最後交易日\S*\s*HK[\s$]*([\d,]+\.?\d*)',
    ]
    for p in pat_close:
        m = re.search(p, t[:5000])
        if m:
            try:
                result['close'] = float(m.group(1).replace(',', ''))
                break
            except:
                pass

    # 4. LEGAL BASIS
    legal_pairs = [
        ('第86條', 'Scheme of Arrangement (Section 86, Cayman Islands)'),
        ('第99條', 'Scheme of Arrangement (Section 99, Bermuda)'),
        ('第673條', 'Scheme of Arrangement (Section 673, HK Companies Ordinance)'),
        ('開曼群島', 'Scheme of Arrangement (Section 86, Cayman Islands)'),
    ]
    for kw, label in legal_pairs:
        if kw in t:
            result['method'] = label
            break

    # 5. Offeror - try to find
    for pat in [r'要約人.*?(?:為|为)', r'代表\s+(.+?)\s+作出']:
        m = re.search(pat, t[:8000])
        if m:
            result['offeror'] = m.group(0)[:50]
            break

    results[code] = result

# Write to DB
conn = get_conn()
updated_price = 0
updated_premium = 0
updated_legal = 0

for code, r in results.items():
    case_updates = {}
    if r.get('price') and 0.01 <= r['price'] <= 100:
        case_updates['offer_price_hkd'] = r['price']
        updated_price += 1
    if r.get('premium'):
        case_updates['premium_pct'] = r['premium']
        updated_premium += 1
    if r.get('close'):
        case_updates['last_close_price_hkd'] = r['close']
    if r.get('method'):
        case_updates['method'] = r['method']
        updated_legal += 1
    if r.get('offeror'):
        case_updates['offeror'] = r['offeror']

    if case_updates:
        fields = ', '.join(f'{k}=?' for k in case_updates)
        values = list(case_updates.values()) + [code]
        conn.execute(f'UPDATE cases SET {fields} WHERE stock_code=?', values)

conn.commit()

# Final counts
total = conn.execute('SELECT COUNT(*) FROM cases WHERE status=?', ('Completed',)).fetchone()[0]
with_p = conn.execute('SELECT COUNT(*) FROM cases WHERE status=? AND offer_price_hkd IS NOT NULL', ('Completed',)).fetchone()[0]
with_pr = conn.execute('SELECT COUNT(*) FROM cases WHERE status=? AND premium_pct IS NOT NULL', ('Completed',)).fetchone()[0]
with_l = conn.execute("SELECT COUNT(*) FROM cases WHERE status=? AND method IS NOT NULL AND method != ''", ('Completed',)).fetchone()[0]
conn.close()

print(f'PDFs processed: {len(results)}')
print(f'Price found:    {updated_price}')
print(f'Premium found:  {updated_premium}')
print(f'Legal found:    {updated_legal}')
print()
print(f'=== Completed cases data coverage ===')
print(f'  Total completed:  {total}')
print(f'  With price:       {with_p}/{total}  ({with_p*100//total}%)')
print(f'  With premium:     {with_pr}/{total}  ({with_pr*100//total}%)')
print(f'  With legal basis: {with_l}/{total}  ({with_l*100//total}%)')
print()
print('=== Price extracted (sample) ===')
for code, r in sorted(results.items()):
    if r.get('price') and 0.01 <= r['price'] <= 100:
        prem = f'{r["premium"]}%' if r.get('premium') else '?'
        print(f'  {code:<8} HK${r["price"]:<8.2f}  prem={prem}')
