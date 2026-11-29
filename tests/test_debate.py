"""Bull vs Bear debate: fact check, robust parsing, rounds, mock end-to-end, earnings/draw rules, challenge mode."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # noqa: E402
import db  # noqa: E402
import services as svc  # noqa: E402
from agents import analyst, debate, performance  # noqa: E402

SHEET = """Stock metrics: {"last_close": 150.6, "ret_1m_%": -30.12, "gross_margin": 0.7494, "vol_1y_ann_%": 55.0}
- Market cap: $3.6T vs peer median $702.6B
- Fwd P/E: 9.1x vs peer median 16.2x
Earnings: next report 2027-02-24 (after close); annual_income_statement_usd_millions {"2026": {"revenue": 215938.0}}"""


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """Never write test runs or ideas into the real firm.db."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")


@pytest.fixture
def index():
    return debate.sheet_index(SHEET)


# ---- fact check --------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "price 150.6",           # exact
    "down 30.1% in a month",  # rounding, sign ignored
    "1m return -30.12%",     # exact with sign
    "gross margin 74.9%",    # % vs fraction 0.7494
    "gross margin 75%",      # coarser rounding of the same
    "forward P/E 9.1x",      # x suffix
    "market cap $3.6T",      # suffix scaling
    "revenue $215.9B",       # B vs the sheet's USD millions (215938.0)
    "reports on 2027-02-24",  # dates
])
def test_numbers_found(text, index):
    assert debate.check_text(text, index)["status"] == "verified", text


@pytest.mark.parametrize("text", ["price 999.9", "revenue $300B", "reports on 2027-03-01", "margin 81.2%"])
def test_numbers_missing(text, index):
    r = debate.check_text(text, index)
    assert r["status"] == "unverified" and r["unmatched"]


def test_no_numbers_and_partial(index):
    assert debate.check_text("management is strong", index)["status"] == "no_numbers"
    r = debate.check_text("price 150.6 but target 400.25", index)
    assert r["status"] == "unverified" and r["matched"] == ["150.6"] and r["unmatched"] == ["400.25"]


def test_identifiers_are_not_numbers():
    nums, _ = debate.extract_numbers("MA50 and XLK beat Q3; RSI 38")
    assert [n["value"] for n in nums] == [38]


def test_fact_check_marks_arguments():
    cases = {"bull": {"arguments": [{"point": "a", "evidence": "price 150.6", "strength": 3}]},
             "bear": {"arguments": [{"point": "b", "evidence": "price 999.9", "strength": 3}]}}
    out = debate.fact_check(cases, [], SHEET)
    assert cases["bull"]["arguments"][0]["check"]["status"] == "verified"
    assert out["counts"] == {"verified": 1, "unverified": 1, "no_numbers": 0}
    assert out["unverified"][0]["side"] == "bear" and out["unverified"][0]["numbers"] == ["999.9"]


# ---- robust parsing ----------------------------------------------------------------------
@pytest.mark.parametrize("text", ["", "Sorry, I can't do that.", '{"stance": "bull", "arguments": [',
                                  "null", "[1, 2, 3]", '{"arguments": "not a list"}'])
def test_parse_case_degrades(text):
    c = debate.parse_case(text, "bull")
    assert c["stance"] == "bull" and c["arguments"] == [] and c["parse_error"]


def test_parse_case_cleans_types():
    text = ('Here is my case:\n```json\n{"headline": "Up", "confidence": "9", "arguments": ['
            '{"point": "A", "evidence": "x 1", "strength": "4"}, {"point": "", "evidence": "dropped"}, '
            '"a bare string", {"point": "B", "strength": null}, 7]}\n``` Hope that helps {not json}')
    c = debate.parse_case(text, "bear")
    assert c["confidence"] == 5 and c["headline"] == "Up" and not c["parse_error"]
    assert [a["point"] for a in c["arguments"]] == ["A", "a bare string", "B"]
    assert c["arguments"][0]["strength"] == 4 and c["arguments"][2]["strength"] == 3


