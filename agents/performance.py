"""Performance agent: measures how the firm is doing and scores every decision-maker.

1. Firm:      return, max drawdown and Sharpe ratio of the paper account vs SPY.
2. Scorecard: every idea is marked to market against SPY over the same days, so we
              can ask: did Research's ideas beat the market? Does higher conviction
              mean better results? Did the Risk agent's rejections avoid losers?
              Did YOUR approvals beat your rejections? How much slippage on fills?

Plain code, no AI: scores must be reproducible.
"""
import math

import pandas as pd

import config
import market_data

YOU_APPROVED = {"approved", "submitted", "executed", "failed"}
RISK_PASSED = YOU_APPROVED | {"pending_approval", "rejected"}


# --------------------------------------------------------------------------
# Price history for every ticker we need
# --------------------------------------------------------------------------
def load_bars(tickers, oldest_date, mock=False):
    tickers = sorted(set(tickers) | {"SPY"})
    days = max(100, (pd.Timestamp.now(tz="UTC") - pd.Timestamp(oldest_date, tz="UTC")).days + 10)
    if mock:
        bars = market_data.mock_bars(tickers, periods=max(80, days))
    else:
        bars = market_data.fetch_bars(tickers, lookback_days=days)
    bars = bars.copy()
    ts = pd.to_datetime(bars["timestamp"])
    bars["timestamp"] = ts.dt.tz_localize("UTC") if ts.dt.tz is None else ts.dt.tz_convert("UTC")
    return bars.sort_values("timestamp")


def _window(bars, ticker, since):
    """Closes for a ticker strictly after the last bar before `since` (inclusive of that start bar)."""
    s = bars[bars["symbol"] == ticker].set_index("timestamp")["close"]
    before = s[s.index < since]
    if before.empty:
        return None
    return s[s.index >= before.index[-1]]


# --------------------------------------------------------------------------
# 1. Score every idea against SPY
# --------------------------------------------------------------------------
def score_ideas(ideas, bars):
    rows = []
    for i in ideas:
        since = pd.Timestamp(i["created_at"]).tz_convert("UTC") if pd.Timestamp(i["created_at"]).tzinfo \
            else pd.Timestamp(i["created_at"], tz="UTC")
        tk, spy = _window(bars, i["ticker"], since), _window(bars, "SPY", since)
        days = 0 if tk is None else len(tk) - 1
        row = {k: i.get(k) for k in ("id", "created_at", "ticker", "action", "conviction", "status", "source",
                                     "qty", "risk_price", "fill_price", "decision_note")}
        row.update({"days_held": days, "ret_%": None, "spy_%": None, "alpha_%": None, "beat_spy": None})
        if days >= 1 and spy is not None and len(spy) >= 2:
            ret = (tk.iloc[-1] / tk.iloc[0] - 1) * 100
            if i["action"] == "SELL":
                ret = -ret           # a SELL call is right if the price then falls
            spy_ret = (spy.iloc[-1] / spy.iloc[0] - 1) * 100
            row.update({"ret_%": round(ret, 2), "spy_%": round(spy_ret, 2),
                        "alpha_%": round(ret - spy_ret, 2), "beat_spy": ret > spy_ret})
        if i.get("fill_price") and i.get("risk_price"):
            slip = (i["fill_price"] / i["risk_price"] - 1) * 100
            row["slippage_%"] = round(slip if i["action"] == "BUY" else -slip, 3)  # + means worse for us
        rows.append(row)
    return pd.DataFrame(rows)


HORIZONS = (5, 20, 60)   # trading days after the idea


def _since(created_at):
    t = pd.Timestamp(created_at)
    return t.tz_convert("UTC") if t.tzinfo else t.tz_localize("UTC")


def horizon_outcomes(ideas, bars, horizons=HORIZONS):
    """Return and alpha vs SPY at fixed horizons after each idea (direction-adjusted for SELL).

    Entry = the last close before the idea was made (bar 0). The h-day result uses closes 0..h only, so later
    prices can never leak in. An idea too young for a horizon gets None there: excluded, never a miss.
    pre5_pct = the stock's own return over the 5 trading days before entry (for the 'chasing' check)."""
    closes = {sym: g.set_index("timestamp")["close"] for sym, g in bars.groupby("symbol")}
    spy_all = closes.get("SPY")
    rows = []
    for i in ideas:
        since = _since(i["created_at"])
        row = {"idea_id": i["id"], "entry_date": None, "pre5_pct": None}
        for h in horizons:
            row.update({f"ret_{h}": None, f"spy_{h}": None, f"alpha_{h}": None})
        s = closes.get(i["ticker"])
        if s is None or spy_all is None:
            rows.append(row)
            continue
        before = s[s.index < since]
        if before.empty:
            rows.append(row)
            continue
        entry_ts = before.index[-1]
        row["entry_date"] = entry_ts.strftime("%Y-%m-%d")
        if len(before) >= 6:
            row["pre5_pct"] = round((before.iloc[-1] / before.iloc[-6] - 1) * 100, 2)
        tk = s[s.index >= entry_ts]
        # SPY from its last close at or before the entry bar, then the following bars
        spy = pd.concat([spy_all[spy_all.index <= entry_ts].iloc[-1:], spy_all[spy_all.index > entry_ts]])
        for h in horizons:
            if len(tk) > h and len(spy) > h:
                ret = (tk.iloc[h] / tk.iloc[0] - 1) * 100
                if i["action"] == "SELL":
                    ret = -ret
                spy_ret = (spy.iloc[h] / spy.iloc[0] - 1) * 100
                row.update({f"ret_{h}": round(ret, 3), f"spy_{h}": round(spy_ret, 3),
                            f"alpha_{h}": round(ret - spy_ret, 3)})
        rows.append(row)
    return pd.DataFrame(rows)


