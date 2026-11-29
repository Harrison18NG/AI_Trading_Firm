---
id: m7-04-why-you-approve
title: Why every trade needs your approval
level: beginner
minutes: 5
module: M7
prerequisites: [m7-01-how-the-agents-work]
glossary_terms: [paper_trading, slippage, trading_journal, stop_loss]
try_it: Approvals||
---

The app could have been built to trade by itself. It deliberately isn't. **Every trade, including stop-loss sells, waits for your approval.** This final lesson explains why, and how to make each approval a good decision rather than a reflex.

## The co-pilot

Modern planes have powerful autopilots, but a human pilot stays responsible and can override them at any time. The autopilot handles routine work; the pilot handles judgement, surprises and accountability. Here, the agents are the autopilot, and you're the pilot.

## Why a human stays in the loop

**1. AI makes mistakes.** It can misread data, invent numbers or miss news that broke after the fact sheet was built. A human check catches some of these.

**2. Rules can't cover everything.** The Risk agent applies fixed rules perfectly, but it can't know that a company announced a merger an hour ago, or that you already have a lot of exposure to that industry elsewhere.

**3. Responsibility.** Decisions about money should have a person accountable for them. Even with paper money, practising that responsibility builds the right habits.

**4. Learning.** If the app traded by itself, you'd learn nothing. Approving, rejecting and writing down why is how you develop judgement.

## What the app guarantees

- Nothing approves or sends trades automatically. This is a hard rule in the code.
- Trading is **paper only**: the paper setting is hard-coded.
- Sending approved orders needs an extra confirmation tick on the Approvals page.
- Missions and AI helpers only read data; they never place or approve anything.

## How to approve well: a 60-second checklist

Before clicking Approve, ask:

1. **Do I understand the thesis?** Can I explain it in one sentence?
2. **Does the evidence hold up?** Open it in the Workspace. Do the numbers match?
3. **What's the risk-desk note?** How was it sized, and why?
4. **Is earnings close?** Check the "Earnings in N days" chip.
5. **How does it fit the portfolio?** Too much in one sector already?
6. **What would make me wrong?** And is the stop-loss sensible for this stock's volatility?

Then write your note. "Agree: defensive, small size" or "Reject: thesis relies on one headline". Your notes feed the scorecard's "You: approved" vs "You: rejected" rows.

## Rejecting is a valid decision

A rejection with a clear reason is often the best decision on the page. The scorecard tracks rejected ideas too, so over time you'll see whether your rejections avoided losers.

## After approval: slippage

Approved trades go out as market orders. The planned price comes from the Risk agent; the actual fill can differ. That difference is **slippage**, recorded for every fill and shown on the Performance page. Consistently high slippage is a sign of trading at bad times or in thinly traded stocks.

## Worked example: two tickets

*Both are illustrative.*

**Ticket 1:** BUY 40 Meadow Foods, ~$6,000, conviction 3, from Research. Risk note: "Vol 22%, cap 10%, conviction 3/5, target 6%." No earnings for 40 days. You already hold no consumer staples.
Your decision: **Approve**. Note: "Defensive, fits risk-off regime, sensible size."

**Ticket 2:** BUY 25 Northwind Solar, ~$1,500, conviction 4, from Analyst. Earnings chip: **in 2 days**. The note leans on one headline about a new contract.
Your decision: **Reject**. Note: "Earnings in 2 days and the thesis rests on a single headline. Revisit after results."

Neither decision needs to be right to be good. Both are reasoned, recorded and reviewable.

## Mission: Just say no

Try the **Gatekeeper** mission: reject a trade on the Approvals page and write why.

## Key takeaways

> - Every trade, including stop-loss sells, waits for your approval.
> - Humans catch AI mistakes, add context rules can't know, and stay accountable.
> - The app is paper-only and never trades automatically.
> - Use a quick checklist and write a note for every decision.
> - A well-reasoned rejection is often the best decision on the page.

```quiz
[
 {"question": "Can any agent in this app send a trade without your approval?",
  "options": [
   {"text": "No: every trade waits for your decision", "correct": true, "why": "Correct. It's a hard rule in the code."},
   {"text": "Yes, the Risk agent can for stop-losses", "correct": false, "why": "Stop-loss sells also wait for your approval."},
   {"text": "Yes, the Research agent can for high-conviction ideas", "correct": false, "why": "Conviction doesn't bypass your approval."}]},
 {"question": "Which is a good reason to reject a trade?",
  "options": [
   {"text": "Earnings are in two days and the thesis rests on one headline", "correct": true, "why": "Right. That's a clear, reasoned rejection."},
   {"text": "You're bored", "correct": false, "why": "Decisions should be reasoned, not mood-based."},
   {"text": "The ticker has too many letters", "correct": false, "why": "Irrelevant to the investment."}]},
 {"question": "What is slippage?",
  "options": [
   {"text": "The difference between the planned price and the actual fill", "correct": true, "why": "Yes. It's recorded for every filled trade."},
   {"text": "A fee charged by the app", "correct": false, "why": "It's a price difference, not a fee."},
   {"text": "A type of stop-loss", "correct": false, "why": "Unrelated."}]},
 {"question": "Why does writing a note on each approval or rejection help?",
  "options": [
   {"text": "It records your reasoning so the scorecard and reviews can show whether your judgement helps", "correct": true, "why": "Correct. Notes turn decisions into learning."},
   {"text": "It makes trades fill faster", "correct": false, "why": "Notes don't affect execution."},
   {"text": "It's required by the stock exchange", "correct": false, "why": "It's for your own learning."}]}
]
```
