#!/usr/bin/env python3
"""
Database Manager Sub-agent — 本地持久化层

SQLite 数据库，管理所有案例、公告、分析结果的结构化存储。
"""
import sqlite3
import json
import os
import sys
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "privatization.db")

# ── Schema ──────────────────────────────────────────────────────
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS cases (
    stock_code      TEXT PRIMARY KEY,
    company_name    TEXT NOT NULL,
    company_name_cn TEXT,
    industry        TEXT,
    offeror         TEXT,
    announcement_date TEXT,
    suspension_date   TEXT,
    court_meeting_date TEXT,
    effective_date    TEXT,
    delisting_date    TEXT,
    offer_price_hkd   REAL,
    last_close_price_hkd REAL,
    premium_pct       REAL,
    total_value_hkd_billion REAL,
    method            TEXT,
    status            TEXT DEFAULT 'Unknown',
    voting_approval_pct REAL,
    conditions_text   TEXT,
    notes             TEXT,
    raw_data          TEXT,       -- full JSON blob for extensibility
    created_at        TEXT DEFAULT (datetime('now')),
    updated_at        TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS announcements (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_code      TEXT NOT NULL,
    date            TEXT NOT NULL,
    title           TEXT,
    link            TEXT,
    pdf_local_path  TEXT,
    stock_name      TEXT,
    category        TEXT,
    downloaded_at   TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (stock_code) REFERENCES cases(stock_code)
);

CREATE TABLE IF NOT EXISTS analysis_runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_code      TEXT NOT NULL,
    agent           TEXT NOT NULL,   -- e.g. timeline_analyzer, pricing_analyzer
    status          TEXT DEFAULT 'success',  -- success | warning | error
    summary         TEXT,
    error_details   TEXT,
    result_json     TEXT,            -- full structured output
    duration_sec    REAL,
    qa_passed       INTEGER,
    run_at          TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (stock_code) REFERENCES cases(stock_code)
);

CREATE TABLE IF NOT EXISTS price_history (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_code      TEXT NOT NULL,
    date            TEXT NOT NULL,
    price_hkd       REAL,
    volume          INTEGER,
    source          TEXT DEFAULT 'reference',
    UNIQUE(stock_code, date),
    FOREIGN KEY (stock_code) REFERENCES cases(stock_code)
);

