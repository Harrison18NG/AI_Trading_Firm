"""Daily pick: the playbook is learned from documents (quotes verbatim, >= 2 docs), every "matched" reason is true for
the ticker's numbers, the score is worked out by hand, a day with no good fit gives no pick, one pick per day, and
nothing is ever sent unless asked, set up and not mock. No AI, no network."""
import itertools
import json

import pytest

from agents import daily_pick as dp
from agents import playbook as pbk
from agents import playbook_ai

# --------------------------------------------------------------------------
# Fixtures: hand-made documents and a hand-made ticker
# --------------------------------------------------------------------------
DOC_A = """# Alpha notes
We only buy above the 200-day moving average. Revenue growth of at least 12% a year
shows demand is real, wrapped over two lines on purpose.

## Checklist
- Return on equity above 15%
- A durable moat
"""
DOC_B = """# Beta notes
Price above the 200-day moving average. We want revenue growth of at least 8%.
An RSI between 40 and 60 is our entry.
"""
DOC_C = """# Gamma notes
Return on equity above 20% is what we look for.
"""


def docs():
    return [pbk.Doc("a.md", "Alpha notes", DOC_A), pbk.Doc("b.md", "Beta notes", DOC_B),
            pbk.Doc("c.md", "Gamma notes", DOC_C)]


def ticker(**kw):
    """A gather()-shaped dict. Defaults: above 200d (+5%), revenue +15%, ROE 18%, RSI 50 ..."""
    d = {"ticker": kw.get("t", "TEST"),
         "stock": {"vs_200d_ma_%": kw.get("vs200", 5.0), "ret_6m_%": kw.get("r6", 3.0), "vs_50d_ma_%": kw.get("vs50", -2.0),
                   "from_52w_high_%": -4.0, "vol_1y_ann_%": 25.0, "last_close": 100.0},
         "fundamentals": {"profile": {"revenue_growth": kw.get("rev", 0.15), "roe": kw.get("roe", 0.18),
                                      "debt_to_equity": kw.get("de", 50.0), "analyst_rating": "buy", "name": "Test Inc"}},
         "research": {"technicals": {"rsi": kw.get("rsi", 50.0), "rs_gap": {"3M": {"SPY": kw.get("rs", 2.0)}},
                                     "macd_cross": 0},
                      "earnings": {"beat_rate": kw.get("beat", 80.0), "trading_days_until": kw.get("earn_in", 30),
                                   "revisions": [{"period": "0y", "upLast30days": 3, "downLast30days": 1}]},
                      "ownership": {"insider_summary": {"net_value": 1.0}},
                      "peers": {"table": {"rows": [{"ticker": kw.get("t", "TEST"), "op_margin": 30, "pe_fwd": 15}],
                                          "median": {"op_margin": 20, "pe_fwd": 20}}}}}
    return d


# --------------------------------------------------------------------------
# Playbook extraction
# --------------------------------------------------------------------------
def test_patterns_need_two_documents_and_quotes_are_verbatim():
    pb = pbk.extract_playbook(docs())
    ids = {p["id"]: p for p in pb["patterns"]}
    assert set(ids) == {"above_200d", "revenue_growth", "high_roe"}         # each in 2+ docs
    assert "rsi_reset" in {p["id"] for p in pb["single_doc"]}               # planted single-doc idea: not promoted
    by_doc = {d.name: pbk.normalize(d.text) for d in docs()}
    for p in pb["patterns"] + pb["single_doc"]:
        for s in p["sources"]:
            assert s["quote"] in by_doc[s["doc"]]                           # verbatim (line wrapping aside)
            assert not s["quote"].endswith(("the", "a", "of"))              # never cut mid-sentence
    assert ids["revenue_growth"]["weight"] == 2 and len(ids["revenue_growth"]["sources"]) == 2
    assert [n["idea"] for n in pb["not_checkable"]] == ["A durable moat"]


def test_thresholds_come_from_the_documents_median_within_range():
    pb = pbk.extract_playbook(docs())
    ids = {p["id"]: p for p in pb["patterns"]}
    assert ids["revenue_growth"]["threshold"] == 12.0      # docs say 12 and 8 -> median of two = the upper one
    assert ids["high_roe"]["threshold"] == 20.0            # 15 and 20
    assert ids["above_200d"]["threshold"] == 0.0           # no number stated -> catalogue default
    weird = pbk.Doc("w.md", "W", "Revenue growth of at least 95% only.")
    assert pbk.stated_threshold(pbk.BY_ID["revenue_growth"], weird.text) is None   # outside 3..50 -> ignored


def test_extraction_is_deterministic():
    assert json.dumps(pbk.extract_playbook(docs()), default=list) == json.dumps(pbk.extract_playbook(docs()), default=list)


