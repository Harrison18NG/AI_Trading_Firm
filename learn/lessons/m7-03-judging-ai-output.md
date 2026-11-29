---
id: m7-03-judging-ai-output
title: How to judge AI output
level: beginner
minutes: 6
module: M7
prerequisites: [m7-02-reading-notes-and-debates]
glossary_terms: [alpha, hit_rate, scorecard, analyst_rating, fact_check]
try_it: Performance||
---

AI can read a lot of information quickly and write fluent, confident text. That's exactly why it needs careful reading: **fluent isn't the same as correct**. This lesson gives you a practical checklist for any AI output, in this app or elsewhere.

## The confident stranger

Imagine a well-spoken stranger who has read every newspaper but has never met you, can occasionally misremember a number, and never says "I'm not sure" unless asked. You'd listen, but you'd check before acting. Treat AI the same way.

## What AI is good at here

- Summarising lots of data into a readable note.
- Laying out both sides of an argument.
- Spotting connections (for example, "cheap valuation but falling estimates").
- Explaining concepts in plain English.

## Where AI goes wrong

- **Hallucinated numbers.** Stating a figure that isn't in the data. This app reduces this by giving the AI a fixed fact sheet, telling it to cite numbers, and fact-checking debates in code. But checks catch some errors, not all.
- **Overconfident tone.** Writing as if uncertain things are certain.
- **Stale or missing context.** It only knows what's in the fact sheet. If news broke after the data was pulled, it doesn't know.
- **Plausible but weak reasoning.** A smooth story built on one or two numbers.
- **Headline over-reading.** It sees titles, not full articles.

## A five-point checklist

1. **Evidence:** does each claim cite a specific number? Can you find it in the fact sheet?
2. **Both sides:** is the opposing case taken seriously, or brushed aside?
3. **Limitations:** does it say what it couldn't see? Is anything obviously missing?
4. **Consistency:** does the conclusion match the evidence, or does it leap?
5. **Track record:** how have this agent's ideas actually done?

## The track record: the scorecard

Point 5 is where this app helps most. The **scorecard** on the Performance page measures every idea against SPY over the same days, split by source:

- Research agent (by conviction).
- Analyst: quick note, and Analyst: debate.
- Risk agent's passes vs rejections.
- **Your** approvals vs rejections, and your own ideas.

Two measures matter most:

- **Alpha**: the idea's return minus SPY's. Did it beat the market?
- **Hit rate**: the share of ideas that beat SPY.

With small samples, results are mostly luck. Wait for 20-30+ scored ideas before concluding an agent is good or bad.

## Wall Street opinions too

The same scepticism applies to human opinions shown in the app, like analyst ratings and price targets. They're opinions with their own biases: targets often follow the price, and analysts can be wrong together.

## Worked example: auditing a note

*An illustrative Analyst note on a made-up company, Atlas Freight (ATLF).*

The note says: "Bullish, conviction 4. Freight demand is recovering strongly, with volumes up 15%, and the stock trades at a deep discount."

Checklist:
1. **Evidence:** "volumes up 15%": the fact sheet has no volume data for freight shipments. Possibly invented. "Deep discount": P/E 11 vs peer median 13. A discount, but "deep" is a stretch.
2. **Both sides:** the bear case is one sentence. Weak.
3. **Limitations:** doesn't mention that debt/equity is 400%.
4. **Consistency:** conviction 4 on thin evidence. A leap.
5. **Track record:** the scorecard shows quick-note proposals at a 45% hit rate over 11 ideas: too few to judge.

Conclusion: an interesting starting point, not a basis for a decision. A sensible next step: run a debate (with its fact check) or reject the proposal with a note explaining why.

## Key takeaways

> - Fluent and confident doesn't mean correct.
> - AI can invent numbers, overstate certainty and miss context.
> - Check evidence, both sides, limitations, consistency and track record.
> - The scorecard measures each agent's ideas against SPY over many decisions.
> - Apply the same scepticism to human opinions like price targets.

```quiz
[
 {"question": "An AI note cites a number you can't find in the fact sheet. What should you do?",
  "options": [
   {"text": "Treat that claim as unverified and discount it", "correct": true, "why": "Correct. It may be invented or miscalculated."},
   {"text": "Trust it: AI never makes mistakes", "correct": false, "why": "AI can and does produce incorrect numbers."},
   {"text": "Assume the fact sheet is wrong", "correct": false, "why": "The fact sheet is the data the AI was given."}]},
 {"question": "Quick-note proposals have a 70% hit rate over 6 ideas. What can you conclude?",
  "options": [
   {"text": "Not much yet: 6 ideas is too few to separate skill from luck", "correct": true, "why": "Right. Wait for 20-30+ scored ideas."},
   {"text": "The Analyst is proven to be excellent", "correct": false, "why": "Six results can easily be luck."},
   {"text": "The Analyst is proven to be bad", "correct": false, "why": "A 70% hit rate isn't bad, but the sample is tiny."}]},
 {"question": "What does 'alpha' measure on the scorecard?",
  "options": [
   {"text": "An idea's return minus SPY's over the same days", "correct": true, "why": "Yes. Positive alpha means it beat the market."},
   {"text": "The idea's total return", "correct": false, "why": "Alpha subtracts the benchmark's return."},
   {"text": "The AI's confidence", "correct": false, "why": "That's conviction."}]},
 {"question": "Which is a common weakness of AI-written analysis?",
  "options": [
   {"text": "Sounding more certain than the evidence justifies", "correct": true, "why": "Correct. Tone can outrun the evidence."},
   {"text": "Refusing to write anything", "correct": false, "why": "The more common problem is writing too confidently."},
   {"text": "Always being out of date by years", "correct": false, "why": "Here it sees a fresh fact sheet, but can miss news after it."}]}
]
```
