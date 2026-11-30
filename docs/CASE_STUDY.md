# Can AI analysts beat the market, or just sound like they can?

*A case study in building a small AI trading firm, keeping a human in charge, and measuring everyone honestly.*
*Draft: replace the [placeholders] with real numbers and your own reflections before publishing.*

## The problem

AI models can write a convincing stock pitch in seconds. They cite numbers, weigh risks and give a confidence score.
What they rarely come with is a **track record**. Is a "5 out of 5" idea actually more likely to work than a
"2 out of 5"? Does the analysis survive contact with the data it claims to use? And when a human sits on top
approving trades, is the human adding value or removing it?

I built a simulated trading firm to answer those questions with evidence rather than impressions. It trades only on
an Alpaca **paper** account, with simulated money. [One or two sentences on why this mattered to you personally:
career goal, curiosity, learning investing.]

## The design: seven agents and one human

The firm is a pipeline of agents, each with a narrow job:

1. **Research** (Claude Sonnet) reads a daily snapshot of the watchlist (returns, volatility, distance from moving
   averages), recent headlines and a rule-based **market regime** (risk-on, risk-off). It proposes up to five ideas,
   each with a conviction from 1 to 5 and at least two pieces of numeric evidence.
2. **Risk** is deliberately *not* AI. Plain Python applies fixed rules: maximum position size, a cash floor, a limit
   on open positions, a minimum conviction and a stop-loss. It sizes every idea.
3. **I approve or reject every trade**, with a note. Nothing reaches the broker without that click.
4. **Execution** sends approved orders to the paper account. **Sync** records the actual fills and the slippage.
5. **Performance** scores every idea against simply holding the S&P 500 (SPY), whether I approved it or not.
6. **Reporting** (Claude Haiku, the cheap model) writes daily and weekly summaries from facts the code computes.
7. An **Analyst** writes deep dives on single stocks. A **Bull vs Bear debate** has two cheap models argue opposite
   sides while a stronger model judges.

The guiding rule throughout: **code computes the facts, the AI only interprets them.** That keeps costs low (a full
day costs about US$0.02) and makes everything checkable.

## The human-in-the-loop decision

The most important design choice was what *not* to automate. The system could place trades by itself, but it never
does. There are three reasons. First, accountability: a person should own every decision, even a simulated one.
Second, learning: approving trades forced me to read the reasoning, and that is how I learned investing (the app
grew a 36-lesson learning space for exactly this). Third, measurement: if I'm in the loop, my decisions can be
scored too.

That last point turned out to be the most interesting. The scorecard doesn't just ask "did the AI beat the market?"
It asks whether **my approvals beat my rejections**, and whether my own ideas beat the AI's.
[Your reflection: what it felt like to have your own judgement measured.]

## How I measure the AI

**1. The scorecard.** Every idea, approved or rejected, is measured against SPY over the same days. Alpha is the
idea's return minus SPY's, and the hit rate is the share of ideas that beat SPY. Results are grouped by
decision-maker: the Research agent, the Analyst, the debate, the Risk agent's rejections, my approvals and my
rejections.

**2. Fact-checking in code.** Every number an agent cites as evidence is matched against the data it was given,
allowing for rounding and unit changes. Debates show "verified" or "unverified" against each argument, and the judge
is told not to rely on unverified claims. Telling the model to "use only the data provided" turned out to be
necessary but not sufficient. [Example of an unverified claim you caught, if any.]

**3. Calibration.** A conviction score is a promise: I map 1–5 to an implied 45–70% chance of beating SPY over
20 trading days. Insights then checks the promise:
- a reliability chart of implied against actual hit rate;
- Wilson intervals on the hit rates;
- the Spearman correlation between conviction and alpha;
- a Brier score against the baseline of always saying 50%.

Verdicts only appear once a group has **20 or more** scored ideas. Before that the page says "collecting data", on
purpose.

**4. A model tournament.** Every Research and Analyst run now **freezes its exact input**, hashed and stored. That
makes it possible to replay the same inputs on other models and prompt versions:
- **Contestants:** Haiku against Sonnet, and the original prompt against a calibration-aware variant.
- **Ranking:** a format-validity score, a fact-check pass rate, consistency (does it decide the same way twice?) and
  cost per idea.
- **Safety:** every run has a dry run and a hard cost cap, and a winner can be promoted to production, with a
  rollback.

**5. Asking the data.** A text-to-SQL feature lets me ask "do my rejections beat the AI's ideas?" in plain English.
It is read-only by construction: checked in code, run on a read-only connection, and capped at 1,000 rows and 5
seconds. It scored 25/25 on a 25-question evaluation set.

## Results so far, with caveats

- **Track record:** since [start date], the firm has returned [x%] against SPY's [y%], over [n] trades. With [n]
  trades this is **too few to judge**, and the public page says so.
- **AI vs me:** approved ideas averaged [a%] alpha and rejected ones [b%], with n = [n]. [Interpretation, with the
  90% interval.]
- **Calibration:** [e.g. "Collecting data (14/20)" or "5/5 ideas hit X% against the 70% implied"].
- **Model tournament:** [winner, quality score, cost per idea], and how much the ranking changed with the prompt
  version.
- **Costs:** about US$[x] a month in AI fees for the daily routine.

The honest caveats:
- These are small samples, over a period with one dominant market trend.
- Paper fills are not real fills.
- Any test on historical inputs risks **look-ahead**, because a model may have been trained on what happened next.
  That's why inputs are now captured live and flagged as such.

## What surprised me

- [Surprise 1: e.g. how often the cheap model invented numbers, or how rarely it did.]
- [Surprise 2: e.g. conviction ranked ideas well, but 5/5 was overconfident.]
- [Surprise 3: something about your own decision habits: chasing, holding losers, notes.]
- Engineering the *refusals* took as much care as the features: refusing to publish mock data, refusing to run
  over a cost cap, refusing to give verdicts on tiny samples, refusing SQL that writes.

## How it was built

I built this with AI-assisted development (Claude Code). I designed the system, wrote a specification for each of
the ten build steps, reviewed the plans, and tested every change. Mock mode (fake data, no AI calls) made it
possible to test everything for free. CI runs the 270-plus tests and lint on every push.
[Your reflection on working this way: what you delegated, and what you insisted on doing yourself.]

## What's next

- Let the live record grow until the calibration and tournament verdicts are meaningful.
- A walk-forward backtest on live-captured inputs only.
- Portfolio-level risk: correlation and sector limits.

*Paper trading with simulated money. Education only: not financial advice. Code:
[github.com/Harrison18NG/AI_Trading_Firm](https://github.com/Harrison18NG/AI_Trading_Firm) · live demo:
[aitradingfirm-demo.streamlit.app](https://aitradingfirm-demo.streamlit.app)*
