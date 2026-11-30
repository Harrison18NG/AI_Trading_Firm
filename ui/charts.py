"""Plotly charts in one consistent, theme-aware style.

Rules followed: one y-scale per panel (volume gets its own panel underneath, never a
second axis), recessive grid, 2px lines, fixed series colours (MA20 blue, MA50 orange,
MA200 aqua), legend whenever there are 2+ series, unified hover crosshair.
Colours come from ui.theme.palette() for the active light/dark theme, so paper, grid,
text and hover labels match the page. Standard heights in HEIGHT; one mode-bar config in PLOT_CONFIG.
"""
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ui.theme import palette

FONT_FAMILY = "Inter, system-ui, sans-serif"
MONO = "JetBrains Mono, ui-monospace, monospace"
HEIGHT = {"xs": 220, "sm": 300, "md": 380, "lg": 520, "xl": 720}
# Mode bar: only zoom, reset and download (PNG); no Plotly logo.
PLOT_CONFIG = {
    "displaylogo": False, "scrollZoom": False,
    "modeBarButtonsToRemove": ["pan2d", "select2d", "lasso2d", "zoomIn2d", "zoomOut2d", "autoScale2d",
                               "hoverClosestCartesian", "hoverCompareCartesian", "toggleSpikelines",
                               "resetViews", "toggleHover"],
    "toImageButtonOptions": {"format": "png", "scale": 2},
}
PLOT_CONFIG_STATIC = {**PLOT_CONFIG, "displayModeBar": False}
HEAT_FLOOR = {"1D": 1.5, "5D": 3, "1M": 5, "3M": 10}   # colour range never narrower than +/- this


def _c():
    return palette()


def _alpha(hex_color, aa):
    return hex_color + aa


def _style(fig, height):
    p = _c()
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=10, b=8), paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font=dict(family=FONT_FAMILY, size=12, color=p["muted"]), hovermode="x unified",
        hoverlabel=dict(bgcolor=p["panel"], bordercolor=p["border"], font=dict(color=p["text"], family=MONO, size=12)),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, bgcolor="rgba(0,0,0,0)",
                    font=dict(color=p["muted"])),
        dragmode="zoom",
    )
    fig.update_xaxes(showgrid=False, linecolor=p["grid"], zeroline=False, showspikes=True, spikecolor=p["muted"],
                     spikethickness=1, spikedash="dot", spikemode="across", tickfont=dict(color=p["muted"]))
    fig.update_yaxes(gridcolor=p["grid"], zeroline=False, side="right", tickformat=",.2f",
                     tickfont=dict(family=MONO, color=p["muted"], size=11))
    return fig


def price_chart(df, rng, show_ma=("MA20", "MA50"), style="Candles", height=HEIGHT["lg"]):
    p = _c()
    up_c, down_c, series = p["up"], p["down"], p["series"]
    intraday = rng in ("1D", "1W")
    weekly = rng == "5Y"
    if intraday:   # show New York market time; category axis skips the overnight gaps
        idx = df.index.tz_convert("America/New_York") if df.index.tz is not None else df.index
        x = idx.strftime("%H:%M" if rng == "1D" else "%a %d %H:%M")
    else:
        x = df.index
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.78, 0.22], vertical_spacing=0.03)
    if style == "Candles":
        fig.add_trace(go.Candlestick(
            x=x, open=df["open"], high=df["high"], low=df["low"], close=df["close"], name="Price",
            increasing=dict(line=dict(color=up_c, width=1), fillcolor=up_c),
            decreasing=dict(line=dict(color=down_c, width=1), fillcolor=down_c)), row=1, col=1)
    else:
        c = up_c if df["close"].iloc[-1] >= df["close"].iloc[0] else down_c
        fig.add_trace(go.Scatter(x=x, y=df["close"], name="Close", mode="lines", line=dict(color=c, width=2),
                                 fill="tozeroy", fillcolor=_alpha(c, "1a")), row=1, col=1)
        lo, hi = df["low"].min(), df["high"].max()
        fig.update_yaxes(range=[lo - (hi - lo) * 0.05, hi + (hi - lo) * 0.05], row=1, col=1)
    for i, ma in enumerate(("MA20", "MA50", "MA200")):
        if ma in show_ma and ma in df and df[ma].notna().any():
            fig.add_trace(go.Scatter(x=x, y=df[ma], name=ma, mode="lines",
                                     line=dict(color=series[i], width=2)), row=1, col=1)
    vol_colors = [_alpha(up_c, "88") if c >= o else _alpha(down_c, "88") for o, c in zip(df["open"], df["close"])]
    fig.add_trace(go.Bar(x=x, y=df["volume"], name="Volume", marker_color=vol_colors, showlegend=False,
                         hovertemplate="%{y:,.0f}"), row=2, col=1)
    _style(fig, height)
    fig.update_layout(xaxis_rangeslider_visible=False, bargap=0.15)
    fig.update_yaxes(tickformat="~s", row=2, col=1)
    if intraday:
        fig.update_xaxes(type="category", nticks=8)
    elif not weekly:
        fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    return fig


