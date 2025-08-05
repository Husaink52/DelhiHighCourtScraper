import sqlite3
import json
from datetime import datetime, timezone
from typing import List, Dict, Optional

DB_NAME = "court_queries.db"

def _get_conn():
    """Return a sqlite3 connection with Row factory."""
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Create the queries table if it doesn't exist."""
    conn = _get_conn()
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS queries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_type TEXT,
            case_number TEXT,
            case_year TEXT,
            timestamp TEXT,
            response_json TEXT
        )
    ''')
    conn.commit()
    conn.close()

def log_query(case_type: str, case_number: str, case_year: str, response_json: str) -> int:
    """
    Insert a query row and return the inserted row id.
    `response_json` should be a JSON string (json.dumps(result_dict)).
    """
    ts = datetime.now(timezone.utc).isoformat()
    conn = _get_conn()
    c = conn.cursor()
    c.execute('''
        INSERT INTO queries (case_type, case_number, case_year, timestamp, response_json)
        VALUES (?, ?, ?, ?, ?)
    ''', (case_type, case_number, case_year, ts, response_json))
    rowid = c.lastrowid
    conn.commit()
    conn.close()
    return rowid

def get_all_queries(limit: int = 200) -> List[Dict]:
    """
    Return the most recent `limit` queries as a list of dicts.
    Each dict contains: id, case_type, case_number, case_year, timestamp, response_json (string)
    """
    conn = _get_conn()
    c = conn.cursor()
    c.execute('''
        SELECT id, case_type, case_number, case_year, timestamp, response_json
        FROM queries
        ORDER BY id DESC
        LIMIT ?
    ''', (limit,))
    rows = c.fetchall()
    conn.close()

    # Convert sqlite3.Row objects to plain dicts for easier template usage
    results = []
    for r in rows:
        d = {
            "id": r["id"],
            "case_type": r["case_type"],
            "case_number": r["case_number"],
            "case_year": r["case_year"],
            "timestamp": r["timestamp"],
            "response_json": r["response_json"],
        }
        # Optionally include a parsed version of response_json (as dict) for convenience:
        try:
            d["response_parsed"] = json.loads(r["response_json"]) if r["response_json"] else None
        except Exception:
            d["response_parsed"] = None
        results.append(d)

    return results

def get_query(row_id: int) -> Optional[Dict]:
    """Fetch a single saved query by id. Returns dict or None."""
    conn = _get_conn()
    c = conn.cursor()
    c.execute('SELECT id, case_type, case_number, case_year, timestamp, response_json FROM queries WHERE id = ?', (row_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        return None
    try:
        parsed = json.loads(row["response_json"]) if row["response_json"] else None
    except Exception:
        parsed = None
    return {
        "id": row["id"],
        "case_type": row["case_type"],
        "case_number": row["case_number"],
        "case_year": row["case_year"],
        "timestamp": row["timestamp"],
        "response_json": row["response_json"],
        "response_parsed": parsed
    }

# Ensure DB/table exists on import (app.py also calls init_db(), so double-call is harmless)
init_db()
