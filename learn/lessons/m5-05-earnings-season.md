---
id: m5-05-earnings-season
title: Earnings season
level: beginner
minutes: 6
module: M5
prerequisites: [m2-03-eps]
glossary_terms: [earnings_season, earnings_surprise, beat_rate, post_earnings_move, estimate_revision]
try_it: Workspace|AAPL|Earnings
---

Four times a year, companies open their books. For a few weeks after each quarter ends, results pour out and share prices can jump or drop sharply. This is **earnings season**, and it's why this app shows an "Earnings in N days" chip and treats upcoming results carefully.

## The school report

An earnings report is like a school report card, and the market is a parent who already had a guess about the grades. If the report says "B+" but the parent expected "A", there's disappointment, even though B+ is good. What moves prices is the report versus expectations.

## What a report contains

- **Revenue** and **EPS** for the quarter, compared with a year earlier.
- **Guidance**: what management expects for the coming quarter or year. Often more important than the past quarter.
- Commentary on margins, customers, costs and risks, usually explained on a conference call.

## Expectations: the estimates

Before each report, analysts publish **estimates** for EPS and revenue. The average is "the consensus".

- Reported EPS **above** consensus = a **beat**.
- **Below** = a **miss**.
- The difference as a percentage = the **surprise**.

The app's Earnings tab shows the last eight quarters: estimate, actual, surprise %, and the stock's move in the first trading session after each report.

## Why beats are common, and not enough

Many companies beat estimates most quarters. Partly because they guide expectations conservatively. So a "beat" is often already expected, and a stock can fall after beating if the guidance disappoints. The app's **beat rate** shows how often a company beat; the **average post-earnings move** shows how much its price has typically jumped either way.

## Estimate revisions

The Earnings tab also shows how estimates have changed over 7, 30 and 90 days, and how many analysts raised or lowered them. Rising estimates before a report suggest business is going better than expected; falling estimates the opposite. But forecasts are often wrong.

## Why the app is careful near earnings

A position opened just before a report is partly a bet on that single event. Even well-researched ideas can drop 10% overnight on results. So:

- The Workspace header shows **"Earnings in N days"** within 14 days (red within 7).
- The Morning brief lists holdings and watchlist names reporting in the next 7 days.
- The Analyst and debate judge must say so when earnings are within **3 trading days**, and the code **lowers conviction by 1** automatically.

## Worked example: a typical report

*Harbour Coffee (HBRC) is made-up.*

- Consensus EPS: **$0.40**. Harbour reports **$0.43**: a **+7.5% surprise** (beat).
- But management lowers next year's guidance because of rising bean costs.
- Harbour's last eight quarters: 7 beats (88% beat rate), average absolute post-earnings move **6%**.
- The next day, HBRC falls **9%**: more than its average move, because the guidance mattered more than the beat.

If you'd held a 10% position, that one night cost about 0.9% of the whole portfolio. A 3% position would have cost about 0.27%. Position size, not prediction, is the main defence against earnings surprises.

## Key takeaways

> - Earnings season is when companies report quarterly results; prices can move sharply.
> - Prices react to results and guidance versus expectations.
> - Beats are common and often already expected; guidance can matter more.
> - The Earnings tab shows surprises, beat rate, typical moves and estimate revisions.
> - The app flags upcoming reports and lowers AI conviction within 3 trading days.

```quiz
[
 {"question": "Consensus EPS is $2.00 and the company reports $2.10. What is the surprise?",
  "options": [
   {"text": "+5% (a beat)", "correct": true, "why": "Correct: ($2.10 - $2.00) / $2.00 = +5%."},
   {"text": "-5% (a miss)", "correct": false, "why": "Reported EPS is above the estimate, so it's a beat."},
   {"text": "+10%", "correct": false, "why": "The difference is $0.10 on $2.00, which is 5%."}]},
 {"question": "A company beats estimates but its shares fall. What's a likely reason?",
  "options": [
   {"text": "Its guidance for the future disappointed", "correct": true, "why": "Right. The outlook often matters more than the past quarter."},
   {"text": "Beats always cause falls", "correct": false, "why": "There's no fixed rule."},
   {"text": "The report was fake", "correct": false, "why": "This is normal market behaviour."}]},
 {"question": "What does the app do when earnings are within 3 trading days?",
  "options": [
   {"text": "The Analyst/judge must say so and code lowers conviction by 1", "correct": true, "why": "Correct. Event risk deserves extra caution."},
   {"text": "It buys the stock automatically", "correct": false, "why": "The app never trades automatically."},
   {"text": "Nothing", "correct": false, "why": "It flags the event in several places."}]},
 {"question": "Why is position size the main defence against earnings surprises?",
  "options": [
   {"text": "Nobody can reliably predict the reaction, but size limits the damage", "correct": true, "why": "Yes. A smaller position means a surprise costs less."},
   {"text": "Big positions prevent surprises", "correct": false, "why": "Size doesn't change the result, only how much it affects you."},
   {"text": "Earnings reactions are always small", "correct": false, "why": "Moves of 5-10%+ are common."}]}
]
```