CREATE INDEX IF NOT EXISTS idx_announcements_stock ON announcements(stock_code);
CREATE INDEX IF NOT EXISTS idx_analysis_runs_stock ON analysis_runs(stock_code);
CREATE INDEX IF NOT EXISTS idx_price_history_stock  ON price_history(stock_code);
"""


def get_conn():
    """Get a database connection with row_factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Initialize the database schema."""
    conn = get_conn()
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    conn.close()
    return {"status": "initialized", "db": DB_PATH}


# ── Case CRUD ───────────────────────────────────────────────────

def upsert_case(case_dict):
    """Insert or update a case from dict. Returns the stock_code."""
    conn = get_conn()
    # Convert dict to flat fields
    fields = {
        "stock_code": case_dict.get("stock_code"),
        "company_name": case_dict.get("company_name", ""),
        "company_name_cn": case_dict.get("company_name_cn", ""),
        "industry": case_dict.get("industry", ""),
        "offeror": case_dict.get("offeror", ""),
        "announcement_date": case_dict.get("announcement_date"),
        "suspension_date": case_dict.get("suspension_date"),
        "court_meeting_date": case_dict.get("court_meeting_date"),
        "effective_date": case_dict.get("effective_date"),
        "delisting_date": case_dict.get("delisting_date"),
        "offer_price_hkd": case_dict.get("offer_price_hkd"),
        "last_close_price_hkd": case_dict.get("last_close_price_hkd"),
        "premium_pct": case_dict.get("premium_pct"),
        "total_value_hkd_billion": case_dict.get("total_value_hkd_billion"),
        "method": case_dict.get("method", ""),
        "status": case_dict.get("status", "Unknown"),
        "voting_approval_pct": case_dict.get("voting_approval_pct"),
        "conditions_text": case_dict.get("conditions", ""),
        "notes": case_dict.get("notes", ""),
        "raw_data": json.dumps(case_dict, ensure_ascii=False),
    }

    sql = """INSERT INTO cases (
        stock_code, company_name, company_name_cn, industry, offeror,
        announcement_date, suspension_date, court_meeting_date,
        effective_date, delisting_date, offer_price_hkd, last_close_price_hkd,
        premium_pct, total_value_hkd_billion, method, status,
        voting_approval_pct, conditions_text, notes, raw_data, updated_at
    ) VALUES (
        :stock_code, :company_name, :company_name_cn, :industry, :offeror,
        :announcement_date, :suspension_date, :court_meeting_date,
        :effective_date, :delisting_date, :offer_price_hkd, :last_close_price_hkd,
        :premium_pct, :total_value_hkd_billion, :method, :status,
        :voting_approval_pct, :conditions_text, :notes, :raw_data,
        datetime('now')
    ) ON CONFLICT(stock_code) DO UPDATE SET
        company_name=excluded.company_name,
        company_name_cn=excluded.company_name_cn,
        industry=excluded.industry,
        offeror=excluded.offeror,
        announcement_date=excluded.announcement_date,
        suspension_date=excluded.suspension_date,
        court_meeting_date=excluded.court_meeting_date,
        effective_date=excluded.effective_date,
        delisting_date=excluded.delisting_date,
        offer_price_hkd=excluded.offer_price_hkd,
        last_close_price_hkd=excluded.last_close_price_hkd,
        premium_pct=excluded.premium_pct,
        total_value_hkd_billion=excluded.total_value_hkd_billion,
        method=excluded.method,
        status=excluded.status,
        voting_approval_pct=excluded.voting_approval_pct,
        conditions_text=excluded.conditions_text,
        notes=excluded.notes,
        raw_data=excluded.raw_data,
        updated_at=datetime('now');"""

    conn.execute(sql, fields)
    conn.commit()
    conn.close()
    return fields["stock_code"]


def get_case(stock_code):
    """Get a single case by stock code."""
    conn = get_conn()
    row = conn.execute("SELECT * FROM cases WHERE stock_code = ?", (stock_code,)).fetchone()
    conn.close()
    if row:
        d = dict(row)
        if d.get("raw_data"):
            try:
                extra = json.loads(d["raw_data"])
                d.update(extra)
            except:
                pass
        return d
    return None


def list_cases(status=None, limit=100):
    """List cases, optionally filtered by status."""
    conn = get_conn()
    if status:
        rows = conn.execute(
            "SELECT * FROM cases WHERE status = ? ORDER BY updated_at DESC LIMIT ?",
            (status, limit)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM cases ORDER BY updated_at DESC LIMIT ?", (limit,)
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_case(stock_code):
    """Delete a case and all related data."""
    conn = get_conn()
    conn.execute("DELETE FROM price_history WHERE stock_code = ?", (stock_code,))
    conn.execute("DELETE FROM analysis_runs WHERE stock_code = ?", (stock_code,))
    conn.execute("DELETE FROM announcements WHERE stock_code = ?", (stock_code,))
    conn.execute("DELETE FROM cases WHERE stock_code = ?", (stock_code,))
    conn.commit()
    conn.close()


# ── Announcement CRUD ───────────────────────────────────────────

def add_announcement(ann):
    """Add an announcement record."""
    conn = get_conn()
    conn.execute("""INSERT OR IGNORE INTO announcements
        (stock_code, date, title, link, pdf_local_path, stock_name)
        VALUES (?, ?, ?, ?, ?, ?)""",
        (ann.get("stock_code"), ann.get("date"), ann.get("title"),
         ann.get("link"), ann.get("pdf_local_path"), ann.get("stock_name")))
    conn.commit()
    conn.close()


def get_announcements(stock_code, limit=50):
    """Get announcements for a stock."""
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM announcements WHERE stock_code = ? ORDER BY date DESC LIMIT ?",
        (stock_code, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Analysis Run CRUD ───────────────────────────────────────────

def save_analysis_run(stock_code, agent, status, summary, result_dict,
                      error_details=None, duration_sec=None, qa_passed=None):
    """Save an analysis run result."""
    conn = get_conn()
    conn.execute("""INSERT INTO analysis_runs
        (stock_code, agent, status, summary, result_json, error_details,
         duration_sec, qa_passed)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (stock_code, agent, status, summary,
         json.dumps(result_dict, ensure_ascii=False) if result_dict else None,
         error_details, duration_sec, 1 if qa_passed else 0))
    conn.commit()
    conn.close()


