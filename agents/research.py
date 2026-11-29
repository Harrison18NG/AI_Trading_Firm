"""Research agent: reads the market snapshot + headlines and proposes trade ideas.

It must answer in strict JSON so the rest of the firm (Risk agent, your approval
dashboard) can rely on the output. Every idea has to cite the numbers it used,
so you can check whether its reasoning matches the data.
"""
import json
import re

import config
import prompts_lib

SYSTEM_PROMPT = prompts_lib.load("research", "v1")   # the text lives in prompts/agents/research_v1.md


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
            model=config.agent_model("research"),
            max_tokens=2000,
            system=prompts_lib.load("research", config.prompt_version("research")).format(max_ideas=config.MAX_IDEAS),
            messages=[{"role": "user", "content": build_user_message(snapshot, headlines, as_of, market)}],
        )
        raw = "".join(b.text for b in resp.content if b.type == "text")
        usage = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}

    market_view, ideas, problems = parse_ideas(raw, set(snapshot.index))
    return {"market_view": market_view, "ideas": ideas, "problems": problems, "raw": raw, "usage": usage}