def growth_chart(curve, height=HEIGHT["sm"]):
    """Firm vs SPY (or ticker vs benchmarks), all rebased to 100 (one shared scale)."""
    p = _c()
    fig = go.Figure()
    for i, col in enumerate(curve.columns):
        fig.add_trace(go.Scatter(x=curve.index, y=curve[col], name=col, mode="lines",
                                 line=dict(color=p["series"][i % 3], width=2), hovertemplate="%{y:.2f}"))
    fig.add_hline(y=100, line=dict(color=p["grid"], width=1, dash="dot"))
    _style(fig, height)
    fig.update_yaxes(tickformat=".0f", title=None)
    return fig


def sector_heatmap(groups, period="1D", height=430):
    """Treemap of sector (and index) ETFs coloured by % change, red -> grey -> green, midpoint 0.
    groups: {"Sectors": [row, ...], "Indices": [...]} with rows from market_pulse. Tile id = ticker."""
    from plotly.colors import sample_colorscale

    p = _c()
    key = {"1D": "chg_1d", "5D": "chg_5d", "1M": "chg_1m", "3M": "chg_3m"}[period]
    moves = [r.get(key) for rows in groups.values() for r in rows if r.get(key) is not None]
    rng = max([HEAT_FLOOR[period]] + [abs(m) for m in moves])
    fmt = lambda v: "n/a" if v is None else f"{'▲' if v > 0 else '▼' if v < 0 else ''}{v:+.2f}%"   # noqa: E731
    diverging = [[0.0, p["down"]], [0.5, p["neutral"]], [1.0, p["up"]]]
    light = p["bg"] == "#ffffff"
    # Colours are set per tile (not via a colorscale) so the root and group headers can use theme surfaces.
    root = "All sectors"
    ids, labels, parents, values, fills, fonts, text, hover = (
        [root], [""], [""], [sum(len(r) for r in groups.values())], [p["bg"]], [p["text"]], [""],
        ["<extra></extra>"])
    for group, rows in groups.items():
        ids.append(group)
        labels.append(group)
        parents.append(root)
        values.append(len(rows))
        fills.append(p["panel2"])
        fonts.append(p["muted"])
        text.append("")
        hover.append(f"<b>{group}</b><extra></extra>")
        for r in rows:
            chg = r.get(key)
            x = max(-1.0, min(1.0, (chg or 0) / rng))
            ids.append(r["ticker"])
            labels.append(r["ticker"])
            parents.append(group)
            values.append(1)
            fills.append(sample_colorscale(diverging, (x + 1) / 2, colortype="rgb")[0])
            # white text on strong fills; on pale fills (light theme) the theme's text colour
            fonts.append("#ffffff" if (not light or abs(x) > 0.45) else p["text"])
            text.append(f"{r['name']}<br><b>{fmt(chg)}</b>")
            hover.append(f"<b>{r['name']}</b> {r['ticker']}<br>{period}: {fmt(chg)}"
                         f"<br>vs 50D MA: {fmt(r.get('vs_50d'))}<extra></extra>")
    fig = go.Figure(go.Treemap(
        ids=ids, labels=labels, parents=parents, values=values, branchvalues="total", text=text,
        texttemplate="<b>%{label}</b><br>%{text}", textposition="middle center",
        textfont=dict(family=FONT_FAMILY, size=13, color=fonts),
        marker=dict(colors=fills, line=dict(color=p["bg"], width=2), pad=dict(t=22, l=3, r=3, b=3)),
        hovertemplate=hover, pathbar=dict(visible=False), tiling=dict(pad=2), sort=False,
    ))
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(family=FONT_FAMILY, color=p["muted"]),
                      hoverlabel=dict(bgcolor=p["panel"], bordercolor=p["border"],
                                      font=dict(color=p["text"], family=MONO)))
    return fig


