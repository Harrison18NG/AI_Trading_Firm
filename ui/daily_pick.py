"""Daily pick page: today's one stock, why it fits YOUR research, the message as it lands on your phone, the email,
the playbook learned from your documents, and the history. Display only: the logic is agents/playbook.py,
agents/daily_pick.py, delivery.py, via services."""
import json
import re

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import services as svc
from agents import daily_pick as dp
from ui import charts, common
from ui import theme as T

CSS = """
<style>
.dp-hero { margin-top: 14px; background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 18px 20px;
           position: relative; overflow: hidden; }
.dp-hero:before { content: ""; position: absolute; inset: 0 0 auto 0; height: 4px;
                  background: linear-gradient(90deg, var(--up), var(--accent)); }
.dp-eyebrow { color: var(--muted); font-size: 0.86rem; letter-spacing: .08em; text-transform: uppercase; font-weight: 600; }
.dp-row { display: flex; gap: 18px; align-items: center; margin-top: 8px; flex-wrap: wrap; }
.dp-ticker { font-size: 2.6rem; font-weight: 800; letter-spacing: -.02em; line-height: 1; font-family: var(--mono); }
.dp-name { color: var(--muted); font-size: .9rem; margin-top: 4px; }
.dp-ring { flex: none; }
.dp-h { font-size: .95rem; font-weight: 700; margin: 16px 0 2px; }
.dp-miss { margin-top: 10px; padding: 10px 12px; border-radius: 10px; background: var(--panel2); font-size: .86rem; }
.dp-miss b { font-weight: 650; }
.dp-miss .dp-chip { display: inline-block; margin: 4px 6px 0 0; padding: 1px 9px; border-radius: 99px; border: 1px solid var(--border); background: var(--panel); font-size: 0.86rem; white-space: normal; max-width: 100%; }
/* one stock is the point of this page: the scrolling market tape (every other page keeps it) steps aside here */
.st-key-hdr_tape { display: none !important; }
[data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:has(> .st-key-hdr_tape) { display: none !important; }
@media (max-width: 640px) {
  .dp-row { flex-wrap: nowrap; gap: 12px; } .dp-ring { width: 76px; height: 76px; } .dp-ticker { font-size: 2rem; }
  .dp-hero { padding: 14px; } .dp-item { grid-template-columns: 24px 1fr; gap: 4px 10px; }
  .dp-pills .pill { font-size: .78rem; }
  /* the pick is the first screen: the global header becomes one slim row (brand + settings, then the chips),
     the page intro and the ticker tape step aside, search stays on every other page */
  .st-key-page_intro, .st-key-hdr_tape { display: none !important; }
  .st-key-hdr_bar [data-testid="stHorizontalBlock"] { flex-direction: row !important; flex-wrap: wrap !important;
                                                     gap: 4px 8px !important; align-items: center !important; }
  .st-key-hdr_bar [data-testid="stColumn"] { width: auto !important; min-width: 0 !important; flex: 0 1 auto !important;
                                             order: 3; }
  .st-key-hdr_bar [data-testid="stColumn"]:has(.brand) { order: 1; }
  .st-key-hdr_bar [data-testid="stColumn"]:has([data-testid="stPopover"]) { order: 2; margin-left: auto; }
  .st-key-hdr_bar [data-testid="stColumn"]:has([data-testid="stSelectbox"]) { display: none !important; }
  .st-key-hdr_bar [data-testid="stColumn"]:has(.chip) { order: 3; flex: 1 1 100% !important; }
  /* the two actions: equal width, a 48 px target, space under the subtitle */
  div:has(> .st-key-dp_run) { display: grid !important; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 12px;
                              width: 100%; margin-top: 10px; }
  div:has(> .st-key-dp_run) > div { width: 100% !important; }
  div:has(> .st-key-dp_run) button { width: 100% !important; min-height: 48px; justify-content: center; }
  /* zero-height blocks (the hidden tape and intro, style tags) still take a 14 px gap each: drop them */
  [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:has(> .st-key-hdr_tape),
  [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:has(> .st-key-page_intro),
  [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:has(style) { display: none !important; }
  .st-key-hdr_bar [data-testid="stPageLink"] a { padding-left: 0 !important; margin-left: 0 !important; }
  /* tap targets of at least 44 px */
  .st-key-hdr_bar [data-testid="stPopoverButton"] { min-height: 44px; min-width: 44px; }
  [data-baseweb="tab"] { min-height: 44px; }
}
.st-key-dp_hist_box [data-testid="stElementToolbar"] { display: none !important; }
@media (max-width: 380px) { div:has(> .st-key-dp_run) { grid-auto-flow: row; } }
@media (max-height: 500px) and (orientation: landscape) { .st-key-page_intro, .st-key-hdr_tape { display: none !important; } }
.dp-ring text { font-family: var(--mono); }
.dp-fit { font-size: 1.02rem; line-height: 1.45; }
.dp-fit b { color: var(--text); }
.dp-why { border-top: 1px solid var(--border); margin-top: 14px; }
.dp-item { display: grid; grid-template-columns: 26px 1fr; gap: 4px 12px; padding: 12px 2px; border-bottom: 1px solid var(--border); }
.dp-top { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
.dp-from { margin-top: 4px; font-size: 0.86rem; color: var(--muted); font-style: normal; }
.dp-from b { font-weight: 600; color: var(--text); opacity: .85; }
.dp-mark { width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center; font-size: 0.86rem; font-weight: 800; }
.dp-mark.ok { background: color-mix(in srgb, var(--up) 18%, transparent); color: var(--up); }
.dp-mark.no { background: color-mix(in srgb, var(--down) 15%, transparent); color: var(--down); }
.dp-mark.na { background: var(--panel2); color: var(--muted); }
.dp-label { font-weight: 650; }
.dp-rule { color: var(--muted); font-size: 0.86rem; margin: 1px 0 6px; }
.dp-val { font-family: var(--mono); font-size: .88rem; text-align: right; white-space: nowrap; }
.dp-quote { color: var(--muted); font-size: 0.86rem; border-left: 2px solid var(--border); padding-left: 10px; }
.dp-quote i { color: var(--text); opacity: .9; }
.dp-src { display: inline-block; font-size: 0.86rem; border: 1px solid var(--border); border-radius: 99px; padding: 0 7px;
          margin-left: 4px; color: var(--muted); white-space: nowrap; }
/* the phone: what lands on Telegram */
.dp-phone { width: 100%; max-width: 340px; margin: 0 auto; border-radius: 34px; padding: 10px; background: #0b0d10;
            box-shadow: 0 18px 40px rgba(0,0,0,.28), inset 0 0 0 2px #2a2f37; }
.dp-screen { border-radius: 26px; overflow: hidden; background: #0e1621; }
.dp-tg-top { display: flex; align-items: center; gap: 10px; padding: 12px 14px 10px; background: #17212b; color: #f5f5f5; }
.dp-avatar { width: 34px; height: 34px; border-radius: 50%; display: grid; place-items: center; font-weight: 800; color: #fff;
             background: linear-gradient(135deg, #2f74d0, #0aac23); font-size: 0.86rem; }
.dp-tg-name { font-weight: 650; font-size: .9rem; line-height: 1.1; }
.dp-tg-sub { color: #7f91a4; font-size: 0.86rem; }
.dp-chat { padding: 12px 10px 14px;
           background: radial-gradient(circle at 20% 10%, #1b2a3a 0, transparent 40%), radial-gradient(circle at 80% 70%, #182635 0, transparent 45%), #0e1621; }
.dp-bubble { background: #182533; color: #e9eef3; border-radius: 14px 14px 14px 4px; padding: 9px 11px 6px;
             font-size: 0.86rem; line-height: 1.42; white-space: normal; word-wrap: break-word; }
.dp-bubble i { color: #a8b8c8; }
.dp-time { color: #6d8296; font-size: 0.86rem; text-align: right; margin-top: 4px; }
.dp-doc { display: flex; gap: 8px; align-items: center; background: #182533; border-radius: 14px; padding: 8px 10px; margin-top: 6px; color: #e9eef3; font-size: 0.86rem; }
.dp-doc-ico { width: 34px; height: 34px; border-radius: 50%; background: #2f74d0; display: grid; place-items: center; font-weight: 800; font-size: 0.86rem; }
.dp-note { color: var(--muted); font-size: 0.86rem; text-align: center; margin-top: 8px; }
.dp-empty { text-align: center; padding: 26px 10px; }
.dp-empty .big { font-size: 1.3rem; font-weight: 750; margin-bottom: 6px; }
.dp-pull { margin: 14px 0 2px; padding: 12px 16px; border-radius: 12px; font-size: 1.02rem; line-height: 1.5; font-style: italic;
           background: color-mix(in srgb, var(--up) 7%, var(--panel)); border: 1px solid color-mix(in srgb, var(--up) 22%, transparent);
           animation: dp-rise 260ms 120ms cubic-bezier(.2,.7,.2,1) both; }
.dp-pull span { display: block; margin-top: 6px; font-style: normal; font-size: .86rem; color: var(--muted); }
.dp-steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-top: 16px; }
.dp-step { display: flex; gap: 10px; align-items: flex-start; background: var(--panel2); border-radius: 12px; padding: 12px; }
.dp-step-n { flex: none; width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center; font-weight: 800;
             background: var(--accent); color: var(--bg); }
@media (max-width: 640px) { .dp-steps { grid-template-columns: 1fr; } }
.dp-bubble { animation: dp-arrive 300ms 350ms cubic-bezier(.2,.7,.2,1) both; transform-origin: left bottom; }
.dp-doc { animation: dp-arrive 300ms 650ms cubic-bezier(.2,.7,.2,1) both; transform-origin: left bottom; }
@keyframes dp-arrive { from { opacity: 0; transform: translateY(10px) scale(.97); } to { opacity: 1; transform: none; } }
.dp-arc { animation: dp-draw 300ms cubic-bezier(.2,.7,.2,1) both; }
@keyframes dp-draw { from { stroke-dasharray: 0 var(--circ); } to { stroke-dasharray: var(--dash) var(--circ); } }
.dp-item { animation: dp-rise 220ms cubic-bezier(.2,.7,.2,1) both; transition: background 150ms cubic-bezier(.2,.7,.2,1); }
.dp-item:nth-child(2) { animation-delay: 40ms; } .dp-item:nth-child(3) { animation-delay: 80ms; }
.dp-item:nth-child(4) { animation-delay: 120ms; } .dp-item:nth-child(n+5) { animation-delay: 160ms; }
.dp-item:hover { background: color-mix(in srgb, var(--accent) 5%, transparent); }
@keyframes dp-rise { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }
@media (prefers-reduced-motion: reduce) { .dp-arc, .dp-item, .dp-pull, .dp-bubble, .dp-doc { animation: none; } }
</style>
"""


