"""Learning space: content validation, progress and streaks, missions, tutor retrieval, guardrails, mock AI."""
import json
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import db  # noqa: E402
import learn  # noqa: E402
import services as svc  # noqa: E402
from agents import explainer, tutor  # noqa: E402


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "learn.db")


@pytest.fixture(scope="module")
def content():
    return learn.load_lessons(), learn.load_glossary(), learn.load_missions()


# ---- content -------------------------------------------------------------------------------
def test_all_content_valid(content):
    lessons, glossary, missions = content
    assert learn.validate(lessons, glossary, missions) == []


def test_content_size_and_modules(content):
    lessons, glossary, missions = content
    assert len(lessons) >= 30 and len(glossary) >= 80 and 6 <= len(missions) <= 10
    assert {x["module"] for x in lessons} == set(learn.MODULES)
    for x in lessons:
        assert 3 <= len(x["quiz"]) <= 5
        assert all(sum(o.get("correct") is True for o in q["options"]) == 1 for q in x["quiz"])
        assert "Worked example" in x["body"] and "Key takeaways" in x["body"]


def test_glossary_has_the_terms_the_app_uses(content):
    _, glossary, _ = content
    for key in ("pe", "forward_pe", "eps", "market_cap", "beta", "rsi", "macd", "drawdown", "sharpe_ratio", "alpha",
                "slippage", "etf", "vix", "ten_year_yield", "gross_margin", "free_cash_flow", "dividend_yield",
                "debt_to_equity", "stop_loss", "diversification", "hit_rate", "fact_check", "conviction"):
        assert key in glossary, key


def test_validator_catches_problems(tmp_path):
    bad = tmp_path / "x1-bad.md"
    bad.write_text("---\nid: x1-bad\ntitle: Bad\nlevel: expert\nminutes: 99\nmodule: M9\nprerequisites: [nope]\n"
                   "glossary_terms: [not_a_term]\ntry_it: Nowhere||\n---\nNo takeaways here.\n\n```quiz\n"
                   '[{"question": "Q?", "options": [{"text": "a", "correct": true, "why": "w"}, '
                   '{"text": "b", "correct": true, "why": "w"}]}]\n```\n', encoding="utf-8")
    problems = " | ".join(learn.validate(learn.load_lessons(tmp_path), {}, []))
    for needle in ("unknown module", "level must be", "minutes", "prerequisite", "glossary term", "Key takeaways",
                   "try_it page", "3-5 questions", "exactly one correct"):
        assert needle in problems, needle


def test_front_matter_parsing():
    meta, body = learn.parse_front_matter('---\nid: a\ntitle: "Colon: inside"\nminutes: 5\nlist: [x, y]\n'
                                          'empty: []\n---\nBody')
    assert meta == {"id": "a", "title": "Colon: inside", "minutes": 5, "list": ["x", "y"], "empty": []}
    assert body == "Body"
    assert learn.parse_try_it("Workspace|SPY|Technicals") == {"page": "Workspace", "ticker": "SPY", "tab": "Technicals"}
    assert learn.parse_try_it("Portfolio||") == {"page": "Portfolio", "ticker": None, "tab": None}


# ---- progress -------------------------------------------------------------------------------
def test_quiz_scoring_completion_and_progress(content):
    lessons, _, _ = content
    x = lessons[0]
    right = [next(i for i, o in enumerate(q["options"]) if o["correct"]) for q in x["quiz"]]
    wrong = [(r + 1) % len(q["options"]) for r, q in zip(right, x["quiz"])]
    assert learn.record_quiz(x["id"], x["quiz"], wrong)[2] is False
    assert not (learn.progress().get(x["id"]) or {}).get("completed_at")
    score, total, passed = learn.record_quiz(x["id"], x["quiz"], right)
    assert (score, total, passed) == (len(right), len(right), True)
    p = learn.progress()[x["id"]]
    assert p["completed_at"] and p["attempts"] == 2 and p["best"] == 1.0
    assert learn.score_quiz(x["quiz"], [None] * len(right)) == (0, len(right))


