---
id: m6-05-plan-and-journal
title: Making a plan and keeping a journal
level: beginner
minutes: 6
module: M6
prerequisites: [m6-02-loss-aversion]
glossary_terms: [trading_journal, position_size, stop_loss, scorecard]
try_it: Ideas log||
---

The previous lessons covered emotions that push investors around: FOMO, loss aversion, overconfidence and headlines. The best defence against all of them is boring and powerful: **a written plan** and **a journal**. Pilots use checklists for the same reason: not because they forget, but because pressure makes everyone forget.

## The shopping list

Go to the supermarket hungry without a list and you come home with snacks and no dinner. Go with a list and you buy what you need. A trading plan is a shopping list: you decide what you're looking for **before** the market tempts you.

## What a simple plan includes

1. **Goal and time frame.** Learning? Long-term growth? This shapes everything else.
2. **What you'll trade.** For example: large, liquid US stocks and broad ETFs only.
3. **How much per position.** For example: no more than 5% in any one stock; smaller for volatile ones.
4. **When you'll get out.** A stop-loss rule, and what would make your thesis wrong.
5. **How much cash you'll keep.**
6. **When you'll review.** For example: every Friday, read the weekly report.

This app already encodes a lot of a plan in `risk_rules.json` (position caps, stop-loss, cash floor, maximum positions) and enforces it with the Risk agent.

## The journal: learning from your own decisions

For each decision, write:

- **What** you did (buy, sell, approve, reject).
- **Why**: the thesis and the evidence.
- **What you expected**, and what would prove you wrong.
- **How you felt** (excited? scared? bored?).
- Later: **what actually happened**, and whether you were right for the right reasons.

Over time, patterns appear. Maybe your rejections do better than your approvals in risk-off markets. Maybe you buy too often after big up-days.

## How this app works as your journal

- **Approvals** asks for a note on every approve or reject.
- **Your own ideas** require a thesis.
- **Your take** under each Analyst note or debate lets you record whether you agree.
- The **Ideas log** keeps every idea, its status and your notes.
- The **scorecard** measures the results by decision-maker: Research, Analyst (quick note and debate), Risk, and you.
- The **weekly report** summarises the week for review.

## Review without beating yourself up

A good decision can lose money (bad luck) and a bad decision can make money (good luck). Judge the **process**: did you follow your plan? Was your reasoning sound with what you knew at the time? That's what you can control and improve.

## Worked example: one journal entry

*Meadow Foods (MDWF) is made-up.*

**Date:** 3 March. **Action:** approved a BUY, 3% position.
**Why:** steady 4% dividend yield, payout ratio 50%, P/E 16 vs peer median 19, market regime risk-off (defensives leading).
**Wrong if:** next results show falling margins, or the stock closes 8% below entry.
**Feeling:** calm, slightly bored. Good sign.

**Review, 2 June:** Meadow +5%, SPY +2%: alpha +3 points. Margins held. The thesis played out as written, so this was a good process *and* a good outcome. Note for next time: the decision felt boring, and that seems to be when decisions go well.

## Mission: Weekly review

Try the **Reflective investor** mission: write and read your first weekly report.

## Key takeaways

> - A written plan decides what, how much and when to exit before emotions arrive.
> - A journal records what you did, why, what you expected and how you felt.
> - This app's notes, Ideas log, scorecard and weekly report form a ready-made journal.
> - Judge your process, not just the outcome of each trade.
> - Review regularly; patterns only appear over many decisions.

```quiz
[
 {"question": "Why write a trading plan before trading?",
  "options": [
   {"text": "To make key decisions while calm, before emotions and pressure", "correct": true, "why": "Correct. Like a shopping list before you're hungry."},
   {"text": "To guarantee profits", "correct": false, "why": "A plan improves decisions; it can't guarantee results."},
   {"text": "Because the law requires it", "correct": false, "why": "It's a good habit, not a legal requirement."}]},
 {"question": "Which belongs in a journal entry?",
  "options": [
   {"text": "Your reason, what would prove you wrong, and how you felt", "correct": true, "why": "Right. These make later reviews useful."},
   {"text": "Only the final profit or loss", "correct": false, "why": "Without the reasoning you can't learn from it."},
   {"text": "Nothing; memory is enough", "correct": false, "why": "Memory rewrites history, especially after outcomes are known."}]},
 {"question": "A well-reasoned trade that followed your plan lost money. How should you judge it?",
  "options": [
   {"text": "Possibly a good decision with a bad outcome; review the process", "correct": true, "why": "Yes. Luck affects single outcomes; process is what you control."},
   {"text": "It was definitely a bad decision", "correct": false, "why": "Good decisions can lose money."},
   {"text": "Stop using a plan", "correct": false, "why": "One loss isn't evidence the plan is wrong."}]},
 {"question": "Which app feature records your reasoning on each approval?",
  "options": [
   {"text": "The 'Your note (why?)' field on Approvals", "correct": true, "why": "Correct. Notes are saved with each decision."},
   {"text": "The ticker tape", "correct": false, "why": "The tape only shows prices."},
   {"text": "The theme settings", "correct": false, "why": "Unrelated to your decisions."}]}
]
```
