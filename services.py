"""The firm's workflow in one place. Both the terminal (main.py) and the app (app.py)
call these functions, so they always behave the same way.

Every function takes mock=True/False. Mock = fake data, no AI, no keys, free.
"""
import json
import re

import pandas as pd

import config
import db
import market_data
import market_pulse as mp
import portfolio as pf
from agents import execution, performance, research, risk


class MissingKeys(Exception):
    pass


def require_keys(mock):
    if not mock and config.missing_keys():
        raise MissingKeys(f"Missing in .env: {', '.join(config.missing_keys())}. "
                          "Fill them in, or use mock mode for a free test.")


# --------------------------------------------------------------------------
# Research
# --------------------------------------------------------------------------
def run_research(mock=False):
    require_keys(mock)
    snapshot, headlines, as_of = market_data.get_market_snapshot(config.watchlist(), mock=mock)
    try:   # market context is a bonus: Research still runs if it can't be computed
        pulse = market_pulse(mock)
        market = {"label": pulse["regime"]["label"], "summary": pulse["regime"]["summary"],
                  "block": mp.research_context(pulse)}
        regime = mp.regime_log(pulse)
    except Exception:
        market, regime = None, None
    result = research.run(snapshot, headlines, as_of, mock=mock, market=market)
    conn = db.connect()
    run_id = db.log_run(conn, "research", None if mock else config.agent_model("research"), mock, result["usage"],
                        json.dumps({"market_view": result["market_view"], "regime": regime, "raw": result["raw"]}))
    db.save_ideas(conn, run_id, result["ideas"], snapshot["last_close"].to_dict())
    from analytics import frozen
    freeze_input(frozen.research_payload(snapshot, headlines, as_of, market, config.MAX_IDEAS), mock, run_id)
    return {**result, "run_id": run_id, "as_of": as_of, "n_tickers": len(snapshot), "n_headlines": len(headlines),
            "regime": regime}


# --------------------------------------------------------------------------
# Market Pulse (whole-market context)
# --------------------------------------------------------------------------
def market_pulse(mock=False):
    """Indices, sectors, macro, watchlist breadth and the rule-based regime. Never needs the AI."""
    return mp.get_pulse(config.watchlist(), mock)


def combine_pulse(prices, macro):
    """For callers that cache prices and macro separately (the app)."""
    return mp.combine(prices, macro)


def market_narrative(pulse, mock=False):
    """3-sentence AI read of the pulse (Haiku). Logged, so it is reused until you ask for a new one."""
    from agents import reporting

    if not mock and not config.ANTHROPIC_API_KEY:
        raise MissingKeys("Missing in .env: ANTHROPIC_API_KEY. Needed for the AI market read.")
    text, usage = reporting.market_read(mp.narrative_facts(pulse), mock)
    db.log_run(db.connect(), "market_read", None if mock else config.REPORT_MODEL, mock, usage,
               json.dumps({"text": text, "as_of": pulse.get("as_of"), "label": pulse["regime"]["label"]}))
    return {"text": text, "usage": usage}


def latest_market_narrative(mock=False):
    """(started_at, text, as_of) of the last AI market read, or (None, None, None)."""
    row = db.connect().execute(
        "SELECT started_at, raw_output FROM runs WHERE agent='market_read' AND mock=? ORDER BY id DESC LIMIT 1",
        (int(mock),)).fetchone()
    if not row:
        return None, None, None
    raw = json.loads(row["raw_output"])
    return row["started_at"], raw.get("text"), raw.get("as_of")


def latest_market_view(mock=False):
    row = db.connect().execute(
        "SELECT started_at, raw_output FROM runs WHERE agent='research' AND mock=? ORDER BY id DESC LIMIT 1",
        (int(mock),)).fetchone()
    if not row:
        return None, None
    try:
        view = json.loads(row["raw_output"]).get("market_view")
    except (json.JSONDecodeError, AttributeError):   # runs logged before this field existed
        view = None
    return row["started_at"], view


# --------------------------------------------------------------------------
# Risk
# --------------------------------------------------------------------------
def run_risk(mock=False, portfolio_override=None):
    require_keys(mock)
    conn = db.connect()
    rules = risk.load_rules()
    ideas = [dict(r) for r in db.pending_ideas(conn, "pending_risk", mock)]
    port = portfolio_override or pf.get_portfolio(mock=mock)
    tickers = sorted({i["ticker"] for i in ideas} | set(port.positions))
    out = {"portfolio": port, "rules": rules, "decisions": [], "stop_sells": []}
    if not tickers:
        return out

    snapshot, _, _ = market_data.get_market_snapshot(tickers, mock=mock)
    decisions, stop_sells = risk.review(ideas, snapshot, port, rules)
    run_id = db.log_run(conn, "risk", None, mock, {},
                        json.dumps({"rules": rules, "equity": port.equity, "cash": port.cash,
                                    "decisions": decisions, "stop_loss": stop_sells}))
    for d in decisions:
        conn.execute(
            "UPDATE ideas SET status=?, risk_note=?, qty=?, target_pct=?, risk_price=?, risk_run_id=? WHERE id=?",
            (d["status"], d["note"], d["qty"], d["target_pct"], d["price"], run_id, d["idea_id"]))
    for s in stop_sells:
        conn.execute(
            "INSERT INTO ideas (run_id, created_at, ticker, action, conviction, entry_price, thesis, evidence, risks, "
            "status, source, risk_note, qty, target_pct, risk_price, risk_run_id) "
            "VALUES (?, ?, ?, 'SELL', 5, ?, ?, '[]', '', 'pending_approval', 'stop_loss', ?, ?, 0, ?, ?)",
            (run_id, db.now_utc(), s["ticker"], s["price"], "Stop-loss rule triggered.",
             s["note"], s["qty"], s["price"], run_id))
    conn.commit()
    by_id = {i["id"]: i for i in ideas}
    out["decisions"] = [{**d, **{k: by_id[d["idea_id"]][k] for k in ("ticker", "action", "conviction")}}
                        for d in decisions]
    out["stop_sells"] = stop_sells
    return out


# --------------------------------------------------------------------------
# Your decisions
# --------------------------------------------------------------------------
def ideas_with_status(status, mock=False):
    return [dict(r) for r in db.pending_ideas(db.connect(), status, mock)]


def decide(idea_id, approve, note=""):
    conn = db.connect()
    conn.execute("UPDATE ideas SET status=?, decided_at=?, decision_note=? WHERE id=? AND status='pending_approval'",
                 ("approved" if approve else "rejected", db.now_utc(), note, idea_id))
    conn.commit()


# --------------------------------------------------------------------------
# Execution
# --------------------------------------------------------------------------
def market_clock(mock=False):
    require_keys(mock)
    return execution.market_clock(mock)


def execute_approved(mock=False):
    """Send every approved trade. Returns list of (idea, ok, message)."""
    require_keys(mock)
    conn = db.connect()
    results = []
    for r in ideas_with_status("approved", mock):
        try:
            res = execution.submit(r, mock)
            conn.execute("UPDATE ideas SET status='submitted', order_id=?, order_status=?, submitted_at=? WHERE id=?",
                         (res["order_id"], res["order_status"], db.now_utc(), r["id"]))
            results.append((r, True, res["order_status"]))
        except Exception as e:  # one bad order should not stop the others
            conn.execute("UPDATE ideas SET status='failed', order_status=? WHERE id=?", (f"error: {e}"[:300], r["id"]))
            results.append((r, False, str(e)))
        conn.commit()
    return results


def sync_orders(mock=False):
    """Check submitted orders. Returns list of (idea, state, detail)."""
    require_keys(mock)
    conn = db.connect()
    results = []
    for r in ideas_with_status("submitted", mock):
        res = execution.check(r, mock)
        st = res["order_status"]
        if st == "filled":
            conn.execute("UPDATE ideas SET status='executed', order_status=?, fill_price=?, filled_at=? WHERE id=?",
                         (st, res["fill_price"], res["filled_at"] or db.now_utc(), r["id"]))
            slip = (res["fill_price"] / r["risk_price"] - 1) * 100 if r["risk_price"] else 0
            results.append((r, "filled", f"@ ${res['fill_price']:,.2f} ({slip:+.2f}% vs planned ${r['risk_price']:,.2f})"))
        elif st in execution.FINAL_FAIL:
            conn.execute("UPDATE ideas SET status='failed', order_status=? WHERE id=?", (st, r["id"]))
            results.append((r, "failed", f"order {st}"))
        else:
            conn.execute("UPDATE ideas SET order_status=? WHERE id=?", (st, r["id"]))
            results.append((r, "waiting", f"{st} (filled {res['filled_qty']:g}/{r['qty']})"))
    conn.commit()
    return results


# --------------------------------------------------------------------------
# Portfolio & performance
# --------------------------------------------------------------------------
def get_portfolio(mock=False):
    require_keys(mock)
    return pf.get_portfolio(mock=mock)


