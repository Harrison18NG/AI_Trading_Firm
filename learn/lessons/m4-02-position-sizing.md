---
id: m4-02-position-sizing
title: Position sizing
level: beginner
minutes: 6
module: M4
prerequisites: [m4-01-diversification]
glossary_terms: [position_size, conviction, volatility, stop_loss]
try_it: Settings||
---

Most beginners spend their energy deciding **what** to buy. Professionals spend at least as much deciding **how much**. Position sizing controls how much any single mistake can hurt you, and you will make mistakes. This lesson explains how the firm's Risk agent sizes every trade.

## Bet size matters more than you think

Imagine a game where you win 60% of the time. Great odds. But if you bet your whole bankroll each round, one loss wipes you out. Bet 5% each time, and you can survive a long losing streak and let the odds work. Same skill, completely different outcome: the difference is size.

## Expressing size as a percentage

A **position size** is usually the share of the whole portfolio in one holding.

- $3,000 in one stock in a $100,000 portfolio = a **3%** position.
- Thinking in percentages keeps your risk consistent as your account grows or shrinks.

## How the firm's Risk agent sizes trades

The rules live in `risk_rules.json` and on the Settings page:

1. **Cap per position: 10%** of the portfolio.
2. **Volatility adjustment:** if a stock's annualised volatility is above 50%, the cap drops to **5%**. Jumpier stocks get smaller positions.
3. **Size by conviction:** the target is the cap x conviction / 5. A conviction-2 idea gets 40% of the cap (4% for a normal stock); conviction 5 gets the full cap.
4. **Cash floor:** buys are trimmed so cash never falls below **20%**.
5. **Maximum 8 open positions.**

The Risk agent is plain code, not AI: the same idea and portfolio always get the same answer.

## Sizing from the stop-loss

Another common method works backwards from how much you're willing to lose:

**Position size = (amount you'll risk) / (distance to your stop-loss).**

If you're willing to lose 1% of a $100,000 portfolio ($1,000) on a trade, and your stop-loss is 8% below your entry, the position should be $1,000 / 8% = **$12,500**. A wider stop means a smaller position; a tighter stop allows a bigger one.

## Your own ideas in this app

When you submit your own trade idea you can size it in shares, dollars, % of portfolio, or "let Risk decide". The Risk agent trims anything above your rule cap unless you tick "allow it to exceed my risk rules" (it then warns instead). Hard limits always apply: you can't spend cash you don't have.

## Worked example: two ideas, same portfolio

*Portfolio: $100,000. Both companies are made-up.*

| | Meadow Foods (MDWF) | Northwind Solar (NWSL) |
|---|---|---|
| Volatility (annualised) | 22% | 65% |
| Cap | 10% | **5%** (above 50% vol) |
| Conviction | 3 / 5 | 3 / 5 |
| Target size | 10% x 3/5 = **6%** | 5% x 3/5 = **3%** |
| Dollars | $6,000 | $3,000 |

Same conviction, but Northwind gets half the money because its price swings about three times as much. If both fell by "a normal bad month" for each stock (say 6% for Meadow and 18% for Northwind), the losses would be $360 and $540: much closer than if they'd been sized equally.

## Mission: Small and sensible

Try the **Risk manager** mission: submit your own idea sized at 2% of the portfolio or less.

## Key takeaways

> - How much you buy matters as much as what you buy.
> - Express size as a % of the portfolio to keep risk consistent.
> - The firm caps positions at 10% (5% for very volatile stocks) and sizes by conviction.
> - Sizing from your stop-loss links position size to the loss you'll accept.
> - Smaller positions let you survive mistakes and keep learning.

```quiz
[
 {"question": "A $5,000 position in a $50,000 portfolio is what percentage?",
  "options": [
   {"text": "10%", "correct": true, "why": "Correct: $5,000 / $50,000 = 10%."},
   {"text": "5%", "correct": false, "why": "That would be $2,500."},
   {"text": "1%", "correct": false, "why": "That would be $500."}]},
 {"question": "Under the firm's rules, a normal-volatility stock with conviction 2 gets what target size?",
  "options": [
   {"text": "4% (10% cap x 2/5)", "correct": true, "why": "Right. Size by conviction scales the cap."},
   {"text": "10%", "correct": false, "why": "The full cap is only for conviction 5."},
   {"text": "2%", "correct": false, "why": "Conviction 2 means 2/5 of the cap, not 2%."}]},
 {"question": "Why does the Risk agent halve the cap for stocks above 50% volatility?",
  "options": [
   {"text": "Bigger price swings mean bigger possible losses for the same position", "correct": true, "why": "Yes. Smaller size keeps the risk more even."},
   {"text": "Volatile stocks can't go up", "correct": false, "why": "They can rise a lot; they swing both ways."},
   {"text": "It's random", "correct": false, "why": "It's a deliberate rule in risk_rules.json."}]},
 {"question": "You'll risk $500 on a trade with a stop-loss 10% below entry. How big should the position be?",
  "options": [
   {"text": "$5,000", "correct": true, "why": "Correct: $500 / 10% = $5,000. A 10% fall then costs $500."},
   {"text": "$500", "correct": false, "why": "That's the amount at risk, not the position size."},
   {"text": "$50,000", "correct": false, "why": "A 10% fall on $50,000 would cost $5,000, ten times your limit."}]}
]
```
