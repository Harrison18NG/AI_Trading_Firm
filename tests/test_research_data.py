"""research_data: peer fallback, peer median, missing-data handling, mock mode, Analyst earnings rule."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import research_data as rd  # noqa: E402
from agents import analyst  # noqa: E402

PROFILES = {
    "NVDA": {"sector": "Technology", "industry": "Semiconductors"},
    "AMD": {"sector": "Technology", "industry": "Semiconductors"},
    "MSFT": {"sector": "Technology", "industry": "Software - Infrastructure"},
    "JPM": {"sector": "Financial Services", "industry": "Banks - Diversified"},
    "SPY": None,
}


def prof(sym):
    return PROFILES.get(sym)


# ---- peers -------------------------------------------------------------------------
def test_peer_fallback_order():
    wl = ["NVDA", "AMD", "MSFT", "JPM", "SPY"]
    r = rd.get_peers("NVDA", profile_fn=prof, watchlist=wl, peer_file={"NVDA": ["AVGO", "NVDA", "TSM"]})
    assert r["source"] == "peers.json" and r["peers"] == ["AVGO", "TSM"] and r["etf"] == "XLK"

    r = rd.get_peers("NVDA", profile_fn=prof, watchlist=wl, peer_file={})
    assert r["source"] == "watchlist, same industry" and r["peers"] == ["AMD"]

    r = rd.get_peers("NVDA", profile_fn=prof, watchlist=["MSFT", "JPM"], peer_file={})
    assert r["source"] == "watchlist, same sector" and r["peers"] == ["MSFT"]

    r = rd.get_peers("NVDA", profile_fn=prof, watchlist=["JPM", "SPY"], peer_file={})
    assert r["source"] == "sector ETF only" and r["peers"] == ["XLK"]

    r = rd.get_peers("SPY", profile_fn=prof, watchlist=wl, peer_file={})
    assert r["source"] == "none found" and r["peers"] == []


def test_peer_profile_failure_does_not_crash():
    def boom(sym):
        raise RuntimeError("yfinance down")
    r = rd.get_peers("ZZZZ", profile_fn=boom, watchlist=["AAPL"], peer_file={})
    assert r["peers"] == [] and r["source"] == "none found"


def test_compare_to_median_directions():
    rows = [{"ticker": "T", "ret_1m": 5.0, "debt_equity": 50.0, "pe_ttm": 30.0},
            {"ticker": "A", "ret_1m": 1.0, "debt_equity": 20.0, "pe_ttm": 10.0},
            {"ticker": "B", "ret_1m": 3.0, "debt_equity": 40.0, "pe_ttm": 20.0}]
    med, cmp = rd.compare_to_median(rows, "T")
    assert med["ret_1m"] == 2.0 and med["debt_equity"] == 30.0   # the ticker itself is excluded
    assert cmp["ret_1m"]["vs"] == "above" and cmp["ret_1m"]["verdict"] == "better"
    assert cmp["debt_equity"]["vs"] == "above" and cmp["debt_equity"]["verdict"] == "worse"
    assert cmp["pe_ttm"]["vs"] == "above" and cmp["pe_ttm"]["verdict"] is None   # valuation stays neutral
    assert cmp["roe"]["value"] is None and cmp["roe"]["verdict"] is None


def test_save_peers_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(rd, "PEERS_PATH", tmp_path / "peers.json")
    assert rd.save_peers("abc", ["x", "abc", "Y", "x"]) == ["X", "Y"]
    assert rd.load_peer_file() == {"ABC": ["X", "Y"]}
    rd.save_peers("ABC", [])
    assert rd.load_peer_file() == {}


def test_pe_history():
    idx = pd.bdate_range("2021-01-01", "2025-12-31")
    closes = pd.Series(100.0, index=idx)
    eps = {"2022-12-30": 5.0, "2023-12-29": 4.0, "2024-12-31": 2.0, "2025-12-31": -1.0}
    pe = rd.pe_from_history(eps, closes, current_pe=30.0)
    assert [p["pe"] for p in pe["points"]] == [20.0, 25.0, 50.0]   # negative EPS skipped
    assert pe["min"] == 20 and pe["max"] == 50 and pe["position_pct"] == pytest.approx(33.0)
    assert rd.pe_from_history({"2024-12-31": 2.0}, closes) is None   # fewer than 3 points


# ---- earnings ------------------------------------------------------------------------
def _closes():
    idx = pd.bdate_range("2026-01-01", "2026-03-31")
    return pd.Series(np.linspace(100, 130, len(idx)), index=idx)


def test_missing_earnings_returns_none():
    assert rd.earnings_from_frames(None) is None
    assert rd.earnings_from_frames(pd.DataFrame()) is None


def test_earnings_with_missing_fields():
    tz = "America/New_York"
    df = pd.DataFrame({"EPS Estimate": [np.nan, np.nan, 1.0], "Reported EPS": [np.nan, 1.1, 0.9]},
                      index=pd.DatetimeIndex([pd.Timestamp("2026-05-01 16:00", tz=tz),
                                              pd.Timestamp("2026-02-02 16:00", tz=tz),
                                              pd.Timestamp("2026-01-05 07:00", tz=tz)]))
    e = rd.earnings_from_frames(df, _closes(), today="2026-04-28")
    assert e["next_date"] == "2026-05-01" and e["days_until"] == 3 and e["trading_days_until"] == 3
    assert e["n"] == 2
    q_feb, q_jan = e["quarters"]
    assert q_feb["surprise_pct"] is None and q_feb["beat"] is None     # no estimate: no crash
    assert q_jan["surprise_pct"] == pytest.approx(-10.0) and q_jan["beat"] is False
    assert e["beat_rate"] == 0 and e["avg_surprise"] == pytest.approx(-10.0)
    assert q_jan["time"] == "before open" and q_feb["time"] == "after close"


def test_reaction_move_timing():
    c = pd.Series([100.0, 110.0, 121.0], index=pd.to_datetime(["2026-03-02", "2026-03-03", "2026-03-04"]))
    after = pd.Timestamp("2026-03-03 16:05")
    before = pd.Timestamp("2026-03-03 07:00")
    assert rd.reaction_move(after, c) == pytest.approx(10.0)    # reacts on 03-04 vs 03-03
    assert rd.reaction_move(before, c) == pytest.approx(10.0)   # reacts on 03-03 vs 03-02
    assert rd.reaction_move(pd.Timestamp("2026-03-04 16:00"), c) is None   # no next session yet


def test_only_calendar_date():
    e = rd.earnings_from_frames(None, today="2026-04-01", calendar_dates=[pd.Timestamp("2026-04-20").date()])
    assert e["next_date"] == "2026-04-20" and e["quarters"] == [] and e["beat_rate"] is None


# ---- ownership -----------------------------------------------------------------------
def test_ownership_missing_and_classification():
    assert rd.ownership_from_frames(None, None, None) is None
    ins = pd.DataFrame([
        {"Shares": 100, "Value": 1000, "Text": "Purchase at price 10.00 per share.", "Start Date": "2026-03-01"},
        {"Shares": 300, "Value": 6000, "Text": "Sale at price 20.00 per share.", "Start Date": "2026-03-02"},
        {"Shares": 50, "Value": 0, "Text": "Stock Award(Grant) at price 0.00 per share.", "Start Date": "2026-03-03"},
        {"Shares": 999, "Value": 9999, "Text": "Sale at price 1 per share.", "Start Date": "2025-01-01"},  # too old
    ])
    o = rd.ownership_from_frames(None, None, ins, today="2026-04-01")
    s = o["insider_summary"]
    assert (s["buys"], s["sells"], s["n_other"]) == (1, 1, 1)
    assert s["net_shares"] == -200 and s["net_value"] == -5000


# ---- mock mode -----------------------------------------------------------------------
def test_mock_research_pack():
    p = rd.research_pack("NVDA", mock=True)
    assert p["peers"]["peers"]["source"] == "peers.json"
    assert p["earnings"]["n"] == 8 and p["earnings"]["next_date"]
    assert p["technicals"]["rsi"] is not None and len(p["technicals"]["chart"]) > 60
    assert p["ownership"]["holders"]
    for key in ("peers", "earnings", "technicals", "ownership"):
        assert p["summary"][key] and "unavailable" not in p["summary"][key][0]


def test_technicals_short_history_is_none():
    df = pd.DataFrame({"open": [1.0] * 10, "high": [1.0] * 10, "low": [1.0] * 10, "close": [1.0] * 10})
    assert rd.compute_technicals(df) is None


# ---- Analyst --------------------------------------------------------------------------
def test_fact_sheet_is_compact():
    data = analyst.gather("NVDA", mock=True)
    sheet = analyst.fact_sheet(data)
    for needle in ("MARKET CONTEXT", "Peers (", "Earnings:", "Technicals (", "Ownership:"):
        assert needle in sheet
    assert len(sheet) < 14_000   # ~3,500 tokens at ~4 characters per token


def test_earnings_rule_lowers_conviction():
    note = "## Summary\nGood company.\n\n**View:** Bullish · **Conviction:** 4/5\n\n## Valuation vs peers\n- x"
    e = {"trading_days_until": 2, "next_date": "2026-12-02", "next_time": "after close", "avg_abs_move": 5.1, "n": 8}
    new_note, prop = analyst.apply_earnings_rule(note, {"action": "BUY", "conviction": 4}, e)
    assert "**Conviction:** 3/5" in new_note and "Earnings in 2 trading days (2026-12-02" in new_note
    assert new_note.index("Earnings in 2") < new_note.index("## Valuation")
    assert prop["conviction"] == 3 and prop["earnings_rule"]
    same_note, same_prop = analyst.apply_earnings_rule(note, {"action": "BUY", "conviction": 4}, None)
    assert same_note == note and same_prop["conviction"] == 4


def test_earnings_soon_window():
    mk = lambda td: {"research": {"earnings": {"trading_days_until": td}}}   # noqa: E731
    assert analyst.earnings_soon(mk(3)) and analyst.earnings_soon(mk(0))
    assert analyst.earnings_soon(mk(4)) is None and analyst.earnings_soon(mk(None)) is None
    assert analyst.earnings_soon({"research": None}) is None