def run_performance(mock=False, save=True, equity_start=None):
    """equity_start (date): fetch the account's equity from then on (the public track record); default 3 months."""
    require_keys(mock)
    conn = db.connect()
    ideas = [dict(r) for r in conn.execute(
        "SELECT i.* FROM ideas i JOIN runs r ON r.id = i.run_id WHERE r.mock = ? ORDER BY i.id", (int(mock),))]
    port = pf.get_portfolio(mock=mock)
    oldest = min([i["created_at"][:10] for i in ideas] + ([str(equity_start)[:10]] if equity_start else []),
                 default=db.now_utc()[:10])
    bars = performance.load_bars({i["ticker"] for i in ideas} | set(port.positions), oldest, mock=mock)
    equity = performance.equity_history(mock=mock, start=equity_start)
    firm, spy = performance.firm_vs_spy(equity, bars)
    scores = performance.score_ideas(ideas, bars)
    card = performance.scorecard(scores)
    slip = scores["slippage_%"].dropna() if "slippage_%" in scores else pd.Series(dtype=float)

    # Both curves rebased to 100 for a like-for-like chart
    curve = pd.DataFrame()
    if len(equity) >= 2:
        spy_s = bars[bars["symbol"] == "SPY"].set_index("timestamp")["close"]
        spy_s.index = spy_s.index.normalize()
        eq = equity.copy()
        eq.index = eq.index.normalize()
        curve = pd.concat({"Firm": eq, "SPY": spy_s}, axis=1).dropna()
        if not curve.empty:
            curve = curve / curve.iloc[0] * 100

    out = {"portfolio": port, "equity": equity, "firm": firm, "spy": spy, "scores": scores,
           "scorecard": card, "slippage": slip, "curve": curve,
           "closes": {s: g.set_index("timestamp")["close"] for s, g in bars.groupby("symbol")}}
    if save:
        save_idea_scores(scores)
        save_idea_outcomes(performance.horizon_outcomes(ideas, bars))
        refresh_tickers({i["ticker"] for i in ideas}, mock)
        out_dir = config.BASE_DIR / "reports"
        out_dir.mkdir(exist_ok=True)
        stamp = db.now_utc()[:10]
        scores.to_csv(out_dir / f"idea_scores_{stamp}.csv", index=False)
        if len(equity):
            equity.rename("equity").to_csv(out_dir / "equity_curve.csv", index_label="date")
        db.log_run(conn, "performance", None, mock, {},
                   json.dumps({"firm": firm, "spy": spy,
                               "scorecard": card.reset_index().to_dict("records") if not card.empty else []},
                              default=str))
        out["saved"] = [f"reports/idea_scores_{stamp}.csv", "reports/equity_curve.csv"]
    return out


def save_idea_scores(scores):
    """Store the latest scoring of each idea (so returns can be analysed in SQL: Ask your data, Power BI)."""
    if scores is None or scores.empty:
        return 0
    conn = db.connect()
    now = db.now_utc()
    rows = []
    for r in scores.to_dict("records"):
        ret = r.get("ret_%")
        if ret is None or ret != ret:   # not scored yet (NaN)
            continue
        rows.append((int(r["id"]), now, int(r.get("days_held") or 0), float(ret), float(r["spy_%"]),
                     float(r["alpha_%"]), int(bool(r["beat_spy"]))))
    conn.executemany("INSERT INTO idea_scores (idea_id, scored_at, days_held, ret_pct, spy_pct, alpha_pct, beat_spy) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(idea_id) DO UPDATE SET scored_at=excluded.scored_at, "
                     "days_held=excluded.days_held, ret_pct=excluded.ret_pct, spy_pct=excluded.spy_pct, "
                     "alpha_pct=excluded.alpha_pct, beat_spy=excluded.beat_spy", rows)
    conn.commit()
    return len(rows)


OUTCOME_COLS = ["entry_date", "pre5_pct"] + [f"{k}_{h}" for h in performance.HORIZONS for k in ("ret", "spy", "alpha")]


def save_idea_outcomes(out):
    """Store fixed-horizon results (5/20/60 trading days) per idea, for the Insights page. NULL = too young."""
    if out is None or out.empty:
        return 0
    conn = db.connect()
    now = db.now_utc()
    rows = []
    for r in out.to_dict("records"):
        vals = [None if (v is None or (isinstance(v, float) and v != v)) else v for v in (r.get(c) for c in OUTCOME_COLS)]
        rows.append((int(r["idea_id"]), now, *vals))
    cols = ", ".join(OUTCOME_COLS)
    upd = ", ".join(f"{c}=excluded.{c}" for c in ["scored_at"] + OUTCOME_COLS)
    conn.executemany(f"INSERT INTO idea_outcomes (idea_id, scored_at, {cols}) VALUES ({', '.join('?' * (len(OUTCOME_COLS) + 2))}) "
                     f"ON CONFLICT(idea_id) DO UPDATE SET {upd}", rows)
    conn.commit()
    return len(rows)


def compute_outcomes(mock=False):
    """Fetch prices and (re)compute the 5/20/60-day outcome of every idea in this mode. Plain code, no AI."""
    require_keys(mock)
    conn = db.connect()
    ideas = [dict(r) for r in conn.execute(
        "SELECT i.* FROM ideas i JOIN runs r ON r.id = i.run_id WHERE r.mock = ? ORDER BY i.id", (int(mock),))]
    if not ideas:
        return 0
    oldest = min(i["created_at"][:10] for i in ideas)
    bars = performance.load_bars({i["ticker"] for i in ideas}, (pd.Timestamp(oldest) - pd.Timedelta(days=14)).date(),
                                 mock=mock)
    return save_idea_outcomes(performance.horizon_outcomes(ideas, bars))


def insights_data(mock=False, demo=None):
    """One row per idea with its decision fields and stored outcomes. demo=True (default in mock mode) returns the
    labelled synthetic history instead, never written to firm.db."""
    from analytics import demo as demo_data

    if demo if demo is not None else mock:
        return demo_data.history(), demo_data.EQUITY
    q = ("SELECT i.id AS idea_id, i.created_at, i.ticker, i.action, i.conviction, COALESCE(i.source, 'research') AS source, "
         "i.status, i.decision_note, i.decided_at, COALESCE(i.override_rules, 0) AS override_rules, i.req_qty, i.req_value, "
         "i.req_pct, i.entry_price, i.risk_price, i.fill_price, i.filled_at, i.qty, "
         "CASE WHEN json_valid(rr.raw_output) THEN json_extract(rr.raw_output, '$.equity') END AS equity_at_idea, "
         "o.scored_at AS outcomes_at, " + ", ".join(f"o.{c}" for c in OUTCOME_COLS) + " "
         "FROM ideas i JOIN runs r ON r.id = i.run_id LEFT JOIN runs rr ON rr.id = i.risk_run_id "
         "LEFT JOIN idea_outcomes o ON o.idea_id = i.id WHERE r.mock = ? ORDER BY i.id")
    df = pd.read_sql_query(q, db.connect(), params=(int(mock),))
    df["data_label"] = "paper trading data" if not mock else "mock data"
    equity = None
    need = (df["source"] == "manual") & df["req_pct"].isna() & (df["req_value"].notna() | df["req_qty"].notna()) \
        & df["equity_at_idea"].isna()
    if need.any():      # only then: sizing needs today's equity as a fallback
        try:
            equity = pf.get_portfolio(mock=mock).equity
        except Exception:
            pass
    return df, equity


def insights(mock=False, demo=None):
    """Calibration (is the AI's conviction meaningful?) and the decision coach (my habits), at every horizon."""
    from analytics import calibration as cal
    from analytics import coach

    df, equity = insights_data(mock, demo)
    calib = cal.calibrate(df, performance.HORIZONS)
    coach_out = {}
    for h in performance.HORIZONS:
        f = coach.findings(df, h, equity)
        coach_out[h] = {"findings": f, "tips": coach.tips(f, calib[h])}
    is_demo = bool(demo if demo is not None else mock)
    stamp = df["outcomes_at"].dropna().max() if "outcomes_at" in df and df["outcomes_at"].notna().any() else None
    return {"demo": is_demo, "label": df["data_label"].iloc[0] if len(df) else ("SYNTHETIC DEMO DATA" if is_demo else
                                                                                  "paper trading data"),
            "n_ideas": len(df), "n_with_outcomes": int(df["alpha_5"].notna().sum()) if "alpha_5" in df else 0,
            "outcomes_at": stamp, "calibration": calib, "coach": coach_out, "horizons": performance.HORIZONS}


def insights_table(ins):
    """Calibration and coach results in one long table (for CSV / Power BI)."""
    label, rows = ins["label"], []
    for h, by_src in ins["calibration"].items():
        for src, res in by_src.items():
            s = res["summary"]
            for metric in ("hit_rate_%", "implied_%", "rho", "p", "brier", "skill"):
                rows.append({"section": "calibration", "source": src, "horizon_days": h, "conviction": "all",
                             "metric": metric, "value": s.get(metric), "n": s["n"], "ci_low": None, "ci_high": None,
                             "finding": s["verdict"] if metric == "hit_rate_%" else None})
            for lv in res["levels"].to_dict("records"):
                rows.append({"section": "calibration", "source": src, "horizon_days": h, "conviction": lv["conviction"],
                             "metric": "hit_rate_%", "value": lv["hit_rate_%"], "n": lv["n"],
                             "ci_low": lv["hit_lo_%"], "ci_high": lv["hit_hi_%"], "finding": None})
                rows.append({"section": "calibration", "source": src, "horizon_days": h, "conviction": lv["conviction"],
                             "metric": "avg_alpha_%", "value": lv["avg_alpha_%"], "n": lv["n"],
                             "ci_low": lv["alpha_lo_%"], "ci_high": lv["alpha_hi_%"], "finding": None})
    for h, c in ins["coach"].items():
        for f in c["findings"]:
            lo, hi = f["ci"]
            rows.append({"section": "coach", "source": f["title"], "horizon_days": h, "conviction": "all",
                         "metric": f["key"], "value": f["value"], "n": f["n"], "ci_low": lo, "ci_high": hi,
                         "finding": f"[{f['confidence']} confidence] {f['finding']}"})
        for t in c["tips"]:
            rows.append({"section": "coach_tip", "source": t["key"], "horizon_days": h, "conviction": "all",
                         "metric": "tip", "value": None, "n": t["n"], "ci_low": None, "ci_high": None,
                         "finding": t["tip"]})
    df = pd.DataFrame(rows)
    df["data_label"] = label
    return df


def export_insights(ins):
    """Write reports/insights_<date>.csv. Returns the path."""
    out_dir = config.BASE_DIR / "reports"
    out_dir.mkdir(exist_ok=True)
    path = out_dir / f"insights_{'demo_' if ins['demo'] else ''}{db.now_utc()[:10]}.csv"
    insights_table(ins).to_csv(path, index=False)
    return path


