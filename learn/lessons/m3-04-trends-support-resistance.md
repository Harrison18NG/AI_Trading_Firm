---
id: m3-04-trends-support-resistance
title: Trends, support and resistance
level: beginner
minutes: 6
module: M3
prerequisites: [m3-03-moving-averages]
glossary_terms: [trend, support, resistance, fifty_two_week_range, stop_loss]
try_it: Workspace|SPY|Technicals
---

Look at enough charts and you'll notice prices often pause at similar levels and move in waves. Traders describe this with three ideas: **trends**, **support** and **resistance**. The Workspace Technicals tab draws support and resistance lines for you.

## Trends: higher highs and higher lows

Prices rarely move in straight lines. They zigzag.

- In an **uptrend**, each peak is higher than the last, and each dip stops higher than the last dip.
- In a **downtrend**, peaks and dips keep getting lower.
- In a **sideways** market (a range), the price bounces between roughly the same levels.

A popular saying is "the trend is your friend": many traders prefer to trade in the direction of the trend. But trends end, often without warning.

## Support: the floor

**Support** is a price area where a falling stock has stopped and bounced before. The idea is that buyers saw value there and stepped in.

Think of a ball bouncing on a floor. Each time it comes down, the floor stops it. Until, one day, the floor gives way.

## Resistance: the ceiling

**Resistance** is a price area where a rising stock has stalled and turned down before, as sellers took profits or broke even.

## Why these levels form

They're partly psychology. Investors remember prices. Someone who bought at $50 and watched it fall to $40 might sell when it returns to $50 "to get their money back": that creates resistance at $50. Others who missed a bounce at $40 might buy the next time it gets there: that creates support.

## How this app finds them

The Technicals tab looks at the last six months of daily highs and lows and finds **swing points**: days where the high (or low) was the highest (or lowest) of the surrounding days. Levels within about 1% of each other are merged. It then shows the three nearest levels below the price (support) and above it (resistance), plus the **52-week high and low**.

## Using them carefully

- Treat them as **zones**, not exact prices.
- A level tested many times tends to get more attention.
- When support breaks, it often becomes resistance later (and vice versa).
- A break can trigger fast moves as stop-losses are hit.
- They help with **planning**: where might a fall pause? Where would a stop-loss make sense? They don't tell you what *will* happen.

## Worked example: a coffee range

*Harbour Coffee (HBRC) is made-up.*

Over six months, Harbour fell to about **$18.00** three times and bounced each time. It rose to about **$23.50** twice and fell back each time. It's now at **$21.00**.

- Support: about **$18.00** (14% below the price).
- Resistance: about **$23.50** (12% above).
- A trader might think: "If I bought here, a stop-loss somewhat below $18 makes sense, because a break below support would mean my idea was wrong." That's using support for risk planning.
- Then Harbour falls through $18 on bad news and closes at $16.80. Support has failed. Under the "flip" idea, $18 may now act as resistance if the price tries to recover.

## Key takeaways

> - Uptrends make higher highs and higher lows; downtrends the opposite.
> - Support is a level where falls have stopped; resistance where rises have stalled.
> - They're zones driven partly by investor memory and psychology.
> - Broken support often becomes resistance, and vice versa.
> - Use them to plan risk, not to predict.

```quiz
[
 {"question": "Which pattern describes an uptrend?",
  "options": [
   {"text": "Higher highs and higher lows", "correct": true, "why": "Correct. Each peak and each dip is higher than the last."},
   {"text": "Lower highs and lower lows", "correct": false, "why": "That's a downtrend."},
   {"text": "The price never falls", "correct": false, "why": "Uptrends include dips; they just stop at higher levels."}]},
 {"question": "A stock has bounced near $40 four times. What is $40 likely to be called?",
  "options": [
   {"text": "Support", "correct": true, "why": "Right. A level where falls have repeatedly stopped."},
   {"text": "Resistance", "correct": false, "why": "Resistance is where rises stall, above the price."},
   {"text": "The 52-week high", "correct": false, "why": "Bounces from below are lows, not highs."}]},
 {"question": "What often happens to a support level after the price breaks below it?",
  "options": [
   {"text": "It can act as resistance on the way back up", "correct": true, "why": "Yes. Former floors often become ceilings."},
   {"text": "It disappears and never matters again", "correct": false, "why": "Old levels often still attract attention."},
   {"text": "The stock is guaranteed to recover above it", "correct": false, "why": "Nothing guarantees a recovery."}]},
 {"question": "What is a sensible way to use support and resistance?",
  "options": [
   {"text": "To plan risk, such as where a stop-loss might go", "correct": true, "why": "Correct. They're planning tools, not predictions."},
   {"text": "As exact prices where the stock must turn", "correct": false, "why": "They're zones, and they fail regularly."},
   {"text": "To know a company's profits", "correct": false, "why": "Chart levels say nothing about the business itself."}]}
]
```