def _result_text(r, lead):
    """The toast after a run, in the words of what actually happened."""
    pay = r.get("payload") or {}
    if r["status"] == "picked":
        return f"{lead}: {r['ticker']}, {r['score']:.0%} fit to your research."
    if r["status"] == "skipped":
        return pay.get("skip_reason") or "No new trading day since the last pick."
    if r["status"] == "failed":
        return pay.get("error") or "Market data unavailable. Nothing was saved; try again later."
    return "No stock fits your research well enough today."

def _bar_tick(bar, r):
    """A short tick across the ring at the pick bar (e.g. 60%), so a muted ring can't read as a pass."""
    import math

    a = math.radians(bar * 360 - 90)
    x1, y1 = 50 + (r - 8) * math.cos(a), 50 + (r - 8) * math.sin(a)
    x2, y2 = 50 + (r + 8) * math.cos(a), 50 + (r + 8) * math.sin(a)
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="var(--text)" '
            f'stroke-width="2.5" stroke-linecap="round"><title>pick bar {bar:.0%}</title></line>')


DOC_ICON = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 '
            '2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/></svg>')


SAMPLE_MESSAGE = ("📈 <b>Daily pick · one stock</b>\nFits <b>7 of 11</b> patterns from your research\n\n"
                  "✅ <b>Revenue growing fast</b>: 13.5%\n    <i>“Revenue growth of at least 12% a year shows demand is "
                  "real.”</i> (your research)\n✅ <b>Analysts raising estimates</b>: yes\n\n🧠 <b>Analyst proposes BUY</b> · "
                  "conviction 3/5\n📄 Full analysis attached.\n<i>Example. Your first pick arrives after you click Find "
                  "today's pick.</i>")


