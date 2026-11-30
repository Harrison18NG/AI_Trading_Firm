"""Market Pulse page: what is the whole market doing today, and is it risk-on or risk-off?

Display only. Data and the regime come from market_pulse.py via ui/common.py (cached).
"""
import streamlit as st

import market_pulse as mp
import services as svc
from ui import charts, common
from ui import theme as T

PLOT_CONFIG = charts.PLOT_CONFIG_STATIC
INDEX_TERMS = {"SPY": "sp500", "QQQ": "nasdaq100", "IWM": "russell2000", "DIA": "dow"}
MACRO_TERMS = {"^TNX": "ten_year_yield", "DX-Y.NYB": "us_dollar_index", "CL=F": "oil", "GC=F": "gold",
               "BTC-USD": "bitcoin", "^VIX": "vix"}


def _chg_html(v, digits=2, suffix="%", neutral=False):
    if v is None:
        return "<b>n/a</b>"
    kind = "" if neutral else T.tone(v)
    return f'<b class="{kind}">{T.esc(T.fmt_delta(v, digits, suffix))}</b>'


def _macro_value(m):
    v = m["last"]
    return {"^TNX": f"{v:.2f}%", "DX-Y.NYB": f"{v:.2f}", "CL=F": f"${v:,.2f}", "GC=F": f"${v:,.0f}",
            "BTC-USD": f"${v:,.0f}", "^VIX": f"{v:.2f}"}.get(m["symbol"], f"{v:,.2f}")


# --------------------------------------------------------------------------
def _regime_banner(pulse, mock):
    r = pulse["regime"]
    tone = T.REGIME_TONE.get(r["label"], "")
    sub = (f"Score {r['score']:+d} · {r['n_scored']}/{r['n_signals']} signals scored · "
           f"prices as of {pulse.get('as_of') or 'n/a'}")
    when, text, as_of = svc.latest_market_narrative(mock)
    read = ""
    if text:
        stale = " · older data" if as_of and pulse.get("as_of") and as_of != pulse["as_of"] else ""
        read = (f'<div class="regime-read"><div class="card-title">AI read · {T.esc(when[:16].replace("T", " "))} '
                f'UTC{stale}</div>{T.esc(text)}</div>')
    label = r["label"] if r["n_scored"] else "Unavailable"
    st.markdown(f'<div class="regime {tone}"><div class="card-title">Market regime{T.hint(common.term_help("market_regime"))}</div>'
                f'<div class="regime-label">{T.esc(label)}</div>'
                f'<div style="margin-top:6px">{T.esc(r["summary"])}</div>'
                f'<div class="regime-sub">{T.esc(sub)}</div>{read}</div>', unsafe_allow_html=True)

    a, b = st.columns([1, 4], vertical_alignment="center")
    if a.button("Refresh AI read" if text else "Generate AI read", icon=":material/auto_awesome:",
                width="stretch", disabled=not r["n_scored"], key="pulse_ai_read"):
        with st.spinner("Haiku is reading the numbers..."):
            out = common.guard(svc.market_narrative, pulse, mock)
        if out:
            st.rerun()
    b.caption("Claude Haiku writes 3 sentences from the numbers below only (well under US$0.01). "
              "The regime itself is plain code and costs nothing.")
    with st.expander("How the regime is scored"):
        rows = "".join(
            f'<div class="sig-row"><span class="pts {T.tone(s["points"]) or "zero"}">{s["points"]:+d}</span>'
            f'<span>{T.esc(s["name"])}</span><span class="val">{T.esc(s["value"] or "n/a")}</span>'
            f'<span class="muted">{T.esc(s["reading"])}</span></div>' for s in r["signals"])
        st.markdown(rows, unsafe_allow_html=True)
        th = mp.THRESHOLDS
        st.caption(f"Each signal scores +1 (risk-on), -1 (risk-off) or 0. Total ≥ {th['risk_on_score']} = Risk-on, "
                   f"≤ {th['risk_off_score']} = Risk-off, otherwise Neutral. Thresholds live in THRESHOLDS at the "
                   "top of market_pulse.py.")
    common.explain_button("Market regime", {"label": r["label"], "score": r["score"], "summary": r["summary"],
                                            "signals": {s["name"]: [s["value"], s["points"]] for s in r["signals"]}},
                          ["market_regime", "risk_on_off", "vix", "breadth", "moving_average"], key="pulse_regime")


