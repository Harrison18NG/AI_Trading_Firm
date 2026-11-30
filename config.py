"""Central settings for the AI trading firm.

Values come from the .env file (copy .env.example to .env and fill it in).
Never put API keys directly in code.
"""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# --- API keys -------------------------------------------------------------
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ALPACA_API_KEY = os.getenv("ALPACA_API_KEY", "")
ALPACA_SECRET_KEY = os.getenv("ALPACA_SECRET_KEY", "")

# --- Models: which Claude model each agent uses ---------------------------
RESEARCH_MODEL = os.getenv("RESEARCH_MODEL", "claude-sonnet-5-5")   # Research + Analyst
REPORT_MODEL = os.getenv("REPORT_MODEL", "claude-haiku-5-5")       # Reporting (cheap)
DEBATE_MODEL = os.getenv("DEBATE_MODEL", "claude-haiku-5-5")       # Bull and Bear debaters
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "claude-sonnet-5-5")        # Portfolio Manager judge
DEBATE_ROUNDS = int(os.getenv("DEBATE_ROUNDS", "1"))               # rebuttal rounds, 1 or 2
ASK_MODEL = os.getenv("ASK_MODEL", "claude-haiku-5-5")             # 'Ask your data' (text-to-SQL)


def _flag(name, default="false"):
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


# Public track record (publish/): what may be published, and whether the Saturday run may git push
PUBLISH_AUTO_PUSH = _flag("PUBLISH_AUTO_PUSH")      # off: run_daily.bat only builds the site
PUBLISH_SHOW_NOTES = _flag("PUBLISH_SHOW_NOTES")    # off: my decision notes and my own theses stay private
PUBLISH_REPO_URL = os.getenv("PUBLISH_REPO_URL", "").strip()


def _port(value, default=465):
    """An SMTP port from .env; a typo falls back to 465 instead of crashing the morning run."""
    try:
        p = int(str(value).strip() or default)
        return p if 0 < p < 65536 else default
    except ValueError:
        return default


def delivery_settings():
    """Where the Daily pick goes (Telegram bot and/or email). Read at call time so a new .env needs no restart.
    Values are only ever passed to the sender; they are never logged, printed or shown."""
    load_dotenv(BASE_DIR / ".env", override=False)
    g = lambda k, d="": os.getenv(k, d).strip()   # noqa: E731
    return {
        "telegram": {"token": g("TELEGRAM_BOT_TOKEN"), "chat_id": g("TELEGRAM_CHAT_ID")},
        "email": {"host": g("SMTP_HOST"), "port": _port(g("SMTP_PORT", "465")), "user": g("SMTP_USER"),
                  "password": g("SMTP_PASSWORD"), "to": g("EMAIL_TO"), "from": g("EMAIL_FROM") or g("SMTP_USER")},
        "auto_send": _flag("DAILY_PICK_SEND"),          # run_daily.bat sends only when this is true
        "style": g("DAILY_PICK_STYLE", "full").lower() if g("DAILY_PICK_STYLE", "full").lower() in ("full", "short") else "full",
        "universe": [t.strip().upper() for t in g("DAILY_PICK_UNIVERSE").split(",") if t.strip()],
    }

