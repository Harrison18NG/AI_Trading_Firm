"""SYNTHETIC DEMO DATA for the Insights page and `python main.py insights --mock`.

About 200 made-up ideas over the last 6 months, built in memory (never written to firm.db), with realistic noise
and some faults built in on purpose so every chart and verdict can be shown:
- AI conviction is only weakly informative, and 5/5 ideas are overconfident (they hit ~50%, not the 70% implied);
- you approve 'hot' stocks (up >5% in 5 days) more often, and those trades do worse;
- overridden trades do worse; your rejections avoid somewhat worse ideas than you approve;
- you hold losers longer than winners (the disposition effect); a few decisions have no note.
Not real results. Same seed -> same data.
"""
import random

import numpy as np
import pandas as pd

LABEL = "SYNTHETIC DEMO DATA"
TICKERS = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "JPM", "XOM", "UNH", "LLY", "COST", "AMD", "TSLA", "KO"]
BASE = {t: p for t, p in zip(TICKERS, (230, 420, 140, 200, 175, 560, 240, 115, 520, 780, 900, 150, 330, 70))}
EQUITY = 100_000.0
HORIZONS = (5, 20, 60)
# true mean 20-day alpha (%) by conviction: mostly flat, so conviction says little; 5/5 is no better than 4/5
EDGE_AI = {1: -0.6, 2: -0.2, 3: 0.2, 4: 0.6, 5: -0.3}
EDGE_ME = {1: 0.2, 2: -0.1, 3: 0.1, 4: -0.2, 5: -0.4}
CONV_AI = [1] * 7 + [2] * 13 + [3] * 25 + [4] * 25 + [5] * 30
CONV_ME = [1] * 5 + [2] * 10 + [3] * 30 + [4] * 30 + [5] * 25
NOTES = ["fits the plan", "good value vs peers", "too volatile", "earnings soon, wait", "momentum looks strong",
         "already enough tech", "thesis relies on one headline", "strong balance sheet"]


