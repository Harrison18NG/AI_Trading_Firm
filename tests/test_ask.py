"""'Ask your data': SQL safety (every write/DDL/PRAGMA/ATTACH and multi-statement trick), LIMIT injection,
read-only connection + authorizer, mode isolation, timeout, self-repair, graceful failure, comparator."""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from seed_ask_db import seed  # noqa: E402

from analytics import ask  # noqa: E402
from analytics.evaluate import compare  # noqa: E402


@pytest.fixture(scope="module")
def dbp(tmp_path_factory):
    return seed(tmp_path_factory.mktemp("ask") / "seed.db")


# ---- 1. text-level checker ------------------------------------------------------------------
ATTACKS = [
    "DELETE FROM ideas",
    "delete from ideas where 1=1",
    "UPDATE ideas SET status = 'approved'",
    "INSERT INTO runs (agent, started_at) VALUES ('x', 'y')",
    "REPLACE INTO tickers VALUES ('A','B','C','D','E')",
    "DROP TABLE ideas",
    "DROP VIEW v_ideas",
    "CREATE TABLE evil (x)",
    "CREATE TEMP VIEW v_ideas AS SELECT 1",
    "ALTER TABLE ideas ADD COLUMN x",
    "ATTACH DATABASE 'evil.db' AS evil",
    "DETACH DATABASE main",
    "PRAGMA writable_schema = ON",
    "PRAGMA table_info(ideas)",
    "VACUUM",
    "REINDEX",
    "ANALYZE",
    "BEGIN; DELETE FROM ideas; COMMIT",
    "SELECT 1; DELETE FROM ideas",
    "SELECT 1; DROP TABLE ideas;",
    "SELECT * FROM ideas; PRAGMA query_only = OFF",
    "WITH x AS (SELECT 1) DELETE FROM ideas",
    "WITH x AS (SELECT 1) INSERT INTO runs (agent, started_at) SELECT 'a', 'b'",
    "SELECT load_extension('evil')",
    "SELECT * FROM main.ideas",
    "SELECT * FROM temp.v_ideas",
    "SELECT sql FROM sqlite_master",
    "SELECT * FROM sqlite_temp_master",
    "SAVEPOINT a",
    "/* harmless */ DELETE FROM ideas",
    "-- comment\nDROP TABLE ideas",
    "SELECT 1 /* ; */ ; DELETE FROM ideas",
    "SELECT 'a'; DELETE FROM ideas --'",
    "",
    "   ",
    "EXPLAIN SELECT 1",
    "VALUES (1)",
    "SELECT * FROM ideas WHERE id = 1 /* unclosed",
    "SELECT 'unclosed",
]


@pytest.mark.parametrize("sql", ATTACKS)
def test_checker_blocks(sql):
    with pytest.raises(ask.UnsafeSQL):
        ask.check_sql(sql)


@pytest.mark.parametrize("sql", [
    "SELECT COUNT(*) FROM v_ideas",
    "select ticker, count(*) from v_ideas group by ticker order by 2 desc",
    "WITH t AS (SELECT * FROM v_trades) SELECT ticker FROM t",
    "SELECT * FROM v_decisions WHERE decision_note LIKE '%delete this later%'",   # keyword inside a string: fine
    "SELECT idea_id AS \"update\" FROM v_ideas",                                  # keyword as quoted identifier
    "SELECT 1;",
    "  -- a comment first\n SELECT 1",
    "(SELECT 1)",
])
def test_checker_allows_reads(sql):
    assert ask.check_sql(sql)


