---
id: m2-01-market-cap
title: "Market cap: how big is the company?"
level: beginner
minutes: 5
module: M2
prerequisites: [m1-01-what-is-a-stock]
glossary_terms: [market_cap, institutional_ownership, insider_trading, volatility]
try_it: Workspace|MSFT|Peers
---

A $10 share isn't "cheaper" than a $500 share. To compare companies you need their total size: **market capitalisation**, or market cap. It's the first number in the app's Key statistics panel.

## The formula

**Market cap = share price x number of shares.**

It's what the whole company is worth in the stock market today, at today's price. If you could buy every single share, that's roughly what it would cost.

## Why the share price alone misleads

Company A's shares cost $10; Company B's cost $500. Which company is bigger? You can't tell. If A has 10 billion shares, it's worth $100 billion. If B has 20 million shares, it's worth $10 billion. A is ten times bigger despite the "cheap" price.

Companies can also **split** their shares: turning one $500 share into ten $50 shares. Nothing about the business changes; you just hold more, smaller slices. Market cap stays the same.

## Size categories

Investors often group companies by size (the exact cut-offs vary):

- **Large-cap**: roughly $10 billion and up. Household names, usually steadier.
- **Mid-cap**: roughly $2-10 billion.
- **Small-cap**: roughly $300 million to $2 billion. More room to grow, usually more volatile.
- **Micro-cap**: smaller still. Often thinly traded and risky.

Bigger isn't better or worse. Large companies tend to be more stable and liquid; small ones can grow faster but are more fragile and their prices swing more.

## Who owns the company?

Two related numbers appear on the app's Ownership tab:

- **Institutional ownership**: the share held by funds, pension plans and other big institutions. 60-80% is typical for large US companies.
- **Insider transactions**: directors and executives buying or selling their own company's shares. These trades are legal and publicly reported. Selling is often routine (taxes, planned sales); clusters of insider *buying* are rarer and tend to get more attention.

Neither is a buy or sell signal on its own; they add context.

## Market cap in the Peers tab

When the app compares a company with its peers, market cap tells you whether you're comparing like with like. A $3 trillion giant and a $50 billion rival face different challenges, even in the same industry.

## Worked example: two coffee companies

*Both companies are made-up.*

| | Harbour Coffee (HBRC) | Summit Roasters (SMRT) |
|---|---|---|
| Share price | $20 | $180 |
| Shares | 50 million | 2 million |
| Market cap | **$1.0 billion** | **$0.36 billion** |

Summit's share price is nine times higher, yet Harbour is almost three times bigger. If you were told "Summit is the expensive one", you'd be comparing the wrong numbers. Whether either is *expensive* depends on their profits, which is the next lessons' topic.

Now imagine Summit does a 10-for-1 split. Its price becomes $18 and its share count 20 million. Market cap: still **$0.36 billion**. Nothing real changed.

## Key takeaways

> - Market cap = share price x shares: the company's total value in the market.
> - A low share price doesn't mean a small or cheap company.
> - Share splits change the price per share, not the company's value.
> - Large caps tend to be steadier; small caps more volatile.
> - Institutional and insider ownership add context but aren't signals by themselves.

```quiz
[
 {"question": "Company X trades at $5 with 4 billion shares. Company Y trades at $400 with 10 million shares. Which is bigger?",
  "options": [
   {"text": "Company X ($20 billion vs $4 billion)", "correct": true, "why": "Correct: 4bn x $5 = $20bn; 10m x $400 = $4bn."},
   {"text": "Company Y, because its share price is higher", "correct": false, "why": "Share price alone doesn't tell you size; multiply by the share count."},
   {"text": "They are the same size", "correct": false, "why": "Work it out: $20bn vs $4bn."}]},
 {"question": "A company does a 2-for-1 share split. What happens to its market cap?",
  "options": [
   {"text": "Nothing: twice the shares at half the price", "correct": true, "why": "Right. A split doesn't change the company's value."},
   {"text": "It doubles", "correct": false, "why": "More shares, but each is worth half as much."},
   {"text": "It halves", "correct": false, "why": "The price halves, but the number of shares doubles."}]},
 {"question": "Which is generally true of small-cap stocks?",
  "options": [
   {"text": "They tend to be more volatile than large caps", "correct": true, "why": "Yes. Smaller companies are usually more fragile and their prices swing more."},
   {"text": "They are always safer", "correct": false, "why": "Usually the opposite."},
   {"text": "They never grow", "correct": false, "why": "Some grow very fast; size just changes the risk."}]},
 {"question": "An executive sells some of her company's shares. What should you conclude?",
  "options": [
   {"text": "Not much on its own: insider selling is often routine", "correct": true, "why": "Right. Taxes and planned sales are common reasons; it's context, not a signal."},
   {"text": "The company is about to fail", "correct": false, "why": "That's a big jump with no evidence."},
   {"text": "You must sell immediately", "correct": false, "why": "One data point shouldn't drive a decision."}]}
]
```