def track_record_inputs(mock=False, demo=False):
    """Raw inputs for the public track record (publish/track_record.py does the allow-listing and formatting).
    Mock data is refused unless demo=True, so a fake track record can't be published by accident."""
    from publish.track_record import PublishRefused

    if mock and not demo:
        raise PublishRefused("Refusing to publish mock data. Use --demo for a watermarked DEMO build, "
                             "or run without --mock to publish your paper-trading record.")
    if demo:   # a full synthetic history (labelled DEMO everywhere), never real or mock firm.db rows
        from analytics import demo as demo_data

        return demo_data.track_record_inputs()
    use_mock = bool(mock)
    conn = db.connect()
    ideas = [dict(r) for r in conn.execute(
        "SELECT i.id, i.created_at, i.ticker, i.action, i.conviction, COALESCE(i.source, 'research') AS source, "
        "i.status, i.thesis, i.decision_note, i.qty, i.target_pct, i.risk_price, i.fill_price, i.filled_at, "
        "CASE WHEN json_valid(rr.raw_output) THEN json_extract(rr.raw_output, '$.equity') END AS equity_at_idea "
        "FROM ideas i JOIN runs r ON r.id = i.run_id LEFT JOIN runs rr ON rr.id = i.risk_run_id "
        "WHERE r.mock = ? ORDER BY i.id", (int(use_mock),))]
    fills = sorted(i["filled_at"] for i in ideas if i["status"] == "executed" and i["filled_at"])
    since = (fills[0] if fills else min((i["created_at"] for i in ideas), default=db.now_utc()))[:10]
    perf = run_performance(use_mock, save=False, equity_start=since)
    try:
        calib = insights(use_mock, demo=use_mock)["calibration"][20]["All AI"]["summary"]
    except Exception:   # the headline is a bonus
        calib = None
    return {"demo": bool(demo), "since": since, "ideas": ideas, "perf": perf, "calibration": calib,
            "rules": risk.load_rules()}


def publish_track_record(mock=False, demo=False, out_dir=None):
    """Build docs/track-record (index.html, data.json, share.png, weekly_post.md). Returns the build summary."""
    from publish import track_record

    return track_record.build(track_record_inputs(mock, demo), out_dir or track_record.OUT_DIR,
                              show_notes=config.PUBLISH_SHOW_NOTES, repo_url=config.PUBLISH_REPO_URL)


def refresh_tickers(tickers=None, mock=False, max_age_days=7):
    """Fill the tickers table (name, sector, industry) from company profiles. Mock mode only adds missing tickers
    and never overwrites real data. Returns the number of tickers updated."""
    from datetime import datetime, timedelta, timezone

    import company_data

    conn = db.connect()
    if tickers is None:
        tickers = {r[0] for r in conn.execute("SELECT DISTINCT ticker FROM ideas")} | set(config.watchlist())
    cutoff = (datetime.now(timezone.utc) - timedelta(days=max_age_days)).isoformat(timespec="seconds")
    have = {r["ticker"]: r["updated_at"] for r in conn.execute("SELECT ticker, updated_at FROM tickers")}
    todo = [t for t in sorted(tickers) if t not in have or (not mock and (have[t] or "") < cutoff)]
    n = 0
    for t in todo:
        try:
            p = company_data.get_profile(t, mock)
        except Exception:
            p = None
        if not p:
            continue
        conn.execute("INSERT INTO tickers (ticker, name, sector, industry, updated_at) VALUES (?, ?, ?, ?, ?) "
                     "ON CONFLICT(ticker) DO UPDATE SET name=excluded.name, sector=excluded.sector, "
                     "industry=excluded.industry, updated_at=excluded.updated_at",
                     (t, p.get("name"), p.get("sector"), p.get("industry"), db.now_utc()))
        n += 1
    conn.commit()
    return n


def ask_data(question, mock=False):
    """'Ask your data': plain-English question -> read-only SQL over firm.db -> {sql, rows, chart, explanation}."""
    from analytics import ask

    if not mock and not config.ANTHROPIC_API_KEY:
        raise MissingKeys("Missing in .env: ANTHROPIC_API_KEY. Needed for 'Ask your data' (or use mock mode).")
    r = ask.ask(question, mock=mock)
    u = r["usage"] or {}
    # logged like every agent run, so its cost shows in AI spend (v_ai_costs, agent = 'ask')
    db.log_run(db.connect(), "ask", None if mock else u.get("model"), mock, u,
               json.dumps({"question": question, "sql": r["sql"], "answerable": r["answerable"], "error": r["error"],
                           "rows": len(r["rows"]), "repaired": r.get("repaired"), "usage": u}, default=str))
    return r


def save_ask_feedback(question, sql, rating):
    conn = db.connect()
    conn.execute("INSERT INTO ask_feedback (created_at, question, sql, rating) VALUES (?, ?, ?, ?)",
                 (db.now_utc(), question, sql, 1 if rating > 0 else -1))
    conn.commit()


def ask_feedback_summary():
    row = db.connect().execute("SELECT COUNT(*), SUM(rating = 1) FROM ask_feedback").fetchone()
    return {"answers_rated": row[0] or 0, "thumbs_up": row[1] or 0}


def ideas_log(mock=False, limit=500):
    return pd.read_sql_query(
        "SELECT i.id, i.created_at, i.ticker, i.action, i.conviction, i.status, i.qty, i.risk_price, "
        "i.fill_price, i.source, i.thesis, i.risk_note, i.decision_note FROM ideas i "
        "JOIN runs r ON r.id = i.run_id WHERE r.mock = ? ORDER BY i.id DESC LIMIT ?",
        db.connect(), params=(int(mock), limit))


# --------------------------------------------------------------------------
# Morning Brief
# --------------------------------------------------------------------------
NEAR_STOP_PCT = 3.0      # a position this close to its stop-loss needs attention
EARNINGS_SOON_DAYS = 7


def equity_history(mock=False):
    return performance.equity_history(mock=mock)


def upcoming_earnings(tickers, mock=False):
    """{ticker: next_earnings dict} for tickers with a known date (parallel yfinance lookups)."""
    from concurrent.futures import ThreadPoolExecutor

    import research_data

    tickers = sorted(set(t.upper() for t in tickers))
    if not tickers:
        return {}
    with ThreadPoolExecutor(max_workers=min(8, len(tickers))) as pool:
        found = dict(zip(tickers, pool.map(lambda t: research_data.next_earnings(t, mock), tickers)))
    return {t: e for t, e in found.items() if e}


def attention_items(waiting, positions, stop_loss_pct, earnings, failed, held=(), near_stop_pct=NEAR_STOP_PCT,
                    earnings_days=EARNINGS_SOON_DAYS):
    """What needs the PM today (pure, no I/O). Most urgent first.
    waiting: ideas pending approval · positions: [{ticker, unrealized_pl_pct}] · earnings: {ticker: {days_until,...}}
    failed: failed ideas/orders · held: tickers the firm holds (marks earnings on holdings)."""
    items = []
    if waiting:
        items.append({"kind": "approval", "level": "warn", "ticker": None, "count": len(waiting),
                      "text": f"{len(waiting)} trade{'s' if len(waiting) != 1 else ''} waiting for your approval"})
    for p in positions:
        room = p["unrealized_pl_pct"] + stop_loss_pct   # % the price can still fall before the stop
        if room <= near_stop_pct:
            items.append({"kind": "near_stop", "level": "down", "ticker": p["ticker"], "room": round(room, 2),
                          "text": (f"{p['ticker']} is {room:.1f}% above its stop-loss" if room > 0 else
                                   f"{p['ticker']} is through its stop-loss ({p['unrealized_pl_pct']:+.1f}%)")})
    for f in failed:
        items.append({"kind": "failed", "level": "down", "ticker": f.get("ticker"),
                      "text": f"Order failed: {f.get('action', '')} {f.get('qty') or ''} {f.get('ticker', '')} "
                              f"({f.get('order_status') or 'failed'})".replace("  ", " ")})
    held = set(held)
    for t, e in sorted(earnings.items(), key=lambda kv: (kv[1].get("days_until") is None, kv[1].get("days_until"))):
        d = e.get("days_until")
        if d is not None and 0 <= d <= earnings_days:
            when = "today" if d == 0 else "tomorrow" if d == 1 else f"in {d} days"
            items.append({"kind": "earnings", "level": "info", "ticker": t, "days": d, "held": t in held,
                          "text": f"{t} reports earnings {when} ({e['next_date']})"
                                  + (" · you hold it" if t in held else "")})
    return items


def failed_orders(mock=False, days=7):
    from datetime import datetime, timedelta, timezone

    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    return [i for i in ideas_with_status("failed", mock) if (i.get("submitted_at") or i.get("created_at") or "") >= since]


def latest_report_excerpt(max_lines=4):
    """(file name, first lines) of the newest daily report, or (None, None)."""
    daily = [p for p in list_reports() if p.name.startswith("daily_")]
    if not daily:
        return None, None
    lines = [ln.strip() for ln in daily[0].read_text(encoding="utf-8").splitlines()
             if ln.strip() and not ln.startswith("#")]
    return daily[0].name, lines[:max_lines]


def ai_spend(mock=False, month=None):
    """Estimated AI spend for a month ('YYYY-MM', default this month, UTC). Debates store their own
    per-step cost (they mix models); other runs are priced from config.MODEL_PRICES."""
    month = month or db.now_utc()[:7]
    rows = db.connect().execute(
        "SELECT agent, model, input_tokens, output_tokens, raw_output FROM runs "
        "WHERE mock=? AND substr(started_at, 1, 7)=? AND COALESCE(input_tokens, 0) > 0", (int(mock), month)).fetchall()
    total, by_agent = 0.0, {}
    for r in rows:
        cost = None
        if r["agent"] in ("debate", "tournament"):
            try:
                cost = (json.loads(r["raw_output"]).get("usage") or {}).get("cost")
            except (json.JSONDecodeError, TypeError):
                cost = None
        if cost is None:
            cost = config.estimate_cost(r["model"] or config.RESEARCH_MODEL, r["input_tokens"], r["output_tokens"])
        total += cost
        by_agent[r["agent"]] = by_agent.get(r["agent"], 0) + cost
    return {"month": month, "total": round(total, 4), "runs": len(rows),
            "by_agent": {k: round(v, 4) for k, v in sorted(by_agent.items(), key=lambda kv: -kv[1])}}


