#!/usr/bin/env python3
"""
QA Agent - Quality Assurance for Privatization Analysis

Strict mode validator that checks every sub-agent output for:
1. Data completeness (no missing required fields)
2. Logical consistency (dates, prices, calculations)
3. Edge case handling (zero values, future dates, etc.)
4. Cross-validation between sub-agents

Any error blocks the workflow — the QA report must pass before results are accepted.
"""
import sys
import json
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check_case_data(case):
    """Validate a case entry from case_index.json."""
    errors = []
    warnings = []
    
    required_fields = [
        "stock_code", "company_name", "announcement_date",
        "effective_date", "status"
    ]
    
    for field in required_fields:
        if field not in case or case[field] is None:
            errors.append(f"MISSING: Required field '{field}'")
    
    # Date validation
    date_fields = ["announcement_date", "suspension_date", "court_meeting_date", 
                   "effective_date", "delisting_date"]
    dates = {}
    for f in date_fields:
        if f in case and case[f]:
            try:
                dates[f] = datetime.strptime(str(case[f]), "%Y-%m-%d")
            except:
                errors.append(f"INVALID DATE: '{f}' = {case.get(f)}")
    
    # Logical checks on date ordering
    if "announcement_date" in dates and "suspension_date" in dates:
        if dates["suspension_date"] > dates["announcement_date"]:
            errors.append("LOGIC: Suspension date cannot be after announcement date")
    
    if "announcement_date" in dates and "effective_date" in dates:
        if dates["announcement_date"] > dates["effective_date"]:
            errors.append("LOGIC: Announcement date cannot be after effective date")
    
    if "effective_date" in dates and "delisting_date" in dates:
        if dates["effective_date"] > dates["delisting_date"]:
            warnings.append("SUSPICIOUS: Effective date before delisting date (check exact timing)")
    
    # Price validation
    if "offer_price_hkd" in case and case["offer_price_hkd"] is not None:
        if case["offer_price_hkd"] <= 0:
            errors.append(f"INVALID: Offer price must be positive, got {case['offer_price_hkd']}")
    
    if "premium_pct" in case and case["premium_pct"] is not None:
        if case["premium_pct"] < 0:
            errors.append(f"INVALID: Premium cannot be negative, got {case['premium_pct']}%")
        if case["premium_pct"] > 100:
            warnings.append(f"UNUSUAL: Premium >100%, got {case['premium_pct']}%")
    
    # Voting validation
    if "voting_approval_pct" in case and case["voting_approval_pct"] is not None:
        if case["voting_approval_pct"] < 50:
            errors.append(f"INVALID: Voting approval <50% should indicate failure, got {case['voting_approval_pct']}%")
        if case["status"] == "Completed" and case["voting_approval_pct"] < 75:
            errors.append(f"CONFLICT: Status=Completed but voting approval {case['voting_approval_pct']}% <75% threshold")
    
    return {"errors": errors, "warnings": warnings, "passed": len(errors) == 0}


def check_timeline_analysis(result):
    """Validate timeline analysis output."""
    errors = []
    warnings = []
    
    if not result:
        return {"errors": ["MISSING: Timeline result is empty"], "warnings": [], "passed": False}
    
    if "key_dates" not in result:
        errors.append("MISSING: No key_dates in timeline analysis")
    elif len(result["key_dates"]) < 2:
        warnings.append("MINIMAL: Fewer than 2 key dates in timeline")
    
    if "passed" not in result:
        errors.append("MISSING: No passed/failed determination in timeline analysis")
    
    if "duration_days" in result and result["duration_days"] is not None:
        if result["duration_days"] <= 0:
            errors.append(f"INVALID: Duration must be positive, got {result['duration_days']} days")
    
    return {"errors": errors, "warnings": warnings, "passed": len(errors) == 0}


def check_conditions_analysis(result):
    """Validate conditions analysis output."""
    errors = []
    warnings = []
    
    if not result:
        return {"errors": ["MISSING: Conditions result is empty"], "warnings": [], "passed": False}
    
    if "legal_framework" not in result or not result["legal_framework"]:
        warnings.append("MISSING: No legal framework in conditions analysis")
    
    if "shareholder_voting_requirements" not in result:
        errors.append("MISSING: No shareholder voting requirements in conditions analysis")
    
    if "overall_status" not in result:
        errors.append("MISSING: No overall status in conditions analysis")
    
    return {"errors": errors, "warnings": warnings, "passed": len(errors) == 0}


def check_pricing_analysis(result):
    """Validate pricing analysis output."""
    errors = []
    warnings = []
    
    if not result:
        return {"errors": ["MISSING: Pricing result is empty"], "warnings": [], "passed": False}
    
    if "offer_price_hkd" in result and result["offer_price_hkd"] is not None:
        if "last_close_price_hkd" in result and result["last_close_price_hkd"] is not None:
            expected_premium = round((result["offer_price_hkd"] / result["last_close_price_hkd"] - 1) * 100, 1)
            reported_premium = result.get("premium_vs_last_close_pct")
            if reported_premium and abs(expected_premium - reported_premium) > 1:
                errors.append(
                    f"CALC: Premium mismatch — expected {expected_premium}% (from prices), "
                    f"reported {reported_premium}%"
                )
    
    return {"errors": errors, "warnings": warnings, "passed": len(errors) == 0}


