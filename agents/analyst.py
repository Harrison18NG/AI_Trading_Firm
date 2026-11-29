"""Analyst agent: a deep dive on any one ticker, in three steps like FinRobot's
Data -> Concept -> Thesis chain.

  1. DATA      (code)   1 year of prices vs SPY, fundamentals, peers, earnings, technicals, ownership,
                        market regime and recent headlines -> a compact fact sheet
  2. INTERPRET (Claude) read the fact sheet and list what it means, with numbers
  3. THESIS    (Claude) write the research note and, if warranted, a trade proposal

Splitting it up keeps each step checkable: you can see the facts, then the reading
of the facts, then the conclusion. Fundamentals (valuation, margins, growth, annual
income statement) come from Yahoo Finance via yfinance when available. You can also
paste extra context (e.g. notes from an earnings call) and the analyst will use it.
"""
import json
import re
from datetime import datetime, timedelta, timezone

import pandas as pd

import company_data
import config
import market_data
import market_pulse
import research_data

ANALYST_MODEL = config.RESEARCH_MODEL
EARNINGS_RULE_DAYS = 3   # earnings within this many trading days -> say so and lower conviction by 1


# --------------------------------------------------------------------------
# Step 1: DATA
# --------------------------------------------------------------------------
def _stats(close):
    c = close.reset_index(drop=True)
    rets = c.pct_change()

    def ret(n):
        return round(float(c.iloc[-1] / c.iloc[-n - 1] - 1) * 100, 2) if len(c) > n else None

    def ma(n):
        return round(float(c.iloc[-1] / c.tail(n).mean() - 1) * 100, 2) if len(c) >= n else None

    return {
        "last_close": round(float(c.iloc[-1]), 2),
        "ret_1m_%": ret(21), "ret_3m_%": ret(63), "ret_6m_%": ret(126), "ret_1y_%": ret(min(252, len(c) - 1)),
        "vol_1m_ann_%": round(float(rets.tail(21).std() * 252 ** 0.5) * 100, 1),
        "vol_1y_ann_%": round(float(rets.std() * 252 ** 0.5) * 100, 1),
        "vs_50d_ma_%": ma(50), "vs_200d_ma_%": ma(200),
        "from_52w_high_%": round(float(c.iloc[-1] / c.tail(252).max() - 1) * 100, 2),
        "from_52w_low_%": round(float(c.iloc[-1] / c.tail(252).min() - 1) * 100, 2),
        "max_drawdown_1y_%": round(float((c / c.cummax() - 1).min()) * 100, 2),
    }


def gather(ticker, mock=False):
    ticker = ticker.upper().strip()
    if mock:
        bars = market_data.mock_bars([ticker, "SPY"], periods=260)
        news = [{"time": "mock", "tickers": [ticker], "headline": f"{ticker} announces new product line (MOCK)"},
                {"time": "mock", "tickers": [ticker], "headline": f"Analyst downgrades {ticker} on valuation (MOCK)"}]
    else:
        bars = market_data.fetch_bars([ticker, "SPY"], lookback_days=380)
        news = _news_for(ticker)
    closes = {s: g.sort_values("timestamp")["close"] for s, g in bars.groupby("symbol")}
    if ticker not in closes or len(closes[ticker]) < 60:
        raise ValueError(f"Not enough price history for {ticker}. Is it a US-listed stock or ETF?")
    t, spy = _stats(closes[ticker]), _stats(closes["SPY"])
    rel = {k.replace("ret_", "vs_spy_"): round(t[k] - spy[k], 2)
           for k in ("ret_1m_%", "ret_3m_%", "ret_6m_%", "ret_1y_%") if t[k] is not None and spy[k] is not None}
    as_of = str(pd.to_datetime(bars["timestamp"]).max().date())
    return {"ticker": ticker, "as_of": as_of, "stock": t, "spy": spy, "relative_to_spy": rel, "headlines": news,
            "fundamentals": _fundamentals(ticker, mock), "research": _research_pack(ticker, mock),
            "regime": _regime(mock)}


def _research_pack(ticker, mock):
    """Peers, earnings, technicals, ownership (research_data.py). None if it can't be built."""
    try:
        return research_data.research_pack(ticker, mock)
    except Exception:
        return None


