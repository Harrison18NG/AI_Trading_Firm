---
id: m3-02-volume
title: "Volume: how much conviction is behind a move"
level: beginner
minutes: 5
module: M3
prerequisites: [m3-01-candlesticks]
glossary_terms: [volume, liquidity, candlestick]
try_it: Workspace|SPY|
---

Price tells you *where* a stock traded. **Volume** tells you *how much* traded. The bars underneath the Workspace chart are volume, and they help you judge whether a price move had real participation behind it.

## What volume is

Volume is simply the number of shares that changed hands in a period. If 5 million shares of a stock traded today, its volume was 5 million.

Every share bought was also sold, so volume isn't "buying" or "selling". It's a measure of **activity**: how many people cared enough to trade at these prices.

## The crowd at a concert

A street musician playing to three people and a stadium show can play the same song. The crowd tells you how much interest there is. A price move on heavy volume is the stadium: lots of investors agreed to trade at the new prices. A move on light volume is the street corner: it might not mean much.

## Relative volume is what matters

"5 million shares" means nothing on its own. A giant company might trade 50 million shares on a quiet day; a small one might trade 50,000. So compare volume with the stock's **own normal level**.

This app's Watchlist page shows **Volume vs avg**: today's volume divided by the 20-day average.

- **1.0x**: an ordinary day.
- **0.5x**: quiet.
- **3.0x or more**: something happened. Often earnings, news, an index change, or a big fund trading.

## How traders read it

- **Big price move + high volume**: the move had broad participation; people tend to take it more seriously.
- **Big price move + low volume**: fewer participants; the move may be less reliable.
- **Price breaking above a resistance level on high volume**: watched as a sign of real demand.
- **Volume spike with little price change**: lots of trading but buyers and sellers balanced. Worth checking the news.

None of these is a rule that guarantees what comes next. Volume adds context about how much the market "meant it".

## Volume and liquidity

High average volume also means **liquidity**: you can buy or sell easily with small spreads. Thinly traded stocks can jump around on small orders, which is another reason beginners often stick to well-traded stocks and funds.

## Worked example: two up days

*Harbour Coffee (HBRC) is made-up. Its 20-day average volume is 2 million shares.*

| | Price change | Volume | Volume vs avg |
|---|---|---|---|
| Day A | +4% | 7.0 million | **3.5x** |
| Day B | +4% | 1.2 million | **0.6x** |

Both days show the same 4% gain. On Day A, Harbour reported better-than-expected results and volume was three and a half times normal: many investors repositioned. On Day B, nothing much happened; a few buyers pushed the price up on thin trading.

A trader would usually treat Day A's move as more meaningful. That doesn't mean Day A's gains will hold, or that Day B's will reverse. It's one more piece of evidence, not a verdict.

## Key takeaways

> - Volume = number of shares traded; it measures activity, not buying vs selling.
> - Compare volume with the stock's own average (Volume vs avg in the app).
> - Moves on heavy volume tend to be taken more seriously than moves on light volume.
> - A volume spike means something happened: check the news.
> - High average volume also means better liquidity and lower trading costs.

```quiz
[
 {"question": "A stock usually trades 1 million shares a day. Today it traded 4 million. What is its volume vs average?",
  "options": [
   {"text": "4.0x", "correct": true, "why": "Correct: 4 million / 1 million = 4x."},
   {"text": "0.25x", "correct": false, "why": "You divided the wrong way round."},
   {"text": "3 million", "correct": false, "why": "That's the extra volume, not the ratio."}]},
 {"question": "Is high volume a sign that people were buying?",
  "options": [
   {"text": "No: every share bought was also sold; volume measures activity", "correct": true, "why": "Right. Price direction tells you which side was more eager."},
   {"text": "Yes, always", "correct": false, "why": "For every buyer there's a seller."},
   {"text": "Yes, but only on red candles", "correct": false, "why": "Candle colour doesn't change what volume measures."}]},
 {"question": "Two days have the same +5% price move. Which is usually considered more meaningful?",
  "options": [
   {"text": "The one on 3x normal volume", "correct": true, "why": "Yes. Broad participation makes the move more convincing (though not certain)."},
   {"text": "The one on 0.4x normal volume", "correct": false, "why": "Light volume means fewer participants agreed to the new price."},
   {"text": "They are exactly equivalent", "correct": false, "why": "Volume adds context the price change alone doesn't show."}]},
 {"question": "Why compare a stock's volume with its own average instead of other stocks'?",
  "options": [
   {"text": "Normal volume differs hugely between companies", "correct": true, "why": "Correct. 1 million shares is heavy for one stock and tiny for another."},
   {"text": "All stocks trade the same volume", "correct": false, "why": "They vary enormously."},
   {"text": "Volume is meaningless", "correct": false, "why": "It's useful context when compared fairly."}]}
]
```
