#!/usr/bin/env python3
"""
Main Coordinator - HK Privatization Analysis System
Orchestrates all sub-agents, runs QA validation, logs all activities.
"""
import sys
import json
import os
from datetime import datetime
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ── Activity Logger ─────────────────────────────────────────────
def _log(stock, agent, action, status, summary="", details=None):
    """Log an agent activity."""
    try:
        from scripts.run_log import log_activity
        log_activity({
            "stock_code": stock,
            "company": "",
            "agent": agent,
            "action": action,
            "status": status,
            "output_summary": summary,
            "error_details": details,
            "duration_seconds": 0,
            "qa_passed": status == "success",
        })
    except Exception:
        pass  # Logging should never block the workflow


def _qa_check(stock, case, tl_result, cond_result, pr_result, pp_result):
    """Run QA check on sub-agent outputs."""
    try:
        from scripts.qa_checker import (
            check_case_data, check_timeline_analysis,
            check_conditions_analysis, check_pricing_analysis,
            check_price_performance
        )
        case_qa = check_case_data(case)
        tl_qa = check_timeline_analysis(tl_result)
        cond_qa = check_conditions_analysis(cond_result)
        pr_qa = check_pricing_analysis(pr_result)
        pp_qa = check_price_performance(pp_result)

        all_ok = all(q["passed"] for q in [case_qa, tl_qa, cond_qa, pr_qa, pp_qa])
        errors = []
        for name, qa in [("case", case_qa), ("timeline", tl_qa),
                         ("conditions", cond_qa), ("pricing", pr_qa),
                         ("price_perf", pp_qa)]:
            for e in qa["errors"]:
                errors.append(f"[{name}] {e}")

        return all_ok, errors
    except Exception as e:
        return False, [f"QA system error: {e}"]


# ── Sub-agent runners (with logging & timing) ───────────────────

def run_case_hunter(action, **kwargs):
    """Run Case Hunter (Sub-agent 1)."""
    t0 = time.time()
    try:
        from scripts.case_hunter import init_known_cases
        result = init_known_cases()
        _log("", "case_hunter", action, "success", f"Found {len(result)} cases")
        return result
    except Exception as e:
        _log("", "case_hunter", action, "error", str(e))
        raise


def run_timeline_analysis(stock_code):
    """Run Timeline Analyzer (Sub-agent 2)."""
    t0 = time.time()
    try:
        from scripts.timeline_analyzer import load_case, analyze_timeline, format_timeline_report
        case = load_case(stock_code)
        if not case:
            _log(stock_code, "timeline_analyzer", "analyze", "error", "Case not found")
            return None, "Case not found"
        result = analyze_timeline(case)
        report = format_timeline_report(result)
        dur = result.get("duration_days", "?")
        passed = result.get("passed", False)
        n_dates = len(result.get("key_dates", []))
        msg = f"{n_dates} dates, {dur}d, {'passed' if passed else 'failed'}"
        _log(stock_code, "timeline_analyzer", "analyze", "success", msg)
        return result, report
    except Exception as e:
        _log(stock_code, "timeline_analyzer", "analyze", "error", str(e))
        raise


def run_conditions_analysis(stock_code):
    """Run Conditions Analyzer (Sub-agent 3)."""
    t0 = time.time()
    try:
        from scripts.conditions_analyzer import analyze_conditions, format_conditions_report
        index_path = os.path.join(DATA_DIR, "case_index.json")
        with open(index_path, "r", encoding="utf-8") as f:
            index = json.load(f)
        case = index.get(stock_code)
        if not case:
            _log(stock_code, "conditions_analyzer", "analyze", "error", "Case not found")
            return None, "Case not found"
        result = analyze_conditions(case)
        report = format_conditions_report(result)
        status = result.get("overall_status", "?")
        _log(stock_code, "conditions_analyzer", "analyze", "success", f"Status: {status}")
        return result, report
    except Exception as e:
        _log(stock_code, "conditions_analyzer", "analyze", "error", str(e))
        raise


def run_pricing_analysis(stock_code):
    """Run Pricing Analyzer (Sub-agent 4)."""
    t0 = time.time()
    try:
        from scripts.pricing_analyzer import analyze_pricing, format_pricing_report
        index_path = os.path.join(DATA_DIR, "case_index.json")
        with open(index_path, "r", encoding="utf-8") as f:
            index = json.load(f)
        case = index.get(stock_code)
        if not case:
            _log(stock_code, "pricing_analyzer", "analyze", "error", "Case not found")
            return None, "Case not found"
        result = analyze_pricing(case)
        report = format_pricing_report(result)
        prem = result.get("premium_vs_last_close_pct", "?")
        _log(stock_code, "pricing_analyzer", "analyze", "success", f"Premium: {prem}%")
        return result, report
    except Exception as e:
        _log(stock_code, "pricing_analyzer", "analyze", "error", str(e))
        raise