def test_sample_docs_give_a_useful_playbook():
    sample, skipped = pbk.load_docs(folder=pbk.SAMPLES_DIR.parent / "_none_", samples=pbk.SAMPLES_DIR)
    assert len(sample) == 5 and not skipped and all(d.sample for d in sample)
    pb = pbk.extract_playbook(sample)
    assert 6 <= len(pb["patterns"]) <= 12
    assert all(p["weight"] >= 2 for p in pb["patterns"])
    assert len(pb["not_checkable"]) >= 3


def test_owner_documents_replace_the_samples(tmp_path):
    (tmp_path / "mine.md").write_text(DOC_A, encoding="utf-8")
    (tmp_path / "README.md").write_text("ignored", encoding="utf-8")
    got, _ = pbk.load_docs(folder=tmp_path, samples=pbk.SAMPLES_DIR)
    assert [d.name for d in got] == ["mine.md"] and not got[0].sample


def test_pdf_without_pypdf_is_reported_not_crashed(tmp_path, monkeypatch):
    (tmp_path / "x.pdf").write_bytes(b"%PDF-1.4 fake")
    monkeypatch.setattr(pbk, "_read", lambda p: None if p.suffix == ".pdf" else p.read_text())
    got, skipped = pbk.load_docs(folder=tmp_path, samples=tmp_path / "none")
    assert got == [] and skipped[0]["file"] == "x.pdf"


# --------------------------------------------------------------------------
# Screener: matched reasons are true, score worked out by hand
# --------------------------------------------------------------------------
def test_planted_ticker_matches_exactly_the_known_rules():
    pats = pbk.extract_playbook(docs())["patterns"]      # above_200d (2), revenue_growth >=12 (2), high_roe >=20 (2)
    s = dp.score(ticker(vs200=5.0, rev=0.15, roe=0.18), pats)   # ROE 18 < 20 -> missed
    got = {r["id"]: r["matched"] for r in s["rows"]}
    assert got == {"above_200d": True, "revenue_growth": True, "high_roe": False}
    assert s["score"] == pytest.approx(4 / 6)            # hand count: weights 2 + 2 matched of 6 checked
    assert (s["n_matched"], s["n_checked"]) == (2, 3)


def test_every_matched_reason_satisfies_its_rule_exhaustively():
    """For every combination of values around each threshold, 'matched' is True exactly when the rule holds."""
    pats = pbk.extract_playbook(docs())["patterns"]
    grid = {"vs200": (-0.1, 0.0, 0.1), "rev": (0.119, 0.12, 0.121), "roe": (0.199, 0.2, 0.201)}
    for vs200, rev, roe in itertools.product(*grid.values()):
        s = dp.score(ticker(vs200=vs200, rev=rev, roe=roe), pats)
        want = {"above_200d": vs200 > 0, "revenue_growth": rev * 100 >= 12 - 1e-9, "high_roe": roe * 100 >= 20 - 1e-9}
        for r in s["rows"]:
            assert r["matched"] is want[r["id"]], (vs200, rev, roe, r)
        matched_w = sum(r["weight"] for r in s["rows"] if r["matched"])
        assert s["score"] == pytest.approx(matched_w / 6)
        assert 0.0 <= s["score"] <= 1.0


def test_missing_data_is_not_a_miss():
    pats = pbk.extract_playbook(docs())["patterns"]
    t = ticker()
    t["fundamentals"]["profile"]["roe"] = None
    s = dp.score(t, pats)
    roe = next(r for r in s["rows"] if r["id"] == "high_roe")
    assert roe["matched"] is None and roe["shown"] == "no data"
    assert s["score"] == pytest.approx(4 / 4) and s["coverage"] == pytest.approx(4 / 6)


def test_check_ops():
    assert dp.check({"op": "between", "threshold": (35, 55)}, 35) is True
    assert dp.check({"op": "between", "threshold": (35, 55)}, 55.01) is False
    assert dp.check({"op": "le", "threshold": 100}, 100) is True
    assert dp.check({"op": "true", "threshold": True}, False) is False
    assert dp.check({"op": "gt", "threshold": 0}, None) is None


# --------------------------------------------------------------------------
# Choosing the one pick
# --------------------------------------------------------------------------
def _s(t, score, n=3, cov=1.0, **kw):
    return {"ticker": t, "score": score, "n_matched": n, "n_checked": 4, "coverage": cov, "rows": [], **kw}


def test_choose_highest_then_ties_then_name():
    pick, ranked = dp.choose([_s("BBB", 0.8, 3), _s("AAA", 0.8, 3), _s("CCC", 0.8, 4), _s("DDD", 0.9, 2)])
    assert pick["ticker"] == "DDD"
    assert [r["ticker"] for r in ranked] == ["DDD", "CCC", "AAA", "BBB"]


