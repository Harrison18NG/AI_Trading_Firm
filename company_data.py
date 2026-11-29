"""Everything about one company, for the Workspace page and the Analyst.

- Profile, key stats and financial statements: yfinance (free, unofficial Yahoo Finance data).
- Live price, chart bars and news: Alpaca (free IEX feed).

Every function has a mock version so the app works without keys or internet.
Anything that fails returns None/empty instead of crashing the page.
"""
import math
import random
from datetime import datetime, timedelta, timezone

import pandas as pd

import config

# Chart ranges: label -> (bar size, calendar days to load)
RANGES = {
    "1D": ("5Min", 4), "1W": ("30Min", 9), "1M": ("1Day", 35), "3M": ("1Day", 100),
    "6M": ("1Day", 190), "1Y": ("1Day", 380), "5Y": ("1Week", 1850),
}


def _num(x):
    try:
        x = float(x)
        return None if math.isnan(x) else x
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------
# Profile + key stats (yfinance)
# --------------------------------------------------------------------------
PROFILE_FIELDS = {
    "name": "longName", "sector": "sector", "industry": "industry", "exchange": "exchange",
    "website": "website", "employees": "fullTimeEmployees", "summary": "longBusinessSummary",
    "country": "country", "currency": "currency", "quote_type": "quoteType",
    "market_cap": "marketCap", "pe_ttm": "trailingPE", "pe_fwd": "forwardPE", "eps_ttm": "trailingEps",
    "price_to_book": "priceToBook", "dividend_yield": "trailingAnnualDividendYield", "beta": "beta",
    "high_52w": "fiftyTwoWeekHigh", "low_52w": "fiftyTwoWeekLow", "avg_volume": "averageVolume",
    "profit_margin": "profitMargins", "operating_margin": "operatingMargins", "gross_margin": "grossMargins",
    "revenue_growth": "revenueGrowth", "earnings_growth": "earningsGrowth", "roe": "returnOnEquity",
    "debt_to_equity": "debtToEquity", "free_cash_flow": "freeCashflow", "total_revenue": "totalRevenue",
    "analyst_target": "targetMeanPrice", "analyst_rating": "recommendationKey",
    "analyst_count": "numberOfAnalystOpinions",
    "ev_to_ebitda": "enterpriseToEbitda", "inst_pct": "heldPercentInstitutions", "insider_pct": "heldPercentInsiders",
    "current_price": "currentPrice",
}


MOCK_SECTORS = {   # realistic sectors for common tickers in mock mode (so sector-based features can be tested)
    "AAPL": ("Technology", "Consumer Electronics"), "MSFT": ("Technology", "Software - Infrastructure"),
    "NVDA": ("Technology", "Semiconductors"), "AMD": ("Technology", "Semiconductors"),
    "AVGO": ("Technology", "Semiconductors"), "GOOGL": ("Communication Services", "Internet Content & Information"),
    "META": ("Communication Services", "Internet Content & Information"), "AMZN": ("Consumer Cyclical", "Internet Retail"),
    "TSLA": ("Consumer Cyclical", "Auto Manufacturers"), "JPM": ("Financial Services", "Banks - Diversified"),
    "XOM": ("Energy", "Oil & Gas Integrated"), "UNH": ("Healthcare", "Healthcare Plans"),
    "COST": ("Consumer Defensive", "Discount Stores"), "WMT": ("Consumer Defensive", "Discount Stores"),
}
_MOCK_SECTOR_LIST = [("Technology", "Software - Application"), ("Healthcare", "Drug Manufacturers"),
                     ("Financial Services", "Banks - Regional"), ("Energy", "Oil & Gas E&P"),
                     ("Industrials", "Specialty Industrial Machinery"), ("Consumer Defensive", "Packaged Foods"),
                     ("Utilities", "Utilities - Regulated Electric")]


