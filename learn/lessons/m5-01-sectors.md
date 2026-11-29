---
id: m5-01-sectors
title: Sectors
level: beginner
minutes: 6
module: M5
prerequisites: [m1-03-etfs-and-index-funds]
glossary_terms: [sector, sector_etf, defensive_cyclical, relative_strength]
try_it: Market pulse||
---

Companies that do similar things tend to move together. Investors group them into **sectors**. Knowing which sector a stock belongs to helps you diversify, understand why it moved, and read this app's sector heatmap.

## The 11 sectors

The standard classification used by the S&P 500 has 11 sectors. Each has a matching ETF that this app tracks on the Market pulse page:

| Sector | ETF | Examples of what they do |
|---|---|---|
| Technology | XLK | Software, chips, computers |
| Communication Services | XLC | Search, social media, telecoms, entertainment |
| Consumer Discretionary | XLY | Cars, shopping, restaurants, travel |
| Consumer Staples | XLP | Food, drinks, household products |
| Health Care | XLV | Drug makers, hospitals, medical devices |
| Financials | XLF | Banks, insurers, payment firms |
| Industrials | XLI | Airlines, machinery, defence, freight |
| Energy | XLE | Oil and gas producers |
| Materials | XLB | Chemicals, mining, packaging |
| Utilities | XLU | Electricity, water, gas networks |
| Real Estate | XLRE | Property owners and landlords |

## Why sector matters

- **Shared drivers.** Energy companies follow the oil price; banks are sensitive to interest rates; airlines to fuel costs and travel demand. A stock's sector tells you which forces it's exposed to.
- **Diversification.** Ten stocks in one sector behave much like one big bet.
- **Comparison.** Margins, P/E and debt levels are best compared within a sector. That's why the Peers tab picks companies from the same industry.

## Defensive and cyclical

A useful split:

- **Defensive sectors** (Utilities, Consumer Staples, Health Care) sell things people need whatever the economy: electricity, toothpaste, medicine. Their profits tend to be steadier.
- **Cyclical sectors** (Technology, Consumer Discretionary, Industrials and others) depend more on good times. When people feel confident they buy new cars and gadgets; when they're worried, they cut back.

When defensives outperform cyclicals for weeks, it can mean investors are becoming cautious. This app's market regime includes exactly that comparison: **cyclicals vs defensives over 20 days**.

## Reading the app's sector tools

- **Sector heatmap** (Market pulse): each tile is a sector ETF, coloured green or red by its move over the chosen period, with ▲/▼ and the %. Click a tile to open it in the Workspace.
- **Relative strength**: each sector's 20-day return minus SPY's. Bars to the right are beating the market; to the left, lagging it. Leadership changes over time, so this describes the recent past.

## Worked example: a rate-rise week

*Illustrative numbers.*

Interest rates jump unexpectedly. Over the week:

- **Financials (XLF) +2%**: banks can earn more on loans.
- **Utilities (XLU) -3%** and **Real Estate (XLRE) -4%**: both borrow heavily and are often valued like bonds, which fall when yields rise.
- **Technology (XLK) -2%**: future profits are worth less today when rates are higher.
- **SPY -1%**.

Relative strength for the week: Financials +3 points, Utilities -2, Real Estate -3, Technology -1. Owning stocks across several of these sectors would have softened the week; owning only real estate would have hurt.

## Mission: Spread it out

The **Diversifier** mission asks for watchlist stocks from at least three sectors.

## Key takeaways

> - Sectors group companies with similar businesses and shared drivers.
> - There are 11 standard sectors, each with an ETF tracked in this app.
> - Defensive sectors are steadier; cyclical ones depend more on the economy.
> - Compare valuation and margins within a sector, and diversify across sectors.
> - Sector leadership changes; relative strength describes the recent past.

```quiz
[
 {"question": "Which of these is a defensive sector?",
  "options": [
   {"text": "Consumer Staples", "correct": true, "why": "Correct. People buy food and household goods in any economy."},
   {"text": "Consumer Discretionary", "correct": false, "why": "That's cyclical: cars, travel and shopping depend on confidence."},
   {"text": "Technology", "correct": false, "why": "Technology is usually considered cyclical."}]},
 {"question": "Why compare a company's margins with others in its sector?",
  "options": [
   {"text": "Normal margins differ a lot between sectors", "correct": true, "why": "Right. A grocer and a software firm aren't comparable."},
   {"text": "All companies have the same margins", "correct": false, "why": "They vary enormously across sectors."},
   {"text": "Sectors don't matter for margins", "correct": false, "why": "The business model largely sets typical margins."}]},
 {"question": "Defensive sectors have beaten cyclicals for several weeks. What might that suggest?",
  "options": [
   {"text": "Investors are becoming more cautious", "correct": true, "why": "Yes. Money moving to steadier businesses is a classic risk-off sign."},
   {"text": "A boom is guaranteed", "correct": false, "why": "Nothing is guaranteed; it suggests caution, not a forecast."},
   {"text": "Nothing at all", "correct": false, "why": "It's useful context about market mood."}]},
 {"question": "A sector's 20-day return is +1% while SPY's is +4%. What is its relative strength?",
  "options": [
   {"text": "-3 points", "correct": true, "why": "Correct: 1% - 4% = -3 percentage points. It lagged the market."},
   {"text": "+5 points", "correct": false, "why": "You added them; relative strength subtracts SPY's return."},
   {"text": "+1 point", "correct": false, "why": "That's its own return, not relative to SPY."}]}
]
```
