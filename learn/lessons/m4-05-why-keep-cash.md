---
id: m4-05-why-keep-cash
title: Why the firm keeps cash
level: beginner
minutes: 5
module: M4
prerequisites: [m4-02-position-sizing]
glossary_terms: [cash_buffer, equity_value, drawdown, diversification]
try_it: Portfolio||
---

One of the firm's risk rules says **at least 20% of the portfolio must stay in cash**. To a beginner, uninvested money can look like a waste. This lesson explains why professionals often keep a buffer, and what it costs.

## The emergency fund

Financial guides tell households to keep a few months of expenses in savings. Not because savings earn much, but because life happens: a broken car, a lost job. Without a buffer, you're forced to borrow at a bad rate or sell something at a bad time.

A portfolio's cash buffer is its emergency fund.

## Four reasons the firm keeps cash

**1. It softens falls.** If 80% of the portfolio is invested and the market falls 20%, the portfolio falls about 16%. Cash doesn't drop when the market does.

**2. It keeps you able to act.** When a good idea appears, or prices fall sharply, you have money to use without selling something else in a hurry.

**3. It prevents forced selling.** Without spare cash, every new idea means selling an existing position, sometimes at a loss, just to make room.

**4. It reduces pressure.** Being fully invested during a sharp fall is stressful. Stress leads to rushed decisions. A buffer buys calm.

## How the rule works in this app

The Risk agent trims any buy that would push cash below **20%** of the portfolio's **equity** (cash plus the value of all positions). The Portfolio page shows your cash percentage next to the minimum, and the Morning brief shows it in the portfolio snapshot. You can change the minimum on the Settings page.

## The cost of cash

Cash isn't free:

- **Opportunity cost.** In a rising market, uninvested money misses the gains.
- **Inflation.** Over time, cash loses buying power if it earns less than inflation (in a real account, a savings rate offsets some of this; in this paper account cash earns nothing).

So it's a trade-off: some return given up for resilience and flexibility. How much to hold depends on a person's goals and situation; 20% is this firm's rule, not a universal answer.

## Cash is not market timing

Keeping a steady buffer is different from trying to guess when to jump in and out of the market. Selling everything because "a crash is coming" and buying back "when it's safe" is very hard to do well; people often miss the best days, which tend to come close to the worst ones. A rule-based buffer avoids that guessing game.

## Worked example: two portfolios in a fall

*Both start at $100,000. The market falls 25%.*

**Portfolio A: fully invested.** $100,000 of shares -> **$75,000**. No cash. A great company is now 30% cheaper, but buying it means selling something else at a loss.

**Portfolio B: 80% invested, 20% cash.** $80,000 of shares -> $60,000, plus $20,000 cash = **$80,000**. The portfolio fell 20%, not 25%. It can buy the cheaper company with part of its cash without selling anything.

If the market had instead *risen* 25%, Portfolio A would be at $125,000 and B at $120,000. That $5,000 is the price of B's protection.

## Key takeaways

> - The firm keeps at least 20% cash; the Risk agent trims buys to protect it.
> - Cash softens falls, keeps you able to act and prevents forced selling.
> - The cost is missed gains in rising markets and inflation over time.
> - A steady buffer is different from trying to time the market.
> - The right amount depends on goals and situation; 20% is this firm's rule.

```quiz
[
 {"question": "A portfolio is 70% invested and 30% cash. The market falls 10%. Roughly how much does the portfolio fall?",
  "options": [
   {"text": "About 7%", "correct": true, "why": "Correct: only the invested 70% falls, and 10% of 70% is 7%."},
   {"text": "10%", "correct": false, "why": "The cash part doesn't fall."},
   {"text": "30%", "correct": false, "why": "That confuses the cash share with the loss."}]},
 {"question": "What does the Risk agent do with a buy that would push cash below 20%?",
  "options": [
   {"text": "Trims the buy so cash stays at the minimum", "correct": true, "why": "Right. The cash floor is one of the firm's rules."},
   {"text": "Ignores the rule", "correct": false, "why": "The rule is enforced by code on every Risk run."},
   {"text": "Sells another position automatically", "correct": false, "why": "Nothing is sold without your approval."}]},
 {"question": "What is the main cost of holding cash?",
  "options": [
   {"text": "Missing gains when markets rise (and inflation over time)", "correct": true, "why": "Yes. Cash trades return for resilience."},
   {"text": "Cash always loses 10% a year", "correct": false, "why": "There's no fixed loss; the cost is opportunity and inflation."},
   {"text": "There is no cost", "correct": false, "why": "Uninvested money doesn't share in market gains."}]},
 {"question": "How is a steady cash buffer different from market timing?",
  "options": [
   {"text": "It's a fixed rule, not a guess about when markets will rise or fall", "correct": true, "why": "Correct. Timing requires predictions most people get wrong."},
   {"text": "They are exactly the same", "correct": false, "why": "A buffer doesn't depend on predicting the market."},
   {"text": "Market timing means always holding 20% cash", "correct": false, "why": "Timing means moving in and out based on predictions."}]}
]
```
