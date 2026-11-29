"""Build a deterministic test database for the 'Ask your data' evaluation and tests.

    python tools/seed_ask_db.py [path]      (default: reports/ask_eval.db)

About 90 ideas over Sep-Nov 2026 across every source, status, sector and conviction level, with fills,
my decisions and notes, Performance scores, and AI runs with token usage. A few mock-mode rows are added
too, so tests can prove that queries never mix modes. Uses the app's own schema (db.connect), so views match.
"""
import json
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import db  # noqa: E402

TICKERS = {
    "AAPL": ("Apple Inc.", "Technology"), "MSFT": ("Microsoft Corp.", "Technology"),
    "NVDA": ("NVIDIA Corp.", "Technology"), "JPM": ("JPMorgan Chase", "Financial Services"),
    "BAC": ("Bank of America", "Financial Services"), "XOM": ("Exxon Mobil", "Energy"),
    "CVX": ("Chevron", "Energy"), "UNH": ("UnitedHealth", "Healthcare"), "LLY": ("Eli Lilly", "Healthcare"),
    "COST": ("Costco", "Consumer Defensive"), "AMZN": ("Amazon.com", "Consumer Cyclical"),
    "SPY": ("SPDR S&P 500 ETF", None),
}
NOTES_APPROVE = ["agree, sensible size", "defensive name in a risk-off market", "strong earnings record",
                 "fits the plan, small position", "good value vs peers"]
NOTES_REJECT = ["too volatile for me", "earnings in two days, wait", "thesis relies on one headline",
                "already enough tech", "valuation looks stretched", "too volatile right now"]
MODELS = {"research": "claude-sonnet-5-5", "analyst": "claude-sonnet-5-5", "reporting": "claude-haiku-5-5",
          "explain": "claude-haiku-5-5", "tutor": "claude-haiku-5-5", "market_read": "claude-haiku-5-5"}


def ts(d):
    return d.isoformat(timespec="seconds")


def seed(path):
    path = Path(path)
    if path.exists():
        path.unlink()
    path.parent.mkdir(parents=True, exist_ok=True)
    old = db.DB_PATH
    db.DB_PATH = path
    try:
        conn = db.connect()
        _fill(conn)
        conn.commit()
        conn.close()
    finally:
        db.DB_PATH = old
    return path


def _run(conn, agent, when, mock=0, model=None, tin=None, tout=None, raw=None):
    cur = conn.execute("INSERT INTO runs (agent, started_at, model, mock, input_tokens, output_tokens, raw_output) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?)", (agent, ts(when), model, mock, tin, tout, raw or "{}"))
    return cur.lastrowid