# --------------------------------------------------------------------------
# Learning space: "Explain this simply" and the AI tutor (Haiku; education only)
# --------------------------------------------------------------------------
def _explain_key(tile, facts):
    import hashlib

    return hashlib.sha256(json.dumps({"tile": tile, "facts": facts}, sort_keys=True, default=str)
                          .encode()).hexdigest()[:24]


def explain(tile, facts, terms=(), mock=False):
    """Plain-English explanation of one tile. Cached by tile + data (same numbers -> no new AI call).
    Returns {text, usage, cached}."""
    import learn
    from agents import explainer

    key = _explain_key(tile, facts)
    conn = db.connect()
    row = conn.execute("SELECT raw_output FROM runs WHERE agent='explain' AND mock=? "
                       "AND json_extract(raw_output, '$.key') = ? ORDER BY id DESC LIMIT 1", (int(mock), key)).fetchone()
    if row:
        raw = json.loads(row["raw_output"])
        return {"text": raw["text"], "usage": raw.get("usage") or {}, "cached": True}
    if not mock and not config.ANTHROPIC_API_KEY:
        raise MissingKeys("Missing in .env: ANTHROPIC_API_KEY. Needed for 'Explain this'.")
    glossary = learn.load_glossary()
    entries = [glossary[t] for t in terms if t in glossary]
    text, usage = explainer.explain(tile, facts, entries, mock)
    good = bool(text) and usage.get("stop_reason") not in ("refusal", "max_tokens")
    if not text:
        text = "Sorry, no explanation came back this time. Please try again in a moment."
    elif usage.get("stop_reason") == "max_tokens":
        text += "\n\n_(Explanation cut short.)_"
    # Always logged (so the cost counts), but only a complete answer is cached for reuse.
    db.log_run(conn, "explain", None if mock else config.REPORT_MODEL, mock, usage,
               json.dumps({"key": key if good else None, "tile": tile, "facts": facts, "terms": list(terms),
                           "text": text, "usage": usage}, default=str))
    return {"text": text, "usage": usage, "cached": False}


_TUTOR = {}


def _tutor_index():
    """Built once per change to the lesson/glossary files (cheap: pure Python, no network)."""
    import learn
    from agents import tutor

    files = sorted(learn.LESSONS_DIR.glob("*.md")) + [learn.LEARN_DIR / "glossary.json"]
    sig = tuple((p.name, p.stat().st_mtime) for p in files if p.exists())
    if _TUTOR.get("sig") != sig:
        lessons = learn.load_lessons()
        _TUTOR.update(sig=sig, index=tutor.Index(tutor.build_corpus(lessons, learn.load_glossary())),
                      lessons=learn.lesson_map(lessons))
    return _TUTOR["index"], _TUTOR["lessons"]


def tutor_answer(question, history=None, page_context=None, mock=False):
    """Grounded tutor answer. Returns {text, usage, sources, lesson_id}."""
    from agents import tutor

    if not (question or "").strip():
        raise ValueError("Type a question first.")
    if not mock and not config.ANTHROPIC_API_KEY:
        raise MissingKeys("Missing in .env: ANTHROPIC_API_KEY. Needed for the tutor.")
    index, lessons = _tutor_index()
    out = tutor.answer(question.strip(), history or [], index, lessons, page_context, mock)
    db.log_run(db.connect(), "tutor", None if mock else config.REPORT_MODEL, mock, out["usage"],
               json.dumps({"question": question, "text": out["text"], "sources": out["sources"],
                           "lesson_id": out["lesson_id"], "usage": out["usage"]}, default=str))
    return out


# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------
def save_rules(new_rules):
    with open(risk.RULES_PATH, encoding="utf-8") as f:
        current = json.load(f)
    current.update(new_rules)
    with open(risk.RULES_PATH, "w", encoding="utf-8") as f:
        json.dump(current, f, indent=2)


# --------------------------------------------------------------------------
# Analyst (deep dive on one ticker)
# --------------------------------------------------------------------------
def run_analyst(ticker, context="", mock=False):
    from agents import analyst

    require_keys(mock)
    r = analyst.run(ticker, context, mock)
    conn = db.connect()
    run_id = db.log_run(conn, "analyst", None if mock else config.agent_model("analyst"), mock, r["usage"], json.dumps({
        "ticker": r["ticker"], "as_of": r["as_of"], "note": r["note"], "proposal": r["proposal"],
        "observations": r["observations"], "fact_sheet": r["fact_sheet"], "context": context,
        "last_close": r["data"]["stock"]["last_close"]}))
    _freeze_sheet(r, mock, run_id)
    return {**r, "run_id": run_id}


def _freeze_sheet(r, mock, run_id):
    from agents import analyst
    from analytics import frozen

    freeze_input(frozen.analyst_payload(r["ticker"], r["as_of"], r["fact_sheet"],
                                        (r["data"].get("regime") or {}).get("summary"),
                                        analyst.earnings_soon(r["data"])), mock, run_id)


# --------------------------------------------------------------------------
# Demo data (mock mode): every page looks full, for the live demo and screenshots
# --------------------------------------------------------------------------
# --------------------------------------------------------------------------
# Daily pick: research docs -> playbook -> one ticker a day -> analysis -> Telegram / email
# --------------------------------------------------------------------------
def learn_playbook():
    """Read research_docs/ (or the SAMPLE notes) and save the playbook of common, checkable patterns. Free, no AI.
    Pattern on/off choices from the previous playbook are kept."""
    from agents import playbook as pbk

    docs, skipped = pbk.load_docs()
    new = pbk.extract_playbook(docs)
    new["fingerprint"] = pbk.fingerprint(docs)
    old = pbk.load()
    if pbk.LOAD_ERROR:   # a bad hand edit: the file was moved aside, say so once
        new["notice"], pbk.LOAD_ERROR = pbk.LOAD_ERROR, None
    off = {p["id"] for p in (old or {}).get("patterns", []) if not p.get("enabled", True)}
    for p in new["patterns"]:
        p["enabled"] = p["id"] not in off
    saved = pbk.save(new, learned_at=db.now_utc())
    return {**saved, "skipped": skipped}


MIN_ACTIVE_PATTERNS = 2   # fewer switched-on patterns make the fit score meaningless (0% or 100%)
PLAYBOOK_AI_CAP = 1.00   # US$: a refinement estimated above this is refused (raise it with max_cost)


def playbook_ai_estimate():
    from agents import playbook as pbk
    from agents import playbook_ai

    docs, _ = pbk.load_docs()
    return {**playbook_ai.estimate(docs), "docs": len(docs)}


def learn_playbook_ai(mock=False, max_cost=PLAYBOOK_AI_CAP, call=None):
    """Claude reads the research and proposes the playbook; code keeps only what it can verify (signals from the
    catalogue, word-for-word quotes, thresholds in range). Mock = the free code extraction. Logged as a run."""
    from agents import playbook as pbk
    from agents import playbook_ai

    docs, skipped = pbk.load_docs()
    est = playbook_ai.estimate(docs)
    if not mock:
        require_keys(mock)
        if est["cost"] > max_cost:
            raise ValueError(f"Estimated US${est['cost']:.2f} is above the US${max_cost:.2f} cap. "
                             "Remove some documents or raise the cap.")
    try:
        new, report, usage = playbook_ai.refine(docs, mock, call)
    except Exception as e:   # F7: a bad AI reply still costs money: log the run before giving up
        db.log_run(db.connect(), "playbook", None if mock else config.agent_model("research"), mock, {},
                   json.dumps({"error": f"{type(e).__name__}: {e}"[:300], "usage": {"cost": est["cost"]}}))
        raise ValueError(f"The AI's answer could not be used ({type(e).__name__}). Nothing was changed.") from e
    new["fingerprint"] = pbk.fingerprint(docs)
    old = pbk.load()
    off = {p["id"] for p in (old or {}).get("patterns", []) if not p.get("enabled", True)}
    for p in new["patterns"]:
        p["enabled"] = p["id"] not in off
    saved = pbk.save(new, learned_at=db.now_utc())
    cost = config.estimate_cost(usage.get("model"), usage.get("input_tokens"), usage.get("output_tokens")) if usage else 0
    db.log_run(db.connect(), "playbook", None if mock else usage.get("model"), mock, usage or {},
               json.dumps({"report": report, "patterns": len(new["patterns"]), "usage": {"cost": round(cost, 5)}}))
    return {**saved, "skipped": skipped, "report": report, "estimate": est, "cost": cost}


def get_playbook():
    """The saved playbook, re-learned (free, code) whenever the research documents changed since it was learned,
    so dropping your own files into research_docs/ is all it takes. Pattern on/off choices are kept."""
    from agents import playbook as pbk

    pb = pbk.load()
    docs, _ = pbk.load_docs()
    if not pb or pb.get("fingerprint") != pbk.fingerprint(docs):
        was_ai = bool(pb) and pb.get("method") == "ai"
        new = learn_playbook()
        if was_ai:   # the paid refinement was for the old documents: never drop it silently
            new["notice"] = ("Your research documents changed, so the playbook was learned again by code. The AI "
                             "refinement was for the old documents: run Refine with AI again if you want it.")
            new = {**pbk.save({k: v for k, v in new.items() if k != "skipped"}, learned_at=new.get("learned_at")),
                   "skipped": new.get("skipped", [])}
        return new
    return pb


def set_pattern(pattern_id, enabled):
    """The owner switches one playbook pattern on or off."""
    from agents import playbook as pbk

    pb = pbk.set_enabled(get_playbook(), pattern_id, enabled)
    return pbk.save(pb, learned_at=pb.get("learned_at"))


