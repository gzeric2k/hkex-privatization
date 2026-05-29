#!/usr/bin/env python3
"""
Sub-agent 4: Pricing Analyzer
- Extracts privatization price and premium from announcement data
- Calculates premium percentages and implied valuation multiples
- Compares pricing across cases
"""
import sys

import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def analyze_pricing(case):
    """Analyze pricing details for a privatization case."""
    if not case:
        return {"error": "Case not found"}
    
    offer_price = case.get("offer_price_hkd")
    last_close = case.get("last_close_price_hkd")
    premium_pct = case.get("premium_pct")
    total_value = case.get("total_value_hkd_billion")
    
    # Calculate premiums at different reference points
    analysis = {
        "stock_code": case.get("stock_code"),
        "company_name": case.get("company_name_cn") or case.get("company_name"),
        "offer_price_hkd": offer_price,
        "last_close_price_hkd": last_close,
        "premium_vs_last_close_pct": premium_pct,
    }
    
    # Premium vs. 1-month VWAP (estimated)
    # In practice, this would be calculated from actual trading data
    if premium_pct:
        # Typical HK privatization premium analysis
        analysis["premium_assessment"] = (
            "Low (<10%)" if premium_pct < 10 else
            "Moderate (10-25%)" if premium_pct < 25 else
            "High (25-50%)" if premium_pct < 50 else
            "Very High (>50%)"
        )
    
    if offer_price and last_close:
        analysis["offer_premium_abs_hkd"] = round(offer_price - last_close, 2)
    
    if total_value:
        analysis["total_transaction_value_hkd_billion"] = total_value
    
    # Consideration type
    offer_detail = case.get("offer_detail_cn")
    if offer_detail:
        analysis["consideration_detail"] = offer_detail
    elif offer_price:
        analysis["consideration_type"] = "All cash"
    else:
        analysis["consideration_type"] = "Share swap / Mixed consideration"
    
    analysis["notes"] = case.get("notes", "")
    
    return analysis


def compare_pricing(case_codes):
    """Compare pricing across multiple cases."""
    index_path = os.path.join(BASE_DIR, "data", "case_index.json")
    with open(index_path, "r", encoding="utf-8") as f:
        index = json.load(f)
    
    comparisons = []
    for code in case_codes:
        case = index.get(code)
        if case:
            comparisons.append({
                "stock_code": code,
                "company": case.get("company_name_cn") or case.get("company_name"),
                "offer_price": case.get("offer_price_hkd", "N/A"),
                "last_close": case.get("last_close_price_hkd", "N/A"),
                "premium_pct": case.get("premium_pct", "N/A"),
                "total_value_bn": case.get("total_value_hkd_billion", "N/A"),
            })
    
    return comparisons


def format_pricing_report(result):
    """Format pricing analysis as a readable report."""
    lines = []
    lines.append("=" * 60)
    lines.append(f"PRICING ANALYSIS: {result.get('company_name', 'Unknown')} ({result.get('stock_code', '')})")
    lines.append("=" * 60)
    
    lines.append(f"Offer Price: HK${result.get('offer_price_hkd', 'N/A (Share swap)')} per share")
    
    if result.get("last_close_price_hkd"):
        lines.append(f"Last Close Before Announcement: HK${result['last_close_price_hkd']}")
    
    if result.get("premium_vs_last_close_pct"):
        lines.append(f"Premium vs. Last Close: {result['premium_vs_last_close_pct']}%")
        lines.append(f"Assessment: {result.get('premium_assessment', '')}")
    
    if result.get("offer_premium_abs_hkd"):
        lines.append(f"Absolute Premium: HK${result['offer_premium_abs_hkd']} per share")
    
    if result.get("total_transaction_value_hkd_billion"):
        lines.append(f"Total Transaction Value: HK${result['total_transaction_value_hkd_billion']} billion")
    
    lines.append("")
    lines.append(f"Consideration: {result.get('consideration_detail') or result.get('consideration_type', 'Cash')}")
    lines.append("")
    
    # Historical context
    lines.append("HK Privatization Premium Context:")
    lines.append("-" * 40)
    lines.append("  • Typical range: 15-35% premium to last close")
    lines.append("  • Low premium (<10%): Often indicates weak negotiation or pre-agreed")
    lines.append("  • High premium (>40%): Usually contested or strategic value")
    lines.append("  • Premium also benchmarked to 30-day/60-day VWAP")
    lines.append("")
    
    if result.get("notes"):
        lines.append("Notes:")
        lines.append(f"  {result['notes']}")
    
    return "\n".join(lines)


def format_comparison_report(comparisons):
    """Format comparison table across multiple cases."""
    lines = []
    lines.append("=" * 80)
    lines.append("PRICING COMPARISON ACROSS CASES")
    lines.append("=" * 80)
    lines.append("")
    lines.append(f"{'Code':<8} {'Company':<25} {'Offer Price':<12} {'Last Close':<12} {'Premium':<10} {'Value (HK$B)':<12}")
    lines.append("-" * 80)
    for c in comparisons:
        op = f"HK${c['offer_price']}" if c['offer_price'] != "N/A" else "Share swap"
        lc = f"HK${c['last_close']}" if c['last_close'] != "N/A" else "N/A"
        prem = f"{c['premium_pct']}%" if c['premium_pct'] != "N/A" else "N/A"
        val = f"HK${c['total_value_bn']}B" if c['total_value_bn'] != "N/A" else "N/A"
        lines.append(f"{c['stock_code']:<8} {c['company']:<25} {op:<12} {lc:<12} {prem:<10} {val:<12}")
    
    return "\n".join(lines)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Pricing Analyzer")
    parser.add_argument("--stock", help="Stock code")
    parser.add_argument("--compare", nargs="+", help="Compare multiple stock codes")
    parser.add_argument("--output", help="Output directory")
    args = parser.parse_args()
    
    if args.compare:
        comparisons = compare_pricing(args.compare)
        report = format_comparison_report(comparisons)
        print(report)
        if args.output:
            os.makedirs(args.output, exist_ok=True)
            p = os.path.join(args.output, "pricing_comparison.md")
            with open(p, "w", encoding="utf-8") as f:
                f.write(report)
            print(f"\nSaved: {p}")
    
    if args.stock:
        index_path = os.path.join(BASE_DIR, "data", "case_index.json")
        with open(index_path, "r", encoding="utf-8") as f:
            index = json.load(f)
        case = index.get(args.stock)
        if not case:
            print(f"Error: Case not found for {args.stock}")
            sys.exit(1)
        result = analyze_pricing(case)
        report = format_pricing_report(result)
        print(report)
        
        if args.output:
            os.makedirs(args.output, exist_ok=True)
            p = os.path.join(args.output, f"{args.stock}_pricing.md")
            with open(p, "w", encoding="utf-8") as f:
                f.write(report)
            print(f"\nSaved: {p}")
