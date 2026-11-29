---
id: m3-05-rsi-and-macd
title: "RSI and MACD: what they can and can't tell you"
level: beginner
minutes: 7
module: M3
prerequisites: [m3-03-moving-averages]
glossary_terms: [rsi, macd, bollinger_bands, atr, moving_average]
try_it: Workspace|SPY|Technicals
---

The Technicals tab shows two panels under the price chart: **RSI** and **MACD**. They're popular "momentum indicators": formulas that turn recent prices into a single gauge. Used carefully they add context. Used as magic signals they mislead. This lesson explains both honestly.

## RSI: how stretched is the move?

The **Relative Strength Index** compares the size of recent up-days with recent down-days, usually over 14 days, and squeezes the result onto a 0-100 scale.

- **Around 50**: gains and losses have been roughly balanced.
- **Above 70**: called **overbought**. The stock has risen strongly and steadily.
- **Below 30**: called **oversold**. It has fallen strongly and steadily.

Think of a rubber band. RSI tells you how stretched it is. A very stretched band *might* snap back, but it can also keep stretching for a surprisingly long time.

**What RSI can't tell you:** "overbought" does not mean "about to fall" and "oversold" does not mean "about to rise". In strong uptrends, RSI can stay above 70 for weeks while the price keeps climbing. Buying everything below 30 in a crash can mean catching a falling knife.

## MACD: is momentum shifting?

**MACD** (moving average convergence divergence) is built from moving averages:

- The **MACD line** = 12-day average minus 26-day average (both a type called exponential, which weights recent days more).
- The **signal line** = a 9-day average of the MACD line.
- The **histogram** = MACD minus signal, drawn as bars.

When the MACD line crosses **above** the signal line (histogram turns positive), traders call it a **bullish crossover**: short-term momentum is picking up. Crossing **below** is a **bearish crossover**. The app's technical summary mentions crossovers in the last 10 days, such as "MACD bullish crossover 3 days ago".

**What MACD can't tell you:** it's built from moving averages, so it **lags**. By the time it crosses, much of the move may have happened. In sideways markets it crosses back and forth constantly, producing false signals.

## Two more you'll see

- **Bollinger Bands** draw a band two standard deviations around the 20-day average. %B shows where the price sits: 0 at the lower band, 1 at the upper. Touching a band isn't a signal by itself.
- **ATR** (average true range) measures a typical daily swing. It's most useful for **risk**: a stock with an ATR of 4% will routinely move 4% in a day, so a 3% stop-loss would be hit by normal noise.

## How to use indicators sensibly

1. **Combine, don't rely.** An indicator agreeing with the trend, volume and fundamentals is more interesting than one indicator alone.
2. **Use them for questions, not answers.** "RSI is 82: has this run too far, too fast? Is there a reason?"
3. **Remember they're all derived from price.** They don't contain new information about the business.

## Worked example: Northwind Solar

*Northwind Solar (NWSL) is made-up.*

The Technicals tab shows: price **$64**, up 28% in three weeks; **RSI 81**; MACD bullish crossover **12 days ago**, histogram still positive but shrinking; **ATR 4.5%** of price.

A fair reading:
- The move has been strong and one-sided (RSI 81 = very stretched).
- Momentum turned up nearly two weeks ago and is now slowing (histogram shrinking).
- Daily swings of about 4.5% are normal for this stock, so any position should be small and any stop-loss not too tight.

What it does **not** say: that Northwind will fall tomorrow. Stretched stocks can keep rising. A good question to ask yourself: "Would I still be interested if I ignored the recent jump and looked only at the business?"

## Key takeaways

> - RSI (0-100) shows how one-sided recent moves were; above 70 overbought, below 30 oversold.
> - Overbought doesn't mean 'will fall'; oversold doesn't mean 'will rise'.
> - MACD crossovers show shifting momentum but lag and whipsaw in sideways markets.
> - ATR measures normal daily swings and is most useful for sizing and stop-losses.
> - Indicators are derived from price: use them to ask questions, alongside other evidence.

```quiz
[
 {"question": "A stock's RSI is 78. What is the most accurate statement?",
  "options": [
   {"text": "Recent gains have been strong and one-sided; it isn't a guarantee of a fall", "correct": true, "why": "Correct. Overbought stocks can stay overbought for weeks."},
   {"text": "The stock will fall tomorrow", "correct": false, "why": "RSI doesn't predict timing or direction reliably."},
   {"text": "The company's profits are 78% higher", "correct": false, "why": "RSI is calculated from prices only."}]},
 {"question": "What is a MACD bullish crossover?",
  "options": [
   {"text": "The MACD line crossing above its signal line", "correct": true, "why": "Right. It suggests short-term momentum is picking up."},
   {"text": "The price crossing $100", "correct": false, "why": "Crossovers involve the MACD and signal lines, not round numbers."},
   {"text": "RSI rising above 70", "correct": false, "why": "That's RSI 'overbought', a different indicator."}]},
 {"question": "Why do MACD signals often come late?",
  "options": [
   {"text": "It's built from moving averages, which lag price", "correct": true, "why": "Yes. Averages react after the price has already moved."},
   {"text": "The data is delayed by a week", "correct": false, "why": "The data is current; the formula itself lags."},
   {"text": "It only updates monthly", "correct": false, "why": "It updates with each new price."}]},
 {"question": "A stock's ATR is 5% of its price. What does that suggest for a 2% stop-loss?",
  "options": [
   {"text": "It would likely be triggered by normal daily swings", "correct": true, "why": "Correct. A 2% stop is smaller than the stock's typical daily move."},
   {"text": "It's perfectly safe from being triggered", "correct": false, "why": "Typical swings are bigger than the stop."},
   {"text": "ATR has nothing to do with stop-losses", "correct": false, "why": "ATR is one of the most common inputs for setting stops."}]}
]
```
