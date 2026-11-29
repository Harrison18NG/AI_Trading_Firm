"""SQLite storage: every run, idea and decision is logged so you can audit the agents later."""
import json
import sqlite3
from datetime import datetime, timezone

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    agent       TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    model       TEXT,
    mock        INTEGER NOT NULL DEFAULT 0,
    input_tokens  INTEGER,
    output_tokens INTEGER,
    raw_output  TEXT
);

CREATE TABLE IF NOT EXISTS ideas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      INTEGER NOT NULL REFERENCES runs(id),
    created_at  TEXT NOT NULL,
    ticker      TEXT NOT NULL,
    action      TEXT NOT NULL,          -- BUY / SELL
    conviction  INTEGER NOT NULL,       -- 1 (low) to 5 (high)
    entry_price REAL,                   -- last close when the idea was made
    thesis      TEXT NOT NULL,
    evidence    TEXT,                   -- JSON list of data points the agent cited
    risks       TEXT,
    status      TEXT NOT NULL DEFAULT 'pending_risk'
        -- pending_risk -> rejected_by_risk | pending_approval -> rejected | approved -> submitted -> executed | failed
);

-- Learning space (learn.py)
CREATE TABLE IF NOT EXISTS app_settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS lesson_progress (
    lesson_id    TEXT PRIMARY KEY,
    opened_at    TEXT,
    last_seen_at TEXT,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id  TEXT NOT NULL,
    taken_at   TEXT NOT NULL,
    score      INTEGER NOT NULL,
    total      INTEGER NOT NULL,
    answers    TEXT                     -- JSON list of chosen option indexes
);

-- Your written take on an Analyst note or debate ("do you agree?")
CREATE TABLE IF NOT EXISTS note_comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id     INTEGER NOT NULL REFERENCES runs(id),
    created_at TEXT NOT NULL,
    comment    TEXT NOT NULL
);
"""

# Columns added after the first version. connect() adds any that are missing,
# so an existing firm.db keeps its history.
EXTRA_IDEA_COLUMNS = {
    "source": "TEXT DEFAULT 'research'",   # research / stop_loss
    "risk_run_id": "INTEGER",
    "risk_note": "TEXT",
    "qty": "INTEGER",
    "target_pct": "REAL",
    "risk_price": "REAL",                  # price the Risk agent sized the trade at
    "decided_at": "TEXT",
    "decision_note": "TEXT",
    "order_id": "TEXT",
    "order_status": "TEXT",
    "submitted_at": "TEXT",
    "fill_price": "REAL",
    "filled_at": "TEXT",
    # your own ideas: the size you asked for (one of these) and whether Risk may only warn
    "req_qty": "INTEGER",
    "req_value": "REAL",
    "req_pct": "REAL",
    "override_rules": "INTEGER DEFAULT 0",
}


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    existing = {r[1] for r in conn.execute("PRAGMA table_info(ideas)")}
    for col, decl in EXTRA_IDEA_COLUMNS.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE ideas ADD COLUMN {col} {decl}")
    conn.commit()
    return conn


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log_run(conn, agent, model, mock, usage, raw_output):
    cur = conn.execute(
        "INSERT INTO runs (agent, started_at, model, mock, input_tokens, output_tokens, raw_output) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (agent, now_utc(), model, int(mock), usage.get("input_tokens"), usage.get("output_tokens"), raw_output),
    )
    conn.commit()
    return cur.lastrowid


def save_ideas(conn, run_id, ideas, prices):
    for idea in ideas:
        conn.execute(
            "INSERT INTO ideas (run_id, created_at, ticker, action, conviction, entry_price, thesis, evidence, risks) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id, now_utc(), idea["ticker"], idea["action"], idea["conviction"],
                prices.get(idea["ticker"]), idea["thesis"], json.dumps(idea.get("evidence", [])), idea.get("risks", ""),
            ),
        )
    conn.commit()


def pending_ideas(conn, status, mock):
    """Ideas waiting at a given stage, only from runs of the same mode (mock vs real)."""
    return conn.execute(
        "SELECT i.* FROM ideas i JOIN runs r ON r.id = i.run_id "
        "WHERE i.status = ? AND r.mock = ? ORDER BY i.id",
        (status, int(mock)),
    ).fetchall()