def _index_cards(pulse):
    cols = st.columns(len(mp.INDICES))
    for col, (t, name) in zip(cols, mp.INDICES.items()):
        m = (pulse.get("indices") or {}).get(t) or {}
        with col:
            if not m.get("ok"):
                T.data_unavailable(f"{name} · {t}")
                continue
            up = (m.get("chg_3m") or 0) >= 0
            st.markdown(
                f'<div class="tile"><div class="tile-head"><span class="tile-name">{T.esc(name)}'
                f'{T.hint(common.term_help(INDEX_TERMS.get(t)))}</span>'
                f'<span class="tile-sym">{t}</span></div>'
                f'<div class="tile-val">{m["last"]:,.2f}</div>'
                f'<div class="tile-row"><span>1D {_chg_html(m["chg_1d"])}</span>'
                f'<span>5D {_chg_html(m["chg_5d"])}</span><span>1M {_chg_html(m["chg_1m"])}</span></div>'
                f'{T.sparkline(m["spark"], T.UP if up else T.DOWN)}</div>', unsafe_allow_html=True)


def _heatmap(pulse):
    sectors = [s for s in (pulse.get("sectors") or {}).values() if s.get("ok")]
    indices = [(pulse.get("indices") or {}).get(t) for t in mp.HEATMAP_INDICES]
    indices = [i for i in indices if i and i.get("ok")]
    head, ctl = st.columns([2, 1], vertical_alignment="bottom")
    head.markdown("## Sector heatmap" + T.hint(common.term_help("sector_etf")), unsafe_allow_html=True)
    period = ctl.segmented_control("Period", ["1D", "5D", "1M", "3M"], default="1D", key="pulse_period",
                                   label_visibility="collapsed") or "1D"
    if not sectors and not indices:
        T.data_unavailable("Sector prices")
        return
    groups = {"Sectors": sectors, **({"Indices": indices} if indices else {})}
    event = st.plotly_chart(charts.sector_heatmap(groups, period), key="pulse_heat", on_select="rerun",
                            selection_mode="points", config=PLOT_CONFIG, width="stretch")
    pts = event.selection.points if event and event.selection else []
    picked = pts[0].get("id") if pts else None
    tile_tickers = {r["ticker"] for rows in groups.values() for r in rows}
    if picked in tile_tickers:   # ignore clicks on the group headers and the root
        common.open_ticker(picked)
    st.caption("Colour = % change (red falling, grey flat, green rising). Click a tile to open that ETF in the "
               "Workspace.")
    key = {"1D": "chg_1d", "5D": "chg_5d", "1M": "chg_1m", "3M": "chg_3m"}[period]
    common.explain_button(f"Sector heatmap ({period})", {f"{r['name']} ({r['ticker']})": r.get(key)
                                                         for rows in groups.values() for r in rows},
                          ["sector", "sector_etf", "defensive_cyclical"], key=f"pulse_heat_{period}")


def _relative_strength(pulse):
    st.markdown("## Relative strength" + T.hint(common.term_help("relative_strength")), unsafe_allow_html=True)
    rank = mp.sector_ranking(pulse)
    if not rank:
        T.data_unavailable("Relative strength", "not enough history")
        return
    st.plotly_chart(charts.relative_strength_chart(rank), key="pulse_rs", config=PLOT_CONFIG, width="stretch")
    st.caption("20-day % change of each sector minus SPY's, in percentage points. Right of zero = beating the market.")


