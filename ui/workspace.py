"""Workspace: everything about one ticker on one screen.

Header (live price, earnings chip) · chart with ranges and moving averages · key stats, 52-week range,
analyst consensus, your position · tabs: AI Research, Peers, Earnings, Technicals, Financials, Ownership,
Profile, News, Firm activity. Tabs are lazy: only the open one loads its data.
"""
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

import company_data as cd
import config
import services as svc
from agents import risk
from ui import charts, common, dialogs
from ui import theme as T


def _ticker_picker(mock):
    held = []
    port = common.guard(common.portfolio, mock)
    if port:
        held = list(port.positions)
    if "ws_ticker" not in st.session_state and st.query_params.get("ticker"):   # e.g. /workspace?ticker=MSFT
        st.session_state["ws_ticker"] = str(st.query_params["ticker"]).upper().strip()[:10]
    current = st.session_state.get("ws_ticker", config.watchlist()[0])
    options = list(dict.fromkeys([current] + held + config.watchlist()))
    if not st.session_state.get("ws_select"):
        st.session_state["ws_select"] = current
    pick = st.selectbox("Ticker", options, key="ws_select", accept_new_options=True,
                        help="Pick from your watchlist and holdings, or type any US ticker and press Enter.",
                        label_visibility="collapsed")
    pick = (pick or current).upper().strip()
    st.session_state["ws_ticker"] = pick
    return pick


CHART_H = 470            # price chart height; the side panel scrolls within the same height
SIDE_H = CHART_H + 52    # chart + its stats line


@st.fragment(run_every="15s")
def _live_header(ticker, prof, mock, chips=""):
    """Compact quote bar: name + ticker + chips on the left, price + change + status on the right."""
    q = common.quiet(common.quote, ticker, mock)
    clock = common.quiet(common.market_clock, mock)
    name = (prof or {}).get("name") or ticker
    left, right = st.columns([3, 2], vertical_alignment="center")
    with left:
        st.markdown(f'<div class="quote-name">{T.esc(name)} <span class="muted num">{T.esc(ticker)}</span></div>'
                    f'<div class="quote-sub">{chips}</div>', unsafe_allow_html=True)
    with right:
        if q:
            t = T.tone(q["change"])
            status = (T.chip("● Open", "up") if clock[0] else T.chip("○ Closed")) if clock else ""
            when = pd.Timestamp(q["time"]).tz_convert(T.PERTH).strftime("%d %b %H:%M:%S")
            st.markdown(
                f'<div style="text-align:right"><span class="quote-price">{T.fmt_price(q["price"])}</span> '
                f'<span class="quote-chg {t}">{T.esc(T.fmt_delta(q["change_pct"]))} '
                f'({q["change"]:+,.2f})</span>'
                f'<div class="quote-sub">{status}last trade {when} Perth · IEX · refreshes every 15s</div></div>',
                unsafe_allow_html=True)
        else:
            st.markdown(T.unavailable_html("Live quote"), unsafe_allow_html=True)


def _chart_block(ticker, mock):
    bar = st.container(horizontal=True, vertical_alignment="center", gap="small")   # one toolbar row
    rng = bar.segmented_control("Range", list(cd.RANGES), default="6M", key="ws_range",
                                label_visibility="collapsed") or "6M"
    style = bar.segmented_control("Style", ["Candles", "Line"], default="Candles", key="ws_style",
                                  label_visibility="collapsed") or "Candles"
    mas = bar.pills("Moving averages", ["MA20", "MA50", "MA200"], selection_mode="multi", default=["MA50", "MA200"],
                    key="ws_ma", label_visibility="collapsed") if rng not in ("1D", "1W", "5Y") else []

    @st.fragment(run_every="60s" if rng == "1D" else None)
    def draw():
        df = common.guard(common.chart, ticker, rng, mock)
        if df is None or df.empty:
            T.data_unavailable("Price chart", "no data for this ticker and range")
            return
        first, last = df["close"].iloc[0], df["close"].iloc[-1]
        chg = (last / first - 1) * 100
        st.plotly_chart(charts.price_chart(df, rng, show_ma=mas or (), style=style, height=CHART_H),
                        width="stretch", config=charts.PLOT_CONFIG)
        st.markdown(T.chip(f"{rng} {T.fmt_delta(chg)}", T.tone(chg)) +
                    T.chip(f"High {df['high'].max():,.2f}") + T.chip(f"Low {df['low'].min():,.2f}") +
                    f'<span class="updated">updated {common.updated("chart") or T.perth_time()} Perth</span>',
                    unsafe_allow_html=True)
        facts = {"ticker": ticker, "range": rng, "change_%": round(chg, 2), "high": round(float(df["high"].max()), 2),
                 "low": round(float(df["low"].min()), 2), "last": round(float(last), 2)}
        for ma in ("MA50", "MA200"):
            if ma in df and df[ma].notna().any():
                facts[f"{ma}_last"] = round(float(df[ma].dropna().iloc[-1]), 2)
        common.explain_button(f"{ticker} price chart ({rng})", facts,
                              ["candlestick", "moving_average", "volume", "trend"], key=f"chart_{ticker}_{rng}")
    draw()


