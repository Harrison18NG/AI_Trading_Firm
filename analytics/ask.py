"""'Ask your data': plain-English question -> one read-only SELECT over firm.db -> table, chart, SQL.

Safety is enforced in code, in layers (any one alone would stop a write):
  1. check_sql(): one SELECT/WITH statement; comments and strings stripped before checking; no write/DDL/PRAGMA/
     ATTACH/transaction keywords, no load_extension, no schema-qualified or sqlite_ internal names.
  2. The database is opened read-only (SQLite URI mode=ro).
  3. An authorizer callback allows only SELECT, reads and safe functions; SQLite itself refuses anything else.
  4. LIMIT 1000 is added when missing, and at most MAX_ROWS rows are fetched.
  5. A progress handler aborts any query running longer than TIMEOUT_S seconds.
Mode isolation (paper vs mock) is also code: TEMP views with the same names as the tables/views shadow them
and are pre-filtered to the current mode, so a query can't mix modes even if it forgets a filter.
"""
import json
import re
import sqlite3
import time
from pathlib import Path

import pandas as pd

import config

SCHEMA_PATH = Path(__file__).with_name("schema.md")
MAX_ROWS = 1000
TIMEOUT_S = 5.0
MAX_TOKENS = 4000          # thinking + a short JSON answer
OUT_OF_SCOPE_MSG = ("This feature answers questions about the firm's own history (ideas, decisions, trades, "
                    "performance, AI costs). For live market data such as prices, P/E or news, open the Workspace.")


class UnsafeSQL(ValueError):
    pass


# --------------------------------------------------------------------------
# 1. SQL safety check (text level)
# --------------------------------------------------------------------------
FORBIDDEN = ("insert", "update", "delete", "replace", "upsert", "merge", "drop", "create", "alter", "truncate",
             "attach", "detach", "pragma", "vacuum", "reindex", "analyze", "begin", "commit", "rollback",
             "savepoint", "release", "transaction", "grant", "revoke", "load_extension", "readfile", "writefile",
             "edit", "fts3_tokenizer")


def _strip(sql):
    """Remove comments and quoted text so keywords hidden inside them can't fool (or block) the checks.
    String/identifier contents become placeholders, keeping the statement's structure."""
    out, i, n = [], 0, len(sql)
    while i < n:
        c, nxt = sql[i], sql[i + 1] if i + 1 < n else ""
        if c == "-" and nxt == "-":
            j = sql.find("\n", i)
            i = n if j < 0 else j
        elif c == "/" and nxt == "*":
            j = sql.find("*/", i + 2)
            if j < 0:
                raise UnsafeSQL("Unclosed /* comment.")
            i = j + 2
            out.append(" ")
        elif c in ("'", '"', "`", "["):
            close = {"'": "'", '"': '"', "`": "`", "[": "]"}[c]
            j = i + 1
            while True:
                j = sql.find(close, j)
                if j < 0:
                    raise UnsafeSQL("Unclosed quote.")
                if close != "]" and j + 1 < n and sql[j + 1] == close:   # doubled quote = escaped
                    j += 2
                    continue
                break
            out.append("'s'" if c == "'" else "_ident_")
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def check_sql(sql):
    """Raise UnsafeSQL unless `sql` is a single read-only SELECT/WITH statement. Returns the statement
    without a trailing semicolon."""
    if not sql or not sql.strip():
        raise UnsafeSQL("Empty query.")
    body = _strip(sql).strip()
    body = re.sub(r";\s*$", "", body)
    if ";" in body:
        raise UnsafeSQL("Only one statement is allowed.")
    low = body.lower()
    if not re.match(r"^\(?\s*(select|with)\b", low):
        raise UnsafeSQL("Only SELECT (or WITH ... SELECT) queries are allowed.")
    words = set(re.findall(r"[a-z_][a-z0-9_]*", low))
    bad = sorted(w for w in FORBIDDEN if w in words)
    if bad:
        raise UnsafeSQL(f"Not allowed in a read-only query: {', '.join(bad).upper()}.")
    if re.search(r"\b(main|temp|temporary)\s*\.", low):
        raise UnsafeSQL("Schema-qualified names (main./temp.) are not allowed.")
    if re.search(r"\bsqlite_\w+", low):
        raise UnsafeSQL("SQLite internal tables are not allowed.")
    if "select" not in words:
        raise UnsafeSQL("The query must select something.")
    return re.sub(r";\s*$", "", sql.strip())


