import json, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

with open('G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data/all_privatization_cases.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

targets = ['00933','00935','00973','00982','00993','01025','01158','01212','01275','01296','01297','01317','01366','01469','01492','01589','01649','01665','01730']

for t in targets:
    found = False
    for c in data['cases']:
        sc = (c.get('stock_code','') or '').strip()
        if sc == t:
            anns = c.get('announcements', [])
            if anns:
                first = anns[0]
                d = first.get('date', '')
                link = first.get('link', '')
                title = first.get('title', '')
                name = c.get('stock_name', '')
                print(f'{t}|{name}|{d}|{link}')
            found = True
            break
    if not found:
        print(f'{t}|NOT_FOUND||')
