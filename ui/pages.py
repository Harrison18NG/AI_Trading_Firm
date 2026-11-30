"""Watchlist, Approvals, Portfolio, Performance, Reports, Ideas log and Settings.
(Morning brief: ui/brief.py · Workspace: ui/workspace.py · Market pulse: ui/market_pulse.py)
Display only; shared look from ui/theme.py, shared table formats from common.COLS."""
import pandas as pd
import streamlit as st

import config
import services as svc
from agents import risk
from ui import charts, common, dialogs
from ui import theme as T

C = common.COLS


def _click_to_open(df, key, ticker_col="Ticker", **kwargs):
    """A table where clicking a row opens that ticker in the Workspace."""
    event = common.table(df, key=key, on_select="rerun", selection_mode="single-row", **kwargs)
    rows = event.selection.rows if event and event.selection else []
    if rows:
        common.open_ticker(df.iloc[rows[0]][ticker_col])


# --------------------------------------------------------------------------
# Run Research / Risk (buttons live on the Morning brief; results shown under them)
# --------------------------------------------------------------------------
def show_desk_results(run_research, run_risk, mock):
    if run_research:
        with st.spinner("Research agent is reading the market..."):
            r = common.guard(svc.run_research, mock)
        if r:
            st.success(f"Run #{r['run_id']}: {len(r['ideas'])} idea(s) from data as of {r['as_of']}.")
            for idea in r["ideas"]:
                with st.container(border=True):
                    st.markdown(T.chip(idea["action"], "up" if idea["action"] == "BUY" else "down")
                                + f"**{idea['ticker']}** · conviction {idea['conviction']}/5", unsafe_allow_html=True)
                    st.write(idea["thesis"])
                    st.caption("Evidence: " + "; ".join(idea["evidence"]))
            for p in r["problems"]:
                st.warning(f"Dropped by format checks: {p}")
    if run_risk:
        with st.spinner("Risk agent is checking the rules..."):
            r = common.guard(svc.run_risk, mock)
        if r is not None:
            if not r["decisions"] and not r["stop_sells"]:
                T.empty_state("Nothing to review: no new ideas and no stop-losses hit.")
            for d in r["decisions"]:
                ok = d["status"] == "pending_approval"
                (st.success if ok else st.warning)(
                    f"{'PASS' if ok else 'REJECT'} · {d['action']} {d['ticker']} (conv {d['conviction']}): {d['note']}")
            for s in r["stop_sells"]:
                st.error(f"STOP-LOSS · SELL {s['qty']} {s['ticker']}: {s['note']}")
            common.clear_trading_caches()


# --------------------------------------------------------------------------
def today():
    """Watchlist page (was 'Today'): the full table, pipeline counts and the watchlist tools."""
    mock = common.is_mock()
    common.page_intro("Watchlist", "The stocks the Research agent studies every run, with their recent moves. "
                                   "Click a row to see everything about one stock.", "m3-03-moving-averages")
    actions = T.page_header("Watchlist", "Click a row to open it in the Workspace.",
                            updated=common.updated("overview"))
    with actions:
        if st.button("New trade idea", icon=":material/add:", key="today_new_idea"):
            dialogs.open_trade_idea()
        if st.button("Edit watchlist", icon=":material/edit:", key="today_edit_wl"):
            dialogs.watchlist_editor()
    counts = [("Waiting for Risk", "pending_risk"), ("Waiting for you", "pending_approval"),
              ("Approved, not sent", "approved"), ("Orders to fill", "submitted")]
    cols = st.columns(4)
    for col, (label, status) in zip(cols, counts):
        with col:
            T.kpi_card(label, str(len(svc.ideas_with_status(status, mock))))
    res = common.guard(common.overview, mock, tuple(config.watchlist()))
    if not res:
        T.data_unavailable("Watchlist prices")
        return
    snap, as_of = res
    df = snap.reset_index().rename(columns={
        "ticker": "Ticker", "last_close": "Last", "ret_1d_%": "1D %", "ret_5d_%": "5D %", "ret_20d_%": "20D %",
        "vol_20d_ann_%": "Vol (ann)", "vs_50d_ma_%": "vs 50D MA", "volume_vs_20d_avg": "Volume vs avg"})
    _click_to_open(df, "watch", column_config={
        "Last": C.price(), "1D %": C.pct(help=common.term_help("return_pct")), "5D %": C.pct(),
        "20D %": C.pct(), "vs 50D MA": C.pct(help=common.term_help("moving_average")),
        "Vol (ann)": C.pct_plain(help=common.term_help("volatility")),
        "Volume vs avg": C.ratio(help=common.term_help("volume"))})
    st.caption(f"{len(config.watchlist())} tickers · daily closes as of {as_of} (IEX feed).")


