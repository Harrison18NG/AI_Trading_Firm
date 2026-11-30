"""Global header, shown above every page: brand, status chips, command bar, settings, ticker tape.

app.py reserves the header's slots before the page runs and fills them after it, so a slow first
fetch never holds up the page. Everything here reads the shared caches in ui/common.py (no extra
network calls), and every tile fails quietly.
"""
import logging
import os
import re
import time

import streamlit as st

import config
import services as svc
from ui import common
from ui import theme as T

CMD_KEY = "cmd_bar"
GO = "Go to · "
log = logging.getLogger("aitf.header")


# ---- command bar ----------------------------------------------------------------------------
def _on_command():
    st.session_state["_cmd_target"] = st.session_state.get(CMD_KEY)
    st.session_state[CMD_KEY] = None   # clear the box so it is ready for the next search


def handle_command():
    """Call before the page runs: act on a pick from the command bar (switch_page can't run in a callback)."""
    target = st.session_state.pop("_cmd_target", None)
    if not target:
        return
    target = str(target).strip()
    if target.startswith(GO):
        page = common.PAGES.get(target[len(GO):])
        if page:
            st.switch_page(page)
        return
    t = target.upper().split(" ")[0]
    if re.fullmatch(r"[A-Z][A-Z0-9.]{0,5}", t):
        common.open_ticker(t)
    else:
        st.session_state["_cmd_error"] = f"'{target}' isn't a page or a US ticker."


def _command_options(mock):
    port = common.quiet(common.portfolio, mock)
    held = list(port.positions) if port else []
    return [GO + name for name in common.PAGES] + list(dict.fromkeys(held + config.watchlist()))


# ---- status + tape data (from caches only) ----------------------------------------------------
def _chips(mock):
    out = []
    clock = common.quiet(common.market_clock, mock)
    if clock:
        out.append(T.chip("● Market open", "up") if clock[0] else T.chip("○ Market closed"))
    else:
        out.append(T.chip("Market clock unavailable"))
    regime = common.regime_quiet(mock)
    if regime:
        out.append(T.chip(f"{regime['label']} · {regime['score']:+d}", T.REGIME_TONE.get(regime["label"], "")))
    if mock:
        out.append(T.chip("MOCK DATA", "warn"))
    return "".join(out)


def tape_items(mock):
    """[(symbol, last, change %)] for indices, VIX, 10Y and open positions. Empty if nothing loaded."""
    items = []
    prices = common.quiet(common.pulse_prices, mock, tuple(config.watchlist())) or {}
    for t in ("SPY", "QQQ", "IWM", "DIA"):
        m = (prices.get("indices") or {}).get(t) or {}
        if m.get("ok"):
            items.append((t, T.fmt_price(m["last"], prefix=""), m.get("chg_1d")))
    macro = common.quiet(common.pulse_macro, mock) or {}
    for sym, label, fmt in (("^VIX", "VIX", lambda v: f"{v:.2f}"), ("^TNX", "10Y", lambda v: f"{v:.2f}%")):
        m = macro.get(sym) or {}
        if m.get("ok"):
            items.append((label, fmt(m["last"]), m.get("chg_1d")))
    port = common.quiet(common.portfolio, mock)
    for p in (port.positions.values() if port else []):
        items.append((p.ticker, T.fmt_price(p.current_price, prefix=""), p.change_today_pct))
    return items


def tape_html(items):
    if not items:
        return '<div class="tape"><span class="tape-empty">Market data unavailable</span></div>'
    cells = "".join(
        f'<span class="tape-item"><b>{T.esc(sym)}</b><span class="px">{T.esc(px)}</span>'
        f'<span class="{T.tone(chg)}">{T.esc(T.fmt_delta(chg))}</span></span>' for sym, px, chg in items)
    # the strip is duplicated so the scroll loops seamlessly; the copy is hidden when motion is reduced
    return (f'<div class="tape" role="marquee" aria-label="Market ticker"><div class="tape-track">'
            f'<span>{cells}</span><span class="tape-dup" aria-hidden="true">{cells}</span></div></div>')


