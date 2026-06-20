import json, os, re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

DATA_DIR = 'G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data'
PDF_DIR = os.path.join(DATA_DIR, 'announcements_pdf')
REPORT_DIR = 'G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/output/reports'

# Load JSON data
with open(os.path.join(DATA_DIR, 'all_privatization_cases.json'), 'r', encoding='utf-8') as f:
    jdata = json.load(f)

# Build lookup by code
code_map = {}
for c in jdata['cases']:
    sc = (c.get('stock_code','') or '').strip().split('<br/>')[0].strip()
    if sc not in code_map:
        code_map[sc] = c

def find_text_file(code, date=None):
    """Find the best text file for a code"""
    candidates = []
    for fname in os.listdir(PDF_DIR):
        if fname.startswith(code + '_') and fname.endswith('_text.txt'):
            candidates.append(fname)
    # Prefer initial offer docs, then larger files
    initial = [f for f in candidates if '_initial_' in f]
    if initial:
        return os.path.join(PDF_DIR, initial[0])
    # Prefer larger files (more content = more likely has pricing)
    candidates.sort(key=lambda x: os.path.getsize(os.path.join(PDF_DIR, x)), reverse=True)
    for f in candidates:
        path = os.path.join(PDF_DIR, f)
        if os.path.getsize(path) > 2000:  # at least 2KB of text
            return path
    return os.path.join(PDF_DIR, candidates[0]) if candidates else None

def extract_pricing(text):
    """Extract pricing data using regex patterns"""
    result = {
        'offer_price': 'N/A',
        'premium': 'N/A',
        'total_consideration': 'N/A',
        'offeror': 'N/A',
        'method': 'N/A',
        'details': []
    }
    
    # Offer price - multiple patterns
    price_patterns = [
        r'註銷價.*?每股.*?(\d+\.?\d*)\s*港元',
        r'要約價.*?每股.*?(\d+\.?\d*)\s*港元',
        r'每股.*?(\d+\.?\d*)\s*港元.*?現金',
        r'現金\s*(\d+\.?\d*)\s*港元',
        r'每股.*?現金\s*(\d+\.?\d*)\s*港元',
        r'註銷價\s*(\d+\.?\d*)\s*港元',
        r'要約價\s*(\d+\.?\d*)\s*港元',
        r'每股要約.*?\n.*?現金\s*(\d+\.?\d*)\s*港元',
        r'HK\$\s*(\d+\.?\d*)',
        r'每股.*?HK\$\s*(\d+\.?\d*)',
        r'按.*?註銷價.*?每股.*?(\d+\.?\d*)\s*港元',
    ]
    
    for pat in price_patterns:
        matches = re.findall(pat, text)
        if matches:
            # Take the most reasonable price (between 0.1 and 1000)
            for m in matches:
                try:
                    val = float(m)
                    if 0.1 < val < 1000:
                        result['offer_price'] = f'HK${val:.3f}'
                        break
                except:
                    pass
            if result['offer_price'] != 'N/A':
                break
    
    # Check for share swap
    if '換股' in text or '股份交換' in text or '以股代息' in text:
        if result['offer_price'] == 'N/A':
            result['method'] = 'Share Swap'
    
    # Total consideration
    tc_patterns = [
        r'總.*?代價.*?約[為]?\s*(\d[\d,.]*)\s*[億萬千百]*港元',
        r'總現金代價.*?為\s*(\d[\d,.]*)\s*港元',
        r'總現金代價.*?約[為]?\s*(\d[\d,.]*)\s*港元',
        r'總.*?價值.*?約[為]?\s*(\d[\d,.]*)\s*港元',
        r'最高現金代價.*?為\s*(\d[\d,.]*)\s*港元',
        r'最高.*?代價.*?約[為]?\s*(\d[\d,.]*)\s*港元',
    ]
    
    for pat in tc_patterns:
        matches = re.findall(pat, text)
        if matches:
            tc = matches[0].replace(',', '').replace('.', '')
            try:
                val = float(tc)
                if val > 1000000000:
                    result['total_consideration'] = f'HK${val/1000000000:.2f}B'
                elif val > 1000000:
                    result['total_consideration'] = f'HK${val/1000000:.1f}M'
                else:
                    result['total_consideration'] = f'HK${val:,.0f}'
            except:
                result['total_consideration'] = f'HK${tc}'
            break
    
    # Premium
    premium_patterns = [
        r'溢價[約]?\s*(\d+\.?\d*)\s*%',
        r'較.*?收市價.*?(\d+\.?\d*)\s*港元.*?溢價.*?(\d+\.?\d*)\s*%',
    ]
    
    prem_found = re.findall(r'溢價[約]?\s*(\d+\.?\d*)\s*%', text)
    if prem_found:
        # Take the first premium (usually vs last close)
        result['premium'] = f'{prem_found[0]}%'
    
    # Offeror name
    offeror_patterns = [
        r'([A-Z][A-Za-z\s\(\)\.\&]+Limited)\s*[\n（]',
        r'（([^）]{3,30})有限公司）',
        r'代表\s*(\w[\w\s]{3,40})\s*提出',
        r'(\w[\w\s]{3,40}有限公司).*?要約人',
    ]
    
    # Try to find company names after stock code in page 1
    for pat in [r'（股份代號[：:]\s*\d+）\s*\n\s*([^\n]{3,60})\s*\n', 
                r'（股份代號[：:]\s*\d+）\s*\n\s*([^\n]{3,60})']:
        m = re.search(pat, text)
        if m:
            name = m.group(1).strip()
            if len(name) > 5 and '香港' not in name[:4]:
                result['offeror'] = name
                break
    
    # Try to find offeror from joint announcement title
    if result['offeror'] == 'N/A':
        m = re.search(r'代表\s*([^代]{5,40}?)\s*(提出|就)', text)
        if m:
            result['offeror'] = m.group(1).strip()
    
    return result