def history(seed=2026, n=200, months=6, today=None):
    """One row per idea in the same columns services.insights() loads from firm.db, plus data_label."""
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    days = pd.bdate_range(end=today - pd.Timedelta(days=1), periods=months * 21)
    sources = ["research"] * 90 + ["analyst"] * 25 + ["debate"] * 22 + ["manual"] * 55 + ["stop_loss"] * 8
    sources = (sources * (n // len(sources) + 1))[:n]
    rng.shuffle(sources)
    rows = []
    for k, src in enumerate(sources):
        day_idx = int(k * (len(days) - 1) / max(n - 1, 1))
        created = days[day_idx] + pd.Timedelta(hours=11, minutes=rng.randint(0, 50))
        age = len(days) - 1 - day_idx                       # trading days of history after the idea
        ticker = rng.choice(TICKERS)
        ai = src in ("research", "analyst", "debate")
        conv = 5 if src == "stop_loss" else rng.choice(CONV_AI if ai else CONV_ME)
        action = "SELL" if src == "stop_loss" or rng.random() < 0.15 else "BUY"
        pre5 = round(float(nrng.normal(1.0, 3.5)), 2)
        hot = pre5 > 5
        edge = (EDGE_AI if ai else EDGE_ME).get(conv, 0.0) - (1.5 if hot else 0.0)
        latent = edge + float(nrng.normal(0, 4.5))           # the idea's 'true' 20-day alpha
        price = round(BASE[ticker] * (1 + day_idx * 0.0004 + rng.gauss(0, 0.02)), 2)
        # what happened in the pipeline (SELL ideas never fill here, so only the closing sells below make round trips)
        if src == "stop_loss":
            status = "submitted"
        elif age < 2:
            status = "pending_approval"
        elif rng.random() < 0.10:
            status = "rejected_by_risk"
        else:
            p_yes = 0.50 + (0.25 if hot else 0) + (0.15 if latent > 0 else -0.15) + (0.20 if src == "manual" else 0)
            status = "executed" if rng.random() < p_yes else "rejected"
            if status == "executed" and action == "SELL":
                status = "submitted"
        override = int(src == "manual" and status == "executed" and rng.random() < 0.40)
        if override:
            latent -= 2.0
        decided = status in ("executed", "rejected")
        note = None
        if decided:
            note = "" if rng.random() < 0.18 else rng.choice(NOTES)
            if note:
                latent += 0.3
        req_pct = req_value = req_qty = None
        if src == "manual":
            want = max(0.5, 1.0 + 0.15 * conv + float(nrng.normal(0, 1.2)))   # size barely follows conviction
            pick = rng.random()
            if pick < 0.5:
                req_pct = round(want, 1)
            elif pick < 0.8:
                req_value = round(EQUITY * want / 100, -2)
            else:
                req_qty = max(1, int(EQUITY * want / 100 / price))
        filled_at = (created + pd.Timedelta(hours=20)).isoformat() if status == "executed" else None
        row = {"idea_id": k + 1, "created_at": created.tz_localize("UTC").isoformat(), "ticker": ticker,
               "action": action, "conviction": conv, "source": src, "status": status,
               "decision_note": note, "override_rules": override, "req_qty": req_qty, "req_value": req_value,
               "req_pct": req_pct, "entry_price": price, "risk_price": price if status != "pending_risk" else None,
               "fill_price": price if status == "executed" else None,
               "filled_at": None if filled_at is None else pd.Timestamp(filled_at).tz_localize("UTC").isoformat(),
               "qty": max(1, int(EQUITY * 0.03 / price)), "equity_at_idea": EQUITY, "pre5_pct": pre5,
               "data_label": LABEL}
        spy_daily = 0.04
        for h in HORIZONS:
            if age > h:
                scale = (h / 20) ** 0.5
                alpha = latent * scale + float(nrng.normal(0, 1.0)) * scale
                spy = spy_daily * h + float(nrng.normal(0, 1.0)) * scale
                row.update({f"ret_{h}": round(alpha + spy, 3), f"spy_{h}": round(spy, 3), f"alpha_{h}": round(alpha, 3)})
            else:
                row.update({f"ret_{h}": None, f"spy_{h}": None, f"alpha_{h}": None})
        rows.append(row)
    df = pd.DataFrame(rows)
    return _add_closing_sells(df, rng)


def _add_closing_sells(df, rng):
    """Close about 40 executed BUYs with a later SELL: winners sold quickly, losers held long (disposition effect)."""
    buys = df[(df["status"] == "executed") & (df["action"] == "BUY")].copy()
    buys["t"] = pd.to_datetime(buys["filled_at"], utc=True)
    extra, next_id = [], int(df["idea_id"].max()) + 1
    now = pd.Timestamp.now(tz="UTC")
    for _, g in buys.sort_values("t").groupby("ticker"):
        last_sell = None
        for b in g.to_dict("records"):
            if rng.random() > 0.8:
                break                       # FIFO: once a lot stays open, later lots of this ticker stay open too
            win = rng.random() < 0.55
            hold = max(1, int(rng.gauss(9, 4))) if win else max(3, int(rng.gauss(27, 9)))
            sold = b["t"] + pd.Timedelta(days=hold)
            if last_sell is not None and sold <= last_sell:
                sold = last_sell + pd.Timedelta(days=1)   # keep sells in buy order, so FIFO pairs them as intended
            if sold >= now:
                break
            last_sell = sold
            ret = rng.uniform(1.5, 10) if win else -rng.uniform(1.5, 12)
            extra.append(_sell(df, b, next_id, sold, ret, win))
            next_id += 1
    return pd.concat([df, pd.DataFrame(extra, columns=df.columns)], ignore_index=True) if extra else df


DEMO_TAG = "[Demo data]"
AGENT_OF = {"research": "research", "analyst": "analyst", "debate": "debate", "manual": "manual", "stop_loss": "risk"}
MODEL_OF = {"research": "claude-sonnet-5-5", "analyst": "claude-sonnet-5-5", "debate": "claude-sonnet-5-5"}


def seed_ideas(conn, seed=2026, today=None):
    """Write the synthetic history as MOCK-mode runs + ideas (labelled "[Demo data]"), so every page has something to
    show. Real paper data is never touched (mock=1 rows only). Returns the number of ideas written."""
    import json as _json

    hist = history(seed=seed, today=today)
    rng = random.Random(seed + 3)
    n = 0
    for r in hist.to_dict("records"):
        r = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in r.items()}
        agent = AGENT_OF.get(r["source"], "research")
        tin = rng.randint(3000, 9000) if agent in MODEL_OF else None
        tout = rng.randint(600, 2500) if tin else None
        raw = {"demo": True, "label": "Demo data"}
        if agent == "debate":
            raw["usage"] = {"cost": round(rng.uniform(0.02, 0.05), 4)}
        run_id = conn.execute(
            "INSERT INTO runs (agent, started_at, model, mock, input_tokens, output_tokens, raw_output) "
            "VALUES (?, ?, ?, 1, ?, ?, ?)",
            (agent, r["created_at"], MODEL_OF.get(agent), tin, tout, _json.dumps(raw))).lastrowid
        decided = r["status"] in ("executed", "rejected", "submitted")
        decided_at = (pd.Timestamp(r["created_at"]) + pd.Timedelta(hours=3)).isoformat() if decided else None
        verb = {"BUY": "buy", "SELL": "trim"}[r["action"]]
        thesis = (r.get("thesis") if r["source"] == "stop_loss" else None) or (
            f"{DEMO_TAG} Synthetic idea: {verb} {r['ticker']} on momentum and valuation signals (made-up data).")
        conn.execute(
            "INSERT INTO ideas (run_id, created_at, ticker, action, conviction, entry_price, thesis, evidence, risks, "
            "status, source, risk_note, qty, target_pct, risk_price, decided_at, decision_note, fill_price, filled_at, "
            "req_qty, req_value, req_pct, override_rules) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, r["created_at"], r["ticker"], r["action"], int(r["conviction"]), r.get("entry_price"), thesis,
             _json.dumps([f"{DEMO_TAG} 5-day return {r.get('pre5_pct')}%", f"{DEMO_TAG} conviction {r['conviction']}/5"]),
             "Synthetic demo risk note.", r["status"], r["source"],
             None if r["status"] == "pending_risk" else f"{DEMO_TAG} Sized by the risk rules.",
             r.get("qty"), round(rng.uniform(2, 8), 1) if r["status"] != "pending_risk" else None,
             r.get("risk_price"), decided_at, r.get("decision_note"), r.get("fill_price"), r.get("filled_at"),
             r.get("req_qty"), r.get("req_value"), r.get("req_pct"), int(r.get("override_rules") or 0)))
        n += 1
    conn.commit()
    return n