# --------------------------------------------------------------------------
SOURCE = {"analyst": ("from Analyst", "info"), "debate": ("from Debate", "info"), "manual": ("Your idea", "info"),
          "stop_loss": ("STOP-LOSS", "down"), "research": ("Research agent", "")}


def _ticket(r):
    """One pending trade as an order ticket."""
    value = (r["qty"] or 0) * (r["risk_price"] or 0)
    side = r["action"]
    src_label, src_kind = SOURCE.get(r.get("source") or "research", ("", ""))
    cells = [("Side", f'<span class="ticket-side {"up" if side == "BUY" else "down"}">'
                      f'{"▲" if side == "BUY" else "▼"} {side}</span>'),
             ("Quantity", f'<span class="ticket-v">{r["qty"]:,}</span>' if r["qty"] else "—"),
             ("Ticker", f'<span class="ticket-v">{T.esc(r["ticker"])}</span>'),
             ("Price (planned)", f'<span class="ticket-v">{T.fmt_price(r["risk_price"])}</span>'),
             ("Value" + T.hint(common.term_help("position_size")),
              f'<span class="ticket-v">{T.fmt_price(value, 0)}</span>'),
             ("Conviction" + T.hint(common.term_help("conviction")),
              f'<span class="ticket-v">{r["conviction"]}/5</span>'),
             ("Source", T.chip(src_label, src_kind) if src_label else "—")]
    grid = "".join(f'<div><div class="ticket-k">{k}</div>{v}</div>' for k, v in cells)
    st.markdown(f'<div class="ticket {"buy" if side == "BUY" else "sell"}"><div class="ticket-k">Idea #{r["id"]} · '
                f'{T.esc((r.get("created_at") or "")[:16].replace("T", " "))} UTC</div>'
                f'<div class="ticket-grid">{grid}</div></div>', unsafe_allow_html=True)


def approvals():
    mock = common.is_mock()
    common.page_intro("Approvals", "Every trade waits here for your decision. Read the thesis and the risk-desk note, "
                                   "write why, then approve or reject. Nothing trades without you.",
                      "m7-04-why-you-approve")
    T.page_header("Approvals", "You are the final check. Every trade needs your decision and, ideally, a note on why.")
    pending = svc.ideas_with_status("pending_approval", mock)
    if not pending:
        T.empty_state("Nothing waiting for your decision.")
    for r in pending:
        with st.container(border=True):
            _ticket(r)
            a, b = st.columns([3, 2], gap="large")
            with a:
                st.markdown(f"**Thesis.** {r['thesis']}")
                ev = common.evidence_list(r["evidence"])
                if ev:
                    st.markdown("**Evidence.** " + "; ".join(ev))
                if r["risks"]:
                    st.markdown(f"**Risks.** {r['risks']}")
            with b:
                T.card("Risk desk", f'<div>{T.esc(r["risk_note"])}</div>')
                if r.get("override_rules"):
                    st.caption("You allowed this idea to exceed your risk rules.")
            with st.form(f"decide_{r['id']}", border=False, enter_to_submit=False):
                note = st.text_input("Your note (why?)", key=f"note_{r['id']}",
                                     placeholder="e.g. keep small, too volatile / agree with the defensive thesis")
                row = st.container(horizontal=True)
                ok = row.form_submit_button("Approve", icon=":material/check:", type="primary", key=f"ok_{r['id']}")
                no = row.form_submit_button("Reject", icon=":material/close:", key=f"no_{r['id']}")
                ws = row.form_submit_button("Open in Workspace", icon=":material/open_in_new:", type="tertiary",
                                            key=f"ws_{r['id']}")
            if ok or no:
                svc.decide(r["id"], bool(ok), note)
                st.rerun()
            if ws:
                common.open_ticker(r["ticker"])

    st.markdown("## Send approved trades")
    approved = svc.ideas_with_status("approved", mock)
    if not approved:
        st.caption("No approved trades waiting to be sent.")
    else:
        clock = common.guard(common.market_clock, mock)
        if clock:
            st.markdown(T.chip("Market open", "up") if clock[0] else
                        T.chip("Market closed") + f'<span class="muted">Orders will wait for the open ({clock[1]} UTC).</span>',
                        unsafe_allow_html=True)
        common.table(pd.DataFrame([{"#": r["id"], "Action": r["action"], "Ticker": r["ticker"], "Qty": r["qty"],
                                    "Value": r["qty"] * r["risk_price"]} for r in approved]),
                     column_config={"Value": C.money(), "Qty": C.int()})
        sure = st.checkbox(f"I confirm sending {len(approved)} market order(s) to the PAPER account")
        if st.button("Send orders", icon=":material/send:", type="primary", disabled=not sure):
            for r, ok, msg in common.guard(svc.execute_approved, mock) or []:
                (st.success if ok else st.error)(
                    f"{'Sent' if ok else 'Failed'} #{r['id']} {r['action']} {r['qty']} {r['ticker']} [{msg}]")
            common.clear_trading_caches()

    st.markdown("## Orders waiting to fill")
    submitted = svc.ideas_with_status("submitted", mock)
    st.caption(f"{len(submitted)} order(s) sent and not yet confirmed.")
    if submitted and st.button("Check fills", icon=":material/sync:"):
        for r, state, detail in common.guard(svc.sync_orders, mock) or []:
            {"filled": st.success, "failed": st.error}.get(state, st.info)(
                f"{state.upper()} #{r['id']} {r['action']} {r['qty']} {r['ticker']} {detail}")
        common.clear_trading_caches()