def _side_panel(ticker, prof, mock):
    p = prof or {}
    daily = common.guard(common.chart, ticker, "1Y", mock)
    last = float(daily["close"].iloc[-1]) if daily is not None and len(daily) else None
    hi = p.get("high_52w") or (float(daily["high"].max()) if daily is not None and len(daily) else None)
    lo = p.get("low_52w") or (float(daily["low"].min()) if daily is not None and len(daily) else None)

    cols = 1 if common.beginner() else 2   # plain-English labels need the room
    if prof:
        T.card("Key statistics", T.stat_grid(common.help_pairs([
            ("Market cap", T.fmt_big(p.get("market_cap")), "market_cap"),
            ("P/E (ttm)", T.num(p.get("pe_ttm"), 1), "pe"),
            ("Forward P/E", T.num(p.get("pe_fwd"), 1), "forward_pe"),
            ("EPS (ttm)", T.num(p.get("eps_ttm")), "eps"),
            ("Price / book", T.num(p.get("price_to_book"), 1), "price_to_book"),
            ("Dividend yield", T.pct(p.get("dividend_yield"), 2), "dividend_yield"),
            ("Beta", T.num(p.get("beta")), "beta"),
            ("Avg volume", T.fmt_big(p.get("avg_volume"), prefix=""), "volume"),
        ]), cols=cols))
        common.explain_button(f"{ticker} key statistics", {
            "market_cap": p.get("market_cap"), "pe_ttm": p.get("pe_ttm"), "pe_forward": p.get("pe_fwd"),
            "eps_ttm": p.get("eps_ttm"), "price_to_book": p.get("price_to_book"),
            "dividend_yield_%": p.get("dividend_yield"), "beta": p.get("beta"), "sector": p.get("sector")},
            ["market_cap", "pe", "forward_pe", "eps", "dividend_yield", "beta"], key=f"stats_{ticker}")
    else:
        T.data_unavailable("Key statistics", "ETFs and some symbols have no fundamentals")
    T.card("52-week range", T.range_bar(lo, hi, last), help=common.term_help("fifty_two_week_range"))

    if prof and (p.get("analyst_target") or p.get("analyst_rating")):
        target = p.get("analyst_target")
        upside = (target / last - 1) * 100 if target and last else None
        T.card("Wall Street consensus", T.stat_grid([
            ("Rating", (p.get("analyst_rating") or "—").replace("_", " ").title()),
            ("Analysts", T.num(p.get("analyst_count"), 0)),
            ("Mean target", T.money(target, 2)), ("Implied upside", T.signed(upside, 1)),
        ], cols=cols), help=common.term_help("analyst_rating"))

    port = common.guard(common.portfolio, mock)
    pos = port.positions.get(ticker) if port else None
    if pos:
        stop = risk.load_rules()["stop_loss_pct"]
        T.card("Your position", T.stat_grid(common.help_pairs([
            ("Shares", T.num(pos.qty, 0), None), ("Value", T.money(pos.market_value), None),
            ("Avg cost", T.money(pos.avg_entry_price, 2), None),
            ("P&L", T.signed(pos.unrealized_pl_pct), "unrealized_pl"),
            ("Weight", T.pct(pos.market_value / port.equity * 100), "position_size"),
            ("Room to stop", T.pct(pos.unrealized_pl_pct + stop), "stop_loss"),
        ]), cols=cols))
    else:
        T.card("Your position", '<div class="muted">The firm holds no position in this ticker.</div>')
    st.caption(f"Fundamentals: Yahoo Finance · updated {T.perth_time()} Perth")


AI_MODES = {"quick": "Quick note (~US$0.04)", "debate": "Bull vs Bear debate (~US$0.08)"}


