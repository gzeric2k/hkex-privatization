import json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

with open('G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data/all_privatization_cases.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

targets = ['00933','00935','00973','00982','00993','01025','01158','01212','01275','01296','01297','01317','01366','01469','01492','01589','01649','01665','01730']

for t in targets:
    found = False
    for c in data['cases']:
        sc = (c.get('stock_code','') or '').strip()
        # Handle <br/> in stock code
        sc_clean = sc.split('<br/>')[0].strip()
        if sc_clean == t:
            anns = c.get('announcements', [])
            name = c.get('stock_name', '')
            print(f'\n=== {t} | {name} ===')
            for i, ann in enumerate(anns):
                d = ann.get('date', '')
                title = ann.get('title', '')
                link = ann.get('link', '')
                print(f'  [{i}] {d} | {title[:100]}')
                print(f'      {link}')
            found = True
            break
    if not found:
        print(f'\n=== {t} | NOT FOUND ===')
