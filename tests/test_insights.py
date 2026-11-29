"""Insights: fixed-horizon outcomes, calibration statistics, verdict gating, and every decision-coach metric."""
import math

import pandas as pd
import pytest

from agents import performance
from analytics import calibration as cal
from analytics import coach, demo


# --------------------------------------------------------------------------
# Horizon outcomes
# --------------------------------------------------------------------------
def _bars(prices, spy=None, start="2026-06-01"):
    days = pd.bdate_range(start, periods=len(prices), tz="UTC")
    spy = spy or [100.0] * len(prices)
    rows = [{"symbol": "AAA", "timestamp": d, "close": p} for d, p in zip(days, prices)]
    rows += [{"symbol": "SPY", "timestamp": d, "close": p} for d, p in zip(days, spy)]
    return pd.DataFrame(rows), days


def _idea(day, action="BUY", idea_id=1):
    return {"id": idea_id, "ticker": "AAA", "action": action,
            "created_at": (day + pd.Timedelta(hours=15)).isoformat()}


def test_horizon_returns_use_entry_bar_and_fixed_offsets():
    prices = [100 + i for i in range(80)]
    bars, days = _bars(prices)
    out = performance.horizon_outcomes([_idea(days[10])], bars).iloc[0]
    assert out["entry_date"] == days[10].strftime("%Y-%m-%d")
    assert out["ret_5"] == pytest.approx((prices[15] / prices[10] - 1) * 100, abs=1e-3)
    assert out["ret_20"] == pytest.approx((prices[30] / prices[10] - 1) * 100, abs=1e-3)
    assert out["alpha_5"] == pytest.approx(out["ret_5"], abs=1e-3)      # SPY flat
    assert out["pre5_pct"] == pytest.approx((prices[10] / prices[5] - 1) * 100, abs=0.01)


def test_no_look_ahead_later_prices_do_not_change_a_horizon():
    prices = [100 + i for i in range(80)]
    bars, days = _bars(prices)
    a = performance.horizon_outcomes([_idea(days[10])], bars).iloc[0]
    changed = prices[:16] + [p * 3 for p in prices[16:]]
    bars2, _ = _bars(changed)
    b = performance.horizon_outcomes([_idea(days[10])], bars2).iloc[0]
    assert a["ret_5"] == b["ret_5"]
    assert a["ret_20"] != b["ret_20"]


def test_young_ideas_are_excluded_not_misses():
    prices = [100.0] * 30
    bars, days = _bars(prices)
    out = performance.horizon_outcomes([_idea(days[27])], bars).iloc[0]
    assert out["ret_5"] is None or math.isnan(out["ret_5"])
    assert out["alpha_20"] is None or math.isnan(out["alpha_20"])
    o = cal.outcomes(pd.DataFrame([{"source": "research", "conviction": 3, "alpha_5": None}]), ("research",), 5)
    assert o.empty                                   # not counted as a miss


def test_sell_ideas_are_direction_adjusted():
    prices = [100 - i * 0.5 for i in range(40)]
    bars, days = _bars(prices)
    out = performance.horizon_outcomes([_idea(days[5], "SELL")], bars).iloc[0]
    assert out["ret_5"] > 0 and out["alpha_5"] > 0


def test_unknown_ticker_gives_empty_outcome():
    bars, days = _bars([100.0] * 10)
    out = performance.horizon_outcomes([{**_idea(days[3]), "ticker": "ZZZ"}], bars).iloc[0]
    assert out["entry_date"] is None and out["ret_5"] is None


# --------------------------------------------------------------------------
# Statistics
# --------------------------------------------------------------------------
def test_wilson_known_values():
    lo, hi = cal.wilson(5, 10, z=1.959964)
    assert lo == pytest.approx(0.2366, abs=1e-4) and hi == pytest.approx(0.7634, abs=1e-4)
    lo, hi = cal.wilson(0, 10)
    assert lo == 0.0 and 0 < hi < 0.3
    assert cal.wilson(0, 0) == (None, None)
    lo90, hi90 = cal.wilson(5, 10)
    assert lo90 > lo and hi90 < 0.7634             # 90% is narrower than 95%


def test_bootstrap_is_seeded_and_covers_the_mean():
    x = [1.0, -2.0, 3.5, 0.5, 2.0, -1.0, 4.0, 0.0]
    a, b = cal.bootstrap_mean_ci(x, seed=3), cal.bootstrap_mean_ci(x, seed=3)
    assert a == b
    assert a[0] < sum(x) / len(x) < a[1]
    assert cal.bootstrap_mean_ci([]) == (None, None)
    assert cal.bootstrap_mean_ci([2.0]) == (2.0, 2.0)
    lo, hi = cal.bootstrap_diff_ci([5, 6, 7, 5, 6], [0, 1, 0, 1, 0])
    assert 3 < lo < hi < 7


