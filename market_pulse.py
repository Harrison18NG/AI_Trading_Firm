"""Market Pulse: what is the whole market doing today, and is it risk-on or risk-off?

- Indices and sector ETFs: Alpaca daily bars + latest trade (free IEX feed).
- Macro (10Y yield, dollar, oil, gold, Bitcoin, VIX): yfinance history.
- Breadth: how much of YOUR watchlist is advancing / above its 50- and 200-day averages.
- Regime: plain rule-based scoring in code (no AI), so the same data always gives the same label.

Every fetch has a mock version and fails gracefully: a source that fails comes back empty or
marked unavailable, and the regime simply scores the signals it still has.
"""
import math
import random

import pandas as pd

import config
import market_data

INDICES = {"SPY": "S&P 500", "QQQ": "Nasdaq 100", "IWM": "Russell 2000", "DIA": "Dow Jones 30"}
HEATMAP_INDICES = ("SPY", "QQQ", "IWM")
SECTORS = {
    "XLK": "Technology", "XLF": "Financials", "XLV": "Health Care", "XLY": "Consumer Discretionary",
    "XLP": "Consumer Staples", "XLE": "Energy", "XLI": "Industrials", "XLB": "Materials",
    "XLU": "Utilities", "XLRE": "Real Estate", "XLC": "Communication Services",
}
DEFENSIVES = ("XLU", "XLP", "XLV")
CYCLICALS = ("XLK", "XLY", "XLI")

# kind: "yield" changes are shown in basis points; everything else in %
MACRO = {
    "^TNX": {"name": "10Y yield", "kind": "yield"},
    "DX-Y.NYB": {"name": "US dollar", "kind": "index"},
    "CL=F": {"name": "Oil (WTI)", "kind": "price"},
    "GC=F": {"name": "Gold", "kind": "price"},
    "BTC-USD": {"name": "Bitcoin", "kind": "price"},
    "^VIX": {"name": "VIX", "kind": "index"},
}

# ---- Regime thresholds: tune here ------------------------------------------------
THRESHOLDS = {
    "spy_ma_band_pct": 0.5,      # SPY within +/-0.5% of an average scores 0 (sitting on it)
    "vix_calm": 16,              # VIX below this = calm (+1)
    "vix_stressed": 24,          # VIX above this = stressed (-1)
    "vix_1m_change_pct": 20,     # VIX up more than 20% in a month = -1, down more than 20% = +1
    "leadership_gap_pts": 1.0,   # cyclicals vs defensives 20-day gap needed to call a leader
    "breadth_strong_pct": 60,    # % of watchlist above 50D MA: above this = +1
    "breadth_weak_pct": 40,      # below this = -1
    "yield_1m_rise_bp": 25,      # 10Y up more than 25bp in a month = headwind (-1)
    "risk_on_score": 2,          # total score >= this = Risk-on
    "risk_off_score": -2,        # total score <= this = Risk-off
}

PRICE_LOOKBACK_DAYS = 320        # calendar days, enough for a 200-day average
SPARK_DAYS = 63                  # ~3 months of trading days for sparklines


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def _chg(now, then):
    try:
        now, then = float(now), float(then)
    except (TypeError, ValueError):
        return None
    if then == 0 or math.isnan(now) or math.isnan(then):
        return None
    return round((now / then - 1) * 100, 2)


def _to_dates(ts):
    """Timestamps -> naive New York calendar dates (Alpaca bars are UTC; mock bars are naive)."""
    ts = pd.to_datetime(ts)
    if getattr(ts.dt, "tz", None) is not None:
        ts = ts.dt.tz_convert("America/New_York").dt.tz_localize(None)
    return ts.dt.normalize()


