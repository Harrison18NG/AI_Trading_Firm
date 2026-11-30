"""Morning Brief: the home page. One screen that answers "what do I need to know and do today?".

Display only: data comes from ui/common.py caches (shared with the header and the other pages) and
services.py (attention_items, ai_spend, ...). The slowest tile (earnings dates) renders last into a
reserved slot, so the rest of the page appears first.
"""
import streamlit as st

import config
import market_pulse as mp
import services as svc
from agents import risk
from ui import common
from ui import theme as T

ICON = {"approval": ("!", "warn"), "near_stop": ("▼", "down"), "failed": ("✕", "down"), "earnings": ("◆", "info")}


def _regime_row(mock):
    pulse = common.quiet(common.pulse, mock)
    left, *idx = st.columns([2.4, 1, 1, 1])
    with left:
        if pulse and pulse["regime"]["n_scored"]:
            r = pulse["regime"]
            tone = T.REGIME_TONE.get(r["label"], "")
            st.markdown(f'<div class="regime {tone}" style="margin-bottom:12px"><div class="card-title">Market regime'
                        f'{T.hint(common.term_help("market_regime"))}</div>'
                        f'<div class="regime-label">{T.esc(r["label"])}</div><div style="margin-top:4px">'
                        f'{T.esc(r["summary"])}</div><div class="regime-sub">score {r["score"]:+d} · '
                        f'{r["n_scored"]}/{r["n_signals"]} signals · prices as of {T.esc(pulse.get("as_of") or "n/a")}'
                        f'</div></div>', unsafe_allow_html=True)
        else:
            T.data_unavailable("Market regime")
    for col, t in zip(idx, ("SPY", "QQQ", "IWM")):
        m = ((pulse or {}).get("indices") or {}).get(t) or {}
        with col:
            if m.get("ok"):
                T.kpi_card(f"{mp.INDICES[t]} · {t}", T.fmt_price(m["last"]), delta=m.get("chg_1d"),
                           help=common.term_help({"SPY": "sp500", "QQQ": "nasdaq100", "IWM": "russell2000"}[t]),
                           sub=f"5D {T.fmt_pct(m.get('chg_5d'), 1)} · 1M {T.fmt_pct(m.get('chg_1m'), 1)}",
                           spark=m.get("spark"))
            else:
                T.data_unavailable(t)
    return pulse


def _attention(slot, mock, port):
    """Fill the reserved 'Needs your attention' slot (runs last: earnings lookups can be slow cold)."""
    waiting = svc.ideas_with_status("pending_approval", mock)
    rules = risk.load_rules()
    positions = [{"ticker": p.ticker, "unrealized_pl_pct": p.unrealized_pl_pct}
                 for p in (port.positions.values() if port else [])]
    held = [p["ticker"] for p in positions]
    names = tuple(sorted(set(held + config.watchlist())))
    earnings = common.quiet(common.upcoming_earnings, mock, names, default=None)
    items = svc.attention_items(waiting, positions, rules["stop_loss_pct"], earnings or {},
                                svc.failed_orders(mock), held)
    with slot.container():
        rows = "".join(f'<div class="attn"><span class="ic {ICON[i["kind"]][1]}">{ICON[i["kind"]][0]}</span>'
                       f'<span>{T.esc(i["text"])}</span></div>' for i in items)
        extra = "" if earnings is not None else T.unavailable_html("Earnings dates")
        body = rows or '<div class="muted">Nothing needs you right now: no trades waiting, no position near its ' \
                       'stop-loss, no earnings in the next 7 days.</div>'
        st.markdown(T.section_html(f"Needs your attention · {len(items)}", body + extra), unsafe_allow_html=True)
        if waiting:
            if st.button(f"Review {len(waiting)} trade{'s' if len(waiting) != 1 else ''}", icon=":material/task_alt:",
                         type="primary", key="brief_review"):
                st.switch_page(common.PAGES["Approvals"])
        st.caption(f"Near stop = within {svc.NEAR_STOP_PCT:.0f}% of the -{rules['stop_loss_pct']}% stop-loss. "
                   f"Earnings: holdings and watchlist, next {svc.EARNINGS_SOON_DAYS} days.")


