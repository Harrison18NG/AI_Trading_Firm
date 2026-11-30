"""Daily pick: score a stock universe against the playbook and choose ONE ticker for today.

  values(data)            the numbers each signal needs, from analyst.gather() (stock metrics, fundamentals,
                          peers, earnings, technicals, ownership). None = no data for that signal.
  check(pattern, value)   True / False / None (no data). Pure.
  score(data, patterns)   matched / missed / no-data per pattern, and score = matched weight / checked weight.
  choose(scored, ...)     the eligible ticker with the highest score; ties -> more matches -> ticker name.
                          Not eligible: earnings within EARNINGS_GUARD trading days, too little data, picked in
                          the last COOLDOWN_DAYS days, or a score below MIN_SCORE (then: no pick today).

Code computes every fact here; the AI only writes the analysis afterwards (services.run_daily_pick).
Nothing here sends, approves or trades.
"""
import math
import re

MIN_SCORE = 0.6          # a pick must fit at least 60% of the (checked) playbook weight
MIN_COVERAGE = 0.5       # and have data for at least half of the playbook weight
EARNINGS_GUARD = 3       # trading days: no new pick right before earnings (the firm's earnings rule)
COOLDOWN_DAYS = 5        # don't pick the same ticker again within this many days
TELEGRAM_LIMIT = 4096     # characters per Telegram message (Bot API sendMessage)
QUOTES_IN_MESSAGE = 3     # Telegram: quotes under the 3 strongest reasons only, the rest are one line each
ETFS = {"SPY", "QQQ", "IWM", "DIA", "SOXL", "TQQQ", "SQQQ", "VTI", "VOO", "XLK", "XLF", "XLE", "XLV", "XLY",
        "XLP", "XLI", "XLU", "XLB", "XLRE", "XLC", "SMH", "SOXX", "ARKK", "GLD", "SLV", "TLT", "DRAM"}


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) or math.isinf(v) else v


def values(data):
    """{signal id: value} for one ticker. Every value is a plain number or bool, or None when the data is missing."""
    s = data.get("stock") or {}
    prof = ((data.get("fundamentals") or {}).get("profile")) or {}
    pack = data.get("research") or {}
    tech = pack.get("technicals") or {}
    earn = pack.get("earnings") or {}
    own = pack.get("ownership") or {}
    peers = (pack.get("peers") or {}).get("table") or {}
    me = next((r for r in peers.get("rows", []) if r.get("ticker") == data.get("ticker")), {})
    med = peers.get("median") or {}

    def pct(x):   # Yahoo fractions (0.22) -> percent (22.0)
        v = _num(x)
        return None if v is None else v * 100

    rs = ((tech.get("rs_gap") or {}).get("3M") or {}).get("SPY")
    revs = [r for r in (earn.get("revisions") or []) if r.get("period") in ("0y", "+1y")]
    up = sum(_num(r.get("upLast30days")) or 0 for r in revs)
    down = sum(_num(r.get("downLast30days")) or 0 for r in revs)
    ins = (own.get("insider_summary") or {})
    my_op, med_op = _num(me.get("op_margin")), _num(med.get("op_margin"))
    my_pe, med_pe = _num(me.get("pe_fwd")), _num(med.get("pe_fwd"))
    cross = tech.get("macd_cross")
    rating = str(prof.get("analyst_rating") or "").lower().replace(" ", "_")
    return {
        "above_200d": _num(s.get("vs_200d_ma_%")),
        "outperform_spy_3m": _num(rs),
        "momentum_6m": _num(s.get("ret_6m_%")),
        "near_52w_high": _num(s.get("from_52w_high_%")),
        "pullback_50d": _num(s.get("vs_50d_ma_%")),
        "rsi_reset": _num(tech.get("rsi")),
        "macd_cross": None if cross is None else bool(cross == 1 and (_num(tech.get("macd_cross_days_ago")) or 99) <= 10),
        "earnings_beats": _num(earn.get("beat_rate")),
        "revisions_up": (up > down) if revs else None,
        "revenue_growth": pct(prof.get("revenue_growth")),
        "high_roe": pct(prof.get("roe")),
        "margins_vs_peers": (my_op >= med_op) if my_op is not None and med_op is not None else None,
        "pe_below_peers": (0 < my_pe < med_pe) if my_pe is not None and med_pe is not None else None,
        "low_debt": _num(prof.get("debt_to_equity")),
        "insider_buying": ((_num(ins.get("net_value")) or 0) > 0) if ins else None,
        "analyst_buy": (rating in ("buy", "strong_buy")) if rating else None,
        "moderate_vol": _num(s.get("vol_1y_ann_%")),
    }


