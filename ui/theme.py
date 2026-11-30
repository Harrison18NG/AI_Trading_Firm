"""Design system: tokens, one stylesheet, number formatting and small HTML components.

Light and dark themes
- .streamlit/config.toml defines [theme.light] and [theme.dark] (Streamlit's own widgets, dataframes, toggle).
- TOKENS below hold the same palette for our own HTML and for Plotly. The stylesheet exposes them as CSS
  variables (--bg, --up, ...), generated for the active theme (st.context.theme.type) on every run.
- In HTML use the CSS variables (UP / DOWN / ACCENT / MUTED below are "var(--up)" etc.). Where a real
  hex colour is needed (Plotly, pandas Styler) use palette()["up"].
- Every text/surface pair is checked for contrast >= 4.5:1 in tests/test_theme.py.

Fonts: Inter for text; JetBrains Mono (tabular figures) for prices, % and numbers (.num class).
"""
import html

import streamlit as st

TOKENS = {
    "dark": {
        "bg": "#0f1216", "panel": "#171b21", "panel2": "#1f242b", "border": "#262b33", "grid": "#262b33",
        "text": "#e6e8eb", "muted": "#9aa3ad", "accent": "#338ced", "primary": "#2f74d0",
        "up": "#0aac23", "down": "#eb6263", "warn": "#d69e2e", "neutral": "#3a4049", "bar": "#5b6470",
    },
    "light": {
        "bg": "#ffffff", "panel": "#f6f7f9", "panel2": "#eceff3", "border": "#d9dde3", "grid": "#e3e6ea",
        "text": "#14171c", "muted": "#5a636e", "accent": "#1a62bd", "primary": "#1f6fd1",
        "up": "#0a7d1e", "down": "#c23434", "warn": "#875a00", "neutral": "#c9ced6", "bar": "#9aa3ad",
    },
}
SERIES_BY_MODE = {"dark": ["#338ced", "#e76624", "#00a888"], "light": ["#1f6fd1", "#c4501a", "#00806a"]}

# CSS variables for HTML (follow the active theme automatically)
UP, DOWN, ACCENT, MUTED, WARN = "var(--up)", "var(--down)", "var(--accent)", "var(--muted)", "var(--warn)"
SERIES = SERIES_BY_MODE["dark"]   # kept for old imports; charts use palette()["series"]
SPACE = {1: "4px", 2: "8px", 3: "12px", 4: "16px", 6: "24px", 8: "32px"}
RADIUS = {"sm": "6px", "md": "10px", "pill": "999px"}
FONT_SIZE = {"xs": "0.72rem", "sm": "0.8rem", "md": "0.88rem", "lg": "1.05rem", "xl": "1.35rem", "xxl": "1.9rem"}
PERTH = "Australia/Perth"


def mode():
    """'light' or 'dark' (Streamlit's active theme; dark if unknown)."""
    try:
        t = st.context.theme.type
        return t if t in TOKENS else "dark"
    except Exception:
        return "dark"


def palette(m=None):
    m = m or mode()
    return {**TOKENS[m], "series": SERIES_BY_MODE[m]}


# ---- contrast (WCAG) -------------------------------------------------------------------
def _lum(hex_color):
    h = hex_color.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# ---- stylesheet --------------------------------------------------------------------------
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');
:root { __VARS__
  --s1: 4px; --s2: 8px; --s3: 12px; --s4: 16px; --s6: 24px; --r-sm: 6px; --r-md: 10px;
  --mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace; }