def _regime(mock):
    try:
        pulse = market_pulse.get_pulse(config.watchlist(), mock)
        return {"label": pulse["regime"]["label"], "score": pulse["regime"]["score"],
                "summary": pulse["regime"]["summary"], "context": market_pulse.research_context(pulse)}
    except Exception:
        return None


def earnings_soon(data, max_trading_days=EARNINGS_RULE_DAYS):
    """The next earnings report if it is within max_trading_days trading days, else None."""
    e = ((data.get("research") or {}).get("earnings")) or {}
    td = e.get("trading_days_until")
    if td is not None and 0 <= td <= max_trading_days:
        return e
    return None


def _fundamentals(ticker, mock):
    """Profile, valuation and annual income statement (yfinance). Empty if unavailable."""
    out = {}
    try:
        prof = company_data.get_profile(ticker, mock)
    except Exception:
        prof = None
    if prof:
        keep = ("name", "sector", "industry", "market_cap", "pe_ttm", "pe_fwd", "eps_ttm", "price_to_book",
                "dividend_yield", "beta", "gross_margin", "operating_margin", "profit_margin", "revenue_growth",
                "earnings_growth", "roe", "debt_to_equity", "free_cash_flow", "analyst_rating", "analyst_target",
                "analyst_count")
        out["profile"] = {k: (round(prof[k], 4) if isinstance(prof.get(k), float) else prof.get(k)) for k in keep}
        out["source"] = prof.get("source")
    try:
        fin = company_data.get_financials(ticker, mock)
        if fin is not None and not fin.empty:
            out["annual_income_statement_usd_millions"] = (fin / 1e6).round(0).to_dict(orient="index")
    except Exception:
        pass
    return out


def _news_for(ticker, days=7):
    from alpaca.data.historical.news import NewsClient
    from alpaca.data.requests import NewsRequest

    client = NewsClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY)
    res = client.get_news(NewsRequest(symbols=ticker, limit=25,
                                      start=datetime.now(timezone.utc) - timedelta(days=days)))
    items = res.data.get("news", []) if hasattr(res, "data") else []
    return [{"time": str(getattr(n, "created_at", ""))[:10], "tickers": [ticker],
             "headline": getattr(n, "headline", "")} for n in items]


def fact_sheet(data, context=""):
    """Compact by design (target < ~3,500 tokens): summaries, not raw tables."""
    js = lambda x: json.dumps(x, separators=(", ", ": "), default=str)   # noqa: E731
    lines = [f"Ticker: {data['ticker']}  (data as of US close {data['as_of']})", ""]
    soon = earnings_soon(data)
    if soon:
        lines += [f"IMPORTANT: earnings are due in {soon['trading_days_until']} trading day(s), on "
                  f"{soon['next_date']} ({soon['next_time'] or 'time n/a'}).", ""]
    lines += ["Stock metrics:", js(data["stock"]),
              "SPY (S&P 500) metrics for comparison:", js(data["spy"]),
              "Stock minus SPY (percentage points):", js(data["relative_to_spy"]), "",
              "Fundamentals (Yahoo Finance; margins, growth and ROE are fractions (0.25 = 25%); dividend_yield is already in %):",
              js(data.get("fundamentals") or "not available"), ""]
    reg = data.get("regime")
    lines += [reg["context"] if reg else "MARKET CONTEXT: unavailable", ""]
    pack = data.get("research")
    if pack:
        for key in ("peers", "earnings", "technicals", "ownership"):
            lines += pack["summary"][key] + [""]
    else:
        lines += ["Peers, earnings, technicals and ownership: unavailable", ""]
    lines += [f"Headlines, last 7 days ({len(data['headlines'])}):"]
    lines += [f"- [{h['time']}] {h['headline']}" for h in data["headlines"][:15]] or ["- (none)"]
    if context.strip():
        lines += ["", "Extra context supplied by the portfolio manager (treat as reliable):", context.strip()]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Steps 2 and 3: Claude
