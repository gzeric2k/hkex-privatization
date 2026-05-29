#!/usr/bin/env python3
"""
Sub-agent 3: Conditions Analyzer
- Analyzes the prerequisites and conditions for HK privatization
- Covers regulatory requirements, shareholder voting thresholds, and court approvals
"""
import sys

import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Standard HK privatization conditions framework
STANDARD_CONDITIONS = {
    "scheme_of_arrangement": {
        "common_law_basis": [
            "Section 86 of the Companies Act (Cayman Islands) — for Cayman-incorporated companies",
            "Section 99 of the Companies Act (Bermuda) — for Bermuda-incorporated companies",
            "Section 674 of the Companies Ordinance (Hong Kong) — for HK-incorporated companies",
        ],
        "shareholder_voting": [
            "At least 75% of votes cast by independent shareholders at the Court Meeting must approve",
            "No more than 10% of votes cast by independent shareholders may oppose",
            "Passing both thresholds is required for the scheme to proceed",
            "The offeror and its concert parties are excluded from voting",
        ],
        "regulatory": [
            "Sanction of the court (Grand Court, Supreme Court, etc.)",
            "HKEX approval for delisting of shares",
            "Securities and Futures Commission (SFC) compliance with Takeovers Code",
            "The Takeovers Executive/Ruling Panel may be involved if contested",
        ],
        "general": [
            "All applicable conditions precedent must be satisfied or waived",
            "Material adverse change (MAC) clauses may allow withdrawal",
            "Financing conditions must be confirmed as fulfilled",
        ],
    },
    "voluntary_offer": {
        "shareholder_voting": [
            "Acceptance by at least 90% of the shares not already held by the offeror",
            "Compulsory acquisition rights if 90% threshold crossed",
        ],
        "regulatory": [
            "Compliance with HK Takeovers Code",
            "HKEX delisting approval",
        ],
    },
}


def analyze_conditions(case):
    """Analyze conditions for a privatization case."""
    if not case:
        return {"error": "Case not found"}
    
    method = case.get("method", "Scheme of Arrangement")
    
    # Determine the legal framework
    is_scheme = "Scheme" in method or "scheme" in method
    
    conditions = []
    conditions_passed = []
    
    # 1. Shareholder voting conditions
    method_key = "scheme_of_arrangement" if is_scheme else "voluntary_offer"
    framework = STANDARD_CONDITIONS.get(method_key, STANDARD_CONDITIONS["scheme_of_arrangement"])
    
    # Voting conditions
    voting_pct = case.get("voting_approval_pct")
    if voting_pct:
        if voting_pct >= 75:
            conditions_passed.append({
                "condition": "75% independent shareholder approval",
                "threshold": "≥75%",
                "actual": f"{voting_pct}%",
                "passed": True,
            })
        else:
            conditions.append({
                "condition": "75% independent shareholder approval",
                "threshold": "≥75%",
                "actual": f"{voting_pct}%",
                "passed": False,
            })
    
    # 2. Regulatory conditions
    status = case.get("status")
    passed_overall = status == "Completed"
    
    result = {
        "stock_code": case.get("stock_code"),
        "company_name": case.get("company_name_cn") or case.get("company_name"),
        "method": method,
        "legal_framework": framework.get("common_law_basis", []),
        "shareholder_voting_requirements": framework.get("shareholder_voting", []),
        "regulatory_requirements": framework.get("regulatory", []),
        "general_conditions": framework.get("general", []),
        "case_specific_conditions": conditions,
        "case_specific_passed": conditions_passed,
        "overall_status": "All conditions satisfied" if passed_overall else "Conditions not fully met",
        "voting_result": f"{voting_pct}% approval from independent shareholders" if voting_pct else "Voting data not available",
        "notes": case.get("notes", ""),
    }
    
    return result


def format_conditions_report(result):
    """Format conditions analysis as a readable report."""
    lines = []
    lines.append("=" * 60)
    lines.append(f"CONDITIONS ANALYSIS: {result.get('company_name', 'Unknown')} ({result.get('stock_code', '')})")
    lines.append("=" * 60)
    lines.append(f"Method: {result.get('method', 'N/A')}")
    lines.append(f"Overall Status: {result['overall_status']}")
    lines.append(f"Voting Result: {result['voting_result']}")
    lines.append("")
    
    lines.append("1. Legal Framework")
    lines.append("-" * 40)
    for item in result.get("legal_framework", []):
        lines.append(f"   • {item}")
    lines.append("")
    
    lines.append("2. Shareholder Voting Requirements")
    lines.append("-" * 40)
    for item in result.get("shareholder_voting_requirements", []):
        lines.append(f"   • {item}")
    lines.append("")
    
    lines.append("3. Regulatory Requirements")
    lines.append("-" * 40)
    for item in result.get("regulatory_requirements", []):
        lines.append(f"   • {item}")
    lines.append("")
    
    if result.get("case_specific_passed"):
        lines.append("4. Case-Specific Results (Passed)")
        lines.append("-" * 40)
        for item in result["case_specific_passed"]:
            lines.append(f"   ✅ {item['condition']}: {item['actual']} (threshold: {item['threshold']})")
    
    if result.get("case_specific_conditions"):
        lines.append("5. Case-Specific Conditions")
        lines.append("-" * 40)
        for item in result["case_specific_conditions"]:
            status = "✅" if item.get("passed") else "❌"
            lines.append(f"   {status} {item['condition']}: {item.get('actual', 'N/A')} (threshold: {item.get('threshold', 'N/A')})")
    lines.append("")
    
    if result.get("notes"):
        lines.append("Notes:")
        lines.append(f"  {result['notes']}")
    
    return "\n".join(lines)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Conditions Analyzer")
    parser.add_argument("--stock", required=True, help="Stock code")
    parser.add_argument("--output", help="Output directory")
    args = parser.parse_args()
    
    # Load case
    index_path = os.path.join(BASE_DIR, "data", "case_index.json")
    with open(index_path, "r", encoding="utf-8") as f:
        index = json.load(f)
    case = index.get(args.stock)
    
    if not case:
        print(f"Error: Case not found for {args.stock}")
        sys.exit(1)
    
    result = analyze_conditions(case)
    report = format_conditions_report(result)
    print(report)
    
    if args.output:
        os.makedirs(args.output, exist_ok=True)
        with open(os.path.join(args.output, f"{args.stock}_conditions.md"), "w", encoding="utf-8") as f:
            f.write(report)
        print(f"\nSaved: {args.output}/{args.stock}_conditions.md")
