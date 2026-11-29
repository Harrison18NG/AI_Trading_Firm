"""Execution agent: places the trades YOU approved into the Alpaca PAPER account,
then checks back later to record the actual fill price.

Safety:
- paper=True is hard-coded below. This code cannot touch a live account.
- Only ideas with status 'approved' are ever sent.
- Each order carries client_order_id "idea-<id>", so Alpaca refuses a duplicate
  if the same idea is accidentally sent twice.
"""
import config

FINAL_FAIL = {"canceled", "expired", "rejected", "suspended", "done_for_day"}


def _client():
    from alpaca.trading.client import TradingClient
    return TradingClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY, paper=True)


def market_clock(mock=False):
    """Returns (is_open, next_open_text)."""
    if mock:
        return True, "now (MOCK)"
    clock = _client().get_clock()
    return bool(clock.is_open), str(clock.next_open)[:16]


def submit(idea, mock=False):
    """Send one market order. Returns dict(order_id, order_status) or raises."""
    if mock:
        return {"order_id": f"mock-{idea['id']}", "order_status": "filled"}

    from alpaca.trading.enums import OrderSide, TimeInForce
    from alpaca.trading.requests import MarketOrderRequest

    order = _client().submit_order(MarketOrderRequest(
        symbol=idea["ticker"],
        qty=int(idea["qty"]),
        side=OrderSide.BUY if idea["action"] == "BUY" else OrderSide.SELL,
        time_in_force=TimeInForce.DAY,      # if the market is closed it waits for the next open
        client_order_id=f"idea-{idea['id']}",
    ))
    return {"order_id": str(order.id), "order_status": _status(order)}


def check(idea, mock=False):
    """Look up an order. Returns dict(order_status, fill_price, filled_qty, filled_at)."""
    if mock:
        return {"order_status": "filled", "fill_price": idea["risk_price"],
                "filled_qty": idea["qty"], "filled_at": None}
    order = _client().get_order_by_id(idea["order_id"])
    return {
        "order_status": _status(order),
        "fill_price": float(order.filled_avg_price) if order.filled_avg_price else None,
        "filled_qty": float(order.filled_qty or 0),
        "filled_at": str(order.filled_at)[:19] if order.filled_at else None,
    }


def _status(order):
    s = order.status
    return (s.value if hasattr(s, "value") else str(s)).lower()