def get_profile(ticker, mock=False):
    ticker = ticker.upper()
    if mock:
        rng = random.Random(ticker)
        if ticker in ("SPY", "QQQ", "IWM", "DIA") or (ticker.startswith("XL") and len(ticker) <= 4):
            sector, industry = None, None   # funds have no sector
        else:
            sector, industry = MOCK_SECTORS.get(ticker) or _MOCK_SECTOR_LIST[sum(map(ord, ticker)) % len(_MOCK_SECTOR_LIST)]
        return {"ticker": ticker, "name": f"{ticker} Holdings Inc. (MOCK)", "sector": sector,
                "industry": industry, "exchange": "NASDAQ", "website": "https://example.com",
                "employees": rng.randint(5_000, 200_000), "country": "United States", "currency": "USD",
                "quote_type": "EQUITY",
                "summary": f"{ticker} is a mock company used to test the app. It designs, builds and sells "
                           "products and services. None of these numbers are real.",
                "market_cap": rng.uniform(5e10, 3e12), "pe_ttm": rng.uniform(12, 60), "pe_fwd": rng.uniform(10, 45),
                "eps_ttm": rng.uniform(1, 15), "price_to_book": rng.uniform(2, 30), "dividend_yield": rng.uniform(0, 3),
                "beta": rng.uniform(0.6, 2), "high_52w": None, "low_52w": None, "avg_volume": rng.uniform(5e6, 8e7),
                "profit_margin": rng.uniform(0.05, 0.4), "operating_margin": rng.uniform(0.08, 0.45),
                "gross_margin": rng.uniform(0.3, 0.75), "revenue_growth": rng.uniform(-0.05, 0.4),
                "earnings_growth": rng.uniform(-0.2, 0.6), "roe": rng.uniform(0.05, 0.6),
                "debt_to_equity": rng.uniform(10, 200), "free_cash_flow": rng.uniform(1e9, 9e10),
                "total_revenue": rng.uniform(1e10, 4e11), "analyst_target": None, "analyst_rating": "buy",
                "analyst_count": rng.randint(10, 50), "ev_to_ebitda": rng.uniform(8, 40),
                "inst_pct": rng.uniform(0.4, 0.9), "insider_pct": rng.uniform(0.001, 0.1), "current_price": None,
                "source": "mock"}
    try:
        import yfinance as yf

        info = yf.Ticker(ticker).get_info() or {}
    except Exception:
        return None
    if not info or not (info.get("longName") or info.get("shortName")):
        return None
    out = {"ticker": ticker, "source": "Yahoo Finance via yfinance"}
    for k, src in PROFILE_FIELDS.items():
        v = info.get(src)
        out[k] = v if isinstance(v, str) or v is None else _num(v)
    out["name"] = out["name"] or info.get("shortName")
    if out["dividend_yield"] is not None:   # fraction -> percent
        out["dividend_yield"] *= 100
    return out


def get_financials(ticker, mock=False):
    """Annual income statement summary: DataFrame indexed by fiscal year (oldest first)."""
    ticker = ticker.upper()
    if mock:
        rng = random.Random(ticker + "fin")
        rev = rng.uniform(2e10, 2e11)
        rows = []
        for y in range(2022, 2026):
            rev *= 1 + rng.uniform(-0.03, 0.25)
            gm = rng.uniform(0.4, 0.6)
            om = gm - rng.uniform(0.1, 0.2)
            rows.append({"year": str(y), "revenue": rev, "gross_profit": rev * gm,
                         "operating_income": rev * om, "net_income": rev * (om - 0.05)})
        return pd.DataFrame(rows).set_index("year")
    try:
        import yfinance as yf

        df = yf.Ticker(ticker).income_stmt
    except Exception:
        return pd.DataFrame()
    if df is None or df.empty:
        return pd.DataFrame()
    pick = {"Total Revenue": "revenue", "Gross Profit": "gross_profit",
            "Operating Income": "operating_income", "Net Income": "net_income"}
    rows = df.loc[[r for r in pick if r in df.index]].rename(index=pick).T
    rows.index = [str(pd.Timestamp(c).year) for c in rows.index]
    rows = rows.apply(pd.to_numeric, errors="coerce").dropna(how="all").sort_index()
    return rows


# --------------------------------------------------------------------------
# Live price (Alpaca IEX)
# --------------------------------------------------------------------------
def get_quote(ticker, mock=False):
    """Latest trade + previous close. Returns dict(price, prev_close, change, change_pct, time)."""
    ticker = ticker.upper()
    if mock:
        bars = mock_chart(ticker, "1M")
        prev, last = float(bars["close"].iloc[-2]), float(bars["close"].iloc[-1])
        last *= 1 + random.uniform(-0.002, 0.002)
        return {"price": last, "prev_close": prev, "change": last - prev,
                "change_pct": (last / prev - 1) * 100, "time": datetime.now(timezone.utc)}
    from alpaca.data.enums import DataFeed
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest, StockLatestTradeRequest
    from alpaca.data.timeframe import TimeFrame

    client = StockHistoricalDataClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY)
    trade = client.get_stock_latest_trade(StockLatestTradeRequest(symbol_or_symbols=ticker, feed=DataFeed.IEX))[ticker]
    daily = client.get_stock_bars(StockBarsRequest(
        symbol_or_symbols=ticker, timeframe=TimeFrame.Day, feed=DataFeed.IEX,
        start=datetime.now(timezone.utc) - timedelta(days=10))).df.reset_index()
    daily = daily[pd.to_datetime(daily["timestamp"]).dt.date < pd.Timestamp(trade.timestamp).date()]
    prev = float(daily["close"].iloc[-1]) if len(daily) else float(trade.price)
    price = float(trade.price)
    return {"price": price, "prev_close": prev, "change": price - prev,
            "change_pct": (price / prev - 1) * 100 if prev else 0.0, "time": trade.timestamp}


