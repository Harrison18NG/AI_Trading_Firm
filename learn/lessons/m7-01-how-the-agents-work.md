---
id: m7-01-how-the-agents-work
title: How the AI agents work together
level: beginner
minutes: 6
module: M7
prerequisites: [m1-01-what-is-a-stock]
glossary_terms: [paper_trading, market_regime, conviction, stop_loss, scorecard]
try_it: Morning brief||
---

This app is a small simulated trading firm. Instead of employees, it has **agents**: some are AI (Claude), some are plain code. Each has one job, and you, the portfolio manager, make every final decision. This lesson walks through the team.

## The restaurant kitchen

Think of a restaurant. One chef suggests dishes, a food-safety inspector checks every plate against the rules, and the head chef decides what actually goes out. Nobody serves a dish without the head chef's approval. Here, you're the head chef.

## The daily flow

1. **Research agent (AI).** Reads a table of signals for your watchlist (recent returns, volatility, distance from moving averages, volume), recent headlines and the **market regime**. Proposes up to five trade ideas, each with a thesis, at least two cited numbers, risks and a **conviction** from 1 to 5. Code checks the format and drops anything malformed.

2. **Risk agent (code, not AI).** Checks each idea against your rules (`risk_rules.json`): position cap, volatility adjustment, conviction sizing, cash floor, maximum positions, minimum conviction. It sizes the trade in shares or rejects it, with a plain explanation. It also scans existing positions and raises **stop-loss** sells. Same inputs, same answer, every time.

3. **You (human).** On the Approvals page, each trade appears as an order ticket. You approve or reject, and write why.

4. **Execution agent (code).** Sends **your approved** trades to the Alpaca **paper** account as market orders. It never acts on its own.

5. **Sync and Performance (code).** Records fill prices and slippage, then scores every idea against SPY on the **scorecard**.

6. **Reporting agent (AI, cheaper model).** Writes a daily or weekly summary from the firm's own numbers.

## The deep-dive agents

- **Analyst (AI).** On the Workspace AI research tab, it gathers a fact sheet for one ticker (prices, fundamentals, peers, earnings, technicals, ownership, market regime, news), interprets it, and writes a research note with an optional trade proposal.
- **Bull vs Bear debate (AI).** Two AI analysts argue opposite sides from the same facts; code fact-checks their numbers; a judge writes the verdict.
- **Tutor and "Explain this" (AI, cheap model).** Explain concepts and numbers for learning. They never recommend trades.

## Why AI and code are split

AI is good at reading and summarising messy information. Code is good at applying rules exactly. So **facts and rules are computed in code**, and **AI only interprets**. That keeps costs low, makes results checkable, and means the rules can't be talked out of by a persuasive AI.

## Paper money only

Everything runs on an Alpaca **paper** (practice) account with simulated money. The setting is hard-coded. **Mock mode** goes further: fake prices and no AI calls, for free testing.

## Worked example: one idea's journey

*Illustrative.*

1. Research proposes **BUY Meadow Foods, conviction 3**: "defensive name holding up in a risk-off market; 5-day return +2.1%, 1.8% above its 50-day average".
2. Risk: volatility 22% (below 50%), so the cap is 10%; conviction 3/5 gives a 6% target. Cash is 64%, so no trim needed. Sized at 40 shares (~$6,000). Status: waiting for you.
3. You read the ticket, check the Workspace, and approve with the note "agree: defensive, sensible size".
4. Execution sends the paper order; Sync records a fill $0.04 above the planned price (slippage 0.1%).
5. Two weeks later, the scorecard shows the idea's return vs SPY over the same days.

## Key takeaways

> - The firm is a team of agents: AI proposes and interprets, code applies rules, you decide.
> - Research proposes; Risk checks and sizes; you approve; Execution sends to the paper account.
> - The Analyst and the debate give deep dives on one ticker.
> - Facts and rules are computed in code; AI only interprets.
> - Everything uses paper money, and nothing trades without your approval.

```quiz
[
 {"question": "Which agent checks ideas against your risk rules?",
  "options": [
   {"text": "The Risk agent, which is plain code", "correct": true, "why": "Correct. Same inputs always give the same answer."},
   {"text": "The Research agent", "correct": false, "why": "Research proposes ideas; Risk checks them."},
   {"text": "The Reporting agent", "correct": false, "why": "Reporting summarises activity after the fact."}]},
 {"question": "Who sends a trade to the paper account?",
  "options": [
   {"text": "The Execution agent, only after you approve it", "correct": true, "why": "Right. No approval, no order."},
   {"text": "The Research agent, as soon as it has an idea", "correct": false, "why": "Research can't place orders."},
   {"text": "The Risk agent, automatically", "correct": false, "why": "Risk sizes or rejects; it never sends orders."}]},
 {"question": "Why does the app compute facts and rules in code instead of asking AI?",
  "options": [
   {"text": "Code is exact, cheap and checkable; AI is used to interpret", "correct": true, "why": "Yes. Rules can't be argued away by a persuasive AI."},
   {"text": "AI can't read numbers at all", "correct": false, "why": "AI can read numbers; it's just less reliable at exact rules."},
   {"text": "It's random", "correct": false, "why": "It's a deliberate design choice."}]},
 {"question": "What kind of money does this app trade?",
  "options": [
   {"text": "Simulated money in a paper account", "correct": true, "why": "Correct. Paper trading is hard-coded."},
   {"text": "Your real savings", "correct": false, "why": "The app never trades real money."},
   {"text": "Cryptocurrency", "correct": false, "why": "It trades US stocks and ETFs on paper."}]}
]
```