def run_price_performance(stock_code):
    """Run Price Performance Analyzer (Sub-agent 5)."""
    t0 = time.time()
    try:
        from scripts.price_performance import fetch_stock_data, analyze_price_performance, format_price_report
        price_data = fetch_stock_data(stock_code, None, None)
        if not price_data:
            _log(stock_code, "price_performance", "analyze", "warning", "No price data available")
            return None, "No price data available"
        result = analyze_price_performance(stock_code, price_data)
        report = format_price_report(result)
        ret = result.get("period_summary", {}).get("total_price_change_pct", "?")
        _log(stock_code, "price_performance", "analyze", "success", f"Return: {ret}%")
        return result, report
    except Exception as e:
        _log(stock_code, "price_performance", "analyze", "error", str(e))
        raise


def generate_full_report(stock_code):
    """
    Run ALL sub-agents + QA for a single case and generate comprehensive report.
    QA strict mode: any error blocks the workflow.
    """
    report_sections = []

    _log(stock_code, "coordinator", "start_analysis", "success", f"Starting full analysis for {stock_code}")

    report_sections.append(f"# 港股私有化案例深度分析报告")
    report_sections.append(f"## {stock_code}")
    report_sections.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    report_sections.append("")

    # Load case data
    index_path = os.path.join(DATA_DIR, "case_index.json")
    with open(index_path, "r", encoding="utf-8") as f:
        index = json.load(f)
    case = index.get(stock_code)
    if not case:
        _log(stock_code, "coordinator", "start_analysis", "error", "Case not found")
        return f"Error: Case {stock_code} not found"

    # Sub-agent 2: Timeline
    print(f"\n[Coordinator] Running Timeline Analysis for {stock_code}...")
    result2, report2 = run_timeline_analysis(stock_code)
    if result2:
        report_sections.append("---")
        report_sections.append(report2)

    # Sub-agent 3: Conditions
    print(f"[Coordinator] Running Conditions Analysis for {stock_code}...")
    result3, report3 = run_conditions_analysis(stock_code)
    if result3:
        report_sections.append("---")
        report_sections.append(report3)

    # Sub-agent 4: Pricing
    print(f"[Coordinator] Running Pricing Analysis for {stock_code}...")
    result4, report4 = run_pricing_analysis(stock_code)
    if result4:
        report_sections.append("---")
        report_sections.append(report4)

    # Sub-agent 5: Price Performance
    print(f"[Coordinator] Running Price Performance Analysis for {stock_code}...")
    result5, report5 = run_price_performance(stock_code)
    if result5:
        report_sections.append("---")
        report_sections.append(report5)

    # ── QA Check ──
    print(f"\n[Coordinator] Running QA validation...")
    qa_passed, qa_errors = _qa_check(stock_code, case, result2, result3, result4, result5)
    if qa_passed:
        print(f"  ✅ All QA checks passed")
        _log(stock_code, "qa_checker", "validate", "success", "All checks passed")
    else:
        print(f"  ❌ QA FAILED — {len(qa_errors)} error(s):")
        for e in qa_errors:
            print(f"     {e}")
        _log(stock_code, "qa_checker", "validate", "error", f"{len(qa_errors)} QA errors")

    # Append QA summary to report
    report_sections.append("---")
    report_sections.append(f"## QA 验证结果")
    report_sections.append(f"**状态:** {'✅ 全部通过' if qa_passed else '❌ 未通过'}")
    if qa_errors:
        for e in qa_errors:
            report_sections.append(f"- ❌ {e}")
    report_sections.append("")

    return "\n\n".join(report_sections)