.block-container { max-width: 1600px; padding-left: 1.5rem; padding-right: 1.5rem; }
h1 { font-size: 1.45rem !important; font-weight: 700 !important; letter-spacing: -0.01em; margin-bottom: 0 !important; }
h2 { font-size: 1.1rem !important; font-weight: 600 !important; }
h3 { font-size: 1rem !important; font-weight: 600 !important; }
h4, h5 { font-size: 0.92rem !important; font-weight: 600 !important; }
.num, .mono { font-family: var(--mono); font-variant-numeric: tabular-nums; }
[data-testid="stMetric"] { background: var(--panel); border: 1px solid var(--border); border-radius: var(--r-md); padding: 10px 12px; }
[data-testid="stMetricLabel"] p { color: var(--muted); font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.05em; }
[data-testid="stMetricValue"] { font-family: var(--mono); font-size: 1.3rem; font-weight: 600; }
.card, .tile, .kpi, .regime, .arg, .ticket, .empty { background: var(--panel); border: 1px solid var(--border); border-radius: var(--r-md); }
.card { padding: 12px 14px; margin-bottom: var(--s3); }
.card-title { color: var(--muted); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 6px; font-weight: 600; }
.stat-grid { display: grid; gap: 4px 18px; }
.stat { display: flex; justify-content: space-between; gap: 8px; border-bottom: 1px dashed var(--border); padding: 3px 0; font-size: 0.84rem; }
.stat span:first-child { color: var(--muted); }
.stat span:last-child { font-family: var(--mono); font-weight: 500; font-variant-numeric: tabular-nums; text-align: right; }
.muted { color: var(--muted); font-size: 0.84rem; }
.up { color: var(--up); } .down { color: var(--down); } .warn { color: var(--warn); }
.pill { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 0.72rem; font-weight: 600; line-height: 1.6;
        border: 1px solid var(--border); background: var(--panel2); color: var(--text); margin: 0 6px 2px 0; white-space: nowrap; }
