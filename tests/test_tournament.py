"""Model lab: frozen-input hashing, mock contestants, cost cap and dry run, scoring, consistency, leaderboard order,
promote/rollback, and that the versioned prompt files are exactly what the agents use. No AI is ever called."""
import json

import pandas as pd
import pytest

import config
import prompts_lib
from agents import analyst, debate, research
from analytics import eval_sets, frozen
from analytics import tournament as tn


@pytest.fixture(scope="module")
def demo():
    return eval_sets.load_set("demo")


@pytest.fixture(scope="module")
def contestants():
    return tn.load_contestants()


# --------------------------------------------------------------------------
# Frozen inputs
# --------------------------------------------------------------------------
def test_hash_is_canonical_and_detects_changes():
    a = {"kind": "analyst", "ticker": "AAPL", "as_of": "2026-11-27", "fact_sheet": "x 1.5%"}
    b = dict(reversed(list(a.items())))                       # same content, other key order
    assert frozen.payload_hash(a) == frozen.payload_hash(b)
    assert frozen.payload_hash(a) != frozen.payload_hash({**a, "fact_sheet": "x 1.6%"})
    assert len(frozen.payload_hash(a)) == 64


def test_research_snapshot_round_trips_exactly(demo):
    p = next(i["payload"] for i in demo["inputs"] if i["kind"] == "research")
    df = frozen.snapshot_frame(p)
    again = frozen.research_payload(df, p["headlines"], p["as_of"], p["market"], p["max_ideas"])
    assert frozen.payload_hash(again) == frozen.payload_hash(p)


def test_pm_context_is_never_frozen():
    sheet = "Ticker: AAPL\nnumbers 1.2%\n\nExtra context supplied by the portfolio manager (treat as reliable):\nmy secret"
    p = frozen.analyst_payload("aapl", "2026-11-27", sheet)
    assert "my secret" not in p["fact_sheet"] and p["ticker"] == "AAPL"


def test_freeze_input_dedupes(tmp_path, monkeypatch):
    import db
    import services as svc

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    p = frozen.analyst_payload("MSFT", "2026-11-27", "sheet 3.4%")
    h1, h2 = svc.freeze_input(p), svc.freeze_input(p)
    assert h1 == h2 == frozen.payload_hash(p)
    assert db.connect().execute("SELECT COUNT(*) FROM eval_inputs").fetchone()[0] == 1


def test_set_file_integrity_check(tmp_path, demo):
    s = json.loads(json.dumps(demo))
    s["name"] = "tampered"
    s["inputs"][0]["payload"]["as_of"] = "1999-01-01"
    eval_sets.save_set(s, tmp_path)
    with pytest.raises(ValueError, match="no longer matches"):
        eval_sets.load_set("tampered", tmp_path)


def test_spread_covers_months_and_regimes():
    rows = [{"as_of": f"2026-{m:02d}-10", "payload": {"kind": "research", "market": {"label": r},
                                                      "snapshot": {"index": ["A"]}}}
            for m in (9, 10, 11) for r in ("Risk-on", "Risk-off") for _ in range(3)]
    picked = eval_sets.spread(rows, 6)
    assert len({(r["as_of"][:7], r["payload"]["market"]["label"]) for r in picked}) == 6


# --------------------------------------------------------------------------
# Prompts and contestants
# --------------------------------------------------------------------------
def test_v1_prompt_files_are_the_agents_prompts():
    assert research.SYSTEM_PROMPT == prompts_lib.load("research", "v1")
    assert analyst.THESIS_PROMPT == prompts_lib.load("analyst_thesis", "v1")
    assert debate.JUDGE_PROMPT == prompts_lib.load("debate_judge", "v1")
    assert "{max_ideas}" in prompts_lib.load("research", "v2")
    assert prompts_lib.load("analyst_thesis", "v9") == prompts_lib.load("analyst_thesis", "v1")   # fallback
    assert prompts_lib.versions("research") == ["v1", "v2"]