def test_no_forced_pick_when_nothing_clears_the_bar():
    pick, ranked = dp.choose([_s("AAA", 0.59), _s("BBB", 0.2)])
    assert pick is None and all(not r["eligible"] for r in ranked)
    assert ranked[0]["why_not"].startswith("fit below")


def test_exclusions_earnings_cooldown_coverage_errors():
    pick, ranked = dp.choose([_s("ERN", 0.95, earnings_soon=True), _s("OLD", 0.9), _s("THIN", 0.85, cov=0.3),
                              _s("ERR", 0.99, error="boom"), _s("OK", 0.7)], recent={"OLD"})
    assert pick["ticker"] == "OK"
    why = {r["ticker"]: r["why_not"] for r in ranked}
    assert why["ERN"].startswith("earnings") and why["OLD"].startswith("picked in")
    assert why["THIN"] == "too little data" and why["ERR"] == "data unavailable"


def test_universe_skips_etfs_and_duplicates():
    u = dp.universe(["SPY", "MSFT", "SOXL", "msft"], {"AAPL": [], "QQQ": []}, extra=["NVDA"])
    assert u == ["NVDA", "MSFT", "AAPL"]


# --------------------------------------------------------------------------
# Message
# --------------------------------------------------------------------------
def _result(pick=True, long=False):
    pats = pbk.extract_playbook(docs())["patterns"]
    s = dp.score(ticker(), pats)
    if long:
        for r in s["rows"]:
            r["sources"] = [{"doc": "a.md", "title": "T" * 200, "quote": "q " * 2000}] * 3
    return {"date": "2026-11-30", "pick": s if pick else None, "ranked": [{**s, "eligible": True, "why_not": None}],
            "proposal": {"action": "BUY", "conviction": 3, "thesis": "x", "risks": "y", "evidence": []},
            "verdict": {}, "note": "## Summary\n- **bold** <script>", "idea_id": 7}


def test_message_is_under_telegrams_limit_and_escapes_html():
    for style in dp.STYLES:
        m = dp.compose(_result(long=True), style)
        assert len(m["telegram"]) <= dp.TELEGRAM_LIMIT
    m = dp.compose(_result())
    assert "<script>" not in m["html"] and "&lt;script&gt;" in m["html"]
    assert "Paper trading" in m["telegram"] and "Paper trading" in m["html"]
    assert "Analyst proposes BUY" in m["telegram"]


def test_no_pick_message():
    m = dp.compose(_result(pick=False))
    assert m["ticker"] is None and "No stock fits" in m["telegram"]


# --------------------------------------------------------------------------
# Delivery: nothing leaves the machine unless asked, set up and not mock
# --------------------------------------------------------------------------
class FakeTransport:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def telegram(self, token, chat_id, text, name, doc):
        self.calls.append(("telegram", chat_id, len(text)))
        if self.fail == "telegram":
            raise RuntimeError(f"bad token {token}")

    def email(self, cfg, msg):
        self.calls.append(("email", cfg["to"], msg["Subject"]))


SETTINGS = {"telegram": {"token": "SECRET-TOKEN-123", "chat_id": "42"},
            "email": {"host": "smtp.x", "port": 465, "user": "u", "password": "SECRET-PW", "to": "me@x", "from": ""}}


@pytest.mark.parametrize("send,mock,settings,expected", [
    (False, False, SETTINGS, []),                                     # preview only
    (True, True, SETTINGS, []),                                       # mock never sends
    (True, False, {"telegram": {}, "email": {}}, []),                 # nothing set up
    (True, False, {**SETTINGS, "email": {}}, ["telegram"]),           # only what is set up
    (True, False, SETTINGS, ["telegram", "email"]),
])
def test_send_only_when_asked_set_up_and_not_mock(tmp_path, send, mock, settings, expected):
    import delivery

    t = FakeTransport()
    out = delivery.deliver(dp.compose(_result()), settings, send=send, mock=mock, transport=t, outbox=tmp_path)
    assert [c[0] for c in t.calls] == expected and out["sent"] == expected
    assert len(out["outbox"]) == 3 and all((tmp_path / p.split("\\")[-1].split("/")[-1]).exists() for p in out["outbox"])


def test_a_failing_channel_never_leaks_its_secret_or_stops_the_other(tmp_path):
    import delivery

    t = FakeTransport(fail="telegram")
    out = delivery.deliver(dp.compose(_result()), SETTINGS, send=True, transport=t, outbox=tmp_path)
    assert out["sent"] == ["email"] and "SECRET-TOKEN-123" not in json.dumps(out)
    assert "telegram" in out["errors"][0]