def test_parse_case_salvages_truncated_reply():
    # what a reply cut off by max_tokens looks like: two complete arguments, the third cut mid-string
    text = ('{"stance": "bull", "headline": "Cheap \\"growth\\"", "arguments": ['
            '{"point": "A", "evidence": "fwd P/E 9.1x", "strength": 4}, '
            '{"point": "B", "evidence": "margin 66.1%", "strength": 3}, '
            '{"point": "C", "evidence": "beat rate 100.0% and')
    c = debate.parse_case(text, "bull")
    assert [a["point"] for a in c["arguments"]] == ["A", "B"] and not c["parse_error"]
    assert c["headline"] == 'Cheap "growth"'
    r = debate.parse_rebuttal('{"rebuttals": [{"against": "x", "response": "y", "evidence": "z"}, {"against": "q", "resp')
    assert len(r["rebuttals"]) == 1 and not r["parse_error"]


def test_analyst_interpretation_salvage():
    cut = '{"trend": "Down \\"hard\\"", "momentum": "weak", "valuation_vs_peers": "cheap at 9.1x vs 16'
    assert analyst._json(cut) == {"trend": 'Down "hard"', "momentum": "weak"}
    assert analyst._json('{"trend": "up"}') == {"trend": "up"} and analyst._json("") == {}


def test_parse_rebuttal_degrades():
    assert debate.parse_rebuttal("no json")["parse_error"]
    r = debate.parse_rebuttal('{"rebuttals": [{"against": "x", "response": "y"}, "junk"], "concessions": ["z", {}]}')
    assert len(r["rebuttals"]) == 1 and r["concessions"] == ["z"]


def test_parse_verdict():
    v = debate.parse_verdict("**View:** Bearish · **Conviction:** 2/5 · **Winner of the debate:** Bear")
    assert v == {"view": "Bearish", "conviction": 2, "winner": "Bear"}
    assert debate.parse_verdict("nothing") == {"view": None, "conviction": None, "winner": None}


@pytest.mark.parametrize("given, expected", [(None, config.DEBATE_ROUNDS if 1 <= config.DEBATE_ROUNDS <= 2 else 1),
                                             (1, 1), (2, 2), (3, 2), (99, 2), (0, 1), ("x", 1)])
def test_rounds_capped(given, expected):
    assert debate.clamp_rounds(given) == expected


# ---- mock end-to-end ---------------------------------------------------------------------
def test_mock_debate_end_to_end():
    r = debate.run("NVDA", rounds=2, mock=True)
    assert len(r["rebuttals"]) == 2 and set(r["cases"]) == {"bull", "bear"}
    assert r["fact_check"]["counts"]["unverified"] >= 1                       # the planted fake number
    assert any(debate.FAKE_NUMBER in "".join(u["numbers"]) for u in r["fact_check"]["unverified"])
    for section in ("## Verdict", "## Strongest bull arguments", "## Strongest bear arguments",
                    "## Where the debate was decided", "## Scenarios", "## What would change this view",
                    "## Data limitations"):
        assert section in r["note"]
    assert r["verdict"]["winner"] in ("Bull", "Bear", "Draw")
    assert r["usage"]["cost"] == 0 and r["steps"] == []


def test_service_logs_and_sends_with_debate_source():
    r = svc.run_debate("NVDA", mock=True)
    notes = svc.analyst_notes(True, limit=5, ticker="NVDA")
    n = next(x for x in notes if x["run_id"] == r["run_id"])
    assert n["mode"] == "debate" and n["cases"] and n["fact_check"]
    if r["proposal"]["action"] in ("BUY", "SELL"):
        assert svc.send_proposal(r["run_id"])
        src = db.connect().execute("SELECT source FROM ideas WHERE run_id=?", (r["run_id"],)).fetchone()["source"]
        assert src == "debate"
        assert not svc.send_proposal(r["run_id"])   # only once


