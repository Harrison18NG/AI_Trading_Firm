---
id: m2-03-eps
title: Earnings per share (EPS)
level: beginner
minutes: 5
module: M2
prerequisites: [m2-02-revenue-profit-margins]
glossary_terms: [eps, net_income, earnings_surprise]
try_it: Workspace|AAPL|Earnings
---

Net income tells you a company's total profit. But you don't own the whole company: you own shares. **Earnings per share (EPS)** tells you how much profit belongs to each share. It's the number analysts forecast and news headlines quote every earnings season.

## The formula

**EPS = net income / number of shares.**

If a pizza shop earns $1,000 profit and is split into 100 shares, each share "earns" $10. You won't receive that $10 in cash (the company decides whether to pay dividends or reinvest), but it's your share of the profit.

## Trailing and forward EPS

- **Trailing EPS (TTM)**: actual profit per share over the last twelve months. A fact (as reported).
- **Forward (estimated) EPS**: what analysts expect over the next twelve months. A forecast, often wrong.

The app's Key statistics show "EPS (ttm)", and the Earnings tab shows estimates versus actual results for recent quarters.

## Why EPS matters so much

1. **It's comparable over time.** Total profit can rise just because a company issued more shares to buy another company; EPS tells you whether each share is actually earning more.
2. **It drives the P/E ratio.** The next lesson's P/E is simply share price divided by EPS.
3. **It's what the market reacts to.** Each quarter, companies report EPS and it's compared with what analysts expected. Beating or missing those estimates can move the share price sharply.

## Ways EPS can be flattered

EPS can rise for reasons other than a better business:

- **Share buybacks.** If a company buys back and cancels some of its own shares, the same profit is spread over fewer shares, so EPS rises. Buybacks can be a sensible use of cash, but they're not growth.
- **One-off gains.** Selling a building or winning a lawsuit can boost one year's profit.
- **"Adjusted" EPS.** Companies often report a version excluding certain costs. It can be more useful or more flattering; read what was excluded.

## Worked example: two ways to grow EPS

*Harbour Coffee (HBRC) is made-up.*

Last year Harbour earned **$60 million** with **50 million shares**: EPS = **$1.20**.

**Scenario A: real growth.** Profit rises to $72 million, shares unchanged. EPS = $72m / 50m = **$1.44** (+20%).

**Scenario B: buyback only.** Profit stays at $60 million, but Harbour buys back and cancels 5 million shares. EPS = $60m / 45m = **$1.33** (+11%).

Both headlines say "EPS up", but only Scenario A means the business earned more. That's why it's worth checking net income and share count, not just EPS.

## Earnings surprises

Suppose analysts expected EPS of **$0.30** for the quarter and Harbour reported **$0.33**. That's a **+10% surprise** (a "beat"). The app's Earnings tab lists the last eight quarters' surprises and the stock's move the next trading day. Notice that beats are common (companies often guide expectations conservatively) and a beat can still be followed by a falling price if the outlook disappoints.

## Key takeaways

> - EPS = net income / shares: the profit belonging to each share.
> - Trailing EPS is reported fact; forward EPS is a forecast.
> - EPS is the 'E' in P/E and the number markets react to each quarter.
> - Buybacks and one-offs can lift EPS without the business improving.
> - Check net income and share count alongside EPS.

```quiz
[
 {"question": "A company earns $500 million and has 250 million shares. What is its EPS?",
  "options": [
   {"text": "$2.00", "correct": true, "why": "Correct: $500m / 250m = $2.00."},
   {"text": "$0.50", "correct": false, "why": "You divided shares by profit; EPS = profit / shares."},
   {"text": "$250 million", "correct": false, "why": "That's the share count, not earnings per share."}]},
 {"question": "Profit is unchanged, but the company buys back 10% of its shares. What happens to EPS?",
  "options": [
   {"text": "It rises, even though profit didn't grow", "correct": true, "why": "Right. The same profit is split over fewer shares."},
   {"text": "It falls", "correct": false, "why": "Fewer shares means more profit per share."},
   {"text": "It stays exactly the same", "correct": false, "why": "The share count changed, so EPS changes."}]},
 {"question": "What is 'forward EPS'?",
  "options": [
   {"text": "Analysts' estimate of profit per share for the next 12 months", "correct": true, "why": "Yes. It's a forecast, not a fact."},
   {"text": "Last year's reported EPS", "correct": false, "why": "That's trailing EPS."},
   {"text": "EPS after a share split", "correct": false, "why": "Splits adjust EPS but 'forward' refers to the future."}]},
 {"question": "Analysts expected $1.00 EPS and the company reported $0.90. What is this called?",
  "options": [
   {"text": "A miss (a -10% surprise)", "correct": true, "why": "Correct. Reported EPS came in below expectations."},
   {"text": "A beat", "correct": false, "why": "A beat is when reported EPS is above the estimate."},
   {"text": "A dividend", "correct": false, "why": "A dividend is a cash payment, unrelated to the surprise."}]}
]
```