.pill.up { color: var(--up); border-color: var(--up); background: transparent; }
.pill.down { color: var(--down); border-color: var(--down); background: transparent; }
.pill.info { color: var(--accent); border-color: var(--accent); background: transparent; }
.pill.warn { color: var(--warn); border-color: var(--warn); background: transparent; }
.page-sub { color: var(--muted); font-size: 0.84rem; margin-top: 2px; }
.updated { color: var(--muted); font-size: 0.74rem; font-family: var(--mono); }
.kpi { padding: 10px 12px 8px; margin-bottom: var(--s3); min-width: 0; }
.kpi-label { color: var(--muted); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; font-weight: 600; }
.kpi-value { font-family: var(--mono); font-size: 1.3rem; font-weight: 600; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kpi-delta { font-family: var(--mono); font-size: 0.8rem; margin-top: 1px; }
.kpi-sub { color: var(--muted); font-size: 0.76rem; }
.empty { padding: 18px; text-align: center; color: var(--muted); font-size: 0.88rem; margin-bottom: var(--s3); border-style: dashed; }
.unavailable { padding: 10px 12px; border: 1px dashed var(--border); border-radius: var(--r-md); color: var(--muted); font-size: 0.82rem; margin-bottom: var(--s3); }
.skeleton { border-radius: var(--r-md); margin-bottom: var(--s3); background: linear-gradient(90deg, var(--panel) 25%, var(--panel2) 50%, var(--panel) 75%);
            background-size: 200% 100%; animation: shimmer 1.4s infinite; }
@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }
.quote-name { font-size: 1.25rem; font-weight: 700; line-height: 1.2; }
.quote-sub { color: var(--muted); font-size: 0.8rem; margin-top: 2px; }
.quote-price { font-family: var(--mono); font-size: 1.7rem; font-weight: 600; line-height: 1.1; }
.quote-chg { font-family: var(--mono); font-size: 0.95rem; font-weight: 500; }
.range-track { position: relative; height: 6px; background: var(--border); border-radius: 3px; margin: 10px 0 4px; }
.range-dot { position: absolute; top: -4px; width: 14px; height: 14px; border-radius: 50%; background: var(--accent); border: 2px solid var(--bg); transform: translateX(-50%); }
.range-labels { display: flex; justify-content: space-between; color: var(--muted); font-size: 0.74rem; font-family: var(--mono); }
.news-item { padding: 9px 0; border-bottom: 1px solid var(--border); }
.news-item a { color: var(--text); text-decoration: none; font-weight: 500; }
.news-item a:hover { color: var(--accent); }
.news-meta { color: var(--muted); font-size: 0.74rem; margin-top: 2px; }
.regime { border-left: 4px solid var(--muted); padding: 12px 16px; margin-bottom: var(--s3); }
.regime.up { border-left-color: var(--up); color: var(--text); } .regime.down { border-left-color: var(--down); color: var(--text); }
.regime-label { font-size: 1.6rem; font-weight: 700; line-height: 1.1; letter-spacing: -0.01em; }
.regime.up .regime-label { color: var(--up); } .regime.down .regime-label { color: var(--down); }
.regime-sub { color: var(--muted); font-size: 0.8rem; margin-top: 4px; font-family: var(--mono); }
.regime-read { margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--border); font-size: 0.9rem; }
.tile { padding: 9px 12px 6px; margin-bottom: var(--s3); min-width: 0; }
.tile-head { display: flex; justify-content: space-between; align-items: baseline; gap: 6px; }
.tile-name { color: var(--muted); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tile-sym { color: var(--muted); font-size: 0.7rem; font-family: var(--mono); }
.tile-val { font-family: var(--mono); font-size: 1.2rem; font-weight: 600; margin-top: 2px; }
.tile-row { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 0.76rem; font-family: var(--mono); color: var(--muted); }
.tile-row b { font-weight: 500; color: var(--text); }
.tile-row b.up { color: var(--up); } .tile-row b.down { color: var(--down); }
.spark { display: block; margin-top: 4px; }
.sig-row { display: grid; grid-template-columns: 34px minmax(140px, 230px) 100px 1fr; gap: 10px; padding: 5px 0; border-bottom: 1px dashed var(--border); font-size: 0.82rem; align-items: baseline; }
.sig-row .pts { font-family: var(--mono); font-weight: 600; text-align: right; }
.sig-row .pts.up { color: var(--up); } .sig-row .pts.down { color: var(--down); } .sig-row .pts.zero { color: var(--muted); }
.sig-row .val { font-family: var(--mono); text-align: right; }
.meter { height: 8px; background: var(--border); border-radius: 4px; overflow: hidden; display: flex; margin: 8px 0 6px; }
.meter > div { height: 100%; }
.meter-labels { display: flex; justify-content: space-between; color: var(--muted); font-size: 0.76rem; font-family: var(--mono); }
.meter-big { font-family: var(--mono); font-size: 1.2rem; font-weight: 600; }
.arg { border-left: 3px solid var(--muted); padding: 9px 12px; margin-bottom: 8px; font-size: 0.86rem; }
.arg-head { display: flex; justify-content: space-between; gap: 8px; align-items: baseline; }
.arg-ev { color: var(--muted); font-size: 0.8rem; margin-top: 4px; font-variant-numeric: tabular-nums; }
.arg-str { display: grid; grid-template-columns: 78px 1fr; gap: 8px; align-items: center; color: var(--muted); font-size: 0.72rem; margin-top: 2px; }
.arg-str .meter { margin: 0; height: 5px; }
/* global header */
.brand { font-weight: 700; font-size: 0.95rem; letter-spacing: 0.02em; white-space: nowrap; display: flex;
         flex-wrap: wrap; align-items: baseline; column-gap: 6px; }
.brand span { color: var(--muted); font-weight: 500; font-size: 0.74rem; }
.tape { overflow: hidden; white-space: nowrap; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border);
        background: var(--panel); margin: 4px 0 10px; font-family: var(--mono); font-size: 0.78rem; height: 28px; line-height: 28px;
        -webkit-mask-image: linear-gradient(90deg, transparent, #000 3%, #000 97%, transparent); mask-image: linear-gradient(90deg, transparent, #000 3%, #000 97%, transparent); }
.tape-track { display: inline-flex; animation: tape 60s linear infinite; will-change: transform; }
.tape:hover .tape-track { animation-play-state: paused; }
.tape-item { padding: 0 16px; border-right: 1px solid var(--border); }
.tape-item b { color: var(--text); font-weight: 600; margin-right: 6px; }
.tape-item .px { color: var(--text); margin-right: 6px; }
.tape-empty { color: var(--muted); padding: 0 16px; }
@keyframes tape { from { transform: translateX(0); } to { transform: translateX(-50%); } }
@media (prefers-reduced-motion: reduce) {
  .tape { height: auto; white-space: normal; -webkit-mask-image: none; mask-image: none; }
  .tape-track { animation: none; display: flex; flex-wrap: wrap; }
  .tape-track .tape-dup { display: none; }
  .skeleton { animation: none; }
}
/* order ticket (Approvals) */
.ticket { padding: 12px 16px; margin-bottom: 4px; border-left: 4px solid var(--muted); }
.ticket.buy { border-left-color: var(--up); } .ticket.sell { border-left-color: var(--down); }
.ticket-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 6px 18px; margin-top: 8px; }
.ticket-k { color: var(--muted); font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.06em; }
.ticket-v { font-family: var(--mono); font-size: 0.98rem; font-weight: 600; }
.ticket-side { font-family: var(--mono); font-size: 1.2rem; font-weight: 700; }
.attn { display: flex; gap: 10px; align-items: baseline; padding: 6px 0; border-bottom: 1px dashed var(--border); font-size: 0.86rem; }
.attn:last-child { border-bottom: none; }
.attn .ic { font-family: var(--mono); font-weight: 700; width: 14px; text-align: center; }
.mover { display: flex; justify-content: space-between; font-family: var(--mono); font-size: 0.86rem; padding: 3px 0; }
/* learning space */
.hint { display: inline-block; margin-left: 5px; color: var(--muted); cursor: help; font-size: 0.82em; text-transform: none;
        letter-spacing: 0; font-family: Inter, system-ui, sans-serif; }
.hint:hover { color: var(--accent); }
.intro { background: var(--panel); border: 1px dashed var(--border); border-radius: var(--r-md); padding: 7px 12px;
         font-size: 0.86rem; color: var(--text); }
.intro b { color: var(--accent); font-weight: 600; margin-right: 4px; }
.lesson-body blockquote, [data-testid="stMarkdownContainer"] blockquote { border-left: 4px solid var(--accent);
         background: var(--panel); border-radius: 0 var(--r-md) var(--r-md) 0; padding: 8px 14px; margin: 8px 0; }
.lesson-row { display: grid; grid-template-columns: 24px 1fr auto; gap: 10px; align-items: center; padding: 6px 0;
              border-bottom: 1px dashed var(--border); font-size: 0.9rem; }
.lesson-row .st { font-family: var(--mono); text-align: center; }
.lesson-row .st.done { color: var(--up); } .lesson-row .st.locked { color: var(--muted); }
.lesson-row .meta { color: var(--muted); font-size: 0.78rem; font-family: var(--mono); white-space: nowrap; }
.badge-card { text-align: center; padding: 10px; }
.badge-card .ic { font-size: 1.4rem; }
.quiz-right { color: var(--up); font-weight: 600; } .quiz-wrong { color: var(--down); font-weight: 600; }
</style>
"""


def css(m=None):
    p = TOKENS[m or mode()]
    return CSS.replace("__VARS__", " ".join(f"--{k}: {v};" for k, v in p.items()))


def apply():
    """Inject the stylesheet once per script run (app.py resets the flag at the top of every run)."""
    if st.session_state.get("_css_run") == st.session_state.get("_run_id"):
        return
    st.session_state["_css_run"] = st.session_state.get("_run_id")
    st.markdown(css(), unsafe_allow_html=True)


def esc(x):
    return html.escape(str(x))


def tone(x):
    return "up" if (x or 0) > 0 else "down" if (x or 0) < 0 else ""


# ---- number formatting (pure; unit-tested) ------------------------------------------------
DASH = "—"


def _bad(x):
    return x is None or (isinstance(x, float) and x != x)


def fmt_price(x, digits=2, prefix="$"):
    """$1,234.56"""
    return DASH if _bad(x) else f"{'-' if x < 0 else ''}{prefix}{abs(x):,.{digits}f}"


def fmt_pct(x, digits=2, signed=True, scale=1.0):
    """+1.23% (signed) or 1.23%. scale=100 for fractions (0.0123 -> 1.23%)."""
    if _bad(x):
        return DASH
    v = x * scale
    return f"{v:+.{digits}f}%" if signed else f"{v:.{digits}f}%"


def fmt_big(x, prefix="$", digits=1):
    """$1.2B, $350.4M, $12.3K, $950"""
    if _bad(x):
        return DASH
    sign = "-" if x < 0 else ""
    for div, s in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(x) >= div:
            return f"{sign}{prefix}{abs(x) / div:,.{digits}f}{s}"
    return f"{sign}{prefix}{abs(x):,.0f}"


def fmt_delta(x, digits=2, suffix="%"):
    """▲ +1.23% / ▼ -1.23% / 0.00% : the arrow means colour is never the only signal."""
    if _bad(x):
        return DASH
    if round(x, digits) == 0:
        return f"{0:.{digits}f}{suffix}"
    return f"{'▲' if x > 0 else '▼'} {x:+.{digits}f}{suffix}"


def signed(x, digits=2, suffix="%"):   # older name, same output as fmt_delta
    return fmt_delta(x, digits, suffix)


def big(x, prefix="$"):
    return fmt_big(x, prefix)


def pct(x, digits=1, scale=1.0):
    return fmt_pct(x, digits, signed=False, scale=scale)


def num(x, digits=2):
    return DASH if _bad(x) else f"{x:,.{digits}f}"


def money(x, digits=0):
    return fmt_price(x, digits)


def perth_time(ts=None, fmt="%H:%M"):
    import pandas as pd

    t = pd.Timestamp.now(tz="UTC") if ts is None else pd.Timestamp(ts)
    t = t.tz_localize("UTC") if t.tzinfo is None else t
    return t.tz_convert(PERTH).strftime(fmt)


# ---- components --------------------------------------------------------------------------
def pill(text, kind="", title=None):
    tip = f' title="{attr(title)}"' if title else ""
    return f'<span class="pill {kind}"{tip}>{esc(text)}</span>'


chip = pill


def delta_html(x, digits=2, suffix="%", neutral=False):
    cls = "" if neutral else tone(x)
    return f'<span class="num {cls}">{esc(fmt_delta(x, digits, suffix))}</span>'


def attr(text):
    """Text safe for an HTML attribute inside st.markdown: escaped, and line breaks encoded (a literal blank
    line would end the HTML block and spill the tooltip onto the page)."""
    return esc(text).replace("\r", "").replace("\n", "&#10;")


def hint(text):
    """A small ⓘ with a hover tooltip (glossary definition). '' when there is no text."""
    if not text:
        return ""
    return f'<span class="hint" title="{attr(text)}" aria-label="{attr(text)}">ⓘ</span>'


def card(title, body_html, help=None):
    st.markdown(section_html(title, body_html, help), unsafe_allow_html=True)


def section_html(title, body_html, help=None):
    head = f'<div class="card-title">{esc(title)}{hint(help)}</div>' if title else ""
    return f'<div class="card">{head}{body_html}</div>'


section_card = card


def stat_grid(pairs, cols=2):
    """pairs: (label, value) or (label, value, tooltip)."""
    cells = "".join(f'<div class="stat"><span>{esc(p[0])}{hint(p[2] if len(p) > 2 else None)}</span>'
                    f'<span>{esc(p[1])}</span></div>' for p in pairs)
    return f'<div class="stat-grid" style="grid-template-columns: repeat({cols}, minmax(0, 1fr))">{cells}</div>'


def kpi_html(label, value, delta=None, delta_text=None, spark=None, sub=None, neutral=False, spark_color=None,
             help=None):
    """A KPI tile: label, big mono value, optional ▲/▼ delta (number or preformatted text), sparkline, sub-line,
    optional ⓘ tooltip (help)."""
    d = ""
    if delta is not None or delta_text:
        cls = "" if neutral else tone(delta)
        d = f'<div class="kpi-delta {cls}">{esc(delta_text or fmt_delta(delta))}</div>'
    s = sparkline(spark, spark_color or (ACCENT if neutral else UP if (spark and spark[-1] >= spark[0]) else DOWN),
                  height=26) if spark else ""
    return (f'<div class="kpi"><div class="kpi-label">{esc(label)}{hint(help)}</div><div class="kpi-value">{esc(value)}</div>'
            f'{d}{f"<div class=kpi-sub>{esc(sub)}</div>" if sub else ""}{s}</div>')


def kpi_card(*args, **kwargs):
    st.markdown(kpi_html(*args, **kwargs), unsafe_allow_html=True)


def page_header(title, subtitle=None, updated=None):
    """Title + subtitle on the left, an actions area on the right (returned). updated: 'HH:MM' Perth or text."""
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    with left:
        st.markdown(f"# {esc(title)}")
        sub = esc(subtitle) if subtitle else ""
        upd = f'<span class="updated"> · updated {esc(updated)} Perth</span>' if updated else ""
        if sub or upd:
            st.markdown(f'<div class="page-sub">{sub}{upd}</div>', unsafe_allow_html=True)
    return right.container(horizontal=True, horizontal_alignment="right", vertical_alignment="bottom")


def empty_state(message, action_label=None, key=None, icon=":material/add:"):
    """Friendly 'nothing here yet' box. Returns True if its action button was clicked."""
    st.markdown(f'<div class="empty">{esc(message)}</div>', unsafe_allow_html=True)
    if action_label:
        return st.button(action_label, key=key, icon=icon)
    return False


def data_unavailable(tile, reason=None):
    st.markdown(unavailable_html(tile, reason), unsafe_allow_html=True)


def unavailable_html(tile, reason=None):
    return (f'<div class="unavailable"><b>{esc(tile)}</b> · data unavailable'
            f'{" (" + esc(reason) + ")" if reason else ""}</div>')


def skeleton(height=80):
    return f'<div class="skeleton" style="height:{int(height)}px"></div>'


def range_bar(low, high, cur):
    if not (low and high and cur) or high <= low:
        return '<div class="muted">n/a</div>'
    pos = max(0, min(100, (cur - low) / (high - low) * 100))
    return (f'<div class="range-track"><div class="range-dot" style="left:{pos:.1f}%"></div></div>'
            f'<div class="range-labels"><span>{low:,.2f}</span><span>{cur:,.2f}</span><span>{high:,.2f}</span></div>')


def sparkline(values, color=ACCENT, height=34):
    """Tiny inline SVG line (no axes) for dense cards."""
    vals = [v for v in (values or []) if v is not None]
    if len(vals) < 2:
        return f'<div style="height:{height}px"></div>'
    lo, hi, w = min(vals), max(vals), 100
    span = (hi - lo) or 1
    pts = " ".join(f"{i / (len(vals) - 1) * w:.2f},{height - 2 - (v - lo) / span * (height - 4):.2f}"
                   for i, v in enumerate(vals))
    return (f'<svg class="spark" viewBox="0 0 {w} {height}" preserveAspectRatio="none" width="100%" '
            f'height="{height}" style="stroke:{color}"><polyline points="{pts}" fill="none" stroke="currentColor" '
            f'style="stroke:{color}" stroke-width="1.6" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>')


def meter(parts):
    """Horizontal stacked bar. parts: [(share 0-100, colour), ...]."""
    return '<div class="meter">' + "".join(
        f'<div style="width:{max(0, min(100, p)):.1f}%;background:{c}"></div>' for p, c in parts) + "</div>"


REGIME_TONE = {"Risk-on": "up", "Risk-off": "down"}


def regime_pill(regime):
    return pill(f"Market: {regime['label']}", REGIME_TONE.get(regime["label"], ""))