def test_t_p_value_and_spearman_match_reference_values():
    assert cal.t_two_sided_p(2.0, 10) == pytest.approx(0.07339, abs=1e-4)
    assert cal.t_two_sided_p(1.0, 30) == pytest.approx(0.32531, abs=1e-4)
    s = cal.spearman([1, 2, 3, 4, 5], [5, 6, 7, 8, 7])     # with a tie (scipy: 0.8208, p 0.0886)
    assert s["rho"] == pytest.approx(0.8208, abs=1e-4) and s["p"] == pytest.approx(0.0886, abs=1e-3)
    s = cal.spearman([1, 2, 3, 4], [10, 20, 30, 40])
    assert s["rho"] == pytest.approx(1.0) and s["p"] == 0.0
    assert cal.spearman([1, 2, 3], [4, 4, 4])["rho"] is None
    assert cal.spearman([1, 2], [1, 2])["rho"] is None


def test_brier_vs_always_50_baseline():
    b = cal.brier([0.7] * 4, [1, 1, 1, 1])
    assert b["brier"] == pytest.approx(0.09) and b["baseline"] == 0.25 and b["skill"] == pytest.approx(0.64)
    assert cal.brier([0.5, 0.5], [1, 0])["skill"] == pytest.approx(0.0)
    assert cal.brier([0.7, 0.7], [0, 0])["skill"] < 0
    assert cal.IMPLIED == {1: 0.45, 2: 0.50, 3: 0.55, 4: 0.62, 5: 0.70}


# --------------------------------------------------------------------------
# Verdicts and minimum samples
# --------------------------------------------------------------------------
def _ideas(rows, source="research", h=20):
    return pd.DataFrame([{"source": source, "conviction": c, f"alpha_{h}": a} for c, a in rows])


def _verdict(df, source="research", h=20):
    o = cal.outcomes(df, (source,), h)
    return cal.summary(o, cal.by_conviction(o))


def test_minimum_sample_gate():
    s = _verdict(_ideas([(3, 1.0)] * 19))
    assert s["kind"] == "collecting" and s["verdict"] == "Collecting data (19/20)."
    assert _verdict(_ideas([(3, 1.0)] * 20))["kind"] != "collecting"


def test_verdict_informative_when_conviction_ranks_alpha():
    rows = [(c, c * 1.0 - 3 + (k % 3 - 1) * 0.3) for c in range(1, 6) for k in range(6)]
    s = _verdict(_ideas(rows))
    assert s["kind"] == "informative" and s["rho"] > 0.5 and "Higher conviction does beat" in s["verdict"]


def test_verdict_inverse():
    rows = [(c, 3 - c * 1.0 + (k % 3 - 1) * 0.3) for c in range(1, 6) for k in range(6)]
    assert _verdict(_ideas(rows))["kind"] == "inverse"


def test_verdict_overconfident_five_out_of_five():
    rows = [(5, 1.0)] * 8 + [(5, -1.0)] * 17 + [(3, 0.5), (3, -0.5)] * 5
    s = _verdict(_ideas(rows))
    assert s["overconfident"] and "Overconfident: 5/5 ideas hit 32% vs 70% implied (n=25)" in s["verdict"]


def test_stop_loss_and_other_sources_are_kept_apart():
    df = pd.concat([_ideas([(5, -1.0)] * 30, "stop_loss"), _ideas([(3, 1.0)] * 5, "research")])
    res = cal.calibrate(df, horizons=(20,))
    assert res[20]["All AI"]["summary"]["n"] == 5 and res[20]["My ideas"]["summary"]["n"] == 0


# --------------------------------------------------------------------------
# Decision coach
# --------------------------------------------------------------------------
def _row(**kw):
    base = {"source": "research", "status": "rejected", "conviction": 3, "action": "BUY", "ticker": "AAA",
            "decision_note": "ok", "override_rules": 0, "alpha_20": 0.0, "pre5_pct": 0.0, "fill_price": None,
            "filled_at": None, "req_pct": None, "req_value": None, "req_qty": None, "risk_price": None,
            "entry_price": 100.0, "equity_at_idea": None}
    return {**base, **kw}


