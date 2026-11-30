# AI Trading Firm

**A simulated trading firm run by 7 AI agents, with a human portfolio manager approving every trade, and a scorecard
that measures whether the AI actually beats the market (and me).**

[![Tests](https://github.com/Harrison18NG/AI_Trading_Firm/actions/workflows/tests.yml/badge.svg)](https://github.com/Harrison18NG/AI_Trading_Firm/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Live demo](https://img.shields.io/badge/live%20demo-Streamlit-ff4b4b)](https://aitradingfirm-demo.streamlit.app)
[![Track record](https://img.shields.io/badge/track%20record-vs%20S%26P%20500-0a7d1e)](https://harrison18ng.github.io/AI_Trading_Firm/track-record/)

> **Paper trading only.** Simulated money on an Alpaca paper account. This is an education and engineering project,
> not financial advice.

| Morning brief | Workspace |
|---|---|
| ![Morning brief](docs/screenshots/morning-brief-dark.png) | ![Workspace](docs/screenshots/workspace-light.png) |
| **Bull vs Bear debate, fact-checked** | **Insights: is the AI overconfident?** |
| ![Debate](docs/screenshots/debate-dark.png) | ![Insights](docs/screenshots/insights-light.png) |

**[Try the live demo](https://aitradingfirm-demo.streamlit.app)**: synthetic data, no sign-up, no keys.

## Why I built this

I wanted to know whether AI "analysts" add value, or just sound confident, and that needs measurement rather than
demos. So I built a small firm where agents propose and argue trades, plain code enforces the risk rules, I approve
every order, and every decision (the AI's and mine) is scored against simply holding the S&P 500. It is also how I
learned investing: the app teaches the concepts it uses.

## Key features

**AI agents**
- **Research** reads market data, headlines and a rule-based market regime, then proposes ideas with a 1–5
  conviction and cited evidence.
- **Analyst** writes a deep dive on any ticker, using peers, earnings, technicals and ownership.
- **Daily pick** learns the patterns your own research documents share, picks one stock a day that fits
  them, quoting your documents as the reasons, and sends it with a full analysis to Telegram or email.
- **Bull vs Bear debate:** two AI debaters argue, code fact-checks every cited number, and a judge decides.
- **Risk** (plain code) sizes and filters every idea against my rules. **Execution** sends orders to the paper
  account. **Performance** scores everything. **Reporting** writes daily and weekly summaries.

**Analytics**
- **Scorecard:** every idea (approved or rejected) and every decision-maker is measured against SPY.
- **Insights:** calibration checks whether conviction is meaningful, using Wilson and bootstrap intervals, Spearman
  correlation and a Brier score. A **decision coach** looks at my own habits: chasing, disposition effect, sizing.
- **Ask your data:** plain English becomes read-only SQL over the firm's own history, with a chart, the table and
  the SQL shown.
- **Model lab:** models and prompt versions compete on the same frozen inputs, with cost caps and a promote/rollback
  step.

**Safety and governance**
- Paper trading is hard-coded, and **nothing trades without my approval**.
- Every AI claim with a number is fact-checked by code. Every run is logged with its tokens and cost.
- AI spend is capped and visible. No key or private note is ever published.
- A public, auto-updating **track record**: every trade, nothing cherry-picked.

**Learning**
- 36 lessons with quizzes, a glossary, an AI tutor limited to education only, missions, Beginner mode, and
  "Explain this simply" on every tile.

## Architecture

```mermaid
flowchart LR
    subgraph Data
        A[Alpaca IEX<br/>prices + news]
        Y[Yahoo Finance<br/>fundamentals]
        M[Market regime<br/>rule-based]
    end
    subgraph Agents
        R[Research agent<br/>Claude]
        AN[Analyst + Bull/Bear debate<br/>Claude, code fact check]
        RK[Risk agent<br/>plain code rules]
    end
    H{{Human approval<br/>every trade}}
    E[Execution agent]
    B[(Alpaca PAPER account)]
    subgraph Measure
        P[Performance<br/>scorecard vs SPY]
        I[Insights<br/>calibration + coach]
        T[Public track record]
        L[Model lab<br/>tournament]
    end
    A --> R
    Y --> AN
    M --> R
    A --> AN
    R --> RK
    AN --> RK
    RK --> H
    H -->|approved| E --> B
    B --> P --> I
    P --> T
    R -. frozen inputs .-> L
    AN -. frozen inputs .-> L
```

Everything goes through one workflow layer (`services.py`), shared by the Streamlit app and the command line.
Every run, idea and decision is logged in SQLite.

## Tech stack

Python 3.12 · Streamlit · Anthropic Claude API (Sonnet, Haiku) · Alpaca (paper trading, IEX data) · yfinance ·
pandas / numpy · Plotly · SQLite · pytest · ruff · GitHub Actions · GitHub Pages · Streamlit Community Cloud

## Try it in 2 commands

Mock mode needs no keys: it uses fake prices and no AI calls, so it's free.

```bash
pip install -r requirements.txt
streamlit run app.py        # no .env -> mock mode; click "Load demo data" for 6 months of demo history
```

For live paper trading, copy `.env.example` to `.env`, add a Claude key and Alpaca **paper** keys, and see the
[developer guide](docs/DEVELOPER.md).

## Results so far

- **Track record:** [live paper-trading record vs the S&P 500](https://harrison18ng.github.io/AI_Trading_Firm/track-record/).
  It started recently and has very few trades, so it is labelled "too few to judge" until there are 20 or more.
- **Ask your data:** **25/25 (100%)** on a 25-question evaluation set, at about US$0.0002 and 2.3 s per question.
  Caveat: I wrote the questions alongside the schema notes, so real questions will score lower.
- **AI cost:** a full day (research, risk and report) costs about US$0.02.
- **Calibration and the model tournament:** collecting data. The methods are in place, and verdicts appear
  automatically once there are 20 or more scored decisions.

## What I learned

- **Fact-check AI output in code.** Asking the model to "use only the data" isn't enough; matching every cited number
  against the input catches what the prompt doesn't.
- **Small samples lie.** Wilson intervals, bootstrap ranges and a 20-sample minimum stopped me from reading noise as
  skill.
- **Calibration is not accuracy.** An AI can rank ideas sensibly and still be overconfident at 5/5. A Brier score
  against an "always 50%" baseline shows the difference.
- **Freeze the inputs.** A model can only be compared fairly on the exact data another model saw. This also reveals
  look-ahead risk in historical tests.
- **The human is a decision-maker too.** Scoring my own approvals, rejections and habits was more useful than
  scoring the AI alone.

## Roadmap

- Enough live history for the calibration and tournament verdicts to become meaningful.
- A walk-forward backtest on frozen inputs captured live, with no look-ahead.
- Portfolio-level risk: correlation and sector limits.
- An email or Slack digest of the morning brief.

## How this was built

Built with AI-assisted development (Claude Code). I designed the system, wrote the specs, reviewed and tested every
change. See the [changelog](CHANGELOG.md) for the ten build steps, and the [case study](docs/CASE_STUDY.md) for the
story.

## Disclaimer

Paper trading with simulated money only: no real money is invested and no real orders are placed. This is an education
and software project, **not financial advice** or a recommendation to buy or sell anything. Past performance does not
predict future results. Market data from Alpaca (IEX feed) and Yahoo Finance.

---

[Developer guide](docs/DEVELOPER.md) · [Deploy the live demo](docs/DEPLOY.md) · [Case study](docs/CASE_STUDY.md) ·
[Changelog](CHANGELOG.md) · [MIT License](LICENSE)