def _fill(conn):
    rng = random.Random(20261129)
    start = datetime(2026, 9, 1, 6, 30, tzinfo=timezone.utc)
    conn.executemany("INSERT INTO tickers (ticker, name, sector, industry, updated_at) VALUES (?, ?, ?, ?, ?)",
                     [(t, n, s, None, ts(start)) for t, (n, s) in TICKERS.items()])
    names = list(TICKERS)
    sources = ["research"] * 40 + ["analyst"] * 12 + ["debate"] * 10 + ["manual"] * 22 + ["stop_loss"] * 6
    rng.shuffle(sources)
    for k, source in enumerate(sources):
        when = start + timedelta(days=k * 0.95, hours=rng.randint(0, 5))
        agent = {"research": "research", "analyst": "analyst", "debate": "debate", "manual": "manual",
                 "stop_loss": "risk"}[source]
        model = MODELS.get(agent) if agent in MODELS else ("claude-sonnet-5-5" if agent == "debate" else None)
        tin = rng.randint(3000, 9000) if agent in ("research", "analyst", "debate") else None
        tout = rng.randint(500, 3000) if tin else None
        raw = json.dumps({"usage": {"cost": round(rng.uniform(0.03, 0.06), 4)}}) if agent == "debate" else "{}"
        run_id = _run(conn, agent, when, 0, model, tin, tout, raw)
        ticker = names[(k * 7 + rng.randint(0, 3)) % len(names)]
        action = "SELL" if source == "stop_loss" or rng.random() < 0.2 else "BUY"
        conviction = 5 if source == "stop_loss" else rng.choice([1, 2, 2, 3, 3, 3, 4, 4, 5])
        price = round(rng.uniform(40, 600), 2)
        r = rng.random()
        if source == "stop_loss":
            status = "executed" if r < 0.7 else "pending_approval"
        elif source == "manual":
            status = "executed" if r < 0.45 else "rejected" if r < 0.65 else "pending_approval" if r < 0.8 else "rejected_by_risk"
        else:
            status = ("executed" if r < 0.35 else "rejected" if r < 0.55 else "rejected_by_risk" if r < 0.7
                      else "pending_approval" if r < 0.82 else "submitted" if r < 0.9 else "approved" if r < 0.96
                      else "pending_risk")
        qty = None if status == "pending_risk" else rng.randint(3, 60)
        risk_price = None if qty is None else round(price * rng.uniform(0.995, 1.005), 2)
        target = None if qty is None else round(rng.uniform(1, 9), 1)
        decided = status in ("executed", "rejected", "submitted", "approved")
        decided_at = ts(when + timedelta(hours=3)) if decided else None
        note = (rng.choice(NOTES_REJECT) if status == "rejected" else rng.choice(NOTES_APPROVE)) if decided else None
        if decided and rng.random() < 0.15:
            note = ""          # sometimes I don't write a note
        fill = round(risk_price * (1 + rng.gauss(0.0008, 0.002)), 2) if status == "executed" else None
        filled_at = ts(when + timedelta(hours=20)) if status == "executed" else None
        req_pct = round(rng.choice([1.5, 2, 3, 5]), 1) if source == "manual" else None
        cur = conn.execute(
            "INSERT INTO ideas (run_id, created_at, ticker, action, conviction, entry_price, thesis, evidence, risks, "
            "status, source, risk_note, qty, target_pct, risk_price, decided_at, decision_note, fill_price, filled_at, "
            "req_pct) VALUES (?, ?, ?, ?, ?, ?, ?, '[]', '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, ts(when), ticker, action, conviction, price, f"Seeded thesis for {ticker}", status, source,
             "Seeded risk note" if qty else None, qty, target, risk_price, decided_at, note, fill, filled_at, req_pct))
        idea_id = cur.lastrowid
        if when < datetime(2026, 11, 26, tzinfo=timezone.utc) and status != "pending_risk":   # older ideas are scored
            ret = round(rng.gauss(0.6, 5.0), 2)
            spy = round(rng.gauss(0.4, 2.5), 2)
            conn.execute("INSERT INTO idea_scores (idea_id, scored_at, days_held, ret_pct, spy_pct, alpha_pct, beat_spy) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (idea_id, "2026-11-28T06:00:00+00:00", rng.randint(2, 60), ret, spy, round(ret - spy, 2),
                          int(ret > spy)))
    # other AI runs with token usage (reports, explanations, tutor)
    for k in range(30):
        agent = ["reporting", "explain", "tutor", "market_read"][k % 4]
        when = start + timedelta(days=k * 3, hours=7)
        _run(conn, agent, when, 0, MODELS[agent], rng.randint(800, 6000), rng.randint(200, 1500))
    # a few MOCK-mode rows: tests check these never leak into paper-mode answers
    for k in range(5):
        run_id = _run(conn, "research", start + timedelta(days=k), 1, None)
        conn.execute("INSERT INTO ideas (run_id, created_at, ticker, action, conviction, thesis, status, source) "
                     "VALUES (?, ?, 'TSLA', 'BUY', 3, 'MOCK idea', 'pending_approval', 'research')",
                     (run_id, ts(start + timedelta(days=k))))


if __name__ == "__main__":
    out = seed(sys.argv[1] if len(sys.argv) > 1 else ROOT / "reports" / "ask_eval.db")
    print(f"Seeded {out}")
