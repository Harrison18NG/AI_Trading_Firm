"""'Explain this simply': a beginner-friendly explanation of one tile (Claude Haiku).

Only the numbers shown on that tile and the relevant glossary entries are sent. The answer says what the
numbers say, what they don't say, and one question to think about. Never a buy/sell recommendation.
services.explain() caches results by tile + data, so the same tile is never paid for twice.
"""
import json

import config
import learn

MAX_TOKENS = 600   # ~150 words needed; headroom so a reply is never cut off

SYSTEM = learn.EDU_GUARDRAIL + """

Explain the numbers on ONE tile of a trading app to a complete beginner, using only the DATA and GLOSSARY given.
Write at most about 150 words, in three short parts with these bold labels:
**What the numbers say** · **What they don't tell you** · **A question to ask yourself**
- Explain any term you use in plain words. No jargon without a definition.
- Do not say whether to buy, sell or hold, and do not predict where the price will go."""


def _glossary_text(entries):
    return "\n".join(f"- {g['term']}: {g['definition']} Good or bad? {g['good_bad']}" for g in entries) or "(none)"


def mock_explanation(tile, facts, entries):
    terms = ", ".join(g["term"] for g in entries[:3]) or "these numbers"
    keys = ", ".join(list(facts)[:4])
    return (f"**What the numbers say**\nMOCK explanation for '{tile}': this tile shows {keys}. "
            f"The key ideas are {terms}.\n\n**What they don't tell you**\nThey describe the recent past, not the "
            "future, and they don't tell you whether this suits your situation.\n\n**A question to ask yourself**\n"
            "Which of these numbers would change my mind if it moved? (No AI was called.)")


def explain(tile, facts, entries, mock=False):
    """tile: short name; facts: {label: value}; entries: glossary dicts. Returns (text, usage)."""
    if mock:
        return mock_explanation(tile, facts, entries), {}
    import anthropic

    user = (f"TILE: {tile}\nDATA (exactly as shown):\n{json.dumps(facts, default=str, ensure_ascii=False)}\n\n"
            f"GLOSSARY:\n{_glossary_text(entries)}")
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.create(model=config.REPORT_MODEL, max_tokens=MAX_TOKENS, system=SYSTEM,
                                  messages=[{"role": "user", "content": user}],
                                  **config.plain_call_options(config.REPORT_MODEL))
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    usage = {"model": config.REPORT_MODEL, "input_tokens": resp.usage.input_tokens,
             "output_tokens": resp.usage.output_tokens, "stop_reason": resp.stop_reason}
    usage["cost"] = round(config.estimate_cost(config.REPORT_MODEL, usage["input_tokens"], usage["output_tokens"]), 6)
    return text, usage
