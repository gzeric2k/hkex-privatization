#!/usr/bin/env python3
"""
Report Generator Sub-agent — 从数据库读取数据，生成结构化报告

支持：
- 单案例完整分析报告 (Markdown)
- 多案例对比报告 (Markdown/表格)
- JSON 结构化导出
"""
import json
import os
import sys
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
OUTPUT_DIR = os.path.join(BASE_DIR, "output", "reports")
COMPARISON_DIR = os.path.join(BASE_DIR, "output", "comparison")
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(COMPARISON_DIR, exist_ok=True)


def _case_from_db(stock_code):
    """Load case from database."""
    from db_manager import get_case
    case = get_case(stock_code)
    if not case:
        # Fallback to JSON index
        idx_path = os.path.join(BASE_DIR, "data", "case_index.json")
        if os.path.exists(idx_path):
            with open(idx_path, "r", encoding="utf-8") as f:
                index = json.load(f)
            case = index.get(stock_code)
    return case


# ── Section Builders ────────────────────────────────────────────

def build_header(case):
    """Report header with case identity."""
    name = case.get("company_name_cn") or case.get("company_name", "Unknown")
    code = case.get("stock_code", "")
    return [
        f"# 港股私有化案例深度分析报告",
        f"## {name} ({code})",
        f"",
        f"**生成时间:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**数据来源:** Privatization Analysis Database",
        f"",
    ]


def build_overview(case):
    """Case overview table."""
    lines = [
        "---",
        "## 案例概览",
        "",
        "| 项目 | 内容 |",
        "|------|------|",
        f"| 公司名称 | {case.get('company_name_cn','') or case.get('company_name','')} |",
        f"| 股票代码 | {case.get('stock_code','')} |",
        f"| 行业 | {case.get('industry','N/A')} |",
        f"| 要约人 | {case.get('offeror','N/A')} |",
        f"| 私有化方式 | {case.get('method','N/A')} |",
        f"| 状态 | {case.get('status','N/A')} |",
        f"| 投票赞成率 | {case.get('voting_approval_pct','N/A')}% |" if case.get("voting_approval_pct") else "",
        "",
    ]
    return [l for l in lines if l]  # remove empty strings


def build_timeline(case):
    """Timeline table."""
    events = [
        ("停牌", case.get("suspension_date"), "公告前停牌"),
        ("公告日", case.get("announcement_date"), "私有化方案公布"),
        ("股东大会", case.get("court_meeting_date"), "法院会议及股东特别大会"),
        ("生效日", case.get("effective_date"), "私有化方案生效"),
        ("退市日", case.get("delisting_date"), "撤销上市地位"),
    ]

    # Calculate duration
    dur = ""
    ad, ed = case.get("announcement_date"), case.get("effective_date")
    if ad and ed:
        try:
            d1 = datetime.strptime(ad, "%Y-%m-%d")
            d2 = datetime.strptime(ed, "%Y-%m-%d")
            dur = f"{ (d2 - d1).days } 天"
        except:
            pass

    lines = [
        "---",
        "## 关键时间线",
        "",
        "| 事件 | 日期 | 说明 |",
        "|------|------|------|",
    ]
    for name, date, desc in events:
        lines.append(f"| {name} | {date or 'N/A'} | {desc} |")
    lines.append(f"| **公告至生效历时** | | **{dur}** |" if dur else "")
    lines.append("")
    return lines


def build_pricing(case):
    """Pricing detail table."""
    op = case.get("offer_price_hkd")
    lc = case.get("last_close_price_hkd")
    prem = case.get("premium_pct")
    tv = case.get("total_value_hkd_billion")

    # Premium assessment
    if prem:
        if prem < 10:
            assessment = "低溢价 — 通常谈判能力弱或预先约定"
        elif prem < 25:
            assessment = "中等溢价 — 典型友好交易范围"
        elif prem < 50:
            assessment = "高溢价 — 通常涉及竞争或战略价值"
        else:
            assessment = "极高溢价 — 通常为敌意收购或竞价场景"
    else:
        assessment = "N/A"

    detail = case.get("offer_detail_cn")
    if not detail and op:
        detail = f"全部现金 HK${op}/股"

    lines = [
        "---",
        "## 定价分析",
        "",
        "| 指标 | 数值 |",
        "|------|------|",
        f"| 要约价 | { 'HK$' + str(op) + '/股' if op else detail or 'N/A' } |",
        f"| 公告前收盘价 | { 'HK$' + str(lc) if lc else 'N/A' } |",
        f"| 溢价率 | { str(prem) + '%' if prem else 'N/A' } |",
        f"| 溢价评估 | {assessment} |",
        f"| 交易总额 | { 'HK$' + str(tv) + 'B' if tv else 'N/A' } |",
        f"| 对价方式 | {detail or '全部现金'} |",
        "",
    ]
    return lines