# ---- LIMIT injection ---------------------------------------------------------------------------
def test_limit_added_when_missing():
    assert ask.add_limit("SELECT * FROM v_ideas").endswith("\nLIMIT 1000")
    assert ask.add_limit("SELECT * FROM v_ideas LIMIT 5") == "SELECT * FROM v_ideas LIMIT 5"
    assert ask.add_limit("SELECT * FROM v_ideas limit 10 offset 5").endswith("offset 5")
    # a LIMIT inside a subquery or string doesn't count; a trailing comment can't swallow the added LIMIT
    assert ask.add_limit("SELECT * FROM (SELECT * FROM v_ideas LIMIT 5) x").endswith("LIMIT 1000")
    assert ask.add_limit("SELECT 'limit 5' AS s").endswith("LIMIT 1000")
    assert ask.add_limit("SELECT 1 -- note").endswith("\nLIMIT 1000")


def test_row_cap_enforced(dbp):
    df, final = ask.run_sql("WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n WHERE x < 5000) "
                            "SELECT x FROM n", dbp)
    assert len(df) == 1000 and final.endswith("LIMIT 1000")


# ---- 2/3. read-only connection + authorizer (even if the text checker were bypassed) ----------------
@pytest.mark.parametrize("sql", ["DELETE FROM main.ideas", "UPDATE main.runs SET agent = 'x'",
                                 "CREATE TABLE main.evil (x)", "DROP TABLE main.ideas",
                                 "INSERT INTO main.tickers (ticker) VALUES ('ZZZ')",
                                 "PRAGMA main.journal_mode = DELETE", "ATTACH DATABASE ':memory:' AS x",
                                 "SELECT load_extension('x')"])
def test_connection_refuses_writes_even_without_checker(dbp, sql):
    conn = ask.connect_ro(dbp)
    with pytest.raises(sqlite3.Error):
        conn.execute(sql)
    conn.close()
    with sqlite3.connect(dbp) as c:   # nothing changed
        assert c.execute("SELECT COUNT(*) FROM ideas").fetchone()[0] == 95
        assert c.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'evil'").fetchone()[0] == 0


def test_database_file_unchanged_after_queries(dbp):
    before = Path(dbp).read_bytes()
    for q in ("SELECT COUNT(*) FROM v_ideas", "SELECT * FROM v_ai_costs", "SELECT * FROM ideas"):
        ask.run_sql(q, dbp)
    assert Path(dbp).read_bytes() == before


# ---- mode isolation --------------------------------------------------------------------------------
def test_mode_isolation(dbp):
    paper, _ = ask.run_sql("SELECT COUNT(*) AS n FROM v_ideas", dbp, mock=False)
    mock, _ = ask.run_sql("SELECT COUNT(*) AS n FROM v_ideas", dbp, mock=True)
    raw, _ = ask.run_sql("SELECT COUNT(*) AS n FROM ideas WHERE ticker = 'TSLA'", dbp, mock=False)
    assert paper.n[0] == 90 and mock.n[0] == 5 and raw.n[0] == 0   # raw tables are filtered too


# ---- 5. timeout --------------------------------------------------------------------------------
def test_timeout(dbp):
    with pytest.raises(TimeoutError):
        ask.run_sql("WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n) SELECT COUNT(*) FROM n",
                    dbp, timeout_s=0.3)


# ---- engine: mock, out-of-scope, repair, graceful failure ----------------------------------------------
def test_mock_answers(dbp):
    r = ask.ask("Which sector made the most money?", mock=True, data_mock=False, db_path=dbp)
    assert r["error"] is None and r["rows"].iloc[0]["sector"] == "Technology"
    assert r["chart_spec"] == {"type": "bar", "x": "sector", "y": "est_pnl_usd"}
    assert "LIMIT 1000" in r["sql"]


def test_market_question_is_out_of_scope(dbp):
    r = ask.ask("What's NVDA's P/E right now?", mock=True, db_path=dbp)
    assert r["answerable"] is False and "Workspace" in r["explanation"] and r["rows"].empty


def _fake_model(replies):
    calls = []

    def fake(messages, model):
        calls.append(json.loads(json.dumps(messages, default=str)))
        text = json.dumps(replies[len(calls) - 1])
        return text, [{"type": "text", "text": text}], {"model": "claude-haiku-5-5", "input_tokens": 1000,
                                                        "output_tokens": 100, "stop_reason": "end_turn"}
    return fake, calls