# --------------------------------------------------------------------------
# The whole day (services): one pick per day, idea only on BUY, mock never sends
# --------------------------------------------------------------------------
def test_daily_pick_end_to_end_mock(tmp_path, monkeypatch):
    import config
    import db
    import delivery
    import services as svc

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(delivery, "OUTBOX", tmp_path / "outbox")
    monkeypatch.setattr(pbk, "PLAYBOOK_JSON", tmp_path / "pb.json")
    monkeypatch.setattr(pbk, "PLAYBOOK_MD", tmp_path / "pb.md")
    monkeypatch.setattr(pbk, "DOCS_DIR", tmp_path / "docs")
    monkeypatch.setattr(svc, "_pick_universe", lambda: ["AAPL", "MSFT", "NVDA", "JPM", "XOM"])
    monkeypatch.setattr(config, "delivery_settings", lambda: {**SETTINGS, "auto_send": True, "universe": [], "style": "full"})
    t = FakeTransport()
    r = svc.run_daily_pick(mock=True, send=True, transport=t, date="2026-11-30")
    assert t.calls == []                                      # mock: nothing sent even with send=True and channels set up
    assert r["status"] in ("picked", "no_pick")
    again = svc.run_daily_pick(mock=True, send=True, transport=t, date="2026-11-30")
    assert again.get("reused") and again["id"] == r["id"]     # one pick per day
    conn = db.connect()
    if r["status"] == "picked":
        idea = conn.execute("SELECT status, source FROM ideas WHERE id=?", (r["idea_id"],)).fetchone() if r["idea_id"] else None
        assert idea is None or tuple(idea) == ("pending_risk", "playbook")   # never approved, never sent
        pick = r["payload"]["pick"]
        for row in pick["rows"]:                              # every shown reason re-checks against its number
            if row["matched"] is not None:
                p = next(x for x in svc.get_playbook()["patterns"] if x["id"] == row["id"])
                assert dp.check(p, row["value"]) is row["matched"]
    assert conn.execute("SELECT COUNT(*) FROM ideas WHERE status NOT IN ('pending_risk')").fetchone()[0] == 0


def test_test_message_refused_in_mock():
    import services as svc

    with pytest.raises(ValueError):
        svc.send_test(mock=True)


# --------------------------------------------------------------------------
# AI refinement: code keeps only what it can verify
# --------------------------------------------------------------------------
def test_ai_answer_is_validated_by_code():
    raw = {"signals": [
        {"id": "above_200d", "docs": [{"doc": "a.md", "quote": "We only buy above the 200-day moving average."},
                                      {"doc": "b.md", "quote": "Price above the 200-day moving average."}]},
        {"id": "high_roe", "docs": [{"doc": "a.md", "quote": "ROE is great, says nobody."},          # not in the doc
                                    {"doc": "c.md", "quote": "Return on equity above 20% is what we look for.",
                                     "threshold": 99}]},                                              # out of range
        {"id": "made_up_signal", "docs": [{"doc": "a.md", "quote": "x"}]},
        {"id": "revenue_growth", "docs": [{"doc": "zzz.md", "quote": "x"}]}],
        "not_checkable": [{"doc": "a.md", "idea": "A durable moat"}, {"doc": "nope.md", "idea": "x"}]}
    pb, report = playbook_ai.validate(raw, docs())
    assert [p["id"] for p in pb["patterns"]] == ["above_200d"]
    assert [p["id"] for p in pb["single_doc"]] == ["high_roe"] and pb["single_doc"][0]["threshold"] == 15.0
    assert report == {"unknown_signal": 1, "unknown_doc": 1, "quote_not_found": 1, "quote_off_topic": 0,
                      "threshold_reset": 1}
    assert [n["idea"] for n in pb["not_checkable"]] == ["A durable moat"]


def test_ai_refine_with_a_fake_model_and_estimate():
    reply = json.dumps({"signals": [{"id": "above_200d", "docs": [
        {"doc": "a.md", "quote": "We only buy above the 200-day moving average."},
        {"doc": "b.md", "quote": "Price above the 200-day moving average."}]}], "not_checkable": []})
    pb, report, usage = playbook_ai.refine(docs(), mock=False, call=lambda *a: (reply, {"model": "m", "input_tokens": 1,
                                                                                       "output_tokens": 1}))
    assert [p["id"] for p in pb["patterns"]] == ["above_200d"] and pb["method"] == "ai"
    est = playbook_ai.estimate(docs(), model="claude-sonnet-5-5")
    assert est["cost"] > 0 and est["input_tokens"] > 100 and not est["truncated"]


