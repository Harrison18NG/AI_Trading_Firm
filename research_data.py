"""Deep research data for one ticker: peers, earnings, technicals and ownership.

Sources: yfinance (fundamentals, earnings, ownership; free and unofficial, fields can be missing or lag)
and Alpaca daily bars (prices; split/dividend adjusted for multi-year comparisons).

Every public function takes (ticker, mock=False), returns plain data, and never raises: anything
unavailable comes back as None or empty, so the page can blank just that tile. Parsing lives in
pure *_from_frames / compute_* functions, so mock mode, real mode and the tests share the same code.
"""
import json
import random
from datetime import date

import numpy as np
import pandas as pd

import company_data
import config
import indicators as ind
import market_data
import market_pulse as mp

PEERS_PATH = config.BASE_DIR / "peers.json"
MAX_PEERS = 8

# yfinance sector name -> SPDR sector ETF
SECTOR_ETF = {
    "Technology": "XLK", "Financial Services": "XLF", "Healthcare": "XLV", "Consumer Cyclical": "XLY",
    "Consumer Defensive": "XLP", "Energy": "XLE", "Industrials": "XLI", "Basic Materials": "XLB",
    "Utilities": "XLU", "Real Estate": "XLRE", "Communication Services": "XLC",
}

# key -> (label, better direction: +1 higher is better, -1 lower is better, 0 no clear direction, format)
PEER_METRICS = {
    "price": ("Price", 0, "money"), "market_cap": ("Market cap", 0, "big"),
    "ret_1m": ("1M %", 1, "chg"), "ret_3m": ("3M %", 1, "chg"), "ret_1y": ("1Y %", 1, "chg"),
    "pe_ttm": ("P/E (ttm)", 0, "x"), "pe_fwd": ("Fwd P/E", 0, "x"), "ev_ebitda": ("EV/EBITDA", 0, "x"),
    "rev_growth": ("Rev growth %", 1, "pct"), "gross_margin": ("Gross margin %", 1, "pct"),
    "op_margin": ("Op margin %", 1, "pct"), "net_margin": ("Net margin %", 1, "pct"), "roe": ("ROE %", 1, "pct"),
    "debt_equity": ("Debt/equity %", -1, "pct"), "div_yield": ("Div yield %", 0, "pct"),
}


def _num(x):
    return company_data._num(x)