# --------------------------------------------------------------------------
INTERPRET_PROMPT = """You are a buy-side equity analyst. Read the fact sheet and interpret it.
Use ONLY the fact sheet. Cite the exact numbers. Do not invent financials, earnings or prices.

Be brief: each value ONE sentence under 35 words; each list at most 3 items.
Reply with ONLY the JSON object, no preamble, no markdown fences:
{"trend": "...", "momentum": "...", "relative_strength": "...", "risk_volatility": "...",
 "valuation_vs_peers": "...", "earnings_track_record": "...", "technical_levels": "...",
 "ownership_insiders": "...", "market_context": "...",
 "news_catalysts_positive": ["..."], "news_catalysts_negative": ["..."],
 "missing_information": ["what an analyst would still need to know"]}"""

THESIS_PROMPT = """You are the senior analyst at a small paper-trading firm. Using the fact sheet and the
junior analyst's interpretation, write a concise research note for the portfolio manager.
Use ONLY the information given. Cite numbers. Be balanced and honest about what is unknown.
Use the fundamentals, the peer comparison, the earnings record, the technical levels, ownership and the
market context where provided. No price target of your own; you may mention the Wall Street consensus
target if it is in the data. Valuation multiples being lower or higher than peers is not automatically
good or bad: explain it against growth and margins.

If the fact sheet says earnings are due within 3 trading days, say so explicitly in the Summary. Give the
conviction you would have WITHOUT that event: the firm's code then lowers it by 1 automatically.

Keep the whole note under about 800 words: 2-5 tight bullets per section, the key numbers only.
Always finish with the <proposal> block.

Write the note in Markdown with exactly these sections:
## Summary  (2-3 sentences, then a line: **View:** Bullish/Neutral/Bearish · **Conviction:** n/5)
## Valuation vs peers
## Earnings track record and upcoming catalyst
## Technical picture
## Bull case
## Bear case
## What would change this view
## Data limitations

Then, after the note, on its own line, a trade proposal as JSON inside <proposal></proposal> tags:
<proposal>{"action": "BUY" | "SELL" | "NONE", "conviction": 1-5, "thesis": "1-2 sentences",
"evidence": ["number-based point", "number-based point"], "risks": "..."}</proposal>
Use "NONE" unless the evidence is clear. SELL only makes sense for a stock the firm might hold."""


def _ask(system, user, max_tokens):
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.create(model=ANALYST_MODEL, max_tokens=max_tokens, system=system,
                                  messages=[{"role": "user", "content": user}])
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens,
                  "truncated": resp.stop_reason == "max_tokens"}


def _json(text):
    """The interpretation JSON; if the reply was cut off, keep every complete "key": "value" pair."""
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass
    out = {}
    for k, v in re.findall(r'"(\w+)"\s*:\s*"((?:[^"\\]|\\.)*)"', text or ""):
        try:
            out[k] = json.loads(f'"{v}"')
        except json.JSONDecodeError:
            out[k] = v
    return out


def parse_proposal(text):
    m = re.search(r"<proposal>(.*?)</proposal>", text, re.DOTALL)
    note = re.sub(r"<proposal>.*?</proposal>", "", text, flags=re.DOTALL).strip()
    prop = {"action": "NONE"}
    if m:
        try:
            prop = json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    prop["action"] = str(prop.get("action", "NONE")).upper()
    try:
        prop["conviction"] = max(1, min(5, int(prop.get("conviction", 1))))
    except (TypeError, ValueError):
        prop["conviction"] = 1
    if prop["action"] not in ("BUY", "SELL") or len(prop.get("evidence", [])) < 2:
        prop["action"] = "NONE"
    return note, prop


def apply_earnings_rule(note, proposal, earnings):
    """If earnings are within EARNINGS_RULE_DAYS trading days: say so at the top of the Summary and lower
    conviction by 1 (note and proposal). Done in code so it always happens. Returns (note, proposal)."""
    if not earnings:
        return note, proposal
    td, when = earnings["trading_days_until"], earnings["next_date"]
    move = f" (average next-session move ±{earnings['avg_abs_move']}% over the last {earnings['n']} reports)" \
        if earnings.get("avg_abs_move") is not None else ""
    line = (f"**Earnings in {td} trading day{'s' if td != 1 else ''} ({when}, "
            f"{earnings.get('next_time') or 'time n/a'}):** results can move the stock sharply{move}. "
            "Conviction lowered by 1 by the firm's earnings rule.")

    def lower(m):
        n = int(m.group(1))
        return f"**Conviction:** {max(1, n - 1)}/5 (was {n}/5 before the earnings rule)"

    note = re.sub(r"\*\*Conviction:\*\*\s*(\d)\s*/\s*5", lower, note, count=1)
    if re.search(r"^## Summary[^\n]*\n", note, flags=re.M):
        note = re.sub(r"^(## Summary[^\n]*\n)", lambda m: m.group(1) + line + "\n\n", note, count=1, flags=re.M)
    else:
        note = f"{line}\n\n{note}"
    proposal = {**proposal, "conviction": max(1, int(proposal.get("conviction", 1)) - 1),
                "earnings_rule": f"earnings {when}: conviction lowered by 1"}
    return note, proposal