def test_changes_section_when_previous_note_exists():
    prev = {"run_id": 1, "mode": "quick", "started_at": "2026-11-01T00:00:00", "view": "Neutral", "conviction": 2,
            "excerpt": "old"}
    r = debate.run("NVDA", mock=True, previous=prev)
    assert "## Changes since the last note" in r["note"] and r["previous_run_id"] == 1
    assert "## Changes since the last note" not in debate.run("NVDA", mock=True)["note"]


# ---- code rules ---------------------------------------------------------------------------
def test_earnings_rule_still_applied(monkeypatch):
    real = analyst.gather

    def gather_soon(ticker, mock=False):
        d = real(ticker, mock)
        d["research"]["earnings"].update(trading_days_until=1, next_date="2026-12-01", next_time="after close")
        return d
    monkeypatch.setattr(analyst, "gather", gather_soon)
    r = debate.run("NVDA", mock=True)
    assert "Earnings in 1 trading day (2026-12-01" in r["note"]
    if r["proposal"]["action"] != "NONE":
        assert r["proposal"]["conviction"] == 2 and r["proposal"]["earnings_rule"]
    assert "was 3/5 before the earnings rule" in r["note"]


def test_draw_forces_no_trade(monkeypatch):
    def judge(*a, **k):
        return ("## Verdict\nClose.\n\n**View:** Neutral · **Conviction:** 3/5 · **Winner of the debate:** Draw\n"
                '<proposal>{"action": "BUY", "conviction": 3, "thesis": "t", "evidence": ["a 1", "b 2"]}</proposal>')
    monkeypatch.setattr(debate, "_mock_judge", judge)
    r = debate.run("NVDA", mock=True)
    assert r["proposal"]["action"] == "NONE" and r["proposal"]["draw_rule"]


# ---- challenge mode -----------------------------------------------------------------------
@pytest.mark.parametrize("action, mine, theirs", [("BUY", "bull", "bear"), ("SELL", "bear", "bull")])
def test_challenge_debate_puts_thesis_on_my_side(action, mine, theirs):
    thesis = "Margins of 74.9% are far above peers."
    r = svc.challenge_idea("NVDA", action, thesis, mock=True, mode="debate", conviction=4)
    assert r["mode"] == "debate" and r["user_side"] == mine
    assert r["cases"][mine]["author"] == "you" and r["cases"][mine]["arguments"][0]["point"] == thesis
    assert r["cases"][theirs].get("author") != "you" and r["cases"][theirs]["arguments"]
    assert all(mine not in rnd for rnd in r["rebuttals"])   # your side is your own words, no AI rebuttal
    assert all(theirs in rnd for rnd in r["rebuttals"])


def test_scorecard_splits_analyst_modes():
    import pandas as pd

    rows = []
    for i, src in enumerate(["analyst", "analyst", "debate"]):
        rows.append({"id": i, "source": src, "status": "approved", "conviction": 3, "alpha_%": 1.0 + i,
                     "ret_%": 2.0, "beat_spy": True})
    card = performance.scorecard(pd.DataFrame(rows))
    assert card.loc["Analyst: quick note", "ideas"] == 2 and card.loc["Analyst: debate", "ideas"] == 1
    assert "Analyst: trade proposals" not in card.index
    assert card.loc["You: approved", "ideas"] == 3


def test_cost_estimate_prices():
    assert config.estimate_cost("claude-haiku-5-5", 1_000_000, 1_000_000) == pytest.approx(0.60)
    assert config.estimate_cost("claude-sonnet-5-5", 1_000_000, 0) == pytest.approx(2.0)
    assert config.estimate_cost("unknown-model", 0, 1_000_000) == pytest.approx(10.0)
    json.dumps(config.MODEL_PRICES)