def relative_strength_chart(rows, height=430):
    """Horizontal bars: 20-day performance vs SPY per sector, sorted, leaders green / laggards red."""
    p = _c()
    rows = sorted(rows, key=lambda r: r["rel_20d_vs_spy"])   # plotly draws the first bar at the bottom
    vals = [r["rel_20d_vs_spy"] for r in rows]
    fig = go.Figure(go.Bar(
        x=vals, y=[f"{r['name']}  {r['ticker']}" for r in rows], orientation="h",
        marker_color=[p["up"] if v >= 0 else p["down"] for v in vals], marker_line_width=0,
        text=[f"{v:+.1f}" for v in vals], textposition="outside", cliponaxis=False,
        textfont=dict(color=p["text"], size=11, family=MONO), hovertemplate="%{y}: %{x:+.2f} pts vs SPY<extra></extra>"))
    fig.add_vline(x=0, line=dict(color=p["muted"], width=1))
    _style(fig, height)
    span = max([abs(v) for v in vals] + [1]) * 1.25
    fig.update_layout(hovermode="closest", bargap=0.28, margin=dict(l=8, r=28, t=10, b=8))
    fig.update_xaxes(range=[-span, span], ticksuffix=" pts", tickformat="+.0f", showspikes=False,
                     gridcolor=p["grid"], showgrid=True)
    fig.update_yaxes(side="left", showgrid=False, tickformat=None, tickfont=dict(family=FONT_FAMILY, color=p["muted"]))
    return fig


def technical_chart(df, levels=None, height=HEIGHT["xl"], show_macd=True):
    """Price + Bollinger Bands + support/resistance, then RSI, then (optionally) MACD: panels on one shared
    x-axis, each with its own single y-scale (never two scales on one panel)."""
    p = _c()
    up_c, down_c, s = p["up"], p["down"], p["series"]
    rows = 3 if show_macd else 2
    if not show_macd:
        height = int(height * 0.8)
    fig = make_subplots(rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.035,
                        row_heights=[0.58, 0.19, 0.23] if show_macd else [0.75, 0.25])
    x = df.index
    fig.add_trace(go.Candlestick(
        x=x, open=df["open"], high=df["high"], low=df["low"], close=df["close"], name="Price",
        increasing=dict(line=dict(color=up_c, width=1), fillcolor=up_c),
        decreasing=dict(line=dict(color=down_c, width=1), fillcolor=down_c)), row=1, col=1)
    fig.add_trace(go.Scatter(x=x, y=df["bb_upper"], name="Bollinger (20, 2)", mode="lines",
                             line=dict(color=s[0], width=1), legendgroup="bb"), row=1, col=1)
    fig.add_trace(go.Scatter(x=x, y=df["bb_lower"], name="Bollinger lower", mode="lines", showlegend=False,
                             line=dict(color=s[0], width=1), fill="tonexty", fillcolor=_alpha(s[0], "14"),
                             legendgroup="bb"), row=1, col=1)
    fig.add_trace(go.Scatter(x=x, y=df["bb_mid"], name="20D average", mode="lines",
                             line=dict(color=s[0], width=1, dash="dot")), row=1, col=1)
    if "MA50" in df and df["MA50"].notna().any():
        fig.add_trace(go.Scatter(x=x, y=df["MA50"], name="MA50", mode="lines",
                                 line=dict(color=s[1], width=1.5)), row=1, col=1)
    lv = levels or {}
    for kind, color in (("support", up_c), ("resistance", down_c)):
        for lvl in lv.get(kind) or []:
            fig.add_hline(y=lvl, line=dict(color=color, width=1, dash="dash"), row=1, col=1,
                          annotation_text=f"{kind[0].upper()} {lvl:,.2f}", annotation_position="top left",
                          annotation_font=dict(color=color, size=10, family=MONO))
    fig.add_trace(go.Scatter(x=x, y=df["rsi"], name="RSI (14)", mode="lines", line=dict(color=s[2], width=1.5),
                             hovertemplate="%{y:.1f}"), row=2, col=1)
    for lvl in (30, 70):
        fig.add_hline(y=lvl, line=dict(color=p["muted"], width=1, dash="dot"), row=2, col=1)
    if show_macd:
        hist = df["hist"]
        fig.add_trace(go.Bar(x=x, y=hist, name="MACD histogram", showlegend=False,
                             marker_color=[_alpha(up_c, "99") if v >= 0 else _alpha(down_c, "99") for v in hist.fillna(0)],
                             hovertemplate="%{y:.3f}"), row=3, col=1)
        fig.add_trace(go.Scatter(x=x, y=df["macd"], name="MACD (12, 26)", mode="lines",
                                 line=dict(color=s[0], width=1.5), hovertemplate="%{y:.3f}"), row=3, col=1)
        fig.add_trace(go.Scatter(x=x, y=df["signal"], name="Signal (9)", mode="lines",
                                 line=dict(color=s[1], width=1.5), hovertemplate="%{y:.3f}"), row=3, col=1)
    _style(fig, height)
    fig.update_layout(xaxis_rangeslider_visible=False, bargap=0.2)
    fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    fig.update_yaxes(range=[0, 100], tickvals=[30, 50, 70], tickformat=".0f", row=2, col=1, title_text="RSI")
    if show_macd:
        fig.update_yaxes(tickformat=".2f", row=3, col=1, title_text="MACD")
    fig.update_yaxes(title_text="Price", row=1, col=1)
    return fig


