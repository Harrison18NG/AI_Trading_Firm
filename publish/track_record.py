"""Public track record: a static, self-contained site in docs/track-record/ for GitHub Pages.

    python main.py publish            build from the paper-trading record
    python main.py publish --demo     build from mock data, watermarked DEMO DATA on every page

Honest: every executed trade and every scored idea is listed, and the start date is shown at the top.
Safe: every published field is chosen explicitly (an allow-list). There are never keys, account or order IDs, raw AI output,
or dollar amounts (only %), and my decision notes / my own theses only with PUBLISH_SHOW_NOTES=true.
Mock data is refused unless it is a watermarked demo.
"""
import html
import json
import math
from datetime import timedelta
from pathlib import Path

import pandas as pd

import config
from ui.theme import SERIES_BY_MODE, TOKENS, perth_time

OUT_DIR = config.BASE_DIR / "docs" / "track-record"
MIN_JUDGE = 20   # scorecard groups with fewer scored ideas are labelled "too few to judge"
DEMO_TEXT = "DEMO DATA"
DISCLAIMER = ("Paper trading with simulated money: no real money is invested and no real orders are placed. "
              "This is a personal software project, not financial advice or a recommendation to buy or sell anything. "
              "Past performance does not predict future results. Prices and data from Alpaca (IEX feed) and "
              "Yahoo Finance; returns are estimates before taxes and fees.")
AGENTS = {"research": "Research agent", "analyst": "Analyst (quick note)", "debate": "Analyst (bull vs bear debate)",
          "manual": "Me (own idea)", "stop_loss": "Risk rule (stop-loss)", "playbook": "Daily pick (research playbook)"}
STATUS = {"executed": "traded", "rejected": "rejected by me", "rejected_by_risk": "rejected by Risk",
          "pending_approval": "waiting for me", "pending_risk": "waiting for Risk", "approved": "approved",
          "submitted": "order sent", "failed": "order failed"}
RULE_TEXT = {"max_position_pct": "Max position size: {}% of the portfolio",
             "high_vol_max_position_pct": "Max {}% in a high-volatility stock",
             "max_open_positions": "At most {} open positions",
             "min_cash_pct": "Keep at least {}% in cash",
             "min_conviction": "Ideas below conviction {} are rejected",
             "stop_loss_pct": "Stop-loss: sell proposal at -{}% from cost"}


class PublishRefused(Exception):
    """Raised instead of publishing something that must not go public (e.g. mock data without --demo)."""


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def _clean(v):
    """JSON-safe: NaN/inf -> None, numpy/pandas scalars -> Python, rounded floats."""
    if v is None:
        return None
    if isinstance(v, (pd.Timestamp,)):
        return v.strftime("%Y-%m-%d")
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        return None if (math.isnan(v) or math.isinf(v)) else round(v, 4)
    return v


def _num(v):
    v = _clean(v)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def one_line(text, limit=160):
    """First sentence of a thesis, at most `limit` characters."""
    t = " ".join(str(text or "").split())
    if not t:
        return ""
    for sep in (". ", "! ", "? "):
        if sep in t:
            t = t.split(sep)[0] + sep.strip()
            break
    return t if len(t) <= limit else t[:limit - 1].rstrip() + "…"


def _pct(v, digits=2, signed=True):
    v = _num(v)
    if v is None:
        return "—"
    return f"{v:+.{digits}f}%" if signed else f"{v:.{digits}f}%"


def _delta(v, digits=2, suffix="%"):
    """▲ +1.23% / ▼ -1.23%: a move is never shown by colour alone."""
    v = _num(v)
    if v is None:
        return '<span class="muted">—</span>'
    cls, arrow = ("up", "▲") if v > 0 else ("down", "▼") if v < 0 else ("", "•")
    return f'<span class="{cls}">{arrow} {v:+.{digits}f}{suffix}</span>'


def _esc(x):
    return html.escape("" if x is None else str(x))


def _price_at(series, when):
    """Last close at or before `when` (None if there is none)."""
    if series is None or series.empty:
        return None
    s = series[series.index <= when]
    return float(s.iloc[-1]) if not s.empty else None


