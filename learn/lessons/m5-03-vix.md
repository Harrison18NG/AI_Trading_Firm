---
id: m5-03-vix
title: "The VIX: the market's fear gauge"
level: beginner
minutes: 5
module: M5
prerequisites: [m4-04-volatility-and-drawdown]
glossary_terms: [vix, volatility, risk_on_off]
try_it: Market pulse||
---

When markets get scary, news reports often mention "the VIX". It's nicknamed the market's **fear gauge**. This lesson explains what it measures, how the app uses it, and why a high reading isn't a forecast.

## What the VIX measures

The VIX is calculated from the prices of **options** on the S&P 500. Options are contracts people use, among other things, to protect against big moves. When investors are worried, they pay more for that protection, and the VIX rises.

So the VIX is the market's **expected** volatility over the next 30 days, expressed as an annualised percentage. A VIX of 20 roughly means the options market expects the S&P 500 to move about 20% a year (annualised), or very roughly 1.25% a day on a typical day.

## Smoke alarm, not fire

Think of the VIX like a smoke alarm. It goes off when people smell smoke. Sometimes there's a real fire; sometimes it's burnt toast. And a quiet alarm doesn't mean a fire can't start tomorrow.

## Typical levels

Rough guide (not hard rules):

- **Below about 15**: calm markets.
- **15-25**: normal, with some worry.
- **Above about 25-30**: stressed.
- **Above 40**: panic, seen during major crises.

This app treats **VIX below 16 as calm (+1)** and **above 24 as stressed (-1)** in the market regime. It also scores the VIX's **1-month change**: a rise of more than 20% counts as fear building (-1); a fall of more than 20% as fear fading (+1).

## What the VIX can and can't tell you

**Can:** how nervous investors are right now, and whether that nervousness is rising or falling. Useful context for position sizing and for understanding why everything seems to be moving together.

**Can't:** where prices will go. A high VIX has sometimes come near market lows (when fear peaked), but it can also stay high while prices keep falling. A low VIX can come before sudden shocks.

## Why it tends to spike when stocks fall

Markets usually fall faster than they rise. Sharp drops cause a rush for protection, so the VIX tends to jump when stocks slide and drift lower during calm rises. That's why the VIX and the S&P 500 often move in opposite directions. In the macro strip, the app shows the VIX's direction in a neutral colour, because a rising VIX isn't good news even though its number went up.

## Worked example: a nervous month

*Illustrative numbers.*

- Start of the month: S&P 500 at 5,000, **VIX 14** (calm, regime +1 for VIX level).
- A surprise banking problem: over two weeks the S&P 500 falls to 4,600 (-8%) and the **VIX jumps to 28** (+100% in a month).
- The app's regime now scores the VIX level **-1** (above 24) and the VIX change **-1** (up more than 20%). Combined with other signals, the label may move to Risk-off.
- Two weeks later, the problem is contained. The S&P 500 recovers to 4,800 and the VIX eases to 19.

Was the spike a signal to sell, or to buy? Neither, by itself. It told you fear had arrived. What you do depends on your plan, your sizing and your cash, decided before the spike.

## Key takeaways

> - The VIX measures expected S&P 500 volatility, from options prices.
> - It rises when investors are nervous and falls when they're calm.
> - This app scores VIX < 16 as calm, > 24 as stressed, and big 1-month changes.
> - A high VIX describes fear; it doesn't predict direction.
> - The VIX often rises when stocks fall, because falls tend to be sharp.

```quiz
[
 {"question": "What does the VIX measure?",
  "options": [
   {"text": "Expected volatility of the S&P 500 over the next 30 days", "correct": true, "why": "Correct. It's derived from options prices."},
   {"text": "Yesterday's S&P 500 return", "correct": false, "why": "It looks forward and measures expected swings, not past returns."},
   {"text": "The number of stocks that rose today", "correct": false, "why": "That's a breadth measure, not the VIX."}]},
 {"question": "In this app, a VIX of 27 scores what for 'VIX level'?",
  "options": [
   {"text": "-1 (stressed, above 24)", "correct": true, "why": "Right. Above 24 counts as stressed."},
   {"text": "+1 (calm)", "correct": false, "why": "Calm is below 16."},
   {"text": "0 (normal)", "correct": false, "why": "Normal is between 16 and 24."}]},
 {"question": "The VIX just spiked to 35. What can you conclude?",
  "options": [
   {"text": "Investors are very nervous; it doesn't tell you where prices go next", "correct": true, "why": "Yes. It describes fear, not direction."},
   {"text": "Prices will definitely keep falling", "correct": false, "why": "Spikes have sometimes come near lows."},
   {"text": "Prices will definitely rise tomorrow", "correct": false, "why": "Nobody knows that."}]},
 {"question": "Why does the VIX often rise when stocks fall?",
  "options": [
   {"text": "Falls tend to be sharp, so investors rush to buy protection", "correct": true, "why": "Correct. Demand for options protection pushes the VIX up."},
   {"text": "The VIX is calculated as minus the S&P 500", "correct": false, "why": "It's calculated from option prices, not directly from the index level."},
   {"text": "It's a coincidence", "correct": false, "why": "There's a clear reason: demand for protection."}]}
]
```