def _playbook_hash(pb):
    import hashlib

    from agents import playbook as pbk

    key = [(p["id"], str(p["threshold"]), p["weight"]) for p in pbk.active(pb)]
    return hashlib.sha256(json.dumps(key).encode()).hexdigest()[:12]


def local_date():
    """The owner's date (Perth): 'today' for one pick per day."""
    return pd.Timestamp.now(tz="Australia/Perth").strftime("%Y-%m-%d")


def _pick_universe():
    from agents import daily_pick as dp

    s = config.delivery_settings()
    if s["universe"]:
        return dp.universe([], {}, s["universe"])
    try:
        peers = json.loads((config.BASE_DIR / "peers.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        peers = {}
    return dp.universe(config.watchlist(), peers)


def _score_universe(tickers, patterns, mock, progress=None):
    """Score every ticker (in parallel; one ticker's data failing never stops the rest)."""
    from concurrent.futures import ThreadPoolExecutor

    from agents import analyst
    from agents import daily_pick as dp

    def one(t):
        try:
            d = analyst.gather(t, mock)
            s = dp.score(d, patterns)
            s["earnings_soon"] = dp.earnings_soon(d)
            s["last_close"] = (d.get("stock") or {}).get("last_close")
            s["as_of"] = str(d.get("as_of") or "")[:10] or None
            prof = ((d.get("fundamentals") or {}).get("profile")) or {}
            s["name"], s["sector"] = prof.get("name"), prof.get("sector")
            return s
        except Exception as e:
            return {"ticker": t, "score": 0.0, "coverage": 0.0, "n_matched": 0, "n_checked": 0, "rows": [],
                    "error": f"{type(e).__name__}: {e}"[:200]}

    out = []
    with ThreadPoolExecutor(max_workers=1 if mock else 6) as pool:
        for i, s in enumerate(pool.map(one, tickers), 1):
            out.append(s)
            if progress:
                progress(f"Scored {i}/{len(tickers)}: {s['ticker']}")
    return out


def todays_pick(mock=False, date=None):
    row = db.connect().execute("SELECT * FROM daily_picks WHERE pick_date=? AND mock=? ORDER BY id DESC LIMIT 1",
                               (date or local_date(), int(mock))).fetchone()
    return _pick_row(row) if row else None


def _pick_row(row):
    d = dict(row)
    d["payload"] = json.loads(d["payload"] or "{}")
    d["delivered"] = json.loads(d["delivered"] or "{}")
    return d


def pick_history(mock=False, limit=30):
    """Past picks, newest first, each with how it has done so far (from Performance's scoring of its idea:
    return and alpha vs SPY since the pick; None until the idea is at least a trading day old and scored)."""
    rows = db.connect().execute(
        "SELECT p.*, i.status AS idea_status, s.ret_pct, s.alpha_pct, s.days_held FROM daily_picks p "
        "LEFT JOIN ideas i ON i.id = p.idea_id LEFT JOIN idea_scores s ON s.idea_id = p.idea_id "
        "WHERE p.mock=? AND p.id = (SELECT MAX(q.id) FROM daily_picks q WHERE q.mock = p.mock AND q.pick_date = p.pick_date) "
        "ORDER BY p.pick_date DESC LIMIT ?", (int(mock), limit)).fetchall()
    return [_pick_row(r) for r in rows]   # one row per day: the latest run of that day (Pick again replaces it)


def run_daily_pick(mock=False, send=False, force=False, progress=None, transport=None, date=None):
    """Find today's ONE pick: score the universe against the playbook, write the full analysis, create a
    pending_risk idea if the Analyst proposes a BUY (it still needs Risk and your approval), compose the message and
    deliver it (outbox always; Telegram/email only when send=True, not mock, and set up).
    One pick per day: a second run the same day returns the first, unless force=True. Returns the daily_picks row."""
    import delivery
    from agents import daily_pick as dp
    from agents import debate
    from agents import playbook as pbk

    date = date or local_date()
    settings = config.delivery_settings()          # F5: read (and validate) before anything costs money
    existing = todays_pick(mock, date)
    if existing and not force:
        missing = [c for c in delivery.configured(settings) if c not in (existing["delivered"] or {}).get("sent", [])]
        if send and not mock and missing and existing["status"] != "skipped":
            send_pick(existing["id"], transport, channels=missing)    # F4: retry what didn't go out yet
            existing = todays_pick(mock, date)
        return {**existing, "reused": True}
    require_keys(mock)
    say = progress or (lambda m: None)
    pb = get_playbook()
    patterns = pbk.active(pb)
    if len(patterns) < MIN_ACTIVE_PATTERNS:   # F9: 0 patterns scores everyone 0%, 1 pattern makes every match 100%
        raise ValueError(f"Only {len(patterns)} playbook pattern(s) are switched on. The Daily pick needs at least "
                         f"{MIN_ACTIVE_PATTERNS}: switch more on in the Playbook tab (or `python main.py playbook`).")
    tickers = _pick_universe()
    say(f"Screening {len(tickers)} stocks against {len(patterns)} patterns from your research...")
    scored = _score_universe(tickers, patterns, mock, progress)
    failed = [s for s in scored if s.get("error")]
    if not scored or len(failed) * 2 > len(scored):
        # F2: a data outage is not "nothing fits your research". Nothing is saved or sent, so the next run retries.
        why = failed[0]["error"] if failed else "no stocks to screen"
        return {"id": None, "status": "failed", "reused": False, "ticker": None, "score": None, "delivered": None,
                "payload": {"date": date, "pick": None, "error": f"Market data unavailable for {len(failed)} of "
                            f"{len(scored)} stocks ({why}). Nothing was saved or sent; run again later.",
                            "ranked": []}}
    conn = db.connect()
    since = (pd.Timestamp(date) - pd.Timedelta(days=dp.COOLDOWN_DAYS)).strftime("%Y-%m-%d")
    recent = {r[0] for r in conn.execute("SELECT ticker FROM daily_picks WHERE mock=? AND status='picked' AND "
                                         "pick_date >= ? AND pick_date < ?", (int(mock), since, date))}
    pick, ranked = dp.choose(scored, recent)
    # F8: no new US session since the last pick (weekends, holidays): don't re-pick on the same closes
    market_day = max((s["as_of"] for s in scored if s.get("as_of")), default=None)
    last = conn.execute("SELECT payload FROM daily_picks WHERE mock=? AND pick_date < ? AND status != 'skipped' "
                        "ORDER BY pick_date DESC, id DESC LIMIT 1", (int(mock), date)).fetchone()
    last_day = json.loads(last[0] or "{}").get("market_day") if last else None
    skip_reason = None
    if market_day and last_day and market_day <= last_day and not force:
        skip_reason = f"No new US trading day since the last pick (market data as of {market_day})."
        pick = None
    result = {"date": date, "pick": pick, "market_day": market_day, "skip_reason": skip_reason,
              "playbook": {"hash": _playbook_hash(pb), "n": len(patterns), "docs": pb.get("docs", [])},
              "ranked": [{k: s.get(k) for k in ("ticker", "score", "n_matched", "n_checked", "coverage", "eligible",
                                                 "why_not", "error")} for s in ranked]}
    run_id = idea_id = None
    same = existing if (existing and pick and existing.get("ticker") == pick["ticker"]) else None
    if same:   # F1: picking again lands on the same stock: reuse its analysis and idea (no second call, no duplicate)
        prev = same["payload"]
        run_id, idea_id = same["analyst_run_id"], same["idea_id"]
        result.update({k: prev.get(k) for k in ("note", "proposal", "verdict", "as_of")})
    elif pick:
        say(f"Writing the full analysis of {pick['ticker']}...")
        fits = "; ".join(f"{r['label']} ({r['shown']})" for r in pick["rows"] if r["matched"])
        misses = "; ".join(f"{r['label']} ({r['shown']})" for r in pick["rows"] if r["matched"] is False) or "none"
        context = (f"The firm's Daily pick screener chose {pick['ticker']} because it fits {pick['n_matched']} of "
                   f"{pick['n_checked']} patterns from the portfolio manager's research playbook. Matched: {fits}. "
                   f"Not matched: {misses}. Check whether the fact sheet supports these, and say what could go wrong.")
        r = run_analyst(pick["ticker"], context, mock)
        run_id, prop = r["run_id"], r["proposal"]
        result.update({"note": r["note"], "proposal": prop, "verdict": debate.parse_verdict(r["note"]),
                       "as_of": r.get("as_of")})
        if prop.get("action") == "BUY":
            idea_id = conn.execute(
                "INSERT INTO ideas (run_id, created_at, ticker, action, conviction, entry_price, thesis, evidence, risks, "
                "status, source) VALUES (?, ?, ?, 'BUY', ?, ?, ?, ?, ?, 'pending_risk', 'playbook')",
                (run_id, db.now_utc(), pick["ticker"], int(prop.get("conviction") or 3), pick.get("last_close"),
                 prop.get("thesis") or f"Daily pick: fits {pick['n_matched']} research patterns.",
                 json.dumps(prop.get("evidence") or []), prop.get("risks") or "")).lastrowid
    result["idea_id"] = idea_id
    if existing and existing.get("idea_id") and not same:   # picking again onto another stock (or no stock)
        conn.execute("UPDATE ideas SET status='superseded' WHERE id=? AND status IN ('pending_risk', "
                     "'pending_approval')", (existing["idea_id"],))   # withdraws the earlier, unapproved idea
    status = "skipped" if skip_reason else ("picked" if pick else "no_pick")
    # F5: the day's row is written in the same transaction as its idea, BEFORE delivery, so nothing can leave an
    # idea without its row (and a re-run reuses the row instead of paying for another analysis)
    cur = conn.execute(
        "INSERT INTO daily_picks (created_at, pick_date, mock, status, ticker, score, n_matched, n_checked, playbook_hash, "
        "analyst_run_id, idea_id, delivered, payload) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', ?)",
        (db.now_utc(), date, int(mock), status, pick and pick["ticker"], pick and pick["score"],
         pick and pick["n_matched"], pick and pick["n_checked"], result["playbook"]["hash"], run_id, idea_id,
         json.dumps(result, default=str)))
    pick_id = cur.lastrowid
    conn.commit()
    try:
        message = dp.compose(result, settings["style"])
        result["message"] = {k: message[k] for k in ("subject", "telegram", "plain", "html")}
        delivered = deliver_message(message, send and not skip_reason, mock, transport, settings)
    except Exception as e:   # a delivery problem never loses the pick
        delivered = {"outbox": [], "sent": [], "errors": [f"message: {type(e).__name__}: {e}"[:300]], "skipped": None}
    conn.execute("UPDATE daily_picks SET delivered=?, payload=? WHERE id=?",
                 (json.dumps(delivered), json.dumps(result, default=str), pick_id))
    conn.commit()
    return _pick_row(conn.execute("SELECT * FROM daily_picks WHERE id=?", (pick_id,)).fetchone())


def deliver_message(message, send=False, mock=False, transport=None, settings=None, channels=None):
    import delivery

    return delivery.deliver(message, settings or config.delivery_settings(), send=send, mock=mock, transport=transport,
                            only=channels)


def send_pick(pick_id, transport=None, channels=None):
    """'Send now' for a stored pick (paper mode, channels set up), or only the channels named. Records what was sent."""
    from agents import daily_pick as dp

    conn = db.connect()
    row = conn.execute("SELECT * FROM daily_picks WHERE id=?", (pick_id,)).fetchone()
    if not row:
        raise ValueError(f"No daily pick #{pick_id}.")
    p = _pick_row(row)
    message = dp.compose(p["payload"], config.delivery_settings()["style"])
    out = deliver_message(message, send=True, mock=bool(p["mock"]), transport=transport, channels=channels)
    sent = sorted(set((p["delivered"] or {}).get("sent", [])) | set(out["sent"]))
    out = {**out, "sent": sent}
    conn.execute("UPDATE daily_picks SET delivered=? WHERE id=?", (json.dumps(out), pick_id))
    conn.commit()
    return out


def send_test(mock=False, transport=None):
    """Send a short 'connected' message to every channel set up in .env, to check the setup. Never in mock mode."""
    if mock:
        raise ValueError("Mock mode never sends anything. Switch mock mode off to test Telegram or email.")
    date = local_date()
    text = ("✅ <b>AI Trading Firm is connected.</b>\nYour Daily pick will arrive here each morning: one stock that fits "
            "your research, with the full analysis.\n<i>Paper trading only. Nothing trades without your approval.</i>")
    message = {"date": date, "ticker": "test", "subject": "AI Trading Firm: connection test",
               "telegram": text, "plain": "AI Trading Firm is connected. Your Daily pick will arrive here.\n",
               "html": "<p><b>AI Trading Firm is connected.</b> Your Daily pick will arrive here each morning.</p>",
               "note_md": ""}
    return deliver_message(message, send=True, mock=False, transport=transport)


def telegram_chat_ids(mock=False, fetch=None):
    """Who has messaged your Telegram bot: [{id, name, kind}], so you can copy your chat id into .env.
    Uses TELEGRAM_BOT_TOKEN from .env; the token is never printed. Mock: never calls Telegram."""
    import delivery

    if mock:
        raise ValueError("Mock mode never calls Telegram. Run it without --mock.")
    token = (config.delivery_settings().get("telegram") or {}).get("token")
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN is not set in .env yet (save the file after adding it).")
    try:
        updates = (fetch or delivery.telegram_updates)(token)
    except Exception as e:
        raise ValueError(delivery._scrub(f"Could not reach your bot: {e}", {"telegram": {"token": token}})) from None
    return delivery.chats_from_updates(updates)


def delivery_status():
    """Which channels are set up (names only, never the values)."""
    import delivery

    s = config.delivery_settings()
    return {"channels": delivery.configured(s), "auto_send": s["auto_send"], "style": s["style"]}


DEMO_QUESTIONS = ["Which sector made the most money?", "Do my rejections beat the AI's ideas?",
                  "How much have I spent on AI this month?", "Show my approvals and rejections by month"]


def demo_is_empty():
    """True when mock mode has no ideas yet (the app then offers 'Load demo data')."""
    row = db.connect().execute("SELECT COUNT(*) FROM ideas i JOIN runs r ON r.id = i.run_id WHERE r.mock = 1").fetchone()
    return row[0] == 0


def demo_reset():
    """Delete ALL mock-mode data (mock runs, their ideas, scores, outcomes, frozen inputs and mock tournaments).
    Paper-trading data (mock = 0) is never touched."""
    conn = db.connect()
    mock_ideas = "(SELECT i.id FROM ideas i JOIN runs r ON r.id = i.run_id WHERE r.mock = 1)"
    conn.execute(f"DELETE FROM idea_scores WHERE idea_id IN {mock_ideas}")
    conn.execute(f"DELETE FROM idea_outcomes WHERE idea_id IN {mock_ideas}")
    conn.execute(f"DELETE FROM ideas WHERE id IN {mock_ideas}")
    conn.execute("DELETE FROM note_comments WHERE run_id IN (SELECT id FROM runs WHERE mock = 1)")
    conn.execute("DELETE FROM runs WHERE mock = 1")
    conn.execute("DELETE FROM eval_inputs WHERE mock = 1")
    conn.execute("DELETE FROM tournament_outputs WHERE run_id IN (SELECT id FROM tournament_runs WHERE mock = 1)")
    conn.execute("DELETE FROM tournament_runs WHERE mock = 1")
    conn.execute("DELETE FROM daily_picks WHERE mock = 1")
    conn.commit()


def demo_seed(reset=False, progress=None):
    """Fill mock mode with ~6 months of labelled demo data: ideas, decisions, trades and notes (synthetic history),
    scores and 5/20/60-day outcomes, sectors, Analyst notes and a debate, daily + weekly reports, Ask-your-data
    questions and a mock Model-lab tournament. No AI, no keys, no cost. Returns a summary dict."""
    from analytics import demo, eval_sets

    def step(msg):
        if progress:
            progress(msg)

    if reset:
        step("Clearing old mock data...")
        demo_reset()
    elif not demo_is_empty():
        return {"seeded": False, "reason": "mock mode already has data (use reset=True to start again)"}
    step("Writing six months of synthetic ideas, decisions and trades...")
    n = demo.seed_ideas(db.connect())
    step("Scoring every idea against SPY...")
    run_performance(True)
    step("Writing Analyst notes and a debate...")
    for t in ("NVDA", "AAPL"):
        run_analyst(t, mock=True)
    run_debate("MSFT", mock=True)
    step("Running today's mock Research and Risk...")
    run_research(True)
    run_risk(True)
    step("Finding today's Daily pick from the research playbook...")
    run_daily_pick(True, force=True)
    step("Writing reports...")
    run_report("daily", True)
    run_report("weekly", True)
    step("Asking a few questions of the data...")
    for q in DEMO_QUESTIONS:
        try:
            ask_data(q, True)
        except Exception:   # a demo question that can't be answered is fine
            pass
    step("Running a mock Model-lab tournament...")
    if "demo" not in eval_sets.list_sets():
        eval_sets.save_set(eval_sets.demo_set())
    t = run_tournament("demo", mock=True, max_cost=5.0)
    step("Done.")
    return {"seeded": True, "ideas": n, "tournament_run": t["run_id"]}


# --------------------------------------------------------------------------
# Model lab: eval sets, tournaments, leaderboard, promote
# --------------------------------------------------------------------------
def eval_input_rows(kind, mock=False):
    rows = db.connect().execute("SELECT created_at, as_of, payload FROM eval_inputs WHERE kind=? AND mock=? ORDER BY id",
                                (kind, int(mock))).fetchall()
    return [{"created_at": r["created_at"], "as_of": r["as_of"], "payload": json.loads(r["payload"])} for r in rows]


def backfill_eval_inputs(mock=False):
    """Freeze the fact sheets of past Analyst and debate runs (they were logged in runs.raw_output). Returns how many
    new inputs were added. Research runs before this feature did not keep their snapshot, so they can't be backfilled."""
    from analytics import frozen

    conn = db.connect()
    before = conn.execute("SELECT COUNT(*) FROM eval_inputs").fetchone()[0]
    for r in conn.execute("SELECT id, raw_output FROM runs WHERE agent IN ('analyst', 'debate') AND mock=?",
                          (int(mock),)).fetchall():
        try:
            raw = json.loads(r["raw_output"])
        except (json.JSONDecodeError, TypeError):
            continue
        if not raw.get("fact_sheet") or raw.get("user_side"):
            continue
        m = re.search(r"MARKET CONTEXT[^\n]*", raw["fact_sheet"]) if raw.get("fact_sheet") else None
        p = frozen.analyst_payload(raw.get("ticker"), raw.get("as_of"), raw["fact_sheet"], m.group(0) if m else None)
        p["backfilled"] = True
        freeze_input(p, mock, r["id"])
    return conn.execute("SELECT COUNT(*) FROM eval_inputs").fetchone()[0] - before


def build_eval_set(name, n_research=10, n_analyst=6, mock=False):
    from analytics import eval_sets

    s = eval_sets.make_set(name, eval_input_rows("research", mock), eval_input_rows("analyst", mock),
                           n_research, n_analyst, mock)
    return s, eval_sets.save_set(s)


def tournament_contestants(only=None):
    from analytics import tournament as tn

    cs = tn.load_contestants()
    if only:
        wanted = {x.strip() for x in only.split(",")} if isinstance(only, str) else set(only)
        cs = [c for c in cs if c["name"] in wanted or c["agent"] in wanted]
    return cs


def tournament_estimate(set_name, only=None):
    from analytics import eval_sets
    from analytics import tournament as tn

    s = eval_sets.load_set(set_name)
    return tn.estimate(tournament_contestants(only), s["inputs"])


def run_tournament(set_name, mock=False, max_cost=None, only=None, confirm=None):
    """Run a capped tournament on an eval set. confirm(estimate) is asked when the estimate is above US$2 (real runs);
    returning False cancels. Mock runs use a deterministic fake model: free, no AI. Returns {run_id, status, ...}."""
    from analytics import eval_sets
    from analytics import tournament as tn

    if not mock and not config.ANTHROPIC_API_KEY:
        raise MissingKeys("Missing in .env: ANTHROPIC_API_KEY. Needed for a real tournament (or use --mock).")
    s = eval_sets.load_set(set_name)
    contestants = tournament_contestants(only)
    max_cost = tn.DEFAULT_MAX_COST if max_cost is None else float(max_cost)
    est = tn.estimate(contestants, s["inputs"])
    if not mock and est["total"] > tn.CONFIRM_ABOVE and not (confirm and confirm(est)):
        return {"run_id": None, "status": "cancelled", "estimate": est, "spent": 0.0}
    conn = db.connect()
    run_id = conn.execute(
        "INSERT INTO tournament_runs (created_at, set_name, mock, contestants, max_cost, est_cost, spent, status) "
        "VALUES (?, ?, ?, ?, ?, ?, 0, 'running')",
        (db.now_utc(), set_name, int(mock), json.dumps(contestants), max_cost, est["total"])).lastrowid
    conn.commit()

    def store(c, inp, rep, out):
        conn.execute(
            "INSERT INTO tournament_outputs (run_id, contestant, agent, input_hash, as_of, rep, parsed_ok, format_ok, "
            "n_ideas, decisions, evidence_count, claims_checked, claims_unverified, input_tokens, output_tokens, cost, "
            "latency_s, raw, error) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, c["name"], c["agent"], inp["hash"], inp.get("as_of"), rep, out["parsed_ok"], out["format_ok"],
             out["n_ideas"], json.dumps(out["decisions"]), out["evidence_count"], out["claims_checked"],
             out["claims_unverified"], out["input_tokens"], out["output_tokens"], out["cost"], out["latency_s"],
             (out.get("raw") or "")[:20000], out.get("error")))
        # also in runs, so the spend shows in AI spend (cost stored: contestants mix models)
        db.log_run(conn, "tournament", None if mock else c["model"], mock,
                   {"input_tokens": out["input_tokens"], "output_tokens": out["output_tokens"]},
                   json.dumps({"tournament_run": run_id, "contestant": c["name"], "input": inp["hash"][:12],
                               "usage": {"cost": out["cost"]}}))
        conn.commit()

    call_for = (lambda c, payload, rep: tn.MockLLM(c, payload, rep)) if mock else (lambda c, payload, rep: tn.anthropic_call)
    res = tn.run(contestants, s["inputs"], call_for, max_cost, store)
    conn.execute("UPDATE tournament_runs SET spent=?, status=? WHERE id=?", (res["spent"], res["status"], run_id))
    conn.commit()
    report = write_tournament_report(run_id)
    return {"run_id": run_id, "estimate": est, **res, "report": report}


def tournament_runs(mock=False):
    return pd.read_sql_query("SELECT * FROM tournament_runs WHERE mock=? ORDER BY id DESC", db.connect(),
                             params=(int(mock),))


def tournament_outputs(run_id):
    df = pd.read_sql_query("SELECT * FROM tournament_outputs WHERE run_id=? ORDER BY id", db.connect(), params=(run_id,))
    df["decisions"] = df["decisions"].apply(lambda x: json.loads(x) if x else [])
    return df


def _latest_run_id(set_name=None, mock=False):
    q, params = "SELECT id FROM tournament_runs WHERE mock=?", [int(mock)]
    if set_name:
        q += " AND set_name=?"
        params.append(set_name)
    row = db.connect().execute(q + " ORDER BY id DESC LIMIT 1", params).fetchone()
    return row[0] if row else None


def tournament_leaderboard(run_id=None, set_name=None, mock=False, horizon=20, agent=None, with_outcomes=True):
    """{run, board, outputs}: the leaderboard of one tournament run (default: the latest, optionally for a set)."""
    from agents import performance
    from analytics import tournament as tn

    run_id = run_id or _latest_run_id(set_name, mock)
    if not run_id:
        return {"run": None, "board": pd.DataFrame(), "outputs": pd.DataFrame()}
    run = dict(db.connect().execute("SELECT * FROM tournament_runs WHERE id=?", (run_id,)).fetchone())
    outs = tournament_outputs(run_id)
    if agent:
        outs = outs[outs["agent"] == agent]
    outcomes = None
    if with_outcomes and not outs.empty:
        tickers = {d["ticker"] for ds in outs["decisions"] for d in ds}
        oldest = outs["as_of"].dropna().min()
        if tickers and oldest:
            try:
                bars = performance.load_bars(tickers, oldest, mock=bool(run["mock"]))
                outcomes = tn.decision_outcomes(outs, bars, (5, 20))
            except Exception:   # outcomes are a bonus: the leaderboard works without prices
                outcomes = None
    return {"run": run, "board": tn.leaderboard(outs, outcomes, horizon), "outputs": outs}


def write_tournament_report(run_id, horizon=20):
    from analytics import eval_sets
    from analytics import tournament as tn

    lb = tournament_leaderboard(run_id, horizon=horizon)
    run = lb["run"]
    live = None
    try:
        s = eval_sets.load_set(run["set_name"])
        live = sum(i["live"] for i in s["inputs"]) / len(s["inputs"]) * 100 if s["inputs"] else None
    except Exception:
        pass
    text = tn.report_md(run, lb["board"], run["est_cost"] or 0.0, horizon, bool(run["mock"]), live)
    out_dir = config.BASE_DIR / "reports"
    out_dir.mkdir(exist_ok=True)
    path = out_dir / f"tournament_{run['created_at'][:10]}{'_mock' if run['mock'] else ''}.md"
    path.write_text(text, encoding="utf-8")
    return path


def promote_contestant(name):
    """Make a contestant the default for its agent (model_settings.json, never .env). Returns the new setting."""
    c = next((c for c in tournament_contestants() if c["name"] == name), None)
    if c is None:
        raise ValueError(f"Unknown contestant {name!r}.")
    import prompts_lib

    prompts_lib.load(prompts_lib.AGENT_PROMPTS[c["agent"]][0], c["prompt"])   # the prompt file must exist
    return config.promote(c["agent"], c["model"], c["prompt"], name, c.get("judge_model"), db.now_utc())


def rollback_agent(agent):
    return config.rollback(agent)


def freeze_input(payload, mock=False, run_id=None):
    """Save the exact input of an AI run in eval_inputs (deduplicated by hash). Never breaks the run that calls it.
    Returns the hash, or None if it could not be saved."""
    from analytics import frozen

    try:
        h = frozen.payload_hash(payload)
        conn = db.connect()
        conn.execute("INSERT OR IGNORE INTO eval_inputs (created_at, kind, tickers, as_of, payload, hash, mock, "
                     "source_run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (db.now_utc(), payload["kind"], ",".join(frozen.tickers_of(payload)), payload.get("as_of"),
                      frozen.canonical(payload), h, int(bool(mock)), run_id))
        conn.commit()
        return h
    except Exception:
        return None


