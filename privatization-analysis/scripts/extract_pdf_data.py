#!/usr/bin/env python3
"""
Batch extract key data from 129 privatization PDFs using pdfplumber.
Extracts: offer price, premium %, offeror, legal basis, voting result, timing
"""
import json
import os
import re
import sys
import glob
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from db_manager import get_conn, upsert_case

PDF_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "announcements_pdf")
SUMMARY_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "pdf_extraction_results.json")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/101.0.4951.67 Safari/537.36"
}


def extract_from_pdf(pdf_path):
    """Extract key data from a privatization PDF."""
    try:
        import pdfplumber
    except ImportError:
        print("pdfplumber not installed")
        return {}

    result = {"file": os.path.basename(pdf_path), "status": "parsed"}

    try:
        with pdfplumber.open(pdf_path) as pdf:
            text = ""
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text += t + "\n"

            result["text_length"] = len(text)
            result["pages"] = len(pdf.pages)

            # 1. Extract offer price
            price_patterns = [
                (r'HK\s*\$[\s]*([\d,]+\.?\d*)\s*每', "price_per_share"),
                (r'每股[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)', "price_per_share"),
                (r'每股[\s]*作價[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)', "price_per_share"),
                (r'每股[\s]*([\d,]+\.?\d*)\s*港', "price_per_share"),
                (r'要約價[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)', "price_per_share"),
                (r'註銷價[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)', "price_per_share"),
                (r'現金[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)', "cash_consideration"),
            ]
            for pat, key in price_patterns:
                m = re.search(pat, text)
                if m:
                    try:
                        val = float(m.group(1).replace(",", ""))
                        result[key] = val
                        break
                    except:
                        pass

            # 2. Extract premium percentage
            prem_pat = r'溢價[\s]*約[\s]*([\d,]+\.?\d*)\s*%'
            m = re.search(prem_pat, text)
            if m:
                try:
                    result["premium_pct"] = float(m.group(1))
                except:
                    pass

            prem_pat2 = r'溢價[\s]*([\d,]+\.?\d*)\s*%'
            m = re.search(prem_pat2, text)
            if m:
                try:
                    result["premium_pct"] = float(m.group(1))
                except:
                    pass

            # 3. Extract last closing price
            close_pat = r'最後[\s]*交易日[\s]*收市價[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)'
            m = re.search(close_pat, text)
            if m:
                try:
                    result["last_close"] = float(m.group(1).replace(",", ""))
                except:
                    pass

            close_pat2 = r'收市價[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)'
            m = re.search(close_pat2, text)
            if m and "last_close" not in result:
                try:
                    result["last_close"] = float(m.group(1).replace(",", ""))
                except:
                    pass

            # 4. Extract voting percentage
            vote_pats = [
                (r'([\d,]+\.?\d*)\s*%\s*.*投贊成', "voting_for_pct"),
                (r'贊成.*票[\s]*[共]*[\s]*([\d,]+\.?\d*)\s*%', "voting_for_pct"),
                (r'投票.*([\d,]+\.?\d*)\s*%.*贊成', "voting_for_pct"),
            ]
            for pat, key in vote_pats:
                m = re.search(pat, text)
                if m:
                    try:
                        result[key] = float(m.group(1))
                        break
                    except:
                        pass

            # 5. Extract offeror name
            offeror_pat = r'由[\s]*([^，。]{3,60}?)[\s]*（[\s]*「[\s]*要約人[\s]*」'
            m = re.search(offeror_pat, text)
            if m:
                result["offeror"] = m.group(1).strip()[:80]

            offeror_pat2 = r'要約人[\s]*「[\s]*([^」]{3,60}?)[\s]*」'
            m2 = re.search(offeror_pat2, text)
            if m2 and "offeror" not in result:
                result["offeror"] = m2.group(1).strip()[:80]

            # 6. Extract legal basis
            legal_pats = [
                (r'第\s*86\s*條', "Section 86 (Cayman)"),
                (r'第\s*99\s*條', "Section 99 (Bermuda)"),
                (r'第\s*673\s*條', "Section 673 (HK CO)"),
                (r'第\s*674\s*條', "Section 674 (HK CO)"),
                (r'第\s*670\s*條', "Section 670 (HK CO)"),
                (r'第\s*210\s*條', "Section 210 (Singapore)"),
            ]
            for pat, label in legal_pats:
                if re.search(pat, text):
                    result["legal_basis"] = label
                    break

            # 7. Extract scheme/effective dates
            date_pats = [
                (r'計劃生效日期[\s：:]*([\d]+年[\d]+月[\d]+日)', "effective_date"),
                (r'生效日期[\s：:]*([\d]+年[\d]+月[\d]+日)', "effective_date"),
                (r'撤銷.*上市地位.*日期[\s：:]*([\d]+年[\d]+月[\d]+日)', "delisting_date"),
                (r'退市日期[\s：:]*([\d]+年[\d]+月[\d]+日)', "delisting_date"),
            ]
            for pat, key in date_pats:
                m = re.search(pat, text)
                if m:
                    result[key] = m.group(1)

            # 8. Total transaction value
            value_pats = [
                (r'約[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)\s*億', "total_value_bn"),
                (r'約[\s]*([\d,]+\.?\d*)\s*億[\s]*港', "total_value_bn"),
                (r'總代價[\s]*約[\s]*HK\s*\$[\s]*([\d,]+\.?\d*)', "total_value"),
            ]
            for pat, key in value_pats:
                m = re.search(pat, text)
                if m:
                    try:
                        val = float(m.group(1).replace(",", ""))
                        result[key] = val
                        break
                    except:
                        pass

    except Exception as e:
        result["status"] = f"error: {e}"

    return result


def extract_all():
    """Extract data from all PDFs and update database."""
    pdfs = sorted(glob.glob(os.path.join(PDF_DIR, "*.pdf")))
    print(f"Found {len(pdfs)} PDFs to extract\n")

    results = []
    for i, pdf_path in enumerate(pdfs):
        code = os.path.basename(pdf_path).split("_")[0]
        print(f"  [{i+1}/{len(pdfs)}] {code}...", end=" ", flush=True)

        data = extract_from_pdf(pdf_path)
        data["stock_code"] = code
        results.append(data)

        # Extract summary
        price = data.get("price_per_share")
        prem = data.get("premium_pct")
        offeror = data.get("offeror", "")[:25]
        vote = data.get("voting_for_pct")
        legal = data.get("legal_basis", "")

        price_str = f"HK${price}" if price else "?"
        prem_str = f"{prem}%" if prem else "?"
        vote_str = f"{vote}%" if vote else "?"
        print(f"price={price_str} prem={prem_str} legal={legal} vote={vote_str}")

    # Save all results
    output = {
        "extracted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(results),
        "with_price": sum(1 for r in results if r.get("price_per_share")),
        "with_premium": sum(1 for r in results if r.get("premium_pct")),
        "with_offeror": sum(1 for r in results if r.get("offeror")),
        "with_voting": sum(1 for r in results if r.get("voting_for_pct")),
        "results": results,
    }

    with open(SUMMARY_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\n{'='*60}")
    print(f"EXTRACTION SUMMARY")
    print(f"{'='*60}")
    print(f"Total PDFs:         {output['total']}")
    print(f"Price found:        {output['with_price']} / {output['total']}")
    print(f"Premium found:      {output['with_premium']} / {output['total']}")
    print(f"Offeror found:      {output['with_offeror']} / {output['total']}")
    print(f"Voting result:      {output['with_voting']} / {output['total']}")
    print(f"\nSaved: {SUMMARY_FILE}")

    return results


if __name__ == "__main__":
    extract_all()