def _empty_html():
    """First run: what the agent does, in three steps, before there is any pick."""
    steps = [("Learns your research", "Finds the patterns that at least two of your documents share."),
             ("Screens about 40 stocks", "Scores each one against those patterns, every morning."),
             ("Sends you one pick", "With the reasons quoted from your documents and a full analysis.")]
    cells = "".join(f'<div class="dp-step"><div class="dp-step-n">{i}</div><div><b>{T.esc(a)}</b>'
                    f'<div class="dp-rule" style="margin:2px 0 0">{T.esc(b)}</div></div></div>'
                    for i, (a, b) in enumerate(steps, 1))
    return (f'<div class="dp-hero dp-empty-card"><div class="dp-eyebrow">Daily pick</div>'
            f'<div style="font-size:1.5rem;font-weight:800;margin:6px 0 4px">No pick yet</div>'
            f'<div class="dp-fit">Click <b>Find today\'s pick</b> to run it now. After that it runs every morning.</div>'
            f'<div class="dp-steps">{cells}</div></div>')


def _ring(score, matched, checked, size=104, muted=False, bar=None):
    """An SVG fit ring: share of the playbook's weight this stock meets."""
    r, c = 42, 2 * 3.14159 * 42
    dash = max(0.0, min(1.0, score)) * c
    return (f'<svg class="dp-ring" width="{size}" height="{size}" viewBox="0 0 100 100" role="img" '
            f'aria-label="fits {matched} of {checked} patterns">'
            f'<circle cx="50" cy="50" r="{r}" fill="none" stroke="var(--panel2)" stroke-width="9"/>'
            f'<circle class="dp-arc" cx="50" cy="50" r="{r}" fill="none" stroke="{"var(--muted)" if muted else "var(--up)"}" '
            f'stroke-width="9" stroke-linecap="round" style="--dash:{dash:.1f};--circ:{c:.1f}" '
            f'stroke-dasharray="{dash:.1f} {c:.1f}" transform="rotate(-90 50 50)"/>'
            + (_bar_tick(bar, r) if bar else '')
            + f'<text x="50" y="55" text-anchor="middle" font-size="25" font-weight="800" fill="var(--text)">{matched}/{checked}</text>'
            f'<text x="50" y="71" text-anchor="middle" font-size="12" fill="var(--muted)">patterns</text></svg>')