def test_contestants_parse_with_the_builtin_reader(contestants):
    text = tn.CONTESTANTS_PATH.read_text(encoding="utf-8")
    simple = tn.parse_simple_yaml(text)["contestants"]
    assert [c["name"] for c in simple] == [c["name"] for c in contestants]
    deb = next(c for c in simple if c["agent"] == "debate")
    assert deb["rounds"] == 1 and deb["judge_model"] == "claude-sonnet-5-5"


# --------------------------------------------------------------------------
# Mock runs, cost estimate, cap
# --------------------------------------------------------------------------
def _mock(c, payload, rep):
    return tn.MockLLM(c, payload, rep)


def test_mock_contestants_are_deterministic(demo, contestants):
    for c in contestants:
        inp = next(i for i in demo["inputs"] if i["kind"] == tn.KIND[c["agent"]])
        a = tn.run_one(c, inp["payload"], _mock(c, inp["payload"], 1))
        b = tn.run_one(c, inp["payload"], _mock(c, inp["payload"], 1))
        assert a["decisions"] == b["decisions"] and a["claims_unverified"] == b["claims_unverified"]
        assert a["input_tokens"] > 0 and a["cost"] > 0


def test_dry_run_estimate_counts_every_job(demo, contestants):
    est = tn.estimate(contestants, demo["inputs"])
    n_r = sum(i["kind"] == "research" for i in demo["inputs"])
    assert est["by_contestant"]["research_haiku_v1"]["jobs"] == n_r + min(n_r, tn.CONSISTENCY_INPUTS)
    assert est["by_contestant"]["research_sonnet_v1"]["cost"] > 10 * est["by_contestant"]["research_haiku_v1"]["cost"]
    assert 0.1 < est["total"] < 3


def test_cost_cap_stops_before_crossing(demo, contestants):
    stored = []
    res = tn.run(contestants, demo["inputs"], _mock, max_cost=0.02, on_output=lambda *a: stored.append(a))
    assert res["status"] == "stopped_at_cap" and res["skipped"] > 0 and res["spent"] <= 0.02
    assert len(stored) == res["done"]
    # interleaved: a capped run still has every research contestant on the first input
    first = demo["inputs"][0]["hash"]
    assert {c["name"] for c, inp, *_ in stored if inp["hash"] == first} >= \
        {c["name"] for c in contestants if c["agent"] == "research"}


def test_real_tournament_needs_confirmation_above_threshold(monkeypatch, tmp_path, demo):
    import db
    import services as svc

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(tn, "CONFIRM_ABOVE", 0.0)
    monkeypatch.setattr(tn, "anthropic_call", lambda *a: pytest.fail("no real call may happen"))
    r = svc.run_tournament("demo", mock=False, confirm=lambda est: False)
    assert r["status"] == "cancelled" and r["spent"] == 0.0


# --------------------------------------------------------------------------
# Scoring
# --------------------------------------------------------------------------
def _out(contestant, agent, h, rep, decisions, checked=4, unverified=0, fmt=1, cost=0.01, n_ideas=None):
    return {"id": hash((contestant, h, rep)) % 10**6, "contestant": contestant, "agent": agent, "input_hash": h,
            "as_of": "2026-10-01", "rep": rep, "format_ok": fmt, "parsed_ok": 1, "decisions": decisions,
            "n_ideas": len([d for d in decisions if d["action"] != "NONE"]) if n_ideas is None else n_ideas,
            "evidence_count": 2 * len(decisions), "claims_checked": checked, "claims_unverified": unverified,
            "cost": cost, "latency_s": 1.0, "error": None}


def D(t, a="BUY", c=3):
    return {"ticker": t, "action": a, "conviction": c}


def test_consistency_metric():
    rows = [_out("r", "research", "h1", 1, [D("A"), D("B")]), _out("r", "research", "h1", 2, [D("A"), D("C")]),
            _out("r", "research", "h2", 1, []), _out("r", "research", "h2", 2, []),
            _out("q", "analyst", "h3", 1, [D("X", "BUY", 4)]), _out("q", "analyst", "h3", 2, [D("X", "NONE", 2)])]
    c = tn.consistency(pd.DataFrame(rows)).set_index("contestant")
    assert c.loc["r", "consistency"] == pytest.approx((1 / 3 + 1) / 2) and c.loc["r", "pairs"] == 2
    assert c.loc["q", "consistency"] == 0.0 and c.loc["q", "conv_gap"] == 2