def _tab_research(ticker, mock):
    a, b = st.columns([2, 1.3], vertical_alignment="bottom")
    mode = a.segmented_control("Mode", list(AI_MODES), format_func=AI_MODES.get, default="quick",
                               key="ws_ai_mode") or "quick"
    rounds = None
    if mode == "debate":
        rounds = b.segmented_control("Rebuttal rounds", [1, 2], default=min(2, max(1, config.DEBATE_ROUNDS)),
                                     format_func=lambda r: f"{r} round{'s' if r > 1 else ''}",
                                     key="ws_ai_rounds") or 1
        st.caption("A Bull and a Bear analyst argue from the same facts, code checks every number they cite, and a "
                   "senior Portfolio Manager judge decides. Debaters on "
                   f"{config.agent_model('debate')}, judge on {config.agent_model('debate', 'judge_model')}.")
    else:
        st.caption("The Analyst agent: gather data (prices, fundamentals, peers, earnings, technicals, ownership, "
                   "market regime, news) → interpret → write the thesis.")
    with st.form(f"analyse_{ticker}"):
        ctx = st.text_area("Extra context (optional)", height=70,
                           placeholder="e.g. notes from the latest earnings call, your own view to challenge")
        go = st.form_submit_button(f"Run {'the debate' if mode == 'debate' else 'AI research'} on {ticker}",
                                   type="primary", key="ai_go")
    if go:
        if mode == "debate":
            with st.spinner(f"Debating {ticker}: opening cases, rebuttals, fact check, verdict..."):
                r = common.guard(svc.run_debate, ticker, ctx, rounds, mock)
        else:
            with st.spinner(f"Analysing {ticker}: gathering data, interpreting, writing the note..."):
                r = common.guard(svc.run_analyst, ticker, ctx, mock)
        if r:
            st.session_state["open_note"] = r["run_id"]
    notes = svc.analyst_notes(mock, limit=100, ticker=ticker)
    if not notes:
        T.empty_state(f"No AI research on {ticker} yet. Run a quick note or a debate above.")
    for n in notes:
        p = n["proposal"]
        tag = f"{p['action']} {p.get('conviction', '')}/5" if p.get("action") in ("BUY", "SELL") else "no trade"
        is_new = n["run_id"] == st.session_state.get("open_note")
        chip = ":red-badge[debate]" if n["mode"] == "debate" else ":gray-badge[quick]"
        view = (n.get("verdict") or {}).get("view")
        with st.expander(f"{chip} {'New · ' if is_new else ''}{n['started_at'][:10]} · data as of "
                         f"{n.get('as_of', '?')}{' · ' + view if view else ''} · {tag}",
                         expanded=is_new or n is notes[0]):
            common.show_note(n)


def _tab_financials(ticker, prof, mock):
    fin = common.guard(common.financials, ticker, mock)
    p = prof or {}
    if fin is None or fin.empty:
        T.data_unavailable("Financial statements", "none on Yahoo Finance for this ticker")
    else:
        a, b = st.columns(2)
        with a:
            st.markdown("##### Revenue and net income (annual)")
            st.plotly_chart(charts.financials_chart(fin), width="stretch", config={"displaylogo": False})
        with b:
            st.markdown("##### Margins")
            st.plotly_chart(charts.margins_chart(fin), width="stretch", config={"displaylogo": False})
        table = fin.copy()
        if "revenue" in table:
            table["revenue growth %"] = table["revenue"].pct_change() * 100
        show = table.rename(columns={"revenue": "Revenue", "gross_profit": "Gross profit",
                                     "operating_income": "Operating income", "net_income": "Net income",
                                     "revenue growth %": "Revenue growth %"}).T
        st.dataframe(show.map(lambda v: "—" if pd.isna(v) else (f"{v:,.1f}%" if abs(v) < 1000 else T.big(v))),
                     width="stretch")
    if prof:
        c = st.columns(3)
        with c[0]:
            T.card("Profitability", T.stat_grid(common.help_pairs([
                ("Gross margin", T.pct(p.get("gross_margin"), scale=100), "gross_margin"),
                ("Operating margin", T.pct(p.get("operating_margin"), scale=100), "operating_margin"),
                ("Net margin", T.pct(p.get("profit_margin"), scale=100), "net_margin"),
                ("Return on equity", T.pct(p.get("roe"), scale=100), "roe")]), cols=1))
        with c[1]:
            T.card("Growth (y/y)", T.stat_grid(common.help_pairs([
                ("Revenue", T.pct(p.get("revenue_growth"), scale=100), "growth"),
                ("Earnings", T.pct(p.get("earnings_growth"), scale=100), "growth"),
                ("Revenue (ttm)", T.big(p.get("total_revenue")), "revenue")]), cols=1))
        with c[2]:
            T.card("Balance sheet & cash", T.stat_grid(common.help_pairs([
                ("Debt / equity", T.num(p.get("debt_to_equity"), 1), "debt_to_equity"),
                ("Free cash flow", T.big(p.get("free_cash_flow")), "free_cash_flow")]), cols=1))
        st.caption(f"Source: {p.get('source', 'Yahoo Finance')}. Figures can lag filings; check before acting.")
        facts = {k: p.get(k) for k in ("gross_margin", "operating_margin", "profit_margin", "roe", "revenue_growth",
                                       "earnings_growth", "total_revenue", "debt_to_equity", "free_cash_flow")}
        if fin is not None and not fin.empty:
            facts["annual_revenue_usd_bn"] = {y: round(v / 1e9, 2) for y, v in fin["revenue"].dropna().items()} \
                if "revenue" in fin else None
        common.explain_button(f"{ticker} financials", facts,
                              ["revenue", "net_income", "gross_margin", "net_margin", "debt_to_equity", "free_cash_flow"],
                              key=f"fin_{ticker}")


