---
id: m4-04-volatility-and-drawdown
title: Volatility and drawdown
level: beginner
minutes: 6
module: M4
prerequisites: [m4-02-position-sizing]
glossary_terms: [volatility, drawdown, beta, sharpe_ratio, return_pct, atr]
try_it: Performance||
---

Two investments can both return 10% a year and feel completely different to own. One rises gently; the other lurches up and down. **Volatility** measures the lurching, and **drawdown** measures the worst of it. Both appear on this app's Performance page.

## The two car journeys

Two drivers reach the same city in the same time. One drives smoothly on a highway. The other speeds, brakes hard, takes wrong turns and doubles back. Same result, but you'd much rather be in the first car, and in the second you might have jumped out halfway.

Investing is the same: the path matters, because a bumpy path tempts people to give up at the worst moment.

## Volatility

**Volatility** measures how much prices swing, usually as an annualised percentage (statistically, the standard deviation of returns scaled to a year).

- About **15-20%**: a broad stock index in normal times.
- **30-50%**: a typical individual growth stock.
- **50%+**: very jumpy. The firm halves its position cap above this level.

The Watchlist shows "Vol (ann)" for each ticker. Higher volatility means bigger possible moves in **both** directions over a short time.

## Beta

**Beta** compares a stock's moves with the market's. Beta 1 means it has tended to move with the market; 1.5 means about 50% more; 0.5 about half. It's based on the past and can change.

## Drawdown

A **drawdown** is the fall from a peak to a low. **Maximum drawdown** is the worst one over a period. It answers: "what's the most I would have been down?"

Drawdowns matter because recovering takes a bigger percentage gain than the loss:

| Loss | Gain needed to recover |
|---|---|
| 10% | 11% |
| 20% | 25% |
| 33% | 50% |
| 50% | 100% |

## Return per unit of risk: the Sharpe ratio

The Performance page shows a **Sharpe ratio**: average return divided by volatility, annualised. It rewards smooth returns over bumpy ones. A higher Sharpe means more return for each unit of risk. The app only shows it after 20+ trading days, because short histories are mostly noise.

## Why this matters for you

- Volatility tells you **how big your positions should be**.
- Drawdown tells you **how painful the bad times were**, which is what really tests whether you can stick with a plan.
- Judge results by **return and risk together**: a 12% return with a 40% drawdown along the way may be worse, for you, than 9% with a 10% drawdown.

## Worked example: two funds

*Both funds are made-up. Each starts at $10,000.*

| | Steady Fund | Rollercoaster Fund |
|---|---|---|
| Final value after 3 years | $13,000 | $13,000 |
| Volatility | 12% | 38% |
| Worst point | $9,400 | $6,100 |
| **Maximum drawdown** | **-6%** (from $10,000) | **-39%** (from $10,000) |

Both ended at $13,000. But an investor in the Rollercoaster Fund watched $10,000 shrink to $6,100 at one point. Many people sell during a fall like that, locking in the loss and missing the recovery. The Steady Fund's investor barely noticed its dip. Same return; very different experience, and a very different chance of actually staying invested.

## Key takeaways

> - Volatility measures how much prices swing; higher means bigger moves both ways.
> - Beta compares a stock's moves with the market's.
> - Drawdown is the fall from a peak; losses need larger gains to recover.
> - The Sharpe ratio measures return per unit of volatility.
> - Judge investments on return and risk together, not return alone.

```quiz
[
 {"question": "Your portfolio peaked at $20,000 and fell to $15,000. What is the drawdown?",
  "options": [
   {"text": "25%", "correct": true, "why": "Correct: ($20,000 - $15,000) / $20,000 = 25%."},
   {"text": "33%", "correct": false, "why": "That's the gain needed to recover, not the drawdown."},
   {"text": "$15,000", "correct": false, "why": "That's the low value, not the size of the fall."}]},
 {"question": "A stock has a beta of 2. What has it tended to do?",
  "options": [
   {"text": "Move about twice as much as the market", "correct": true, "why": "Right, in both directions."},
   {"text": "Always rise twice as fast as the market", "correct": false, "why": "It also tends to fall about twice as much."},
   {"text": "Move independently of the market", "correct": false, "why": "That would be a beta near 0."}]},
 {"question": "Two funds returned the same. Fund A had 10% volatility, Fund B 35%. Which had the better return for its risk?",
  "options": [
   {"text": "Fund A", "correct": true, "why": "Yes. Same return with much less volatility means a higher Sharpe ratio."},
   {"text": "Fund B", "correct": false, "why": "It took more risk for the same return."},
   {"text": "They are identical", "correct": false, "why": "The return is the same but the risk isn't."}]},
 {"question": "Why does drawdown matter to real investors?",
  "options": [
   {"text": "Deep falls tempt people to sell at the worst time", "correct": true, "why": "Correct. The path, not just the end point, decides whether people stay invested."},
   {"text": "It doesn't if the final return is the same", "correct": false, "why": "The experience along the way strongly affects behaviour."},
   {"text": "Drawdowns only happen to bad investors", "correct": false, "why": "Every investment experiences drawdowns."}]}
]
```
