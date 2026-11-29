"""Risk agent: checks every Research idea against the firm's rules and the real paper
portfolio, sizes the trades that pass, and raises stop-loss sells.

This agent is plain code, not AI, on purpose: risk rules must give the same answer
every time and be easy to audit. Edit the rules in risk_rules.json.
"""
import json
import math

import config

RULES_PATH = config.BASE_DIR / "risk_rules.json"


def load_rules():
    with open(RULES_PATH, encoding="utf-8") as f:
        rules = json.load(f)
    return {k: v for k, v in rules.items() if not k.startswith("_")}


def position_cap_pct(rules, vol):
    """Biggest share of the portfolio one position may take."""
    if vol is not None and vol > rules["high_vol_threshold_pct"]:
        return rules["high_vol_max_position_pct"]
    return rules["max_position_pct"]


def target_pct(rules, conviction, cap):
    """Conviction 5 gets the full cap, conviction 2 gets 2/5 of it."""
    if rules.get("size_by_conviction", True):
        return cap * conviction / 5
    return cap


def requested_value(idea, price, equity):
    """Dollar size you asked for on your own idea, or None if you left it to Risk."""
    if idea.get("req_qty"):
        return idea["req_qty"] * price
    if idea.get("req_value"):
        return float(idea["req_value"])
    if idea.get("req_pct"):
        return equity * float(idea["req_pct"]) / 100
    return None


