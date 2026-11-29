---
id: m1-02-how-the-market-works
title: How the stock market works
level: beginner
minutes: 6
module: M1
prerequisites: [m1-01-what-is-a-stock]
glossary_terms: [exchange, market_order, limit_order, bid_ask_spread, liquidity]
try_it: Workspace|SPY|
---

The "stock market" isn't one building. It's a network of exchanges where millions of buyers and sellers meet every trading day. This lesson walks through what actually happens when you buy a share.

## A giant, very fast auction

Think of a farmers' market where every stall shouts its price, and buyers shout what they'll pay. When a buyer's price meets a seller's price, a deal happens. An exchange is that, done by computers in fractions of a second.

Every share has two prices at any moment:

- The **bid**: the highest price someone is currently willing to pay.
- The **ask**: the lowest price someone is currently willing to sell for.

The small gap between them is the **spread**. If the bid is $99.98 and the ask is $100.02, the spread is 4 cents. When you buy straight away you usually pay near the ask; when you sell straight away you usually get near the bid. That gap is a small, hidden cost of trading.

## Opening hours

The main US exchanges are open 9:30am to 4:00pm New York time on weekdays (in Perth that's late at night or early morning, depending on daylight saving). Outside those hours, trading is thinner. This app shows "Market open" or "Market closed" in the header so you always know.

## Two main types of order

- A **market order** says "buy (or sell) now at the best available price". It fills quickly, but you don't control the exact price.
- A **limit order** says "buy only at $X or less" (or "sell only at $X or more"). You control the price, but the order might never fill.

This app's Execution agent sends market orders to the **paper** account after you approve a trade, and it records the price it planned (from the Risk agent) and the price it actually got. The difference is called **slippage**.

## Liquidity: why some stocks are easier to trade

**Liquidity** is how easily you can buy or sell without moving the price. Big companies and big funds trade millions of shares a day, so spreads are tiny and you can get in and out easily. Small, obscure companies may trade only a few thousand shares a day, with wider spreads and bigger price jumps when someone places a large order.

For beginners, sticking to liquid stocks and broad funds avoids a lot of hidden costs and surprises.

## Who's on the other side?

Your trade is matched with someone else's: another individual, a pension fund, a market maker (a firm whose job is to always quote a bid and ask). You never need to know who they are. But it's worth remembering: for every buyer who thinks a price is a bargain, there's a seller who is happy to sell at that price.

## Worked example: buying Harbour Coffee

*Harbour Coffee Co. (HBRC) is a made-up company.*

The screen shows HBRC **bid $19.98, ask $20.02**. You want 50 shares.

- With a **market order**, you'd likely pay about $20.02 x 50 = **$1,001**.
- If you sold them straight back, you'd get about $19.98 x 50 = **$999**. The $2 difference is the spread: a cost even though the price "didn't move".
- With a **limit order at $19.95**, you'd only buy if a seller agreed to $19.95 or less. If the price rose instead, your order would sit unfilled and you'd own nothing.

Neither choice is "right"; they trade certainty of price against certainty of getting the trade done.

## Key takeaways

> - Exchanges match buyers and sellers automatically, many times a second.
> - The bid-ask spread is a small hidden cost every time you trade.
> - Market orders fill fast at the going price; limit orders control the price but may not fill.
> - Liquid stocks and funds are cheaper and easier to trade.
> - Every trade has a buyer and a seller who disagree about the future.

```quiz
[
 {"question": "The bid is $49.95 and the ask is $50.05. What is the spread?",
  "options": [
   {"text": "10 cents", "correct": true, "why": "Correct: $50.05 - $49.95 = $0.10."},
   {"text": "$100", "correct": false, "why": "You don't add the two prices; the spread is the gap between them."},
   {"text": "$50", "correct": false, "why": "$50 is roughly the price, not the gap between bid and ask."}]},
 {"question": "What does a limit order to buy at $40 do?",
  "options": [
   {"text": "Buys only if the price is $40 or less", "correct": true, "why": "Right. You set the maximum you'll pay; it may never fill."},
   {"text": "Buys immediately at whatever the price is", "correct": false, "why": "That's a market order."},
   {"text": "Guarantees you will buy at $40 today", "correct": false, "why": "No guarantee: if nobody sells at $40 or less, nothing happens."}]},
 {"question": "Why are very liquid stocks usually easier for beginners to trade?",
  "options": [
   {"text": "Tighter spreads and smaller price jumps when you trade", "correct": true, "why": "Yes. Lots of buyers and sellers keep costs and surprises low."},
   {"text": "They always go up", "correct": false, "why": "Liquidity says nothing about direction; liquid stocks fall too."},
   {"text": "They have no trading costs at all", "correct": false, "why": "There is still a spread, just usually a small one."}]},
 {"question": "When you buy a share on an exchange, who usually sells it to you?",
  "options": [
   {"text": "Another investor or a market maker", "correct": true, "why": "Correct. After the IPO, shares change hands between investors."},
   {"text": "The company, every time", "correct": false, "why": "The company sells shares at the IPO (and occasionally later), not on every trade."},
   {"text": "The government", "correct": false, "why": "Exchanges are regulated, but the government isn't the seller."}]}
]
```