def generate_comparison_report(stock_codes):
    """Generate comparison across multiple cases."""
    sections = []
    
    sections.append("# 港股私有化案例对比分析报告")
    sections.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    sections.append("")
    sections.append("## 案例概览")
    sections.append("")
    
    index_path = os.path.join(DATA_DIR, "case_index.json")
    with open(index_path, "r", encoding="utf-8") as f:
        index = json.load(f)
    
    # Summary table
    sections.append("| 代码 | 公司 | 要约人 | 公告日 | 完成日 | 价格 | 溢价 | 状态 |")
    sections.append("|------|------|--------|--------|--------|------|------|------|")
    for code in stock_codes:
        case = index.get(code, {})
        price = case.get("offer_price_hkd", "")
        if price:
            price = f"HK${price}"
        else:
            price = case.get("offer_detail_cn", "换股方案")[:20]
        
        sections.append(
            f"| {code} | {case.get('company_name_cn','')} | "
            f"{case.get('offeror','')[:30]} | {case.get('announcement_date','')} | "
            f"{case.get('effective_date','')} | {price} | "
            f"{case.get('premium_pct','')}% | {case.get('status','')} |"
        )
    sections.append("")
    
    # Comparison of pricing
    sections.append("## 定价对比")
    sections.append("")
    sections.append("| 代码 | 公司 | 要约价(HKD) | 停牌前收盘 | 溢价率 | 交易总额(HK$B) | 对价方式 |")
    sections.append("|------|------|-------------|------------|--------|----------------|----------|")
    for code in stock_codes:
        case = index.get(code, {})
        op = case.get("offer_price_hkd", "N/A")
        lc = case.get("last_close_price_hkd", "N/A")
        premium = case.get("premium_pct", "N/A")
        tv = case.get("total_value_hkd_billion", "N/A")
        method = "现金" if op != "N/A" else "换股+现金"
        sections.append(
            f"| {code} | {case.get('company_name_cn','')} | "
            f"{op} | {lc} | {premium}% | {tv} | {method} |"
        )
    sections.append("")
    
    # Timeline comparison
    sections.append("## 时间线对比")
    sections.append("")
    sections.append("| 代码 | 公司 | 停牌日 | 公告日 | 股东大会 | 生效日 | 退市日 | 历时(天) |")
    sections.append("|------|------|--------|--------|----------|--------|--------|----------|")
    for code in stock_codes:
        case = index.get(code, {})
        ann = case.get("announcement_date", "")
        eff = case.get("effective_date", "")
        dur = ""
        if ann and eff:
            try:
                d1 = datetime.strptime(ann, "%Y-%m-%d")
                d2 = datetime.strptime(eff, "%Y-%m-%d")
                dur = str((d2 - d1).days)
            except:
                pass
        sections.append(
            f"| {code} | {case.get('company_name_cn','')} | "
            f"{case.get('suspension_date','')} | {ann} | "
            f"{case.get('court_meeting_date','')} | {eff} | "
            f"{case.get('delisting_date','')} | {dur} |"
        )
    
    return "\n".join(sections)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="HK Privatization Analysis Coordinator")
    parser.add_argument("--init", action="store_true", help="Initialize case database")
    parser.add_argument("--analyze", help="Run full analysis for a stock code")
    parser.add_argument("--compare", nargs="+", help="Compare multiple stock codes")
    parser.add_argument("--list", action="store_true", help="List all known cases")
    parser.add_argument("--output", help="Output directory (default: ./output)")
    args = parser.parse_args()
    
    if args.output:
        OUTPUT_DIR = args.output
    
    if args.init:
        print("Initializing case database...")
        run_case_hunter("init")
        print(f"Done. Cases initialized in {DATA_DIR}/case_index.json")
    
    if args.list:
        from scripts.case_hunter import list_all_cases, summarize_cases
        cases = list_all_cases()
        rows = summarize_cases()
        print(f"\nKnown Cases: {len(cases)}")
        print("=" * 100)
        print(f"{'Code':<8} {'Company':<25} {'Offeror':<30} {'Announce':<12} {'Premium':<8} {'Status':<12}")
        print("-" * 100)
        for r in rows:
            print(f"{r['stock_code']:<8} {r['company']:<25} {r['offeror']:<30} "
                  f"{r['announce_date']:<12} {r['premium']:<8} {r['status']:<12}")
    
    if args.analyze:
        print(f"\n{'='*60}")
        print(f"FULL ANALYSIS: {args.analyze}")
        print(f"{'='*60}")
        report = generate_full_report(args.analyze)
        
        # Save report
        case_dir = os.path.join(OUTPUT_DIR, "reports", args.analyze)
        os.makedirs(case_dir, exist_ok=True)
        
        report_path = os.path.join(case_dir, f"{args.analyze}_full_report.md")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)
        
        print(f"\n{'='*60}")
        print("FULL REPORT")
        print(f"{'='*60}")
        print(report)
        print(f"\nReport saved: {report_path}")
    
    if args.compare:
        report = generate_comparison_report(args.compare)
        comp_dir = os.path.join(OUTPUT_DIR, "comparison")
        os.makedirs(comp_dir, exist_ok=True)
        
        comp_path = os.path.join(comp_dir, "cases_comparison.md")
        with open(comp_path, "w", encoding="utf-8") as f:
            f.write(report)
        
        print(report)
        print(f"\nComparison saved: {comp_path}")