def eps_chart(quarters, height=HEIGHT["sm"]):
    """EPS estimate vs reported per quarter (one $ scale): hollow = estimate, filled green beat / red miss."""
    p = _c()
    q = list(reversed(quarters))   # oldest first
    x = [r["date"] for r in q]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[r["eps_est"] for r in q], name="Estimate", mode="markers",
                             marker=dict(size=13, color="rgba(0,0,0,0)", line=dict(color=p["muted"], width=2)),
                             hovertemplate="$%{y:.2f}"))
    for label, beat, color in (("Reported (beat)", True, p["up"]), ("Reported (miss)", False, p["down"])):
        pts = [r for r in q if r["beat"] is beat]
        if pts:
            fig.add_trace(go.Scatter(x=[r["date"] for r in pts], y=[r["eps_actual"] for r in pts], name=label,
                                     mode="markers", marker=dict(size=10, color=color,
                                                                 symbol="triangle-up" if beat else "triangle-down"),
                                     hovertemplate="$%{y:.2f}"))
    _style(fig, height)
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=x, showspikes=False)
    fig.update_yaxes(tickprefix="$", tickformat=".2f")
    return fig


def peer_metric_chart(rows, key, label, ticker, median=None, suffix="", height=HEIGHT["sm"]):
    """One metric across the peer group, sorted; the ticker in the accent colour, peers in grey, median dotted."""
    p = _c()
    rows = sorted([r for r in rows if r.get(key) is not None], key=lambda r: r[key], reverse=True)
    fig = go.Figure(go.Bar(
        x=[r["ticker"] for r in rows], y=[r[key] for r in rows], name=label, marker_line_width=0,
        marker_color=[p["accent"] if r["ticker"] == ticker else p["bar"] for r in rows],
        text=[f"{r[key]:,.1f}{suffix}" for r in rows], textposition="outside", cliponaxis=False,
        textfont=dict(color=p["text"], size=11, family=MONO),
        hovertemplate=f"%{{x}}: %{{y:,.2f}}{suffix}<extra></extra>"))
    if median is not None:
        fig.add_hline(y=median, line=dict(color=p["muted"], width=1, dash="dot"), annotation_text="Peer median",
                      annotation_position="top right", annotation_font=dict(color=p["muted"], size=10))
    _style(fig, height)
    fig.update_layout(hovermode="closest", bargap=0.35, margin=dict(l=8, r=8, t=24, b=8))
    fig.update_xaxes(type="category", showspikes=False)
    fig.update_yaxes(tickformat=",.1f", ticksuffix=suffix)
    return fig


