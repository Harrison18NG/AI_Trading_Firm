---
id: m3-01-candlesticks
title: "Candlesticks: one day in one shape"
level: beginner
minutes: 5
module: M3
prerequisites: [m1-04-why-prices-move]
glossary_terms: [candlestick, volatility, trend]
try_it: Workspace|SPY|
---

The main chart in this app's Workspace is a **candlestick chart**. Each little shape packs four prices into one picture. Once you can read one candle, you can read the whole chart at a glance.

## The four prices

For any period (usually one day), a candle shows:

- **Open**: the first trade price of the day.
- **Close**: the last trade price of the day.
- **High**: the highest price reached.
- **Low**: the lowest price reached.

## Anatomy of a candle

- The thick part is the **body**. It spans from the open to the close.
- The thin lines above and below are **wicks** (or shadows). They stretch to the high and the low.
- **Green (rising) candle**: the close was above the open. The price ended the day higher than it started.
- **Red (falling) candle**: the close was below the open.

In this app's dark theme, rising candles are green and falling ones red; in the light theme slightly darker shades are used so they're easier to see.

## Reading the shape

Think of each candle as the story of a tug-of-war between buyers and sellers:

- **Long green body, short wicks**: buyers were in control most of the day.
- **Long red body**: sellers dominated.
- **Small body, long wicks**: lots of back-and-forth, but the day ended close to where it started. Indecision.
- **Long lower wick**: the price fell during the day but buyers pushed it back up before the close.
- **Long upper wick**: the price rose but sellers pushed it back down.

## Why one candle means little

Traders have names for dozens of candle patterns ("hammer", "doji", "engulfing"). It's fun, but be careful: a single candle, or even a short pattern, is a description of what **already happened**. On its own it has little reliable power to predict what happens next. Candles are most useful for understanding **context**: how volatile a stock is, whether a big move held into the close, and where the price has struggled.

## Changing the time frame

The Workspace lets you switch ranges. On 1D and 1W, each candle covers a few minutes; on 1M to 1Y each candle is one day; on 5Y each candle is one week. Same shape, different period. A "big" daily candle might look tiny on a five-year chart.

## Worked example: reading two days

*Harbour Coffee (HBRC) is made-up.*

**Monday**: open $20.00, high $20.90, low $19.80, close $20.80.
- Green candle (close above open), body from $20.00 to $20.80, short wicks.
- Buyers were in charge most of the day, and the price held near the high into the close.

**Tuesday**: open $20.90, high $21.60, low $20.40, close $20.60.
- Red candle (close below open), with a long upper wick to $21.60.
- The price pushed higher early, but sellers drove it down to finish below the open.

Does Tuesday mean the price will fall on Wednesday? Not necessarily. It tells you buyers couldn't hold the higher prices *that day*. Combined with other information (volume, trend, news) it becomes useful context, not a signal.

## Key takeaways

> - Each candle shows open, high, low and close for one period.
> - Body = open to close; wicks = high and low.
> - Green means it closed higher than it opened; red means lower.
> - Long wicks show prices that were reached but rejected.
> - Candles describe the past; on their own they're weak predictors.

```quiz
[
 {"question": "A candle opens at $50 and closes at $48. What colour is it?",
  "options": [
   {"text": "Red (it closed below the open)", "correct": true, "why": "Correct. Falling candles are red."},
   {"text": "Green", "correct": false, "why": "Green means the close was above the open."},
   {"text": "It has no colour", "correct": false, "why": "Every candle with a different open and close is green or red."}]},
 {"question": "What do the thin wicks of a candle show?",
  "options": [
   {"text": "The highest and lowest prices of the period", "correct": true, "why": "Right. The body shows open to close; wicks reach the high and low."},
   {"text": "The trading volume", "correct": false, "why": "Volume is shown separately, in the bars below the chart."},
   {"text": "Next day's expected price", "correct": false, "why": "Candles only describe what already happened."}]},
 {"question": "A candle has a long upper wick and closes near its low. What happened?",
  "options": [
   {"text": "The price rose during the period but sellers pushed it back down", "correct": true, "why": "Yes. Higher prices were reached but not held."},
   {"text": "The price rose steadily and closed at the high", "correct": false, "why": "Then it would close near the top with a short upper wick."},
   {"text": "Nothing traded that day", "correct": false, "why": "A candle with a range means trades happened."}]},
 {"question": "How much should you rely on a single candle pattern to predict tomorrow?",
  "options": [
   {"text": "Very little; it's context, not a reliable forecast", "correct": true, "why": "Correct. Combine it with trend, volume and fundamentals."},
   {"text": "Completely; patterns always repeat", "correct": false, "why": "Patterns often fail; no single shape is a reliable forecast."},
   {"text": "Only on Mondays", "correct": false, "why": "The day of the week doesn't change how reliable a pattern is."}]}
]
```