# --------------------------------------------------------------------------
# Deep research tabs (each only runs while open; data cached in ui/common.py)
# --------------------------------------------------------------------------
PLOT_CFG = charts.PLOT_CONFIG


PEER_TERMS = {"market_cap": "market_cap", "ret_1m": "return_pct", "ret_3m": "return_pct", "ret_1y": "return_pct",
              "pe_ttm": "pe", "pe_fwd": "forward_pe", "ev_ebitda": "ev_ebitda", "rev_growth": "growth",
              "gross_margin": "gross_margin", "op_margin": "operating_margin", "net_margin": "net_margin", "roe": "roe",
              "debt_equity": "debt_to_equity", "div_yield": "dividend_yield"}
# Workspace tab names -> labels (used by lessons' "Try it in the app" buttons)
TAB_LABELS = {"AI research": ":material/smart_toy: AI research", "Peers": ":material/groups: Peers",
              "Earnings": ":material/event: Earnings", "Technicals": ":material/show_chart: Technicals",
              "Financials": ":material/bar_chart: Financials", "Ownership": ":material/pie_chart: Ownership",
              "Profile": ":material/apartment: Profile", "News": ":material/newspaper: News",
              "Firm activity": ":material/history: Firm activity"}


def _fmt_metric(v, kind):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "—"
    return {"money": lambda x: f"${x:,.2f}", "big": T.big, "x": lambda x: f"{x:.1f}x",
            "chg": lambda x: f"{x:+.1f}%", "pct": lambda x: f"{x:.1f}%"}[kind](v)


def _tab_peers(ticker, mock):
    import research_data as rd

    data = common.guard(common.peer_data, ticker, mock)
    msg = st.session_state.pop("peers_msg", None)
    if msg:
        saved, problems = msg
        st.success(f"Peers saved: {', '.join(saved)}." if saved else "Using automatic peers.")
        for p in problems:
            st.warning(p)
    if not data or not data.get("table"):
        T.data_unavailable("Peer comparison")
        return
    p, tab = data["peers"], data["table"]
    head, btn = st.columns([4, 1], vertical_alignment="center")
    head.markdown(T.pill(f"Peers from {p['source']}", "info")
                  + (T.pill(f"Sector benchmark {p['etf']}") if p.get("etf") else "")
                  + f'<span class="muted">{T.esc(p.get("industry") or "")}</span>', unsafe_allow_html=True)
    if btn.button("Edit peers", icon=":material/edit:", width="stretch", key="ws_edit_peers"):
        dialogs.edit_peers(ticker, [x for x in p["peers"] if x != p.get("etf") or p["source"] == "peers.json"])

    metrics = rd.PEER_METRICS
    rows = tab["rows"] + [{"ticker": "Peer median", "name": "", **tab["median"]}]
    df = pd.DataFrame([{"Ticker": r["ticker"], "Name": r.get("name") or "",
                        **{lab: r.get(k) for k, (lab, _, _) in metrics.items()}} for r in rows])
    verdict = {metrics[k][0]: c["verdict"] for k, c in tab["compare"].items()}

    pal = T.palette()

    def style_row(row):
        if row["Ticker"] == ticker:
            return [(f"background-color: {pal['accent']}22; font-weight: 600;"
                     + (f" color: {pal['up']};" if verdict.get(col) == "better" else
                        f" color: {pal['down']};" if verdict.get(col) == "worse" else "")) for col in row.index]
        if row["Ticker"] == "Peer median":
            return [f"color: {pal['muted']}; font-style: italic;"] * len(row)
        return [""] * len(row)

    styled = df.style.apply(style_row, axis=1).format(
        {lab: (lambda v, k=kind: _fmt_metric(v, k)) for _, (lab, _, kind) in metrics.items()})
    common.table(styled, column_config={lab: st.column_config.Column(lab, help=common.term_help(PEER_TERMS.get(k)))
                                        for k, (lab, _, _) in metrics.items()})
    common.explain_button(f"{ticker} vs its peers", {
        metrics[k][0]: {"ticker": c["value"], "peer_median": c["median"], "vs": c["vs"]}
        for k, c in tab["compare"].items() if c["value"] is not None or c["median"] is not None},
        ["pe", "forward_pe", "net_margin", "growth", "debt_to_equity", "valuation"], key=f"peers_{ticker}")
    st.caption(f"{ticker} row: green = better than the peer median, red = worse, where the direction is clear "
               "(returns, growth, margins, ROE higher is better; debt/equity lower is better). Valuation "
               "multiples, size and yield stay neutral: cheaper is not automatically better. Source: Yahoo Finance; "
               "returns from Alpaca adjusted prices.")

    a, b = st.columns([1.4, 1], gap="large")
    with a:
        opts = [k for k in metrics if k not in ("price",)]
        key = st.selectbox("Compare", opts, index=opts.index("pe_fwd"), format_func=lambda k: metrics[k][0],
                           key="ws_peer_metric")
        lab, _, kind = metrics[key]
        st.plotly_chart(charts.peer_metric_chart(tab["rows"], key, lab, ticker, tab["median"].get(key),
                                                 suffix="%" if kind in ("pct", "chg") else "x" if kind == "x" else ""),
                        width="stretch", config=PLOT_CFG)
    with b:
        pe = data.get("pe_history")
        if pe:
            pos = f"{pe['position_pct']:.0f}% of the way up its range" if pe.get("position_pct") is not None else ""
            T.card(f"Valuation context · own P/E, {pe['years']} fiscal year-ends", T.stat_grid([
                ("Current P/E (ttm)", _fmt_metric(pe["current"], "x")), ("Median", _fmt_metric(pe["median"], "x")),
                ("Low", _fmt_metric(pe["min"], "x")), ("High", _fmt_metric(pe["max"], "x"))])
                + (T.range_bar(pe["min"], pe["max"], pe["current"]) if pe["current"] is not None else "")
                + f'<div class="muted" style="margin-top:6px">{T.esc(pos)}</div>')
            st.caption("P/E at each fiscal year end = adjusted close that day ÷ that year's diluted EPS "
                       "(yfinance keeps about 4 years).")
        else:
            T.card("Valuation context · own P/E range", '<div class="muted">unavailable (needs 3+ years of '
                                                         'positive annual EPS)</div>')


