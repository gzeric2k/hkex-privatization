#!/usr/bin/env python3
"""
Agent Activity & Results Log

Records every sub-agent run with:
- Timestamp, stock code, agent name
- Input summary, output summary
- Status (success/warning/error)
- Duration
- QA validation status

Logs are stored as JSONL (one JSON object per line) for easy querying.
"""
import sys
import json
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "output", "logs")
os.makedirs(LOG_DIR, exist_ok=True)

# Daily log file
today = datetime.now().strftime("%Y-%m-%d")
LOG_FILE = os.path.join(LOG_DIR, f"activities_{today}.jsonl")
SUMMARY_FILE = os.path.join(LOG_DIR, "run_summary.json")


def log_activity(entry):
    """
    Log a single agent activity.
    
    Entry format:
    {
        "timestamp": "2026-05-29 18:30:00",
        "stock_code": "01880",
        "company": "Belle International",
        "agent": "timeline_analyzer | case_hunter | conditions_analyzer | pricing_analyzer | price_performance | qa_checker | coordinator",
        "action": "analyze | validate | download | report",
        "input_summary": "Stock 01880 timeline analysis",
        "output_summary": "Found 5 key dates, duration 88 days",
        "status": "success | warning | error",
        "error_details": null,
        "duration_seconds": 2.3,
        "qa_passed": true,
        "artifacts": ["output/reports/01880/01880_full_report.md"]
    }
    """
    # Set defaults
    if "timestamp" not in entry:
        entry["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if "status" not in entry:
        entry["status"] = "success"
    
    # Append to daily log
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    
    # Update summary
    _update_summary(entry)
    
    return entry


def _update_summary(entry):
    """Update the session summary."""
    summary = {}
    if os.path.exists(SUMMARY_FILE):
        with open(SUMMARY_FILE, "r", encoding="utf-8") as f:
            try:
                summary = json.load(f)
            except:
                summary = {}
    
    # Initialize counts
    if "total_runs" not in summary:
        summary = {
            "total_runs": 0,
            "by_agent": {},
            "by_status": {"success": 0, "warning": 0, "error": 0},
            "by_stock": {},
            "start_time": entry["timestamp"],
            "last_run": entry["timestamp"],
        }
    
    summary["total_runs"] += 1
    summary["last_run"] = entry["timestamp"]
    
    agent = entry.get("agent", "unknown")
    if agent not in summary["by_agent"]:
        summary["by_agent"][agent] = 0
    summary["by_agent"][agent] += 1
    
    status = entry.get("status", "success")
    if status in summary["by_status"]:
        summary["by_status"][status] += 1
    
    stock = entry.get("stock_code", "unknown")
    if stock not in summary["by_stock"]:
        summary["by_stock"][stock] = {"runs": 0, "errors": 0}
    summary["by_stock"][stock]["runs"] += 1
    if status == "error":
        summary["by_stock"][stock]["errors"] += 1
    
    with open(SUMMARY_FILE, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)


def get_session_summary():
    """Get the current session run summary."""
    if os.path.exists(SUMMARY_FILE):
        with open(SUMMARY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"total_runs": 0, "by_agent": {}, "by_status": {}, "by_stock": {}}


def get_recent_activities(agent=None, stock=None, limit=20):
    """Get recent activities, optionally filtered by agent or stock."""
    if not os.path.exists(LOG_FILE):
        return []
    
    activities = []
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    entry = json.loads(line)
                    if agent and entry.get("agent") != agent:
                        continue
                    if stock and entry.get("stock_code") != stock:
                        continue
                    activities.append(entry)
                except:
                    pass
    
    # Return most recent first
    return activities[-limit:]


def print_session_summary():
    """Print a formatted session summary."""
    summary = get_session_summary()
    
    print(f"\n{'='*60}")
    print("AGENT ACTIVITIES SUMMARY")
    print(f"{'='*60}")
    print(f"Total Runs: {summary.get('total_runs', 0)}")
    print(f"Start Time: {summary.get('start_time', 'N/A')}")
    print(f"Last Run:   {summary.get('last_run', 'N/A')}")
    print()
    
    print("By Status:")
    for status, count in summary.get("by_status", {}).items():
        icon = {"success": "✅", "warning": "⚠️", "error": "❌"}.get(status, "•")
        print(f"  {icon} {status.capitalize()}: {count}")
    print()
    
    print("By Agent:")
    for agent, count in sorted(summary.get("by_agent", {}).items()):
        print(f"  • {agent}: {count}")
    print()
    
    print("By Stock:")
    for stock, info in sorted(summary.get("by_stock", {}).items()):
        err_icon = " ❌" if info.get("errors", 0) > 0 else ""
        print(f"  • {stock}: {info.get('runs', 0)} runs{err_icon}")


def print_recent_activities(limit=10):
    """Print recent activity entries."""
    activities = get_recent_activities(limit=limit)
    
    if not activities:
        print("No activities logged yet.")
        return
    
    print(f"\nRecent Activities (last {len(activities)}):")
    print("-" * 80)
    for a in reversed(activities):
        ts = a.get("timestamp", "")[11:19]
        agent = a.get("agent", "").ljust(20)
        stock = a.get("stock_code", "").ljust(8)
        action = a.get("action", "").ljust(12)
        status = a.get("status", "")
        icon = {"success": "OK", "warning": "!!", "error": "ERR"}.get(status, "?")
        output_text = a.get("output_summary", "")[:40]
        print(f"  {ts} [{icon}] {stock} {agent} {action} {output_text}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Agent Activity Log")
    parser.add_argument("--summary", action="store_true", help="Show session summary")
    parser.add_argument("--recent", type=int, nargs="?", const=10, help="Show recent N activities")
    parser.add_argument("--log-stock", help="Stock code for --log")
    parser.add_argument("--log-agent", help="Agent name for --log")
    parser.add_argument("--log-action", help="Action for --log")
    parser.add_argument("--log-status", choices=["success", "warning", "error"], help="Status for --log")
    parser.add_argument("--message", help="Output summary message")
    args = parser.parse_args()
    
    if args.log_stock:
        entry = log_activity({
            "stock_code": args.log_stock,
            "agent": args.log_agent or "unknown",
            "action": args.log_action or "run",
            "status": args.log_status or "success",
            "output_summary": args.message or "No details",
        })
        print(f"Logged: {entry['timestamp']} | {entry['stock_code']} | {entry['agent']} | {entry['status']}")
    
    if args.summary:
        print_session_summary()
    
    if args.recent is not None:
        print_recent_activities(args.recent)