def ask_chart(df, spec, height=HEIGHT["md"]):
    """Chart for an 'Ask your data' answer: one series, one y-scale. Bars are coloured by sign (up/down) when the
    measure has negative values (P&L, alpha), otherwise the accent colour. Returns None for 'table'."""
    t, x, y = spec.get("type"), spec.get("x"), spec.get("y")
    if t not in ("bar", "line") or x not in df or y not in df:
        return None
    p = _c()
    d = df[[x, y]].dropna()
    xs = d[x].astype(str) if t == "bar" else d[x]
    if t == "bar":
        neg = (d[y] < 0).any()
        colors = [(p["up"] if v >= 0 else p["down"]) if neg else p["accent"] for v in d[y]]
        fig = go.Figure(go.Bar(x=xs, y=d[y], name=y, marker_color=colors, marker_line_width=0,
                               hovertemplate=f"%{{x}}: %{{y:,.4~f}}<extra>{y}</extra>"))
        fig.update_layout(bargap=0.3, hovermode="closest")
        fig.update_xaxes(type="category", showspikes=False)
    else:
        fig = go.Figure(go.Scatter(x=xs, y=d[y], name=y, mode="lines+markers", line=dict(color=p["accent"], width=2),
                                   hovertemplate="%{y:,.4~f}"))
    _style(fig, height)
    fig.update_yaxes(tickformat=",.4~f", title_text=y)
    fig.update_xaxes(title_text=x)
    if t == "bar" and (d[y] < 0).any():
        fig.add_hline(y=0, line=dict(color=p["muted"], width=1))
    return fig


def reliability_chart(levels, label, height=HEIGHT["md"]):
    """Calibration: implied probability (x) vs actual hit rate (y), both in %, one shared scale.
    Diagonal = perfect calibration; dot size = number of ideas; error bars = 90% Wilson interval."""
    p = _c()
    d = levels[levels["n"] > 0]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[40, 75], y=[40, 75], mode="lines", name="Perfect calibration",
                             line=dict(color=p["muted"], width=1, dash="dash"), hoverinfo="skip"))
    if not d.empty:
        nmax = max(d["n"].max(), 1)
        fig.add_trace(go.Scatter(
            x=d["implied_%"], y=d["hit_rate_%"], mode="markers+text", name=label,
            text=[f"{int(c)}/5" for c in d["conviction"]], textposition="middle right",
            textfont=dict(color=p["muted"], size=11, family=MONO),
            marker=dict(color=p["accent"], size=[10 + 26 * (n / nmax) ** 0.5 for n in d["n"]],
                        line=dict(color=p["panel"], width=1), opacity=0.9),
            error_y=dict(type="data", symmetric=False, array=d["hit_hi_%"] - d["hit_rate_%"],
                         arrayminus=d["hit_rate_%"] - d["hit_lo_%"], color=p["muted"], thickness=1.2, width=4),
            customdata=list(zip(d["conviction"], d["n"], d["hit_lo_%"], d["hit_hi_%"])),
            hovertemplate=("Conviction %{customdata[0]}/5 · n=%{customdata[1]}<br>Implied %{x:.0f}% · actual "
                           "%{y:.0f}%<br>90% range %{customdata[2]:.0f}–%{customdata[3]:.0f}%<extra></extra>")))
    _style(fig, height)
    fig.update_layout(hovermode="closest", margin=dict(l=8, r=8, t=28, b=8))
    fig.update_xaxes(title_text="Implied probability of beating SPY (%)", range=[40, 75], ticksuffix="%",
                     showspikes=False, showgrid=True, gridcolor=p["grid"])
    fig.update_yaxes(title_text="Actual hit rate (%)", range=[0, 100], ticksuffix="%", tickformat=".0f")
    return fig


MIN_BAR_N = 5   # conviction_bars hides bars built from fewer ideas (a 1-idea 100% bar misleads)