# --------------------------------------------------------------------------
def portfolio():
    mock = common.is_mock()
    common.page_intro("Portfolio", "What the paper account holds right now, how much is in cash, and how close each "
                                   "position is to its stop-loss.", "m4-01-diversification")
    actions = T.page_header("Portfolio", "The paper account right now. Click a position to open it in the Workspace.",
                            updated=common.updated("portfolio"))
    if actions.button("Refresh", icon=":material/refresh:", key="port_refresh"):
        common.portfolio.clear()
    port = common.guard(common.portfolio, mock)
    if not port:
        T.data_unavailable("Paper account")
        return
    rules = risk.load_rules()
    invested = sum(p.market_value for p in port.positions.values())
    pnl = port.equity - port.last_equity if port.last_equity else None
    c = st.columns(5)
    with c[0]:
        T.kpi_card("Equity", T.fmt_price(port.equity, 0), help=common.term_help("equity_value"))
    with c[1]:
        T.kpi_card("Today's P&L", help=common.term_help("todays_pnl"), value= T.fmt_price(pnl, 0) if pnl is not None else T.DASH,
                   delta=pnl / port.last_equity * 100 if pnl is not None and port.last_equity else None)
    with c[2]:
        T.kpi_card("Cash", T.fmt_price(port.cash, 0), help=common.term_help("cash_buffer"),
                   sub=f"{port.cash / port.equity * 100:.0f}% · min {rules['min_cash_pct']}%")
    with c[3]:
        T.kpi_card("Invested", T.fmt_price(invested, 0), sub=f"{invested / port.equity * 100:.0f}% of equity")
    with c[4]:
        T.kpi_card("Positions", f"{len(port.positions)} / {rules['max_open_positions']}",
                   help=common.term_help("diversification"))
    if not port.positions:
        T.empty_state("No open positions yet. Approved trades appear here once they fill.")
        return
    df = pd.DataFrame([{
        "Ticker": p.ticker, "Shares": p.qty, "Avg cost": p.avg_entry_price, "Price": p.current_price,
        "Today %": p.change_today_pct, "Value": p.market_value, "Weight %": p.market_value / port.equity * 100,
        "P&L %": p.unrealized_pl_pct, "Room to stop %": p.unrealized_pl_pct + rules["stop_loss_pct"],
    } for p in port.positions.values()]).sort_values("Value", ascending=False)
    _click_to_open(df, "positions", column_config={
        "Shares": C.num(digits=0), "Avg cost": C.price(), "Price": C.price(), "Today %": C.pct(), "Value": C.money(),
        "Weight %": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=rules["max_position_pct"]),
        "P&L %": C.pct(help=common.term_help("unrealized_pl")),
        "Room to stop %": C.pct_plain(help=common.term_help("stop_loss"))})
    st.caption(f"Weight bar is scaled to your {rules['max_position_pct']}% position cap. 'Room to stop' is how far "
               f"a position can fall before the -{rules['stop_loss_pct']}% stop-loss asks you to sell.")


