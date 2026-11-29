---
id: m5-04-risk-on-risk-off
title: Risk-on vs risk-off
level: beginner
minutes: 6
module: M5
prerequisites: [m5-01-sectors, m5-03-vix]
glossary_terms: [risk_on_off, market_regime, breadth, defensive_cyclical, us_dollar_index, gold]
try_it: Market pulse||
---

Some days it feels like the whole market moves as one. That's because investors collectively shift between feeling brave and feeling cautious. People call it **risk-on** and **risk-off**. This app turns the idea into a transparent score: the **market regime** shown on every page.

## The weather forecast for investing

Before a hike you check the weather. It doesn't tell you which path to take, but it changes how you prepare. The market regime is similar: it doesn't tell you what to buy, but it describes the conditions your ideas will face.

## What risk-on and risk-off look like

**Risk-on** (investors feel confident):
- Stock indexes rising, above their moving averages.
- Cyclical sectors (technology, consumer discretionary, industrials) leading.
- VIX low or falling.
- Many stocks joining the rise (strong breadth).

**Risk-off** (investors seek safety):
- Indexes falling, below their moving averages.
- Defensive sectors (utilities, staples, health care) leading.
- VIX high or rising.
- Often: government bonds and gold in demand, the US dollar stronger.

## How the app scores it

The Market pulse page explains every signal. Seven signals each score **+1** (risk-on), **0** or **-1** (risk-off):

1. SPY vs its 50-day average.
2. SPY vs its 200-day average.
3. VIX level (below 16 calm, above 24 stressed).
4. VIX 1-month change (±20%).
5. Cyclicals vs defensives over 20 days.
6. **Breadth**: % of your watchlist above its 50-day average (above 60% strong, below 40% weak).
7. 10-year yield: a rise of more than 25bp in a month is a headwind.

A total of **+2 or more** is labelled Risk-on, **-2 or less** Risk-off, otherwise Neutral. The thresholds are in `market_pulse.py` and can be tuned.

## Breadth: is everyone joining in?

**Breadth** measures participation. If the index rises but only a handful of giant companies are doing the lifting, the rally is **narrow** and can be fragile. If most stocks are rising, it's **broad**. The Market pulse page shows advancers vs decliners and the % of your watchlist above its 50- and 200-day averages.

## How the regime is used

The Research agent sees a short MARKET CONTEXT block with the regime. Its instructions say: in risk-off conditions, favour defensive ideas and lower conviction on new buys. The Analyst and debate judge see it too.

## What the regime can't do

It summarises the **recent past**. Moods can flip within days. A risk-off reading near the end of a fall and a risk-on reading near the end of a rally are both possible. Treat it as context for sizing and caution, not a timing signal.

## Worked example: reading a regime

*Illustrative readings.*

| Signal | Reading | Points |
|---|---|---|
| SPY vs 50-day | 3.8% below | -1 |
| SPY vs 200-day | 0.7% below | -1 |
| VIX level | 23.8 (normal) | 0 |
| VIX 1-month change | +41% | -1 |
| Cyclicals vs defensives | defensives lead by 7 pts | -1 |
| Breadth | 10% above 50-day | -1 |
| 10Y yield 1-month | -11bp | 0 |
| **Total** | | **-5: Risk-off** |

Summary: "Risk-off: SPY below 50D, SPY below 200D, VIX rising". A sensible response isn't "sell everything". It's more like: be more selective, keep positions smaller, check that the cash buffer is intact, and expect bigger swings.

## Key takeaways

> - Risk-on = investors feel brave; risk-off = investors seek safety.
> - The app scores 7 signals to label the regime Risk-on, Neutral or Risk-off.
> - Breadth shows whether a move is broad or driven by a few stocks.
> - The Research agent adjusts its ideas to the regime.
> - The regime describes the recent past; it can change quickly and isn't a timing tool.

```quiz
[
 {"question": "Which combination looks most risk-off?",
  "options": [
   {"text": "Falling index, rising VIX, defensives leading", "correct": true, "why": "Correct. All three point to caution."},
   {"text": "Rising index, falling VIX, cyclicals leading", "correct": false, "why": "That's a classic risk-on picture."},
   {"text": "Rising index and strong breadth", "correct": false, "why": "That suggests confidence, not caution."}]},
 {"question": "The seven regime signals add up to +3. What label does the app show?",
  "options": [
   {"text": "Risk-on (+2 or more)", "correct": true, "why": "Right. +2 or more is Risk-on."},
   {"text": "Neutral", "correct": false, "why": "Neutral is between -1 and +1."},
   {"text": "Risk-off", "correct": false, "why": "Risk-off is -2 or less."}]},
 {"question": "The index is rising but only 25% of stocks are above their 50-day average. What does that suggest?",
  "options": [
   {"text": "A narrow rally driven by a few stocks", "correct": true, "why": "Yes. Weak breadth means most stocks aren't joining in."},
   {"text": "A very broad, healthy rally", "correct": false, "why": "Broad rallies have most stocks participating."},
   {"text": "Breadth doesn't matter", "correct": false, "why": "It's a useful check on how strong a move really is."}]},
 {"question": "What is the best way to use a Risk-off reading?",
  "options": [
   {"text": "As context: be more selective and cautious with size", "correct": true, "why": "Correct. It describes conditions, not exact timing."},
   {"text": "Sell everything immediately", "correct": false, "why": "The regime isn't a timing signal and can flip quickly."},
   {"text": "Ignore it completely", "correct": false, "why": "It's useful context for sizing and expectations."}]}
]
```