def check(pattern, value):
    """True if `value` meets the pattern's rule, False if not, None when there is no data. Pure."""
    if value is None:
        return None
    op, t = pattern["op"], pattern["threshold"]
    if pattern.get("id") == "low_debt" and float(value) <= 0:
        return False   # negative debt-to-equity = negative book equity: the most indebted companies, never "low debt"
    if op == "true":
        return bool(value) is True
    v = float(value)
    if op == "gt":
        return v > t
    if op == "ge":
        return v >= t
    if op == "lt":
        return v < t
    if op == "le":
        return v <= t
    if op == "between":
        lo, hi = t
        return lo <= v <= hi
    raise ValueError(f"unknown op {op!r}")


def show_value(pattern_id, value):
    """The value as a person would say it ("+4.2%", "yes", "31.0"), for the 'why it fits' table."""
    if value is None:
        return "no data"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if pattern_id == "low_debt" and value <= 0:
        return f"{value:.0f}% (negative equity)"
    if pattern_id in ("rsi_reset",):
        return f"{value:.1f}"
    if pattern_id in ("earnings_beats", "revenue_growth", "high_roe", "low_debt", "moderate_vol"):
        return f"{value:.1f}%"
    if pattern_id == "outperform_spy_3m":
        return f"{value:+.1f} pts"
    return f"{value:+.1f}%"


def score(data, patterns):
    """One ticker against the enabled patterns. score = matched weight / checked weight (0..1);
    coverage = checked weight / total weight. Pure."""
    vals = values(data)
    rows, total = [], 0
    for p in patterns:
        v = vals.get(p["id"])
        ok = check(p, v)
        total += p["weight"]
        rows.append({"id": p["id"], "label": p["label"], "rule": p["rule"], "weight": p["weight"], "value": v,
                     "shown": show_value(p["id"], v), "matched": ok, "sources": p["sources"]})
    checked = sum(r["weight"] for r in rows if r["matched"] is not None)
    matched = sum(r["weight"] for r in rows if r["matched"])
    return {"ticker": data.get("ticker"), "score": (matched / checked) if checked else 0.0,
            "coverage": (checked / total) if total else 0.0, "n_matched": sum(1 for r in rows if r["matched"]),
            "n_checked": sum(1 for r in rows if r["matched"] is not None), "rows": rows}


def earnings_soon(data, days=EARNINGS_GUARD):
    e = ((data.get("research") or {}).get("earnings")) or {}
    td = e.get("trading_days_until")
    return td is not None and 0 <= td <= days


def choose(scored, recent=(), min_score=MIN_SCORE, min_coverage=MIN_COVERAGE):
    """(pick or None, ranked list). Each ranked entry gets 'eligible' and, if not, 'why_not'. Pure.
    scored: dicts from score() plus 'earnings_soon' (bool). recent: tickers picked in the cooldown window."""
    ranked = sorted(scored, key=lambda s: (-s["score"], -s["n_matched"], s["ticker"]))
    pick = None
    for s in ranked:
        why = None
        if s.get("error"):
            why = "data unavailable"
        elif s.get("earnings_soon"):
            why = f"earnings within {EARNINGS_GUARD} trading days"
        elif s["coverage"] < min_coverage:
            why = "too little data"
        elif s["ticker"] in recent:
            why = f"picked in the last {COOLDOWN_DAYS} days"
        elif s["score"] < min_score:
            why = f"fit below {min_score:.0%}"
        s["eligible"], s["why_not"] = why is None, why
        if why is None and pick is None:
            pick = s
    return pick, ranked


# --------------------------------------------------------------------------
# The message (pure): Telegram (HTML subset, <= 4096 chars), email (designed HTML + plain text), full note (Markdown)
# --------------------------------------------------------------------------
def _fit_telegram(lines):
    """Never over Telegram's limit, and never cut inside an HTML tag or entity (Telegram rejects that):
    drop the quotes first, then whole lines from the end."""
    text = "\n".join(lines)
    if len(text) <= TELEGRAM_LIMIT:
        return text
    lines = [x for x in lines if not x.startswith("    <i>“")]
    while len("\n".join(lines)) > TELEGRAM_LIMIT - 2 and len(lines) > 1:
        lines.pop(-2 if len(lines) > 2 else -1)   # keep the disclaimer (last line) as long as possible
    return "\n".join(lines)


