"""Public track record: builds from demo data, numbers match the scorecard, nothing private leaks, mock is refused."""
import json
import subprocess

import pandas as pd
import pytest

import config
from agents import performance
from analytics import demo
from publish import git_push
from publish import track_record as tr

NOW = pd.Timestamp("2026-11-29T06:00:00+00:00")


@pytest.fixture(scope="module")
def demo_inputs():
    return demo.track_record_inputs(today="2026-11-29")


def _secret_ideas(inputs):
    """Demo inputs with a private note on every decision and a fake order id."""
    ideas = [{**i, "decision_note": f"PRIVATE-NOTE-{i['id']}", "order_id": "ORDER-SECRET-123"} for i in inputs["ideas"]]
    return {**inputs, "ideas": ideas}


def test_builds_all_files_from_demo(tmp_path, demo_inputs):
    out = tr.build(demo_inputs, tmp_path, now=NOW)
    assert set(out["files"]) >= {"index.html", "data.json", "share.png", "weekly_post.md"}
    from PIL import Image
    assert Image.open(tmp_path / "share.png").size == (1200, 630)
    data = json.loads((tmp_path / "data.json").read_text(encoding="utf-8"))
    assert data["meta"]["demo"] is True and data["meta"]["since"] == demo_inputs["since"]
    assert len(data["curve"]) > 50 and data["monthly"]


def test_every_executed_trade_and_scored_idea_is_listed(tmp_path, demo_inputs):
    f = tr.facts(demo_inputs, now=NOW)
    executed = [i for i in demo_inputs["ideas"] if i["status"] == "executed"]
    assert f["kpis"]["trades"] == len(executed) == len(f["trades"])
    scored = demo_inputs["perf"]["scores"]["alpha_%"].notna().sum()
    assert len(f["scored_ideas"]) == scored
    html = tr.render_html(f)
    assert f"Trade log ({len(executed)} trades)" in html and demo_inputs["since"] in html


def test_data_json_matches_the_scorecard(tmp_path, demo_inputs):
    tr.build(demo_inputs, tmp_path, now=NOW)
    data = json.loads((tmp_path / "data.json").read_text(encoding="utf-8"))
    card = performance.scorecard(demo_inputs["perf"]["scores"])
    assert [r["group"] for r in data["scorecard"]] == list(card.index)
    for r in data["scorecard"]:
        c = card.loc[r["group"]]
        assert r["scored"] == c["scored"] and r["ideas"] == c["ideas"]
        assert r["avg_alpha_pct"] == pytest.approx(c["avg_alpha_%"]) and r["hit_rate_pct"] == pytest.approx(c["hit_rate_%"])
        assert (r["judge"] == "ok") == (c["scored"] >= tr.MIN_JUDGE)


def test_private_notes_excluded_by_default_and_opt_in(tmp_path, demo_inputs):
    inputs = _secret_ideas(demo_inputs)
    tr.build(inputs, tmp_path / "default", now=NOW)
    blob = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "default").glob("*") if p.suffix != ".png")
    assert "PRIVATE-NOTE" not in blob and "ORDER-SECRET" not in blob and "my_note" not in blob
    assert "thesis kept private" in blob                       # my own ideas' theses stay private too
    tr.build(inputs, tmp_path / "optin", show_notes=True, now=NOW)
    opt = (tmp_path / "optin" / "index.html").read_text(encoding="utf-8")
    assert "PRIVATE-NOTE" in opt and "ORDER-SECRET" not in opt


def test_keys_never_appear_and_no_dollar_amounts(tmp_path, demo_inputs, monkeypatch):
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "sk-ant-FAKEKEY-000")
    monkeypatch.setattr(config, "ALPACA_API_KEY", "PKFAKEALPACA000")
    monkeypatch.setattr(config, "ALPACA_SECRET_KEY", "FAKESECRET000")
    tr.build(demo_inputs, tmp_path, now=NOW)
    for p in tmp_path.iterdir():
        text = p.read_bytes().decode("latin-1")
        for secret in ("sk-ant-FAKEKEY-000", "PKFAKEALPACA000", "FAKESECRET000"):
            assert secret not in text
    data = json.loads((tmp_path / "data.json").read_text(encoding="utf-8"))
    assert not any(k in data["trades"][0] for k in ("qty", "value", "equity", "order_id", "decision_note"))


