"""Design system: number formatting, ▲/▼ deltas, theme contrast, ticker tape, Morning Brief attention logic."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import services as svc  # noqa: E402
from ui import header  # noqa: E402
from ui import theme as T  # noqa: E402


# ---- formatting ----------------------------------------------------------------------
@pytest.mark.parametrize("x, out", [(1234.5, "$1,234.50"), (0.5, "$0.50"), (-12.345, "-$12.35"), (None, "—"),
                                    (float("nan"), "—")])
def test_fmt_price(x, out):
    assert T.fmt_price(x) == out


def test_fmt_price_options():
    assert T.fmt_price(100412.4, 0) == "$100,412" and T.fmt_price(3.14159, 3, prefix="") == "3.142"


@pytest.mark.parametrize("x, kw, out", [(1.234, {}, "+1.23%"), (-0.5, {}, "-0.50%"), (0, {}, "+0.00%"),
                                        (23.45, {"signed": False, "digits": 1}, "23.4%"),
                                        (0.0123, {"scale": 100}, "+1.23%"), (None, {}, "—")])
def test_fmt_pct(x, kw, out):
    assert T.fmt_pct(x, **kw) == out


@pytest.mark.parametrize("x, out", [(1.234e12, "$1.2T"), (3.6e12, "$3.6T"), (1.2e9, "$1.2B"), (702.6e9, "$702.6B"),
                                    (350_400_000, "$350.4M"), (12_300, "$12.3K"), (950, "$950"),
                                    (-1.5e9, "-$1.5B"), (None, "—")])
def test_fmt_big(x, out):
    assert T.fmt_big(x) == out


def test_fmt_big_no_prefix():
    assert T.fmt_big(25_000_000, prefix="") == "25.0M"


@pytest.mark.parametrize("x, out", [(1.234, "▲ +1.23%"), (-1.234, "▼ -1.23%"), (0.0, "0.00%"), (0.001, "0.00%"),
                                    (None, "—")])
def test_fmt_delta(x, out):
    assert T.fmt_delta(x) == out


def test_delta_never_colour_only():
    """Every non-zero move carries an arrow as well as a colour class."""
    html = T.delta_html(-2.5)
    assert "▼" in html and 'class="num down"' in html
    assert "▲" in T.delta_html(2.5) and "up" in T.delta_html(2.5)


def test_tooltips_never_contain_raw_newlines():
    """A blank line inside st.markdown HTML ends the block and spills the tooltip onto the page."""
    tip = "Line one.\n\nWhy it matters: <b>x</b> & \"y\""
    for html in (T.hint(tip), T.pill("P/E", title=tip), T.stat_grid([("P/E", "20", tip)]),
                 T.kpi_html("Equity", "$1", help=tip)):
        assert "\n" not in html and "&#10;&#10;" in html and "<b>" not in html


def test_old_helpers_still_work():
    assert T.signed(1.5, 1) == "▲ +1.5%" and T.big(2.5e9) == "$2.5B" and T.pct(12.345) == "12.3%"
    assert T.money(1234) == "$1,234" and T.num(None) == "—"


# ---- theme contrast (WCAG AA 4.5:1 for text) ---------------------------------------------------
TEXT_KEYS = ("text", "muted", "accent", "up", "down", "warn")
SURFACES = ("bg", "panel", "panel2")


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_text_contrast(mode):
    p = T.TOKENS[mode]
    for fg in TEXT_KEYS:
        for bg in SURFACES:
            assert T.contrast(p[fg], p[bg]) >= 4.5, f"{mode}: {fg} on {bg} = {T.contrast(p[fg], p[bg]):.2f}"


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_primary_button_text_contrast(mode):
    assert T.contrast("#ffffff", T.TOKENS[mode]["primary"]) >= 4.5


def test_contrast_reference_values():
    assert T.contrast("#000000", "#ffffff") == pytest.approx(21.0)
    assert T.contrast("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)


def test_css_has_both_palettes():
    for mode in ("light", "dark"):
        css = T.css(mode)
        assert f"--bg: {T.TOKENS[mode]['bg']};" in css and "prefers-reduced-motion" in css


def test_config_toml_matches_tokens():
    import tomllib

    cfg = tomllib.loads((Path(__file__).resolve().parents[1] / ".streamlit" / "config.toml").read_text("utf-8"))
    for mode in ("light", "dark"):
        sec = cfg["theme"][mode]
        assert sec["backgroundColor"] == T.TOKENS[mode]["bg"]
        assert sec["textColor"] == T.TOKENS[mode]["text"]
        assert sec["primaryColor"] == T.TOKENS[mode]["primary"]


# ---- ticker tape ---------------------------------------------------------------------------------
def test_tape_html():
    html = header.tape_html([("SPY", "728.35", 1.62), ("VIX", "23.81", -11.16), ("NEW", "10.00", None)])
    assert "▲ +1.62%" in html and "▼ -11.16%" in html and html.count("SPY") == 2   # duplicated for the loop
    assert 'aria-hidden="true"' in html
    assert "unavailable" in header.tape_html([])


# ---- Morning Brief: needs your attention ----------------------------------------------------------
def test_attention_items():
    waiting = [{"id": 1}, {"id": 2}]
    positions = [{"ticker": "AAPL", "unrealized_pl_pct": -6.0},    # 2% above an 8% stop -> near
                 {"ticker": "MSFT", "unrealized_pl_pct": -2.0},    # 6% above -> fine
                 {"ticker": "TSLA", "unrealized_pl_pct": -9.0}]    # through the stop
    earnings = {"JPM": {"days_until": 4, "next_date": "2026-12-03"}, "NVDA": {"days_until": 30, "next_date": "x"},
                "AAPL": {"days_until": 0, "next_date": "2026-11-29"}, "OLD": {"days_until": -2, "next_date": "y"}}
    failed = [{"ticker": "XOM", "action": "SELL", "qty": 5, "order_status": "rejected"}]
    items = svc.attention_items(waiting, positions, 8, earnings, failed, held=["AAPL", "MSFT", "TSLA"])
    kinds = [i["kind"] for i in items]
    assert kinds[0] == "approval" and items[0]["count"] == 2 and "2 trades" in items[0]["text"]
    near = {i["ticker"]: i for i in items if i["kind"] == "near_stop"}
    assert set(near) == {"AAPL", "TSLA"} and near["AAPL"]["room"] == 2.0 and "through" in near["TSLA"]["text"]
    earn = [i for i in items if i["kind"] == "earnings"]
    assert [i["ticker"] for i in earn] == ["AAPL", "JPM"]                 # soonest first, 7-day window only
    assert earn[0]["held"] and "today" in earn[0]["text"] and "you hold it" in earn[0]["text"]
    assert "in 4 days" in earn[1]["text"] and not earn[1]["held"]
    assert any(i["kind"] == "failed" and "XOM" in i["text"] for i in items)


def test_attention_empty_and_thresholds():
    assert svc.attention_items([], [], 8, {}, []) == []
    one = svc.attention_items([{"id": 1}], [{"ticker": "A", "unrealized_pl_pct": -5.0}], 8, {}, [])
    assert one[0]["text"] == "1 trade waiting for your approval"
    assert any(i["kind"] == "near_stop" and i["room"] == 3.0 for i in one)   # exactly 3% counts
    assert not svc.attention_items([], [{"ticker": "A", "unrealized_pl_pct": -4.9}], 8, {}, [])


def test_attention_with_mock_data():
    """End-to-end on mock data: the mock earnings calendar feeds the 7-day window."""
    cal = svc.upcoming_earnings(["NVDA", "JPM", "AAPL"], mock=True)
    assert cal and all("days_until" in e for e in cal.values())
    items = svc.attention_items([], [], 8, cal, [])
    for i in items:
        assert i["kind"] == "earnings" and 0 <= i["days"] <= 7
    assert len(items) == sum(1 for e in cal.values() if 0 <= e["days_until"] <= 7)


def test_ai_spend_prices_debates_from_their_own_cost(tmp_path, monkeypatch):
    import json

    import db

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    conn = db.connect()
    db.log_run(conn, "analyst", "claude-sonnet-5-5", False, {"input_tokens": 1_000_000, "output_tokens": 0}, "{}")
    db.log_run(conn, "debate", "claude-sonnet-5-5", False, {"input_tokens": 18000, "output_tokens": 7800},
               json.dumps({"usage": {"cost": 0.0437}}))
    db.log_run(conn, "research", None, True, {"input_tokens": 5, "output_tokens": 5}, "{}")   # mock: excluded
    s = svc.ai_spend(mock=False)
    assert s["runs"] == 2 and s["total"] == pytest.approx(2.0437)
    assert s["by_agent"]["debate"] == pytest.approx(0.0437)