def test_leaderboard_ordering_and_tie_break():
    rows = [_out("good_cheap", "research", "h1", 1, [D("A")], cost=0.001),
            _out("good_dear", "research", "h1", 1, [D("A")], cost=0.05),
            _out("invents", "research", "h1", 1, [D("A")], unverified=2),
            _out("broken", "research", "h1", 1, [], checked=0, fmt=0)]
    b = tn.leaderboard(pd.DataFrame(rows))
    assert list(b["contestant"]) == ["good_cheap", "good_dear", "invents", "broken"]
    assert list(b["rank"]) == [1, 2, 3, 4]
    assert b.loc[b["contestant"] == "invents", "fact_check_%"].iloc[0] == pytest.approx(50.0)
    assert b.loc[b["contestant"] == "broken", "cost_per_idea"].isna().all()


def test_outcomes_use_the_as_of_close():
    days = pd.bdate_range("2026-09-01", periods=60, tz="UTC")
    bars = pd.DataFrame([{"symbol": s, "timestamp": d, "close": (100 + k) if s == "A" else 100.0}
                         for s in ("A", "SPY") for k, d in enumerate(days)])
    rows = [_out("r", "research", "h1", 1, [D("A", "BUY", 4)])]
    rows[0]["as_of"] = days[10].strftime("%Y-%m-%d")
    o = tn.decision_outcomes(pd.DataFrame(rows), bars, (5,))
    assert o["alpha_5"].iloc[0] == pytest.approx((115 / 110 - 1) * 100, abs=1e-3)


def test_demo_tournament_end_to_end(demo, contestants):
    stored = []

    def keep(c, inp, rep, out):
        stored.append({**out, "id": len(stored), "contestant": c["name"], "agent": c["agent"], "input_hash": inp["hash"],
                       "as_of": inp["as_of"], "rep": rep})
    res = tn.run(contestants, demo["inputs"], _mock, max_cost=10, on_output=keep)
    assert res["status"] == "done"
    b = tn.leaderboard(pd.DataFrame(stored))
    assert len(b) == len(contestants) and b["consistency"].notna().all()
    haiku = b.set_index("contestant").loc["research_haiku_v1", "fact_check_%"]
    sonnet = b.set_index("contestant").loc["research_sonnet_v1", "fact_check_%"]
    assert haiku < sonnet                       # the mock 'cheap' model invents numbers more often
    run_row = {"created_at": "2026-11-30T00:00:00", "set_name": "demo", "status": "done", "spent": 0.1, "max_cost": 1.0}
    md = tn.report_md(run_row, b, 0.8, mock=True, live_share=0)
    assert "MOCK RUN" in md and "Look-ahead risk" in md and "| 1 |" in md


# --------------------------------------------------------------------------
# Promote / rollback
# --------------------------------------------------------------------------
def test_promote_and_rollback(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MODEL_SETTINGS_PATH", tmp_path / "model_settings.json")
    default = config.agent_model("research")
    config.promote("research", "claude-haiku-5-5", "v2", "research_haiku_v2", at="t1")
    assert config.agent_model("research") == "claude-haiku-5-5" and config.prompt_version("research") == "v2"
    config.promote("research", "claude-sonnet-5-5", "v2", "research_sonnet_v2", at="t2")
    assert config.rollback("research")["contestant"] == "research_haiku_v2"
    assert config.agent_model("research") == "claude-haiku-5-5"
    assert config.rollback("research") is None
    assert config.agent_model("research") == default and config.prompt_version("research") == "v1"
    with pytest.raises(ValueError):
        config.rollback("research")
    config.promote("debate", "claude-haiku-5-5", "v1", "d", judge_model="claude-haiku-5-5")
    assert config.agent_model("debate", "judge_model") == "claude-haiku-5-5"
    assert not (tmp_path / ".env").exists()