DISCLAIMER = ("Paper trading with simulated money. Education only, not financial advice. "
              "Nothing trades until you approve it in the app.")


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _short(s, n):
    """At most n characters, cut at a word boundary (never mid-word)."""
    s = " ".join(str(s).split())
    if len(s) <= n:
        return s
    words = s[:n - 1].rsplit(" ", 1)[0].rstrip(",;:·- ").split(" ")
    while len(words) > 1 and words[-1].lower() in _DANGLING:   # never end on "the", "of", "with" ...
        words.pop()
    cut = " ".join(words).rstrip(",;:·- ")
    return (cut or s[:n - 1]) + "…"


_DANGLING = {"the", "a", "an", "of", "to", "and", "or", "with", "in", "on", "for", "at", "by", "from", "its", "their",
             "is", "are", "be", "that", "as"}


def excerpt(pattern_id, quote, n=120):
    """The part of a quote that is about this pattern: the clause that names the signal (a long sentence often
    covers two ideas), trimmed at a word boundary. Always taken from the quote itself, never from another reason."""
    from agents import playbook as pbk

    q = " ".join(str(quote).split())
    if len(q) <= n:
        return q
    sig = pbk.BY_ID.get(pattern_id)
    if sig:
        parts = [x.strip() for x in re.split(r";|:|, and |, while |, so ", q) if x.strip()]
        hit = next((x for x in parts if pbk.mentions(sig, x)), None)
        if hit:
            return ("" if q.startswith(hit) else "…") + _short(hit, n)
    return _short(q, n)


def md_to_html(md):
    """A small Markdown subset (##/### headings, - lists, **bold**, *italic*, paragraphs) as email-safe HTML."""
    html, in_list = [], False
    for raw in str(md or "").splitlines():
        line = raw.rstrip()
        inline = _esc(line.lstrip("-* ").strip() if line.lstrip().startswith(("- ", "* ")) else line.strip())
        inline = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", inline)
        inline = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", inline)
        if line.lstrip().startswith(("- ", "* ")):
            if not in_list:
                html.append('<ul style="margin:6px 0 12px 18px;padding:0">')
                in_list = True
            html.append(f'<li style="margin:3px 0">{inline}</li>')
            continue
        if in_list:
            html.append("</ul>")
            in_list = False
        if line.startswith("#"):
            text = _esc(line.lstrip("#").strip())
            html.append(f'<h3 style="font-size:15px;margin:18px 0 6px;color:#14171c">{text}</h3>')
        elif line.strip().startswith(">"):
            html.append(f'<p style="color:#875a00;margin:8px 0">{_esc(line.strip().lstrip("> "))}</p>')
        elif line.strip():
            html.append(f'<p style="margin:6px 0;line-height:1.5">{inline}</p>')
    if in_list:
        html.append("</ul>")
    return "\n".join(html)


STYLES = ("full", "short")   # the Telegram message: every reason with its quote, or the top 3 reasons only


