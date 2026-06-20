"""Extract text from Batch 3 PDFs using pdfplumber."""
import pdfplumber
import os
import sys
import io

# Ensure UTF-8 output
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

base_dir = r"G:\Investment_Portfolio\Privitisation-HKEX\privatization-analysis\data\announcements_pdf"

cases = [
    ("01300_20230629.pdf", "01300_20230629_text.txt"),
    ("01970_20230713.pdf", "01970_20230713_text.txt"),
    ("02136_20241206.pdf", "02136_20241206_text.txt"),
    ("02196_20240624.pdf", "02196_20240624_text.txt"),
    ("02688_20250416.pdf", "02688_20250416_text.txt"),
    ("02696_20240624.pdf", "02696_20240624_text.txt"),
    ("03813_20180121.pdf", "03813_20180121_text.txt"),
    ("06896_20210812.pdf", "06896_20210812_text.txt"),
]

for pdf_file, txt_file in cases:
    pdf_path = os.path.join(base_dir, pdf_file)
    txt_path = os.path.join(base_dir, txt_file)
    
    print(f"\n{'='*80}")
    print(f"Extracting: {pdf_file}")
    print(f"{'='*80}")
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            full_text = ""
            for i, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text:
                    full_text += f"\n--- Page {i+1} ---\n"
                    full_text += text + "\n"
            
            # Save full text
            with open(txt_path, 'w', encoding='utf-8') as f:
                f.write(full_text)
            
            print(f"Pages: {len(pdf.pages)}, Text length: {len(full_text)} chars")
            print(f"Saved to: {txt_file}")
            # Print first 4000 chars for preview
            print(f"\n[PREVIEW - first 4000 chars]\n{full_text[:4000]}")
            
    except Exception as e:
        print(f"ERROR: {e}")
        # Try alternate approach
        try:
            import subprocess
            result = subprocess.run(
                ["C:/Users/jeche/.workbuddy/binaries/python/envs/default/Scripts/python.exe", "-c",
                 f"import pdfplumber; pdf=pdfplumber.open(r'{pdf_path}'); "
                 f"text='\\n'.join([p.extract_text() or '' for p in pdf.pages]); "
                 f"print(f'Pages: {{len(pdf.pages)}}, Chars: {{len(text)}}'); "
                 f"print(text[:4000])"],
                capture_output=True, text=True, timeout=120
            )
            print("Subprocess result:", result.stdout[:2000])
            if result.stderr:
                print("Subprocess stderr:", result.stderr[:500])
        except Exception as e2:
            print(f"Subprocess also failed: {e2}")

print("\nDone!")
