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

-- Ask your data (analytics/): reference data and results stored for SQL analysis
CREATE TABLE IF NOT EXISTS tickers (          -- company name and sector per ticker (from Yahoo Finance profiles)
    ticker     TEXT PRIMARY KEY,
    name       TEXT,
    sector     TEXT,
    industry   TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS idea_scores (      -- latest Performance scoring of each idea vs SPY
    idea_id   INTEGER PRIMARY KEY REFERENCES ideas(id),
    scored_at TEXT NOT NULL,
    days_held INTEGER,
    ret_pct   REAL,                          -- idea return % since it was made (SELL ideas: positive if price fell)
    spy_pct   REAL,                          -- SPY return % over the same days
    alpha_pct REAL,                          -- ret_pct - spy_pct
    beat_spy  INTEGER                        -- 1 if ret_pct > spy_pct
);

CREATE TABLE IF NOT EXISTS idea_outcomes (    -- fixed-horizon results (Insights): NULL = idea too young for it
    idea_id    INTEGER PRIMARY KEY REFERENCES ideas(id),
    scored_at  TEXT NOT NULL,
    entry_date TEXT,                         -- date of the last close before the idea (the entry bar)
    pre5_pct   REAL,                         -- the stock's 5-trading-day return before entry
    ret_5 REAL, spy_5 REAL, alpha_5 REAL,    -- after 5 trading days (SELL ideas: positive if price fell)
    ret_20 REAL, spy_20 REAL, alpha_20 REAL,
    ret_60 REAL, spy_60 REAL, alpha_60 REAL
);

-- Daily pick (agents/daily_pick.py): one ticker a day that fits the owner's research playbook
CREATE TABLE IF NOT EXISTS daily_picks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at    TEXT NOT NULL,
    pick_date     TEXT NOT NULL,             -- the owner's local (Perth) date; one pick per date and mode
    mock          INTEGER NOT NULL DEFAULT 0,
    status        TEXT NOT NULL,             -- picked | no_pick
    ticker        TEXT,
    score         REAL,                      -- matched playbook weight / checked weight (0..1)
    n_matched     INTEGER,
    n_checked     INTEGER,
    playbook_hash TEXT,                      -- which playbook version chose it
    analyst_run_id INTEGER,                  -- the full analysis (runs.id)
    idea_id       INTEGER,                   -- the pending_risk idea it created (if the Analyst proposed a trade)
    delivered     TEXT,                      -- JSON {"outbox": [...], "sent": [...], "errors": [...]}
    payload       TEXT                       -- JSON: why it fits, near misses, message, proposal
);

-- Model lab (analytics/tournament.py): frozen inputs, so every AI decision can be replayed on other models
CREATE TABLE IF NOT EXISTS eval_inputs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    kind       TEXT NOT NULL,                -- research | analyst
    tickers    TEXT,                         -- comma-separated
    as_of      TEXT,                         -- data date (US close) the AI saw
    payload    TEXT NOT NULL,                -- JSON: exactly what the prompt was built from
    hash       TEXT NOT NULL UNIQUE,         -- sha256 of the canonical payload (dedupe + integrity)
    mock       INTEGER NOT NULL DEFAULT 0,
    source_run_id INTEGER                    -- the run that used it (if known)
);

CREATE TABLE IF NOT EXISTS tournament_runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    set_name    TEXT NOT NULL,
    mock        INTEGER NOT NULL DEFAULT 0,
    contestants TEXT,                        -- JSON list of contestant specs
    max_cost    REAL,
    est_cost    REAL,
    spent       REAL DEFAULT 0,
    status      TEXT                         -- running | done | stopped_at_cap | failed
);

CREATE TABLE IF NOT EXISTS tournament_outputs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        INTEGER NOT NULL REFERENCES tournament_runs(id),
    contestant    TEXT NOT NULL,
    agent         TEXT NOT NULL,
    input_hash    TEXT NOT NULL,
    as_of         TEXT,
    rep           INTEGER NOT NULL DEFAULT 1,   -- 2 = consistency re-run on the same input
    parsed_ok     INTEGER,
    format_ok     INTEGER,
    n_ideas       INTEGER,
    decisions     TEXT,                      -- JSON [{ticker, action, conviction}]
    evidence_count INTEGER,
    claims_checked INTEGER,
    claims_unverified INTEGER,
    input_tokens  INTEGER,
    output_tokens INTEGER,
    cost          REAL,
    latency_s     REAL,
    raw           TEXT,
    error         TEXT
);

