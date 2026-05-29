#!/usr/bin/env python3
"""
Sub-agent 2: Timeline Analyzer
- Analyzes privatization announcements to extract key timeline events
- Determines if the privatization passed or failed
- Identifies reasons for failure if applicable
"""
import sys

import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_case(stock_code):
    """Load case data from case index."""
    index_path = os.path.join(BASE_DIR, "data", "case_index.json")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            index = json.load(f)
        return index.get(stock_code)
    return None


def analyze_timeline(case):
    """
    Analyze the privatization timeline from case data.
    
    Returns dict with:
    - key_dates: list of {event, date, description}
    - phases: list of phase analysis
    - passed: bool
    - failure_reason: str if not passed
    """
    if not case:
        return {"error": "Case not found"}
    
    timeline = []
    
    # Phase 1: Pre-announcement
    susp_date = case.get("suspension_date")
    if susp_date:
        timeline.append({
            "phase": "Pre-announcement",
            "event": "Trading Suspension",
            "date": susp_date,
            "description": f"Stock suspended pending privatization announcement"
        })
    
    # Phase 2: Announcement
    ann_date = case.get("announcement_date")
    if ann_date:
        timeline.append({
            "phase": "Announcement",
            "event": "Privatization Proposal Announced",
            "date": ann_date,
            "description": f"Offeror ({case.get('offeror', 'N/A')}) proposed to privatize via {case.get('method', 'Scheme of Arrangement')}"
        })
    
    # Phase 3: Court Meeting / EGM
    cm_date = case.get("court_meeting_date")
    if cm_date:
        timeline.append({
            "phase": "Shareholder Vote",
            "event": "Court Meeting & EGM",
            "date": cm_date,
            "description": f"Shareholders voted on privatization scheme"
        })
    
    # Phase 4: Effective
    eff_date = case.get("effective_date")
    if eff_date:
        timeline.append({
            "phase": "Completion",
            "event": "Scheme Effective",
            "date": eff_date,
            "description": f"Scheme became effective; court approval obtained"
        })
    
    # Phase 5: Delisting
    delist_date = case.get("delisting_date")
    if delist_date:
        timeline.append({
            "phase": "Delisting",
            "event": "Delisted from HKEX",
            "date": delist_date,
            "description": f"Stock ceased trading on Hong Kong Stock Exchange"
        })
    
    # Determine status
    status = case.get("status", "Unknown")
    passed = status == "Completed"
    
    failure_reason = None
    if status == "Failed":
        failure_reason = case.get("failure_reason", "Unknown")
    
    # Calculate duration
    duration_days = None
    if ann_date and (eff_date or delist_date):
        from datetime import datetime
        try:
            d1 = datetime.strptime(ann_date, "%Y-%m-%d")
            end = eff_date or delist_date
            d2 = datetime.strptime(end, "%Y-%m-%d")
            duration_days = (d2 - d1).days
        except:
            pass
    
    # Voting analysis
    voting_approval = case.get("voting_approval_pct")
    voting_note = None
    if voting_approval:
        if voting_approval >= 75:
            voting_note = f"Passed with {voting_approval}% approval (threshold: 75%)"
        else:
            voting_note = f"Failed with {voting_approval}% approval (threshold: 75%)"
    
    # Voting conditions for HK privatizations
    standard_conditions = """
    HKEX Listing Rules / Takeovers Code requirements for Scheme of Arrangement:
    1. At least 75% of votes cast by independent shareholders must approve
    2. No more than 10% of votes cast by independent shareholders may oppose
    3. Court sanction (Grand Court of Cayman Islands / Supreme Court of Bermuda, etc.)
    4. All applicable regulatory approvals
    """
    
    result = {
        "stock_code": case.get("stock_code"),
        "company_name": case.get("company_name_cn") or case.get("company_name"),
        "method": case.get("method"),
        "status": status,
        "passed": passed,
        "failure_reason": failure_reason,
        "duration_days": duration_days,
        "voting_approval_pct": voting_approval,
        "voting_note": voting_note,
        "key_dates": timeline,
        "standard_conditions": standard_conditions.strip(),
        "notes": case.get("notes", ""),
    }
    
    return result


def format_timeline_report(result):
    """Format timeline analysis as a readable report."""
    lines = []
    lines.append("=" * 60)
    lines.append(f"TIMELINE ANALYSIS: {result.get('company_name', 'Unknown')} ({result.get('stock_code', '')})")
    lines.append("=" * 60)
    lines.append(f"Method: {result.get('method', 'N/A')}")
    lines.append(f"Status: {'✅ PASSED' if result.get('passed') else '❌ FAILED'}")
    if result.get("failure_reason"):
        lines.append(f"Failure Reason: {result['failure_reason']}")
    if result.get("duration_days"):
        lines.append(f"Duration: {result['duration_days']} days (announcement to effective/completion)")
    if result.get("voting_note"):
        lines.append(f"Voting: {result['voting_note']}")
    lines.append("")
    
    lines.append("Key Dates:")
    lines.append("-" * 60)
    for event in result.get("key_dates", []):
        lines.append(f"  [{event['phase']}] {event['date']}: {event['event']}")
        lines.append(f"           {event['description']}")
    lines.append("")
    
    lines.append("Standard Conditions:")
    lines.append("-" * 60)
    lines.append(result.get("standard_conditions", ""))
    lines.append("")
    
    if result.get("notes"):
        lines.append("Notes:")
        lines.append(f"  {result['notes']}")
    
    return "\n".join(lines)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Timeline Analyzer")
    parser.add_argument("--stock", required=True, help="Stock code to analyze")
    parser.add_argument("--output", help="Output directory for report")
    args = parser.parse_args()
    
    case = load_case(args.stock)
    if not case:
        print(f"Error: Case not found for stock code {args.stock}")
        sys.exit(1)
    
    result = analyze_timeline(case)
    report = format_timeline_report(result)
    print(report)
    
    # Save if output dir provided
    if args.output:
        # Save JSON
        json_path = os.path.join(args.output, f"{args.stock}_timeline.json")
        os.makedirs(os.path.dirname(json_path), exist_ok=True)
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        # Save report
        report_path = os.path.join(args.output, f"{args.stock}_timeline.md")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"\nReport saved: {report_path}")
