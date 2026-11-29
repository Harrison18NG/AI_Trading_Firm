"""Evaluation sets for the model tournament: frozen inputs chosen across dates and market regimes.

A set file (evals/sets/<name>.json) carries the full payloads, so it is self-contained and reproducible:
{"name", "created_at", "mock", "inputs": [{"hash", "kind", "as_of", "tickers", "live", "regime", "payload"}]}
"""
import json
import random
from pathlib import Path

import pandas as pd

from analytics import frozen

SETS_DIR = Path(__file__).resolve().parents[1] / "evals" / "sets"


def spread(rows, n, seed=7):
    """Pick n rows spread across (month, regime) groups: round-robin over the groups, newest group first,
    a seeded shuffle inside each group. rows: dicts with as_of and payload."""
    if n <= 0 or not rows:
        return []
    rng = random.Random(seed)
    groups = {}
    for r in rows:
        key = (str(r.get("as_of") or "")[:7], frozen.regime_of(r["payload"]))
        groups.setdefault(key, []).append(r)
    for g in groups.values():
        rng.shuffle(g)
    order = sorted(groups, key=lambda k: k[0], reverse=True)
    picked = []
    while len(picked) < n and any(groups[k] for k in order):
        for k in order:
            if groups[k] and len(picked) < n:
                picked.append(groups[k].pop())
    return sorted(picked, key=lambda r: (r["payload"]["kind"], str(r.get("as_of"))))


def entry(payload, created_at=None):
    as_of = payload.get("as_of")
    live = bool(created_at and as_of and str(created_at)[:10] >= str(as_of)[:10]
                and (pd.Timestamp(str(created_at)[:10]) - pd.Timestamp(str(as_of)[:10])).days <= 4)
    return {"hash": frozen.payload_hash(payload), "kind": payload["kind"], "as_of": as_of,
            "tickers": frozen.tickers_of(payload), "live": live, "regime": frozen.regime_of(payload),
            "payload": payload}


def make_set(name, research_rows, analyst_rows, n_research, n_analyst, mock=False, now=None):
    rows = spread(research_rows, n_research) + spread(analyst_rows, n_analyst)
    return {"name": name, "created_at": now or pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
            "mock": bool(mock), "inputs": [entry(r["payload"], r.get("created_at")) for r in rows]}


def save_set(s, directory=SETS_DIR):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{s['name']}.json"
    path.write_text(json.dumps(s, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    return path


def load_set(name, directory=SETS_DIR):
    path = Path(directory) / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"No eval set '{name}' ({path}). Build one: python tools/build_eval_set.py --name {name}")
    s = json.loads(path.read_text(encoding="utf-8"))
    for i in s["inputs"]:   # integrity: the payload must still match its hash
        if frozen.payload_hash(i["payload"]) != i["hash"]:
            raise ValueError(f"Eval set '{name}': an input's payload no longer matches its hash ({i['hash'][:10]}).")
    return s


def list_sets(directory=SETS_DIR):
    return sorted(p.stem for p in Path(directory).glob("*.json"))


def demo_set(n_research=6, n_analyst=6, today="2026-11-27", seed=11):
    """A DEMO set from mock data (no network, no AI): research snapshots and analyst fact sheets with as_of dates
    spread over ~4 months and alternating regimes. Clearly mock: tickers' numbers are perturbed mock values."""
    import market_data
    from agents import analyst

    rng = random.Random(seed)
    regimes = ["Risk-on", "Neutral", "Risk-off"]
    dates = [d.strftime("%Y-%m-%d") for d in pd.bdate_range(end=today, periods=90)[::-8]][:max(n_research, n_analyst)]
    import config

    snap, heads, _ = market_data.get_market_snapshot(config.watchlist(), mock=True)
    research_rows, analyst_rows = [], []
    for k, as_of in enumerate(dates[:n_research]):
        s = snap.copy()
        num = s.select_dtypes("number").columns
        factors = pd.DataFrame([[1 + rng.uniform(-0.25, 0.25) for _ in num] for _ in range(len(s))],
                               index=s.index, columns=num)
        s[num] = (s[num] * factors).round(2)
        label = regimes[k % 3]
        market = {"label": label, "summary": f"{label} (MOCK demo)",
                  "block": f"MARKET CONTEXT (MOCK demo): regime {label}."}
        research_rows.append({"as_of": as_of, "created_at": None,   # demo: never "captured live"
                              "payload": frozen.research_payload(s, heads, as_of, market)})
    tickers = ["AAPL", "MSFT", "NVDA", "JPM", "XOM", "COST"]
    for k, as_of in enumerate(dates[:n_analyst]):
        data = analyst.gather(tickers[k % len(tickers)], mock=True)
        data["as_of"] = as_of
        reg = f"{regimes[k % 3]} (MOCK demo)"
        data["regime"] = {**(data.get("regime") or {}), "summary": reg,
                          "context": f"MARKET CONTEXT (MOCK demo): {reg}"}
        analyst_rows.append({"as_of": as_of, "created_at": None,
                             "payload": frozen.analyst_payload(data["ticker"], as_of, analyst.fact_sheet(data), reg,
                                                               analyst.earnings_soon(data))})
    return make_set("demo", research_rows, analyst_rows, n_research, n_analyst, mock=True,
                    now=f"{today}T00:00:00+00:00")