LIMIT_RE = re.compile(r"\blimit\s+\d+(\s*(,|offset)\s*\d+)?\s*\)?\s*$", re.I)


def add_limit(sql, n=MAX_ROWS):
    """Append LIMIT n when the outer query has none (on a new line, so a trailing -- comment can't swallow it)."""
    if LIMIT_RE.search(_strip(sql).strip()):
        return sql
    return f"{sql}\nLIMIT {n}"


# --------------------------------------------------------------------------
# 2-5. Read-only, mode-isolated, time-limited execution
# --------------------------------------------------------------------------
_ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
                    getattr(sqlite3, "SQLITE_RECURSIVE", 33)}
_BLOCKED_FUNCTIONS = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer"}


def _authorizer(action, arg1, arg2, dbname, source):
    if action not in _ALLOWED_ACTIONS:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in _BLOCKED_FUNCTIONS:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


# (name, SELECT filtered to the mode) for every table/view that holds paper-vs-mock data
def _mode_views(mock):
    m = int(bool(mock))
    ideas_in_mode = f"(SELECT i.id FROM main.ideas i JOIN main.runs r ON r.id = i.run_id WHERE r.mock = {m})"
    views = {name: f"SELECT * FROM main.{name} WHERE mock = {m}"
             for name in ("v_ideas", "v_trades", "v_decisions", "v_idea_results", "v_ai_costs", "v_idea_horizons")}
    views.update({
        "runs": f"SELECT * FROM main.runs WHERE mock = {m}",
        "ideas": f"SELECT i.* FROM main.ideas i JOIN main.runs r ON r.id = i.run_id WHERE r.mock = {m}",
        "idea_scores": f"SELECT * FROM main.idea_scores WHERE idea_id IN {ideas_in_mode}",
        "idea_outcomes": f"SELECT * FROM main.idea_outcomes WHERE idea_id IN {ideas_in_mode}",
        "daily_picks": f"SELECT id, created_at, pick_date, status, ticker, score, n_matched, n_checked, idea_id "
                       f"FROM main.daily_picks WHERE mock = {m}",
        "note_comments": f"SELECT * FROM main.note_comments WHERE run_id IN (SELECT id FROM main.runs WHERE mock = {m})",
    })
    return views


def connect_ro(db_path=None, mock=False):
    """Read-only connection with mode-filtered TEMP views shadowing the real names, then the authorizer."""
    path = Path(db_path or config.DB_PATH)
    if not path.exists():
        raise FileNotFoundError(f"Database not found: {path}")
    conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=TIMEOUT_S, check_same_thread=False)
    for name, select in _mode_views(mock).items():
        conn.execute(f"CREATE TEMP VIEW {name} AS {select}")   # temp schema is writable; main stays read-only
    conn.set_authorizer(_authorizer)
    return conn


def run_sql(sql, db_path=None, mock=False, max_rows=MAX_ROWS, timeout_s=TIMEOUT_S):
    """Check, limit and run a query safely. Returns (DataFrame, final_sql)."""
    final = add_limit(check_sql(sql), max_rows)
    conn = connect_ro(db_path, mock)
    deadline = time.monotonic() + timeout_s
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 2000)
    try:
        cur = conn.execute(final)
        cols = [d[0] for d in cur.description or []]
        rows = cur.fetchmany(max_rows)
    except sqlite3.OperationalError as e:
        if "interrupted" in str(e).lower():
            raise TimeoutError(f"The query took longer than {timeout_s:.0f} seconds and was stopped.") from None
        raise
    finally:
        conn.close()
    return pd.DataFrame(rows, columns=cols), final


