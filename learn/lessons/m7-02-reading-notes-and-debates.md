---
id: m7-02-reading-notes-and-debates
title: Reading an Analyst note and a bull-vs-bear debate
level: beginner
minutes: 7
module: M7
prerequisites: [m7-01-how-the-agents-work]
glossary_terms: [conviction, fact_check, earnings_season, valuation]
try_it: Workspace|MSFT|AI research
---

The Workspace AI research tab offers two kinds of report: a **quick note** from the Analyst and a **bull-vs-bear debate**. Both end with a view, a conviction and an optional trade proposal. This lesson shows you how to read them critically, rather than simply trusting the conclusion.

## The quick note

The Analyst writes a note with fixed sections:

- **Summary**: the view (Bullish / Neutral / Bearish) and conviction (1-5).
- **Valuation vs peers**: how the stock's P/E, margins and growth compare with similar companies.
- **Earnings track record and upcoming catalyst**: beat rate, typical moves, next report date.
- **Technical picture**: trend, RSI, MACD, support and resistance.
- **Bull case** and **Bear case**: the best arguments on each side.
- **What would change this view**: the signposts to watch.
- **Data limitations**: what the analyst couldn't see.

Expand **"Fact sheet"** to see exactly what data it was given. That's the only information it was allowed to use.

## The debate

A debate gives you two sides plus a judge:

1. **Opening cases**: a Bull and a Bear analyst each make 3-5 arguments with evidence and a strength from 1 to 5.
2. **Rebuttals**: each side answers the other and says what it concedes.
3. **Fact check (code)**: every number in the evidence is looked up in the fact sheet. Arguments get a badge:
   - **verified**: every number appears in the data.
   - **unverified**: at least one number doesn't (listed under the card). Often a calculation or a misremembered figure.
   - **no number cited**: a qualitative point; weigh it yourself.
4. **Judge**: writes the verdict, the strongest arguments, where the debate was decided, scenarios, what would change the view, and data limitations. A **Draw** means no trade (code enforces this).

## Two rules applied by code

- **Earnings rule**: if earnings are within 3 trading days, the note must say so and conviction is lowered by 1.
- **Draw rule** (debates): a Draw means the proposal is NONE.

## How to read either report

1. **Start with the evidence, not the verdict.** Do the cited numbers support the claim?
2. **Check the fact-check badges.** Discount unverified claims.
3. **Read the bear case even if the verdict is bullish** (and vice versa). What would have to go wrong?
4. **Look at "Data limitations".** Missing information is often where the risk hides.
5. **Treat conviction as the AI's confidence, not accuracy.** The scorecard shows whether high conviction actually does better.
6. **Write your own take.** Under each note there's a "Your take" box. Saying whether you agree, and why, is how you learn.

## Worked example: reading a verdict

*An illustrative debate on a made-up company, Brightpath Software (BRPS).*

- **Bull**: "Forward P/E 18 vs peer median 26 despite 22% revenue growth" (verified). "Customers spend 31% more each year" (**unverified**: 31% isn't in the fact sheet).
- **Bear**: "Price 12% below its 50-day average, RSI 34, MACD bearish" (verified). "Insiders: 0 buys, 6 sells in six months" (verified).
- **Judge**: Neutral, conviction 2, **Draw**: "The valuation case is real but the trend is broken, and the strongest bull point on customer spending is unverified. Proposal: NONE."

A good reader notices that the judge ignored the unverified claim, that both sides used verified numbers, and that "Draw" here means "the evidence is mixed", not "nothing to see". A sensible next step might be to check the next earnings date and what would break the downtrend.

## Mission: Think for yourself

Try the **Critical reader** mission: write your take under a note. And **Debate judge**: run a debate and look at its badges.

## Key takeaways

> - Quick notes and debates both end with a view, conviction and optional proposal.
> - The fact sheet shows exactly what data the AI saw.
> - In debates, verified / unverified badges come from a code fact check.
> - Read the evidence, the opposite case and the data limitations, not just the verdict.
> - Conviction is confidence, not accuracy; check it against the scorecard.

```quiz
[
 {"question": "An argument in a debate shows an 'unverified' badge. What does that mean?",
  "options": [
   {"text": "At least one number it cites doesn't appear in the fact sheet", "correct": true, "why": "Correct. It may be a calculation or a mistake; discount it."},
   {"text": "The argument is definitely false", "correct": false, "why": "It might be right, but it can't be checked against the data."},
   {"text": "The judge wrote it", "correct": false, "why": "Badges apply to the debaters' arguments."}]},
 {"question": "What does a debate verdict of 'Draw' do to the trade proposal?",
  "options": [
   {"text": "Code sets it to NONE (no trade)", "correct": true, "why": "Right. Mixed evidence means no trade."},
   {"text": "It doubles the conviction", "correct": false, "why": "A draw lowers confidence, not raises it."},
   {"text": "It sends the trade automatically", "correct": false, "why": "Nothing is ever sent automatically."}]},
 {"question": "Where can you see exactly what data the AI was given?",
  "options": [
   {"text": "The 'Fact sheet' expander", "correct": true, "why": "Yes. The AI may only use that information."},
   {"text": "The ticker tape", "correct": false, "why": "The tape shows live prices only."},
   {"text": "Nowhere", "correct": false, "why": "The fact sheet is always shown with the note."}]},
 {"question": "What's the best first step when reading a bullish note?",
  "options": [
   {"text": "Check whether the evidence actually supports the claims", "correct": true, "why": "Correct. Start with the evidence, not the verdict."},
   {"text": "Buy because the AI is bullish", "correct": false, "why": "The AI's view is an input, not a decision."},
   {"text": "Skip the bear case", "correct": false, "why": "The bear case shows what could go wrong."}]}
]
```
