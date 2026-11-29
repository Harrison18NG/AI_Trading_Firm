"""Indicator maths on known series."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import indicators as ind  # noqa: E402

# Wilder's classic RSI example series (as used by StockCharts).
# Worked by hand: first 14 changes give avg gain 3.34/14 = 0.23857, avg loss 1.40/14 = 0.10000
#   -> RS 2.3857 -> RSI 70.46 (StockCharts shows 70.53 because it rounds the averages first).
# Next change -0.28: gain (0.23857*13 + 0)/14 = 0.22153, loss (0.1*13 + 0.28)/14 = 0.11286 -> RSI 66.25.
WILDER = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28,
          46.28, 46.00, 46.03, 46.41, 46.22, 45.64]


def test_rsi_wilder_reference():
    r = ind.rsi(pd.Series(WILDER))
    assert r.iloc[:14].isna().all()
    assert r.iloc[14] == pytest.approx(70.46, abs=0.01)
    assert r.iloc[15] == pytest.approx(66.25, abs=0.01)


def test_rsi_extremes():
    assert ind.rsi(pd.Series([10.0] * 30)).iloc[-1] == 50
    assert ind.rsi(pd.Series(np.arange(1, 31, dtype=float))).iloc[-1] == 100
    assert ind.rsi(pd.Series(np.arange(30, 0, -1, dtype=float))).iloc[-1] == 0


def test_macd_linear_trend_converges():
    # For c_t = t an EMA with span n lags by (n-1)/2, so MACD -> 12.5 - 5.5 = 7 and the histogram -> 0
    m = ind.macd(pd.Series(np.arange(400, dtype=float)))
    assert m["macd"].iloc[-1] == pytest.approx(7.0, abs=1e-6)
    assert m["signal"].iloc[-1] == pytest.approx(7.0, abs=1e-6)
    assert m["hist"].iloc[-1] == pytest.approx(0.0, abs=1e-6)
    flat = ind.macd(pd.Series([5.0] * 50))
    assert (flat.abs() < 1e-12).all().all()


def test_bollinger():
    flat = ind.bollinger(pd.Series([10.0] * 25))
    assert flat["upper"].iloc[-1] == flat["lower"].iloc[-1] == flat["mid"].iloc[-1] == 10
    alt = ind.bollinger(pd.Series([1.0, -1.0] * 15))   # mean 0, population std 1
    assert alt["mid"].iloc[-1] == pytest.approx(0)
    assert alt["upper"].iloc[-1] == pytest.approx(2)
    assert alt["lower"].iloc[-1] == pytest.approx(-2)
    assert alt["pct_b"].iloc[-1] == pytest.approx(0.25)   # last close -1 on a -2..+2 band
    assert alt["mid"].iloc[:19].isna().all()


def test_atr_and_true_range():
    c = pd.Series([100.0] * 30)
    assert ind.atr(c + 1, c - 1, c).iloc[-1] == pytest.approx(2)
    # a gap up: high-low is 1, but the distance from the previous close is larger
    tr = ind.true_range(pd.Series([10.0, 15.5]), pd.Series([9.0, 14.5]), pd.Series([9.5, 15.0]))
    assert tr.iloc[0] == pytest.approx(1.0) and tr.iloc[1] == pytest.approx(6.0)
    assert ind.atr(c + 1, c - 1, c).iloc[:13].isna().all()


def _zigzag(points, steps=10):
    out = []
    for a, b in zip(points, points[1:]):
        out += list(np.linspace(a, b, steps, endpoint=False))
    return pd.Series(out + [points[-1]], dtype=float)


def test_support_resistance_on_zigzag():
    c = _zigzag([100, 110, 90, 120, 95, 100])
    sr = ind.support_resistance(c, c, c, window=5)
    assert sr["price"] == 100
    assert sr["resistance"] == [110, 120]
    assert sr["support"] == [95, 90]
    assert sr["high_52w"] == 120 and sr["low_52w"] == 90


def test_cluster_and_cross():
    assert ind.cluster_levels([105, 100, 100.5]) == [100.25, 105]
    hist = pd.Series([-1, -0.5, 0.2, 0.4, 0.6])
    assert ind.last_cross(hist) == (1, 2)
    assert ind.last_cross(pd.Series([1.0, 2.0])) == (0, None)


def test_rebase():
    a = pd.Series([50.0, 55.0, 60.0])
    b = pd.Series([10.0, 10.0, 12.0])
    r = ind.rebase({"A": a, "B": b}, 3)
    assert r.iloc[0].tolist() == [100, 100] and r.iloc[-1].tolist() == [120, 120]