def price_metrics(closes, spy_closes=None):
    """Last price, % changes, distance from moving averages and 20-day performance vs SPY."""
    c = pd.Series(closes).dropna().astype(float)
    if len(c) < 2:
        return None
    last = float(c.iloc[-1])

    def back(n):
        return _chg(last, c.iloc[-1 - n]) if len(c) > n else None

    ret20 = back(20)
    rel = None
    if spy_closes is not None and ret20 is not None:
        s = pd.Series(spy_closes).dropna()
        if len(s) > 20:
            spy20 = _chg(s.iloc[-1], s.iloc[-21])
            rel = None if spy20 is None else round(ret20 - spy20, 2)
    return {
        "last": round(last, 2),
        "chg_1d": back(1), "chg_5d": back(5), "chg_1m": back(21), "chg_3m": back(63), "chg_20d": ret20,
        "vs_50d": _chg(last, c.tail(50).mean()) if len(c) >= 50 else None,
        "vs_200d": _chg(last, c.tail(200).mean()) if len(c) >= 200 else None,
        "rel_20d_vs_spy": rel,
        "spark": [round(float(x), 2) for x in c.tail(SPARK_DAYS)],
    }


def breadth(closes, tickers):
    """Advancers/decliners today and % above the 50D / 200D average, across the given tickers."""
    rows = []
    for t in tickers:
        if t in closes:
            m = price_metrics(closes[t])
            if m:
                rows.append((t, m))
    if not rows:
        return None

    def share(key):
        vals = [(t, m[key]) for t, m in rows if m[key] is not None]
        if not vals:
            return None, 0, [], []
        above = [t for t, v in vals if v > 0]
        return round(len(above) / len(vals) * 100, 1), len(vals), above, [t for t, v in vals if v <= 0]

    p50, n50, above50, below50 = share("vs_50d")
    p200, n200, _, _ = share("vs_200d")
    moves = [m["chg_1d"] for _, m in rows if m["chg_1d"] is not None]
    return {
        "n": len(rows),
        "advancers": sum(v > 0 for v in moves), "decliners": sum(v < 0 for v in moves),
        "unchanged": sum(v == 0 for v in moves),
        "pct_above_50d": p50, "n_50d": n50, "pct_above_200d": p200, "n_200d": n200,
        "above_50d": above50, "below_50d": below50,
    }


# --------------------------------------------------------------------------
# Prices: indices, sectors, watchlist breadth (Alpaca)
# --------------------------------------------------------------------------
def _apply_latest_trades(closes, symbols):
    """Replace (or append) today's value with the latest IEX trade so 1D is live during the session."""
    from alpaca.data.enums import DataFeed
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockLatestTradeRequest

    client = StockHistoricalDataClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY)
    trades = client.get_stock_latest_trade(StockLatestTradeRequest(symbol_or_symbols=symbols, feed=DataFeed.IEX))
    for sym, tr in trades.items():
        if sym not in closes:
            continue
        day = _to_dates(pd.Series([tr.timestamp])).iloc[0]
        last_day = closes[sym].dropna().index.max()
        if pd.isna(last_day) or day < last_day:
            continue
        closes.loc[day, sym] = float(tr.price)
    return closes.sort_index()


def _mock_price_bars(symbols):
    return market_data.mock_bars(symbols, seed=7, periods=260)


def get_prices(watchlist, mock=False):
    """Indices, sectors and watchlist breadth. Never raises: on failure 'error' says why."""
    symbols = list(dict.fromkeys([*INDICES, *SECTORS, *[t.upper() for t in watchlist]]))
    empty = {"as_of": None, "indices": {}, "sectors": {}, "breadth": None, "error": None}
    try:
        bars = _mock_price_bars(symbols) if mock else market_data.fetch_bars(symbols, PRICE_LOOKBACK_DAYS)
        bars = bars.assign(day=_to_dates(bars["timestamp"]))
        closes = bars.pivot_table(index="day", columns="symbol", values="close").sort_index()
    except Exception as e:  # no keys, network, Alpaca outage...
        return {**empty, "error": f"Prices unavailable ({type(e).__name__}: {e})"[:300]}
    if not mock:
        try:
            closes = _apply_latest_trades(closes, symbols)
        except Exception:
            pass   # daily closes are still fine without the live tick
    spy = closes["SPY"] if "SPY" in closes else None

    def table(names):
        out = {}
        for t, name in names.items():
            m = price_metrics(closes[t], spy) if t in closes else None
            out[t] = {"ticker": t, "name": name, "ok": m is not None, **(m or {})}
        return out

    return {
        "as_of": str(closes.index.max().date()) if len(closes) else None,
        "indices": table(INDICES),
        "sectors": table(SECTORS),
        "breadth": breadth(closes, [t.upper() for t in watchlist]),
        "error": None,
    }