def get_analysis_runs(stock_code, agent=None, limit=20):
    """Get analysis runs for a stock."""
    conn = get_conn()
    if agent:
        rows = conn.execute(
            "SELECT * FROM analysis_runs WHERE stock_code = ? AND agent = ? ORDER BY run_at DESC LIMIT ?",
            (stock_code, agent, limit)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM analysis_runs WHERE stock_code = ? ORDER BY run_at DESC LIMIT ?",
            (stock_code, limit)
        ).fetchall()
    conn.close()
    results = []
    for r in rows:
        d = dict(r)
        if d.get("result_json"):
            try:
                d["result"] = json.loads(d["result_json"])
            except:
                pass
        results.append(d)
    return results


# ── Price History CRUD ──────────────────────────────────────────

def save_price_point(stock_code, date_str, price_hkd, volume=None, source="reference"):
    """Save a price data point."""
    conn = get_conn()
    conn.execute("""INSERT OR REPLACE INTO price_history
        (stock_code, date, price_hkd, volume, source)
        VALUES (?, ?, ?, ?, ?)""",
        (stock_code, date_str, price_hkd, volume, source))
    conn.commit()
    conn.close()


def get_price_history(stock_code):
    """Get all price history for a stock."""
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM price_history WHERE stock_code = ? ORDER BY date",
        (stock_code,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Import from case_index.json ─────────────────────────────────

def import_from_json(json_path):
    """Import all cases from the existing JSON index into SQLite."""
    if not os.path.exists(json_path):
        return {"error": f"File not found: {json_path}"}

    with open(json_path, "r", encoding="utf-8") as f:
        index = json.load(f)

    imported = 0
    for code, case in index.items():
        upsert_case(case)
        imported += 1

    return {"imported": imported, "from": json_path, "to": DB_PATH}


# ── Stats ───────────────────────────────────────────────────────

def get_stats():
    """Get database statistics."""
    conn = get_conn()
    stats = {}
    for table in ["cases", "announcements", "analysis_runs", "price_history"]:
        row = conn.execute(f"SELECT COUNT(*) as cnt FROM {table}").fetchone()
        stats[table] = row["cnt"] if row else 0
    conn.close()
    return stats


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Database Manager")
    parser.add_argument("--init", action="store_true", help="Initialize database")
    parser.add_argument("--import-json", help="Import cases from JSON file")
    parser.add_argument("--stats", action="store_true", help="Show database stats")
    parser.add_argument("--list", help="List cases (optionally filter by status)")
    parser.add_argument("--show", help="Show case details by stock code")
    args = parser.parse_args()

    if args.init:
        result = init_db()
        print(f"Database initialized: {result['db']}")

    if args.import_json:
        result = import_from_json(args.import_json)
        print(f"Imported {result.get('imported', 0)} cases into {result.get('to', '?')}")

    if args.stats:
        stats = get_stats()
        print("\nDatabase Statistics:")
        print(f"  cases:          {stats.get('cases', 0)}")
        print(f"  announcements:  {stats.get('announcements', 0)}")
        print(f"  analysis_runs:  {stats.get('analysis_runs', 0)}")
        print(f"  price_history:  {stats.get('price_history', 0)}")

    if args.list:
        cases = list_cases(status=args.list if args.list != "all" else None)
        print(f"\nCases ({len(cases)}):")
        for c in cases:
            print(f"  {c['stock_code']} | {c.get('company_name_cn','') or c.get('company_name','')} | {c['status']}")

    if args.show:
        case = get_case(args.show)
        if case:
            print(json.dumps(case, ensure_ascii=False, indent=2)[:2000])
        else:
            print(f"Case not found: {args.show}")
