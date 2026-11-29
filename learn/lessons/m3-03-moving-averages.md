---
id: m3-03-moving-averages
title: Moving averages
level: beginner
minutes: 6
module: M3
prerequisites: [m3-01-candlesticks]
glossary_terms: [moving_average, trend, market_regime]
try_it: Workspace|SPY|
---

Daily prices are noisy. A **moving average** smooths them into a single line so you can see the underlying direction. The 50-day and 200-day averages are some of the most watched lines in markets, and this app uses them in several places, including the market regime.

## Smoothing out the bumps

Imagine tracking your weight. It jumps around by a kilo from day to day depending on what you ate and drank. Your average over the last 30 days moves much more slowly, and tells you whether you're really gaining or losing. A moving average does the same for prices.

## How it's calculated

A **20-day moving average** is the average of the last 20 closing prices. Tomorrow, the oldest day drops off and the newest is added, so the average "moves". Plot it every day and you get a smooth line.

- **20-day (MA20)**: short-term trend; follows the price closely.
- **50-day (MA50)**: medium-term trend.
- **200-day (MA200)**: long-term trend; moves slowly.

In the Workspace chart you can switch MA20, MA50 and MA200 on and off with the pills above the chart.

## How people use them

**1. Where is the price relative to its averages?**
- Price above a rising 200-day average: the long-term trend has been up.
- Price below a falling 200-day average: the long-term trend has been down.

This app's market regime scores **SPY versus its 50- and 200-day averages** for exactly this reason, and the Technicals summary starts with a line like "Uptrend: above 50D and 200D MA".

**2. Distance from the average.** The Watchlist shows "vs 50D MA": how far the price is above or below its 50-day average, in %. A price far above its average has run up quickly; far below has fallen quickly.

**3. Crossovers.** When a shorter average crosses above a longer one (for example MA50 above MA200), traders call it a bullish cross (sometimes a "golden cross"); the opposite is a bearish cross ("death cross").

## What they can't do

- **They lag.** An average is built from past prices, so it confirms a trend *after* it has started and signals a turn *after* it has happened.
- **They whipsaw in sideways markets.** When prices chop back and forth, crossovers flip repeatedly and give false signals.
- **They don't know about the business.** A falling average doesn't tell you why investors are selling.

Moving averages are a tidy summary of the past. Treat them as context.

## Worked example: Harbour Coffee's averages

*Harbour Coffee (HBRC) is made-up.*

- Price: **$22.00**
- 50-day average: **$20.00**, rising
- 200-day average: **$18.50**, rising

Reading: the price is **10% above** its 50-day average (22 / 20 - 1) and about 19% above its 200-day. Both averages are rising. The trend over recent months has clearly been up, and the recent run has been quick.

Now suppose a poor earnings report sends the price to **$19.50**. It's now below the 50-day ($20.00) but still above the 200-day ($18.50). The app would describe this as a "pullback in an uptrend". Whether it keeps falling, steadies or recovers is unknown; the averages only describe where it has been.

## Key takeaways

> - A moving average is the average closing price over recent days, updated daily.
> - The 50-day and 200-day averages are the most watched trend lines.
> - Price above rising averages = uptrend so far; below falling averages = downtrend so far.
> - Averages lag and give false signals in choppy markets.
> - Use them as a summary of the past, not a prediction.

```quiz
[
 {"question": "The last five closing prices are $10, $11, $12, $11 and $11. What is the 5-day moving average?",
  "options": [
   {"text": "$11", "correct": true, "why": "Correct: (10 + 11 + 12 + 11 + 11) / 5 = 55 / 5 = 11."},
   {"text": "$12", "correct": false, "why": "That's the highest close, not the average."},
   {"text": "$55", "correct": false, "why": "That's the sum; divide by 5."}]},
 {"question": "A stock trades above its rising 200-day average. What does that describe?",
  "options": [
   {"text": "The long-term trend has been up", "correct": true, "why": "Right. It describes the past trend, not the future."},
   {"text": "The stock is guaranteed to keep rising", "correct": false, "why": "Trends can end at any time."},
   {"text": "The stock is overvalued", "correct": false, "why": "Moving averages say nothing about value."}]},
 {"question": "What is the main weakness of moving averages?",
  "options": [
   {"text": "They lag, because they're built from past prices", "correct": true, "why": "Yes. They confirm trends late and whipsaw in sideways markets."},
   {"text": "They are too fast to follow", "correct": false, "why": "Slowness (lag) is the issue, not speed."},
   {"text": "They only work for ETFs", "correct": false, "why": "They can be drawn for any traded price."}]},
 {"question": "Price $33, 50-day average $30. How far above its 50-day average is it?",
  "options": [
   {"text": "10%", "correct": true, "why": "Correct: 33 / 30 - 1 = 0.10."},
   {"text": "3%", "correct": false, "why": "$3 is the dollar gap; as a % of $30 it's 10%."},
   {"text": "9%", "correct": false, "why": "That's 3 / 33; the comparison is against the average ($30)."}]}
]
```