# Process each target case
targets = ['00933','00935','00973','00982','00993','01025','01158','01212','01275',
           '01296','01297','01317','01366','01469','01492','01589','01649','01665','01730']

# Manual data for cases we've already confirmed
manual_data = {
    '00933': {
        'note': 'This is a FORCED DELISTING by HKEX under Listing Rule 6.01A, not a privatization offer.',
        'offer_price': 'N/A (Forced Delisting)',
        'premium': 'N/A',
        'total_consideration': 'N/A',
        'method': 'Forced Delisting (Rule 6.01A)',
        'offeror': 'N/A (HKEX delisting)'
    },
    '00935': {
        'offer_price': 'HK$1.280',
        'premium': 'See composite document',
        'total_consideration': 'HK$1.56B',
        'method': 'Voluntary General Offer (Cash)',
        'offeror': 'Great River Smarter Logistics (Hong Kong) Limited (宏川智慧物流)'
    },
    '01297': {
        'offer_price': 'HK$0.330',
        'premium': '29.41% (vs last close HK$0.255)',
        'total_consideration': 'HK$403.4M (cash portion HK$209.7M)',
        'method': 'Scheme of Arrangement (Section 86)',
        'offeror': 'Worth Glory Limited'
    },
    '01492': {
        'offer_price': 'HK$1.132',
        'premium': '11.0% (vs last close HK$1.020)',
        'total_consideration': 'HK$2.95B (max cash HK$1.66B)',
        'method': 'Mandatory General Offer (Cash)',
        'offeror': 'Wholesome Harvest Limited'
    },
    '01589': {
        'offer_price': 'HK$4.350',
        'premium': 'See composite document',
        'total_consideration': 'See composite document',
        'method': 'Mandatory Unconditional Cash Offer',
        'offeror': 'JD Property Group Corporation'
    },
    '01665': {
        'offer_price': 'HK$0.930 (cancellation) + HK$0.070 (special dividend) = HK$1.000 total',
        'premium': 'See composite document',
        'total_consideration': 'See composite document',
        'method': 'Scheme of Arrangement (Section 86) + Special Dividend',
        'offeror': 'Puga Holdings Limited + Pentamaster Corporation Berhad'
    },
    '01025': {
        'offer_price': 'See initial 2015 offer document',
        'premium': 'See 2015 composite document',
        'total_consideration': 'See 2015 composite document',
        'method': 'Voluntary Conditional Offer (H-shares + Domestic shares)',
        'offeror': 'Wumei Holdings, Inc. (物美控股集團)'
    },
}

results = {}
for code in targets:
    print(f'\n=== {code} ===')
    
    if code in manual_data:
        results[code] = manual_data[code]
        print(f"  Using manual data: {manual_data[code].get('offer_price', 'N/A')}")
        continue
    
    txtpath = find_text_file(code)
    if not txtpath:
        print(f"  No text file found!")
        results[code] = {'offer_price': 'N/A', 'premium': 'N/A', 'total_consideration': 'N/A', 'method': 'N/A', 'offeror': 'N/A'}
        continue
    
    try:
        with open(txtpath, 'r', encoding='utf-8') as f:
            text = f.read()
    except:
        results[code] = {'offer_price': 'N/A', 'premium': 'N/A', 'total_consideration': 'N/A', 'method': 'N/A', 'offeror': 'N/A'}
        continue
    
    pricing = extract_pricing(text)
    results[code] = pricing
    print(f"  Price: {pricing['offer_price']}")
    print(f"  Premium: {pricing['premium']}")
    print(f"  Consideration: {pricing['total_consideration']}")
    print(f"  File: {os.path.basename(txtpath)}")

# Save results
with open(os.path.join(DATA_DIR, '_pricing_extracted.json'), 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=2)

print('\n=== SUMMARY ===')
for code, data in results.items():
    print(f"{code}: {data.get('offer_price', 'N/A')}")
print(f"\nResults saved to _pricing_extracted.json")