# --------------------------------------------------------------------------
# The model
# --------------------------------------------------------------------------
SYSTEM = """You turn a portfolio manager's plain-English question into ONE read-only SQLite query over the
database described below, and say how to chart the result.

Reply with JSON only (the schema is enforced):
- answerable: false if the question needs data that isn't in this database (live prices, P/E, news,
  forecasts, anything about the future) or isn't about the firm's history; then leave sql empty.
- sql: a single SELECT (or WITH ... SELECT). Prefer the v_* views. No comments. Never modify data.
- chart: type "bar" (categories), "line" (over time: x is a date/month column) or "table" (single values, lists,
  or text). x and y must be column names from your SELECT ("" for table).
- explanation: ONE plain-English sentence saying what the result shows and how it was defined (e.g. which
  ideas count as AI ideas). Don't invent numbers: you haven't seen the result.

Follow the rules and definitions in the semantic layer exactly.

SEMANTIC LAYER
"""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "answerable": {"type": "boolean"},
        "sql": {"type": "string"},
        "chart": {
            "type": "object",
            "properties": {"type": {"type": "string", "enum": ["bar", "line", "table"]},
                           "x": {"type": "string"}, "y": {"type": "string"}},
            "required": ["type", "x", "y"], "additionalProperties": False,
        },
        "explanation": {"type": "string"},
    },
    "required": ["answerable", "sql", "chart", "explanation"],
    "additionalProperties": False,
}


def semantic_layer():
    return SCHEMA_PATH.read_text(encoding="utf-8")