def _safe(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception:
        return None


def _memo_profiles(mock, profile_fn=None):
    """One profile lookup per symbol per call chain (yfinance info is slow)."""
    base = profile_fn or (lambda s: company_data.get_profile(s, mock))
    cache = {}

    def get(sym):
        if sym not in cache:
            cache[sym] = _safe(base, sym)
        return cache[sym]
    return get


def _dates_index(idx):
    idx = pd.to_datetime(idx)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_convert("America/New_York").tz_localize(None)
    return idx.normalize()


def _closes(symbols, days, mock, ohlc=False):
    """{symbol: Series of adjusted closes (or OHLC DataFrame)} indexed by date."""
    out = {}
    if mock:
        for s in symbols:
            df = company_data.mock_chart(s, "1Y")   # same path as the Workspace chart in mock mode
            df.index = df.index.tz_localize(None).normalize()
            df = df[df.index >= df.index.max() - pd.Timedelta(days=days)]
            out[s] = df[["open", "high", "low", "close", "volume"]] if ohlc else df["close"]
        return out
    bars = market_data.fetch_bars(list(symbols), days, adjusted=True, ohlc=ohlc)
    for s, g in bars.groupby("symbol"):
        g = g.set_index("timestamp").sort_index()
        g.index = _dates_index(g.index)
        g = g[~g.index.duplicated(keep="last")]
        out[s] = g[["open", "high", "low", "close", "volume"]] if ohlc else g["close"]
    return out


def _ret(c, n):
    if c is None or len(c) <= n:
        return None
    return round(float(c.iloc[-1] / c.iloc[-1 - n] - 1) * 100, 2)


# --------------------------------------------------------------------------
# PEERS
# --------------------------------------------------------------------------
def load_peer_file():
    try:
        data = json.loads(PEERS_PATH.read_text(encoding="utf-8"))
        return {k.upper(): [str(p).upper() for p in v] for k, v in data.items() if isinstance(v, list)}
    except (OSError, json.JSONDecodeError, AttributeError):
        return {}


def save_peers(ticker, peers):
    """Save a ticker's peer list (empty list = remove it, so the automatic fallback applies)."""
    data = load_peer_file()
    t = ticker.upper()
    clean = [p for p in dict.fromkeys(x.strip().upper() for x in peers if x.strip()) if p != t][:MAX_PEERS]
    if clean:
        data[t] = clean
    else:
        data.pop(t, None)
    PEERS_PATH.write_text(json.dumps(dict(sorted(data.items())), indent=1), encoding="utf-8")
    return clean


def get_peers(ticker, mock=False, profile_fn=None, watchlist=None, peer_file=None):
    """Peer list with where it came from. Order: peers.json -> watchlist names in the same industry
    -> watchlist names in the same sector -> the sector ETF alone."""
    t = ticker.upper()
    prof_of = profile_fn if profile_fn and getattr(profile_fn, "_memo", False) else _memo_profiles(mock, profile_fn)
    prof = prof_of(t) or {}
    sector, industry = prof.get("sector"), prof.get("industry")
    etf = SECTOR_ETF.get(sector)
    base = {"ticker": t, "sector": sector, "industry": industry, "etf": etf}
    file = load_peer_file() if peer_file is None else peer_file
    if file.get(t):
        return {**base, "peers": [p for p in file[t] if p != t][:MAX_PEERS], "source": "peers.json"}
    wl = [w.upper() for w in (config.watchlist() if watchlist is None else watchlist) if w.upper() != t]
    if sector:
        profs = {w: prof_of(w) or {} for w in wl}
        same_ind = [w for w in wl if industry and profs[w].get("industry") == industry]
        if same_ind:
            return {**base, "peers": same_ind[:MAX_PEERS], "source": "watchlist, same industry"}
        same_sec = [w for w in wl if profs[w].get("sector") == sector]
        if same_sec:
            return {**base, "peers": same_sec[:MAX_PEERS], "source": "watchlist, same sector"}
    if etf and etf != t:
        return {**base, "peers": [etf], "source": "sector ETF only"}
    return {**base, "peers": [], "source": "none found"}


def _pct(x):
    return None if x is None else round(x * 100, 2)


def peer_row(sym, prof, closes):
    p = prof or {}
    c = closes.get(sym)
    price = round(float(c.iloc[-1]), 2) if c is not None and len(c) else p.get("current_price")
    return {
        "ticker": sym, "name": p.get("name") or sym, "price": price, "market_cap": p.get("market_cap"),
        "ret_1m": _ret(c, 21), "ret_3m": _ret(c, 63), "ret_1y": _ret(c, 252),
        "pe_ttm": p.get("pe_ttm"), "pe_fwd": p.get("pe_fwd"), "ev_ebitda": p.get("ev_to_ebitda"),
        "rev_growth": _pct(p.get("revenue_growth")), "gross_margin": _pct(p.get("gross_margin")),
        "op_margin": _pct(p.get("operating_margin")), "net_margin": _pct(p.get("profit_margin")),
        "roe": _pct(p.get("roe")), "debt_equity": p.get("debt_to_equity"), "div_yield": p.get("dividend_yield"),
    }


def compare_to_median(rows, ticker):
    """Peer median per metric (peers only, not the ticker) and how the ticker sits against it."""
    me = next((r for r in rows if r["ticker"] == ticker), None)
    peers = [r for r in rows if r["ticker"] != ticker]
    median, compare = {}, {}
    for key, (label, direction, _) in PEER_METRICS.items():
        vals = [r[key] for r in peers if r.get(key) is not None]
        med = round(float(np.median(vals)), 2) if vals else None
        median[key] = med
        v = (me or {}).get(key)
        if v is None or med is None:
            compare[key] = {"value": v, "median": med, "vs": None, "verdict": None}
            continue
        vs = "above" if v > med else "below" if v < med else "equal"
        verdict = None
        if direction and vs != "equal":
            verdict = "better" if (v > med) == (direction > 0) else "worse"
        compare[key] = {"value": v, "median": med, "vs": vs, "verdict": verdict}
    return median, compare


def peer_table(ticker, peers, mock=False, profile_fn=None):
    t = ticker.upper()
    prof_of = profile_fn or _memo_profiles(mock)
    group = [t] + [p for p in peers if p != t][:MAX_PEERS]
    closes = _safe(_closes, group, 400, mock) or {}
    rows = [peer_row(s, prof_of(s), closes) for s in group]
    median, compare = compare_to_median(rows, t)
    return {"ticker": t, "rows": rows, "median": median, "compare": compare}


def pe_from_history(eps_by_year, closes, current_pe=None):
    """P/E at each fiscal year end (price that day / that year's diluted EPS). eps_by_year: {date: eps}."""
    if closes is None or not len(closes):
        return None
    pts = []
    for d, eps in sorted(eps_by_year.items()):
        eps = _num(eps)
        if not eps or eps <= 0:
            continue
        before = closes[closes.index <= pd.Timestamp(d)]
        if len(before) and (pd.Timestamp(d) - before.index[-1]).days < 10:
            pts.append({"year_end": str(pd.Timestamp(d).date()), "pe": round(float(before.iloc[-1]) / eps, 1)})
    if len(pts) < 3:
        return None
    vals = [p["pe"] for p in pts]
    out = {"points": pts, "years": len(pts), "min": min(vals), "max": max(vals),
           "median": round(float(np.median(vals)), 1), "current": None if current_pe is None else round(current_pe, 1)}
    if current_pe is not None:
        out["position_pct"] = round((current_pe - out["min"]) / (out["max"] - out["min"]) * 100, 0) \
            if out["max"] > out["min"] else None
    return out


def pe_history(ticker, mock=False, profile_fn=None):
    t = ticker.upper()
    prof = (profile_fn or _memo_profiles(mock))(t) or {}
    if mock:
        rng = random.Random(t + "pe")
        closes = _closes([t], 1900, True)[t]
        ends = [closes.index[-1] - pd.Timedelta(days=365 * k + 40) for k in range(4, 0, -1)]
        eps = {d: float(closes[closes.index <= d].iloc[-1]) / rng.uniform(15, 45) for d in ends}
        return pe_from_history(eps, closes, prof.get("pe_ttm"))
    try:
        import yfinance as yf

        stmt = yf.Ticker(t).income_stmt
        if stmt is None or stmt.empty or "Diluted EPS" not in stmt.index:
            return None
        eps = stmt.loc["Diluted EPS"].dropna().to_dict()
        closes = _closes([t], 5 * 365 + 60, False).get(t)
        return pe_from_history(eps, closes, prof.get("pe_ttm"))
    except Exception:
        return None


def peer_data(ticker, mock=False, profile_fn=None, watchlist=None):
    """Everything for the Peers tab, with one profile lookup per symbol."""
    prof_of = _memo_profiles(mock, profile_fn)
    prof_of._memo = True
    peers = _safe(get_peers, ticker, mock, prof_of, watchlist) or {
        "ticker": ticker.upper(), "peers": [], "source": "unavailable", "etf": None, "sector": None, "industry": None}
    table = _safe(peer_table, ticker, peers["peers"], mock, prof_of)
    return {"peers": peers, "table": table, "pe_history": _safe(pe_history, ticker, mock, prof_of)}


# --------------------------------------------------------------------------
# EARNINGS
# --------------------------------------------------------------------------
def _report_time(ts):
    if ts.hour == 0 and ts.minute == 0:
        return None
    return "before open" if ts.hour < 12 else "after close"


def reaction_move(ts, closes):
    """% move on the first session that could react to a report: the report day itself if it came
    before the open, otherwise the next trading day (unknown time is treated as after the close)."""
    if closes is None or not len(closes):
        return None
    day = pd.Timestamp(ts.date())
    react = closes.index[closes.index >= day] if _report_time(ts) == "before open" else closes.index[closes.index > day]
    if not len(react):
        return None
    r = react[0]
    prev = closes.index[closes.index < r]
    if not len(prev) or (r - day).days > 5:
        return None
    return round(float(closes[r] / closes[prev[-1]] - 1) * 100, 2)


def trading_days_between(start, end):
    """Weekdays from start (exclusive) to end (inclusive). US holidays are not excluded."""
    return int(np.busday_count(pd.Timestamp(start).date(), pd.Timestamp(end).date()))


def _ny(ts):
    ts = pd.Timestamp(ts)
    return ts.tz_convert("America/New_York").tz_localize(None) if ts.tzinfo else ts


def earnings_from_frames(dates_df, closes=None, today=None, calendar_dates=None, n=8):
    """dates_df: yfinance get_earnings_dates() (index = report time; EPS Estimate, Reported EPS, Surprise(%))."""
    today = pd.Timestamp(today or date.today()).normalize()
    quarters, future = [], []
    if dates_df is not None and len(dates_df):
        for ts, row in dates_df.iterrows():
            ts = _ny(ts)
            est, act = _num(row.get("EPS Estimate")), _num(row.get("Reported EPS"))
            if act is None:
                if ts.normalize() >= today:
                    future.append(ts)
                continue
            if ts.normalize() > today:
                continue
            surprise = round((act - est) / abs(est) * 100, 2) if est else _num(row.get("Surprise(%)"))
            quarters.append({"date": str(ts.date()), "time": _report_time(ts), "eps_est": est, "eps_actual": act,
                             "surprise_pct": surprise, "beat": None if est is None else act > est,
                             "move_pct": reaction_move(ts, closes)})
    quarters = sorted(quarters, key=lambda q: q["date"], reverse=True)[:n]
    for d in calendar_dates or []:
        d = _ny(d)
        if d.normalize() >= today:
            future.append(d)
    nxt = min(future) if future else None
    surprises = [q["surprise_pct"] for q in quarters if q["surprise_pct"] is not None]
    beats = [q["beat"] for q in quarters if q["beat"] is not None]
    moves = [q["move_pct"] for q in quarters if q["move_pct"] is not None]
    if not quarters and nxt is None:
        return None
    return {
        "next_date": None if nxt is None else str(nxt.date()),
        "next_time": None if nxt is None else _report_time(nxt),
        "days_until": None if nxt is None else int((nxt.normalize() - today).days),
        "trading_days_until": None if nxt is None else trading_days_between(today, nxt),
        "quarters": quarters, "n": len(quarters),
        "beat_rate": round(sum(beats) / len(beats) * 100, 0) if beats else None,
        "avg_surprise": round(float(np.mean(surprises)), 2) if surprises else None,
        "avg_move": round(float(np.mean(moves)), 2) if moves else None,
        "avg_abs_move": round(float(np.mean(np.abs(moves))), 2) if moves else None,
    }


def _records(df, keep=None):
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return None
    df = df.drop(columns=[c for c in ("currency", "methodology") if c in df.columns])
    if keep:
        df = df[[c for c in keep if c in df.columns]]
    out = []
    for idx, row in df.iterrows():
        out.append({"period": str(idx), **{k: (_num(v) if not isinstance(v, str) else v) for k, v in row.items()}})
    return out or None


def rating_changes(df, today=None, days=90, limit=15):
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return []
    today = pd.Timestamp(today or date.today())
    d = df.copy()
    d.index = _dates_index(d.index)
    d = d[d.index >= today - pd.Timedelta(days=days)]
    if "Action" in d:
        d = d[d["Action"].isin(["up", "down", "init"])]
    out = []
    for idx, r in d.sort_index(ascending=False).head(limit).iterrows():
        out.append({"date": str(idx.date()), "firm": r.get("Firm"), "action": r.get("Action"),
                    "from": r.get("FromGrade") or None, "to": r.get("ToGrade"),
                    "target": _num(r.get("currentPriceTarget")) or None})
    return out


def _mock_earnings_frames(t):
    rng = random.Random(t + "earn")
    today = pd.Timestamp.today().normalize()
    nxt = today + pd.Timedelta(days=rng.randint(2, 70))
    rows, eps = [], rng.uniform(0.5, 3)
    for k in range(9, 0, -1):
        d = nxt - pd.Timedelta(days=91 * k)
        while d.weekday() >= 5:
            d -= pd.Timedelta(days=1)
        est = round(eps * rng.uniform(0.95, 1.05), 2)
        act = round(est * (1 + rng.gauss(0.04, 0.06)), 2)
        rows.append((d + pd.Timedelta(hours=16), est, act))
        eps *= 1.04
    rows.append((nxt + pd.Timedelta(hours=16), round(eps, 2), None))
    df = pd.DataFrame([{"EPS Estimate": e, "Reported EPS": a, "Surprise(%)": None} for _, e, a in rows],
                      index=pd.DatetimeIndex([r[0] for r in rows]))
    trend = [{"period": p, "current": round(eps * m, 2), "7daysAgo": round(eps * m * 0.995, 2),
              "30daysAgo": round(eps * m * 0.98, 2), "90daysAgo": round(eps * m * 0.95, 2)}
             for p, m in (("0q", 1), ("+1q", 1.05), ("0y", 4), ("+1y", 4.6))]
    revisions = [{"period": p, "upLast7days": rng.randint(0, 3), "upLast30days": rng.randint(0, 8),
                  "downLast30days": rng.randint(0, 4), "downLast7Days": rng.randint(0, 2)}
                 for p in ("0q", "+1q", "0y", "+1y")]
    changes = [{"date": str((today - pd.Timedelta(days=d)).date()), "firm": f, "action": a, "from": fr, "to": to,
                "target": None} for d, f, a, fr, to in ((5, "Mock Securities", "up", "Hold", "Buy"),
                                                         (40, "Example Capital", "down", "Buy", "Neutral"))]
    return df, trend, revisions, changes


def next_earnings(ticker, mock=False):
    """Just the next report date (light: no price history), for the Morning Brief. None if unknown."""
    t = ticker.upper()
    try:
        if mock:
            df = _mock_earnings_frames(t)[0]
            e = earnings_from_frames(df)
        else:
            import yfinance as yf

            tk = yf.Ticker(t)
            cal = _safe(lambda: tk.calendar) or {}
            e = earnings_from_frames(_safe(tk.get_earnings_dates, limit=4),
                                     calendar_dates=cal.get("Earnings Date") if isinstance(cal, dict) else None)
        if not e or not e.get("next_date"):
            return None
        return {k: e[k] for k in ("next_date", "next_time", "days_until", "trading_days_until")}
    except Exception:
        return None


def get_earnings(ticker, mock=False):
    t = ticker.upper()
    try:
        if mock:
            df, trend, revisions, changes = _mock_earnings_frames(t)
            closes = _closes([t], 900, True).get(t)
            out = earnings_from_frames(df, closes)
            if out:
                out.update(trend=trend, revisions=revisions, estimates=None, rating_changes=changes)
            return out
        import yfinance as yf

        tk = yf.Ticker(t)
        df = _safe(tk.get_earnings_dates, limit=16)
        cal = _safe(lambda: tk.calendar) or {}
        cal_dates = cal.get("Earnings Date") if isinstance(cal, dict) else None
        closes = (_safe(_closes, [t], 900, False) or {}).get(t)
        out = earnings_from_frames(df, closes, calendar_dates=cal_dates)
        if out is None:
            return None
        out["trend"] = _records(_safe(lambda: tk.eps_trend))
        out["revisions"] = _records(_safe(lambda: tk.eps_revisions))
        out["estimates"] = _records(_safe(lambda: tk.earnings_estimate),
                                    ["avg", "low", "high", "yearAgoEps", "numberOfAnalysts", "growth"])
        out["rating_changes"] = rating_changes(_safe(lambda: tk.upgrades_downgrades))
        return out
    except Exception:
        return None


# --------------------------------------------------------------------------
# TECHNICALS
# --------------------------------------------------------------------------
def _days_phrase(n):
    return "today" if n == 0 else "1 day ago" if n == 1 else f"{n} days ago"


def compute_technicals(df, bench=None):
    """df: daily OHLC indexed by date (oldest first). bench: {label: close Series} for relative strength."""
    if df is None or len(df) < 60:
        return None
    df = df.sort_index()
    c, h, l_ = df["close"], df["high"], df["low"]
    price = float(c.iloc[-1])
    r = ind.rsi(c)
    m = ind.macd(c)
    bb = ind.bollinger(c)
    a = ind.atr(h, l_, c)
    ma50 = c.rolling(50).mean()
    ma200 = c.rolling(200).mean()
    levels = ind.support_resistance(h, l_, c)
    cross, cross_ago = ind.last_cross(m["hist"])

    last = lambda s: None if pd.isna(s.iloc[-1]) else float(s.iloc[-1])   # noqa: E731
    rsi_v, atr_v, m50, m200 = last(r), last(a), last(ma50), last(ma200)
    vs50 = None if m50 is None else (price / m50 - 1) * 100
    vs200 = None if m200 is None else (price / m200 - 1) * 100

    # plain-English summary
    if vs200 is None:
        trend = "Uptrend: above 50D MA" if (vs50 or 0) > 0 else "Downtrend: below 50D MA"
    elif vs50 > 0 and vs200 > 0:
        trend = "Uptrend: above 50D and 200D MA"
    elif vs50 < 0 and vs200 < 0:
        trend = "Downtrend: below 50D and 200D MA"
    elif vs50 < 0 < vs200:
        trend = "Pullback in an uptrend: below 50D, above 200D MA"
    else:
        trend = "Recovery attempt: above 50D, below 200D MA"
    parts = [trend]
    if rsi_v is not None:
        parts.append(f"RSI {rsi_v:.0f} ({'overbought' if rsi_v >= 70 else 'oversold' if rsi_v <= 30 else 'neutral'})")
    if cross and cross_ago is not None and cross_ago <= 10:
        parts.append(f"MACD {'bullish' if cross > 0 else 'bearish'} crossover {_days_phrase(cross_ago)}")
    elif m["hist"].notna().any():
        parts.append("MACD above signal (bullish)" if m["hist"].iloc[-1] > 0 else "MACD below signal (bearish)")
    if levels["resistance"]:
        parts.append(f"nearest resistance {(levels['resistance'][0] / price - 1) * 100:.1f}% above "
                     f"({levels['resistance'][0]:,.2f})")
    if levels["support"]:
        parts.append(f"nearest support {(1 - levels['support'][0] / price) * 100:.1f}% below "
                     f"({levels['support'][0]:,.2f})")
    elif levels["low_52w"] and levels["low_52w"] < price:
        parts.append(f"no swing support below; 52-week low {(1 - levels['low_52w'] / price) * 100:.1f}% below "
                     f"({levels['low_52w']:,.2f})")
    summary = ", ".join(parts)
    if atr_v:
        summary += f". ATR {atr_v / price * 100:.1f}% of price."

    # relative strength (rebased to 100) and the gap in percentage points
    rs, rs_gap = {}, {}
    series = {"Ticker": c, **{k: v for k, v in (bench or {}).items() if v is not None and len(v)}}
    for label, n in (("3M", 63), ("1Y", 252)):
        reb = ind.rebase(series, n + 1)
        if len(reb) > 5:
            rs[label] = reb
            end = reb.iloc[-1]
            rs_gap[label] = {k: round(float(end["Ticker"] - end[k]), 2) for k in reb.columns if k != "Ticker"}
            rs_gap[label]["Ticker return %"] = round(float(end["Ticker"] - 100), 2)

    chart = df[["open", "high", "low", "close"]].copy()
    chart = chart.assign(bb_upper=bb["upper"], bb_mid=bb["mid"], bb_lower=bb["lower"], rsi=r,
                         macd=m["macd"], signal=m["signal"], hist=m["hist"], MA50=ma50, MA200=ma200).tail(126)
    rnd = lambda v, d=2: None if v is None else round(v, d)   # noqa: E731
    return {
        "as_of": str(pd.Timestamp(df.index[-1]).date()), "price": round(price, 2), "summary": summary,
        "trend": trend.split(":")[0], "rsi": rnd(rsi_v, 1),
        "macd": rnd(last(m["macd"]), 3), "macd_signal": rnd(last(m["signal"]), 3), "macd_hist": rnd(last(m["hist"]), 3),
        "macd_cross": cross, "macd_cross_days_ago": cross_ago,
        "bb_upper": rnd(last(bb["upper"])), "bb_lower": rnd(last(bb["lower"])), "bb_pct_b": rnd(last(bb["pct_b"])),
        "atr": rnd(atr_v), "atr_pct": rnd(atr_v / price * 100 if atr_v else None),
        "vs_50d": rnd(vs50), "vs_200d": rnd(vs200), "levels": levels,
        "rs": rs, "rs_gap": rs_gap, "chart": chart,
    }


def get_technicals(ticker, mock=False, etf=None):
    t = ticker.upper()
    try:
        syms = list(dict.fromkeys([t] + ([etf] if etf and etf != t else []) + (["SPY"] if t != "SPY" else [])))
        data = _closes(syms, 420, mock, ohlc=True)
        df = data.get(t)
        bench = {}
        if etf and etf != t and etf in data:
            bench[f"{etf} ({mp.SECTORS.get(etf, 'sector')})"] = data[etf]["close"]
        if "SPY" in data and t != "SPY":
            bench["SPY"] = data["SPY"]["close"]
        out = compute_technicals(df, bench)
        if out:
            out["etf"] = etf
        return out
    except Exception:
        return None


# --------------------------------------------------------------------------
# OWNERSHIP
# --------------------------------------------------------------------------
def _txn_kind(text, txn=""):
    s = f"{text or ''} {txn or ''}".lower()
    if "purchase" in s or s.strip().startswith("buy"):
        return "buy"
    if "sale" in s or "sell" in s:
        return "sell"
    return "other"


def ownership_from_frames(major=None, holders=None, insiders=None, today=None, months=6):
    today = pd.Timestamp(today or date.today()).normalize()
    out = {"inst_pct": None, "insider_pct": None, "inst_count": None, "holders": [], "insiders": [],
           "insider_summary": None}
    if isinstance(major, pd.DataFrame) and not major.empty and "Value" in major.columns:
        v = major["Value"]
        g = lambda k: _num(v.get(k)) if k in v.index else None   # noqa: E731
        out["inst_pct"] = _pct(g("institutionsPercentHeld"))
        out["insider_pct"] = _pct(g("insidersPercentHeld"))
        out["inst_count"] = g("institutionsCount")
    if isinstance(holders, pd.DataFrame) and not holders.empty:
        for _, r in holders.head(10).iterrows():
            out["holders"].append({"holder": r.get("Holder"), "pct_held": _pct(_num(r.get("pctHeld"))),
                                   "shares": _num(r.get("Shares")), "value": _num(r.get("Value")),
                                   "date": str(pd.Timestamp(r["Date Reported"]).date()) if pd.notna(
                                       r.get("Date Reported")) else None,
                                   "pct_change": _pct(_num(r.get("pctChange")))})
    if isinstance(insiders, pd.DataFrame) and not insiders.empty:
        d = insiders.copy()
        d["_date"] = pd.to_datetime(d.get("Start Date"), errors="coerce")
        d = d[d["_date"] >= today - pd.DateOffset(months=months)].sort_values("_date", ascending=False)
        buy_sh = sell_sh = buy_v = sell_v = 0.0
        n_buy = n_sell = 0
        for _, r in d.iterrows():
            kind = _txn_kind(r.get("Text"), r.get("Transaction"))
            sh, val = _num(r.get("Shares")) or 0.0, _num(r.get("Value")) or 0.0
            if kind == "buy":
                n_buy, buy_sh, buy_v = n_buy + 1, buy_sh + sh, buy_v + val
            elif kind == "sell":
                n_sell, sell_sh, sell_v = n_sell + 1, sell_sh + sh, sell_v + val
            out["insiders"].append({"date": str(r["_date"].date()), "insider": r.get("Insider"),
                                    "position": r.get("Position"), "kind": kind, "shares": sh, "value": val or None,
                                    "text": r.get("Text")})
        out["insider_summary"] = {"months": months, "buys": n_buy, "sells": n_sell,
                                  "buy_shares": buy_sh, "sell_shares": sell_sh, "buy_value": buy_v,
                                  "sell_value": sell_v, "net_shares": buy_sh - sell_sh, "net_value": buy_v - sell_v,
                                  "n_other": len(out["insiders"]) - n_buy - n_sell}
    if out["inst_pct"] is None and not out["holders"] and out["insider_summary"] is None:
        return None
    return out


def _mock_ownership_frames(t):
    rng = random.Random(t + "own")
    today = pd.Timestamp.today().normalize()
    major = pd.DataFrame({"Value": [rng.uniform(0.001, 0.08), rng.uniform(0.5, 0.85), 0.8, 4000]},
                         index=["insidersPercentHeld", "institutionsPercentHeld", "institutionsFloatPercentHeld",
                                "institutionsCount"])
    names = ["Mock Vanguard Group", "Mock BlackRock", "Mock State Street", "Mock Fidelity", "Mock Geode",
             "Mock T. Rowe", "Mock Capital Research", "Mock Morgan Stanley", "Mock Norges", "Mock JPMorgan"]
    holders = pd.DataFrame([{"Date Reported": today - pd.Timedelta(days=60), "Holder": n,
                             "pctHeld": 0.09 / (i + 1), "Shares": int(2e8 / (i + 1)), "Value": 3e10 / (i + 1),
                             "pctChange": rng.uniform(-0.05, 0.05)} for i, n in enumerate(names)])
    rows = []
    for i in range(8):
        kind = rng.choice(["Sale", "Sale", "Sale", "Purchase", "Stock Award(Grant)"])
        sh = rng.randint(1_000, 80_000)
        rows.append({"Shares": sh, "Value": 0 if "Award" in kind else sh * rng.uniform(80, 300),
                     "Text": f"{kind} at price 0.00 per share." if "Award" in kind else f"{kind} at price per share.",
                     "Insider": f"MOCK INSIDER {i + 1}", "Position": rng.choice(["Director", "Officer", "CFO"]),
                     "Transaction": "", "Start Date": today - pd.Timedelta(days=rng.randint(3, 170))})
    return major, holders, pd.DataFrame(rows)


def get_ownership(ticker, mock=False):
    t = ticker.upper()
    try:
        if mock:
            return ownership_from_frames(*_mock_ownership_frames(t))
        import yfinance as yf

        tk = yf.Ticker(t)
        return ownership_from_frames(_safe(lambda: tk.major_holders), _safe(lambda: tk.institutional_holders),
                                     _safe(lambda: tk.insider_transactions))
    except Exception:
        return None


# --------------------------------------------------------------------------
# Compact text summaries (CLI + Analyst fact sheet)
# --------------------------------------------------------------------------
def _fmt(v, kind):
    if v is None:
        return "n/a"
    if kind == "big":
        return company_data_big(v)
    if kind == "money":
        return f"${v:,.2f}"
    if kind == "x":
        return f"{v:.1f}x"
    if kind == "chg":
        return f"{v:+.1f}%"
    return f"{v:.1f}%" if kind == "pct" else f"{v:,.2f}"


def company_data_big(x):
    for div, s in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if abs(x) >= div:
            return f"${x / div:,.1f}{s}"
    return f"${x:,.0f}"


def summarize_peers(pd_):
    if not pd_ or not pd_.get("table"):
        return ["Peers: unavailable"]
    p, tab = pd_["peers"], pd_["table"]
    lines = [f"Peers ({p['source']}): {', '.join(p['peers']) or 'none'}; sector {p.get('sector') or 'n/a'}"
             f"{', benchmark ' + p['etf'] if p.get('etf') else ''}"]
    for key, (label, _, kind) in PEER_METRICS.items():
        c = tab["compare"][key]
        if key == "price" or (c["value"] is None and c["median"] is None):
            continue
        verdict = f" ({c['verdict']})" if c["verdict"] else ""
        lines.append(f"- {label}: {_fmt(c['value'], kind)} vs peer median {_fmt(c['median'], kind)}"
                     f"{' -> ' + c['vs'] if c['vs'] else ''}{verdict}")
    pe = pd_.get("pe_history")
    if pe:
        lines.append(f"- Own P/E history ({pe['years']} fiscal year-ends): range {pe['min']}-{pe['max']}x, "
                     f"median {pe['median']}x; current {pe['current'] if pe['current'] is not None else 'n/a'}x")
    else:
        lines.append("- Own P/E history: unavailable")
    return lines


def summarize_earnings(e):
    if not e:
        return ["Earnings: unavailable"]
    nxt = (f"next report {e['next_date']} ({e['next_time'] or 'time n/a'}), in {e['days_until']} days / "
           f"{e['trading_days_until']} trading days" if e["next_date"] else "next report date unavailable")
    lines = [f"Earnings: {nxt}"]
    if e["n"]:
        lines.append(f"- Last {e['n']} quarters: beat rate {e['beat_rate']}%, average surprise {e['avg_surprise']}%, "
                     f"average next-session move {e['avg_move']}% (average absolute move {e['avg_abs_move']}%)")
        lines.append("- By quarter (date: surprise / move): " + "; ".join(
            f"{q['date']}: {q['surprise_pct'] if q['surprise_pct'] is not None else 'n/a'}% / "
            f"{q['move_pct'] if q['move_pct'] is not None else 'n/a'}%" for q in e["quarters"]))
    tr = next((r for r in e.get("trend") or [] if r["period"] == "0q"), None)
    if tr and tr.get("current") and tr.get("90daysAgo"):
        lines.append(f"- Current-quarter EPS estimate {tr['current']:.2f} vs {tr['90daysAgo']:.2f} 90 days ago "
                     f"({(tr['current'] / tr['90daysAgo'] - 1) * 100:+.1f}%)")
    rv = next((r for r in e.get("revisions") or [] if r["period"] == "0q"), None)
    if rv:
        lines.append(f"- Current-quarter revisions last 30 days: {rv.get('upLast30days', 0):.0f} up, "
                     f"{rv.get('downLast30days', 0):.0f} down")
    ch = e.get("rating_changes") or []
    if ch:
        lines.append("- Rating changes (90 days): " + "; ".join(
            f"{c['date']} {c['firm']} {c['action']} to {c['to']}" for c in ch[:5]))
    return lines


def summarize_technicals(t):
    if not t:
        return ["Technicals: unavailable"]
    lv = t["levels"]
    lines = [f"Technicals (as of {t['as_of']}): {t['summary']}",
             f"- Support {', '.join(f'{x:,.2f}' for x in lv['support']) or 'none found'}; resistance "
             f"{', '.join(f'{x:,.2f}' for x in lv['resistance']) or 'none found'}; 52-week range "
             f"{lv['low_52w']:,.2f}-{lv['high_52w']:,.2f}",
             f"- Bollinger %B {t['bb_pct_b']}, MACD hist {t['macd_hist']}, ATR {t['atr_pct']}% of price"]
    for label, gaps in (t.get("rs_gap") or {}).items():
        lines.append(f"- Relative strength {label}: ticker {gaps.get('Ticker return %'):+.1f}%; "
                     + ", ".join(f"vs {k} {v:+.1f} pts" for k, v in gaps.items() if k != "Ticker return %"))
    return lines


def summarize_ownership(o):
    if not o:
        return ["Ownership: unavailable"]
    lines = [f"Ownership: institutions {o['inst_pct'] if o['inst_pct'] is not None else 'n/a'}%, insiders "
             f"{o['insider_pct'] if o['insider_pct'] is not None else 'n/a'}%"]
    if o["holders"]:
        lines.append("- Top holders: " + ", ".join(f"{h['holder']} {h['pct_held']}%" for h in o["holders"][:3]))
    s = o.get("insider_summary")
    if s:
        lines.append(f"- Insiders last {s['months']} months: {s['buys']} buys / {s['sells']} sells; net "
                     f"{s['net_shares']:+,.0f} shares, net ${s['net_value']:+,.0f}")
    return lines


def research_pack(ticker, mock=False):
    """Peers, earnings, technicals and ownership for one ticker, plus compact text summaries."""
    t = ticker.upper()
    peers = peer_data(t, mock)
    etf = peers["peers"].get("etf")
    pack = {"ticker": t, "peers": peers, "earnings": get_earnings(t, mock),
            "technicals": get_technicals(t, mock, etf), "ownership": get_ownership(t, mock)}
    pack["summary"] = {"peers": summarize_peers(peers), "earnings": summarize_earnings(pack["earnings"]),
                       "technicals": summarize_technicals(pack["technicals"]),
                       "ownership": summarize_ownership(pack["ownership"])}
    return pack