# --------------------------------------------------------------------------
# Chart bars (Alpaca IEX)
# --------------------------------------------------------------------------
def get_chart(ticker, rng="6M", mock=False):
    """OHLCV DataFrame indexed by timestamp, plus 20/50/200 moving averages (daily ranges only)."""
    ticker = ticker.upper()
    size, days = RANGES[rng]
    if mock:
        df = mock_chart(ticker, rng)
    else:
        from alpaca.data.enums import DataFeed
        from alpaca.data.historical import StockHistoricalDataClient
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

        unit = {"Min": TimeFrameUnit.Minute, "Day": TimeFrameUnit.Day, "Week": TimeFrameUnit.Week}
        amount = int("".join(ch for ch in size if ch.isdigit()))
        tf = TimeFrame(amount, unit[size.lstrip("0123456789")])
        extra = 300 if size == "1Day" else 0   # load extra history so the 200-day average starts on time
        client = StockHistoricalDataClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY)
        df = client.get_stock_bars(StockBarsRequest(
            symbol_or_symbols=ticker, timeframe=tf, feed=DataFeed.IEX,
            start=datetime.now(timezone.utc) - timedelta(days=days + extra))).df
        if df.empty:
            return df
        df = df.reset_index().set_index("timestamp")[["open", "high", "low", "close", "volume"]]
    if size == "1Day":
        for n in (20, 50, 200):
            df[f"MA{n}"] = df["close"].rolling(n).mean()
        df = df[df.index >= df.index.max() - pd.Timedelta(days=days)]
    if size.endswith("Min"):   # intraday: keep only the latest session(s)
        sessions = sorted({t.date() for t in df.index})
        keep = sessions[-1:] if rng == "1D" else sessions[-5:]
        df = df[[t.date() in keep for t in df.index]]
    return df


def mock_chart(ticker, rng="6M"):
    size, days = RANGES[rng]
    r = random.Random(ticker)
    price = r.uniform(50, 600)
    if size.endswith("Min"):
        step = int(size[:-3])
        end = pd.Timestamp.now(tz="UTC").floor("D") + pd.Timedelta(hours=20)
        idx = pd.date_range(end=end, periods=int(6.5 * 60 / step) * (1 if rng == "1D" else 5), freq=f"{step}min")
        vol = 0.003
    else:
        n = 1850 + 300 if size == "1Day" else days // 7   # same path for every daily range
        idx = pd.bdate_range(end=pd.Timestamp.today(tz="UTC").normalize(), periods=n,
                             freq="B" if size == "1Day" else "W-FRI")
        vol = 0.018 if size == "1Day" else 0.04
    rows = []
    for t in idx:
        o = price
        price *= 1 + r.gauss(0.0004, vol)
        hi, lo = max(o, price) * (1 + abs(r.gauss(0, vol / 2))), min(o, price) * (1 - abs(r.gauss(0, vol / 2)))
        rows.append({"timestamp": t, "open": o, "high": hi, "low": lo, "close": price,
                     "volume": r.uniform(2e6, 4e7)})
    return pd.DataFrame(rows).set_index("timestamp")


# --------------------------------------------------------------------------
# News (Alpaca)
# --------------------------------------------------------------------------
def get_news(ticker, days=14, limit=30, mock=False):
    ticker = ticker.upper()
    if mock:
        now = datetime.now(timezone.utc)
        return [{"time": now - timedelta(hours=h), "headline": f"{ticker} mock headline #{i + 1}",
                 "summary": "Mock news item for testing.", "source": "mock", "url": "https://example.com"}
                for i, h in enumerate((2, 9, 30, 55))]
    from alpaca.data.historical.news import NewsClient
    from alpaca.data.requests import NewsRequest

    res = NewsClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY).get_news(
        NewsRequest(symbols=ticker, limit=limit, start=datetime.now(timezone.utc) - timedelta(days=days)))
    items = res.data.get("news", []) if hasattr(res, "data") else []
    return [{"time": getattr(n, "created_at", None), "headline": getattr(n, "headline", ""),
             "summary": getattr(n, "summary", ""), "source": getattr(n, "source", ""),
             "url": getattr(n, "url", "")} for n in items]