def track_record_inputs(seed=2026, today=None):
    """Synthetic inputs for a DEMO build of the public track record (publish/track_record.py), in the same shape as
    services.track_record_inputs: synthetic prices for every ticker and SPY, fills taken from those prices, an equity
    curve, and Performance's own scoring (performance.score_ideas / scorecard / curve_stats)."""
    from agents import performance, risk
    from analytics import calibration as cal

    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    hist = history(seed=seed, today=today)
    rng = np.random.default_rng(seed + 1)
    days = pd.bdate_range(end=today, periods=6 * 21 + 10, tz="UTC")
    bars, closes = [], {}
    spy_daily = rng.normal(0.0004, 0.009, len(days))
    for sym, start in [("SPY", 600.0)] + [(t, BASE[t]) for t in TICKERS]:
        # each stock = the market (beta ~1) + its own noise, so alpha comes only from the stock-specific part
        daily = spy_daily if sym == "SPY" else spy_daily * rng.uniform(0.8, 1.3) + rng.normal(0.0001, 0.012, len(days))
        px = start * np.cumprod(1 + daily)
        closes[sym] = pd.Series(px, index=days)
        bars += [{"symbol": sym, "timestamp": d, "close": float(p)} for d, p in zip(days, px)]
    bars = pd.DataFrame(bars)
    ideas = []
    for r in hist.to_dict("records"):
        i = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in r.items()}
        i["id"] = i.pop("idea_id")
        i["thesis"] = f"Synthetic demo idea: {i['action']} {i['ticker']} (made-up data)."
        if i["status"] == "executed" and i.get("filled_at"):    # every fill = the synthetic close that day
            prior = closes[i["ticker"]][closes[i["ticker"]].index <= pd.Timestamp(i["filled_at"])]
            if not prior.empty:
                i["fill_price"] = round(float(prior.iloc[-1]), 2)
        i["risk_price"] = i.get("fill_price") or i.get("entry_price")
        ideas.append(i)
    since = min(i["filled_at"] for i in ideas if i["status"] == "executed" and i.get("filled_at"))[:10]
    spy = closes["SPY"]
    spy_ret = spy.pct_change().fillna(0)
    equity = 100_000 * np.cumprod(1 + spy_ret * 0.8 + rng.normal(0.0002, 0.004, len(spy_ret)))
    equity = pd.Series(equity.values, index=days)
    equity = equity[equity.index >= pd.Timestamp(since, tz="UTC").normalize()]
    curve = pd.concat({"Firm": equity, "SPY": spy[spy.index >= equity.index[0]]}, axis=1).dropna()
    curve = curve / curve.iloc[0] * 100
    scores = performance.score_ideas([{**i, "decision_note": i.get("decision_note")} for i in ideas], bars)
    o = cal.outcomes(hist, cal.SOURCES["All AI"], 20)
    return {"demo": True, "since": since, "ideas": ideas, "rules": risk.load_rules(),
            "calibration": cal.summary(o, cal.by_conviction(o)),
            "perf": {"firm": performance.curve_stats(curve["Firm"]), "spy": performance.curve_stats(curve["SPY"]),
                     "scores": scores, "scorecard": performance.scorecard(scores), "curve": curve, "closes": closes}}


def _sell(df, b, idea_id, sold, ret, win):
    """A manual SELL that closes buy `b` at `ret` % after it filled."""
    px = round(b["fill_price"] * (1 + ret / 100), 2)
    return {**{c: None for c in df.columns}, "idea_id": idea_id, "created_at": sold.isoformat(),
            "ticker": b["ticker"], "action": "SELL", "conviction": 3, "source": "manual", "status": "executed",
            "decision_note": "taking profit" if win else "cutting it", "override_rules": 0, "entry_price": px,
            "fill_price": px, "filled_at": sold.isoformat(), "data_label": LABEL, "equity_at_idea": EQUITY,
            "qty": b["qty"]}
