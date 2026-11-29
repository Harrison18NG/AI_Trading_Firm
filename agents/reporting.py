"""Reporting agent: turns the day's (or week's) activity and numbers into a short
written report for you, the portfolio manager.

Code gathers the facts; Claude (the cheaper Haiku model) only writes them up,
and is told to use only the numbers it is given.
"""
import json

import config

REPORT_MODEL = config.REPORT_MODEL

SYSTEM = """You write the {period} report for a small paper-trading firm run by AI agents,
supervised by a human portfolio manager (the reader). Use ONLY the facts provided; never invent
numbers. Be concise, plain and specific. If there is little data, say so briefly instead of padding.

Markdown, with these sections:
## Headline  (one sentence)
## Portfolio
## Activity  (ideas, risk decisions, your approvals/rejections and notes, orders and fills)
## How the agents are doing  (scorecard; warn if the sample is too small to judge)
## For your attention  (stop-loss risks, pending approvals, unusual slippage, anything to decide)
"""


def write(facts, period="daily", mock=False):
    if mock:
        return (f"## Headline\nMOCK {period} report: no AI was called.\n\n## Portfolio\n"
                f"- Equity ${facts['portfolio']['equity']:,.0f}, {len(facts['portfolio']['positions'])} positions\n\n"
                f"## Activity\n- {len(facts['ideas'])} ideas in this period\n\n## How the agents are doing\n- MOCK\n\n"
                "## For your attention\n- MOCK"), {}
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.create(
        model=REPORT_MODEL, max_tokens=2500, system=SYSTEM.format(period=period),
        messages=[{"role": "user", "content": "FACTS (JSON):\n" + json.dumps(facts, indent=1, default=str)}],
        **config.plain_call_options(REPORT_MODEL))
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}


MARKET_READ_SYSTEM = """You write a 3-sentence "market read" for a portfolio manager, from numbers that
code has already computed. Use ONLY those numbers; never invent prices, news or causes.
Sentence 1: the regime and the main reasons. Sentence 2: which sectors lead and lag.
Sentence 3: what macro (yields, dollar, oil, gold, Bitcoin, VIX) says and what to watch.
Plain text, no headings, no bullet points, no advice to buy or sell."""


def market_read(facts, mock=False):
    """3-sentence AI narrative of the Market Pulse (Haiku; a few hundred tokens, well under US$0.01)."""
    if mock:
        r = facts["regime"]
        return (f"MOCK market read: the regime is {r['label']} (score {r['score']:+d}). "
                f"{r['summary']}. No AI was called."), {}
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.create(
        model=REPORT_MODEL, max_tokens=600, system=MARKET_READ_SYSTEM,
        messages=[{"role": "user", "content": "NUMBERS (JSON):\n" + json.dumps(facts, separators=(",", ":"))}],
        **config.plain_call_options(REPORT_MODEL))
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    return text, {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