def _tg_html(text):
    """Telegram's HTML subset (already escaped by the composer) as it renders in the app."""
    return text.replace("\n", "<br>")


def _phone(msg, ticker, date):
    doc = (f'<div class="dp-doc"><div class="dp-doc-ico">{DOC_ICON}</div><div><b>{date}_{T.esc(ticker or "nopick")}.md</b><br>'
           f'<span style="color:#7f91a4">full analysis</span></div></div>') if ticker else ""
    return (f'<div class="dp-phone"><div class="dp-screen"><div class="dp-tg-top"><div class="dp-avatar">AI</div>'
            f'<div><div class="dp-tg-name">AI Trading Firm</div><div class="dp-tg-sub">bot</div></div></div>'
            f'<div class="dp-chat"><div class="dp-bubble">{_tg_html(msg)}<div class="dp-time">07:00 ✓✓</div></div>'
            f'{doc}</div></div></div>')


def _pull_quote(rows):
    """The strongest matched reason, in the owner's own words: the first thing that says 'this fits YOUR research'."""
    best = sorted((r for r in rows if r["matched"]), key=lambda r: (-r["weight"], r["label"]))
    if not best:
        return ""
    r, src = best[0], best[0]["sources"][0]
    return (f'<blockquote class="dp-pull">“{T.esc(dp.excerpt(r["id"], src["quote"], 150))}”'
            f'<span>{T.esc(src["title"].split(":")[0])} · your research</span></blockquote>')


def _why_html(rows):
    """Matched reasons first (strongest first), each with the quote from your research; the misses in one block."""
    matched = sorted((r for r in rows if r["matched"]), key=lambda r: (-r["weight"], r["label"]))
    missed = [r for r in rows if r["matched"] is False]
    nodata = [r for r in rows if r["matched"] is None]
    items = []
    for r in matched:
        cls, mark = ("ok", "✓") if r["matched"] else (("no", "✕") if r["matched"] is False else ("na", "?"))
        src = r["sources"][0]
        pulled = r is matched[0]          # its sentence is the pull-quote right above: don't print it twice
        titles = [x["title"] for x in r["sources"]]
        src_line = "From " + " · ".join(f"<b>{T.esc(t)}</b>" for t in titles[:2]) + (
            f" +{len(titles) - 2} more" if len(titles) > 2 else "")
        items.append(
            f'<div class="dp-item"><div class="dp-mark {cls}">{mark}</div><div class="dp-body">'
            f'<div class="dp-top"><span class="dp-label">{T.esc(r["label"])}</span>'
            f'<span class="dp-val">{T.esc(r["shown"])}</span></div>'
            f'<div class="dp-rule">{T.esc(r["rule"][:1].upper() + r["rule"][1:])}</div>'
            + (f'<div class="dp-quote"><span class="dp-rule">Same quote as above.</span><div class="dp-from">{src_line}</div></div>'
               if pulled else
               f'<div class="dp-quote"><i>“{T.esc(src["quote"])}”</i><div class="dp-from">{src_line}</div></div>')
            + "</div></div>")
    miss = ""
    if missed or nodata:
        chips = "".join(f'<span class="dp-chip" title="{T.esc(r["rule"])}">✕ {T.esc(r["label"])} · {T.esc(r["shown"])}</span>'
                        for r in missed)
        chips += "".join(f'<span class="dp-chip" title="{T.esc(r["rule"])}">? {T.esc(r["label"])} · no data</span>'
                         for r in nodata)
        miss = f'<div class="dp-miss"><b>Not matched ({len(missed) + len(nodata)})</b><br>{chips}</div>'
    return (f'<div class="dp-h">Why it fits your research</div>'
            f'<div class="dp-why">{"".join(items)}</div>{miss}')


def _short(s, n):
    s = str(s)
    return s if len(s) <= n else s[:n - 1] + "…"