def summarise(df, label):
    """One line of stats for a group of scored ideas."""
    s = df.dropna(subset=["alpha_%"]) if not df.empty else df
    if s.empty:
        return {"group": label, "ideas": len(df), "scored": 0}
    return {
        "group": label, "ideas": len(df), "scored": len(s),
        "avg_ret_%": round(s["ret_%"].mean(), 2),
        "avg_alpha_%": round(s["alpha_%"].mean(), 2),
        "hit_rate_%": round(s["beat_spy"].mean() * 100, 0),
    }


def scorecard(scores):
    if scores.empty:
        return pd.DataFrame()
    r = scores[scores["source"].fillna("research") == "research"]
    groups = [summarise(r, "Research: all ideas")]
    for c in sorted(r["conviction"].dropna().unique()):
        groups.append(summarise(r[r["conviction"] == c], f"Research: conviction {int(c)}"))
    m = scores[scores["source"] == "manual"]
    if not m.empty:
        groups.append(summarise(m, "You: your own ideas"))
    for src, label in (("analyst", "Analyst: quick note"), ("debate", "Analyst: debate"), ("playbook", "Daily pick")):
        a = scores[scores["source"] == src]
        if not a.empty:
            groups.append(summarise(a, label))
    r = scores[scores["source"].fillna("research").isin(["research", "analyst", "debate", "manual", "playbook"])]
    groups.append(summarise(r[r["status"].isin(RISK_PASSED)], "Risk: passed"))
    groups.append(summarise(r[r["status"] == "rejected_by_risk"], "Risk: rejected"))
    groups.append(summarise(r[r["status"].isin(YOU_APPROVED)], "You: approved"))
    groups.append(summarise(r[r["status"] == "rejected"], "You: rejected"))
    return pd.DataFrame(groups).set_index("group")


# --------------------------------------------------------------------------
# 2. Firm-level: the paper account vs SPY
# --------------------------------------------------------------------------
def equity_history(mock=False, start=None):
    """Daily equity of the paper account as a pandas Series (UTC dates). start (date) = from then on; default 3 months."""
    if mock:
        periods = 30 if start is None else max(30, len(pd.bdate_range(start, pd.Timestamp.today().normalize())))
        idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=periods, tz="UTC")
        vals, v = [], 100_000.0
        for k in range(len(idx)):
            v *= 1 + (0.001 if k % 3 else -0.002)
            vals.append(v)
        return pd.Series(vals, index=idx)

    from alpaca.trading.client import TradingClient
    from alpaca.trading.requests import GetPortfolioHistoryRequest

    client = TradingClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY, paper=True)
    if start is None:
        req = GetPortfolioHistoryRequest(period="3M", timeframe="1D")
    else:
        req = GetPortfolioHistoryRequest(start=pd.Timestamp(start).to_pydatetime(), timeframe="1D")
    h = client.get_portfolio_history(req)
    s = pd.Series(h.equity, index=pd.to_datetime(h.timestamp, unit="s", utc=True), dtype="float")
    return s[s > 0].dropna()


def curve_stats(series):
    """Total return, max drawdown and (if enough days) annualised Sharpe."""
    if series is None or len(series) < 2:
        return {"days": 0 if series is None else len(series)}
    rets = series.pct_change().dropna()
    peak = series.cummax()
    out = {
        "days": len(series),
        "total_ret_%": round((series.iloc[-1] / series.iloc[0] - 1) * 100, 2),
        "max_drawdown_%": round(((series / peak) - 1).min() * 100, 2),
    }
    if len(rets) >= 20 and rets.std() > 0:
        out["sharpe"] = round(rets.mean() / rets.std() * math.sqrt(252), 2)
    return out


def firm_vs_spy(equity, bars):
    if len(equity) < 2:
        return curve_stats(equity), {}
    spy = bars[bars["symbol"] == "SPY"].set_index("timestamp")["close"]
    spy = spy[spy.index.normalize() >= equity.index[0].normalize()]
    return curve_stats(equity), curve_stats(spy)
