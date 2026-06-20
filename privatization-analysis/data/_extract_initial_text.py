import pdfplumber, os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

pdf_dir = 'G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data/announcements_pdf/'

files = [
    '00973_20240617_initial.pdf', '00982_20240527_initial.pdf', '00993_20200706_initial.pdf',
    '01158_20210120_initial.pdf', '01296_20220124_initial.pdf', '01275_20210127_initial.pdf',
    '01366_20230221_initial.pdf', '01469_20241105_initial.pdf', '01649_20210420_initial.pdf',
    '01730_20250704_initial.pdf'
]

for fname in files:
    fpath = os.path.join(pdf_dir, fname)
    txtpath = fpath.replace('.pdf', '_text.txt')
    
    if not os.path.exists(fpath):
        print(f'MISSING PDF: {fname}')
        continue
    
    try:
        with pdfplumber.open(fpath) as pdf:
            pages = pdf.pages[:10]
            lines = []
            for i, page in enumerate(pages):
                t = page.extract_text()
                if t:
                    lines.append(f'===PAGE {i+1}===\n{t}')
                else:
                    lines.append(f'===PAGE {i+1}===\n[No text extracted]')
            
            text = '\n\n'.join(lines)
            
            with open(txtpath, 'w', encoding='utf-8') as f:
                f.write(text)
            
            print(f'OK: {fname} -> {len(text)} chars, {len(pdf.pages)} total pages')
    except Exception as e:
        print(f'FAIL: {fname} - {e}')

print('DONE')