# --------------------------------------------------------------------------
# Macro (yfinance)
# --------------------------------------------------------------------------
def macro_metrics(series, kind="price"):
    s = pd.Series(series).dropna().astype(float)
    if len(s) < 2:
        return None
    s.index = pd.to_datetime(s.index)
    if s.index.tz is not None:
        s.index = s.index.tz_localize(None)
    if kind == "yield" and s.iloc[-1] > 20:   # some feeds quote ^TNX as 10x the yield
        s = s / 10
    last, prev = float(s.iloc[-1]), float(s.iloc[-2])
    month = s[s.index <= s.index[-1] - pd.Timedelta(days=30)]
    then = float(month.iloc[-1]) if len(month) else None
    return {
        "last": round(last, 4), "as_of": str(s.index[-1].date()),
        "chg_1d": _chg(last, prev), "chg_1m": _chg(last, then),
        "chg_1d_abs": round(last - prev, 4), "chg_1m_abs": None if then is None else round(last - then, 4),
        "spark": [round(float(x), 4) for x in s.tail(SPARK_DAYS)],
    }


def _yf_history(symbol):
    import yfinance as yf

    df = yf.Ticker(symbol).history(period="6mo", interval="1d", auto_adjust=False)
    return df["Close"] if df is not None and not df.empty else pd.Series(dtype=float)


MOCK_MACRO_LEVELS = {"^TNX": (4.3, 0.012), "DX-Y.NYB": (104, 0.003), "CL=F": (72, 0.018),
                     "GC=F": (2600, 0.009), "BTC-USD": (90000, 0.03), "^VIX": (17, 0.06)}


def _mock_macro_series(symbol):
    level, vol = MOCK_MACRO_LEVELS[symbol]
    rng = random.Random(symbol)
    days = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=126)
    vals, x = [], level
    for _ in days:
        x *= 1 + rng.gauss(0, vol)
        x += (level - x) * 0.05   # mean-revert so mock levels stay plausible
        vals.append(x)
    return pd.Series(vals, index=days)


def get_macro(mock=False):
    """One entry per macro symbol; a symbol that fails is marked ok=False (the others still load)."""
    out = {}
    for sym, meta in MACRO.items():
        try:
            m = macro_metrics(_mock_macro_series(sym) if mock else _yf_history(sym), meta["kind"])
        except Exception:
            m = None
        out[sym] = {"symbol": sym, **meta, "ok": m is not None, **(m or {})}
    return out


# --------------------------------------------------------------------------
# Regime (rule-based)
# --------------------------------------------------------------------------
def _signal(name, value, reading, points=0, short=""):
    return {"name": name, "value": value, "reading": reading, "points": points, "short": short}


def _missing(name):
    return _signal(name, None, "Data unavailable: not scored.", 0, "")