def conviction_bars(by_source, height=HEIGHT["sm"]):
    """Hit rate by conviction level (x), one bar per source (grouped), one % scale; 50% coin-flip line dotted.
    by_source = {label: levels DataFrame}. Colours stay fixed per source even when one has no bars."""
    p = _c()
    colours = p["series"] + [p["bar"]]
    fig = go.Figure()
    for i, (label, lv) in enumerate(by_source.items()):
        d = lv[lv["n"] >= MIN_BAR_N]
        if d.empty:
            continue
        fig.add_trace(go.Bar(x=[f"{int(c)}/5" for c in d["conviction"]], y=d["hit_rate_%"], name=label,
                             marker_color=colours[i % len(colours)], marker_line_width=0,
                             customdata=d["n"], hovertemplate=f"{label}: %{{y:.0f}}% (n=%{{customdata}})<extra></extra>"))
    fig.add_hline(y=50, line=dict(color=p["muted"], width=1, dash="dot"))
    _style(fig, height)
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.06, hovermode="x unified", showlegend=True)
    fig.update_xaxes(type="category", showspikes=False, title_text="Conviction",
                     categoryorder="array", categoryarray=[f"{c}/5" for c in range(1, 6)])
    fig.update_yaxes(range=[0, 100], ticksuffix="%", tickformat=".0f", title_text="Hit rate")
    return fig


def cost_quality_scatter(board, height=HEIGHT["md"]):
    """Model lab: cost per idea (x, US$, log scale) vs quality score (y, 0-100), one labelled point per contestant,
    coloured by agent (legend). Up and to the left is better."""
    p = _c()
    d = board.dropna(subset=["quality"]).copy()
    d["cost_per_idea"] = d["cost_per_idea"].fillna(d["cost"]).clip(lower=1e-6)
    colours = dict(zip(["research", "analyst", "debate"], p["series"]))
    fig = go.Figure()
    for agent, g in d.groupby("agent"):
        fig.add_trace(go.Scatter(
            x=g["cost_per_idea"], y=g["quality"], mode="markers+text", name=agent.title(), text=g["contestant"],
            textposition=["top center" if i % 2 == 0 else "bottom center" for i in range(len(g))],
            textfont=dict(color=p["text"], size=11),
            marker=dict(size=14, color=colours.get(agent, p["bar"]), line=dict(color=p["panel"], width=1)),
            customdata=list(zip(g["n"], g["fact_check_%"].fillna(-1), g["format_%"].fillna(-1))),
            hovertemplate=("%{text}<br>Quality %{y:.1f} · cost/idea $%{x:.4f}<br>"
                           "fact check %{customdata[1]:.0f}% · format %{customdata[2]:.0f}% · n=%{customdata[0]}"
                           "<extra></extra>")))
    _style(fig, height)
    fig.update_layout(hovermode="closest", margin=dict(l=8, r=8, t=28, b=8), showlegend=True)
    import math
    lo = math.floor(math.log10(d["cost_per_idea"].min())) if not d.empty else -4
    hi = math.ceil(math.log10(d["cost_per_idea"].max())) if not d.empty else -1
    ticks = [10 ** k for k in range(lo, max(hi, lo + 1) + 1)]
    fig.update_xaxes(type="log", title_text="Cost per idea (US$, log scale)", showspikes=False, showgrid=True,
                     gridcolor=p["grid"], tickvals=ticks,
                     ticktext=[f"${t:.{max(0, -k)}f}" for k, t in zip(range(lo, lo + len(ticks)), ticks)],
                     range=[lo - 0.15, max(hi, lo + 1) + 0.15])
    fig.update_yaxes(title_text="Quality score", range=[0, 115], tickvals=[0, 20, 40, 60, 80, 100], tickformat=".0f")
    return fig


