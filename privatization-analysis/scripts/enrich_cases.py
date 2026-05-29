#!/usr/bin/env python3
"""
Enrich and filter the 10-year scan results.
- Remove non-privatization entries (preferred share redemptions, debt securities)
- Classify each case
- Import into database
"""
import json
import os
import sys
import re
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from db_manager import init_db, upsert_case, save_analysis_run, get_conn

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCAN_FILE = os.path.join(BASE_DIR, "data", "all_privatization_cases.json")
INDEX_FILE = os.path.join(BASE_DIR, "data", "case_index.json")


# ── Classification rules ────────────────────────────────────────

EXCLUDE_PATTERNS = [
    # Bank preferred share redemptions
    r"境外優先股.*贖回", r"贖回境外優先股", r"優先股.*贖回", r"永續境外優先股",
    r"贖回通告", r"非累積境外優先股",
    # Debt securities
    r"債務證券", r"債券", r"發行通函.*債務",
    # Structured products
    r"牛熊證", r"衍生權證", r"股票掛鉤票據",
    # Warrant expiries
    r"認股權證", r"認購權屆滿",
    # Routine/administrative
    r"月報表", r"翌日披露報表",
    # Share repurchase (not privatization)
    r"股份購回",
]

PRIVATIZATION_KEYWORDS = ["私有化", "撤銷上市", "撤銷", "取消上市"]
TAKEOVER_KEYWORDS = ["收購", "要約", "收購守則"]
RESTRUCTURING_KEYWORDS = ["集團重組", "協議安排", "重組"]

CERTAIN_PRIVATIZATION_CODES = {
    "00019": ("太古股份公司A", "Swire Pacific"),
    "00053": ("國浩集團", "Guoco Group"),
    "00098": ("興發鋁業", "Xingfa Aluminium"),
    "00127": ("華人置業", "Chinese Estates"),
    "00128": ("安寧控股", "Envoy Holdings"),
    "00255": ("龍記集團", "Lung Kee Group"),
    "00373": ("聯合集團", "Allied Group"),
    "00422": ("越南製造加工出口", "VMEP"),
    "00533": ("金利來集團", "Goldlion"),
    "00570": ("中國中藥", "China Traditional Chinese Medicine"),
    "00579": ("京能清潔能源", "Jingneng Clean Energy"),
    "00743": ("亞洲水泥（中國）", "Asia Cement China"),
    "00751": ("創維集團", "Skyworth Group"),
    "00817": ("中國金茂", "China Jinmao"),
    "00825": ("新世界百貨中國", "New World Department Store China"),
    "00878": ("金朝陽集團", "Soundwill"),
    "00933": ("非凡領越", "Viva Good China"),
    "01030": ("新城發展控股", "Seazen Group"),
    "01060": ("阿里影業", "Alibaba Pictures"),
    "01133": ("哈爾濱電氣", "Harbin Electric"),
    "01317": ("楓葉教育", "Maple Leaf Education"),
    "01787": ("山東黃金", "Shandong Gold"),
    "01970": ("IMAX CHINA", "IMAX China"),
    "02136": ("利福中國", "Lifestyle China"),
    "02196": ("復星醫藥", "Fosun Pharma"),
    "02319": ("蒙牛乳業", "Mengniu Dairy - Yashili privatization"),
    "02688": ("新奧能源", "ENN Energy"),
    "02696": ("復宏漢霖", "Henlius"),
    "03336": ("巨騰國際", "Juteng International"),
    "03813": ("寶勝國際", "Pou Sheng International"),
    "03991": ("長虹佳華", "Changhong Jiahua"),
    "06098": ("碧桂園服務", "Country Garden Services"),
    "06808": ("高鑫零售", "RT-Mart"),
    "06887": ("東陽光藥", "HEC Pharm"),
    "06896": ("金嗓子", "Golden Throat"),
}


def is_excluded(title, stock_code, stock_name):
    """Check if an announcement should be excluded (not a real privatization)."""
    combined = f"{stock_code} {stock_name} {title}"
    for pat in EXCLUDE_PATTERNS:
        if re.search(pat, combined):
            return True, pat

    # Bank/financial institution preferred share redemptions
    bank_codes = ["00939", "01398", "01988", "02016", "03968", "03988"]
    if stock_code in bank_codes:
        if "贖回" in title or "redemption" in title.lower():
            return True, "bank preferred share redemption"

    return False, None


def classify_case(stock_code, stock_name, announcements):
    """Classify a case as privatization, takeover, or other."""
    titles = " ".join(a.get("title", "") for a in announcements)
    combined = f"{stock_code} {stock_name} {titles}"

    has_privatization = any(kw in combined for kw in PRIVATIZATION_KEYWORDS)
    has_takeover = any(kw in combined for kw in TAKEOVER_KEYWORDS)
    has_restructuring = any(kw in combined for kw in RESTRUCTURING_KEYWORDS)

    if has_privatization:
        return "Privatization"
    if has_takeover:
        return "Takeover"
    if has_restructuring:
        return "Restructuring"
    return "Related"