def test_module_progress_next_and_continue(content):
    lessons, _, _ = content
    assert learn.next_lesson(lessons, {})["id"] == lessons[0]["id"]
    learn.mark_completed(lessons[0]["id"])
    learn.mark_opened(lessons[2]["id"])
    prog = learn.progress()
    assert learn.next_lesson(lessons, prog)["id"] == lessons[1]["id"]
    assert learn.continue_lesson(lessons, prog)["id"] == lessons[2]["id"]
    assert learn.module_progress(lessons, prog)["M1"][0] == 1


def test_streak():
    days = {"2026-11-27", "2026-11-28", "2026-11-29", "2026-11-25"}
    assert learn.streak(days, today=date(2026, 11, 29)) == 3
    assert learn.streak(days, today=date(2026, 11, 30)) == 3          # yesterday still counts
    assert learn.streak(days, today=date(2026, 12, 2)) == 0
    assert learn.streak(set(), today=date(2026, 11, 29)) == 0


def test_settings_roundtrip():
    assert learn.get_setting("beginner_mode", "1") == "1"
    learn.set_setting("beginner_mode", "0")
    assert learn.get_setting("beginner_mode") == "0"


# ---- missions (mock data) ----------------------------------------------------------------------
def test_missions_start_incomplete(content):
    _, _, missions = content
    st = learn.mission_status(missions, mock=True, watchlist=["AAPL", "MSFT"])
    assert all(not m["done"] for m in st)


def test_mission_checks_complete_with_activity(content):
    lessons, _, missions = content
    by_id = {m["id"]: m for m in missions}
    conn = db.connect()
    # own idea at 2% and a rejection with a note
    iid = svc.submit_manual_idea("AAPL", "BUY", "Test thesis", 3, "% of portfolio", 2, False, mock=True)
    conn.execute("UPDATE ideas SET status='rejected', decision_note='too volatile' WHERE id=?", (iid,))
    conn.commit()
    # a debate run with a comment, and a weekly report
    run_id = db.log_run(conn, "debate", None, True, {}, json.dumps({"ticker": "AAPL"}))
    learn.save_note_comment(run_id, "I agree with the bear case.")
    db.log_run(conn, "reporting", None, True, {}, json.dumps({"period": "weekly"}))
    st = {m["id"]: m for m in learn.mission_status(missions, mock=True, lessons=lessons,
                                                     watchlist=["AAPL", "JPM", "XOM", "SPY"])}
    for mid in ("spread-out", "small-and-sensible", "just-say-no", "think-for-yourself", "hear-both-sides",
                "weekly-review"):
        assert st[mid]["done"], mid
    assert "Energy" in st["spread-out"]["detail"]
    # the same activity in REAL mode doesn't count (missions follow the current data mode)
    real = {m["id"]: m for m in learn.mission_status(missions, mock=False, lessons=lessons, watchlist=[])}
    assert not real["just-say-no"]["done"] and not real["hear-both-sides"]["done"]
    assert by_id["first-steps"]["check"]["module"] == "M1" and not st["first-steps"]["done"]


def test_mission_check_failure_is_not_done():
    def boom(t):
        raise RuntimeError("no data")
    m = [{"id": "x", "title": "t", "description": "d", "lesson": "m1-01-what-is-a-stock", "badge": "b",
          "check": {"type": "watchlist_sectors", "min": 3}}]
    st = learn.mission_status(m, mock=True, profile_fn=boom, watchlist=["AAPL"])
    assert st[0]["done"] is False


def test_note_comment_needs_text():
    with pytest.raises(ValueError):
        learn.save_note_comment(1, "   ")


# ---- tutor retrieval ----------------------------------------------------------------------------
QUESTIONS = {
    "What's the difference between an ETF and a stock?": "m1-03-etfs-and-index-funds",
    "what does p/e mean": "m2-04-pe-ratio",
    "Is a high RSI bad?": "m3-05-rsi-and-macd",
    "how big should my position be": "m4-02-position-sizing",
    "what is the VIX": "m5-03-vix",
    "why keep cash": "m4-05-why-keep-cash",
    "what is a stop loss": "m4-03-stop-losses",
    "why do interest rates matter for stocks": "m5-02-interest-rates",
    "I keep buying stocks after they go up a lot": "m6-01-fomo",
    "how do I know if the AI is wrong": "m7-03-judging-ai-output",
    "what is diversification": "m4-01-diversification",
    "what does market cap mean": "m2-01-market-cap",
}


