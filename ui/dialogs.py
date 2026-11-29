"""Pop-up panels: edit the watchlist, and submit your own trade idea."""
import streamlit as st

import config
import services as svc
from ui import common
from ui import theme as T


# --------------------------------------------------------------------------
# Watchlist editor
# --------------------------------------------------------------------------
@st.dialog("Edit watchlist", width="medium")
def watchlist_editor():
    mock = common.is_mock()
    wl = config.watchlist()
    st.caption(f"{len(wl)} tickers. Research reads all of them every run; more tickers means a slightly "
               "higher AI cost per run (still cents). Click a ticker to remove it.")
    cols = st.columns(4)
    for i, t in enumerate(wl):
        if cols[i % 4].button(t, icon=":material/close:", key=f"wl_rm_{t}", width="stretch", help=f"Remove {t}"):
            ok, msg = svc.remove_from_watchlist(t)
            st.session_state["wl_msg"] = (ok, msg)
            common.overview.clear()
            st.rerun(scope="fragment")

    with st.form("wl_add", clear_on_submit=True, border=False):
        a, b = st.columns([3, 1], vertical_alignment="bottom")
        new = a.text_input("Add tickers", placeholder="e.g. AMD, PLTR, QQQ (comma-separated)")
        if b.form_submit_button("Add", type="primary", width="stretch") and new.strip():
            msgs = []
            for t in [x for x in new.replace(" ", ",").split(",") if x.strip()]:
                with st.spinner(f"Checking {t.upper()}..."):
                    msgs.append(svc.add_to_watchlist(t, mock))
            st.session_state["wl_msg"] = msgs
            common.overview.clear()
            st.rerun(scope="fragment")

    msg = st.session_state.pop("wl_msg", None)
    for ok, text in ([msg] if isinstance(msg, tuple) else msg or []):
        (st.success if ok else st.warning)(text)

    c1, c2 = st.columns(2)
    if c1.button("Reset to default list", width="stretch"):
        config.reset_watchlist()
        common.overview.clear()
        st.rerun(scope="fragment")
    if c2.button("Done", type="primary", width="stretch"):
        st.rerun()


# --------------------------------------------------------------------------
# Peer group editor (Workspace > Peers)
# --------------------------------------------------------------------------
@st.dialog("Edit peers", width="medium")
def edit_peers(ticker, current):
    mock = common.is_mock()
    st.caption(f"Up to 8 US-listed peers for {ticker}. New tickers are checked against Alpaca and saved to "
               "peers.json. 'Use automatic peers' removes the entry, so peers come from your watchlist "
               "(same industry, then same sector), or the sector ETF.")
    pick = st.multiselect("Peers", list(dict.fromkeys(current + [t for t in config.watchlist() if t != ticker])),
                          default=current, accept_new_options=True, max_selections=8, key=f"peer_pick_{ticker}",
                          placeholder="Type a ticker and press Enter")
    a, b, c = st.columns(3)
    if a.button("Save", type="primary", width="stretch"):
        with st.spinner("Checking tickers..."):
            saved, problems = svc.save_peers(ticker, pick, mock)
        st.session_state["peers_msg"] = (saved, problems)
        common.peer_data.clear()
        st.rerun()
    if b.button("Use automatic peers", width="stretch"):
        svc.save_peers(ticker, [], mock)
        st.session_state["peers_msg"] = ([], [])
        common.peer_data.clear()
        st.rerun()
    if c.button("Cancel", width="stretch"):
        st.rerun()


# --------------------------------------------------------------------------
# Your own trade idea
# --------------------------------------------------------------------------
def open_trade_idea(ticker=None):
    """Call this from a button: starts a fresh idea form."""
    _reset_idea()
    trade_idea(ticker)


def _reset_idea():
    for k in ("idea_draft", "idea_review", "idea_done", "idea_ticker", "idea_action", "idea_conv", "idea_thesis",
              "idea_mode", "idea_size", "idea_challenge", "idea_override", "idea_cmode"):
        st.session_state.pop(k, None)


