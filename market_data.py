"""Market data department: pulls prices and news from Alpaca and turns them into a
compact snapshot the agents can read.

Mock mode makes fake-but-realistic data so you can test without any API keys.
"""
import random
from datetime import datetime, timedelta, timezone

import pandas as pd

import config


# --------------------------------------------------------------------------
# Real data (Alpaca, free IEX feed)
# --------------------------------------------------------------------------
def fetch_bars(symbols, lookback_days=None, adjusted=False, ohlc=False):
    """Daily bars. adjusted=True applies splits and dividends (needed for multi-year comparisons);
    ohlc=True also returns open/high/low."""
    from alpaca.data.enums import Adjustment, DataFeed
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame

    client = StockHistoricalDataClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY)
    end = datetime.now(timezone.utc) - timedelta(minutes=20)  # free plan can't query the latest 15 min
    req = StockBarsRequest(
        symbol_or_symbols=symbols,
        timeframe=TimeFrame.Day,
        start=end - timedelta(days=lookback_days or config.LOOKBACK_DAYS),
        end=end,
        feed=DataFeed.IEX,
        adjustment=Adjustment.ALL if adjusted else Adjustment.RAW,
    )
    df = client.get_stock_bars(req).df.reset_index()
    cols = ["symbol", "timestamp"] + (["open", "high", "low"] if ohlc else []) + ["close", "volume"]
    return df[cols]


def fetch_news(symbols):
    from alpaca.data.historical.news import NewsClient
    from alpaca.data.requests import NewsRequest

    client = NewsClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY)
    req = NewsRequest(
        symbols=",".join(symbols),
        start=datetime.now(timezone.utc) - timedelta(hours=config.NEWS_LOOKBACK_HOURS),
        limit=50,
    )
    result = client.get_news(req)
    items = result.data.get("news", []) if hasattr(result, "data") else []
    headlines = []
    for n in items:
        tickers = [s for s in (getattr(n, "symbols", []) or []) if s in symbols]
        headlines.append({
            "time": str(getattr(n, "created_at", ""))[:16],
            "tickers": tickers,
            "headline": getattr(n, "headline", ""),
        })
    return headlines


# --------------------------------------------------------------------------
# Mock data (no keys needed)
# --------------------------------------------------------------------------
def mock_bars(symbols, seed=42, periods=80, ohlc=False):
    rng = random.Random(seed)
    rows = []
    days = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=periods)
    for sym in symbols:
        price = rng.uniform(50, 600)
        drift = rng.uniform(-0.002, 0.003)
        vol = rng.uniform(0.01, 0.03)
        for d in days:
            prev = price
            price *= 1 + rng.gauss(drift, vol)
            row = {"symbol": sym, "timestamp": d, "close": round(price, 2), "volume": int(rng.uniform(5e6, 6e7))}
            if ohlc:
                row.update(open=round(prev, 2), high=round(max(prev, price) * (1 + abs(rng.gauss(0, vol / 2))), 2),
                           low=round(min(prev, price) * (1 - abs(rng.gauss(0, vol / 2))), 2))
            rows.append(row)
    return pd.DataFrame(rows)


def mock_news(symbols):
    return [
        {"time": "mock", "tickers": [symbols[0]], "headline": f"{symbols[0]} beats quarterly revenue estimates (MOCK)"},
        {"time": "mock", "tickers": [symbols[-1]], "headline": f"Regulator opens inquiry into {symbols[-1]} (MOCK)"},
    ]


# --------------------------------------------------------------------------
# Turn raw bars into a small table of signals per ticker
# --------------------------------------------------------------------------
def build_snapshot(bars):
    rows = []
    for sym, g in bars.sort_values("timestamp").groupby("symbol"):
        c = g["close"].reset_index(drop=True)
        v = g["volume"].reset_index(drop=True)
        if len(c) < 51:
            continue
        rets = c.pct_change()
        rows.append({
            "ticker": sym,
            "last_close": round(float(c.iloc[-1]), 2),
            "ret_1d_%": round(float(rets.iloc[-1]) * 100, 2),
            "ret_5d_%": round(float(c.iloc[-1] / c.iloc[-6] - 1) * 100, 2),
            "ret_20d_%": round(float(c.iloc[-1] / c.iloc[-21] - 1) * 100, 2),
            "vol_20d_ann_%": round(float(rets.tail(20).std() * (252 ** 0.5)) * 100, 1),
            "vs_50d_ma_%": round(float(c.iloc[-1] / c.tail(50).mean() - 1) * 100, 2),
            "volume_vs_20d_avg": round(float(v.iloc[-1] / v.tail(20).mean()), 2),
        })
    return pd.DataFrame(rows).set_index("ticker")


def get_market_snapshot(symbols, mock=False):
    """Returns (signals_table, headlines, as_of_date)."""
    if mock:
        bars, news = mock_bars(symbols), mock_news(symbols)
    else:
        bars, news = fetch_bars(symbols), fetch_news(symbols)
    as_of = str(pd.to_datetime(bars["timestamp"]).max().date())
    return build_snapshot(bars), news, as_of