def compose(result, style="full"):
    """result: the dict services.run_daily_pick builds. style: "full" (every matched reason with the quote from your
    research) or "short" (top 3 reasons, no quotes). Returns {date, ticker, subject, telegram, plain, html, note_md};
    the email and the note are always complete."""
    date, pick = result["date"], result.get("pick")
    near = [r for r in result.get("ranked", []) if not pick or r["ticker"] != pick["ticker"]][:4]
    docs = (result.get("playbook") or {}).get("docs") or []
    research = "the SAMPLE research notes" if docs and all(d.get("sample") for d in docs) else "your research"
    if result.get("skip_reason"):
        reason = result["skip_reason"]
        subject = f"Daily pick {date}: no new trading day"
        tg = f"🗓 <b>Daily pick · {_esc(date)}</b>\n{_esc(reason)} No new pick today.\n\n<i>{_esc(DISCLAIMER)}</i>"
        return {"date": date, "ticker": None, "subject": subject, "telegram": tg, "plain": f"{subject}\n\n{reason}\n",
                "html": _email_html(result, None, []), "note_md": f"# {subject}\n\n{reason}\n"}
    if not pick:
        best = near[0] if near else None
        subject = f"Daily pick {date}: no stock fits your research today"
        reason = (f"The closest was {best['ticker']} at {best['score']:.0%} fit ({best.get('why_not') or 'below the bar'})."
                  if best else "No stock had enough data.")
        tg = (f"🗓 <b>Daily pick · {_esc(date)}</b>\nNo stock fits your research playbook well enough today "
              f"(the bar is {MIN_SCORE:.0%}). {_esc(reason)}\n\n<i>{_esc(DISCLAIMER)}</i>")
        plain = f"{subject}\n\n{reason}\n\n{DISCLAIMER}\n"
        html = _email_html(result, None, near)
        return {"date": date, "ticker": None, "subject": subject, "telegram": tg, "plain": plain, "html": html,
                "note_md": f"# {subject}\n\n{reason}\n"}

    t, prop, verdict = pick["ticker"], result.get("proposal") or {}, result.get("verdict") or {}
    matched = [r for r in pick["rows"] if r["matched"]]
    missed = [r for r in pick["rows"] if r["matched"] is False]
    subject = f"Daily pick {date}: {t} fits {pick['n_matched']} of {pick['n_checked']} patterns from your research"
    lines = [f"📈 <b>Daily pick · {_esc(t)}</b> · {_esc(date)}",
             f"Fits <b>{pick['n_matched']} of {pick['n_checked']}</b> patterns from {research}", ""]
    shown_rows = matched if style != "short" else sorted(matched, key=lambda r: -r["weight"])[:3]
    quoted, n_quotes = set(), 0
    for r in shown_rows:
        s = next((x for x in r["sources"] if x["quote"] not in quoted), r["sources"][0])
        repeat = s["quote"] in quoted
        quoted.add(s["quote"])
        lines.append(f"✅ <b>{_esc(r['label'])}</b>: {_esc(r['shown'])}")
        if style != "short" and not repeat and n_quotes < QUOTES_IN_MESSAGE:   # the strongest reasons get a quote
            n_quotes += 1
            lines.append(f"    <i>“{_esc(excerpt(r['id'], s['quote'], 110))}”</i> ({_esc(_short(s['title'], 30))})")
    if style == "short" and len(matched) > len(shown_rows):
        lines.append(f"…and {len(matched) - len(shown_rows)} more")
    if missed and style != "short":
        lines += ["", "Not matched: " + ", ".join(f"{_esc(r['label'])} ({_esc(r['shown'])})" for r in missed)]
    view = verdict.get("view") or {"BUY": "Bullish", "SELL": "Bearish"}.get(prop.get("action"), "Neutral")
    act = prop.get("action")
    lines += ["", (f"🧠 <b>Analyst proposes {_esc(act)}</b>" if act in ("BUY", "SELL") else "🧠 <b>Analyst: no trade</b>")
              + f" · conviction {prop.get('conviction', '?')}/5"]
    if prop.get("thesis"):
        lines.append(f"{_esc(_short(prop['thesis'], 400))}")
    if prop.get("risks") and style != "short":
        lines.append(f"⚠️ Risks: {_esc(_short(prop['risks'], 300))}")
    if near:
        lines += ["", "Runners-up: " + ", ".join(f"{_esc(r['ticker'])} {r['score']:.0%}" for r in near)]
    lines += ["", f"📄 Full analysis attached. {'An idea is waiting in Approvals.' if result.get('idea_id') else ''}".strip(),
              f"<i>{_esc(DISCLAIMER)}</i>"]
    tg = _fit_telegram(lines)
    note_md = (f"# Daily pick {date}: {t}\n\n**Fit:** {pick['n_matched']} of {pick['n_checked']} playbook patterns "
               f"({pick['score']:.0%})\n\n## Why it fits your research\n"
               + "\n".join(f"- {'✓' if r['matched'] else ('✗' if r['matched'] is False else '?')} **{r['label']}** "
                           f"({r['rule']}): {r['shown']}. Source: *{r['sources'][0]['title']}*, "
                           f"\"{r['sources'][0]['quote']}\"" for r in pick["rows"])
               + f"\n\n## The analysis\n\n{result.get('note') or ''}\n\n---\n{DISCLAIMER}\n")
    plain = (f"{subject}\n\n" + "\n".join(f"[{'x' if r['matched'] else ' '}] {r['label']}: {r['shown']}"
                                         for r in pick["rows"]) +
             f"\n\nAnalyst: {view}, conviction {prop.get('conviction', '?')}/5, "
             f"{prop.get('action', 'NONE')}\n{prop.get('thesis', '')}\n\n{DISCLAIMER}\n")
    return {"date": date, "ticker": t, "subject": subject, "telegram": tg, "plain": plain,
            "html": _email_html(result, pick, near), "note_md": note_md}


