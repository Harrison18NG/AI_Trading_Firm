"""Shared helpers for every page: mode, error handling, caching, navigation, table formats.

Every network call goes through a cached function here, so the header, the Morning Brief and the
pages share one fetch. Each cached function records when it actually fetched (updated(name)).
"""
import functools
import json
import time

import streamlit as st

import company_data as cd
import config
import learn
import market_data
import market_pulse as mp
import research_data as rd
import services as svc
from ui import theme
from ui import theme as T

PAGES = {}   # filled by app.py: name -> st.Page, so pages can link to each other


def is_mock():
    return bool(st.session_state.get("mock", False))


DEMO_BANNER = "Live demo with synthetic data. Run locally with your own keys for live paper trading."


@st.cache_resource(show_spinner="First visit: loading the demo data (a few seconds)...")
def _seed_demo_once():
    """Once per server process, so parallel visitors of the live demo don't seed twice."""
    return svc.demo_seed()


def demo_data_gate(locked):
    """Mock mode with an empty database: seed it automatically on the live demo, or offer a button locally."""
    if not is_mock():
        return
    try:
        empty = svc.demo_is_empty()
    except Exception:
        return
    if not empty:
        return
    if locked:
        _seed_demo_once()
        st.cache_data.clear()
        return
    with st.container(border=True):
        st.markdown("**Mock mode has no data yet.** Load about six months of labelled demo data (synthetic ideas, "
                    "trades, notes, a debate, reports and a model tournament) so every page has something to show. "
                    "Your paper-trading data is not touched.")
        if st.button("Load demo data", type="primary", icon=":material/dataset:", key="load_demo"):
            with st.spinner("Writing demo data..."):
                guard(svc.demo_seed)
            st.cache_data.clear()
            st.rerun()


def guard(fn, *args, **kwargs):
    """Run a call and show a friendly error instead of crashing the page."""
    try:
        return fn(*args, **kwargs)
    except svc.MissingKeys as e:
        st.error(str(e))
    except Exception as e:  # network, API limits, bad ticker...
        st.error(f"Something went wrong: {e}")
    return None


def open_ticker(ticker):
    st.session_state["ws_ticker"] = ticker.upper()
    st.session_state["ws_select"] = ticker.upper()
    st.switch_page(PAGES["Workspace"])


# ---- "last updated" stamps ---------------------------------------------------------
FETCHED = {}   # name -> unix time of the last real fetch (process-wide, like the caches)


