"""Frozen inputs: exactly what an AI run saw, so any decision can be replayed on another model or prompt.

Pure functions (payload builders, canonical hashing, rebuilding the Research snapshot). Stored in the eval_inputs
table by services.freeze_input; eval sets (evals/sets/<name>.json) carry full payloads, so they are self-contained.
"""
import hashlib
import json

import pandas as pd


def canonical(payload):
    """Stable JSON text: sorted keys, no whitespace variation, non-JSON values as strings."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


def payload_hash(payload):
    return hashlib.sha256(canonical(payload).encode("utf-8")).hexdigest()


def research_payload(snapshot, headlines, as_of, market=None, max_ideas=5):
    """The Research agent's input: the signal table, headlines, data date and MARKET CONTEXT block."""
    split = snapshot.to_dict("split")
    return {"kind": "research", "as_of": str(as_of),
            "snapshot": {"index_name": snapshot.index.name, "index": split["index"], "columns": split["columns"],
                         "data": split["data"]},
            "headlines": [{"tickers": list(h.get("tickers") or []), "headline": h.get("headline", "")}
                          for h in (headlines or [])][:40],
            "market": {k: (market or {}).get(k) for k in ("label", "summary", "block")} if market else None,
            "max_ideas": int(max_ideas)}


def snapshot_frame(payload):
    """Rebuild the Research snapshot DataFrame exactly (same order, index name), so the prompt text is identical."""
    s = payload["snapshot"]
    df = pd.DataFrame(s["data"], index=s["index"], columns=s["columns"])
    df.index.name = s.get("index_name")
    return df


PM_CONTEXT = "\n\nExtra context supplied by the portfolio manager"


def analyst_payload(ticker, as_of, fact_sheet, regime=None, earnings=None):
    """The Analyst / debate input: the compact fact sheet (with the market regime and any earnings warning).
    Any extra context I typed is cut off: it is private and not part of the market data being compared."""
    sheet = str(fact_sheet or "")
    if PM_CONTEXT in sheet:
        sheet = sheet.split(PM_CONTEXT)[0]
    return {"kind": "analyst", "ticker": str(ticker).upper(), "as_of": str(as_of), "fact_sheet": sheet,
            "regime": regime, "earnings_soon": earnings}


def tickers_of(payload):
    if payload["kind"] == "research":
        return list(payload["snapshot"]["index"])
    return [payload["ticker"]]


def regime_of(payload):
    """Market regime label of an input (for spreading an eval set across regimes); 'unknown' if not recorded."""
    if payload["kind"] == "research":
        return ((payload.get("market") or {}).get("label")) or "unknown"
    reg = payload.get("regime") or ""
    for label in ("Risk-on", "Risk-off", "Neutral", "Mixed"):
        if label.lower() in str(reg).lower():
            return label
    return "unknown"