def _tab_earnings(ticker, mock):
    e = common.guard(common.earnings, ticker, mock)
    if not e:
        T.data_unavailable("Earnings", "ETFs and some tickers have none on Yahoo Finance")
        return
    if e["next_date"]:
        soon = e["days_until"] is not None and e["days_until"] <= 7
        chip = T.pill(f"Earnings in {e['days_until']} days: event risk for new trades", "down") if soon else ""
        T.card("Next earnings", f'<div class="meter-big">{T.esc(e["next_date"])} '
                                f'<span class="muted">{T.esc(e["next_time"] or "time n/a")} · in {e["days_until"]} '
                                f'days ({e["trading_days_until"]} trading days)</span></div>{chip}')
    else:
        T.card("Next earnings", '<div class="muted">date unavailable</div>')
    if not e["quarters"]:
        T.empty_state("No reported quarters available.")
        return
    c = st.columns(4)
    c[0].metric(common.term_label("Beat rate", "beat_rate"), T.pct(e["beat_rate"], 0),
                help=f"Share of the last {e['n']} quarters above the estimate.\n\n{common.term_help('beat_rate')}")
    c[1].metric(common.term_label("Avg surprise", "earnings_surprise"), T.signed(e["avg_surprise"], 1),
                help=common.term_help("earnings_surprise"))
    c[2].metric("Avg next-session move", T.signed(e["avg_move"], 1), help=common.term_help("post_earnings_move"))
    c[3].metric("Avg absolute move", T.pct(e["avg_abs_move"], 1),
                help="Typical size of the move, either way.\n\n" + (common.term_help("post_earnings_move") or ""))
    common.explain_button(f"{ticker} earnings record", {
        "next_report": e["next_date"], "days_until": e["days_until"], "quarters": e["n"], "beat_rate_%": e["beat_rate"],
        "avg_surprise_%": e["avg_surprise"], "avg_next_session_move_%": e["avg_move"],
        "avg_absolute_move_%": e["avg_abs_move"]},
        ["earnings_season", "earnings_surprise", "beat_rate", "post_earnings_move"], key=f"earn_{ticker}")
    a, b = st.columns([1.2, 1], gap="large")
    with a:
        st.markdown("##### EPS: estimate vs reported")
        st.plotly_chart(charts.eps_chart(e["quarters"]), width="stretch", config=PLOT_CFG)
    with b:
        st.markdown("##### Last quarters")
        common.table(pd.DataFrame([{"Reported": q["date"], "When": q["time"] or "—", "Estimate": q["eps_est"],
                                    "Actual": q["eps_actual"], "Surprise %": q["surprise_pct"],
                                    "Next-session move %": q["move_pct"]} for q in e["quarters"]]),
                     hide_index=True, width="stretch", column_config={
                         "Estimate": st.column_config.NumberColumn(format="$%.2f"),
                         "Actual": st.column_config.NumberColumn(format="$%.2f"),
                         "Surprise %": st.column_config.NumberColumn(format="%+.1f"),
                         "Next-session move %": st.column_config.NumberColumn(format="%+.2f")})
        st.caption("Move = close of the first session after the report vs the close before it "
                   "(same day for pre-market reports).")
    a, b = st.columns(2, gap="large")
    with a:
        if e.get("trend"):
            st.markdown("##### EPS estimate trend")
            common.table(pd.DataFrame(e["trend"]))
        if e.get("revisions"):
            st.markdown("##### Estimate revisions (number of analysts)")
            common.table(pd.DataFrame(e["revisions"]))
    with b:
        st.markdown("##### Upgrades and downgrades (90 days)")
        if e.get("rating_changes"):
            common.table(pd.DataFrame(e["rating_changes"]),
                         column_config={"target": st.column_config.NumberColumn("Target", format="$%.0f")})
        else:
            st.caption("None in the last 90 days, or unavailable.")