def build_conditions(case):
    """Voting and conditions summary."""
    voting = case.get("voting_approval_pct")
    status = case.get("status", "Unknown")

    passed = voting and voting >= 75 if voting else None

    lines = [
        "---",
        "## 前提条件与投票",
        "",
        "### 投票门槛 (HK Takeovers Code — Scheme of Arrangement)",
        "",
        "| 条件 | 要求 | 实际 | 结果 |",
        "|------|------|------|------|",
    ]

    if voting:
        lines.append(
            f"| 独立股东赞成率 ≥75% | ≥75% | {voting}% | "
            f"{'✅ 通过' if passed else '❌ 未通过'} |"
        )
        opp = 100 - voting
        lines.append(
            f"| 反对票 ≤10% | ≤10% | {opp:.1f}% | "
            f"{'✅ 通过' if opp <= 10 else '❌ 未通过'} |"
        )
    else:
        lines.append("| 独立股东赞成率 ≥75% | ≥75% | N/A | N/A |")
        lines.append("| 反对票 ≤10% | ≤10% | N/A | N/A |")

    lines.append(f"| **整体状态** | | | **{status}** |")
    lines.append("")
    return lines


def build_price_performance(case):
    """Price summary from database or reference data."""
    lines = [
        "---",
        "## 股价表现",
        "",
    ]

    # Try loading price history from DB
    try:
        from db_manager import get_price_history
        prices = get_price_history(case.get("stock_code"))
    except:
        prices = []

    if not prices:
        # Reference from case data
        lc = case.get("last_close_price_hkd")
        op = case.get("offer_price_hkd")
        if lc and op:
            ret = round((op - lc) / lc * 100, 2)
            lines.append(f"**公告前收盘:** HK${lc}")
            lines.append(f"**要约价/退市价:** HK${op}")
            lines.append(f"**期间回报:** {ret}%")
        else:
            lines.append("股价数据待补充。")
        lines.append("")
    else:
        lines.append(f"| 日期 | 价格 (HKD) |")
        lines.append(f"|------|-----------|")
        for p in prices:
            lines.append(f"| {p['date']} | {p['price_hkd']} |")
        lines.append("")

    # Arbitrage note
    notes = case.get("notes", "")
    if notes:
        lines.append("### 备注")
        lines.append(f"{notes}")
        lines.append("")

    return lines


def build_qa_section(qa_passed, qa_errors):
    """QA validation results."""
    lines = [
        "---",
        "## QA 验证结果",
        f"**状态:** {'✅ 全部通过' if qa_passed else '❌ 未通过'}",
        "",
    ]
    if qa_errors:
        for e in qa_errors:
            lines.append(f"- ❌ {e}")
        lines.append("")
    return lines


# ── Report Generation ───────────────────────────────────────────

