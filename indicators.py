"""Technical indicators as pure functions (pandas in, pandas/plain data out). No network, no state.

Conventions follow the standard definitions:
- RSI(14) and ATR(14) use Wilder's smoothing (first value = simple average of the first n, then
  avg = (prev * (n - 1) + new) / n).
- MACD(12, 26, 9): EMA12 - EMA26, signal = EMA9 of MACD, histogram = MACD - signal.
- Bollinger(20, 2): 20-day simple average +/- 2 population standard deviations.
"""
import numpy as np
import pandas as pd


def _wilder(values, n):
    """Wilder's smoothing of a series; NaN until n values are available."""
    v = pd.Series(values, dtype=float)
    out = pd.Series(np.nan, index=v.index)
    valid = v.dropna()
    if len(valid) < n:
        return out
    start = v.index.get_loc(valid.index[n - 1])
    avg = valid.iloc[:n].mean()
    out.iloc[start] = avg
    for i in range(start + 1, len(v)):
        x = v.iloc[i]
        if not np.isnan(x):
            avg = (avg * (n - 1) + x) / n
        out.iloc[i] = avg
    return out


def rsi(close, n=14):
    """Relative Strength Index, 0-100. A flat series (no gains, no losses) is 50."""
    c = pd.Series(close, dtype=float)
    delta = c.diff()
    gain = _wilder(delta.clip(lower=0), n)
    loss = _wilder((-delta).clip(lower=0), n)
    out = pd.Series(np.nan, index=c.index)
    both = gain.notna() & loss.notna()
    g, l_ = gain[both], loss[both]
    vals = np.where(l_ == 0, np.where(g == 0, 50.0, 100.0), 100 - 100 / (1 + g / l_.replace(0, np.nan)))
    out[both] = vals
    return out


def ema(series, span):
    return pd.Series(series, dtype=float).ewm(span=span, adjust=False).mean()


def macd(close, fast=12, slow=26, signal=9):
    """DataFrame with columns macd, signal, hist."""
    c = pd.Series(close, dtype=float)
    line = ema(c, fast) - ema(c, slow)
    sig = ema(line, signal)
    return pd.DataFrame({"macd": line, "signal": sig, "hist": line - sig})


def bollinger(close, n=20, k=2.0):
    """DataFrame with mid, upper, lower, pct_b (0 = on lower band, 1 = on upper band) and width (% of mid)."""
    c = pd.Series(close, dtype=float)
    mid = c.rolling(n).mean()
    sd = c.rolling(n).std(ddof=0)
    upper, lower = mid + k * sd, mid - k * sd
    span = (upper - lower).replace(0, np.nan)
    return pd.DataFrame({"mid": mid, "upper": upper, "lower": lower,
                         "pct_b": (c - lower) / span, "width": (upper - lower) / mid * 100})


def true_range(high, low, close):
    h, l_, c = (pd.Series(x, dtype=float) for x in (high, low, close))
    prev = c.shift(1)
    return pd.concat([h - l_, (h - prev).abs(), (l_ - prev).abs()], axis=1).max(axis=1, skipna=True)


def atr(high, low, close, n=14):
    """Average True Range (Wilder). The first bar's true range is simply high - low."""
    return _wilder(true_range(high, low, close), n)


def swing_points(high, low, window=5):
    """Indices of swing highs/lows: a bar whose high (low) is the highest (lowest) of the
    `window` bars on each side. Returns (highs: list of (index, price), lows: list of (index, price))."""
    h, l_ = pd.Series(high, dtype=float), pd.Series(low, dtype=float)
    highs, lows = [], []
    for i in range(window, len(h) - window):
        seg_h, seg_l = h.iloc[i - window:i + window + 1], l_.iloc[i - window:i + window + 1]
        if h.iloc[i] == seg_h.max() and (seg_h == h.iloc[i]).sum() == 1:
            highs.append((h.index[i], float(h.iloc[i])))
        if l_.iloc[i] == seg_l.min() and (seg_l == l_.iloc[i]).sum() == 1:
            lows.append((l_.index[i], float(l_.iloc[i])))
    return highs, lows


def cluster_levels(prices, tolerance_pct=1.0):
    """Merge price levels within tolerance_pct of each other (averaged), sorted ascending."""
    out = []
    for p in sorted(prices):
        if out and abs(p / out[-1][-1] - 1) * 100 <= tolerance_pct:
            out[-1].append(p)
        else:
            out.append([p])
    return [round(sum(g) / len(g), 2) for g in out]


def support_resistance(high, low, close, lookback=126, window=5, n_levels=3, tolerance_pct=1.0):
    """Nearest support (below price) and resistance (above price) from swing highs and lows of the last
    `lookback` bars, plus the 52-week high/low. Levels are clustered so near-duplicates count once."""
    h, l_, c = (pd.Series(x, dtype=float).reset_index(drop=True) for x in (high, low, close))
    if len(c) == 0:
        return {"price": None, "support": [], "resistance": [], "high_52w": None, "low_52w": None}
    price = float(c.iloc[-1])
    sh, sl = swing_points(h.tail(lookback), l_.tail(lookback), window)
    levels = cluster_levels([p for _, p in sh] + [p for _, p in sl], tolerance_pct)
    support = sorted([x for x in levels if x < price], reverse=True)[:n_levels]
    resistance = sorted([x for x in levels if x > price])[:n_levels]
    return {"price": round(price, 2), "support": support, "resistance": resistance,
            "high_52w": round(float(h.tail(252).max()), 2), "low_52w": round(float(l_.tail(252).min()), 2)}


def last_cross(hist):
    """(+1 bullish / -1 bearish, bars ago) of the latest MACD histogram sign change, or (0, None)."""
    s = np.sign(pd.Series(hist, dtype=float).dropna())
    s = s[s != 0]
    if len(s) < 2:
        return 0, None
    changes = np.where(s.values[1:] != s.values[:-1])[0]
    if not len(changes):
        return 0, None
    i = changes[-1] + 1
    return int(s.values[i]), int(len(s) - 1 - i)


def rebase(series_by_name, n_bars):
    """Last n_bars of each series rebased to 100 on the first common date. DataFrame."""
    df = pd.concat(series_by_name, axis=1).dropna().tail(n_bars)
    return df / df.iloc[0] * 100 if len(df) else df