CREATE TABLE IF NOT EXISTS model_prices (     -- US$ per million tokens, synced from config.MODEL_PRICES
    model        TEXT PRIMARY KEY,
    input_per_m  REAL NOT NULL,
    output_per_m REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS ask_feedback (     -- thumbs up/down on 'Ask your data' answers
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    question   TEXT NOT NULL,
    sql        TEXT,
    rating     INTEGER NOT NULL              -- 1 = correct/helpful, -1 = wrong/unhelpful
);
"""

# Analysis views for 'Ask your data' and Power BI (business-friendly, documented in analytics/schema.md).
# Recreated only when VIEWS_VERSION changes (stored in app_settings), never on every connect.
VIEWS_VERSION = "ask-v3"
VIEWS = """
DROP VIEW IF EXISTS v_ideas;
CREATE VIEW v_ideas AS
SELECT i.id AS idea_id, i.run_id, r.mock, r.agent AS run_agent,
       i.created_at, date(i.created_at) AS created_date, substr(i.created_at, 1, 7) AS created_month,
       i.ticker, t.name AS company, t.sector,
       i.action, i.conviction, i.status,
       COALESCE(i.source, 'research') AS source,
       CASE WHEN i.source = 'manual' THEN 'you' WHEN i.source = 'stop_loss' THEN 'rule' ELSE 'ai' END AS origin,
       i.entry_price, i.qty, i.target_pct, i.risk_price,
       i.qty * i.risk_price AS planned_value,
       i.fill_price, i.qty * i.fill_price AS fill_value, i.filled_at,
       i.decided_at, i.decision_note, i.risk_note, i.thesis,
       CASE WHEN i.status IN ('approved', 'submitted', 'executed', 'failed') THEN 'approved'
            WHEN i.status = 'rejected' THEN 'rejected' END AS my_decision,
       s.days_held, s.ret_pct, s.spy_pct, s.alpha_pct, s.beat_spy,
       CASE WHEN i.status = 'executed' AND s.ret_pct IS NOT NULL
            THEN i.qty * i.fill_price * s.ret_pct / 100.0 END AS est_pnl_usd
FROM ideas i
JOIN runs r ON r.id = i.run_id
LEFT JOIN tickers t ON t.ticker = i.ticker
LEFT JOIN idea_scores s ON s.idea_id = i.id;

DROP VIEW IF EXISTS v_trades;
CREATE VIEW v_trades AS
SELECT idea_id, mock, ticker, company, sector, action, conviction, source, origin, qty,
       risk_price AS planned_price, fill_price, fill_value, filled_at,
       date(filled_at) AS filled_date, substr(filled_at, 1, 7) AS filled_month,
       CASE WHEN risk_price > 0 THEN (fill_price / risk_price - 1) * 100.0 * (CASE action WHEN 'BUY' THEN 1 ELSE -1 END)
       END AS slippage_pct,
       days_held, ret_pct, spy_pct, alpha_pct, beat_spy, est_pnl_usd
FROM v_ideas WHERE status = 'executed';

DROP VIEW IF EXISTS v_decisions;
CREATE VIEW v_decisions AS
SELECT idea_id, mock, ticker, sector, action, conviction, source, origin, status, my_decision,
       decided_at, date(decided_at) AS decided_date, decision_note,
       ret_pct, spy_pct, alpha_pct, beat_spy
FROM v_ideas WHERE my_decision IS NOT NULL;

DROP VIEW IF EXISTS v_idea_results;
CREATE VIEW v_idea_results AS
SELECT * FROM v_ideas WHERE ret_pct IS NOT NULL;

DROP VIEW IF EXISTS v_idea_horizons;
CREATE VIEW v_idea_horizons AS
SELECT v.idea_id, v.mock, v.created_date, v.ticker, v.sector, v.action, v.conviction, v.source, v.origin, v.status,
       v.my_decision, o.entry_date, o.pre5_pct, h.horizon_days, h.ret_pct, h.spy_pct, h.alpha_pct,
       CASE WHEN h.alpha_pct IS NULL THEN NULL WHEN h.alpha_pct > 0 THEN 1 ELSE 0 END AS hit
FROM v_ideas v
JOIN idea_outcomes o ON o.idea_id = v.idea_id
JOIN (SELECT idea_id, 5 AS horizon_days, ret_5 AS ret_pct, spy_5 AS spy_pct, alpha_5 AS alpha_pct FROM idea_outcomes
      UNION ALL SELECT idea_id, 20, ret_20, spy_20, alpha_20 FROM idea_outcomes
      UNION ALL SELECT idea_id, 60, ret_60, spy_60, alpha_60 FROM idea_outcomes) h ON h.idea_id = v.idea_id
WHERE h.alpha_pct IS NOT NULL;

DROP VIEW IF EXISTS v_ai_costs;
CREATE VIEW v_ai_costs AS
SELECT r.id AS run_id, r.mock, r.agent, r.model, r.started_at,
       date(r.started_at) AS run_date, substr(r.started_at, 1, 7) AS run_month,
       COALESCE(r.input_tokens, 0) AS input_tokens, COALESCE(r.output_tokens, 0) AS output_tokens,
       CASE
         WHEN r.agent IN ('debate', 'tournament') AND json_valid(r.raw_output)
              AND json_extract(r.raw_output, '$.usage.cost') IS NOT NULL
           THEN json_extract(r.raw_output, '$.usage.cost')
         ELSE (COALESCE(r.input_tokens, 0) * COALESCE(p.input_per_m, d.input_per_m)
               + COALESCE(r.output_tokens, 0) * COALESCE(p.output_per_m, d.output_per_m)) / 1000000.0
       END AS cost_usd
FROM runs r
LEFT JOIN model_prices p ON p.model = r.model
LEFT JOIN model_prices d ON d.model = 'default'
WHERE COALESCE(r.input_tokens, 0) + COALESCE(r.output_tokens, 0) > 0;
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
    _ensure_views(conn)
    conn.commit()
    return conn


def _views_signature():
    import config

    prices = sorted({**config.MODEL_PRICES, "default": config.DEFAULT_PRICE}.items())
    return f"{VIEWS_VERSION}|{prices}"


def _ensure_views(conn):
    """Create/refresh the analysis views and the model price table, only when their definition changed."""
    import config

    sig = _views_signature()
    row = conn.execute("SELECT value FROM app_settings WHERE key='views_signature'").fetchone()
    have = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='view' AND name='v_ideas'").fetchone()[0]
    if row and row[0] == sig and have:
        return
    conn.execute("DELETE FROM model_prices")
    conn.executemany("INSERT INTO model_prices (model, input_per_m, output_per_m) VALUES (?, ?, ?)",
                     [(m, p[0], p[1]) for m, p in {**config.MODEL_PRICES, "default": config.DEFAULT_PRICE}.items()])
    conn.executescript(VIEWS)
    conn.execute("INSERT INTO app_settings (key, value) VALUES ('views_signature', ?) "
                 "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (sig,))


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