def _email_html(result, pick, near):
    """A designed, email-client-safe HTML email (inline styles, tables, no scripts, no remote images)."""
    date = _esc(result["date"])
    green, red, ink, muted, line, accent = "#0a7d1e", "#c23434", "#14171c", "#5a636e", "#e3e6ea", "#1a62bd"
    head = (f'<div style="background:#0f1216;color:#e6e8eb;padding:18px 22px;border-radius:12px 12px 0 0">'
            f'<div style="font-size:12px;letter-spacing:.08em;color:#9aa3ad">AI TRADING FIRM · DAILY PICK · {date}</div>')
    if not pick:
        body = (head + '<div style="font-size:22px;font-weight:700;margin-top:6px">No pick today</div></div>'
                f'<div style="padding:18px 22px;border:1px solid {line};border-top:0;border-radius:0 0 12px 12px">'
                + (f'<p>{_esc(result["skip_reason"])}</p>' if result.get("skip_reason") else
                   f'<p>No stock fits your research playbook well enough today (the bar is {MIN_SCORE:.0%}).</p>')
                + _near_html(near, muted, line) + _foot(muted) + "</div>")
        return _wrap(body)
    prop = result.get("proposal") or {}
    pct = int(round(pick["score"] * 100))
    bar = (f'<div style="background:#262b33;border-radius:99px;height:8px;margin-top:10px">'
           f'<div style="background:#0aac23;width:{pct}%;height:8px;border-radius:99px"></div></div>')
    head += (f'<div style="font-size:30px;font-weight:800;margin-top:6px;letter-spacing:-.01em">{_esc(pick["ticker"])}</div>'
             f'<div style="color:#c9ced6;margin-top:2px">Fits <b style="color:#fff">{pick["n_matched"]} of '
             f'{pick["n_checked"]}</b> patterns from your research · {pct}% weighted fit</div>{bar}</div>')
    rows = []
    matched_rows = sorted((r for r in pick["rows"] if r["matched"]), key=lambda r: (-r["weight"], r["label"]))
    misses = [r for r in pick["rows"] if not r["matched"]]

    def badge(ch, bg, fg):
        return (f'<span style="display:inline-block;width:20px;height:20px;line-height:20px;border-radius:50%;'
                f'background:{bg};color:{fg};text-align:center;font-weight:800;font-size:12px;'
                f'font-family:Arial,sans-serif">{ch}</span>')

    for r in matched_rows:
        src = r["sources"][0]
        more = f" + {len(r['sources']) - 1} more" if len(r["sources"]) > 1 else ""
        rows.append(
            f'<tr><td style="padding:10px 6px;border-bottom:1px solid {line};width:24px;vertical-align:top">'
            f'{badge("&#10003;", "#e3f2e6", green)}</td><td style="padding:10px 6px;border-bottom:1px solid {line}">'
            f'<b>{_esc(r["label"])}</b><br><span style="color:{muted};font-size:13px">{_esc(r["rule"])}</span><br>'
            f'<span style="color:#3a4049;font-size:14px;line-height:1.5"><i>“{_esc(src["quote"])}”</i></span><br>'
            f'<span style="color:{muted};font-size:13px">From {_esc(src["title"])}{more}</span></td>'
            f'<td style="padding:10px 6px;border-bottom:1px solid {line};text-align:right;white-space:nowrap;'
            f'font-family:Consolas,monospace;vertical-align:top">{_esc(r["shown"])}</td></tr>')
    miss_html = ""
    if misses:
        chips = "".join(
            f'<span style="display:inline-block;margin:6px 6px 0 0;padding:2px 10px 2px 4px;border:1px solid {line};'
            f'border-radius:99px;font-size:13px">{badge("&#10005;", "#fbe9e9", red) if r["matched"] is False else "? "} '
            f'{_esc(r["label"])} · {_esc(r["shown"])}</span>' for r in misses)
        miss_html = (f'<div style="margin-top:12px;padding:10px 12px;background:#f6f7f9;border-radius:10px">'
                     f'<b>Not matched ({len(misses)})</b><br>{chips}</div>')
    action = prop.get("action")
    pill = lambda t, c: (f'<span style="display:inline-block;border:1px solid {c};color:{c};border-radius:99px;'   # noqa: E731
                         f'padding:2px 10px;font-size:12px;margin-right:6px">{_esc(t)}</span>')
    analyst = (f'<h3 style="font-size:15px;margin:22px 0 6px;color:{ink}">The analyst\'s view</h3>'
               + pill(f"Conviction {prop.get('conviction', '?')}/5", accent)
               + pill(f"Proposes {action}" if action in ("BUY", "SELL") else "No trade", green if action == "BUY" else muted)
               + (f'<p style="margin:10px 0;line-height:1.5">{_esc(prop["thesis"])}</p>' if prop.get("thesis") else "")
               + (f'<p style="margin:6px 0;color:{red}">Risks: {_esc(prop["risks"])}</p>' if prop.get("risks") else ""))
    approve = (f'<p style="background:#eef4fd;border-radius:8px;padding:10px 12px;margin:14px 0">An idea for '
               f'{_esc(pick["ticker"])} is waiting in <b>Approvals</b>. Nothing trades until you approve it.</p>'
               if result.get("idea_id") else "")
    pull = ""
    if matched_rows:
        top = matched_rows[0]
        pull = (f'<div style="margin:0 0 14px;padding:12px 14px;border-radius:10px;background:#eef7f0;'
                f'border:1px solid #cfe8d5;font-style:italic;font-size:15px;line-height:1.5">'
                f'“{_esc(excerpt(top["id"], top["sources"][0]["quote"], 160))}”<br><span style="font-style:normal;'
                f'font-size:13px;color:{muted}">{_esc(top["sources"][0]["title"].split(":")[0])} · your research</span></div>')
    body = (head + f'<div style="padding:18px 22px;border:1px solid {line};border-top:0;border-radius:0 0 12px 12px">' + pull
            + f'<h3 style="font-size:15px;margin:4px 0 6px;color:{ink}">Why it fits your research</h3>'
            f'<table style="width:100%;border-collapse:collapse;font-size:14px">{"".join(rows)}</table>{miss_html}'
            + analyst + approve + _near_html(near, muted, line)
            + f'<h3 style="font-size:15px;margin:22px 0 6px;color:{ink}">The full analysis</h3>'
            + md_to_html(result.get("note")) + _foot(muted) + "</div>")
    return _wrap(body)