# --------------------------------------------------------------------------
def performance():
    mock = common.is_mock()
    common.page_intro("Performance", "How the firm has done against simply owning the S&P 500 (SPY), and which "
                                     "decision-maker's ideas have worked.", "m7-03-judging-ai-output")
    actions = T.page_header("Performance", "How the firm is doing against the S&P 500, and how each decision-maker "
                                           "scores.", updated=common.updated("performance"))
    if actions.button("Recalculate", icon=":material/refresh:", key="perf_refresh"):
        common.performance.clear()
    out = common.guard(common.performance, mock)
    if not out:
        T.data_unavailable("Performance")
        return
    firm, spy = out["firm"], out["spy"]
    if firm.get("days", 0) < 2:
        T.empty_state("Not enough account history yet. This fills in after 2+ trading days.")
    else:
        c = st.columns(4)
        for col, k, label in zip(c, ("total_ret_%", "max_drawdown_%", "sharpe"),
                                 ("Total return", "Max drawdown", "Sharpe ratio")):
            f, b = firm.get(k), spy.get(k)
            with col:
                tip = common.term_help({"total_ret_%": "return_pct", "max_drawdown_%": "drawdown",
                                        "sharpe": "sharpe_ratio"}[k])
                if k == "sharpe":
                    T.kpi_card(label, T.num(f), sub=f"SPY {T.num(b)}" if b is not None else "needs 20+ days",
                               neutral=True, help=tip)
                else:
                    T.kpi_card(label, T.fmt_pct(f), help=tip, delta=None if f is None or b is None else f - b,
                               delta_text=None if f is None or b is None else f"{T.fmt_delta(f - b, suffix=' pts')} vs SPY")
        with c[3]:
            T.kpi_card("Trading days", str(firm["days"]))
        if not out["curve"].empty:
            st.markdown("## Growth of 100: firm vs SPY")
            st.plotly_chart(charts.growth_chart(out["curve"]), width="stretch", config=charts.PLOT_CONFIG)

    st.markdown("## Scorecard")
    st.caption("Every idea, approved or not, measured against SPY over the same days. "
               "**Alpha** = idea return minus SPY. **Hit rate** = share of ideas that beat SPY.")
    card = out["scorecard"]
    if card.empty or card["scored"].sum() == 0:
        T.empty_state("No ideas are old enough to score yet (each needs 1+ trading day).")
    else:
        common.table(card, hide_index=False, column_config={
            "ideas": C.int("Ideas"), "scored": C.int("Scored"),
            "avg_ret_%": C.pct("Avg return", help=common.term_help("return_pct")),
            "avg_alpha_%": C.pct("Avg alpha", help=common.term_help("alpha")),
            "hit_rate_%": st.column_config.ProgressColumn("Hit rate", format="%.0f%%", min_value=0, max_value=100,
                                                          help=common.term_help("hit_rate"))})
        st.caption("Small samples mean little: wait for 20–30+ scored ideas before drawing conclusions.")
    if not out["slippage"].empty:
        T.kpi_card("Average slippage", T.fmt_pct(out["slippage"].mean(), 3),
                   sub="+ means you paid more than planned", neutral=True, help=common.term_help("slippage"))
    with st.expander("Every idea, scored"):
        common.table(out["scores"])
        st.download_button("Download CSV (for Power BI)", out["scores"].to_csv(index=False), icon=":material/download:",
                           file_name="idea_scores.csv", mime="text/csv")


# --------------------------------------------------------------------------
def reports():
    mock = common.is_mock()
    common.page_intro("Reports", "Written summaries of the firm's day or week, from its own numbers. A weekly read is "
                                 "a good habit.", "m6-05-plan-and-journal")
    actions = T.page_header("Reports", "The Reporting agent writes up the period from the firm's own numbers "
                                       "(Haiku, under US$0.01 per report).")
    period = "daily" if actions.button("Write daily report", icon=":material/edit_note:", type="primary",
                                       key="rep_daily") else \
        "weekly" if actions.button("Write weekly report", icon=":material/date_range:", key="rep_weekly") else None
    if period:
        with st.spinner(f"Writing the {period} report..."):
            r = common.guard(svc.run_report, period, mock)
        if r:
            st.success(f"Saved to reports/{r['path'].name}")
            st.session_state["report_pick"] = r["path"]
    files = svc.list_reports()
    if not files:
        T.empty_state("No reports yet. Write the first one with the button above.")
        return
    left, right = st.columns([1, 3], gap="large")
    with left:
        pick = st.radio("Past reports", files, format_func=lambda f: f.stem.replace("_", " ").capitalize(),
                        index=files.index(st.session_state["report_pick"]) if st.session_state.get("report_pick") in files else 0)
    with right:
        with st.container(border=True):
            st.markdown(pick.read_text(encoding="utf-8"))
        st.download_button("Download", pick.read_text(encoding="utf-8"), file_name=pick.name, icon=":material/download:")