def page():
    T.apply()
    st.markdown(CSS, unsafe_allow_html=True)
    mock = common.is_mock()
    common.page_intro("Daily pick", "One stock a day that fits the patterns in YOUR research, with the full analysis, "
                                    "sent to Telegram or email. It never trades. You approve every idea.",
                      "m7-04-why-you-approve")
    actions = T.page_header("Daily pick", "One stock a day that fits your research, sent to your phone.")
    status = svc.delivery_status()
    if actions.button("Find today's pick", type="primary", icon=":material/target:", key="dp_run",
                      help="Screens the stock list against your playbook and writes the analysis "
                           + ("(mock: free)." if mock else "(about US$0.04 for the analysis).")):
        with st.status("Finding today's pick...", expanded=False) as box:
            r = common.guard(svc.run_daily_pick, mock, False, False, box.write)   # today's pick if it exists
            box.update(label="Done" if r else "Failed", state="complete" if r else "error")
        if r:
            st.session_state["dp_toast"] = _result_text(r, "Today's pick")
        st.rerun()
    if t := st.session_state.pop("dp_toast", None):
        st.toast(t, icon=":material/target:")

    today = common.quiet(svc.todays_pick, mock)
    if today:   # picking again is a separate, confirmed action (one pick per day is the rule)
        with actions.popover("Pick again", icon=":material/refresh:"):
            st.markdown("Run today's screen again, e.g. after you changed the playbook. If it lands on the same "
                        "stock, its analysis and idea are reused." + ("" if mock else " A new stock costs about US$0.04."))
            if st.button("Yes, pick again", key="dp_force"):
                with st.spinner("Finding today's pick again..."):
                    r = common.guard(svc.run_daily_pick, mock, False, True)
                if r:
                    st.session_state["dp_toast"] = _result_text(r, "Picked again")
                st.rerun()
    history = common.quiet(svc.pick_history, mock, 30) or []
    p = today or (history[0] if history else None)
    if not p:
        a, b = st.columns([1.55, 1], gap="large")
        a.markdown(_empty_html(), unsafe_allow_html=True)
        with b:
            st.markdown('<div class="dp-h" style="margin-top:0">What lands on your phone</div>', unsafe_allow_html=True)
            st.markdown(_phone(SAMPLE_MESSAGE, None, "every morning"), unsafe_allow_html=True)
        _tabs(None, mock, status)
        return
    if not today:
        st.info(f"Showing the last pick ({p['pick_date']}). Today's hasn't run yet.", icon=":material/history:")
    _hero(p, mock, status)
    _tabs(p, mock, status)