def _near_html(near, muted, line):
    if not near:
        return ""
    cells = "".join(f'<td style="padding:8px;border:1px solid {line};text-align:center"><b>{_esc(r["ticker"])}</b><br>'
                    f'<span style="color:{muted};font-size:12px">{r["score"]:.0%} fit</span></td>' for r in near)
    return (f'<h3 style="font-size:15px;margin:22px 0 6px">Runners-up</h3><table style="border-collapse:separate;'
            f'border-spacing:6px 0;margin-left:-6px"><tr>{cells}</tr></table>')


def _foot(muted):
    return f'<p style="color:{muted};font-size:12px;margin-top:22px;border-top:1px solid #e3e6ea;padding-top:10px">{_esc(DISCLAIMER)}</p>'


def _wrap(body):
    return ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,'
            'initial-scale=1"></head><body style="margin:0;background:#f6f7f9;padding:20px 10px;font-family:'
            '-apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#14171c;font-size:14px">'
            f'<div style="max-width:640px;margin:0 auto;background:#fff;border-radius:12px">{body}</div></body></html>')


def universe(watchlist, peers_map, extra=None, limit=40):
    """Stocks to screen: the watchlist plus the companies in peers.json (US stocks, no ETFs), at most `limit`."""
    out = []
    for t in list(extra or []) + list(watchlist) + list(peers_map or {}):
        t = str(t).upper().strip()
        if t and t not in ETFS and t not in out and "-" not in t:
            out.append(t)
    return out[:limit]
