---
id: m6-03-overconfidence
title: Overconfidence
level: beginner
minutes: 5
module: M6
prerequisites: [m6-01-fomo]
glossary_terms: [overconfidence, hit_rate, scorecard, conviction]
try_it: Performance||
---

Most drivers think they're above average. Obviously, they can't all be. Investors are the same: after a few wins, it's easy to believe you've cracked it. **Overconfidence** is believing you're more skilled, or more right, than you really are, and it's behind many of the biggest investing mistakes.

## The lucky streak

Flip a coin five times and get five heads. Are you skilled at flipping coins? No, it happens about 1 time in 32 by pure chance. Yet in markets, five winning trades in a row feels like proof of talent. In a rising market, almost everything wins for a while.

## How overconfidence shows up

- **Bigger positions after wins.** "I'm on a roll" leads to betting more just as luck may be turning.
- **Trading too often.** Each trade carries costs (spreads, slippage) and each decision is another chance to be wrong.
- **Ignoring contrary evidence.** Reading only the news that supports your view (called **confirmation bias**).
- **Too few positions.** "I'm sure about these three" means less diversification.
- **Taking credit for wins, blaming bad luck for losses.** This makes it impossible to learn.

## Skill vs luck

Separating skill from luck takes **many** decisions. A handful of results says almost nothing. That's why this app's Performance page warns that small samples mean little and suggests waiting for 20-30+ scored ideas before drawing conclusions.

Even then, ask: did I beat the **market**, or did I just ride it up? The scorecard measures every idea against SPY over the same days. A 10% gain in a month when SPY rose 9% is +1 point of alpha, not a 10-point triumph.

## Tools that keep you honest

- **The scorecard.** It shows the hit rate and average alpha for the AI agents, the Risk agent, your approvals and your own ideas. Do your approvals actually beat your rejections?
- **Conviction vs results.** Do high-conviction ideas really do better than low-conviction ones? If not, maybe confidence isn't adding information.
- **Fixed position sizing.** Rules that don't change with your mood.
- **Ask the AI to argue against you.** The bull-vs-bear debate exists precisely to surface the other side.
- **A journal.** Writing down why you expected something makes it obvious later whether you were right for the right reasons.

## Worked example: the winning streak

*Illustrative.*

In a strong market, your first five ideas all rise: +6%, +4%, +9%, +3%, +7%. You feel brilliant and double your normal position size.

The scorecard tells a different story: SPY rose about 5% over each idea's holding period. Your average alpha is roughly **+0.8 points**, which is barely distinguishable from luck over five ideas. Your hit rate against SPY is 3 of 5.

Then the market turns. Your next idea, at double size, falls 18% while SPY falls 4%. In dollars, that one loss (18% of a double position = 36% of a normal one) wipes out all the gains of the previous five ideas combined (6 + 4 + 9 + 3 + 7 = 29% of a normal position), because it was sized up on overconfidence.

## Key takeaways

> - Overconfidence means overrating your skill or the accuracy of your predictions.
> - A few wins prove little; rising markets make many people look skilled.
> - It shows up as bigger bets, more trading and ignoring contrary evidence.
> - Use the scorecard: measure ideas against SPY over many decisions.
> - Fixed sizing rules, journals and debates help keep you honest.

```quiz
[
 {"question": "Five winning trades in a row most reliably prove what?",
  "options": [
   {"text": "Very little: five results can easily be luck", "correct": true, "why": "Correct. Skill only shows over many decisions."},
   {"text": "That you are a skilled trader", "correct": false, "why": "Five coin flips can all land heads about 1 time in 32."},
   {"text": "That you should double your position size", "correct": false, "why": "That's the classic overconfidence mistake."}]},
 {"question": "Your idea gained 8% while SPY gained 7% over the same days. What was its alpha?",
  "options": [
   {"text": "+1 point", "correct": true, "why": "Right: 8% - 7% = +1 percentage point."},
   {"text": "+8 points", "correct": false, "why": "Alpha subtracts the market's return."},
   {"text": "+15 points", "correct": false, "why": "You don't add the two returns."}]},
 {"question": "What is confirmation bias?",
  "options": [
   {"text": "Seeking out information that supports what you already believe", "correct": true, "why": "Yes. It feeds overconfidence."},
   {"text": "Confirming orders with your broker", "correct": false, "why": "That's an admin step, not a bias."},
   {"text": "Checking facts carefully", "correct": false, "why": "That's the opposite."}]},
 {"question": "Which tool in this app most directly tests whether your judgement adds value?",
  "options": [
   {"text": "The scorecard comparing your approvals and ideas with SPY", "correct": true, "why": "Correct. It measures results over many decisions."},
   {"text": "The ticker tape", "correct": false, "why": "It shows prices, not your decisions."},
   {"text": "The theme toggle", "correct": false, "why": "That only changes colours."}]}
]
```