# --------------------------------------------------------------------------
# Facts (pure: inputs -> the published dict). Everything public passes through here.
# --------------------------------------------------------------------------
def trade_log(ideas, closes, show_notes=False, now=None):
    """Every executed trade. BUYs are matched to later executed SELLs of the same ticker, first in first out.
    Return = from the fill to the exit fill (closed) or the latest close (open), SELLs counted as positive when the
    price fell; alpha = that minus SPY over the same dates."""
    now = now or pd.Timestamp.now(tz="UTC")
    ex = [i for i in ideas if i["status"] == "executed" and i.get("fill_price") and i.get("filled_at")]
    ex.sort(key=lambda i: i["filled_at"])
    exits, open_buys = {}, {}
    for i in ex:
        if i["action"] == "BUY":
            open_buys.setdefault(i["ticker"], []).append(i)
        elif open_buys.get(i["ticker"]):
            exits[open_buys[i["ticker"]].pop(0)["id"]] = i
    spy = closes.get("SPY")
    rows = []
    for i in ex:
        t_in = pd.Timestamp(i["filled_at"])
        t_in = t_in.tz_localize("UTC") if t_in.tzinfo is None else t_in.tz_convert("UTC")
        entry = float(i["fill_price"])
        exit_row = exits.get(i["id"])
        if exit_row is not None:
            t_out = pd.Timestamp(exit_row["filled_at"])
            t_out = t_out.tz_localize("UTC") if t_out.tzinfo is None else t_out.tz_convert("UTC")
            last, state = float(exit_row["fill_price"]), "closed"
        else:
            t_out, state = now, "open"
            last = _price_at(closes.get(i["ticker"]), now)
        ret = None if last is None else (last / entry - 1) * 100 * (1 if i["action"] == "BUY" else -1)
        s0, s1 = _price_at(spy, t_in), _price_at(spy, t_out)
        spy_ret = (s1 / s0 - 1) * 100 if s0 and s1 else None
        size = _num(i.get("target_pct"))
        if size is None and i.get("qty") and _num(i.get("equity_at_idea")):
            size = i["qty"] * entry / float(i["equity_at_idea"]) * 100
        mine = i.get("source") == "manual"
        row = {"date": t_in.strftime("%Y-%m-%d"), "ticker": i["ticker"], "action": i["action"],
               "size_pct": _clean(size), "entry": round(entry, 2), "latest_or_exit": None if last is None else round(last, 2),
               "state": state, "exit_date": t_out.strftime("%Y-%m-%d") if state == "closed" else None,
               "return_pct": _clean(ret), "alpha_pct": _clean(None if ret is None or spy_ret is None else ret - spy_ret),
               "agent": AGENTS.get(i.get("source"), "Research agent"), "conviction": _clean(i.get("conviction")),
               "thesis": one_line(i.get("thesis")) if (show_notes or not mine) else "(my own idea: thesis kept private)"}
        if show_notes:
            row["my_note"] = one_line(i.get("decision_note"), 200)
        rows.append(row)
    return rows


def scored_ideas(scores, show_notes=False):
    """Every scored idea (approved or not), from the Performance scoring: nothing left out."""
    if scores is None or scores.empty or "alpha_%" not in scores:
        return []
    s = scores.dropna(subset=["alpha_%"]).sort_values("created_at")
    out = []
    for r in s.to_dict("records"):
        row = {"date": str(r["created_at"])[:10], "ticker": r["ticker"], "action": r["action"],
               "conviction": _clean(r.get("conviction")), "agent": AGENTS.get(r.get("source") or "research", "Research agent"),
               "outcome": STATUS.get(r.get("status"), r.get("status")), "days": _clean(r.get("days_held")),
               "return_pct": _clean(r.get("ret_%")), "alpha_pct": _clean(r.get("alpha_%"))}
        if show_notes:
            row["my_note"] = one_line(r.get("decision_note"), 200)
        out.append(row)
    return out


