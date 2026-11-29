---
id: m4-03-stop-losses
title: Stop-losses
level: beginner
minutes: 6
module: M4
prerequisites: [m4-02-position-sizing]
glossary_terms: [stop_loss, unrealized_pl, atr, loss_aversion]
try_it: Portfolio||
---

Before you buy, decide when you'd admit you were wrong. A **stop-loss** turns "I'll sell if it goes badly" into a firm rule, made while you're calm. The firm uses an 8% stop-loss, and this lesson explains why stops help and where they fall short.

## The seatbelt

You don't put on a seatbelt because you expect to crash. You put it on because you can't know when you will, and the cost of not wearing one is too high. A stop-loss is a seatbelt for a trade: it caps how badly one decision can hurt you.

## How a stop-loss works

You buy at $100 and set an **8% stop-loss**. If the price falls to **$92**, you sell. The loss on that trade is about 8%, no matter what happens next.

In this app, the Risk agent checks every open position each time it runs. If a position is down 8% or more from its entry, it creates a **SELL** idea marked "STOP-LOSS". That idea still goes to the Approvals page: **you** make the final decision. The Portfolio page shows each position's "room to stop": how much further it can fall before the rule triggers.

## Why stops help

1. **They beat loss aversion.** People hate selling at a loss and tend to hold losers hoping to "get back to even", sometimes all the way down. A pre-set rule removes that temptation.
2. **They keep losses small.** A small loss is easy to recover from; a large one isn't (remember: a 50% loss needs a 100% gain).
3. **They make sizing possible.** If you know where you'll exit, you know your maximum loss, and you can size the position to match.

## Where stops fall short

- **Too tight = noise.** A stock that normally swings 4% a day (check its ATR) will hit a 3% stop just from ordinary wobbles, selling you out right before it recovers.
- **Gaps.** Prices can jump overnight. If bad news hits after the close, the stock might open 20% lower, well below your stop. You get the next available price, not your stop price.
- **They can lock in losses on temporary dips.** That's the price of protection: sometimes the seatbelt locks when you didn't need it.

## Setting a sensible stop

Common approaches:

- A **fixed percentage** (the firm uses 8%).
- Just below a **support level** or a recent swing low: if that breaks, your idea is probably wrong.
- A multiple of **ATR** (for example 2x ATR), so the stop respects the stock's normal movement.

Whatever the method, decide it **before** you buy and write it down.

## Worked example: two trades

*Both companies are made-up. Each position is $5,000.*

**Trade 1: Atlas Freight**, bought at $50 with an 8% stop ($46).
Atlas falls steadily on weak orders. The stop triggers at $46: loss **$400**. Two months later Atlas is at $30. Without the stop, the loss would have been $2,000.

**Trade 2: Northwind Solar**, bought at $60 with a 3% stop ($58.20). Northwind's ATR is 5% of its price.
On day two, a normal wobble takes it to $58.10 and the stop triggers: loss about $150. A week later it's at $68. The stop was too tight for this stock's normal movement.

Same tool, opposite outcomes. The lesson: stops protect you from disasters, but they need to be set with the stock's volatility in mind.

## Key takeaways

> - A stop-loss is a pre-set exit that caps the loss on a trade.
> - The firm uses 8%, and the Risk agent flags stop-loss sells for your approval.
> - Stops counter loss aversion and keep losses small enough to recover from.
> - Stops set tighter than a stock's normal swings get triggered by noise.
> - Prices can gap through a stop, so the actual loss can be bigger.

```quiz
[
 {"question": "You buy at $80 with an 8% stop-loss. At what price does the stop trigger?",
  "options": [
   {"text": "$73.60", "correct": true, "why": "Correct: $80 x (1 - 0.08) = $73.60."},
   {"text": "$72.00", "correct": false, "why": "That's a 10% stop."},
   {"text": "$86.40", "correct": false, "why": "That's 8% above the entry, not below."}]},
 {"question": "In this app, what happens when a position hits the stop-loss?",
  "options": [
   {"text": "Risk creates a SELL idea that waits for your approval", "correct": true, "why": "Right. Nothing is sold without your decision."},
   {"text": "The position is sold automatically with no approval", "correct": false, "why": "Every trade, including stop-loss sells, needs your approval."},
   {"text": "Nothing; stop-losses are ignored", "correct": false, "why": "The Risk agent checks every position on each run."}]},
 {"question": "Why can a stop-loss result in a bigger loss than planned?",
  "options": [
   {"text": "The price can gap past the stop, e.g. overnight", "correct": true, "why": "Yes. You get the next available price."},
   {"text": "Stops always sell at a profit", "correct": false, "why": "Stops are triggered by falls, so they sell at a loss."},
   {"text": "Stops never trigger", "correct": false, "why": "They trigger when the price reaches the level."}]},
 {"question": "A stock's typical daily swing (ATR) is 6%. Is a 2% stop sensible?",
  "options": [
   {"text": "Probably not: normal noise would likely trigger it", "correct": true, "why": "Correct. Stops should respect a stock's normal movement."},
   {"text": "Yes, tighter is always better", "correct": false, "why": "Too tight means being shaken out by ordinary moves."},
   {"text": "ATR has nothing to do with stops", "correct": false, "why": "ATR is a common way to set stop distance."}]}
]
```