def _hero(p, mock, status):
    pay = p["payload"]
    pick, msg = pay.get("pick"), pay.get("message") or {}
    left, right = st.columns([1.55, 1], gap="large")
    with left:
        if pay.get("skip_reason"):   # weekend / holiday: no new closes since the last pick
            st.markdown(f'<div class="dp-hero"><div class="dp-eyebrow">Daily pick · {T.esc(p["pick_date"])}</div>'
                        f'<div style="font-size:1.8rem;font-weight:800;letter-spacing:-.01em;margin-top:6px">'
                        f'No new trading day</div><div class="dp-fit" style="margin-top:8px">'
                        f'{T.esc(pay["skip_reason"])} The last pick stands; nothing was sent.</div></div>',
                        unsafe_allow_html=True)
        elif not pick:
            best = next((r for r in pay.get("ranked", []) if not r.get("error")), None)
            closest = (f"<b>{T.esc(best['ticker'])}</b> at {best['score']:.0%} vs the {dp.MIN_SCORE:.0%} bar"
                       if best else "—")
            ring = _ring(best["score"], best["n_matched"], best["n_checked"], muted=True, bar=dp.MIN_SCORE) if best else ""
            why = f" ({T.esc(best['why_not'])})" if best and best.get("why_not") else ""
            st.markdown(f'<div class="dp-hero"><div class="dp-eyebrow">Daily pick · {T.esc(p["pick_date"])}</div>'
                        f'<div class="dp-row">{ring}<div><div style="font-size:1.8rem;font-weight:800;letter-spacing:-.01em">No pick today</div>'
                        f'<div class="dp-fit" style="margin-top:8px">No stock fits your research well enough. The bar '
                        f'is {dp.MIN_SCORE:.0%}. Closest: {closest}{why}.</div><div class="dp-rule" style="margin-top:6px">'
                        f'A forced pick would break your own rules, so the agent sends this note instead.</div>'
                        f'</div></div></div>', unsafe_allow_html=True)
        else:
            prop = pay.get("proposal") or {}
            act = prop.get("action")
            pills = (T.pill(f"Conviction {prop.get('conviction', '?')}/5", "info") +
                     T.pill(f"Analyst proposes {act}" if act in ("BUY", "SELL") else "Analyst: no trade",
                            "up" if act == "BUY" else ""))
            sector = pick.get("sector")
            st.markdown(
                f'<div class="dp-hero"><div class="dp-eyebrow">Daily pick · {T.esc(p["pick_date"])}'
                f'{" · MOCK" if mock else ""}</div><div class="dp-ticker" style="margin-top:8px">{T.esc(pick["ticker"])}</div>'
                f'<div class="dp-name">{T.esc(pick.get("name") or "")}{" · " + T.esc(sector) if sector else ""}</div>'
                f'<div class="dp-row">{_ring(pick["score"], pick["n_matched"], pick["n_checked"])}'
                f'<div><div class="dp-fit"><b>Your research backs this pick</b></div>'
                f'<div class="dp-name" title="Patterns that more of your documents share count more.">'
                f'Fit score {pick["score"]:.0%} (a pick needs {dp.MIN_SCORE:.0%})</div>'
                f'<div class="dp-pills" style="margin-top:8px">{pills}</div></div></div>'
                f'{_pull_quote(pick["rows"])}{_why_html(pick["rows"])}</div>', unsafe_allow_html=True)
            with st.container(border=True):
                head = (f"**Analyst proposes {act}** · conviction {prop.get('conviction', '?')}/5" if act in ("BUY", "SELL")
                        else "**The analyst would not trade it** (no proposal)")
                st.markdown(head)
                if prop.get("thesis"):
                    st.markdown(prop["thesis"])
                if prop.get("risks"):
                    st.caption(f"Risks: {prop['risks']}")
                if p.get("idea_id"):
                    c1, c2 = st.columns([3, 2], vertical_alignment="center")
                    c1.caption(f"Idea #{p['idea_id']} is waiting for Risk and your approval. Nothing trades until you approve it.")
                    if "Approvals" in common.PAGES:
                        c2.page_link(common.PAGES["Approvals"], label="Review in Approvals", icon=":material/task_alt:",
                                     width="stretch")
    with right:
        st.markdown('<div class="dp-h" style="margin-top:14px">What lands on your phone</div>', unsafe_allow_html=True)
        style = st.segmented_control(
            "Message", ["full", "short"], default=status.get("style", "full"), key="dp_style",
            format_func={"full": "Full message", "short": "Short message"}.get, label_visibility="collapsed",
            help="Preview both. The one that is sent is set by DAILY_PICK_STYLE in .env (default: full).") or "full"
        text = dp.compose(pay, style)["telegram"] if pay.get("date") else (msg.get("telegram") or "")
        st.markdown(_phone(text, pick and pick["ticker"], p["pick_date"]), unsafe_allow_html=True)
        d = p.get("delivered") or {}
        sent = ", ".join(d.get("sent") or [])
        note = (f"Sent to {sent}" if sent else (d.get("skipped") or "Saved to the outbox")).rstrip(".")
        st.markdown(f'<div class="dp-note">{T.esc(note)}. A copy is saved in the outbox.</div>', unsafe_allow_html=True)
        for e in d.get("errors") or []:
            st.warning(e)
        if not mock and status["channels"]:
            if st.button(f"Send now to {', '.join(status['channels'])}", icon=":material/send:", key="dp_send",
                         width="stretch"):
                out = common.guard(svc.send_pick, p["id"])
                if out:
                    st.toast(f"Sent to {', '.join(out['sent']) or 'nothing'}" + (f" · errors: {out['errors']}" if out["errors"] else ""))
                st.rerun()


def _tabs(p, mock, status):
    pay = (p or {}).get("payload") or {}
    t1, t2, t3, t4, t5 = st.tabs(["Runners-up", "Analysis", "Email", "Playbook", "Setup"])
    with t1:
        ranked = pay.get("ranked") or []
        if not ranked:
            T.empty_state("Run a pick to see how every stock on the list fits your research.")
        else:
            fig = charts.pick_fit_chart(ranked, (pay.get("pick") or {}).get("ticker"), dp.MIN_SCORE)
            if fig:
                st.plotly_chart(fig, width="stretch", config={**charts.PLOT_CONFIG, "displayModeBar": False}, key="dp_fit")
            st.caption(f"{len(ranked)} stocks checked against {pay.get('playbook', {}).get('n', '?')} patterns. "
                       f"A pick needs a fit score of {dp.MIN_SCORE:.0%} and data for half the patterns. "
                       f"It skips stocks with earnings in {dp.EARNINGS_GUARD} trading days, "
                       f"and repeats within {dp.COOLDOWN_DAYS} days.")
    with t2:
        if pay.get("note"):
            st.markdown(pay["note"])
        else:
            T.empty_state("The full analysis appears here once a stock is picked.")
    with t3:
        html = (pay.get("message") or {}).get("html")
        if html:
            st.caption(f"Subject: {(pay.get('message') or {}).get('subject', '')}")
            components.html(html, height=820, scrolling=True)
        else:
            T.empty_state("The email appears here once a pick has run.")
    with t4:
        _playbook()
    with t5:
        _history_and_setup(mock, status)