def review(ideas, snapshot, portfolio, rules):
    """Decide on each idea. Returns (decisions, stop_loss_sells).

    decisions: list of dicts {idea_id, status, note, qty, target_pct, price}
    stop_loss_sells: list of dicts for positions that hit the stop.
    """
    equity = portfolio.equity
    cash = portfolio.cash
    min_cash = equity * rules["min_cash_pct"] / 100
    open_tickers = set(portfolio.positions)
    planned = {}   # ticker -> $ already approved in this batch
    selling = {}   # ticker -> shares already being sold in this batch
    decisions, stop_sells = [], []

    # 1. Stop-losses on what we already hold
    for pos in portfolio.positions.values():
        if pos.unrealized_pl_pct <= -rules["stop_loss_pct"]:
            stop_sells.append({
                "ticker": pos.ticker, "qty": int(pos.qty), "price": pos.current_price,
                "note": f"STOP-LOSS: down {abs(pos.unrealized_pl_pct):.1f}% from entry "
                        f"{pos.avg_entry_price:.2f} (limit -{rules['stop_loss_pct']}%)",
            })
    stopped = {s["ticker"] for s in stop_sells}

    # 2. Research ideas, best conviction first so the strongest get cash first
    for idea in sorted(ideas, key=lambda i: -i["conviction"]):
        t, action, conv = idea["ticker"], idea["action"], idea["conviction"]
        price = float(snapshot.loc[t, "last_close"]) if t in snapshot.index else None
        vol = float(snapshot.loc[t, "vol_20d_ann_%"]) if t in snapshot.index else None
        mine = idea.get("source") == "manual"                 # your own idea
        override = mine and bool(idea.get("override_rules"))  # you allowed it to exceed the rules
        asked = requested_value(idea, price, equity) if mine and price else None

        def reject(note):
            decisions.append({"idea_id": idea["id"], "status": "rejected_by_risk", "note": note,
                              "qty": None, "target_pct": None, "price": price})

        if price is None:
            reject("No current price for this ticker.")
            continue
        if not mine and conv < rules["min_conviction"]:
            reject(f"Conviction {conv} is below the minimum of {rules['min_conviction']}.")
            continue

        if action == "SELL":
            pos = portfolio.positions.get(t)
            if not pos:
                reject("SELL idea, but the firm holds no position in this ticker.")
            elif t in stopped:
                reject("Already being closed by the stop-loss rule.")
            elif int(pos.qty) - selling.get(t, 0) < 1:
                reject("The whole position is already being sold by another idea in this batch.")
            else:
                held = int(pos.qty) - selling.get(t, 0)
                qty = held if asked is None else min(held, max(1, math.floor(asked / price)))
                note = (f"Close full position of {held} shares." if qty == held
                        else f"Sell {qty} of {held} shares (~${qty * price:,.0f}), as you asked.")
                if asked is not None and asked / price > held:
                    note += f" You asked for more than the {held} shares held, so capped at the full position."
                selling[t] = selling.get(t, 0) + qty
                decisions.append({"idea_id": idea["id"], "status": "pending_approval", "note": note,
                                  "qty": qty, "target_pct": 0.0, "price": price})
            continue

        # BUY
        warnings = []
        if t in stopped:
            if not override:
                reject("This position just hit its stop-loss; not buying more today.")
                continue
            warnings.append("this ticker just hit its stop-loss")
        cap = position_cap_pct(rules, vol)
        tgt = target_pct(rules, conv, cap)
        held_value = (portfolio.positions[t].market_value if t in portfolio.positions else 0.0) + planned.get(t, 0.0)
        if t not in open_tickers and len(open_tickers) >= rules["max_open_positions"]:
            if not override:
                reject(f"Already at the maximum of {rules['max_open_positions']} open positions.")
                continue
            warnings.append(f"this makes more than {rules['max_open_positions']} open positions")

        cap_room = equity * cap / 100 - held_value
        if asked is None:   # Risk decides the size
            want_value = equity * tgt / 100 - held_value
            notes = [f"Vol {vol:.0f}% -> cap {cap}% of portfolio; conviction {conv}/5 -> target {tgt:.1f}%."]
            if want_value < price:
                reject(f"Already holds (or is buying) {held_value / equity * 100:.1f}% of the portfolio; target is {tgt:.1f}%.")
                continue
        else:               # you chose the size
            want_value = asked
            notes = [f"You asked for ${asked:,.0f} ({asked / equity * 100:.1f}% of portfolio). "
                     f"Rule cap for this stock (vol {vol:.0f}%): {cap}%."]
            if want_value > cap_room:
                if override:
                    warnings.append(f"position would be {(held_value + asked) / equity * 100:.1f}% vs the {cap}% cap")
                else:
                    if cap_room < price:
                        reject(f"The firm already holds (or is buying) {held_value / equity * 100:.1f}% in {t}, "
                               f"at the {cap}% cap. Resubmit with 'allow exceeding my rules' to go further.")
                        continue
                    notes.append(f"Trimmed to ${cap_room:,.0f} to stay within the {cap}% cap.")
                    want_value = cap_room

        spendable = cash if override else cash - min_cash
        if want_value > spendable:
            why = "the cash available" if override else f"{rules['min_cash_pct']}% minimum cash"
            notes.append(f"Cut from ${want_value:,.0f} to ${max(spendable, 0):,.0f} because of {why}.")
            want_value = spendable
        elif override and cash - want_value < min_cash:
            warnings.append(f"cash would drop below your {rules['min_cash_pct']}% minimum")
        qty = math.floor(want_value / price) if want_value > 0 else 0
        if qty < 1:
            if override:
                reject("Not enough cash for even one share.")
            elif asked is not None:
                reject(f"No spendable cash left after keeping your {rules['min_cash_pct']}% minimum. "
                       "Resubmit with 'allow exceeding my rules' to use that cash.")
            else:
                reject(f"Not enough spendable cash (must keep {rules['min_cash_pct']}% in cash).")
            continue

        cost = qty * price
        cash -= cost
        planned[t] = planned.get(t, 0.0) + cost
        open_tickers.add(t)
        notes.append(f"Buy {qty} shares at ~${price:,.2f} = ${cost:,.0f} ({cost / equity * 100:.1f}% of portfolio).")
        if warnings:
            notes.append("RULE OVERRIDE (you allowed it): " + "; ".join(warnings) + ".")
        decisions.append({"idea_id": idea["id"], "status": "pending_approval", "note": " ".join(notes),
                          "qty": qty, "target_pct": round(tgt, 2), "price": price})

    return decisions, stop_sells