# US$ per million tokens (input, output). Used for cost estimates only; check current prices in the console.
MODEL_PRICES = {
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
DEFAULT_PRICE = (2.00, 10.00)   # unknown model: assume the dearer price


def plain_call_options(model):
    """Request options for short plain-English writing (explanations, tutor answers, summaries).
    Claude Haiku 5.5 thinks by default (hidden), which can use the whole max_tokens budget before any text
    is written; for these simple tasks we switch thinking off and use low effort. Other models differ:
    Sonnet 5.5 rejects 'disabled' (use 'between_tools'), Opus 5.5 can't disable thinking (low effort only)."""
    m = model or ""
    if "haiku-5-5" in m:
        return {"thinking": {"type": "disabled"}, "output_config": {"effort": "low"}}
    if "sonnet-5-5" in m:
        return {"thinking": {"type": "between_tools"}, "output_config": {"effort": "low"}}
    if "opus-5-5" in m or "fable" in m or "mythos" in m:
        return {"output_config": {"effort": "low"}}
    return {}


def estimate_cost(model, input_tokens, output_tokens):
    pin, pout = MODEL_PRICES.get(model or "", DEFAULT_PRICE)
    return ((input_tokens or 0) * pin + (output_tokens or 0) * pout) / 1e6

# --- What the firm is allowed to look at ----------------------------------
DEFAULT_WATCHLIST = "AAPL,MSFT,NVDA,AMZN,GOOGL,META,TSLA,JPM,XOM,UNH,COST,AVGO,SPY"
WATCHLIST_PATH = BASE_DIR / "watchlist.json"


def watchlist():
    """Current watchlist. Edited from the app (saved in watchlist.json); falls back to .env, then the default."""
    if WATCHLIST_PATH.exists():
        try:
            items = json.loads(WATCHLIST_PATH.read_text(encoding="utf-8"))
            if isinstance(items, list) and items:
                return [str(t).upper() for t in items]
        except (json.JSONDecodeError, OSError):
            pass
    return [t.strip().upper() for t in os.getenv("WATCHLIST", DEFAULT_WATCHLIST).split(",") if t.strip()]


def save_watchlist(tickers):
    clean = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
    WATCHLIST_PATH.write_text(json.dumps(clean, indent=1), encoding="utf-8")
    return clean


def reset_watchlist():
    if WATCHLIST_PATH.exists():
        WATCHLIST_PATH.unlink()
    return watchlist()


WATCHLIST = watchlist()   # kept for old code; prefer watchlist() so edits apply without a restart

# --- Active model + prompt version per agent (Model lab "Promote") ----------------------------
# model_settings.json overrides .env, which overrides the defaults above. Written only by promote()/rollback(),
# never .env. Shape: {"active": {agent: {"model", "judge_model"?, "prompt", "contestant", "at"}}, "history": [...]}
MODEL_SETTINGS_PATH = BASE_DIR / "model_settings.json"
AGENT_DEFAULTS = {"research": {"model": RESEARCH_MODEL, "prompt": "v1"},
                  "analyst": {"model": RESEARCH_MODEL, "prompt": "v1"},
                  "debate": {"model": DEBATE_MODEL, "judge_model": JUDGE_MODEL, "prompt": "v1"}}


def model_settings():
    if MODEL_SETTINGS_PATH.exists():
        try:
            data = json.loads(MODEL_SETTINGS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {"active": data.get("active") or {}, "history": data.get("history") or []}
        except (json.JSONDecodeError, OSError):
            pass
    return {"active": {}, "history": []}


def _active(agent):
    return {**AGENT_DEFAULTS[agent], **(model_settings()["active"].get(agent) or {})}


def agent_model(agent, role="model"):
    """The model an agent uses now. role='judge_model' for the debate judge."""
    return _active(agent).get(role) or AGENT_DEFAULTS[agent].get(role)


def prompt_version(agent):
    return _active(agent).get("prompt") or "v1"


def _save_model_settings(data):
    MODEL_SETTINGS_PATH.write_text(json.dumps(data, indent=1), encoding="utf-8")


def promote(agent, model, prompt, contestant, judge_model=None, at=None):
    """Make a tournament contestant the agent's default. The previous setting goes on the history (for rollback)."""
    if agent not in AGENT_DEFAULTS:
        raise ValueError(f"Unknown agent {agent!r}")
    data = model_settings()
    new = {"model": model, "prompt": prompt, "contestant": contestant, "at": at}
    if judge_model:
        new["judge_model"] = judge_model
    data["history"].append({"agent": agent, "previous": data["active"].get(agent), "new": new, "at": at})
    data["active"][agent] = new
    _save_model_settings(data)
    return new


def rollback(agent):
    """Undo the agent's last promotion. Returns the restored setting (None = back to the .env/default)."""
    data = model_settings()
    for i in range(len(data["history"]) - 1, -1, -1):
        h = data["history"][i]
        if h["agent"] == agent:
            data["history"].pop(i)
            if h["previous"]:
                data["active"][agent] = h["previous"]
            else:
                data["active"].pop(agent, None)
            _save_model_settings(data)
            return h["previous"]
    raise ValueError(f"Nothing to roll back for {agent}.")

MAX_IDEAS = int(os.getenv("MAX_IDEAS", "5"))
LOOKBACK_DAYS = 120          # calendar days of price history to pull (~80 trading days)
NEWS_LOOKBACK_HOURS = 48     # how far back to read headlines

# --- Storage ---------------------------------------------------------------
DB_PATH = BASE_DIR / "firm.db"


def demo_locked():
    """No keys at all (e.g. the Streamlit Community Cloud live demo): the app stays in mock mode with demo data."""
    return len(missing_keys()) == 3 or os.getenv("DEMO_MODE", "").strip().lower() in ("1", "true", "yes")


def missing_keys():
    """Return the names of any keys still empty in .env."""
    names = {
        "ANTHROPIC_API_KEY": ANTHROPIC_API_KEY,
        "ALPACA_API_KEY": ALPACA_API_KEY,
        "ALPACA_SECRET_KEY": ALPACA_SECRET_KEY,
    }
    return [k for k, v in names.items() if not v]