def _macro_strip(pulse):
    st.markdown("## Macro")
    macro = pulse.get("macro") or {}
    cols = st.columns(len(mp.MACRO))
    for col, (sym, meta) in zip(cols, mp.MACRO.items()):
        m = macro.get(sym) or {}
        with col:
            if not m.get("ok"):
                T.data_unavailable(meta["name"])
                continue
            if meta["kind"] == "yield":   # yields move in basis points
                d1 = _chg_html(m["chg_1d_abs"] * 100, 0, "bp", neutral=True)
                d30 = _chg_html(m["chg_1m_abs"] * 100 if m["chg_1m_abs"] is not None else None, 0, "bp", neutral=True)
            else:
                d1, d30 = _chg_html(m["chg_1d"], neutral=True), _chg_html(m["chg_1m"], 1, neutral=True)
            st.markdown(
                f'<div class="tile"><div class="tile-head"><span class="tile-name">{T.esc(meta["name"])}'
                f'{T.hint(common.term_help(MACRO_TERMS.get(sym)))}</span>'
                f'<span class="tile-sym">{T.esc(sym)}</span></div>'
                f'<div class="tile-val">{_macro_value(m)}</div>'
                f'<div class="tile-row"><span>1D {d1}</span><span>1M {d30}</span></div>'
                f'{T.sparkline(m["spark"], T.ACCENT)}</div>', unsafe_allow_html=True)
    dates = sorted({m.get("as_of") for m in macro.values() if m.get("ok")})
    st.caption("Yahoo Finance via yfinance, last 3 months. Direction is shown in neutral colours: a rising VIX or "
               "yield is not 'good'." + (f" As of {dates[-1]}." if dates else ""))
    common.explain_button("Macro indicators", {v["name"]: {"last": v.get("last"), "1d_%": v.get("chg_1d"),
                                                           "1m_%": v.get("chg_1m")}
                                               for v in macro.values() if v.get("ok")},
                          ["ten_year_yield", "vix", "us_dollar_index", "oil", "gold"], key="pulse_macro")


def _breadth(pulse):
    st.markdown("## Watchlist breadth")
    b = pulse.get("breadth")
    if not b:
        T.data_unavailable("Watchlist breadth")
        return
    c = st.columns(3)
    n = max(b["advancers"] + b["decliners"] + b["unchanged"], 1)
    with c[0]:
        T.card("Advancers / decliners today", help=common.term_help("breadth"), body_html=
               f'<div class="meter-big">{b["advancers"]} <span class="muted">up</span> · {b["decliners"]} '
               f'<span class="muted">down</span></div>'
               + T.meter([(b["advancers"] / n * 100, T.UP), (b["unchanged"] / n * 100, T.MUTED),
                          (b["decliners"] / n * 100, T.DOWN)])
               + f'<div class="meter-labels"><span>{b["n"]} tickers</span>'
                 f'<span>{b["unchanged"]} unchanged</span></div>')
    th = mp.THRESHOLDS
    for col, key, nkey, title in ((c[1], "pct_above_50d", "n_50d", "Above 50-day average"),
                                  (c[2], "pct_above_200d", "n_200d", "Above 200-day average")):
        v = b[key]
        with col:
            if v is None:
                T.data_unavailable(title, "not enough history")
                continue
            T.card(title, help=common.term_help("moving_average"),
                   body_html=f'<div class="meter-big">{v:.0f}%</div>' + T.meter([(v, T.ACCENT)])
                   + f'<div class="meter-labels"><span>{round(v / 100 * b[nkey])} of {b[nkey]}</span>'
                     f'<span>weak &lt; {th["breadth_weak_pct"]}% · strong &gt; {th["breadth_strong_pct"]}%</span></div>')
    if b.get("below_50d"):
        st.caption("Below their 50-day average: " + ", ".join(b["below_50d"]))
    common.explain_button("Watchlist breadth", {k: b.get(k) for k in ("n", "advancers", "decliners", "pct_above_50d",
                                                                       "pct_above_200d")},
                          ["breadth", "moving_average"], key="pulse_breadth")


# --------------------------------------------------------------------------
def page():
    mock = common.is_mock()
    T.apply()
    common.page_intro("Market pulse", "The big picture: how the whole market, each sector and key economic gauges are "
                                      "moving, summed up as risk-on or risk-off.", "m5-04-risk-on-risk-off")
    actions = T.page_header("Market pulse", "What the whole market is doing, and whether it is risk-on or risk-off. "
                                            "The same read feeds the Research agent.",
                            updated=common.updated("pulse_prices", "pulse_macro"))
    if actions.button("Refresh data", icon=":material/refresh:", key="pulse_refresh"):
        common.pulse_prices.clear()
        common.pulse_macro.clear()

    pulse = common.guard(common.pulse, mock)
    if not pulse:
        return
    if pulse.get("error"):
        st.warning(pulse["error"], icon=":material/cloud_off:")

    _regime_banner(pulse, mock)
    _index_cards(pulse)
    left, right = st.columns([3, 2], gap="large")
    with left:
        _heatmap(pulse)
    with right:
        _relative_strength(pulse)
    _macro_strip(pulse)
    _breadth(pulse)