def test_approval_value_and_ci():
    rows = [_row(status="executed", alpha_20=2.0 + k * 0.1) for k in range(10)]
    rows += [_row(status="rejected", alpha_20=-1.0 - k * 0.1) for k in range(10)]
    f = coach.approval_value(pd.DataFrame(rows), 20)
    assert f["value"] == pytest.approx(3.9, abs=0.01) and f["ci"][0] > 0
    assert "rejections avoided" in f["finding"] and f["tip"] is None and f["confidence"] == "medium"
    rows = [_row(status="executed", alpha_20=-1.0)] * 6 + [_row(status="rejected", alpha_20=1.0)] * 6
    f = coach.approval_value(pd.DataFrame(rows), 20)
    assert "would have beaten your approvals" in f["finding"] and f["tip"]
    f = coach.approval_value(pd.DataFrame([_row(status="executed")] * 3), 20)
    assert f["finding"].startswith("Collecting data") and f["confidence"] == "low"


def test_overrides():
    rows = [_row(source="manual", status="executed", override_rules=1, alpha_20=-2.0)] * 5
    rows += [_row(source="manual", status="executed", override_rules=0, alpha_20=1.0)] * 15
    f = coach.overrides(pd.DataFrame(rows), 20)
    assert "25% of trades" in f["finding"] and f["value"] == pytest.approx(-3.0) and f["tip"]
    assert f["confidence"] == "low"              # only 5 overrides: the smaller group decides
    f = coach.overrides(pd.DataFrame([_row(status="executed")] * 4), 20)
    assert "not overridden" in f["finding"]


def test_mine_vs_ai():
    rows = [_row(source="manual", alpha_20=-1.0)] * 6 + [_row(source="research", alpha_20=1.0)] * 6
    f = coach.mine_vs_ai(pd.DataFrame(rows), 20)
    assert f["a_hit_%"] == 0 and f["b_hit_%"] == 100 and "The AI's ideas beat yours" in f["finding"] and f["tip"]


def test_chasing():
    rows = [_row(status="executed", pre5_pct=8.0, alpha_20=-2.0)] * 6        # hot: always approved, did badly
    rows += [_row(status="executed" if k % 2 else "rejected", pre5_pct=1.0, alpha_20=1.0) for k in range(12)]
    f = coach.chasing(pd.DataFrame(rows), 20)
    assert f["rate_hot_%"] == 100 and f["rate_cold_%"] == 50 and f["alpha_gap"] == pytest.approx(-3.0) and f["tip"]
    f = coach.chasing(pd.DataFrame([_row(pre5_pct=1.0)] * 10), 20)
    assert f["finding"].startswith("Collecting data")


def test_round_trips_fifo_and_disposition():
    t0 = pd.Timestamp("2026-07-01", tz="UTC")
    rows = []
    for k, (hold, ret) in enumerate([(5, 6), (4, 4), (6, 5), (30, -5), (40, -8), (35, -3)]):
        buy = t0 + pd.Timedelta(days=k * 50)
        rows.append(_row(ticker=f"T{k}", status="executed", fill_price=100.0, filled_at=buy.isoformat()))
        rows.append(_row(ticker=f"T{k}", action="SELL", status="executed", fill_price=100.0 + ret,
                         filled_at=(buy + pd.Timedelta(days=hold)).isoformat()))
    trips = coach.round_trips(pd.DataFrame(rows))
    assert len(trips) == 6 and trips["ret_%"].round(1).tolist().count(6.0) == 1
    f = coach.holding(pd.DataFrame(rows))
    assert f["days_win"] == pytest.approx(5.0) and f["days_loss"] == pytest.approx(35.0) and f["disposition"]
    # FIFO: two buys then one sell pairs with the FIRST buy
    two = [_row(status="executed", fill_price=100.0, filled_at="2026-07-01T15:00:00+00:00"),
           _row(status="executed", fill_price=200.0, filled_at="2026-07-10T15:00:00+00:00"),
           _row(action="SELL", status="executed", fill_price=110.0, filled_at="2026-07-20T15:00:00+00:00")]
    t = coach.round_trips(pd.DataFrame(two))
    assert len(t) == 1 and t["ret_%"].iloc[0] == pytest.approx(10.0) and t["days_held"].iloc[0] == pytest.approx(19)
    assert "No closed trades" in coach.holding(pd.DataFrame([_row()]))["finding"]


def test_sizing_uses_requested_size_as_pct_of_equity():
    rows = [_row(source="manual", conviction=c, req_pct=float(c)) for c in (1, 2, 3, 4, 5)]
    rows += [_row(source="manual", conviction=5, req_value=6000.0, equity_at_idea=100_000.0),
             _row(source="manual", conviction=1, req_qty=5, risk_price=100.0, equity_at_idea=100_000.0)]
    s = coach.requested_size_pct(pd.DataFrame(rows))
    assert s["size_%"].round(2).tolist() == [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 0.5]
    f = coach.sizing(pd.DataFrame(rows))
    assert f["value"] > 0.8 and f["finding"].startswith("Yes")
    # falls back to current equity when the Risk run's equity is unknown
    s = coach.requested_size_pct(pd.DataFrame([_row(source="manual", req_value=2000.0)]), equity_now=50_000)
    assert s["size_%"].iloc[0] == pytest.approx(4.0)