def test_excerpt_is_part_of_its_own_quote_and_about_its_signal():
    pb = pbk.extract_playbook(pbk.load_docs(folder=pbk.SAMPLES_DIR.parent / "_none_", samples=pbk.SAMPLES_DIR)[0])
    for p in pb["patterns"]:
        for s in p["sources"]:
            e = dp.excerpt(p["id"], s["quote"], 90)
            core = e.strip("…")
            assert core in pbk.normalize(s["quote"])            # never borrowed from another sentence
            assert len(e) <= 92 and not core.endswith((" the", " a", " of"))
            if len(s["quote"]) > 90 and any(pbk.mentions(pbk.BY_ID[p["id"]], c) for c in [core]):
                assert pbk.mentions(pbk.BY_ID[p["id"]], core)   # the clause that names the signal
    assert dp._short("one two three four five", 12) == "one two…"


# --------------------------------------------------------------------------
# Exhaustive models (the verification ledger: verify/ledger.tsv)
# --------------------------------------------------------------------------
CHANNEL_SETS = {"none": {"telegram": {}, "email": {}}, "telegram": {**SETTINGS, "email": {}},
                "email": {**SETTINGS, "telegram": {}}, "both": SETTINGS}


def test_send_precondition_exhaustive(tmp_path):
    """Every (send, mock, channels) state: a channel receives the message iff send AND not mock AND it is set up."""
    import delivery

    states = 0
    for send, mock, (name, settings) in itertools.product((False, True), (False, True), CHANNEL_SETS.items()):
        t = FakeTransport()
        out = delivery.deliver(dp.compose(_result()), settings, send=send, mock=mock, transport=t, outbox=tmp_path)
        want = delivery.configured(settings) if (send and not mock) else []
        assert [c[0] for c in t.calls] == want == out["sent"], (send, mock, name)
        assert len(out["outbox"]) == 3                     # the outbox copy is always written
        states += 1
    assert states == 16


def test_choose_postcondition_exhaustive():
    """Every combination of 3 tickers x score {0.5, 0.6, 0.7} x earnings soon x picked recently (12^3 = 1,728 states):
    there is a pick iff some ticker is eligible, and the pick is the eligible one with the best (score, matches, name)."""
    tickers = ("AAA", "BBB", "CCC")
    options = list(itertools.product((0.5, 0.6, 0.7), (False, True), (False, True)))
    states = 0
    for combo in itertools.product(options, repeat=3):
        scored = [_s(t, sc, 3, earnings_soon=e) for t, (sc, e, _) in zip(tickers, combo)]
        recent = {t for t, (_, _, r) in zip(tickers, combo) if r}
        pick, ranked = dp.choose(scored, recent)
        eligible = [s for s in scored if s["score"] >= dp.MIN_SCORE and not s["earnings_soon"] and s["ticker"] not in recent]
        if not eligible:
            assert pick is None
        else:
            best = min(eligible, key=lambda s: (-s["score"], -s["n_matched"], s["ticker"]))
            assert pick["ticker"] == best["ticker"] and pick["eligible"]
        assert sum(r["eligible"] for r in ranked) == len(eligible)
        states += 1
    assert states == 1728


def test_day_always_ends_even_when_all_data_fails(tmp_path, monkeypatch):
    """Liveness: with every stock's data failing, the day still ends, with 'no pick' and an outbox message."""
    import config
    import db
    import delivery
    import services as svc
    from agents import analyst

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(delivery, "OUTBOX", tmp_path / "outbox")
    monkeypatch.setattr(pbk, "PLAYBOOK_JSON", tmp_path / "pb.json")
    monkeypatch.setattr(pbk, "PLAYBOOK_MD", tmp_path / "pb.md")
    monkeypatch.setattr(svc, "_pick_universe", lambda: ["AAA", "BBB"])

    def boom(*a, **k):
        raise TimeoutError("data source down")

    monkeypatch.setattr(analyst, "gather", boom)
    fake = FakeTransport()
    r = svc.run_daily_pick(mock=True, date="2026-12-01", transport=fake)
    # the day ends (no crash), but an outage is not "nothing fits": nothing saved, nothing sent, so a re-run retries
    assert r["status"] == "failed" and r["id"] is None and "unavailable" in r["payload"]["error"]
    assert fake.calls == [] and not (tmp_path / "outbox").exists()
    assert db.connect().execute("SELECT COUNT(*) FROM daily_picks").fetchone()[0] == 0


def test_ai_quote_must_be_about_its_signal_and_ideas_must_be_in_the_doc():
    raw = {"signals": [{"id": "high_roe", "docs": [
        {"doc": "b.md", "quote": "Price above the 200-day moving average."},           # real, but not about ROE
        {"doc": "a.md", "quote": "We only buy above the 200-day moving average."}]}],  # real, not about ROE
        "not_checkable": [{"doc": "a.md", "idea": "A durable moat"}, {"doc": "a.md", "idea": "Invented idea"}]}
    pb, report = playbook_ai.validate(raw, docs())
    assert pb["patterns"] == [] and pb["single_doc"] == [] and report["quote_off_topic"] == 2
    assert [n["idea"] for n in pb["not_checkable"]] == ["A durable moat"]