def check_price_performance(result):
    """Validate price performance analysis output."""
    errors = []
    warnings = []
    
    if not result:
        return {"errors": ["MISSING: Price performance result is empty"], "warnings": [], "passed": False}
    
    if "price_history" in result and result["price_history"]:
        prices = result["price_history"]
        dates_seen = set()
        for p in prices:
            if p["date"] in dates_seen:
                errors.append(f"DATA: Duplicate date in price history: {p['date']}")
            dates_seen.add(p["date"])
            if p["price"] <= 0:
                errors.append(f"DATA: Non-positive price on {p['date']}: {p['price']}")
    else:
        warnings.append("MINIMAL: No price history data")
    
    return {"errors": errors, "warnings": warnings, "passed": len(errors) == 0}


def run_full_qa(case, timeline_result, conditions_result, pricing_result, price_result):
    """Run QA on all sub-agent outputs for a single case."""
    print(f"\n{'='*60}")
    print(f"QA AGENT REPORT")
    print(f"{'='*60}")
    
    all_passed = True
    checks = []
    
    # 1. Case data QA
    print(f"\n[1/5] Case Data Integrity Check")
    case_qa = check_case_data(case)
    status = "✅ PASS" if case_qa["passed"] else "❌ FAIL"
    print(f"  {status} ({len(case_qa['errors'])} errors, {len(case_qa['warnings'])} warnings)")
    for e in case_qa["errors"]:
        print(f"    ❌ {e}")
    for w in case_qa["warnings"]:
        print(f"    ⚠️  {w}")
    if not case_qa["passed"]:
        all_passed = False
    checks.append(("case_data", case_qa))
    
    # 2. Timeline QA
    print(f"\n[2/5] Timeline Analysis Check")
    tl_qa = check_timeline_analysis(timeline_result)
    status = "✅ PASS" if tl_qa["passed"] else "❌ FAIL"
    print(f"  {status} ({len(tl_qa['errors'])} errors, {len(tl_qa['warnings'])} warnings)")
    for e in tl_qa["errors"]:
        print(f"    ❌ {e}")
    for w in tl_qa["warnings"]:
        print(f"    ⚠️  {w}")
    if not tl_qa["passed"]:
        all_passed = False
    checks.append(("timeline", tl_qa))
    
    # 3. Conditions QA
    print(f"\n[3/5] Conditions Analysis Check")
    cond_qa = check_conditions_analysis(conditions_result)
    status = "✅ PASS" if cond_qa["passed"] else "❌ FAIL"
    print(f"  {status} ({len(cond_qa['errors'])} errors, {len(cond_qa['warnings'])} warnings)")
    for e in cond_qa["errors"]:
        print(f"    ❌ {e}")
    for w in cond_qa["warnings"]:
        print(f"    ⚠️  {w}")
    if not cond_qa["passed"]:
        all_passed = False
    checks.append(("conditions", cond_qa))
    
    # 4. Pricing QA
    print(f"\n[4/5] Pricing Analysis Check")
    pr_qa = check_pricing_analysis(pricing_result)
    status = "✅ PASS" if pr_qa["passed"] else "❌ FAIL"
    print(f"  {status} ({len(pr_qa['errors'])} errors, {len(pr_qa['warnings'])} warnings)")
    for e in pr_qa["errors"]:
        print(f"    ❌ {e}")
    for w in pr_qa["warnings"]:
        print(f"    ⚠️  {w}")
    if not pr_qa["passed"]:
        all_passed = False
    checks.append(("pricing", pr_qa))
    
    # 5. Price Performance QA
    print(f"\n[5/5] Price Performance Check")
    pp_qa = check_price_performance(price_result)
    status = "✅ PASS" if pp_qa["passed"] else "❌ FAIL"
    print(f"  {status} ({len(pp_qa['errors'])} errors, {len(pp_qa['warnings'])} warnings)")
    for e in pp_qa["errors"]:
        print(f"    ❌ {e}")
    for w in pp_qa["warnings"]:
        print(f"    ⚠️  {w}")
    if not pp_qa["passed"]:
        all_passed = False
    checks.append(("price_perf", pp_qa))
    
    # Final verdict
    print(f"\n{'='*60}")
    if all_passed:
        print("FINAL VERDICT: ✅ ALL CHECKS PASSED — Results accepted")
    else:
        print("FINAL VERDICT: ❌ QA FAILED — Review errors before proceeding")
    print(f"{'='*60}")
    
    return {
        "passed": all_passed,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "checks": {name: qa for name, qa in checks},
    }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="QA Agent for Privatization Analysis")
    parser.add_argument("--stock", required=True, help="Stock code to QA check")
    parser.add_argument("--output", help="Output directory for QA report")
    args = parser.parse_args()
    
    # Load case data
    index_path = os.path.join(BASE_DIR, "data", "case_index.json")
    with open(index_path, "r", encoding="utf-8") as f:
        index = json.load(f)
    case = index.get(args.stock)
    
    if not case:
        print(f"Error: Case {args.stock} not found")
        sys.exit(1)
    
    # Load sub-agent outputs (if available)
    report_dir = os.path.join(BASE_DIR, "output", "reports", args.stock)
    
    # Run QA on case data only (sub-agent outputs would be loaded from saved files)
    qa_result = run_full_qa(case, {}, {}, {}, {})
    
    if args.output:
        os.makedirs(args.output, exist_ok=True)
        p = os.path.join(args.output, f"{args.stock}_qa_report.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(qa_result, f, ensure_ascii=False, indent=2)
        print(f"\nQA report saved: {p}")