@pytest.fixture(scope="module")
def index(content):
    lessons, glossary, _ = content
    return tutor.Index(tutor.build_corpus(lessons, glossary))


@pytest.mark.parametrize("question, lesson_id", list(QUESTIONS.items()))
def test_tutor_retrieval(index, question, lesson_id):
    assert tutor.best_lesson(index.search(question)) == lesson_id


def test_tutor_no_match(index):
    assert index.search("zzzz qqqq") == []


def test_mock_tutor_answer_cites_lesson(content):
    out = svc.tutor_answer("What is a stop loss?", [], None, mock=True)
    assert "MOCK" in out["text"] and "Stop-losses" in out["text"] and out["lesson_id"] == "m4-03-stop-losses"
    assert out["usage"] == {}
    row = db.connect().execute("SELECT agent FROM runs WHERE agent='tutor'").fetchone()
    assert row is not None


# ---- guardrails and Explain -----------------------------------------------------------------------
@pytest.mark.parametrize("prompt", [tutor.SYSTEM, explainer.SYSTEM])
def test_prompts_contain_education_guardrail(prompt):
    assert learn.EDU_GUARDRAIL in prompt
    for phrase in ("EDUCATION ONLY", "Never tell the user what they personally should buy",
                   "Never predict prices", "licensed adviser"):
        assert phrase in prompt


def test_explainer_prompt_has_three_parts():
    for part in ("What the numbers say", "What they don't tell you", "A question to ask yourself"):
        assert part in explainer.SYSTEM


def test_mock_explain_is_cached(content):
    facts = {"pe_ttm": 30.1, "beta": 1.2}
    first = svc.explain("NVDA key statistics", facts, ["pe", "beta"], mock=True)
    assert not first["cached"] and "MOCK" in first["text"] and "P/E" in first["text"]
    second = svc.explain("NVDA key statistics", facts, ["pe", "beta"], mock=True)
    assert second["cached"] and second["text"] == first["text"]
    third = svc.explain("NVDA key statistics", {**facts, "beta": 1.3}, ["pe"], mock=True)   # new data -> new answer
    assert not third["cached"]


def test_empty_or_cut_off_explanations_are_not_cached(monkeypatch):
    calls = []

    def fake(tile, facts, entries, mock=False):
        calls.append(1)
        return ("", {"model": "claude-haiku-5-5", "input_tokens": 900, "output_tokens": 300, "stop_reason": "max_tokens"})
    monkeypatch.setattr(explainer, "explain", fake)
    monkeypatch.setattr(svc.config, "ANTHROPIC_API_KEY", "test")
    first = svc.explain("T", {"a": 1}, [], mock=False)
    assert "try again" in first["text"] and not first["cached"]
    second = svc.explain("T", {"a": 1}, [], mock=False)
    assert not second["cached"] and len(calls) == 2           # a bad answer is never reused
    spend = db.connect().execute("SELECT COUNT(*) FROM runs WHERE agent='explain' AND mock=0").fetchone()[0]
    assert spend == 2                                         # but both calls are logged, so the cost counts


def test_plain_call_options_per_model():
    import config

    assert config.plain_call_options("claude-haiku-5-5") == {"thinking": {"type": "disabled"},
                                                              "output_config": {"effort": "low"}}
    assert config.plain_call_options("claude-sonnet-5-5")["thinking"] == {"type": "between_tools"}
    assert "thinking" not in config.plain_call_options("claude-opus-5-5")   # can't disable thinking there
    assert config.plain_call_options("claude-haiku-4-5") == {}


def test_disclaimer_text():
    assert "not financial advice" in learn.DISCLAIMER and "licensed adviser" in learn.DISCLAIMER