def generate_single_report(stock_code, qa_result=None):
    """Generate a complete report for a single case."""
    case = _case_from_db(stock_code)
    if not case:
        return None, f"Error: Case {stock_code} not found"

    lines = []
    lines.extend(build_header(case))
    lines.extend(build_overview(case))
    lines.extend(build_timeline(case))
    lines.extend(build_pricing(case))
    lines.extend(build_conditions(case))
    lines.extend(build_price_performance(case))

    if qa_result:
        qa_passed = qa_result.get("passed", True)
        qa_errors = []
        for check_name, check in qa_result.get("checks", {}).items():
            for e in check.get("errors", []):
                qa_errors.append(f"[{check_name}] {e}")
        lines.extend(build_qa_section(qa_passed, qa_errors))

    report = "\n".join(lines)

    # Save
    case_dir = os.path.join(OUTPUT_DIR, stock_code)
    os.makedirs(case_dir, exist_ok=True)
    report_path = os.path.join(case_dir, f"{stock_code}_full_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)

    return report, report_path


def generate_comparison_report(stock_codes):
    """Generate a comparison report across multiple cases."""
    cases = []
    for code in stock_codes:
        case = _case_from_db(code)
        if case:
            cases.append(case)

    if not cases:
        return None, "No cases found"

    lines = [
        "# 港股私有化案例对比分析报告",
        f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## 案例概览",
        "",
        "| 代码 | 公司 | 要约人 | 行业 | 公告日 | 完成日 | 溢价 | 状态 |",
        "|------|------|--------|------|--------|--------|------|------|",
    ]
    for c in cases:
        code = c.get("stock_code", "")
        name = c.get("company_name_cn", "") or c.get("company_name", "")
        offeror = (c.get("offeror", "") or "")[:30]
        ind = (c.get("industry", "") or "")[:15]
        ad = c.get("announcement_date", "")
        ed = c.get("effective_date", "")
        prem = f"{c.get('premium_pct','')}%" if c.get("premium_pct") else "N/A"
        st = c.get("status", "")
        lines.append(f"| {code} | {name} | {offeror} | {ind} | {ad} | {ed} | {prem} | {st} |")

    lines.extend([
        "",
        "## 定价对比",
        "",
        "| 代码 | 公司 | 要约价 | 停牌前收盘 | 溢价率 | 交易总额 | 对价方式 |",
        "|------|------|--------|-----------|--------|---------|---------|",
    ])
    for c in cases:
        code = c.get("stock_code", "")
        name = (c.get("company_name_cn", "") or c.get("company_name", ""))[:15]
        op = f"HK${c['offer_price_hkd']}" if c.get("offer_price_hkd") else "换股+现金"
        lc = f"HK${c['last_close_price_hkd']}" if c.get("last_close_price_hkd") else "N/A"
        prem = f"{c['premium_pct']}%" if c.get("premium_pct") else "N/A"
        tv = f"HK${c['total_value_hkd_billion']}B" if c.get("total_value_hkd_billion") else "N/A"
        detail = c.get("offer_detail_cn", "全部现金")[:15]
        lines.append(f"| {code} | {name} | {op} | {lc} | {prem} | {tv} | {detail} |")

    lines.extend([
        "",
        "## 时间线对比",
        "",
        "| 代码 | 公司 | 停牌日 | 公告日 | 股东大会 | 生效日 | 退市日 | 历时(天) |",
        "|------|------|--------|--------|----------|--------|--------|---------|",
    ])
    for c in cases:
        code = c.get("stock_code", "")
        name = (c.get("company_name_cn", "") or c.get("company_name", ""))[:15]
        susp = c.get("suspension_date", "")
        ad = c.get("announcement_date", "")
        cmd = c.get("court_meeting_date", "")
        ed = c.get("effective_date", "")
        dd = c.get("delisting_date", "")
        dur = ""
        if ad and ed:
            try:
                d1 = datetime.strptime(ad, "%Y-%m-%d")
                d2 = datetime.strptime(ed, "%Y-%m-%d")
                dur = str((d2 - d1).days)
            except:
                pass
        lines.append(f"| {code} | {name} | {susp} | {ad} | {cmd} | {ed} | {dd} | {dur} |")

    lines.append("")
    report = "\n".join(lines)

    comp_path = os.path.join(COMPARISON_DIR, "cases_comparison.md")
    with open(comp_path, "w", encoding="utf-8") as f:
        f.write(report)

    return report, comp_path


def export_json(stock_code):
    """Export a case as structured JSON."""
    case = _case_from_db(stock_code)
    if not case:
        return None, f"Case {stock_code} not found"

    # Try to load sub-agent results
    try:
        from db_manager import get_analysis_runs
        runs = get_analysis_runs(stock_code)
        case["analysis_runs"] = runs
    except:
        case["analysis_runs"] = []

    try:
        from db_manager import get_price_history
        prices = get_price_history(stock_code)
        case["price_history"] = prices
    except:
        case["price_history"] = []

    case_dir = os.path.join(OUTPUT_DIR, stock_code)
    os.makedirs(case_dir, exist_ok=True)
    json_path = os.path.join(case_dir, f"{stock_code}_export.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(case, f, ensure_ascii=False, indent=2)

    return case, json_path


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Report Generator")
    parser.add_argument("--report", help="Generate report for a stock code")
    parser.add_argument("--compare", nargs="+", help="Comparison report")
    parser.add_argument("--export", help="Export case as JSON")
    args = parser.parse_args()

    if args.report:
        report, path = generate_single_report(args.report)
        if report:
            print(f"Report saved: {path}")
            print(report[:500])
            print("...")
        else:
            print(f"Error: {path}")

    if args.compare:
        report, path = generate_comparison_report(args.compare)
        if report:
            print(f"Comparison saved: {path}")
            print(report[:800])
        else:
            print(f"Error: {path}")

    if args.export:
        data, path = export_json(args.export)
        if data:
            print(f"JSON exported: {path}")
        else:
            print(f"Error: {path}")