def _stamped(name):
    def deco(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            out = fn(*args, **kwargs)
            FETCHED[name] = time.time()
            return out
        return inner
    return deco


def updated(*names):
    """'HH:MM' (Perth) of the oldest of these fetches, or None if never fetched."""
    ts = [FETCHED[n] for n in names if n in FETCHED]
    if not ts:
        return None
    import pandas as pd

    return T.perth_time(pd.Timestamp(min(ts), unit="s", tz="UTC"))


# ---- cached data (ttl in seconds) ------------------------------------------
@st.cache_data(ttl=60, show_spinner=False)
@_stamped("portfolio")
def portfolio(mock):
    return svc.get_portfolio(mock)


@st.cache_data(ttl=600, show_spinner="Loading prices and scoring every idea...")
@_stamped("performance")
def performance(mock):
    return svc.run_performance(mock)


@st.cache_data(ttl=600, show_spinner="Computing calibration and coaching statistics...")
@_stamped("insights")
def insights(mock, demo):
    return svc.insights(mock, demo)


@st.cache_data(ttl=600, show_spinner="Scoring the tournament...")
def tournament_leaderboard(run_id, horizon, agent):
    return svc.tournament_leaderboard(run_id, horizon=horizon, agent=agent)


@st.cache_data(ttl=600, show_spinner="Loading the watchlist...")
@_stamped("overview")
def overview(mock, tickers):
    snap, _, as_of = market_data.get_market_snapshot(list(tickers), mock=mock)
    return snap, as_of


@st.cache_data(ttl=3600, show_spinner=False)
def profile(ticker, mock):
    return cd.get_profile(ticker, mock)


@st.cache_data(ttl=3600, show_spinner=False)
def financials(ticker, mock):
    return cd.get_financials(ticker, mock)


@st.cache_data(ttl=300, show_spinner=False)
def news(ticker, mock):
    return cd.get_news(ticker, mock=mock)


@st.cache_data(ttl=30, show_spinner=False)
@_stamped("chart")
def chart(ticker, rng, mock):
    return cd.get_chart(ticker, rng, mock)


@st.cache_data(ttl=15, show_spinner=False)
def quote(ticker, mock):
    return cd.get_quote(ticker, mock)


@st.cache_data(ttl=60, show_spinner=False)
def market_clock(mock):
    return svc.market_clock(mock)


@st.cache_data(ttl=300, show_spinner="Loading index and sector prices...")
@_stamped("pulse_prices")
def pulse_prices(mock, tickers):
    return mp.get_prices(list(tickers), mock)


@st.cache_data(ttl=900, show_spinner="Loading macro data...")
@_stamped("pulse_macro")
def pulse_macro(mock):
    return mp.get_macro(mock)


@st.cache_data(ttl=600, show_spinner=False)
@_stamped("equity")
def equity_history(mock):
    return svc.equity_history(mock)


@st.cache_data(ttl=3600, show_spinner=False)
@_stamped("earnings_calendar")
def upcoming_earnings(mock, tickers):
    return svc.upcoming_earnings(list(tickers), mock)


def quiet(fn, *args, default=None):
    """For small header/brief tiles: the value, or `default` instead of an error box."""
    try:
        return fn(*args)
    except Exception:
        return default


# ---- shared table formats (one place, used by every page) --------------------------------
class COLS:
    @staticmethod
    def price(label=None, **kw):
        return st.column_config.NumberColumn(label, format="$%.2f", **kw)

    @staticmethod
    def pct(label=None, **kw):       # signed change: +1.23%
        return st.column_config.NumberColumn(label, format="%+.2f%%", **kw)

    @staticmethod
    def pct_plain(label=None, **kw):  # level: 23.4%
        return st.column_config.NumberColumn(label, format="%.1f%%", **kw)

    @staticmethod
    def big(label=None, **kw):       # $1.2B (compact)
        return st.column_config.NumberColumn(label, format="compact", **kw)

    @staticmethod
    def money(label=None, **kw):     # $12,345
        return st.column_config.NumberColumn(label, format="$%,.0f", **kw)

    @staticmethod
    def num(label=None, digits=2, **kw):
        return st.column_config.NumberColumn(label, format=f"%,.{digits}f", **kw)

    @staticmethod
    def int(label=None, **kw):
        return st.column_config.NumberColumn(label, format="%,d", **kw)

    @staticmethod
    def ratio(label=None, **kw):     # 1.23x
        return st.column_config.NumberColumn(label, format="%.2fx", **kw)

    @staticmethod
    def text(label=None, width=None, **kw):
        return st.column_config.TextColumn(label, width=width, **kw)


# ---- Learning space helpers (glossary tooltips, Beginner mode, Explain this) ------------------
@st.cache_data(ttl=60, show_spinner=False)
def lessons():
    return learn.load_lessons()


@st.cache_data(ttl=60, show_spinner=False)
def glossary():
    return learn.load_glossary()


@st.cache_data(ttl=60, show_spinner=False)
def missions():
    return learn.load_missions()


def beginner():
    """Beginner mode: on by default for new users; saved in app_settings."""
    if "beginner" not in st.session_state:
        st.session_state["beginner"] = (learn.get_setting("beginner_mode", "1") or "1") == "1"
    return bool(st.session_state["beginner"])


def term(key):
    return glossary().get(key)


def term_help(key):
    """Tooltip text for a glossary term (definition, why it matters, good or bad?). None if unknown."""
    return learn.term_text(term(key))


def term_label(label, key):
    """In Beginner mode, add the plain-English meaning next to jargon: 'P/E (ttm)' -> 'P/E (ttm) · price vs profit'."""
    g = term(key)
    return f"{label} · {g['plain']}" if beginner() and g and g.get("plain") else label


def help_pairs(pairs):
    """[(label, value, key), ...] -> [(label shown, value, tooltip), ...] for theme.stat_grid."""
    return [(term_label(k, key), v, term_help(key)) for k, v, key in pairs]


def lesson_link(lesson_id, label=None, icon=":material/school:"):
    if lesson_id and "Lesson" in PAGES:
        title = next((x["title"] for x in lessons() if x["id"] == lesson_id), lesson_id)
        st.page_link(PAGES["Lesson"], label=label or f"Lesson: {title}", icon=icon, query_params={"id": lesson_id})


def page_intro(page, text, lesson_id=None):
    """One line 'what am I looking at?' (Beginner mode), with a link to the matching lesson.
    Also remembers the page so the tutor can use it as context."""
    st.session_state["tutor_page"] = page
    st.session_state["tutor_page_text"] = text
    if not beginner():
        return
    with st.container(horizontal=True, vertical_alignment="center", gap="small", key="page_intro"):
        st.markdown(f'<div class="intro"><b>What am I looking at?</b> {theme.esc(text)}</div>', unsafe_allow_html=True)
        lesson_link(lesson_id, label="Learn more")


def show_advanced(key, what):
    """True when advanced detail should show. In Beginner mode it hides behind a toggle."""
    if not beginner():
        return True
    return st.toggle(f"Show advanced: {what}", key=f"adv_{key}", value=False,
                     help="Beginner mode hides advanced detail. Switch Beginner mode off in the ⚙ menu to always show it.")


def disclaimer():
    st.caption(f":material/info: {learn.DISCLAIMER}")


def explain_button(tile, facts, terms=(), key=None):
    """'Explain this simply': sends only these facts + glossary entries to Haiku (cached by tile + data)."""
    key = key or tile
    facts = json.loads(json.dumps(facts, default=str))   # plain, stable data for caching
    digest = svc._explain_key(tile, facts)
    if st.button("Explain this simply", icon=":material/lightbulb:", key=f"explain_{key}", type="tertiary",
                 help="A plain-English explanation of the numbers on this tile (AI, about US$0.0002)."):
        with st.spinner("Explaining..."):
            r = guard(svc.explain, tile, facts, list(terms), is_mock())
        if r:
            st.session_state[f"explained_{key}"] = (digest, r)
    saved = st.session_state.get(f"explained_{key}")
    if saved and saved[0] == digest:
        r = saved[1]
        with st.container(border=True):
            st.markdown(r["text"])
            u = r.get("usage") or {}
            cost = "free (cached)" if r.get("cached") else (f"US${u['cost']:.4f}" if u.get("cost") else "free (mock)")
            st.caption(f"{learn.DISCLAIMER} · cost {cost}")


ROW_HEIGHT = 30   # compact table rows


def table(df, key=None, column_config=None, height=None, **kwargs):
    """st.dataframe with the house defaults (compact rows, no index, full width)."""
    if height is not None:
        kwargs["height"] = height
    kwargs.pop("width", None)   # always full width
    kwargs.setdefault("hide_index", True)
    return st.dataframe(df, key=key, column_config=column_config or {}, width="stretch",
                        row_height=ROW_HEIGHT, **kwargs)


def pulse(mock):
    """Market Pulse with prices cached 5 min and macro 15 min (the regime itself is cheap code)."""
    return svc.combine_pulse(pulse_prices(mock, tuple(config.watchlist())), pulse_macro(mock))


def regime_quiet(mock):
    """The regime for small chips (sidebar, Today): None instead of an error if data is unavailable."""
    try:
        r = pulse(mock)["regime"]
        return r if r["n_scored"] else None
    except Exception:
        return None


# ---- deep research (Workspace tabs) ---------------------------------------------
@st.cache_data(ttl=3600, show_spinner="Loading peers and comparing fundamentals...")
def peer_data(ticker, mock):
    return rd.peer_data(ticker, mock)


@st.cache_data(ttl=3600, show_spinner=False)
def earnings(ticker, mock):
    return rd.get_earnings(ticker, mock)


@st.cache_data(ttl=300, show_spinner="Computing technicals...")
def technicals(ticker, etf, mock):
    return rd.get_technicals(ticker, mock, etf)


@st.cache_data(ttl=3600, show_spinner="Loading ownership...")
def ownership(ticker, mock):
    return rd.get_ownership(ticker, mock)


def clear_trading_caches():
    portfolio.clear()
    performance.clear()


# ---- an Analyst note, shown the same way everywhere ---------------------------
def _proposal_block(n):
    p = n["proposal"]
    if p.get("action") in ("BUY", "SELL"):
        kind = "up" if p["action"] == "BUY" else "down"
        st.markdown(theme.pill(f"Proposal: {p['action']} · conviction {p['conviction']}/5", kind)
                    + f" {theme.esc(p.get('thesis', ''))}", unsafe_allow_html=True)
        st.caption("Evidence: " + "; ".join(p.get("evidence", [])))
        if n.get("sent"):
            st.caption("✔ Sent to the pipeline.")
        elif st.button("Send to pipeline (Risk → your approval)", key=f"send_{n['run_id']}", type="primary"):
            if svc.send_proposal(n["run_id"]):
                st.success("Added. Run Risk on the Today page, then approve it on Approvals.")
            else:
                st.warning("Already sent.")
    else:
        why = p.get("draw_rule") or "the evidence was not clear enough"
        st.caption(f"No trade proposed: {why}.")
    for k in ("earnings_rule", "draw_rule"):
        if p.get(k) and p.get("action") in ("BUY", "SELL"):
            st.caption(f"Rule applied: {p[k]}.")


def _note_learning(n):
    """'Explain this simply' and 'Your take' under an Analyst note or debate."""
    p = n.get("proposal") or {}
    v = n.get("verdict") or {}
    explain_button(f"{n.get('mode', 'quick')} note on {n.get('ticker')}", {
        "mode": n.get("mode"), "view": v.get("view"), "winner": v.get("winner"), "proposal": p.get("action"),
        "conviction": p.get("conviction"), "thesis": p.get("thesis"), "evidence": p.get("evidence"),
        "note_start": (n.get("note") or "")[:700]},
        ["conviction", "fact_check", "valuation", "earnings_season"], key=f"note_{n['run_id']}")
    with st.expander("Your take: do you agree? (practice mission)", icon=":material/edit_note:"):
        for c in learn.note_comments(n["run_id"]):
            st.caption(f"{c['created_at'][:16].replace('T', ' ')} UTC · {c['comment']}")
        with st.form(f"take_{n['run_id']}", clear_on_submit=True, border=False):
            txt = st.text_area("Your take", placeholder="e.g. I agree with the valuation point, but the bear case on "
                               "debt worries me more than the note admits.", height=80, label_visibility="collapsed")
            if st.form_submit_button("Save my take", icon=":material/save:"):
                try:
                    learn.save_note_comment(n["run_id"], txt)
                    st.toast("Saved. Writing your own view is how you learn to judge AI output.")
                    st.rerun()
                except ValueError as e:
                    st.warning(str(e))


def show_note(n):
    """A quick note or a debate, whichever the run is."""
    if n.get("mode") == "debate":
        show_debate(n)
        return
    st.markdown(n["note"])
    st.divider()
    _proposal_block(n)
    _note_learning(n)
    with st.expander("Step 1 · Fact sheet (the data the analyst saw)"):
        st.code(n["fact_sheet"], language=None)
    with st.expander("Step 2 · Interpretation"):
        st.json(n.get("observations") or {})
    u = n.get("usage") or {}
    if u.get("input_tokens"):
        cost = u.get("cost", config.estimate_cost(config.RESEARCH_MODEL, u["input_tokens"], u["output_tokens"]))
        st.caption(f"Tokens: {u['input_tokens']:,} in / {u['output_tokens']:,} out (~US${cost:.3f})")


# ---- a Bull vs Bear debate -----------------------------------------------------
SIDE = {"bull": ("Bull", T.UP, "up"), "bear": ("Bear", T.DOWN, "down")}
CHECK = {"verified": ("✓ verified", "up"), "unverified": ("⚠ unverified", "down"), "no_numbers": ("no number cited", "")}


def _verdict_banner(n):
    v, p, u = n.get("verdict") or {}, n["proposal"], n.get("usage") or {}
    tone = {"Bullish": "up", "Bearish": "down"}.get(v.get("view"), "")
    fc = (n.get("fact_check") or {}).get("counts", {})
    prop = (T.pill(f"Proposal: {p['action']} · {p['conviction']}/5", "up" if p["action"] == "BUY" else "down")
            if p.get("action") in ("BUY", "SELL") else T.pill("Proposal: no trade"))
    winner = v.get("winner") or "n/a"
    wtone = {"Bull": "up", "Bear": "down"}.get(winner, "")
    cost = f"US${u['cost']:.3f}" if u.get("cost") else "free (mock)" if not u.get("input_tokens") else "—"
    conv_pill = T.pill("Conviction %s/5" % (v.get("conviction") or "?"))
    win_pill = T.pill("Winner: " + winner, wtone)
    st.markdown(
        f'<div class="regime {tone}"><div class="card-title">Judge\'s verdict · {T.esc(n.get("ticker", ""))} · '
        f'data as of {T.esc(n.get("as_of", "?"))}</div>'
        f'<div class="regime-label">{T.esc(v.get("view") or "No verdict")}</div>'
        f'<div style="margin-top:8px">{conv_pill}{win_pill}{prop}</div>'
        f'<div class="regime-sub">{n.get("rounds", 1)} rebuttal round(s) · fact check: {fc.get("verified", 0)} verified, '
        f'{fc.get("unverified", 0)} unverified, {fc.get("no_numbers", 0)} without numbers · cost {cost}</div></div>',
        unsafe_allow_html=True)


def _argument_card(a, color):
    chk = a.get("check") or {}
    label, kind = CHECK.get(chk.get("status"), ("", ""))
    missing = (f'<div class="muted" style="margin-top:4px">Not in the fact sheet: '
               f'{T.esc(", ".join(chk["unmatched"]))}</div>') if chk.get("unmatched") else ""
    return (f'<div class="arg" style="border-left-color:{color}">'
            f'<div class="arg-head"><b>{T.esc(a["point"])}</b>'
            f'{T.pill(label, kind, title=term_help("fact_check")) if label else ""}</div>'
            f'<div class="arg-ev">{T.esc(a.get("evidence") or "(no evidence given)")}</div>'
            f'<div class="arg-str"><span>strength {a["strength"]}/5</span>'
            f'{T.meter([(a["strength"] / 5 * 100, color)])}</div>{missing}</div>')


def _rebuttal_card(r, color):
    status = (r.get("check") or {}).get("status")
    badge = T.pill(*CHECK[status]) if status in CHECK and CHECK[status][1] else ""
    return (f'<div class="arg" style="border-left-color:{color}"><div class="muted">against: {T.esc(r["against"])}'
            f'</div><div>{T.esc(r["response"])}</div><div class="arg-ev">{T.esc(r["evidence"])} {badge}</div></div>')


def _case_column(case):
    title, color, kind = SIDE[case["stance"]]
    who = " · your case" if case.get("author") == "you" else ""
    st.markdown(f'<div class="card-title" style="color:{color}">{title} case{who} · confidence '
                f'{case.get("confidence", "?")}/5</div><div style="font-weight:600;margin-bottom:8px">'
                f'{T.esc(case.get("headline", ""))}</div>'
                + "".join(_argument_card(a, color) for a in case.get("arguments", []))
                + (f'<div class="muted">Biggest risk to this case: {T.esc(case["biggest_risk_to_my_case"])}</div>'
                   if case.get("biggest_risk_to_my_case") else ""), unsafe_allow_html=True)
    if case.get("parse_error"):
        st.caption("⚠ This side's reply could not be read, so it has no arguments.")


def show_debate(n, compact=False):
    _verdict_banner(n)
    for e in n.get("errors") or []:
        st.warning(e)
    cases = n.get("cases") or {}
    if compact:   # inside the New trade idea dialog
        with st.container(height=380):
            st.markdown(n["note"])
        unv = (n.get("fact_check") or {}).get("unverified") or []
        if unv:
            st.caption("Unverified claims: " + "; ".join(f"{u['side']}: {', '.join(u['numbers'])}" for u in unv))
        return
    left, right = st.columns(2, gap="large")
    for col, side in ((left, "bull"), (right, "bear")):
        with col:
            if side in cases:
                _case_column(cases[side])
    if n.get("rebuttals") and show_advanced(f"reb_{n.get('run_id')}", "rebuttals and concessions"):
        with st.expander("Rebuttals and concessions"):
            for i, rnd in enumerate(n["rebuttals"], 1):
                st.markdown(f"**Round {i}**")
                a, b = st.columns(2, gap="large")
                for col, side in ((a, "bull"), (b, "bear")):
                    reb = rnd.get(side)
                    if not reb:
                        col.caption(f"{SIDE[side][0]}: no rebuttal (your own case)" if cases.get(side, {}).get(
                            "author") == "you" else f"{SIDE[side][0]}: no rebuttal")
                        continue
                    html = "".join(_rebuttal_card(r, SIDE[side][1]) for r in reb["rebuttals"])
                    conc = "".join(f'<div class="muted">✔ {SIDE[side][0]} concedes: {T.esc(c)}</div>'
                                   for c in reb["concessions"])
                    col.markdown(html + conc or '<div class="muted">nothing</div>', unsafe_allow_html=True)
    st.markdown("#### The judge's note")
    st.markdown(n["note"])
    st.divider()
    _proposal_block(n)
    if n.get("run_id"):
        _note_learning(n)
    with st.expander("Fact sheet (the data both sides saw)"):
        st.code(n.get("fact_sheet", ""), language=None)
    with st.expander("Tokens and cost per step"):
        steps = n.get("steps") or []
        if steps:
            import pandas as pd

            st.dataframe(pd.DataFrame(steps), hide_index=True, width="stretch",
                         column_config={"cost": st.column_config.NumberColumn("Cost (US$)", format="%.4f")})
            u = n.get("usage") or {}
            st.caption(f"Total: {u.get('input_tokens', 0):,} in / {u.get('output_tokens', 0):,} out · "
                       f"~US${u.get('cost', 0):.3f}. Prices from config.MODEL_PRICES.")
        else:
            st.caption("Mock run: no AI was called.")


def evidence_list(raw):
    try:
        return json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