def _playbook():
    pb = common.quiet(svc.get_playbook)
    if not pb:
        T.data_unavailable("Playbook")
        return
    docs = pb.get("docs", [])
    sample = any(d.get("sample") for d in docs)
    head = st.container(horizontal=True, vertical_alignment="center")
    head.markdown(f"**Learned from {len(docs)} document{'s' if len(docs) != 1 else ''}**"
                  + (" · SAMPLE notes (add your own to research_docs/)" if sample else ""))
    if head.button("Re-learn from research_docs/", icon=":material/refresh:", key="dp_relearn",
                   help="Free: code finds the patterns your documents share."):
        out = common.guard(svc.learn_playbook)
        if out:
            st.toast(f"Learned {len(out['patterns'])} patterns from {len(out['docs'])} documents.")
            st.rerun()
    est = common.quiet(svc.playbook_ai_estimate)
    with head.popover("Refine with AI", icon=":material/auto_awesome:"):
        mock = common.is_mock()
        st.markdown("Claude reads your documents and finds the shared patterns in prose too. Code still checks every "
                    "quote word for word and keeps only signals it can test.")
        if est:
            st.caption(f"About {est['input_tokens']:,} tokens · ~US${est['cost']:.3f} on {est['model']}"
                       + (" · mock mode: free, uses the code extraction" if mock else "")
                       + (" · your documents are longer than the limit; the end is cut" if est["truncated"] else ""))
        if st.button("Run AI refinement" + ("" if mock else f" (~US${(est or {}).get('cost', 0):.2f})"),
                     key="dp_ai", type="primary"):
            with st.spinner("Reading your research..."):
                out = common.guard(svc.learn_playbook_ai, mock)
            if out:
                r = out["report"]
                st.toast(f"{len(out['patterns'])} patterns" + ("" if r.get("mock") else
                         f" · dropped {r['quote_not_found']} quotes not found word for word"))
                st.rerun()
    if pb.get("notice"):
        st.info(pb["notice"], icon=":material/info:")
    st.caption(" · ".join(d["title"] for d in docs))
    pats = pb.get("patterns", [])
    if pats:
        fig = charts.pattern_strength_chart(pats, len(docs), height=max(220, 30 * len(pats) + 40))
        st.plotly_chart(fig, width="stretch", config={**charts.PLOT_CONFIG, "displayModeBar": False}, key="dp_strength")
    st.markdown("#### Patterns the agent checks every day")
    st.caption(f"Each needs at least {pb.get('min_docs', 2)} of your documents. Switch one off to stop using it.")
    for x in pats:
        c1, c2 = st.columns([0.9, 5], vertical_alignment="top")
        c1.toggle("On", value=x.get("enabled", True), key=f"dp_pat_{x['id']}", label_visibility="collapsed",
                  on_change=_toggle, args=(x["id"],))
        quotes = "".join(f'<div class="dp-quote" style="margin:4px 0"><i>“{T.esc(s["quote"])}”</i>'
                         f'<div class="dp-from">From <b>{T.esc(s["title"])}</b></div></div>' for s in x["sources"])
        c2.markdown(f'<div class="dp-top"><span class="dp-label">{T.esc(x["label"])}</span>'
                    f'<span class="dp-val">{x["weight"]} docs</span></div><div class="dp-rule">{T.esc(x["rule"][:1].upper() + x["rule"][1:])}'
                    f'{x["weight"]} documents</span></div>{quotes}', unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        st.markdown("#### Mentioned by only one document")
        st.caption("Not used: a pattern needs at least two of your documents.")
        for x in pb.get("single_doc", []) or []:
            st.markdown(f"- {x['label']} · *{x['sources'][0]['title']}*")
    with b:
        st.markdown("#### Ideas it can't check")
        st.caption("No market data can test these, so they're listed, never guessed.")
        for x in pb.get("not_checkable", []) or []:
            st.markdown(f"- “{x['idea']}” · *{x['title']}*")
    if pb.get("conflicting"):
        st.markdown("#### Documents that lean the other way")
        st.caption("These sentences talk about a pattern but say the opposite, so they never count as support.")
        for x in pb["conflicting"]:
            st.markdown(f"- {x['label']} · “{x['quote']}” · *{x['title']}*")


def _toggle(pattern_id):
    common.guard(svc.set_pattern, pattern_id, bool(st.session_state.get(f"dp_pat_{pattern_id}")))


def _history_and_setup(mock, status):
    st.markdown("#### Delivery")
    ch = status["channels"]
    st.markdown(("Set up: **" + ", ".join(ch) + "**." if ch else "No channel set up yet: picks go to the outbox and this page.")
                + (" Daily sending is **on** (DAILY_PICK_SEND=true)." if status["auto_send"] else
                   " Daily sending is **off**; turn it on with DAILY_PICK_SEND=true in .env."))
    if ch:
        if st.button("Send a test message", icon=":material/check_circle:", key="dp_test", disabled=mock,
                     help="Mock mode never sends. Switch it off to test." if mock else "Sends a short 'connected' message."):
            out = common.guard(svc.send_test, mock)
            if out:
                (st.success if out["sent"] and not out["errors"] else st.warning)(
                    f"Sent to: {', '.join(out['sent']) or 'nothing'}" + (f" · {'; '.join(out['errors'])}" if out["errors"] else ""))
    with st.expander("How to connect Telegram (2 minutes, free)", icon=":material/send:"):
        st.markdown(
            "1. In Telegram, open **@BotFather**, send `/newbot`, pick a name. Copy the **token** it gives you.\n"
            "2. Open your new bot and send it any message (e.g. *hi*).\n"
            "3. Run `python main.py telegram-chat-id` (or open `https://api.telegram.org/bot<TOKEN>/getUpdates`) and copy the chat id "
            "(an empty `result` means: send the bot a message first, then reload).\n"
            "4. Add to `.env`: `TELEGRAM_BOT_TOKEN=…` and `TELEGRAM_CHAT_ID=…`, then restart the app.")
    with st.expander("How to connect email (Gmail app password)", icon=":material/mail:"):
        st.markdown(
            "1. Turn on 2-step verification for your Google account, then create an **App password** "
            "(Google Account › Security › App passwords).\n"
            "2. Add to `.env`: `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=465`, `SMTP_USER=you@gmail.com`, "
            "`SMTP_PASSWORD=<app password>`, `EMAIL_TO=you@gmail.com`.\n"
            "3. Restart the app. Other providers work the same with their SMTP host and port (587 uses STARTTLS).")
    st.caption("Every morning `run_daily.bat` runs the pick after Research and Risk; it sends only with DAILY_PICK_SEND=true. "
               "Mock mode never sends anything.")
    hist = common.quiet(svc.pick_history, mock, 30) or []
    st.markdown("#### Past picks")
    if hist:
        def label(h):
            return h["ticker"] or ("skipped" if h["status"] == "skipped" else "no pick")
        rows = [{"Day": pd.Timestamp(h["pick_date"]).strftime("%d %b"), "Pick": label(h),
                 "Fit": float(f"{h['score'] * 100:.0f}") if h["ticker"] else None,   # rounded like the card
                 "Patterns": f"{h['n_matched']}/{h['n_checked']}" if h["ticker"] else "—",
                 "Since pick": h.get("ret_pct"), "vs S&P 500": h.get("alpha_pct"),
                 "Idea": (f"#{h['idea_id']} · {str(h.get('idea_status') or '').replace('_', ' ')}" if h["idea_id"]
                          else ("analyst said no trade" if h["ticker"] else "—")),
                 "Sent to": ", ".join((h["delivered"] or {}).get("sent") or []) or "outbox"} for h in hist]
        frame = pd.DataFrame(rows)
        if not any(h.get("ret_pct") is not None for h in hist):   # nothing scored yet: no empty return columns
            frame = frame.drop(columns=["Since pick", "vs S&P 500"])
        with st.container(key="dp_hist_box"):   # one row per day; the table toolbar is hidden (noise on a phone)
            common.table(frame, key="dp_hist", column_config={
                "Day": st.column_config.TextColumn("Day", width="small"),
                "Fit": st.column_config.ProgressColumn("Fit", format="%.0f%%", min_value=0, max_value=100, width="small"),
                "Since pick": common.COLS.pct("Since pick", help="The pick's return since the day it was made"),
                "vs S&P 500": common.COLS.pct("vs S&P 500", help=common.term_help("alpha"))})
        scored = [h for h in hist if h.get("alpha_pct") is not None]
        if scored:
            beat = sum(h["alpha_pct"] > 0 for h in scored)
            st.caption(f"{beat} of {len(scored)} scored picks beat the S&P 500 so far"
                       + (" (too few to judge: wait for 20+)." if len(scored) < 20 else "."))
        else:
            st.caption("Returns appear once Performance has scored a pick (a trading day or more after it). "
                       "Picks become ideas (source: Daily pick), so the scorecard measures them like every other idea.")
    else:
        T.empty_state("No picks yet.")


def _plain(text):
    return re.sub(r"<[^>]+>", "", text or "")


def _json(x):
    return json.dumps(x, indent=1, default=str)