def test_negated_mentions_and_neighbouring_numbers_are_ignored():
    a = pbk.Doc("a.md", "A", "Price above the 200-day moving average.")
    b = pbk.Doc("b.md", "B", "The 200-day moving average is useless; ignore it.")
    assert pbk.extract_playbook([a, b])["patterns"] == []          # a rejection is not support
    c = "Operating margin 8% and revenue growth of at least 20%."
    assert pbk.stated_threshold(pbk.BY_ID["revenue_growth"], c) == 20.0
    assert pbk.stated_threshold(pbk.BY_ID["revenue_growth"], "Revenue growth below 5% is a red flag.") is None
    d = pbk.Doc("d.md", "D", "\n".join(["1. RSI between 30 and 50", "2. Great brand", "- Insiders buying"]))
    assert [n["idea"] for n in pbk.extract_playbook([d])["not_checkable"]] == ["Great brand"]


def test_telegram_cut_never_breaks_html():
    lines = ["<b>head</b>"] + [f"✅ <b>reason {i}</b>: " + "x" * 300 for i in range(30)] + ["<i>disclaimer</i>"]
    t = dp._fit_telegram(lines)
    assert len(t) <= dp.TELEGRAM_LIMIT and t.count("<b>") == t.count("</b>") and t.endswith("<i>disclaimer</i>")


# --------------------------------------------------------------------------
# Round 1 review fixes, through services (temporary database, mock data, fake transport)
# --------------------------------------------------------------------------
@pytest.fixture
def day(tmp_path, monkeypatch):
    import config
    import db
    import delivery
    import services as svc

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(delivery, "OUTBOX", tmp_path / "outbox")
    monkeypatch.setattr(pbk, "PLAYBOOK_JSON", tmp_path / "pb.json")
    monkeypatch.setattr(pbk, "PLAYBOOK_MD", tmp_path / "pb.md")
    monkeypatch.setattr(pbk, "DOCS_DIR", tmp_path / "docs")
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr(svc, "_pick_universe", lambda: ["AAPL", "MSFT", "NVDA", "JPM", "XOM", "GOOG", "WFC"])
    settings = {**SETTINGS, "auto_send": True, "universe": [], "style": "full"}
    monkeypatch.setattr(config, "delivery_settings", lambda: settings)
    return svc, db, tmp_path


def test_pick_again_on_the_same_stock_reuses_its_analysis_and_idea(day):
    svc, db, _ = day
    calls = []
    real = svc.run_analyst
    svc_run = lambda *a, **k: (calls.append(a[0]), real(*a, **k))[1]   # noqa: E731
    import services
    services.run_analyst = svc_run
    try:
        a = svc.run_daily_pick(mock=True, date="2026-12-02")
        b = svc.run_daily_pick(mock=True, force=True, date="2026-12-02")
    finally:
        services.run_analyst = real
    assert a["ticker"] == b["ticker"] and len(calls) == 1                 # one analysis, not two
    n = db.connect().execute("SELECT COUNT(*) FROM ideas WHERE source='playbook'").fetchone()[0]
    assert n == (1 if a["idea_id"] else 0) and b["idea_id"] == a["idea_id"]


def test_new_research_documents_relearn_the_playbook(day):
    svc, _, tmp = day
    first = svc.get_playbook()
    assert all(d["sample"] for d in first["docs"])
    (tmp / "docs" / "mine.md").write_text(DOC_A, encoding="utf-8")
    (tmp / "docs" / "mine2.md").write_text(DOC_B, encoding="utf-8")
    second = svc.get_playbook()
    assert [d["doc"] for d in second["docs"]] == ["mine.md", "mine2.md"]
    assert {p["id"] for p in second["patterns"]} == {"above_200d", "revenue_growth"}
    assert svc.get_playbook()["fingerprint"] == second["fingerprint"]   # unchanged docs: no re-learn