def market_regime(data, th=None):
    """data: {"indices", "sectors", "macro", "breadth"} as built by combine().
    Returns {"label", "score", "signals", "summary", "n_scored"}."""
    th = {**THRESHOLDS, **(th or {})}
    idx = data.get("indices") or {}
    sec = data.get("sectors") or {}
    mac = data.get("macro") or {}
    br = data.get("breadth") or {}
    signals = []

    # 1-2. SPY trend vs its 50- and 200-day averages
    spy = idx.get("SPY") or {}
    for key, label, short in (("vs_50d", "SPY vs 50-day average", "50D"),
                              ("vs_200d", "SPY vs 200-day average", "200D")):
        v = spy.get(key)
        if v is None:
            signals.append(_missing(label))
            continue
        band = th["spy_ma_band_pct"]
        pts = 1 if v > band else -1 if v < -band else 0
        side = "above" if v > 0 else "below"
        verdict = {1: "trend is up", -1: "trend is broken", 0: "sitting on it, no signal"}[pts]
        signals.append(_signal(label, f"{v:+.1f}%", f"SPY is {abs(v):.1f}% {side} its average: {verdict}.",
                               pts, f"SPY {side} {short}"))

    # 3. VIX level
    vix = mac.get("^VIX") or {}
    if vix.get("ok") and vix.get("last") is not None:
        lvl = vix["last"]
        pts = 1 if lvl < th["vix_calm"] else -1 if lvl > th["vix_stressed"] else 0
        reading = {1: f"below {th['vix_calm']}: options market is calm.",
                   -1: f"above {th['vix_stressed']}: options market is stressed.",
                   0: f"between {th['vix_calm']} and {th['vix_stressed']}: normal."}[pts]
        signals.append(_signal("VIX level", f"{lvl:.1f}", f"VIX at {lvl:.1f} is {reading}", pts,
                               {1: "VIX calm", -1: "VIX stressed", 0: ""}[pts]))
    else:
        signals.append(_missing("VIX level"))

    # 4. VIX 1-month change
    vc = vix.get("chg_1m") if vix.get("ok") else None
    if vc is not None:
        lim = th["vix_1m_change_pct"]
        pts = -1 if vc > lim else 1 if vc < -lim else 0
        reading = {-1: "fear is building.", 1: "fear is fading.", 0: "no big shift in fear."}[pts]
        signals.append(_signal("VIX 1-month change", f"{vc:+.0f}%", f"VIX {vc:+.0f}% over a month: {reading}", pts,
                               {-1: "VIX rising", 1: "VIX falling", 0: ""}[pts]))
    else:
        signals.append(_missing("VIX 1-month change"))

    # 5. Leadership: cyclicals vs defensives, average 20-day performance
    def avg20(group):
        vals = [(sec.get(t) or {}).get("chg_20d") for t in group]
        vals = [v for v in vals if v is not None]
        return sum(vals) / len(vals) if len(vals) >= 2 else None

    cyc, dfn = avg20(CYCLICALS), avg20(DEFENSIVES)
    if cyc is not None and dfn is not None:
        gap = cyc - dfn
        lim = th["leadership_gap_pts"]
        pts = 1 if gap > lim else -1 if gap < -lim else 0
        reading = {1: "cyclicals are leading (appetite for risk).",
                   -1: "defensives are leading (money is hiding).",
                   0: "no clear leader."}[pts]
        signals.append(_signal(
            "Cyclicals vs defensives (20D)", f"{gap:+.1f} pts",
            f"Cyclicals (XLK/XLY/XLI) {cyc:+.1f}% vs defensives (XLU/XLP/XLV) {dfn:+.1f}% over 20 days: {reading}",
            pts, {1: "cyclicals leading", -1: "defensives leading", 0: ""}[pts]))
    else:
        signals.append(_missing("Cyclicals vs defensives (20D)"))

    # 6. Breadth across the watchlist
    p50 = br.get("pct_above_50d")
    if p50 is not None:
        pts = 1 if p50 > th["breadth_strong_pct"] else -1 if p50 < th["breadth_weak_pct"] else 0
        reading = {1: "broad participation.", -1: "most names are in downtrends.", 0: "mixed participation."}[pts]
        signals.append(_signal("Watchlist above 50-day average", f"{p50:.0f}% of {br.get('n_50d', 0)}",
                               f"{p50:.0f}% of your watchlist is above its 50-day average: {reading}", pts,
                               {1: "breadth strong", -1: "breadth weak", 0: ""}[pts]))
    else:
        signals.append(_missing("Watchlist above 50-day average"))

    # 7. 10-year yield, 1-month change
    tnx = mac.get("^TNX") or {}
    yc = tnx.get("chg_1m_abs") if tnx.get("ok") else None
    if yc is not None:
        bp = yc * 100
        lim = th["yield_1m_rise_bp"]
        if bp > lim:
            pts, reading = -1, "a sharp rise is a headwind for stock valuations."
        elif bp < -lim:
            pts, reading = 0, "falling yields ease conditions but can also mean growth worries: not scored."
        else:
            pts, reading = 0, "no sharp move."
        signals.append(_signal("10Y yield 1-month change", f"{bp:+.0f}bp",
                               f"10-year yield {bp:+.0f}bp over a month to {tnx['last']:.2f}%: {reading}", pts,
                               "yields up" if pts < 0 else ""))
    else:
        signals.append(_missing("10Y yield 1-month change"))

    scored = [s for s in signals if s["value"] is not None]
    score = sum(s["points"] for s in signals)
    label = ("Risk-on" if score >= th["risk_on_score"] else
             "Risk-off" if score <= th["risk_off_score"] else "Neutral")

    pos = [s["short"] for s in signals if s["points"] > 0 and s["short"]]
    neg = [s["short"] for s in signals if s["points"] < 0 and s["short"]]
    if label == "Risk-on":
        summary = f"Risk-on: {', '.join(pos[:3])}"
    elif label == "Risk-off":
        summary = f"Risk-off: {', '.join(neg[:3])}"
    elif pos or neg:
        summary = "Neutral: mixed signals (" + "; ".join(x for x in (", ".join(pos[:2]), ", ".join(neg[:2])) if x) + ")"
    else:
        summary = "Neutral: no strong signals either way"
    if not scored:
        summary = "Unavailable: no market data could be loaded"
    return {"label": label, "score": score, "signals": signals, "summary": summary,
            "n_scored": len(scored), "n_signals": len(signals)}