def _tab_technicals(ticker, prof, mock):
    import research_data as rd

    etf = rd.SECTOR_ETF.get((prof or {}).get("sector"))
    t = common.guard(common.technicals, ticker, etf, mock)
    if not t:
        T.data_unavailable("Technicals", "needs 60+ days of daily prices")
        return
    T.card(f"Technical summary · as of {t['as_of']}", f"<div>{T.esc(t['summary'])}</div>",
           help="A plain summary computed from the price chart. Indicators describe the past; they don't predict.")
    lv = t["levels"]
    advanced = common.show_advanced(f"macd_{ticker}", "MACD and Bollinger detail")
    metrics = [(common.term_label("RSI (14)", "rsi"), T.num(t["rsi"], 1), None, "rsi")]
    if advanced:
        metrics += [("MACD hist", T.num(t["macd_hist"], 3), None, "macd"),
                    ("Bollinger %B", T.num(t["bb_pct_b"], 2), None, "bollinger_bands")]
    metrics += [(common.term_label("ATR (14)", "atr"), T.money(t["atr"], 2),
                 f"{t['atr_pct']:.1f}% of price" if t["atr_pct"] else None, "atr"),
                ("52-week range", f"{lv['low_52w']:,.0f}–{lv['high_52w']:,.0f}", None, "fifty_two_week_range")]
    for col, (label, value, delta, key) in zip(st.columns(len(metrics)), metrics):
        col.metric(label, value, delta, delta_color="off", help=common.term_help(key))
    st.plotly_chart(charts.technical_chart(t["chart"], lv, show_macd=advanced), width="stretch", config=PLOT_CFG)
    st.caption("Last 6 months. Dashed lines: support (green) and resistance (red) from swing lows/highs, "
               "clustered within 1%. RSI guides at 30 and 70." + ("" if advanced else " MACD is hidden in Beginner mode."))
    common.explain_button(f"{ticker} technicals", {
        "summary": t["summary"], "rsi": t["rsi"], "macd_hist": t["macd_hist"], "bollinger_pct_b": t["bb_pct_b"],
        "atr_%_of_price": t["atr_pct"], "vs_50d_%": t["vs_50d"], "vs_200d_%": t["vs_200d"],
        "support": lv["support"], "resistance": lv["resistance"], "52w_low": lv["low_52w"], "52w_high": lv["high_52w"]},
        ["rsi", "macd", "moving_average", "support", "resistance", "atr"], key=f"tech_{ticker}")
    a, b = st.columns([1.5, 1], gap="large")
    with a:
        h, ctl = st.columns([2, 1], vertical_alignment="bottom")
        h.markdown("##### Relative strength (rebased to 100)")
        period = ctl.segmented_control("Period", ["3M", "1Y"], default="3M", key="ws_rs_period",
                                       label_visibility="collapsed") or "3M"
        curve = (t.get("rs") or {}).get(period)
        if curve is not None and len(curve):
            st.plotly_chart(charts.growth_chart(curve.rename(columns={"Ticker": ticker}), height=300),
                            width="stretch", config=PLOT_CFG)
        else:
            st.caption("Not enough history for this period.")
    with b:
        gaps = (t.get("rs_gap") or {}).get(period, {})
        T.card(f"{period}: {ticker} vs benchmarks", T.stat_grid(
            [(f"{ticker} return", T.signed(gaps.get("Ticker return %"), 1))]
            + [(f"vs {k}", T.signed(v, 1, " pts")) for k, v in gaps.items() if k != "Ticker return %"], cols=1))
        T.card("Key levels", T.stat_grid(
            [("Resistance", ", ".join(f"{x:,.2f}" for x in lv["resistance"]) or "none above"),
             ("Support", ", ".join(f"{x:,.2f}" for x in lv["support"]) or "none below"),
             ("52-week high", T.num(lv["high_52w"])), ("52-week low", T.num(lv["low_52w"]))], cols=1))


