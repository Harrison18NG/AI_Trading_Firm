"""Research agent: reads the market snapshot + headlines and proposes trade ideas.

It must answer in strict JSON so the rest of the firm (Risk agent, your approval
dashboard) can rely on the output. Every idea has to cite the numbers it used,
so you can check whether its reasoning matches the data.
"""
import json
import re

import config

SYSTEM_PROMPT = """You are the Research Analyst at a small simulated (paper-trading) equity firm.
Your job: review today's data for the watchlist and propose at most {max_ideas} trade ideas.

Rules:
- Use ONLY the data provided. Do not invent prices, earnings or news.
- Every idea must cite at least two specific numbers from the data table or a headline in "evidence".
- Allowed actions: BUY (open/add a long) or SELL (close/trim a long). No shorting, no options.
- Conviction is an integer 1 (weak) to 5 (strong). Be honest: most ideas should be 2-3.
- It is fine to propose fewer ideas, or none, if nothing stands out.
- Keep each thesis to 1-2 sentences.
- Read the MARKET CONTEXT block first (if present). In Risk-off conditions favour defensive ideas
  (e.g. staples, utilities, health care, or trimming weak longs) and use lower conviction on new BUYs.
  In Risk-on conditions momentum BUYs are more acceptable. In "market_view", say in plain words how the
  market context affected your ideas.

Respond with ONLY a JSON object, no other text, in exactly this shape:
{{"market_view": "<one sentence on overall conditions>",
  "ideas": [{{"ticker": "AAPL", "action": "BUY", "conviction": 3,
             "thesis": "...", "evidence": ["...", "..."], "risks": "..."}}]}}"""


def build_user_message(snapshot, headlines, as_of, market=None):
    news_lines = "\n".join(
        f"- [{', '.join(h['tickers']) or 'general'}] {h['headline']}" for h in headlines[:40]
    ) or "- (no headlines)"
    context = f"{market['block']}\n\n" if market and market.get("block") else ""
    return (
        f"{context}Data as of US market close {as_of}.\n\n"
        f"Signals per ticker (returns in %, vol annualised):\n{snapshot.to_string()}\n\n"
        f"Recent headlines:\n{news_lines}"
    )


def parse_ideas(text, allowed_tickers):
    """Pull the JSON out of the reply and drop anything malformed."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("Research agent did not return JSON")
    data = json.loads(match.group(0))

    clean, problems = [], []
    for idea in data.get("ideas", [])[: config.MAX_IDEAS]:
        t = str(idea.get("ticker", "")).upper()
        action = str(idea.get("action", "")).upper()
        try:
            conv = int(idea.get("conviction", 0))
        except (TypeError, ValueError):
            conv = 0
        if t not in allowed_tickers:
            problems.append(f"{t}: not on the watchlist")
        elif action not in ("BUY", "SELL"):
            problems.append(f"{t}: invalid action {action!r}")
        elif not 1 <= conv <= 5:
            problems.append(f"{t}: conviction out of range")
        elif len(idea.get("evidence", [])) < 2:
            problems.append(f"{t}: fewer than 2 pieces of evidence")
        else:
            clean.append({**idea, "ticker": t, "action": action, "conviction": conv})
    return data.get("market_view", ""), clean, problems


def mock_reply(snapshot, market=None):
    """Rule-based stand-in for Claude so the pipeline can be tested for free."""
    label = (market or {}).get("label")
    top = snapshot.sort_values("ret_5d_%", ascending=False)
    ideas = []
    for t, row in top.head(1 if label == "Risk-off" else 2).iterrows():
        ideas.append({
            "ticker": t, "action": "BUY", "conviction": 2,
            "thesis": f"MOCK: strong short-term momentum in {t}.",
            "evidence": [f"5d return {row['ret_5d_%']}%", f"{row['vs_50d_ma_%']}% vs 50d MA"],
            "risks": "MOCK idea, not real analysis.",
        })
    view = "MOCK run - no AI was called."
    if label:
        view += f" Market context: {market['summary']}, so {len(ideas)} low-conviction idea(s) only."
    return json.dumps({"market_view": view, "ideas": ideas})


def run(snapshot, headlines, as_of, mock=False, market=None):
    """Returns dict with market_view, ideas, problems, raw text and token usage.
    market: optional {"label", "summary", "block"} from market_pulse (the MARKET CONTEXT)."""
    if mock:
        raw, usage = mock_reply(snapshot, market), {}
    else:
        import anthropic

        client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        resp = client.messages.create(
            model=config.RESEARCH_MODEL,
            max_tokens=2000,
            system=SYSTEM_PROMPT.format(max_ideas=config.MAX_IDEAS),
            messages=[{"role": "user", "content": build_user_message(snapshot, headlines, as_of, market)}],
        )
        raw = "".join(b.text for b in resp.content if b.type == "text")
        usage = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}

    market_view, ideas, problems = parse_ideas(raw, set(snapshot.index))
    return {"market_view": market_view, "ideas": ideas, "problems": problems, "raw": raw, "usage": usage}