# --------------------------------------------------------------------------
# Putting it together
# --------------------------------------------------------------------------
def combine(prices, macro):
    data = {**(prices or {}), "macro": macro or {}}
    data["regime"] = market_regime(data)
    return data


def get_pulse(watchlist=None, mock=False):
    return combine(get_prices(watchlist or config.watchlist(), mock), get_macro(mock))


def sector_ranking(data):
    """Sectors with data, sorted by 20-day performance vs SPY (best first)."""
    rows = [s for s in (data.get("sectors") or {}).values() if s.get("rel_20d_vs_spy") is not None]
    return sorted(rows, key=lambda s: s["rel_20d_vs_spy"], reverse=True)


def strongest_signals(regime, n=3):
    scored = [s for s in regime["signals"] if s["points"] != 0]
    return scored[:n] if scored else [s for s in regime["signals"] if s["value"] is not None][:n]


def research_context(data):
    """Short MARKET CONTEXT block for the Research agent (plain text, computed numbers only)."""
    r = data["regime"]
    rank = sector_ranking(data)
    fmt = lambda s: f"{s['name']} {s['ticker']} {s['rel_20d_vs_spy']:+.1f} pts"   # noqa: E731
    lines = [f"MARKET CONTEXT (computed by code, data as of {data.get('as_of') or 'n/a'}):",
             f"- Regime: {r['label']} (score {r['score']:+d}; {r['n_scored']} of {r['n_signals']} signals available)",
             f"- Summary: {r['summary']}"]
    for s in strongest_signals(r):
        lines.append(f"- Signal ({s['points']:+d}): {s['reading']}")
    if rank:
        lines.append("- Leading sectors (20D vs SPY): " + ", ".join(fmt(s) for s in rank[:2]))
        lines.append("- Lagging sectors (20D vs SPY): " + ", ".join(fmt(s) for s in rank[-2:][::-1]))
    return "\n".join(lines)


def regime_log(data):
    """What gets saved with each research run."""
    r = data["regime"]
    rank = sector_ranking(data)
    return {"as_of": data.get("as_of"), "label": r["label"], "score": r["score"], "summary": r["summary"],
            "signals": [{k: s[k] for k in ("name", "value", "points")} for s in r["signals"]],
            "leaders": [s["ticker"] for s in rank[:2]], "laggards": [s["ticker"] for s in rank[-2:]]}


def narrative_facts(data):
    """Compact numbers for the AI market read (no sparklines, so it stays cheap)."""
    keep = ("last", "chg_1d", "chg_5d", "chg_1m", "vs_50d", "vs_200d", "rel_20d_vs_spy")
    strip = lambda d: {k: d.get(k) for k in keep if d.get(k) is not None}   # noqa: E731
    return {
        "as_of": data.get("as_of"),
        "regime": {k: data["regime"][k] for k in ("label", "score", "summary")},
        "signals": [s["reading"] for s in data["regime"]["signals"]],
        "indices": {t: strip(v) for t, v in (data.get("indices") or {}).items() if v.get("ok")},
        "sectors": {f"{v['name']} ({t})": strip(v) for t, v in (data.get("sectors") or {}).items() if v.get("ok")},
        "macro": {v["name"]: {k: v.get(k) for k in ("last", "chg_1d", "chg_1m", "chg_1m_abs")}
                  for v in (data.get("macro") or {}).values() if v.get("ok")},
        "watchlist_breadth": {k: v for k, v in (data.get("breadth") or {}).items()
                              if k not in ("above_50d", "below_50d")},
    }
