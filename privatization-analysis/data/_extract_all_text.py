import pdfplumber, os, glob, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

pdf_dir = 'G:/Investment_Portfolio/Privitisation-HKEX/privatization-analysis/data/announcements_pdf/'

files = [
    '00933_20201016.pdf', '00935_20211008.pdf', '00973_20241015.pdf', '00982_20240927.pdf',
    '00993_20201111.pdf', '01025_20160121.pdf', '01158_20210514.pdf', '01212_20221220.pdf',
    '01275_20210830.pdf', '01296_20220530.pdf', '01297_20231214.pdf', '01317_20200724.pdf',
    '01366_20161216.pdf', '01469_20241210.pdf', '01492_20200927.pdf', '01589_20220520.pdf',
    '01649_20201209.pdf', '01665_20241219.pdf', '01730_20251103.pdf'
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

print('DONE extracting all text')