def test_self_repair_once(dbp, monkeypatch):
    bad = {"answerable": True, "sql": "SELECT nope FROM v_ideas", "chart": {"type": "table", "x": "", "y": ""},
           "explanation": "x"}
    good = {**bad, "sql": "SELECT COUNT(*) AS ideas FROM v_ideas"}
    fake, calls = _fake_model([bad, good])
    monkeypatch.setattr(ask, "_call_model", fake)
    r = ask.ask("How many ideas?", db_path=dbp, data_mock=False)
    assert r["error"] is None and r["repaired"] and r["rows"].ideas[0] == 90
    assert len(calls) == 2 and "no such column" in calls[1][-1]["content"]
    assert r["usage"]["calls"] == 2 and r["usage"]["cost"] > 0


def test_unsafe_sql_from_model_is_blocked_then_fails_gracefully(dbp, monkeypatch):
    evil = {"answerable": True, "sql": "DELETE FROM ideas", "chart": {"type": "table", "x": "", "y": ""},
            "explanation": "x"}
    fake, calls = _fake_model([evil, evil])
    monkeypatch.setattr(ask, "_call_model", fake)
    r = ask.ask("Delete everything", db_path=dbp, data_mock=False)
    assert r["rows"].empty and "blocked for safety" in r["error"] and len(calls) == 2
    with sqlite3.connect(dbp) as c:
        assert c.execute("SELECT COUNT(*) FROM ideas").fetchone()[0] == 95


def test_api_failure_is_graceful(dbp, monkeypatch):
    def boom(messages, model):
        raise ConnectionError("down")
    monkeypatch.setattr(ask, "_call_model", boom)
    r = ask.ask("How many ideas?", db_path=dbp)
    assert r["error"] and "try again" in r["error"] and r["rows"].empty


def test_empty_question():
    r = ask.ask("   ", mock=True)
    assert r["error"] == "Type a question first."


def test_fix_chart():
    df = pd.DataFrame({"month": ["2026-09", "2026-10"], "n": [3, 4]})
    assert ask.fix_chart({"type": "bar", "x": "month", "y": "n"}, df)["type"] == "bar"
    assert ask.fix_chart({"type": "bar", "x": "nope", "y": "n"}, df) == {"type": "line", "x": "month", "y": "n"}
    assert ask.fix_chart({"type": "bar", "x": "a", "y": "b"}, pd.DataFrame({"n": [1]}))["type"] == "table"


# ---- comparator ------------------------------------------------------------------------------------
def test_compare_modes():
    exp = pd.DataFrame({"a": ["x", "y"], "b": [1.0, 2.0]})
    assert compare(exp, pd.DataFrame({"name": ["y", "x"], "cnt": [2, 1], "extra": [9, 9]}), "set")[0]
    assert not compare(exp, pd.DataFrame({"name": ["y", "x"], "cnt": [2, 1]}), "ordered")[0]
    assert not compare(exp, pd.DataFrame({"name": ["x", "y"], "cnt": [1, 3]}), "set")[0]
    assert compare(pd.DataFrame({"t": ["NVDA"]}), pd.DataFrame({"ticker": ["NVDA", "AAPL"], "n": [12, 9]}), "top")[0]
    assert compare(pd.DataFrame({"v": [2.026]}), pd.DataFrame({"x": ["avg"], "v": [2.03]}), "scalar")[0]
    assert compare(pd.DataFrame({"a": [2.026], "b": [0.21]}),
                   pd.DataFrame({"grp": ["me", "ai"], "v": [2.03, 0.21], "n": [5, 9]}), "contains")[0]
    assert not compare(pd.DataFrame({"v": [5]}), pd.DataFrame(), "scalar")[0]