@st.dialog("New trade idea", width="large")
def trade_idea(ticker=None):
    mock = common.is_mock()
    done = st.session_state.get("idea_done")
    if done:
        _after_submit(done, mock)
        return
    draft = st.session_state.get("idea_draft")
    if draft and st.session_state.get("idea_review"):
        _review_step(draft, mock)
        return

    st.caption("Your idea goes through the same process as the AI's: the Risk agent checks it against your rules "
               "and the portfolio, then it waits on Approvals for your final yes.")
    a, b, c = st.columns([1.3, 1, 1.2])
    t = a.text_input("Ticker", value=(ticker or "").upper(), placeholder="e.g. NVDA", key="idea_ticker")
    action = b.segmented_control("Action", ["BUY", "SELL"], default="BUY", key="idea_action")
    conviction = c.select_slider("Conviction", options=[1, 2, 3, 4, 5], value=3, key="idea_conv")
    thesis = st.text_area("Your thesis (why?)", height=90, key="idea_thesis",
                          placeholder="e.g. Pulled back 15% to the 200-day average while earnings estimates "
                                      "keep rising; data-centre demand intact.")
    s1, s2 = st.columns([1.6, 1])
    mode = s1.radio("Position size", svc.SIZE_MODES, horizontal=True, key="idea_mode")
    hint = {"Number of shares": "Shares", "Dollar amount": "Amount (US$)", "% of portfolio": "Percent of equity"}
    value = s2.number_input(hint.get(mode, "Size"), min_value=0.0, value=0.0, step=1.0, key="idea_size",
                            disabled=mode == "Let Risk decide",
                            help="Risk trims anything above your rule cap unless you allow exceeding the rules.")
    o1, o2 = st.columns(2)
    challenge = o1.checkbox("Ask AI to challenge it first", key="idea_challenge",
                            help="The AI checks your thesis against the data and argues the other side.")
    override = o2.checkbox("Allow it to exceed my risk rules", key="idea_override",
                           help="Risk warns instead of trimming. Hard limits (cash available, shares held) still apply.")
    cmode = "quick"
    if challenge:
        cmode = st.segmented_control(
            "Challenge", ["quick", "debate"], default="quick", key="idea_cmode",
            format_func={"quick": "Quick review (~US$0.04)", "debate": "Full debate (~US$0.08)"}.get,
            help="Full debate: your thesis is the opening case for your side (Bull for BUY, Bear for SELL); the AI "
                 "argues the other side and rebuts you, then a judge decides whether your idea holds up.") or "quick"
    go = st.button("Continue", type="primary", key="idea_continue")

    if go:
        draft = {"ticker": t.strip().upper(), "action": action or "BUY", "thesis": thesis, "conviction": conviction,
                 "size_mode": mode, "size_value": (value or None) if mode != "Let Risk decide" else None,
                 "override": override}
        if not draft["ticker"]:
            st.warning("Enter a ticker.")
            return
        if not thesis.strip():
            st.warning("Write a short thesis: it's how the scorecard learns from your ideas.")
            return
        st.session_state["idea_draft"] = draft
        if challenge:
            what = "debating" if cmode == "debate" else "reviewing"
            with st.spinner(f"The AI is {what} your {draft['action']} {draft['ticker']} idea..."):
                r = common.guard(svc.challenge_idea, draft["ticker"], draft["action"], thesis, mock, cmode,
                                 conviction)
            if r:
                st.session_state["idea_review"] = r
                st.rerun(scope="fragment")
            return
        _submit(draft, mock)


def _review_step(draft, mock):
    r = st.session_state["idea_review"]
    p = r["proposal"]
    agrees = p.get("action") == draft["action"]
    st.markdown(T.pill(f"Your idea: {draft['action']} {draft['ticker']}", "info") +
                (T.pill("AI would make this trade", "up") if agrees else T.pill("AI would NOT make this trade", "down")),
                unsafe_allow_html=True)
    if r.get("mode") == "debate":
        common.show_debate(r, compact=True)
    else:
        with st.container(height=380):
            st.markdown(r["note"])
    a, b, c = st.columns(3)
    if a.button("Submit to Risk anyway" if not agrees else "Submit to Risk", type="primary", width="stretch"):
        _submit(draft, mock)
    if b.button("Edit my idea", width="stretch"):
        st.session_state.pop("idea_review", None)
        st.rerun(scope="fragment")
    if c.button("Drop it", width="stretch"):
        _reset_idea()
        st.rerun()


def _submit(draft, mock):
    try:
        idea_id = svc.submit_manual_idea(draft["ticker"], draft["action"], draft["thesis"], draft["conviction"],
                                         draft["size_mode"], draft["size_value"], draft["override"], mock)
    except ValueError as e:
        st.warning(str(e))
        return
    st.session_state.pop("idea_review", None)
    st.session_state["idea_done"] = idea_id
    st.rerun(scope="fragment")


def _after_submit(idea_id, mock):
    d = st.session_state.get("idea_draft", {})
    st.success(f"Idea #{idea_id} logged: {d.get('action')} {d.get('ticker')}. It's waiting for the Risk agent.")
    a, b = st.columns(2)
    if a.button("Run Risk now", type="primary", width="stretch"):
        with st.spinner("Risk agent is checking..."):
            r = common.guard(svc.run_risk, mock)
        if r is not None:
            for dec in r["decisions"]:
                if dec["idea_id"] == idea_id:
                    ok = dec["status"] == "pending_approval"
                    (st.success if ok else st.warning)(f"{'PASS' if ok else 'REJECT'}: {dec['note']}")
                    if ok:
                        st.caption("It's now on the Approvals page for your final decision.")
            common.clear_trading_caches()
    if b.button("Done", width="stretch"):
        _reset_idea()
        st.rerun()