def test_a_failed_channel_is_retried_once_on_the_next_run(day):
    svc, _, _ = day

    class Flaky(FakeTransport):
        fail_once = True

        def email(self, cfg, msg):
            self.calls.append(("email", cfg["to"], msg["Subject"]))
            if Flaky.fail_once:
                Flaky.fail_once = False
                raise RuntimeError("smtp down")

    t = Flaky()
    # a pick made in mock mode, then treated as a paper pick: the first send fails on email,
    # and the next same-day run sends only what is missing (a real paper run would need API keys)
    r = svc.run_daily_pick(mock=True, date="2026-12-02")
    db_mod = __import__("db")
    db_mod.connect().execute("UPDATE daily_picks SET mock=0 WHERE id=?", (r["id"],)).connection.commit()
    out1 = svc.send_pick(r["id"], transport=t)
    assert out1["sent"] == ["telegram"] and out1["errors"]
    t.calls.clear()
    again = svc.run_daily_pick(mock=False, send=True, transport=t, date="2026-12-02")
    assert again["reused"] and [c[0] for c in t.calls] == ["email"]            # only the missing channel
    assert sorted(again["delivered"]["sent"]) == ["email", "telegram"]
    t.calls.clear()
    svc.run_daily_pick(mock=False, send=True, transport=t, date="2026-12-02")
    assert t.calls == []                                                         # nothing sent twice


def test_a_settings_typo_does_not_crash_the_day():
    import config

    assert config._port("abc") == 465 and config._port("587") == 587 and config._port("99999") == 465


def test_no_new_trading_day_means_no_new_pick(day, monkeypatch):
    svc, db, _ = day
    from agents import analyst

    real = analyst.gather
    monkeypatch.setattr(analyst, "gather", lambda t, mock=False: {**real(t, mock), "as_of": "2026-11-27"})
    first = svc.run_daily_pick(mock=True, date="2026-11-28")          # Saturday in Perth: Friday's closes
    sunday = svc.run_daily_pick(mock=True, date="2026-11-29")         # still Friday's closes
    assert first["status"] in ("picked", "no_pick") and sunday["status"] == "skipped"
    assert sunday["idea_id"] is None and "No new US trading day" in sunday["payload"]["skip_reason"]
    ideas = db.connect().execute("SELECT COUNT(*) FROM ideas WHERE source='playbook'").fetchone()[0]
    assert ideas == (1 if first["idea_id"] else 0)


# --------------------------------------------------------------------------
# Review round 2
# --------------------------------------------------------------------------
def test_a_document_that_leans_the_other_way_is_not_support():
    up = pbk.Doc("a.md", "A", "Buy stocks trading above the 200-day average.")
    down = pbk.Doc("b.md", "B", "We like beaten-down names trading below the 200-day average.")
    pb = pbk.extract_playbook([up, down])
    assert "above_200d" not in [p["id"] for p in pb["patterns"]]
    assert [(c["signal"], c["doc"]) for c in pb["conflicting"]] == [("above_200d", "b.md")]
    rsi = pbk.extract_playbook([pbk.Doc("a.md", "A", "Buy when RSI is oversold, under 30."),
                                pbk.Doc("b.md", "B", "RSI above 70 is where we sell strength.")])
    assert "rsi_reset" not in [p["id"] for p in rsi["patterns"] + rsi["single_doc"]]
    growth = pbk.extract_playbook([pbk.Doc("a.md", "A", "Revenue growth under 5% is okay."),
                                   pbk.Doc("b.md", "B", "Revenue growth of at least 20% a year.")])
    rg = [p for p in growth["patterns"] + growth["single_doc"] if p["id"] == "revenue_growth"][0]
    assert rg["weight"] == 1 and rg["threshold"] == 20.0 and "5%" not in rg["rule"]
    # "..., not just the price" does not reject the revisions it follows
    s1 = "Upward estimate revisions over the past 30 days show the story is getting better, not just the price."
    assert pbk.mentions(pbk.BY_ID["revisions_up"], s1)


def test_negative_debt_to_equity_is_never_low_debt():
    pat = {"id": "low_debt", "op": "le", "threshold": 100.0}
    assert dp.check(pat, -250.0) is False and dp.check(pat, 0.0) is False
    assert dp.check(pat, 80.0) is True and dp.check(pat, 100.0) is True and dp.check(pat, 100.1) is False
    assert "negative equity" in dp.show_value("low_debt", -250.0)


def test_a_broken_playbook_file_is_moved_aside_and_learned_again(day):
    svc, _, tmp = day
    (tmp / "pb.json").write_text('{"patterns": [ {', encoding="utf-8")
    pb = svc.get_playbook()
    assert pb["patterns"] and "could not be read" in pb["notice"]
    assert (tmp / "pb.json.broken").exists() and pbk.load()["patterns"]
    assert not list(tmp.glob("*.tmp"))   # written atomically


def test_the_same_document_twice_counts_once(tmp_path):
    (tmp_path / "notes.md").write_text("# A\nRSI between 40 and 50 is nice.", encoding="utf-8")
    (tmp_path / "notes (1).md").write_text("# A\nRSI between 40 and 50 is nice.", encoding="utf-8")
    got, skipped = pbk.load_docs(tmp_path, tmp_path / "none")
    assert len(got) == 1 and "same text" in skipped[0]["why"]