def _portfolio(port, mock):
    if not port:
        T.data_unavailable("Portfolio", "paper account unreachable")
        return
    rules = risk.load_rules()
    pnl = port.equity - port.last_equity if port.last_equity else None
    pnl_pct = pnl / port.last_equity * 100 if pnl is not None and port.last_equity else None
    eq = common.quiet(common.equity_history, mock)
    spark = [float(v) for v in eq.tail(60)] if eq is not None and len(eq) > 1 else None
    a, b = st.columns(2)
    with a:
        T.kpi_card("Equity", T.fmt_price(port.equity, 0), spark=spark, spark_color=T.ACCENT,
                   help=common.term_help("equity_value"),
                   sub="last 60 trading days" if spark else None)
        T.kpi_card("Cash", T.fmt_pct(port.cash / port.equity * 100, 0, signed=False),
                   help=common.term_help("cash_buffer"),
                   sub=f"{T.fmt_price(port.cash, 0)} · min {rules['min_cash_pct']}%")
    with b:
        T.kpi_card("Today's P&L", T.fmt_price(pnl, 0) if pnl is not None else T.DASH,
                   help=common.term_help("todays_pnl"),
                   delta=pnl_pct, sub="vs previous close")
        T.kpi_card("Positions", f"{len(port.positions)} / {rules['max_open_positions']}",
                   sub=", ".join(list(port.positions)[:6]) or "no open positions")


def _movers(mock):
    res = common.quiet(common.overview, mock, tuple(config.watchlist()))
    if not res:
        T.data_unavailable("Movers")
        return
    snap = res[0].reset_index()
    if snap.empty or "ret_1d_%" not in snap:
        T.data_unavailable("Movers")
        return
    st.markdown('<div class="card-title">Movers · watchlist today</div>', unsafe_allow_html=True)
    snap = snap.sort_values("ret_1d_%", ascending=False)
    a, b = st.columns(2)
    for col, rows, kind in ((a, snap.head(3), "Gainers"), (b, snap.tail(3).iloc[::-1], "Losers")):
        with col.container(gap="xxsmall"):
            st.caption(kind)
            for _, r in rows.iterrows():
                if st.button(f"{r['ticker']}  {T.fmt_delta(r['ret_1d_%'])}", key=f"mv_{kind}_{r['ticker']}",
                             type="tertiary", help=f"Open {r['ticker']} in the Workspace (last {T.fmt_price(r['last_close'])})"):
                    common.open_ticker(r["ticker"])
    st.caption(f"Daily closes as of {res[1]}.")


def _agent_output(mock):
    when, view = svc.latest_market_view(mock)
    name, lines = svc.latest_report_excerpt()
    body = (f'<div class="muted">Research agent · {T.esc(when[:16].replace("T", " "))} UTC</div><div>{T.esc(view)}</div>'
            if view else '<div class="muted">No research run yet.</div>')
    if lines:
        body += (f'<div class="muted" style="margin-top:10px">Latest report · {T.esc(name)}</div>'
                 + "".join(f"<div>{T.esc(ln.lstrip('- '))}</div>" for ln in lines))
    st.markdown(T.section_html("Latest agent output", body), unsafe_allow_html=True)
    if name and "Reports" in common.PAGES:
        st.page_link(common.PAGES["Reports"], label="All reports", icon=":material/description:")


def _spend(mock):
    s = svc.ai_spend(mock)
    by = ", ".join(f"{k} {T.fmt_price(v, 3)}" for k, v in list(s["by_agent"].items())[:4]) or "no AI calls yet"
    T.kpi_card(f"AI spend · {s['month']}", T.fmt_price(s["total"], 2), sub=f"{s['runs']} runs · {by}", neutral=True)
    st.caption("Estimated from token counts and config.MODEL_PRICES; check the Claude console for the bill.")


def _run_desk(mock):
    st.markdown('<div class="card-title">Run the desk</div>', unsafe_allow_html=True)
    st.caption(f"Research reads {len(config.watchlist())} tickers with the market context and proposes up to "
               f"{config.MAX_IDEAS} ideas (~US$0.02). Risk checks them against your rules (free).")
    a, b = st.columns(2)
    run_research = a.button("Run research", icon=":material/psychology:", type="primary", width="stretch",
                            key="brief_research")
    run_risk = b.button("Run risk", icon=":material/shield:", width="stretch", key="brief_risk")
    from ui import pages

    pages.show_desk_results(run_research, run_risk, mock)


def page():
    mock = common.is_mock()
    T.apply()
    port = common.quiet(common.portfolio, mock)
    common.page_intro("Morning brief", "Your daily starting point: the market's mood, anything that needs your "
                                       "decision, and how the paper portfolio is doing.", "m7-01-how-the-agents-work")
    T.page_header("Morning brief", "What needs you today, the market and the firm at a glance.",
                  updated=common.updated("pulse_prices", "portfolio", "overview"))
    _regime_row(mock)
    left, right = st.columns([1.35, 1], gap="large")
    with left:
        attention_slot = st.empty()
        attention_slot.markdown(T.skeleton(140), unsafe_allow_html=True)
        _agent_output(mock)
        with st.container(border=True):
            _run_desk(mock)
    with right:
        st.markdown('<div class="card-title">Portfolio</div>', unsafe_allow_html=True)
        _portfolio(port, mock)
        with st.container(border=True):
            _movers(mock)
        _spend(mock)
    _attention(attention_slot, mock, port)
