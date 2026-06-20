import pdfplumber, sys, io, os
import traceback

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

def extract_pdf(pdf_path, output_path):
    print(f"Processing: {pdf_path}", file=sys.stderr)
    try:
        pdf = pdfplumber.open(pdf_path)
        text = ''
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                text += t + '\n'
        pdf.close()
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(text)
        print(f"Extracted {len(text)} chars to {output_path}", file=sys.stderr)
        return text[:6000]
    except Exception as e:
        traceback.print_exc()
        return f"ERROR: {e}"

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python extract_pdf.py <pdf_path> <output_txt_path>")
        sys.exit(1)
    result = extract_pdf(sys.argv[1], sys.argv[2])
    print(result)