@st.fragment(run_every="30s")
def _tape(mock):
    st.html(tape_html(tape_items(mock)))


# ---- layout -------------------------------------------------------------------------------------
def reserve():
    """Empty slots at the top of the page; filled by fill() after the page has run."""
    return {"bar": st.container(key="hdr_bar"), "tape": st.container(key="hdr_tape")}


def fill(slots, mock):
    t0 = time.perf_counter()
    with slots["bar"]:
        brand, chips, cmd, gear = st.columns([1.15, 3.1, 2.3, 0.32], vertical_alignment="center")
        brand.markdown('<div class="brand">AI TRADING FIRM<span>paper</span></div>', unsafe_allow_html=True)
        with chips.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.markdown(_chips(mock), unsafe_allow_html=True)
            waiting = len(svc.ideas_with_status("pending_approval", mock))
            if waiting and "Approvals" in common.PAGES:
                st.page_link(common.PAGES["Approvals"], label=f"{waiting} trade{'s' if waiting != 1 else ''} waiting",
                             icon=":material/notifications_active:")
        cmd.selectbox("Search", _command_options(mock), index=None, key=CMD_KEY, on_change=_on_command,
                      accept_new_options=True, placeholder="Search ticker or page…", label_visibility="collapsed",
                      help="Pick a page, a watchlist or held ticker, or type any US ticker and press Enter.")
        with gear.popover("", icon=":material/settings:", help="Settings: data mode, keys, header timing"):
            _settings_panel()
        err = st.session_state.pop("_cmd_error", None)
        if err:
            st.toast(err, icon=":material/search_off:")
    with slots["tape"]:
        _tape(mock)
    ms = (time.perf_counter() - t0) * 1000
    st.session_state["_hdr_ms"] = round(ms, 1)
    if os.getenv("AITF_PROFILE"):
        log.warning("header %.1f ms", ms)
    return ms


def _set_mock():
    st.session_state["mock"] = bool(st.session_state.get("_mock_toggle"))


def _set_beginner():
    import learn

    on = bool(st.session_state.get("_beginner_toggle"))
    st.session_state["beginner"] = on
    learn.set_setting("beginner_mode", "1" if on else "0")


def _settings_panel():
    keys_ok = not config.missing_keys()
    # "mock" is a plain session key (not the widget's key), so it survives page switches even on runs
    # where this popover isn't drawn; the toggle only mirrors and edits it.
    st.session_state["_mock_toggle"] = bool(st.session_state.get("mock"))
    locked = config.demo_locked()
    st.toggle("Mock mode (fake data, free)", key="_mock_toggle", on_change=_set_mock, disabled=locked,
              help="Live demo: no API keys are set, so the app stays in mock mode with synthetic demo data."
              if locked else "Fake prices and no AI calls, so nothing costs money or touches your paper account.")
    st.session_state["_beginner_toggle"] = common.beginner()
    st.toggle("Beginner mode", key="_beginner_toggle", on_change=_set_beginner,
              help="Plain-English labels next to jargon, a 'what am I looking at?' line on each page, and advanced "
                   "detail tucked away until you ask for it.")
    if st.button("Replay the welcome tour", icon=":material/tour:", type="tertiary", key="replay_tour"):
        import learn
        from ui import learn as learn_ui

        learn.set_setting("tour_done", None)
        st.session_state["tour_step"] = 0
        learn_ui.welcome_tour()
    if not st.session_state.get("mock") and not keys_ok:
        st.error(f"Missing in .env: {', '.join(config.missing_keys())}")
    st.caption("Light or dark: app menu ⋮ › Settings › Theme. Paper trading only; you approve every trade.")
    if st.session_state.get("_hdr_ms") is not None:
        st.caption(f"Header render: {st.session_state['_hdr_ms']:.0f} ms (last run)")