def test_html_has_disclaimer_and_demo_watermark(tmp_path, demo_inputs):
    tr.build(demo_inputs, tmp_path, now=NOW)
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "not financial advice" in html and "Past performance does not predict future results" in html
    assert "Alpaca (IEX feed)" in html and "Yahoo Finance" in html
    assert 'class="demo-banner"' in html and "[DEMO]" in html and 'body class="demo"' in html
    assert "DEMO DATA" in (tmp_path / "weekly_post.md").read_text(encoding="utf-8")
    assert "<script" not in html and "http://" not in html     # self-contained: no scripts, no external calls


def test_real_build_has_no_watermark(tmp_path, demo_inputs):
    tr.build({**demo_inputs, "demo": False}, tmp_path, now=NOW)
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "demo-banner" not in html.split("<style>")[0] + html.split("</style>")[1] and "[DEMO]" not in html


def test_mock_publish_refused_without_demo(monkeypatch):
    import services as svc

    with pytest.raises(tr.PublishRefused):
        svc.track_record_inputs(mock=True, demo=False)


def test_pure_helpers():
    assert tr.one_line("Strong demand. Margins expand.") == "Strong demand."
    assert len(tr.one_line("x" * 500)) == 160
    curve = pd.DataFrame({"Firm": [100, 102, 101, 105], "SPY": [100, 101, 103, 104]},
                         index=pd.to_datetime(["2026-09-29", "2026-09-30", "2026-10-01", "2026-10-30"]))
    m = tr.monthly_returns(curve)
    assert [r["month"] for r in m] == ["2026-09", "2026-10"]
    assert m[0]["firm_pct"] == pytest.approx(2.0) and m[1]["spy_pct"] == pytest.approx((104 / 101 - 1) * 100, abs=1e-3)
    closes = {"AAA": pd.Series([10.0, 12.0], index=pd.to_datetime(["2026-10-01", "2026-10-10"], utc=True)),
              "SPY": pd.Series([100.0, 101.0], index=pd.to_datetime(["2026-10-01", "2026-10-10"], utc=True))}
    ideas = [{"id": 1, "status": "executed", "action": "BUY", "ticker": "AAA", "fill_price": 10.0,
              "filled_at": "2026-10-01T15:00:00+00:00", "source": "research", "thesis": "t", "target_pct": 5.0},
             {"id": 2, "status": "executed", "action": "SELL", "ticker": "AAA", "fill_price": 11.0,
              "filled_at": "2026-10-05T15:00:00+00:00", "source": "manual", "thesis": "mine"}]
    t = tr.trade_log(ideas, closes, now=pd.Timestamp("2026-10-12", tz="UTC"))
    assert t[0]["state"] == "closed" and t[0]["return_pct"] == pytest.approx(10.0) and t[0]["size_pct"] == 5.0
    assert t[1]["thesis"].startswith("(my own idea")


# --------------------------------------------------------------------------
# git push helper (fake runner: no real git)
# --------------------------------------------------------------------------
def _runner(outputs):
    calls = []

    def run(args, cwd):
        calls.append(args)
        key = " ".join(args[1:3])
        rc, out = outputs.get(key, (0, ""))
        return subprocess.CompletedProcess(args, rc, out, "")
    run.calls = calls
    return run


def test_push_fails_clearly_without_remote(tmp_path):
    run = _runner({"rev-parse --is-inside-work-tree": (0, "true\n"), "remote": (0, "")})
    with pytest.raises(git_push.PushError, match="No git remote"):
        git_push.check(tmp_path, run)


def test_push_refuses_demo_build_and_commits_only_the_site(tmp_path, demo_inputs):
    site = tmp_path / "docs" / "track-record"
    tr.build(demo_inputs, site, now=NOW)
    run = _runner({"rev-parse --is-inside-work-tree": (0, "true\n"), "remote": (0, "origin\n")})
    with pytest.raises(git_push.PushError, match="DEMO"):
        git_push.check(tmp_path, run)
    tr.build({**demo_inputs, "demo": False}, site, now=NOW)
    assert git_push.check(tmp_path, run) == "origin"
    run2 = _runner({"status --short": (0, " M docs/track-record/index.html\n")})
    assert git_push.stage(tmp_path, run2) == [" M docs/track-record/index.html"]
    git_push.commit_and_push("msg", tmp_path, run2)
    commit = next(c for c in run2.calls if c[1] == "commit")
    assert commit[-2:] == ["--", git_push.SITE]
    assert all(c[-1] == git_push.SITE for c in run2.calls if c[1] in ("add", "commit"))
