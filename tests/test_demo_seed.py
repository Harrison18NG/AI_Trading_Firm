"""Demo data: `python main.py demo-seed` fills MOCK mode only, is labelled, and never touches paper-trading data."""
import config
import db
import services as svc


def test_demo_seed_fills_mock_mode_and_leaves_paper_data_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    conn = db.connect()
    run = db.log_run(conn, "research", None, False, {}, "{}")            # one real paper idea
    conn.execute("INSERT INTO ideas (run_id, created_at, ticker, action, conviction, thesis) "
                 "VALUES (?, '2026-11-01T15:00:00+00:00', 'AAPL', 'BUY', 3, 'paper idea')", (run,))
    conn.commit()
    assert svc.demo_is_empty()

    r = svc.demo_seed()
    assert r["seeded"] and r["ideas"] >= 200
    c = db.connect()
    q = lambda s: c.execute(s).fetchone()[0]
    assert q("SELECT COUNT(*) FROM ideas i JOIN runs r ON r.id = i.run_id WHERE r.mock = 1") >= 200
    assert q("SELECT COUNT(*) FROM ideas i JOIN runs r ON r.id = i.run_id WHERE r.mock = 0") == 1
    assert q("SELECT COUNT(*) FROM ideas WHERE thesis LIKE '[Demo data]%'") >= 150
    assert q("SELECT COUNT(*) FROM runs WHERE mock = 1 AND agent = 'debate'") >= 1
    assert q("SELECT COUNT(*) FROM v_idea_results WHERE mock = 1") > 100
    assert q("SELECT COUNT(*) FROM tournament_runs WHERE mock = 1") == 1
    assert list((tmp_path / "reports").glob("weekly_*_mock.md"))

    assert not svc.demo_seed()["seeded"]                                   # never seeds twice by accident
    svc.demo_reset()
    assert svc.demo_is_empty()
    assert q("SELECT COUNT(*) FROM ideas i JOIN runs r ON r.id = i.run_id WHERE r.mock = 0") == 1