def pick_fit_chart(ranked, pick=None, bar=0.6, top=10, height=HEIGHT["sm"]):
    """Daily pick: how well the best-fitting stocks fit the playbook (0-100%), best at the top. One series, one scale.
    The pick in the accent colour, other eligible stocks in grey, stocks that were skipped faded; dashed line = the bar."""
    p = _c()
    d = [r for r in ranked if not r.get("error")][:top][::-1]
    if not d:
        return None
    colours = [p["accent"] if r["ticker"] == pick else (p["bar"] if r.get("eligible") or r["score"] >= bar
                                                         else _alpha(p["bar"], "66")) for r in d]
    why = [("today's pick" if r["ticker"] == pick else (r.get("why_not") or "eligible")) for r in d]
    fig = go.Figure(go.Bar(
        y=[r["ticker"] for r in d], x=[r["score"] * 100 for r in d], orientation="h", marker_color=colours,
        marker_line_width=0, text=[f"{r['n_matched']}/{r['n_checked']}" for r in d], textposition="inside",
        insidetextanchor="end", constraintext="none",
        textfont=dict(family=FONT_FAMILY, size=12, color=["#ffffff" if r["ticker"] == pick else p["text"] for r in d]),
        customdata=why,
        hovertemplate="%{y}: %{x:.0f}% fit · %{text} patterns<br>%{customdata}<extra></extra>", name="Fit"))
    fig.add_vline(x=bar * 100, line=dict(color=p["muted"], width=1, dash="dash"), layer="below")
    fig.add_annotation(x=bar * 100, y=1, yref="paper", yanchor="bottom", xanchor="center", showarrow=False,
                       text=f"minimum fit {bar:.0%}", font=dict(color=p["muted"], size=11))   # above the bars
    _style(fig, height)
    fig.update_layout(hovermode="closest", bargap=0.3, margin=dict(l=8, r=12, t=26, b=8))
    fig.update_xaxes(range=[0, 101], tickvals=[0, 50, 100], ticktext=["0%", "50%", "100%"], showspikes=False,
                     showgrid=False, title_text="fit score")
    fig.update_yaxes(side="left", type="category", showgrid=False, tickfont=dict(family=MONO, size=12, color=p["text"]))
    return fig


def pattern_strength_chart(patterns, n_docs, height=HEIGHT["sm"]):
    """Playbook: how many of your documents describe each pattern (one series, one count scale)."""
    p = _c()
    d = sorted(patterns, key=lambda x: (x["weight"], x["label"]))
    fig = go.Figure(go.Bar(
        y=[x["label"] for x in d], x=[x["weight"] for x in d], orientation="h", name="Documents",
        marker_color=[p["accent"] if x.get("enabled", True) else _alpha(p["bar"], "66") for x in d], marker_line_width=0,
        text=[f"{x['weight']} of {n_docs}" for x in d], textposition="outside", cliponaxis=False,
        textfont=dict(family=FONT_FAMILY, size=12, color=p["muted"]),
        hovertemplate="%{y}: %{x} of " + str(n_docs) + " documents<extra></extra>"))
    _style(fig, height)
    fig.update_layout(hovermode="closest", bargap=0.35, margin=dict(l=8, r=16, t=8, b=8))
    fig.update_xaxes(range=[0, max(n_docs, 1) + 0.8], dtick=1, showspikes=False, showgrid=False,
                     title_text="documents that describe it")
    fig.update_yaxes(side="left", type="category", showgrid=False, tickfont=dict(family=FONT_FAMILY, size=12, color=p["text"]))
    return fig


def financials_chart(fin, height=HEIGHT["sm"]):
    """Revenue and net income per fiscal year (same $ scale, grouped bars)."""
    p = _c()
    fig = go.Figure()
    for i, (col, label) in enumerate((("revenue", "Revenue"), ("net_income", "Net income"))):
        if col in fin:
            fig.add_trace(go.Bar(x=fin.index, y=fin[col] / 1e9, name=label, marker_color=p["series"][i],
                                 marker_line_width=0, hovertemplate="$%{y:,.2f}B"))
    _style(fig, height)
    fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08, hovermode="x unified")
    fig.update_yaxes(tickprefix="$", ticksuffix="B", tickformat=",.0f")
    fig.update_xaxes(type="category", showspikes=False)
    return fig


def margins_chart(fin, height=HEIGHT["sm"]):
    """Gross / operating / net margin % per year (one % scale)."""
    p = _c()
    m = pd.DataFrame(index=fin.index)
    for col, label in (("gross_profit", "Gross"), ("operating_income", "Operating"), ("net_income", "Net")):
        if col in fin and "revenue" in fin:
            m[label] = fin[col] / fin["revenue"] * 100
    fig = go.Figure()
    for i, col in enumerate(m.columns):
        fig.add_trace(go.Scatter(x=m.index, y=m[col], name=f"{col} margin", mode="lines+markers",
                                 line=dict(color=p["series"][i], width=2), marker=dict(size=8),
                                 hovertemplate="%{y:.1f}%"))
    _style(fig, height)
    fig.update_yaxes(ticksuffix="%", tickformat=".0f")
    fig.update_xaxes(type="category", showspikes=False)
    return fig
