"""Reads the paper account: cash, equity and open positions."""
from dataclasses import dataclass, field

import config


@dataclass
class Position:
    ticker: str
    qty: float
    avg_entry_price: float
    current_price: float
    market_value: float
    unrealized_pl_pct: float   # e.g. -9.2 means down 9.2%
    change_today_pct: float = None   # price change today, % (None if unknown)


@dataclass
class Portfolio:
    equity: float
    cash: float
    positions: dict = field(default_factory=dict)   # ticker -> Position
    last_equity: float = None   # equity at the previous close (today's P&L = equity - last_equity)


def get_portfolio(mock=False):
    if mock:
        return Portfolio(equity=100_000.0, cash=100_000.0, last_equity=100_000.0)

    from alpaca.trading.client import TradingClient

    client = TradingClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY, paper=True)
    acct = client.get_account()
    positions = {}
    for p in client.get_all_positions():
        positions[p.symbol] = Position(
            ticker=p.symbol,
            qty=float(p.qty),
            avg_entry_price=float(p.avg_entry_price),
            current_price=float(p.current_price),
            market_value=float(p.market_value),
            unrealized_pl_pct=float(p.unrealized_plpc) * 100,
            change_today_pct=float(p.change_today) * 100 if getattr(p, "change_today", None) is not None else None,
        )
    last = getattr(acct, "last_equity", None)
    return Portfolio(equity=float(acct.equity), cash=float(acct.cash), positions=positions,
                     last_equity=float(last) if last is not None else None)
