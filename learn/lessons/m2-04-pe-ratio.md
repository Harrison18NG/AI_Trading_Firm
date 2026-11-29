---
id: m2-04-pe-ratio
title: P/E and forward P/E
level: beginner
minutes: 7
module: M2
prerequisites: [m2-03-eps]
glossary_terms: [pe, forward_pe, eps, valuation, ev_ebitda, price_to_book]
try_it: Workspace|MSFT|Peers
---

Is a stock expensive? The share price alone can't tell you. The **price-to-earnings ratio (P/E)** compares the price with the profit behind it. It's the most quoted valuation number, and also one of the most misunderstood.

## Buying a business

Imagine buying a small business that makes **$50,000 a year** in profit. If the owner asks $500,000, you're paying **10 times** its yearly profit. If they ask $1.5 million, you're paying **30 times**. The second is "more expensive" relative to profit, unless you expect profits to grow a lot.

That multiple is the P/E.

## The formula

**P/E = share price / earnings per share.**

A stock at $60 with EPS of $3 has a P/E of **20**: you pay $20 for every $1 of yearly profit.

- **Trailing P/E (ttm)** uses the last 12 months' actual EPS.
- **Forward P/E** uses analysts' estimated EPS for the next 12 months.

If profits are expected to grow, the forward P/E is lower than the trailing P/E. If profits are expected to fall, it's higher.

## High P/E isn't automatically bad

A high P/E means investors expect strong future growth, so they're paying up today. That can be justified: a company doubling profits every few years will look "cheap" later at today's price. Or it can be over-optimistic, and the price falls if growth disappoints.

## Low P/E isn't automatically cheap

A low P/E can mean a genuine bargain, or that investors expect profits to shrink. A company whose best years are behind it can sit on a low P/E for a long time (sometimes called a **value trap**).

## How to use it sensibly

1. **Compare with peers.** P/E norms differ by industry. The app's Peers tab shows a peer median for exactly this reason (and deliberately leaves P/E uncoloured, because neither high nor low is automatically better).
2. **Compare with its own history.** The app's "valuation context" card shows a company's P/E at past year-ends. Today's P/E far below its usual range raises a question: are profits about to fall, or is the market too pessimistic?
3. **Look at growth alongside it.** A P/E of 30 with 30% growth is very different from a P/E of 30 with 3% growth.
4. **Negative earnings = no meaningful P/E.** Loss-making companies show "—".

## Other valuation ratios you'll see

- **EV/EBITDA** compares the whole company's value (including debt) with its operating cash profit. It's fairer when companies carry very different amounts of debt.
- **Price-to-book (P/B)** compares market value with the accounting value of assets. Most useful for banks and asset-heavy businesses.

## Worked example: two coffee chains

*Both companies are made-up.*

| | Harbour Coffee (HBRC) | Summit Roasters (SMRT) |
|---|---|---|
| Price | $24 | $36 |
| Trailing EPS | $1.20 | $1.80 |
| **Trailing P/E** | **20** | **20** |
| Expected EPS next year | $1.50 | $1.70 |
| **Forward P/E** | **16** | **21** |
| Expected growth | +25% | -6% |

Same trailing P/E, very different stories. Harbour's profits are expected to grow, so its forward P/E is lower. Summit's are expected to fall, so its forward P/E is higher. Neither tells you what to do: forecasts can be wrong in both directions. But the P/E alone would have hidden the difference completely.

## Key takeaways

> - P/E = price / EPS: dollars paid for each $1 of yearly profit.
> - Trailing P/E uses past earnings; forward P/E uses forecasts (often wrong).
> - A high P/E reflects growth expectations; a low P/E can be a bargain or a warning.
> - Compare with peers, the company's own history and its growth rate.
> - P/E is a starting question, never an answer by itself.

```quiz
[
 {"question": "A stock trades at $80 with EPS of $4. What is its P/E?",
  "options": [
   {"text": "20", "correct": true, "why": "Correct: $80 / $4 = 20."},
   {"text": "320", "correct": false, "why": "You multiplied; P/E divides price by EPS."},
   {"text": "0.05", "correct": false, "why": "That's EPS / price, the other way round."}]},
 {"question": "Which statement about a high P/E is most accurate?",
  "options": [
   {"text": "It means investors expect strong growth; it isn't automatically bad", "correct": true, "why": "Right. It's justified if the growth arrives, painful if it doesn't."},
   {"text": "It always means the stock will fall", "correct": false, "why": "High-P/E stocks can keep rising if growth delivers."},
   {"text": "It means the company is losing money", "correct": false, "why": "Loss-making companies don't have a meaningful P/E at all."}]},
 {"question": "A company's forward P/E is much lower than its trailing P/E. What does that suggest?",
  "options": [
   {"text": "Analysts expect earnings to grow", "correct": true, "why": "Yes: higher expected EPS makes the forward P/E smaller."},
   {"text": "Analysts expect earnings to fall", "correct": false, "why": "Falling expected EPS would make the forward P/E higher."},
   {"text": "The share price will double", "correct": false, "why": "P/E says nothing certain about future prices."}]},
 {"question": "Why does the app compare P/E with a peer median instead of colouring it green or red?",
  "options": [
   {"text": "Because neither a high nor a low P/E is automatically better", "correct": true, "why": "Correct. It must be read alongside growth, quality and history."},
   {"text": "Because P/E doesn't matter at all", "correct": false, "why": "It matters as context; it just isn't good or bad by itself."},
   {"text": "Because peers always have the same P/E", "correct": false, "why": "They usually differ; that's why the median is useful context."}]}
]
```