def _mock_note(data):
    s = data["stock"]
    pack = data.get("research") or {}
    summ = pack.get("summary") or {}
    first = lambda k: (summ.get(k) or [f"{k}: unavailable"])[0]   # noqa: E731
    note = (f"## Summary\nMOCK note for {data['ticker']}: no AI was called. "
            f"Market context: {(data.get('regime') or {}).get('summary', 'unavailable')}.\n\n"
            "**View:** Neutral · **Conviction:** 3/5\n\n"
            f"## Valuation vs peers\n- {first('peers')}\n\n"
            f"## Earnings track record and upcoming catalyst\n- {first('earnings')}\n\n"
            f"## Technical picture\n- {first('technicals')}\n\n"
            f"## Bull case\n- 1y return {s['ret_1y_%']}%\n\n## Bear case\n- 1y vol {s['vol_1y_ann_%']}%\n\n"
            "## What would change this view\n- MOCK\n\n## Data limitations\n- Mock data only.")
    proposal = {"action": "BUY", "conviction": 3, "thesis": f"MOCK proposal for {data['ticker']}.",
                "evidence": [f"3m return {s['ret_3m_%']}%", f"{s['vs_50d_ma_%']}% vs 50d MA"], "risks": "MOCK"}
    obs = {"trend": f"MOCK: {s['vs_200d_ma_%']}% vs 200-day average", "momentum": f"MOCK: 3m {s['ret_3m_%']}%",
           "relative_strength": json.dumps(data["relative_to_spy"]), "risk_volatility": f"MOCK: 1y vol {s['vol_1y_ann_%']}%",
           "valuation_vs_peers": first("peers"), "earnings_track_record": first("earnings"),
           "technical_levels": first("technicals"), "ownership_insiders": first("ownership"),
           "market_context": (data.get("regime") or {}).get("summary", "unavailable"),
           "news_catalysts_positive": [data["headlines"][0]["headline"]],
           "news_catalysts_negative": [data["headlines"][1]["headline"]],
           "missing_information": ["Mock data only"]}
    return obs, note, proposal


def run(ticker, context="", mock=False):
    data = gather(ticker, mock)
    sheet = fact_sheet(data, context)
    usage = {"input_tokens": 0, "output_tokens": 0}

    if mock:
        obs, note, proposal = _mock_note(data)
    else:
        obs_text, u1 = _ask(INTERPRET_PROMPT, sheet, 3000)
        obs = _json(obs_text)
        thesis_text, u2 = _ask(THESIS_PROMPT,
                               f"FACT SHEET\n{sheet}\n\nJUNIOR ANALYST INTERPRETATION\n{json.dumps(obs, indent=1)}", 5000)
        note, proposal = parse_proposal(thesis_text)
        usage = {k: u1[k] + u2[k] for k in usage}
        if u1["truncated"]:
            note += ("\n\n> ⚠️ Step 2 (interpretation) hit its length limit; the complete parts were kept"
                     f" ({len(obs)} fields).")
        if u2["truncated"]:
            note += ("\n\n> ⚠️ The note hit its length limit and was cut short"
                     f"{'; the trade proposal was lost' if '<proposal>' not in thesis_text else ''}. Run it again.")
    note, proposal = apply_earnings_rule(note, proposal, earnings_soon(data))

    return {"ticker": data["ticker"], "as_of": data["as_of"], "data": data, "fact_sheet": sheet,
            "observations": obs, "note": note, "proposal": proposal, "usage": usage, "context": context}