def scorecard_rows(card):
    if card is None or card.empty:
        return []
    rows = []
    for group, r in card.iterrows():
        scored = int(r.get("scored") or 0)
        rows.append({"group": str(group), "ideas": int(r.get("ideas") or 0), "scored": scored,
                     "avg_return_pct": _clean(r.get("avg_ret_%")), "avg_alpha_pct": _clean(r.get("avg_alpha_%")),
                     "hit_rate_pct": _clean(r.get("hit_rate_%")),
                     "judge": "ok" if scored >= MIN_JUDGE else f"too few to judge ({scored} scored)"})
    return rows


def monthly_returns(curve):
    """Firm vs SPY return per calendar month from the rebased curve (first month from the first value)."""
    if curve is None or curve.empty:
        return []
    c = curve.copy()
    c.index = pd.to_datetime(c.index)
    ends = c.groupby(c.index.strftime("%Y-%m")).last()
    prev = pd.concat([c.iloc[[0]].set_axis(["start"]), ends]).shift(1).iloc[1:]
    prev.index = ends.index
    rets = (ends / prev - 1) * 100
    return [{"month": m, "firm_pct": _clean(r.get("Firm")), "spy_pct": _clean(r.get("SPY")),
             "diff_pts": _clean(None if r.get("Firm") is None or r.get("SPY") is None else r["Firm"] - r["SPY"])}
            for m, r in rets.iterrows()]


def week_change(curve, days=7):
    """(firm %, spy %) over the last `days` calendar days of the curve, or (None, None)."""
    if curve is None or len(curve) < 2:
        return None, None
    c = curve.copy()
    c.index = pd.to_datetime(c.index)
    past = c[c.index <= c.index[-1] - timedelta(days=days)]
    base = past.iloc[-1] if not past.empty else c.iloc[0]
    last = c.iloc[-1]
    return _clean((last["Firm"] / base["Firm"] - 1) * 100), _clean((last["SPY"] / base["SPY"] - 1) * 100)