# --------------------------------------------------------------------------
# Deep research (Workspace tabs + research-pack)
# --------------------------------------------------------------------------
def research_pack(ticker, mock=False):
    import research_data

    return research_data.research_pack(ticker, mock)


def save_peers(ticker, peers, mock=False):
    """Validate each new peer with Alpaca, then save to peers.json. Returns (saved_list, problems)."""
    import research_data

    current = set(research_data.load_peer_file().get(ticker.upper(), []))
    ok, problems = [], []
    for p in dict.fromkeys(x.strip().upper() for x in peers if x.strip()):
        if p == ticker.upper():
            continue
        if p in current:
            ok.append(p)
            continue
        good, msg = validate_ticker(p, mock)
        (ok if good else problems).append(p if good else msg)
    return research_data.save_peers(ticker, ok), problems


NOTE_AGENTS = {"analyst": "quick", "debate": "debate"}   # runs.agent -> note mode
IDEA_SOURCE = {"analyst": "analyst", "debate": "debate"}  # runs.agent -> ideas.source (scorecard groups)


def analyst_notes(mock=False, limit=30, ticker=None):
    """Quick notes and debates, newest first, each with mode 'quick' or 'debate'."""
    sql = ("SELECT r.id, r.agent, r.model, r.started_at, r.raw_output, r.input_tokens, r.output_tokens, "
           "(SELECT COUNT(*) FROM ideas i WHERE i.run_id = r.id) AS sent "
           "FROM runs r WHERE r.agent IN ('analyst', 'debate') AND r.mock=? ")
    params = [int(mock)]
    if ticker:
        sql += "AND json_extract(r.raw_output, '$.ticker') = ? "
        params.append(ticker.upper())
    rows = db.connect().execute(sql + "ORDER BY r.id DESC LIMIT ?", (*params, limit)).fetchall()
    out = []
    for r in rows:
        try:
            raw = json.loads(r["raw_output"])
        except (json.JSONDecodeError, TypeError):
            continue
        usage = {"input_tokens": r["input_tokens"], "output_tokens": r["output_tokens"]}
        if r["agent"] == "analyst" and r["input_tokens"]:
            usage["cost"] = round(config.estimate_cost(r["model"] or config.RESEARCH_MODEL,
                                                       r["input_tokens"], r["output_tokens"]), 4)
        out.append({**raw, "run_id": r["id"], "started_at": r["started_at"], "sent": r["sent"] > 0,
                    "mode": NOTE_AGENTS[r["agent"]], "usage": {**usage, **(raw.get("usage") or {})}})
    return out


