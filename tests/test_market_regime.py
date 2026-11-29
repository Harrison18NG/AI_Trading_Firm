"""Rule-based market regime: clear risk-on, clear risk-off, neutral, and missing data."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import market_pulse as mp  # noqa: E402


def make_data(spy50=3.0, spy200=8.0, vix=13.0, vix_1m=-25.0, cyc=4.0, dfn=0.5, breadth50=75.0, tnx_1m=-0.05):
    sectors = {t: {"ticker": t, "name": n, "ok": True, "chg_20d": cyc if t in mp.CYCLICALS else dfn,
                   "rel_20d_vs_spy": (cyc if t in mp.CYCLICALS else dfn) - 2}
               for t, n in mp.SECTORS.items()}
    return {
        "as_of": "2026-11-27",
        "indices": {"SPY": {"ticker": "SPY", "ok": True, "vs_50d": spy50, "vs_200d": spy200}},
        "sectors": sectors,
        "macro": {"^VIX": {"ok": vix is not None, "last": vix, "chg_1m": vix_1m},
                  "^TNX": {"ok": True, "last": 4.2, "chg_1m_abs": tnx_1m}},
        "breadth": {"pct_above_50d": breadth50, "n_50d": 12},
    }


def points(regime):
    return {s["name"]: s["points"] for s in regime["signals"]}


def test_clear_risk_on():
    r = mp.market_regime(make_data())
    assert r["label"] == "Risk-on"
    assert r["score"] == 6          # every signal +1 except yields (falling yields are not scored)
    assert r["summary"].startswith("Risk-on:")
    assert r["n_scored"] == 7


def test_clear_risk_off():
    r = mp.market_regime(make_data(spy50=-4, spy200=-2, vix=30, vix_1m=45, cyc=-5, dfn=1, breadth50=20,
                                   tnx_1m=0.40))
    assert r["label"] == "Risk-off"
    assert r["score"] == -7
    assert "defensives leading" in r["summary"] or "SPY below" in r["summary"]
    assert points(r)["10Y yield 1-month change"] == -1


def test_neutral_mixed():
    # SPY above both averages (+2) but VIX stressed and rising, defensives leading (-3), breadth mixed
    r = mp.market_regime(make_data(spy50=2, spy200=5, vix=26, vix_1m=30, cyc=-2, dfn=1, breadth50=50))
    assert r["score"] == -1
    assert r["label"] == "Neutral"
    assert r["summary"].startswith("Neutral")


def test_band_around_moving_average_scores_zero():
    r = mp.market_regime(make_data(spy50=0.2, spy200=-0.3))
    assert points(r)["SPY vs 50-day average"] == 0
    assert points(r)["SPY vs 200-day average"] == 0


def test_vix_unavailable_does_not_crash():
    data = make_data(vix=None)
    data["macro"]["^VIX"] = {"ok": False}
    r = mp.market_regime(data)
    p = points(r)
    assert p["VIX level"] == 0 and p["VIX 1-month change"] == 0
    assert r["n_scored"] == 5
    assert r["label"] == "Risk-on"   # the other signals still decide


def test_everything_missing():
    r = mp.market_regime({})
    assert r["score"] == 0
    assert r["n_scored"] == 0
    assert r["label"] == "Neutral"
    assert r["summary"].startswith("Unavailable")


def test_thresholds_can_be_tuned():
    data = make_data(spy50=-1, spy200=-1, vix=18, vix_1m=0, cyc=1, dfn=1, breadth50=50, tnx_1m=0)
    assert mp.market_regime(data)["label"] == "Risk-off"                      # score -2
    assert mp.market_regime(data, {"risk_off_score": -3})["label"] == "Neutral"


def test_price_metrics_and_breadth():
    idx = pd.bdate_range("2026-01-01", periods=250)
    up = pd.Series(range(100, 350), index=idx, dtype=float)
    down = pd.Series(range(350, 100, -1), index=idx, dtype=float)
    m = mp.price_metrics(up, spy_closes=up)
    assert m["chg_1d"] > 0 and m["vs_50d"] > 0 and m["vs_200d"] > 0
    assert m["rel_20d_vs_spy"] == 0
    assert len(m["spark"]) == mp.SPARK_DAYS
    b = mp.breadth(pd.DataFrame({"UP": up, "DOWN": down}), ["UP", "DOWN", "MISSING"])
    assert b["n"] == 2 and b["advancers"] == 1 and b["decliners"] == 1
    assert b["pct_above_50d"] == 50.0 and b["below_50d"] == ["DOWN"]
    assert mp.price_metrics(pd.Series([1.0])) is None


def test_mock_pulse_end_to_end():
    data = mp.get_pulse(["AAPL", "MSFT", "SPY"], mock=True)
    assert data["regime"]["label"] in ("Risk-on", "Neutral", "Risk-off")
    assert len(data["sectors"]) == 11 and all(s["ok"] for s in data["sectors"].values())
    block = mp.research_context(data)
    assert block.startswith("MARKET CONTEXT") and "Leading sectors" in block


@pytest.mark.parametrize("value", [42.5, 4.25])
def test_ten_year_yield_scale(value):
    s = pd.Series([value * 0.99, value], index=pd.bdate_range("2026-11-26", periods=2))
    assert mp.macro_metrics(s, "yield")["last"] == pytest.approx(4.25, rel=0.01)