def enrich_and_import():
    """Enrich scan data, filter, and import to database."""
    with open(SCAN_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    cases_raw = data.get("cases", [])
    print(f"Loaded {len(cases_raw)} raw cases from scan")

    # Initialize DB
    init_db()
    print("Database initialized")

    # Process each case
    imported = 0
    excluded = 0
    enriched = []
    enrichment_warnings = []

    for c in cases_raw:
        code = c["stock_code"]
        # Handle multi-stock codes
        primary_code = code.split("<br/>")[0]
        name = c.get("stock_name", "?")
        anns = c.get("announcements", [])

        # Get the most recent/privatization-related title
        latest_title = ""
        for a in sorted(anns, key=lambda x: x.get("date", ""), reverse=True):
            t = a.get("title", "")
            if "私有化" in t or "撤銷" in t:
                latest_title = t
                break
        if not latest_title and anns:
            latest_title = anns[-1].get("title", "")

        # Exclude non-privatization
        reason = None
        excluded_flag, reason = is_excluded(latest_title, code, name)
        if excluded_flag:
            excluded += 1
            continue

        # Classify
        classification = classify_case(code, name, anns)

        # Determine status
        has_withdrawal = "撤回" in latest_title or "終止" in latest_title or "终止" in latest_title
        has_effective = "生效" in latest_title or "完成" in latest_title

        # Parse dates
        dates = sorted([a["date"] for a in anns if a.get("date")])
        first_date = dates[0] if dates else ""
        last_date = dates[-1] if dates else ""

        status = "Completed" if has_effective else ("Failed/Withdrawn" if has_withdrawal else "In Progress")

        # Build case dict
        case_dict = {
            "stock_code": primary_code,
            "company_name": name,
            "company_name_cn": name,
            "industry": "",
            "offeror": "",
            "announcement_date": first_date,
            "effective_date": last_date if has_effective else "",
            "status": status,
            "notes": f"Classification: {classification}. Found via HKEX privatization category scan. {len(anns)} announcements.",
        }

        # Check if known in existing index
        if os.path.exists(INDEX_FILE):
            with open(INDEX_FILE, "r", encoding="utf-8") as f:
                index = json.load(f)
            if primary_code in index:
                existing = index[primary_code]
                # Preserve richer data
                for key in ["offer_price_hkd", "last_close_price_hkd", "premium_pct",
                           "total_value_hkd_billion", "method", "voting_approval_pct",
                           "offeror", "industry"]:
                    if existing.get(key):
                        case_dict[key] = existing[key]
                case_dict["company_name_cn"] = existing.get("company_name_cn", name)
                enrichment_warnings.append(f"  {primary_code}: merged with existing data")

        # Import to DB
        upsert_case(case_dict)
        imported += 1

        enriched.append({
            "stock_code": primary_code,
            "stock_name": name[:30],
            "classification": classification,
            "status": status,
            "announcement_count": len(anns),
            "date_range": f"{first_date} ~ {last_date}",
        })

        print(f"  [{'OK' if status == 'Completed' else '?'}] {primary_code} {name[:25]} | {classification} | {status}")

    # Summary
    print(f"\n{'='*60}")
    print(f"IMPORT SUMMARY")
    print(f"{'='*60}")
    print(f"Total raw:       {len(cases_raw)}")
    print(f"Excluded:        {excluded}")
    print(f"Imported to DB:  {imported}")
    print(f"Warnings:        {len(enrichment_warnings)}")

    # Save enriched list
    enriched_path = os.path.join(BASE_DIR, "data", "enriched_cases.json")
    with open(enriched_path, "w", encoding="utf-8") as f:
        json.dump(enriched, f, ensure_ascii=False, indent=2)
    print(f"\nEnriched list saved: {enriched_path}")

    # Print categorized table
    completed = [c for c in enriched if c["status"] == "Completed"]
    in_progress = [c for c in enriched if c["status"] != "Completed"]
    print(f"\n=== COMPLETED PRIVATIZATIONS ({len(completed)}) ===")
    for c in sorted(completed, key=lambda x: x["stock_code"]):
        print(f"  {c['stock_code']:>6} {c['stock_name']:<28} {c['classification']:<15} {c['status']:<18}")

    print(f"\n=== IN PROGRESS / OTHER ({len(in_progress)}) ===")
    for c in sorted(in_progress, key=lambda x: x["stock_code"]):
        print(f"  {c['stock_code']:>6} {c['stock_name']:<28} {c['classification']:<15} {c['status']:<18}")

    return enriched


if __name__ == "__main__":
    enrich_and_import()