def previous_note(ticker, mock=False):
    """Your latest note on this ticker (either mode), trimmed for the debate judge."""
    from agents import debate

    notes = analyst_notes(mock, limit=1, ticker=ticker)
    if not notes:
        return None
    n = notes[0]
    v = debate.parse_verdict(n.get("note", ""))
    return {"run_id": n["run_id"], "mode": n["mode"], "started_at": n["started_at"], "view": v["view"],
            "conviction": v["conviction"], "excerpt": n.get("note", "")[:1500]}


def send_proposal(run_id):
    """Put an Analyst or debate trade proposal into the normal pipeline (it still goes through Risk and you)."""
    conn = db.connect()
    if conn.execute("SELECT 1 FROM ideas WHERE run_id=?", (run_id,)).fetchone():
        return False
    run = conn.execute("SELECT agent, raw_output FROM runs WHERE id=?", (run_id,)).fetchone()
    if not run or run["agent"] not in IDEA_SOURCE:
        return False
    raw = json.loads(run["raw_output"])
    p = raw["proposal"]
    if p.get("action") not in ("BUY", "SELL"):
        return False
    conn.execute(
        "INSERT INTO ideas (run_id, created_at, ticker, action, conviction, entry_price, thesis, evidence, risks, source) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (run_id, db.now_utc(), raw["ticker"], p["action"], p["conviction"], raw.get("last_close"),
         p.get("thesis", ""), json.dumps(p.get("evidence", [])), p.get("risks", ""), IDEA_SOURCE[run["agent"]]))
    conn.commit()
    return True