# --------------------------------------------------------------------------
def ideas_log():
    mock = common.is_mock()
    common.page_intro("Ideas log", "Every idea, where it came from and what happened to it: your trading journal.",
                      "m6-05-plan-and-journal")
    T.page_header("Ideas log", "Every idea the firm has had, where it came from, and what happened to it.")
    df = svc.ideas_log(mock)
    if df.empty:
        T.empty_state("No ideas yet. Run Research on the Morning brief.")
        return
    a, b = st.columns([3, 1])
    statuses = sorted(df["status"].unique())
    pick = a.multiselect("Status", statuses, default=statuses)
    tick = b.text_input("Ticker filter").upper().strip()
    view = df[df["status"].isin(pick)]
    if tick:
        view = view[view["ticker"].str.contains(tick)]
    view = view.rename(columns={"ticker": "Ticker"})
    _click_to_open(view, "log", column_config={
        "thesis": C.text("Thesis", width="large"), "risk_price": C.price("Planned"), "fill_price": C.price("Fill"),
        "qty": C.num("Qty", digits=0), "created_at": C.text("Created")})


# --------------------------------------------------------------------------
def settings():
    common.page_intro("Settings", "The risk rules the Risk agent applies to every trade. Smaller limits mean smaller "
                                  "possible losses.", "m4-02-position-sizing")
    T.page_header("Settings", "Your firm's rules and connections.")
    r = risk.load_rules()
    st.markdown("## Risk rules")
    st.caption("Changes apply to the next Risk run; every run records the rules it used.")
    with st.form("rules"):
        a, b = st.columns(2)
        new = {
            "max_position_pct": a.number_input("Max position size (% of portfolio)", 1, 50, int(r["max_position_pct"]),
                                               help=common.term_help("position_size")),
            "high_vol_threshold_pct": a.number_input("High-volatility threshold (annualised %)", 10, 200,
                                                     int(r["high_vol_threshold_pct"])),
            "high_vol_max_position_pct": a.number_input("Max position for high-vol stocks (%)", 1, 50,
                                                        int(r["high_vol_max_position_pct"])),
            "size_by_conviction": a.toggle("Size by conviction (conviction/5 of the cap)", bool(r["size_by_conviction"])),
            "max_open_positions": b.number_input("Max open positions", 1, 50, int(r["max_open_positions"])),
            "min_cash_pct": b.number_input("Minimum cash (% of portfolio)", 0, 90, int(r["min_cash_pct"]),
                                           help=common.term_help("cash_buffer")),
            "min_conviction": b.number_input("Minimum conviction to trade (1–5)", 1, 5, int(r["min_conviction"])),
            "stop_loss_pct": b.number_input("Stop-loss (% below entry)", 1, 50, int(r["stop_loss_pct"]),
                                            help=common.term_help("stop_loss")),
        }
        if st.form_submit_button("Save rules", icon=":material/save:", type="primary"):
            svc.save_rules(new)
            st.success("Saved. The next Risk run will use these rules.")

    st.markdown("## Connections")
    a, b = st.columns(2)
    with a:
        T.card("API keys (values never shown)", T.stat_grid(
            [(k, "set" if k not in config.missing_keys() else "MISSING")
             for k in ("ANTHROPIC_API_KEY", "ALPACA_API_KEY", "ALPACA_SECRET_KEY")], cols=1))
    with b:
        T.card("Agents", T.stat_grid([("Research", f"{config.agent_model('research')} · prompt {config.prompt_version('research')}"),
                                      ("Analyst", config.agent_model("analyst")),
                                      ("Reports", config.REPORT_MODEL), ("Debaters", config.agent_model("debate")),
                                      ("Debate judge", config.agent_model("debate", "judge_model"))], cols=1))
    st.caption("Change the models in .env, then restart the app. Light/dark theme: app menu ⋮ › Settings › Theme. "
               "Mock mode: the ⚙ menu in the header.")

    st.markdown("## Watchlist")
    st.markdown("".join(T.chip(t) for t in config.watchlist()), unsafe_allow_html=True)
    if st.button("Edit watchlist", icon=":material/edit:", type="primary", key="set_edit_wl"):
        dialogs.watchlist_editor()