def _tab_ownership(ticker, mock):
    if common.beginner():
        st.caption("Ownership shows which big investors and company insiders hold the stock. It's useful context, but "
                   "more advanced than the other tabs.")
        if not common.show_advanced(f"own_{ticker}", "ownership and insider trades"):
            return
    o = common.guard(common.ownership, ticker, mock)
    if not o:
        T.data_unavailable("Ownership")
        return
    s = o.get("insider_summary") or {}
    c = st.columns(4)
    c[0].metric("Institutions", T.pct(o["inst_pct"], 1), help=common.term_help("institutional_ownership"))
    c[1].metric("Insiders", T.pct(o["insider_pct"], 2), help=common.term_help("insider_trading"))
    c[2].metric("Institutional holders", T.num(o["inst_count"], 0), help=common.term_help("institutional_ownership"))
    c[3].metric(f"Insider net, {s.get('months', 6)} months",
                "—" if not s else f"{'-' if s['net_value'] < 0 else '+'}{T.big(abs(s['net_value']))}",
                None if not s else f"{s['net_shares']:+,.0f} shares", delta_color="normal",
                help=common.term_help("insider_trading"))
    common.explain_button(f"{ticker} ownership", {
        "institutions_%": o["inst_pct"], "insiders_%": o["insider_pct"], "institution_count": o["inst_count"],
        "insider_buys_6m": s.get("buys"), "insider_sells_6m": s.get("sells"), "insider_net_usd": s.get("net_value")},
        ["institutional_ownership", "insider_trading"], key=f"own_{ticker}")
    a, b = st.columns(2, gap="large")
    with a:
        st.markdown("##### Top 10 institutional holders")
        if o["holders"]:
            common.table(pd.DataFrame(o["holders"]), column_config={
                "holder": "Holder", "pct_held": st.column_config.NumberColumn("% held", format="%.2f"),
                "shares": st.column_config.NumberColumn("Shares", format="%,.0f"),
                "value": st.column_config.NumberColumn("Value", format="$%,.0f"), "date": "Reported",
                "pct_change": st.column_config.NumberColumn("Change %", format="%+.2f")})
        else:
            st.caption("unavailable")
    with b:
        st.markdown("##### Insider transactions (6 months)")
        if s:
            st.markdown(T.pill(f"{s['buys']} buys", "up") + T.pill(f"{s['sells']} sells", "down")
                        + T.pill(f"{s['n_other']} other (grants, gifts, exercises)")
                        + f'<span class="muted">bought {T.big(s["buy_value"])} · sold {T.big(s["sell_value"])}</span>',
                        unsafe_allow_html=True)
        if o["insiders"]:
            common.table(pd.DataFrame(o["insiders"]).drop(columns=["text"]),
                         column_config={"shares": st.column_config.NumberColumn(format="%,.0f"),
                                        "value": st.column_config.NumberColumn(format="$%,.0f")})
        else:
            st.caption("No insider transactions in the last 6 months, or unavailable.")
    st.caption("Source: Yahoo Finance via yfinance (13F holdings lag by up to a quarter).")


def _tab_profile(prof):
    if not prof:
        T.data_unavailable("Company profile")
        return
    p = prof
    a, b = st.columns([2, 1])
    with a:
        st.markdown("##### Business")
        st.write(p.get("summary") or "—")
    with b:
        T.card("Company", T.stat_grid([
            ("Sector", p.get("sector") or "—"), ("Industry", p.get("industry") or "—"),
            ("Country", p.get("country") or "—"), ("Employees", T.num(p.get("employees"), 0)),
            ("Exchange", p.get("exchange") or "—")], cols=1))
        if p.get("website"):
            st.markdown(f"[{p['website']}]({p['website']})")