def test_notes_share_and_split():
    rows = [_row(status="executed", decision_note="why", alpha_20=1.0)] * 6
    rows += [_row(status="rejected", decision_note="", alpha_20=-1.0)] * 6
    f = coach.notes(pd.DataFrame(rows), 20)
    assert f["value"] == 50 and "+1.0% 20-day alpha (n=6) vs -1.0% without" in f["finding"]


def test_tips_only_from_findings_with_enough_data():
    f = [{"key": "notes", "tip": "write notes", "confidence": "high", "strength": 0.2, "lesson": "x", "n": 90,
          "value": 50},
         {"key": "override", "tip": "tighten", "confidence": "low", "strength": 9, "lesson": "y", "n": 3, "value": -5},
         {"key": "approval", "tip": "tiny gap", "confidence": "high", "strength": 0.1, "lesson": "z", "n": 80,
          "value": -0.1},
         {"key": "holding", "tip": "exits", "confidence": "medium", "strength": 1.5, "lesson": "w", "n": 30,
          "value": 20}]
    t = coach.tips(f)
    assert [x["key"] for x in t] == ["notes", "holding"]
    assert coach.tips([]) == []


# --------------------------------------------------------------------------
# Demo data, storage, export
# --------------------------------------------------------------------------
def test_demo_is_deterministic_labelled_and_shows_every_case():
    a, b = demo.history(seed=1, today="2026-11-29"), demo.history(seed=1, today="2026-11-29")
    pd.testing.assert_frame_equal(a, b)
    assert (a["data_label"] == demo.LABEL).all() and len(a[a["action"] == "BUY"]) >= 150
    res = cal.calibrate(a)
    assert any(res[h]["All AI"]["summary"]["overconfident"] for h in (5, 20))
    assert any(res[60][s]["summary"]["kind"] == "collecting" for s in cal.SOURCES)   # gating is visible too
    assert not coach.round_trips(a).empty


def test_outcomes_table_and_export(tmp_path, monkeypatch):
    import config
    import db
    import services as svc

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)

    def no_network(*a, **k):
        raise AssertionError("insights must not call the broker here")

    monkeypatch.setattr(svc.pf, "get_portfolio", no_network)
    conn = db.connect()
    run = db.log_run(conn, "research", None, False, {}, "{}")
    conn.execute("INSERT INTO ideas (run_id, created_at, ticker, action, conviction, thesis) "
                 "VALUES (?, '2026-11-01T15:00:00+00:00', 'AAA', 'BUY', 4, 't')", (run,))
    conn.commit()
    row = {"idea_id": 1, "entry_date": "2026-10-31", "pre5_pct": 1.5, "ret_5": 2.0, "spy_5": 1.0, "alpha_5": 1.0,
           "ret_20": None, "spy_20": None, "alpha_20": float("nan"), "ret_60": None, "spy_60": None, "alpha_60": None}
    assert svc.save_idea_outcomes(pd.DataFrame([row])) == 1
    assert svc.save_idea_outcomes(pd.DataFrame([{**row, "alpha_5": 3.0}])) == 1        # upsert, no duplicate
    c2 = db.connect()                                                                  # reconnect: data kept
    got = c2.execute("SELECT COUNT(*), MAX(alpha_5), MAX(alpha_20) FROM idea_outcomes").fetchone()
    assert tuple(got) == (1, 3.0, None)
    assert c2.execute("SELECT COUNT(*) FROM ideas").fetchone()[0] == 1
    v = c2.execute("SELECT horizon_days, hit FROM v_idea_horizons").fetchall()
    assert [tuple(x) for x in v] == [(5, 1)]                                           # too-young horizons left out

    ins = svc.insights(mock=False, demo=False)
    assert not ins["demo"] and ins["n_ideas"] == 1 and ins["n_with_outcomes"] == 1
    assert ins["calibration"][5]["Research"]["summary"]["kind"] == "collecting"
    path = svc.export_insights(svc.insights(mock=True))
    t = pd.read_csv(path)
    assert path.name.startswith("insights_demo_") and set(t["section"]) >= {"calibration", "coach"}
    assert (t["data_label"] == demo.LABEL).all()