def facts(inputs, show_notes=False, repo_url="", now=None):
    """The whole public record as plain data (this is data.json)."""
    now = now or pd.Timestamp.now(tz="UTC")
    perf = inputs["perf"]
    firm, spy = perf.get("firm") or {}, perf.get("spy") or {}
    trades = trade_log(inputs["ideas"], perf.get("closes") or {}, show_notes, now)
    judged = [t for t in trades if t["alpha_pct"] is not None]
    curve = perf.get("curve")
    cal = inputs.get("calibration") or {}
    rules = inputs.get("rules") or {}
    wk_firm, wk_spy = week_change(curve)
    week_ago = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    return {
        "meta": {"title": "AI Trading Firm: live paper-trading track record", "since": inputs["since"],
                 "built_at_utc": now.isoformat(timespec="seconds"),
                 "built_at_perth": perth_time(now, "%d %b %Y %H:%M") + " Perth",
                 "demo": bool(inputs.get("demo")), "notes_included": bool(show_notes), "repo_url": repo_url or None,
                 "data_sources": ["Alpaca (IEX feed)", "Yahoo Finance"], "paper_trading": True},
        "kpis": {"firm": {k: _clean(firm.get(k)) for k in ("total_ret_%", "max_drawdown_%", "sharpe", "days")},
                 "spy": {k: _clean(spy.get(k)) for k in ("total_ret_%", "max_drawdown_%", "sharpe", "days")},
                 "trades": len(trades), "trades_judged": len(judged),
                 "hit_rate_pct": _clean(sum(t["alpha_pct"] > 0 for t in judged) / len(judged) * 100) if judged else None},
        "curve": [] if curve is None or curve.empty else
        [{"date": pd.Timestamp(d).strftime("%Y-%m-%d"), "firm": _clean(r["Firm"]), "spy": _clean(r["SPY"])}
         for d, r in curve.iterrows()],
        "monthly": monthly_returns(curve),
        "scorecard": scorecard_rows(perf.get("scorecard")),
        "calibration": {"verdict": cal.get("verdict"), "n": cal.get("n"), "horizon_days": 20} if cal else None,
        "trades": trades,
        "scored_ideas": scored_ideas(perf.get("scores"), show_notes),
        "week": {"since": week_ago, "firm_pct": wk_firm, "spy_pct": wk_spy,
                 "trades": sum(t["date"] >= week_ago for t in trades)},
        "rules": [RULE_TEXT[k].format(v) for k, v in rules.items() if k in RULE_TEXT],
        "disclaimer": DISCLAIMER,
    }


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------
def svg_growth(curve, width=960, height=320, cls="wide"):
    """Growth of 100: firm vs SPY on one scale, as an inline SVG (no JS). Colours are CSS variables.
    Drawn at a fixed aspect ratio (text never stretches); the page has a wide and a narrow (mobile) copy."""
    if len(curve) < 2:
        return '<p class="muted">The chart appears after 2+ trading days of account history.</p>'
    pad_l, pad_r, pad_t, pad_b = 8, 52, 12, 28
    vals = [v for p in curve for v in (p["firm"], p["spy"]) if v is not None] + [100]
    lo, hi = min(vals), max(vals)
    span = max(hi - lo, 1.0)
    lo, hi = lo - span * 0.08, hi + span * 0.08
    n = len(curve)
    xw, yh = width - pad_l - pad_r, height - pad_t - pad_b

    def x(i):
        return pad_l + xw * i / (n - 1)

    def y(v):
        return pad_t + yh * (1 - (v - lo) / (hi - lo))

    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Growth of 100: firm vs SPY" '
             f'class="chart {cls}">']
    for k in range(5):                                   # recessive grid + right-hand labels
        v = lo + (hi - lo) * k / 4
        parts.append(f'<line x1="{pad_l}" x2="{width - pad_r}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grid"/>'
                     f'<text x="{width - pad_r + 6}" y="{y(v) + 4:.1f}" class="tick">{v:.0f}</text>')
    parts.append(f'<line x1="{pad_l}" x2="{width - pad_r}" y1="{y(100):.1f}" y2="{y(100):.1f}" class="base"/>')
    for k in sorted({0, n // 3, 2 * n // 3, n - 1}):
        anchor = "start" if k == 0 else "end" if k == n - 1 else "middle"
        parts.append(f'<text x="{x(k):.1f}" y="{height - 8}" class="tick" text-anchor="{anchor}">'
                     f'{pd.Timestamp(curve[k]["date"]).strftime("%d %b")}</text>')
    for key, cls in (("spy", "s2"), ("firm", "s1")):
        pts = " ".join(f"{x(i):.1f},{y(p[key]):.1f}" for i, p in enumerate(curve) if p[key] is not None)
        parts.append(f'<polyline points="{pts}" class="line {cls}"/>')
    step = max(1, n // 60)
    for i in range(0, n, step):                          # hover tooltips (native <title>)
        p = curve[i]
        parts.append(f'<circle cx="{x(i):.1f}" cy="{y(p["firm"]):.1f}" r="7" class="hit"><title>{_esc(p["date"])}: '
                     f'firm {p["firm"]:.2f} · SPY {p["spy"]:.2f}</title></circle>')
    parts.append("</svg>")
    return "".join(parts)


def _css():
    def block(m):
        t, s = TOKENS[m], SERIES_BY_MODE[m]
        return ";".join(f"--{k}:{v}" for k, v in t.items()) + f";--s1:{s[0]};--s2:{s[1]}"
    return f"""
:root{{{block('light')};color-scheme:light dark}}
@media (prefers-color-scheme:dark){{:root{{{block('dark')}}}}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.55 Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
main{{max-width:1080px;margin:0 auto;padding:24px 16px 48px}}
h1{{font-size:1.7rem;line-height:1.25;margin:.2em 0}} h2{{font-size:1.2rem;margin:2em 0 .6em}}
a{{color:var(--accent)}} .muted{{color:var(--muted)}} .up{{color:var(--up)}} .down{{color:var(--down)}}
.num,td.n{{font-family:"JetBrains Mono",ui-monospace,Consolas,monospace;font-variant-numeric:tabular-nums}}
.sub{{color:var(--muted);margin:0 0 4px}} .since{{font-weight:600;color:var(--text)}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:20px 0}}
.kpi{{background:var(--panel);border:1px solid var(--border);border-radius:10px;padding:12px 14px}}
.kpi .l{{font-size:.72rem;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}}
.kpi .v{{font-size:1.6rem;font-family:"JetBrains Mono",ui-monospace,Consolas,monospace;margin:2px 0}}
.kpi .s{{font-size:.8rem;color:var(--muted)}}
.card{{background:var(--panel);border:1px solid var(--border);border-radius:10px;padding:14px}}
.legend{{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:.85rem;color:var(--muted);margin-bottom:6px}}
.legend i{{display:inline-block;width:18px;height:3px;vertical-align:middle;margin-right:6px}}
.chart{{width:100%;height:auto;display:block}} .chart.narrow{{display:none}}
.chart .grid{{stroke:var(--grid);stroke-width:1}} .chart .base{{stroke:var(--muted);stroke-dasharray:2 4}}
.chart .tick{{fill:var(--muted);font:11px ui-monospace,Consolas,monospace}}
.chart .line{{fill:none;stroke-width:2;vector-effect:non-scaling-stroke}}
.chart .s1{{stroke:var(--s1)}} .chart .s2{{stroke:var(--s2)}} .chart .hit{{fill:transparent;pointer-events:all}}
.tbl{{overflow-x:auto;border:1px solid var(--border);border-radius:10px}}
table{{border-collapse:collapse;width:100%;font-size:.86rem}}
th,td{{padding:7px 10px;text-align:left;border-bottom:1px solid var(--border);white-space:nowrap}}
th{{background:var(--panel2);font-weight:600;color:var(--muted);font-size:.78rem}}
td.n,th.n{{text-align:right}} td.wrap{{white-space:normal;min-width:240px}}
tr:last-child td{{border-bottom:0}}
.verdict{{border-left:4px solid var(--accent);padding:10px 14px;background:var(--panel);border-radius:6px}}
.disclaimer{{margin-top:28px;padding:14px;border:1px solid var(--warn);border-radius:10px;background:var(--panel);font-size:.88rem}}
footer{{margin-top:24px;color:var(--muted);font-size:.8rem}}
.demo-banner{{position:sticky;top:0;z-index:10;background:var(--warn);color:var(--bg);text-align:center;font-weight:700;
padding:6px;letter-spacing:.06em}}
body.demo::before{{content:"{DEMO_TEXT}  {DEMO_TEXT}  {DEMO_TEXT}";position:fixed;top:40%;left:-10%;width:120%;
text-align:center;transform:rotate(-24deg);font-size:7vw;font-weight:800;color:var(--warn);opacity:.10;
pointer-events:none;z-index:0;white-space:nowrap}}
ul{{padding-left:20px}} li{{margin:4px 0}}
@media (max-width:600px){{h1{{font-size:1.35rem}} .kpi .v{{font-size:1.3rem}}
.chart.wide{{display:none}} .chart.narrow{{display:block}}}}
"""


def _table(rows, cols):
    """cols: (key, header, kind) with kind in text / pct / delta / num / wrap."""
    if not rows:
        return '<p class="muted">Nothing yet.</p>'
    head = "".join(f'<th class="{"n" if k in ("pct", "delta", "pts", "num") else ""}">{_esc(h)}</th>'
                   for _, h, k in cols)
    body = []
    for r in rows:
        tds = []
        for key, _, kind in cols:
            v = r.get(key)
            if kind == "delta":
                tds.append(f'<td class="n">{_delta(v)}</td>')
            elif kind == "pts":
                tds.append(f'<td class="n">{_delta(v, suffix=" pts")}</td>')
            elif kind == "pct":
                tds.append(f'<td class="n">{_pct(v, 1, signed=False)}</td>')
            elif kind == "num":
                tds.append(f'<td class="n">{"—" if _num(v) is None else f"{_num(v):,.2f}"}</td>')
            elif kind == "wrap":
                tds.append(f'<td class="wrap">{_esc(v)}</td>')
            else:
                tds.append(f"<td>{_esc(v)}</td>")
        body.append("<tr>" + "".join(tds) + "</tr>")
    return f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def render_html(f):
    m, k = f["meta"], f["kpis"]
    demo = m["demo"]
    firm, spy = k["firm"], k["spy"]
    sharpe = (f'{firm["sharpe"]:.2f}' if firm.get("sharpe") is not None else "—")
    sharpe_sub = (f'SPY {spy["sharpe"]:.2f}' if spy.get("sharpe") is not None else "") if firm.get("sharpe") is not None \
        else "shown after 20+ trading days"

    def kpi(label, value, sub):
        return f'<div class="kpi"><div class="l">{_esc(label)}</div><div class="v">{value}</div><div class="s">{sub}</div></div>'

    def vs(a, b):
        if a is None or b is None:
            return "vs SPY —"
        return f"SPY {_pct(b)} · {_delta(a - b, suffix=' pts')}"

    kpis = "".join([
        kpi("Total return", _delta(firm.get("total_ret_%")), vs(firm.get("total_ret_%"), spy.get("total_ret_%"))),
        kpi("Max drawdown", _pct(firm.get("max_drawdown_%")), f'SPY {_pct(spy.get("max_drawdown_%"))}'),
        kpi("Sharpe ratio", sharpe, _esc(sharpe_sub)),
        kpi("Trades", str(k["trades"]), "every executed paper trade"),
        kpi("Hit rate", _pct(k["hit_rate_pct"], 0, signed=False),
            f'trades that beat SPY (n={k["trades_judged"]})' + (" · too few to judge" if k["trades_judged"] < MIN_JUDGE else "")),
    ])
    cal = f.get("calibration")
    cal_html = (f'<div class="verdict"><b>Is the AI\'s conviction meaningful?</b> {_esc(cal["verdict"])} '
                f'<span class="muted">(all AI ideas, {cal["horizon_days"]} trading days after each idea)</span></div>'
                if cal and cal.get("verdict") else '<p class="muted">Calibration needs more history.</p>')
    note_col = [("my_note", "My note", "wrap")] if m["notes_included"] else []
    trades = _table(f["trades"], [("date", "Date", "text"), ("ticker", "Ticker", "text"), ("action", "Action", "text"),
                                  ("size_pct", "Size (% of portfolio)", "pct"), ("entry", "Entry", "num"),
                                  ("latest_or_exit", "Latest / exit", "num"), ("state", "Status", "text"),
                                  ("return_pct", "Return", "delta"), ("alpha_pct", "Alpha vs SPY", "delta"),
                                  ("agent", "Proposed by", "text"), ("thesis", "Thesis (one line)", "wrap")] + note_col)
    ideas = _table(f["scored_ideas"], [("date", "Date", "text"), ("ticker", "Ticker", "text"),
                                       ("action", "Action", "text"), ("conviction", "Conviction", "text"),
                                       ("agent", "Proposed by", "text"), ("outcome", "Outcome", "text"),
                                       ("days", "Trading days", "text"), ("return_pct", "Return", "delta"),
                                       ("alpha_pct", "Alpha vs SPY", "delta")] + note_col)
    score = _table(f["scorecard"], [("group", "Group", "text"), ("ideas", "Ideas", "text"), ("scored", "Scored", "text"),
                                    ("avg_return_pct", "Avg return", "delta"), ("avg_alpha_pct", "Avg alpha", "delta"),
                                    ("hit_rate_pct", "Hit rate", "pct"), ("judge", "Enough data?", "text")])
    monthly = _table(f["monthly"], [("month", "Month", "text"), ("firm_pct", "Firm", "delta"), ("spy_pct", "SPY", "delta"),
                                    ("diff_pts", "Firm minus SPY", "pts")])
    rules = "".join(f"<li>{_esc(r)}</li>" for r in f["rules"])
    repo = (f'<p>Source code: <a href="{_esc(m["repo_url"])}" rel="noopener">{_esc(m["repo_url"])}</a></p>'
            if m.get("repo_url") else "")
    banner = f'<div class="demo-banner">{DEMO_TEXT}: simulated mock data for demonstration, not a real track record</div>' \
        if demo else ""
    title = ("[DEMO] " if demo else "") + m["title"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(title)}</title>
<meta name="description" content="AI agents propose trades, a human approves them; every paper trade measured against the S&amp;P 500.">
<meta property="og:title" content="{_esc(title)}"><meta property="og:image" content="share.png">
<meta name="robots" content="index,follow"><style>{_css()}</style></head>
<body class="{'demo' if demo else ''}">{banner}<main>
<p class="sub">AI Trading Firm · paper trading</p>
<h1>{_esc(title.replace(': live', ': live'))} since <span class="since">{_esc(m["since"])}</span></h1>
<p class="sub">Last updated {_esc(m["built_at_perth"])}.
Every executed trade and every scored idea is listed below: nothing is left out.</p>
<div class="kpis">{kpis}</div>

<h2>Growth of 100: firm vs S&amp;P 500 (SPY)</h2>
<div class="card"><div class="legend"><span><i style="background:var(--s1)"></i>AI Trading Firm</span>
<span><i style="background:var(--s2)"></i>SPY</span><span>dotted line = 100 (start)</span></div>
{svg_growth(f["curve"])}{svg_growth(f["curve"], 420, 300, "narrow") if len(f["curve"]) >= 2 else ""}</div>

<h2>Month by month</h2>{monthly}

<h2>Scorecard: who adds value?</h2>
<p class="muted">Every idea, approved or not, measured against SPY over the same days since it was made. Alpha = idea return
minus SPY. Groups with fewer than {MIN_JUDGE} scored ideas are marked "too few to judge".</p>{score}

<h2>Calibration</h2>{cal_html}

<h2>Trade log ({len(f["trades"])} trades)</h2>
<p class="muted">Sizes are % of the portfolio when the trade was sized. Return runs from the fill to the exit (closed) or the
latest close (open); SELL trades count as positive when the price fell. Prices in US$ per share.</p>{trades}

<h2>Every scored idea ({len(f["scored_ideas"])})</h2>
<p class="muted">Including the ideas I or the Risk agent rejected, so the record can't be cherry-picked.</p>{ideas}

<h2>How it works</h2>
<ul><li><b>Research agent</b> (Claude) reads market data and news each morning and proposes ideas with a conviction 1-5.</li>
<li><b>Risk agent</b> (plain code) checks every idea against fixed rules and sizes it.</li>
<li><b>A human (me) approves or rejects every trade.</b> Nothing is ever traded automatically.</li>
<li><b>Execution agent</b> sends approved orders to an Alpaca <b>paper</b> account (simulated money).</li>
<li><b>Performance agent</b> scores every idea and decision-maker against SPY; an Analyst agent and a Bull vs Bear
debate add deep dives on single stocks.</li></ul>
<p class="muted">Risk rules in force:</p><ul>{rules}</ul>{repo}

<div class="disclaimer"><b>Disclaimer.</b> {_esc(f["disclaimer"])}</div>
<footer>Built {_esc(m["built_at_perth"])} · data.json has every number on this page · {"DEMO DATA" if demo else "paper trading"}</footer>
</main></body></html>
"""


def weekly_post(f):
    """A short, factual LinkedIn draft with this week's numbers and the disclaimer."""
    m, k, w = f["meta"], f["kpis"], f["week"]
    demo = "[DEMO DATA: not a real track record]\n\n" if m["demo"] else ""
    lines = [
        f"{demo}AI Trading Firm: weekly update (week to {m['built_at_utc'][:10]})",
        "",
        "My side project: AI agents propose stock trades, rule-based code checks risk, and I approve or reject every "
        "trade. It runs on a paper (simulated money) account and is measured against the S&P 500.",
        "",
        f"- This week: firm {_pct(w['firm_pct'])} vs SPY {_pct(w['spy_pct'])}; {w['trades']} new trade(s).",
        f"- Since {m['since']}: firm {_pct(k['firm'].get('total_ret_%'))} vs SPY {_pct(k['spy'].get('total_ret_%'))}; "
        f"{k['trades']} trades; hit rate {_pct(k['hit_rate_pct'], 0, signed=False)} (n={k['trades_judged']}).",
    ]
    if k["trades_judged"] < MIN_JUDGE:
        lines.append("- That's still a small sample, too few trades to judge.")
    if f.get("calibration") and f["calibration"].get("verdict"):
        lines.append(f"- Calibration check: {f['calibration']['verdict']}")
    lines += ["", "Full record, every trade included: <your GitHub Pages link>", "",
              f"Disclaimer: {DISCLAIMER}"]
    return "\n".join(lines) + "\n"


def share_png(f, path):
    """1200x630 summary card for LinkedIn (Pillow)."""
    from PIL import Image, ImageDraw, ImageFont

    t, s = TOKENS["dark"], SERIES_BY_MODE["dark"]
    img = Image.new("RGB", (1200, 630), t["bg"])
    d = ImageDraw.Draw(img)

    def font(size, bold=False):
        for name in (("segoeuib.ttf" if bold else "segoeui.ttf"), ("arialbd.ttf" if bold else "arial.ttf"),
                     "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
        return ImageFont.load_default(size=size)

    m, k = f["meta"], f["kpis"]
    firm, spy = k["firm"].get("total_ret_%"), k["spy"].get("total_ret_%")
    d.rectangle([0, 0, 1200, 8], fill=s[0])
    d.text((60, 50), "AI Trading Firm", font=font(34, True), fill=t["text"])
    d.text((60, 98), f"Live paper-trading track record · {m['since']} to {m['built_at_utc'][:10]}", font=font(24),
           fill=t["muted"])

    def big(x, label, value, colour):
        d.text((x, 190), label, font=font(24), fill=t["muted"])
        d.text((x, 225), value, font=font(76, True), fill=colour)

    def col(v):
        return t["up"] if (v or 0) > 0 else t["down"] if (v or 0) < 0 else t["text"]

    def arrow(v):
        return "—" if v is None else ("▲ " if v > 0 else "▼ " if v < 0 else "") + f"{v:+.1f}%"

    big(60, "AI firm", arrow(firm), col(firm))
    big(460, "S&P 500 (SPY)", arrow(spy), col(spy))
    d.line([60, 360, 1140, 360], fill=t["border"], width=2)
    d.text((60, 385), f"{k['trades']} trades", font=font(40, True), fill=t["text"])
    d.text((460, 385), f"Hit rate {_pct(k['hit_rate_pct'], 0, signed=False)}  (n={k['trades_judged']})",
           font=font(40, True), fill=t["text"])
    d.text((60, 520), "Simulated money · not financial advice · past performance doesn't predict future results",
           font=font(22), fill=t["muted"])
    if m["demo"]:
        stamp = Image.new("RGBA", (1200, 630), (0, 0, 0, 0))
        sd = ImageDraw.Draw(stamp)
        sd.text((250, 230), DEMO_TEXT, font=font(150, True), fill=(214, 158, 46, 110))
        img = Image.alpha_composite(img.convert("RGBA"), stamp.rotate(15, center=(600, 315))).convert("RGB")
    img.save(path, "PNG")


def build(inputs, out_dir=OUT_DIR, show_notes=False, repo_url="", now=None):
    """Write index.html, data.json, share.png and weekly_post.md. Returns a short summary."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    f = facts(inputs, show_notes, repo_url, now)
    (out_dir / "data.json").write_text(json.dumps(f, indent=1, default=_clean, ensure_ascii=False), encoding="utf-8")
    (out_dir / "index.html").write_text(render_html(f), encoding="utf-8")
    (out_dir / "weekly_post.md").write_text(weekly_post(f), encoding="utf-8")
    share_png(f, out_dir / "share.png")
    return {"dir": out_dir, "demo": f["meta"]["demo"], "since": f["meta"]["since"], "trades": f["kpis"]["trades"],
            "scored_ideas": len(f["scored_ideas"]), "files": sorted(p.name for p in out_dir.iterdir() if p.is_file())}