def _tab_news(ticker, mock):
    items = common.guard(common.news, ticker, mock) or []
    if not items:
        T.empty_state("No headlines in the last 14 days.")
        return
    now = datetime.now(timezone.utc)
    html = ""
    for n in items:
        t = pd.Timestamp(n["time"]) if n["time"] is not None else None
        age = ""
        if t is not None:
            hrs = (now - t.to_pydatetime()).total_seconds() / 3600
            age = f"{hrs:.0f}h ago" if hrs < 48 else t.tz_convert("Australia/Perth").strftime("%d %b")
        link = f'<a href="{T.esc(n["url"])}" target="_blank">{T.esc(n["headline"])}</a>' if n.get("url") \
            else T.esc(n["headline"])
        html += f'<div class="news-item">{link}<div class="news-meta">{T.esc(n.get("source", ""))} · {age}</div></div>'
    st.markdown(html, unsafe_allow_html=True)


def _tab_activity(ticker, mock):
    df = svc.ideas_log(mock)
    df = df[df["ticker"] == ticker]
    if df.empty:
        T.empty_state(f"The firm has no ideas or trades on {ticker} yet.")
        return
    common.table(df.drop(columns=["ticker"]),
                 column_config={"thesis": st.column_config.TextColumn(width="large")})


def page():
    T.apply()
    mock = common.is_mock()
    common.page_intro("Workspace", "Everything about one stock: live price, chart, key numbers and AI research. Hover "
                                   "any ⓘ for a definition, or use 'Explain this simply'.", "m2-01-market-cap")
    top_l, b1, b2, _ = st.columns([1.2, 1, 1, 2.2], vertical_alignment="center")
    with top_l:
        ticker = _ticker_picker(mock)
    if b1.button(f"Trade idea for {ticker}", icon=":material/add:", width="stretch", key="ws_new_idea"):
        dialogs.open_trade_idea(ticker)
    on_list = ticker in config.watchlist()
    if b2.button("On watchlist" if on_list else "Add to watchlist", width="stretch", key="ws_wl_toggle",
                 icon=":material/star:" if on_list else ":material/star_border:",
                 help="Click to remove from the watchlist" if on_list else "Add this ticker to the watchlist"):
        ok, msg = svc.remove_from_watchlist(ticker) if on_list else common.guard(svc.add_to_watchlist, ticker, mock) or (False, "")
        st.session_state["ws_toast"] = (ok, msg)
        common.overview.clear()
        st.rerun()
    toast = st.session_state.pop("ws_toast", None)
    if toast:
        (st.toast if toast[0] else st.warning)(toast[1])
    with st.spinner(f"Loading {ticker}..."):
        prof = common.guard(common.profile, ticker, mock)
    try:   # earnings chip is a bonus: never block the page on it
        earn = common.earnings(ticker, mock)
    except Exception:
        earn = None
    p = prof or {}
    chips = "".join(T.chip(x) for x in (p.get("sector"), p.get("industry"), p.get("exchange")) if x)
    if earn and earn.get("days_until") is not None and 0 <= earn["days_until"] <= 14:
        d = earn["days_until"]
        chips = T.chip(f"Earnings in {d} day{'s' if d != 1 else ''} ({earn['next_date']})",
                       "down" if d <= 7 else "info") + chips
    port = common.quiet(common.portfolio, mock)
    if port and ticker in port.positions:
        pos = port.positions[ticker]
        chips = T.chip(f"Held · {pos.qty:,.0f} sh · {T.fmt_delta(pos.unrealized_pl_pct, 1)}", "info") + chips
    _live_header(ticker, prof, mock, chips)
    q = common.quiet(common.quote, ticker, mock)
    if q:
        common.explain_button(f"{ticker} live quote", {
            "ticker": ticker, "name": p.get("name"), "price": round(q["price"], 2),
            "change_today_%": round(q["change_pct"], 2), "previous_close": round(q["prev_close"], 2),
            "sector": p.get("sector"), "earnings_in_days": (earn or {}).get("days_until")},
            ["stock", "volatility", "earnings_season"], key=f"quote_{ticker}")
    main, side = st.columns([3, 1.25], gap="medium")
    with main:
        _chart_block(ticker, mock)
    with side:
        with st.container(height=SIDE_H, border=False):   # aligned to the chart's height; scrolls if longer
            _side_panel(ticker, prof, mock)

    # Lazy tabs: only the open tab's code (and data loading) runs.
    labels = list(TAB_LABELS.values())
    bodies = [lambda: _tab_research(ticker, mock), lambda: _tab_peers(ticker, mock),
              lambda: _tab_earnings(ticker, mock), lambda: _tab_technicals(ticker, prof, mock),
              lambda: _tab_financials(ticker, prof, mock), lambda: _tab_ownership(ticker, mock),
              lambda: _tab_profile(prof), lambda: _tab_news(ticker, mock), lambda: _tab_activity(ticker, mock)]
    for tab, body in zip(st.tabs(labels, key="ws_tabs", on_change="rerun"), bodies):
        if tab.open:
            with tab:
                body()