# --------------------------------------------------------------------------
# Bull vs Bear debate
# --------------------------------------------------------------------------
def run_debate(ticker, context="", rounds=None, mock=False, user_case=None):
    """Bull and Bear argue, code fact-checks, the judge decides. Logged as one run (agent='debate')."""
    from agents import debate

    require_keys(mock)
    prev = previous_note(ticker, mock)
    r = debate.run(ticker, context, rounds, mock, previous=prev, user_case=user_case)
    transcript = {k: r[k] for k in ("ticker", "as_of", "rounds", "cases", "rebuttals", "fact_check", "verdict",
                                    "note", "proposal", "steps", "usage", "errors", "previous_run_id", "user_side",
                                    "fact_sheet", "context", "last_close")}
    transcript["mode"] = "debate"
    run_id = db.log_run(db.connect(), "debate", None if mock else config.agent_model("debate", "judge_model"), mock, r["usage"],
                        json.dumps(transcript, default=str))
    if not user_case:   # challenge mode puts my own thesis in the debate: not a neutral input
        _freeze_sheet(r, mock, run_id)
    return {**r, "run_id": run_id, "mode": "debate"}


# --------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------
def build_report_facts(period="daily", mock=False):
    from datetime import datetime, timedelta, timezone

    since = (datetime.now(timezone.utc) - timedelta(days=1 if period == "daily" else 7)).isoformat(timespec="seconds")
    perf = run_performance(mock, save=False)
    port = perf["portfolio"]
    rules = risk.load_rules()
    conn = db.connect()
    ideas = [dict(r) for r in conn.execute(
        "SELECT i.id, i.created_at, i.ticker, i.action, i.conviction, i.status, i.source, i.qty, i.thesis, "
        "i.risk_note, i.decision_note, i.risk_price, i.fill_price, i.order_status FROM ideas i "
        "JOIN runs r ON r.id = i.run_id WHERE r.mock = ? AND (i.created_at >= ? OR i.decided_at >= ? "
        "OR i.submitted_at >= ? OR i.filled_at >= ?) ORDER BY i.id",
        (int(mock), since, since, since, since))]
    spend = conn.execute("SELECT COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0) FROM runs "
                         "WHERE mock=? AND started_at >= ?", (int(mock), since)).fetchone()
    return {
        "period": period, "since_utc": since,
        "portfolio": {"equity": round(port.equity, 2), "cash": round(port.cash, 2),
                      "cash_pct": round(port.cash / port.equity * 100, 1),
                      "positions": [{"ticker": p.ticker, "qty": p.qty, "value": round(p.market_value, 2),
                                     "pl_pct": round(p.unrealized_pl_pct, 2),
                                     "room_to_stop_pct": round(p.unrealized_pl_pct + rules["stop_loss_pct"], 2)}
                                    for p in port.positions.values()]},
        "firm_vs_spy": {"firm": perf["firm"], "spy": perf["spy"]},
        "scorecard": perf["scorecard"].reset_index().to_dict("records") if not perf["scorecard"].empty else [],
        "avg_slippage_pct": None if perf["slippage"].empty else round(perf["slippage"].mean(), 3),
        "ideas": ideas,
        "waiting_for_approval": len(ideas_with_status("pending_approval", mock)),
        "risk_rules": rules,
        "ai_tokens_used": {"input": spend[0], "output": spend[1]},
    }


def run_report(period="daily", mock=False):
    from agents import reporting

    require_keys(mock)
    facts = build_report_facts(period, mock)
    text, usage = reporting.write(facts, period, mock)
    stamp = db.now_utc()[:10]
    out_dir = config.BASE_DIR / "reports"
    out_dir.mkdir(exist_ok=True)
    path = out_dir / f"{period}_{stamp}{'_mock' if mock else ''}.md"
    path.write_text(f"# {period.title()} report · {stamp}\n\n{text}\n", encoding="utf-8")
    db.log_run(db.connect(), "reporting", None if mock else config.REPORT_MODEL, mock, usage,
               json.dumps({"period": period, "path": str(path.name)}))
    return {"text": text, "path": path, "usage": usage}


def list_reports():
    """Newest first (by date in the name, then daily before weekly)."""
    out_dir = config.BASE_DIR / "reports"
    if not out_dir.exists():
        return []
    return sorted(out_dir.glob("*.md"), key=lambda p: (p.stem.split("_")[1] if "_" in p.stem else "", p.name),
                  reverse=True)


# --------------------------------------------------------------------------
# Watchlist
# --------------------------------------------------------------------------
def validate_ticker(ticker, mock=False):
    """Returns (ok, message). Real mode asks Alpaca whether the symbol exists and is tradable."""
    import re

    t = ticker.strip().upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9.]{0,5}", t):
        return False, f"'{ticker}' doesn't look like a US ticker (letters, up to 6 characters)."
    if mock:
        return True, f"{t} added (mock mode: not checked)."
    require_keys(mock)
    from alpaca.trading.client import TradingClient

    try:
        asset = TradingClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY, paper=True).get_asset(t)
    except Exception:
        return False, f"Alpaca doesn't know {t}. Check the spelling (US-listed stocks and ETFs only)."
    if not asset.tradable:
        return False, f"{t} exists but isn't tradable on Alpaca."
    return True, f"{t} ({asset.name}) added."


def add_to_watchlist(ticker, mock=False):
    ok, msg = validate_ticker(ticker, mock)
    if ok:
        wl = config.watchlist()
        t = ticker.strip().upper()
        if t in wl:
            return False, f"{t} is already on the watchlist."
        config.save_watchlist(wl + [t])
    return ok, msg


def remove_from_watchlist(ticker):
    wl = [t for t in config.watchlist() if t != ticker.upper()]
    if not wl:
        return False, "The watchlist can't be empty."
    config.save_watchlist(wl)
    return True, f"{ticker.upper()} removed."


# --------------------------------------------------------------------------
# Your own trade ideas
# --------------------------------------------------------------------------
SIZE_MODES = ("Let Risk decide", "Number of shares", "Dollar amount", "% of portfolio")


def submit_manual_idea(ticker, action, thesis, conviction=3, size_mode="Let Risk decide", size_value=None,
                       override=False, mock=False):
    """Log your own idea. It then goes through Risk and Approvals like any other idea."""
    ticker, action = ticker.strip().upper(), action.upper()
    if action not in ("BUY", "SELL"):
        raise ValueError("Action must be BUY or SELL.")
    if not thesis.strip():
        raise ValueError("Write a short thesis: it's how the scorecard learns from your ideas.")
    if size_mode not in SIZE_MODES:
        raise ValueError(f"Unknown size mode {size_mode!r}.")
    req = {"req_qty": None, "req_value": None, "req_pct": None}
    if size_mode != "Let Risk decide":
        if not size_value or size_value <= 0:
            raise ValueError("Enter a size above zero, or choose 'Let Risk decide'.")
        key = {"Number of shares": "req_qty", "Dollar amount": "req_value", "% of portfolio": "req_pct"}[size_mode]
        req[key] = int(size_value) if key == "req_qty" else float(size_value)
    conn = db.connect()
    run_id = db.log_run(conn, "manual", None, mock, {},
                        json.dumps({"ticker": ticker, "action": action, "size_mode": size_mode,
                                    "size_value": size_value, "override": override}))
    cur = conn.execute(
        "INSERT INTO ideas (run_id, created_at, ticker, action, conviction, thesis, evidence, risks, source, "
        "req_qty, req_value, req_pct, override_rules) VALUES (?, ?, ?, ?, ?, ?, '[]', '', 'manual', ?, ?, ?, ?)",
        (run_id, db.now_utc(), ticker, action, int(conviction), thesis.strip(),
         req["req_qty"], req["req_value"], req["req_pct"], int(bool(override))))
    conn.commit()
    return cur.lastrowid


def challenge_idea(ticker, action, thesis, mock=False, mode="quick", conviction=3):
    """Have the AI test your idea against the data.
    quick:  the Analyst reviews it and argues the other side.
    debate: your thesis is the opening case for your side (Bull for BUY, Bear for SELL); the AI argues
            the other side and rebuts you; the judge decides whether your idea holds up."""
    action = action.upper()
    if mode == "debate":
        side = "bull" if action == "BUY" else "bear"
        return run_debate(ticker, f"The portfolio manager proposes to {action} {ticker.upper()}.", None, mock,
                          user_case={"side": side, "thesis": thesis, "conviction": conviction})
    context = (f"The portfolio manager wants to {action} {ticker.upper()}. Their thesis: \"{thesis.strip()}\".\n"
               "Act as a sceptical reviewer: say where the data supports this thesis, where it contradicts it, "
               "and what the strongest counter-argument is. Your proposal should state whether YOU would make "
               "this trade (use NONE if you would not).")
    return {**run_analyst(ticker, context, mock), "mode": "quick"}