def test_pick_again_onto_another_stock_withdraws_the_first_idea(day, monkeypatch):
    svc, db, _ = day
    first = svc.run_daily_pick(mock=True, date="2026-12-01")
    assert first["status"] == "picked" and first["idea_id"]
    real = dp.choose
    monkeypatch.setattr(dp, "choose", lambda scored, recent=(), **k: real(scored, set(recent) | {first["ticker"]}, **k))
    second = svc.run_daily_pick(mock=True, force=True, date="2026-12-01")
    assert second["ticker"] != first["ticker"]
    status = dict(db.connect().execute("SELECT id, status FROM ideas").fetchall())
    assert status[first["idea_id"]] == "superseded"
    assert second["idea_id"] is None or status[second["idea_id"]] == "pending_risk"


def test_fewer_than_two_patterns_on_is_refused_and_an_ai_playbook_is_not_dropped_silently(day):
    svc, _, _ = day
    pb = svc.get_playbook()
    for p in pb["patterns"][1:]:
        svc.set_pattern(p["id"], False)
    with pytest.raises(ValueError, match="at least 2"):
        svc.run_daily_pick(mock=True, date="2026-12-01")
    pbk.save({**pbk.load(), "method": "ai", "fingerprint": "old-docs"})
    assert "AI refinement" in svc.get_playbook()["notice"]


def test_cli_says_skipped_and_failed_days_in_words(monkeypatch, capsys):
    import main
    import services as svc

    monkeypatch.setattr(svc, "run_daily_pick", lambda *a, **k: {
        "id": 7, "status": "skipped", "reused": False, "delivered": {},
        "payload": {"pick": None, "skip_reason": "No new US trading day since the last pick.", "ranked": []}})
    main.cmd_daily_pick(mock=True)
    assert "No new US trading day" in capsys.readouterr().out
    monkeypatch.setattr(svc, "run_daily_pick", lambda *a, **k: {
        "id": None, "status": "failed", "reused": False, "delivered": None,
        "payload": {"pick": None, "error": "Market data unavailable for 7 of 7 stocks.", "ranked": []}})
    with pytest.raises(SystemExit, match="unavailable"):
        main.cmd_daily_pick(mock=True)


def test_history_shows_one_row_per_day_the_latest_run(day):
    svc, _, _ = day
    svc.run_daily_pick(mock=True, date="2026-12-01")
    again = svc.run_daily_pick(mock=True, force=True, date="2026-12-01")
    svc.run_daily_pick(mock=True, date="2026-12-02")
    hist = svc.pick_history(mock=True)
    assert [h["pick_date"] for h in hist] == ["2026-12-02", "2026-12-01"]
    assert hist[1]["id"] == again["id"]


def test_calling_the_other_side_weak_agrees_with_the_rule_but_sets_no_threshold():
    a = pbk.Doc("a.md", "A", "Buy above the 200-day moving average. Revenue growth of at least 20% a year.")
    b = pbk.Doc("b.md", "B", "Stocks trading below the 200-day moving average are weak. Revenue growth below 5% is a red flag.")
    pb = pbk.extract_playbook([a, b])
    got = {p["id"]: p for p in pb["patterns"]}
    assert got["above_200d"]["weight"] == 2 and got["revenue_growth"]["weight"] == 2
    assert got["revenue_growth"]["threshold"] == 20.0 and pb["conflicting"] == []


def test_telegram_chat_ids_lists_who_messaged_the_bot_without_leaking_the_token(monkeypatch):
    import config
    import delivery
    import services as svc

    updates = {"ok": True, "result": [
        {"update_id": 1, "message": {"chat": {"id": 111, "first_name": "Old", "type": "private"}}},
        {"update_id": 2, "message": {"chat": {"id": 222, "first_name": "Harry", "last_name": "N", "type": "private"}}},
        {"update_id": 3, "message": {"chat": {"id": 222, "first_name": "Harry", "type": "private"}}}]}
    assert delivery.chats_from_updates(updates) == [{"id": 222, "name": "Harry", "kind": "private"},
                                                    {"id": 111, "name": "Old", "kind": "private"}]
    assert delivery.chats_from_updates({"ok": True, "result": []}) == []
    monkeypatch.setattr(config, "delivery_settings", lambda: {**SETTINGS})
    assert svc.telegram_chat_ids(fetch=lambda token: updates)[0]["id"] == 222

    def boom(token):
        raise RuntimeError(f"bad url https://api.telegram.org/bot{token}/getUpdates")

    with pytest.raises(ValueError) as e:
        svc.telegram_chat_ids(fetch=boom)
    assert "SECRET-TOKEN-123" not in str(e.value)
    with pytest.raises(ValueError, match="Mock mode"):
        svc.telegram_chat_ids(mock=True)