def _call_model(messages, model):
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.create(
        model=model, max_tokens=MAX_TOKENS,
        system=[{"type": "text", "text": SYSTEM + semantic_layer(), "cache_control": {"type": "ephemeral"}}],
        messages=messages,
        output_config={"format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
    )
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    u = resp.usage
    usage = {"model": model, "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
             "cache_read_input_tokens": getattr(u, "cache_read_input_tokens", 0) or 0,
             "cache_creation_input_tokens": getattr(u, "cache_creation_input_tokens", 0) or 0,
             "stop_reason": resp.stop_reason}
    return text, resp.content, usage


def _cost(usage):
    """Estimated US$ including prompt-caching rates (writes 1.25x, reads 0.1x of the input price)."""
    pin, pout = config.MODEL_PRICES.get(usage.get("model"), config.DEFAULT_PRICE)
    return round((usage.get("input_tokens", 0) * pin + usage.get("cache_creation_input_tokens", 0) * pin * 1.25
                  + usage.get("cache_read_input_tokens", 0) * pin * 0.1 + usage.get("output_tokens", 0) * pout) / 1e6, 6)


def _add_usage(total, u):
    for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"):
        total[k] = total.get(k, 0) + (u.get(k) or 0)
    total["model"] = u.get("model")
    total["calls"] = total.get("calls", 0) + 1
    return total


# --------------------------------------------------------------------------
# Mock answers (free, deterministic)
# --------------------------------------------------------------------------
MOCK = [
    (("sector", "money"), {
        "sql": "SELECT COALESCE(sector, 'Unknown') AS sector, ROUND(SUM(est_pnl_usd), 2) AS est_pnl_usd, COUNT(*) AS trades "
               "FROM v_trades WHERE est_pnl_usd IS NOT NULL GROUP BY COALESCE(sector, 'Unknown') ORDER BY est_pnl_usd DESC",
        "chart": {"type": "bar", "x": "sector", "y": "est_pnl_usd"},
        "explanation": "Estimated profit (fill value x return) of executed trades, by sector."}),
    (("rejection", "ai"), {
        "sql": "SELECT 'rejected by me' AS grp, ROUND(AVG(alpha_pct), 2) AS avg_alpha_pct, COUNT(*) AS scored_ideas "
               "FROM v_ideas WHERE my_decision = 'rejected' AND alpha_pct IS NOT NULL UNION ALL "
               "SELECT 'all AI ideas', ROUND(AVG(alpha_pct), 2), COUNT(*) FROM v_ideas WHERE origin = 'ai' AND alpha_pct IS NOT NULL",
        "chart": {"type": "bar", "x": "grp", "y": "avg_alpha_pct"},
        "explanation": "Average alpha vs SPY of ideas I rejected compared with all AI ideas (scored ideas only)."}),
    (("spent", "ai"), {
        "sql": "SELECT ROUND(SUM(cost_usd), 4) AS ai_cost_usd FROM v_ai_costs WHERE run_month = strftime('%Y-%m', 'now')",
        "chart": {"type": "table", "x": "", "y": ""},
        "explanation": "Estimated AI spend this calendar month (UTC), from token usage of every run."}),
    (("slippage",), {
        "sql": "SELECT ticker, COUNT(*) AS trades, ROUND(AVG(slippage_pct), 3) AS avg_slippage_pct FROM v_trades "
               "WHERE slippage_pct IS NOT NULL GROUP BY ticker ORDER BY avg_slippage_pct DESC, ticker",
        "chart": {"type": "bar", "x": "ticker", "y": "avg_slippage_pct"},
        "explanation": "Average slippage per executed trade, by ticker (positive = worse than planned)."}),
    (("hit rate",), {
        "sql": "SELECT source, COUNT(*) AS scored_ideas, ROUND(AVG(beat_spy) * 100, 2) AS hit_rate_pct FROM v_idea_results "
               "WHERE created_at >= datetime('now', '-30 days') GROUP BY source ORDER BY hit_rate_pct DESC, source",
        "chart": {"type": "bar", "x": "source", "y": "hit_rate_pct"},
        "explanation": "Share of scored ideas from the last 30 days that beat SPY, by the agent that proposed them."}),
    (("approve",), {
        "sql": "SELECT substr(decided_at, 1, 7) AS month, my_decision, COUNT(*) AS decisions FROM v_decisions "
               "GROUP BY month, my_decision ORDER BY month, my_decision",
        "chart": {"type": "bar", "x": "month", "y": "decisions"},
        "explanation": "My approvals and rejections per month."}),
    (("how many ideas",), {
        "sql": "SELECT COUNT(*) AS ideas FROM v_ideas",
        "chart": {"type": "table", "x": "", "y": ""},
        "explanation": "All ideas the firm has logged, from every agent and from me."}),
]
MARKET_WORDS = ("p/e", "price of", "pe ratio", "news", "forecast", "will ", "predict", "current price", "stock price")


def mock_answer(question):
    q = question.lower()
    if any(w in q for w in MARKET_WORDS):
        return {"answerable": False, "sql": "", "chart": {"type": "table", "x": "", "y": ""}, "explanation": ""}
    for keys, ans in MOCK:
        if all(k in q for k in keys):
            return {"answerable": True, **ans}
    return {"answerable": True, "sql": "SELECT source, COUNT(*) AS ideas FROM v_ideas GROUP BY source ORDER BY ideas DESC, source",
            "chart": {"type": "bar", "x": "source", "y": "ideas"},
            "explanation": "MOCK: no AI was called, so this shows a default query (ideas by source)."}


# --------------------------------------------------------------------------
# Chart spec sanity
# --------------------------------------------------------------------------
def fix_chart(spec, df):
    """Keep the model's chart if it fits the result; otherwise pick a sensible one (or a table)."""
    spec = dict(spec or {})
    cols = list(df.columns)
    numeric = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
    if df.empty or len(df) == 1 or not numeric:
        return {"type": "table", "x": "", "y": ""}
    t = spec.get("type")
    if t in ("bar", "line") and spec.get("x") in cols and spec.get("y") in numeric:
        return {"type": t, "x": spec["x"], "y": spec["y"]}
    other = [c for c in cols if c not in numeric]
    if other:
        x = other[0]
        looks_time = bool(re.match(r"^\d{4}-\d{2}", str(df[x].iloc[0])))
        return {"type": "line" if looks_time else "bar", "x": x, "y": numeric[0]}
    return {"type": "table", "x": "", "y": ""}


# --------------------------------------------------------------------------
# ask()
# --------------------------------------------------------------------------
def ask(question, mock=False, data_mock=None, db_path=None, model=None, oracle_sql=None):
    """question -> {question, answerable, sql, rows (DataFrame), chart_spec, explanation, usage, error, latency_s}.
    mock: no AI call (canned SQL). data_mock: which mode's data to query (defaults to mock).
    oracle_sql: evaluation harness only: use this SQL instead of asking the model."""
    t0 = time.monotonic()
    data_mock = mock if data_mock is None else data_mock
    model = model or config.ASK_MODEL
    usage = {}
    out = {"question": question, "answerable": True, "sql": "", "rows": pd.DataFrame(), "chart_spec": {"type": "table"},
           "explanation": "", "usage": usage, "error": None, "repaired": False}
    q = (question or "").strip()
    if not q:
        out.update(answerable=False, error="Type a question first.")
        return _finish(out, t0)

    if oracle_sql is not None:
        ans, messages = {"answerable": True, "sql": oracle_sql, "chart": {"type": "table", "x": "", "y": ""},
                         "explanation": "(evaluation oracle)"}, None
    elif mock:
        ans, messages = mock_answer(q), None
    else:
        messages = [{"role": "user", "content": f"QUESTION: {q}"}]
        try:
            text, content, u = _call_model(messages, model)
            _add_usage(usage, u)
            ans = json.loads(text) if text else None
        except Exception as e:   # network, API error, bad JSON
            out["error"] = f"The AI service didn't answer ({type(e).__name__}). Please try again."
            return _finish(out, t0)
        if not ans:
            out["error"] = "The AI returned no answer. Please rephrase and try again."
            return _finish(out, t0)
        messages.append({"role": "assistant", "content": content})

    if not ans.get("answerable") or not (ans.get("sql") or "").strip():
        out.update(answerable=False, explanation=OUT_OF_SCOPE_MSG)
        return _finish(out, t0)

    sql = ans["sql"]
    for attempt in (1, 2):
        try:
            df, final = run_sql(sql, db_path, data_mock)
            out.update(sql=final, rows=df, chart_spec=fix_chart(ans.get("chart"), df),
                       explanation=ans.get("explanation") or "", error=None)
            break
        except (UnsafeSQL, sqlite3.Error, TimeoutError, ValueError) as e:
            out.update(sql=sql, error=_friendly(e))
            if attempt == 2 or messages is None:   # one repair at most; mock/oracle don't repair
                break
            # self-repair: send the error back once
            messages.append({"role": "user", "content": f"That SQL failed with: {type(e).__name__}: {e}. "
                                                        "Return corrected JSON (same format)."})
            try:
                text, content, u = _call_model(messages, model)
                _add_usage(usage, u)
                ans = json.loads(text)
            except Exception:
                break
            if not ans.get("answerable") or not (ans.get("sql") or "").strip():
                out.update(answerable=False, explanation=OUT_OF_SCOPE_MSG, error=None)
                break
            sql = ans["sql"]
            out["repaired"] = True
    return _finish(out, t0)


def _friendly(e):
    if isinstance(e, UnsafeSQL):
        return f"The generated query was blocked for safety: {e}"
    if isinstance(e, TimeoutError):
        return str(e)
    return f"The query couldn't run: {e}"


def _finish(out, t0):
    out["latency_s"] = round(time.monotonic() - t0, 2)
    if out["usage"]:
        out["usage"]["cost"] = _cost(out["usage"])
    return out
