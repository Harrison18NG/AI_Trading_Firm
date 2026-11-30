# Developer guide

The full feature-by-feature documentation: how each agent works, every command, the risk rules, scoring,
Insights, the Model lab, publishing and automation. The recruiter-facing overview is the [README](../README.md);
deployment of the live demo is in [DEPLOY.md](DEPLOY.md).

**Dev setup:** `pip install -r requirements.txt -r requirements-dev.txt`, then `ruff check .` and `pytest` (all offline,
mock mode). `python main.py demo-seed` fills mock mode with labelled demo data.

A simulated trading firm run by AI agents, with a human (me) approving every trade.
Paper money only, using live US market data from Alpaca.

| Morning brief (dark) | Workspace (light) |
|---|---|
| ![Morning brief, dark theme](screenshots/morning-brief-dark.png) | ![Workspace, light theme](screenshots/workspace-light.png) |
| **Approvals: order tickets (light)** | **Market pulse (dark)** |
| ![Approvals, light theme](screenshots/approvals-light.png) | ![Market pulse, dark theme](screenshots/market-pulse-dark.png) |

**Control room app:** `streamlit run app.py` opens the firm in your browser (add `?mock=1` to the URL to start in
mock mode). The terminal commands below still work and run exactly the same code (`services.py`).

## The control room

**Navigation** is along the top: **Desk** (Morning brief · Market pulse · Watchlist · Workspace · Approvals),
**Portfolio** (Portfolio · Performance · Insights), **Records** (Reports · Ideas log · Ask your data), **Learn** (Learn · Glossary · Ask the
tutor · Missions), **Setup** (Settings · Model lab).

**The header** sits on every page:
- **Status chips**: market open/closed, the market regime, MOCK DATA when in mock mode, and "N trades waiting"
  (click it to go to Approvals).
- **Command bar** ("Search ticker or page…"): pick a page, pick a watchlist or held ticker, or type any US ticker
  and press Enter to open it in the Workspace.
- **⚙ menu**: mock mode on/off, missing-key warnings, and how long the header took to draw.
- **Ticker tape**: SPY, QQQ, IWM, DIA, VIX, the 10-year yield and every open position, each with price and ▲/▼
  change. Hover to pause it. If your system asks for reduced motion, it becomes a static row. If no data
  loads, it says "Market data unavailable" and the page carries on.

**Morning brief** (home page), one screen:
- the regime and the three index moves;
- **Needs your attention**: trades waiting for you, positions within 3% of their stop-loss, earnings in the next
  7 days for holdings and the watchlist, and failed orders;
- top 3 gainers and losers on the watchlist (click to open);
- a portfolio snapshot (equity, today's P&L, cash, positions, equity sparkline);
- the latest Research view and daily report;
- this month's estimated AI spend;
- the **Run research / Run risk** buttons.

**Light and dark themes**: app menu ⋮ › Settings › Theme (or follow your system). Both themes are defined in
`.streamlit/config.toml`. The same palette lives in `ui/theme.py` as CSS variables for the app's own cards and charts,
and every text colour is tested to have at least 4.5:1 contrast in both themes (`tests/test_theme.py`).

**Design system** (`ui/theme.py`):
- **Typography**: Inter for text, JetBrains Mono for numbers.
- **Formatters**, used everywhere: `$1,234.56`, `+1.23%`, `$1.2B`, `▲ +1.23%`. A move is never shown by colour alone.
- **Components**: `page_header`, `kpi_card`, `section_card`, `chip`, `empty_state`, `data_unavailable`, `skeleton`.
- **Shared formats**: table column formats live in `ui/common.COLS`, and charts share one theme-aware style
  (`ui/charts.py`, mode bar: zoom, reset, download).

Every cached tile shows when it was last fetched ("updated HH:MM Perth"). A failed source blanks only its own tile.
With warm caches the header adds about 3-4 ms to a page; a first (cold) load is about 1 s while data is fetched.

Screenshots: `python tools/screenshots.py` (with the app running on port 8765; needs Playwright) regenerates
`docs/screenshots/` in both themes and checks for horizontal overflow at 1366 and 1920 px.

| Department | Status |
|---|---|
| Research agent | ✅ built |
| Risk agent (rules in `risk_rules.json`) | ✅ built |
| Approval screen (human in the loop) | ✅ built (terminal) |
| Execution agent (paper only) | ✅ built |
| Performance agent | ✅ built |
| Control room app (Streamlit) | ✅ with ticker Workspace |
| Reporting agent (Haiku) | ✅ built |
| Analyst agent (FinRobot-style deep dive) | ✅ built |
| Market Pulse (regime, sectors, macro, breadth) | ✅ built, feeds Research |
| Bull vs Bear debate (debaters + judge, code fact check) | ✅ built |
| Learning space (36 lessons, quizzes, glossary, tutor, missions, Beginner mode) | ✅ built |
| Ask your data (plain English -> read-only SQL, chart, table) | ✅ built, eval 25/25 |
| Insights: calibration + decision coach (5/20/60-day outcomes) | ✅ built, no AI |
| Public track record (GitHub Pages, share card, weekly post) | ✅ built, no AI |
| Model lab (model/prompt tournament on frozen inputs, capped cost) | ✅ built (mock-tested; no real run yet) |

## Setup (Windows + PyCharm)

1. Open this folder in PyCharm and create a virtual environment (Python 3.10+).
2. In the PyCharm terminal:
   ```
   pip install -r requirements.txt
   ```
3. Test with no keys and fake data:
   ```
   python main.py research --mock
   ```
4. Copy `.env.example` to `.env` and paste in:
   - Claude API key from platform.claude.com (set a monthly spend limit there)
   - Alpaca **paper** API key + secret from app.alpaca.markets
5. Daily run (after the US close, from ~5am Perth time):
   ```
   python main.py pulse      # market regime, sectors, macro, breadth (free, no AI)
   python main.py research   # AI proposes ideas (with the market context)
   python main.py risk       # rules check + size them against the paper account
   python main.py approve    # you approve / reject each one, with a note
   python main.py execute    # send approved trades to the PAPER account (asks y/n first)
   python main.py sync       # later: record actual fill prices
   python main.py performance  # firm vs SPY + scorecard; saves CSVs in reports/ for Power BI
   python main.py research-pack NVDA  # peers, earnings, technicals, ownership (free, no AI)
   python main.py debate NVDA  # Bull vs Bear debate + judge (~US$0.05; --rounds 2 for a second round)
   python main.py ask "Which sector made the most money?"  # Ask your data (~US$0.0002 per question)
   python main.py insights   # is the AI overconfident? your habits (free, no AI; --horizon 5|20|60, --recalc, --demo)
   python main.py publish    # build the public track record in docs/track-record (--push to GitHub, --demo to try)
   python main.py tournament --set demo --dry-run   # Model lab: estimated cost; --mock for a free fake run
   python main.py leaderboard                       # the latest tournament's ranking
   python main.py playbook   # learn the playbook from research_docs/ (free; --ai lets Claude read it)
   python main.py daily-pick # today's one pick from your research (--send to Telegram/email)
   python main.py demo-seed  # fill mock mode with ~6 months of labelled demo data (--reset to start again)
   python main.py ideas      # see the log
   python main.py rules      # see the current risk rules
   ```

## Risk rules

Edit `risk_rules.json` any time. The Risk agent is plain code (not AI), so the same
idea and portfolio always get the same answer. Each Risk run saves the rules it used.

| Rule | Default | Meaning |
|---|---|---|
| max_position_pct | 10 | Biggest share of the portfolio one stock can take |
| high_vol_threshold_pct / high_vol_max_position_pct | 50 / 5 | Stocks with annualised vol above 50% are capped at 5% |
| size_by_conviction | true | Target = cap x conviction/5 (conviction 2 -> 40% of the cap) |
| max_open_positions | 8 | No new tickers beyond this |
| min_cash_pct | 20 | Buys are cut so cash never drops below 20% |
| min_conviction | 2 | Ideas below this are rejected |
| stop_loss_pct | 8 | A position down 8% from entry gets a SELL sent for your approval |

## Market Pulse (is the market risk-on or risk-off?)

`python main.py pulse` or the **Market pulse** page (first under Desk). Built in `market_pulse.py`.

- **Regime banner**: Risk-on / Neutral / Risk-off, the score, a one-line summary
  (e.g. "Risk-off: SPY below 50D, VIX rising, defensives leading"), and every signal explained.
  The regime also shows as a chip in the header on every page, and at the top of the Morning brief.
- **Index cards**: SPY, QQQ, IWM, DIA with 1D/5D/1M change and a 3-month sparkline.
- **Sector heatmap**: the 11 sector ETFs plus SPY, QQQ, IWM, coloured red -> grey -> green by % change
  (switch 1D / 5D / 1M / 3M). Click a tile to open that ETF in the Workspace.
- **Relative strength**: each sector's 20-day performance minus SPY's, sorted.
- **Macro**: 10Y yield, US dollar, oil, gold, Bitcoin, VIX (Yahoo Finance via yfinance), with sparklines.
  Direction is shown in neutral colours, because a rising VIX or yield is not "good".
- **Breadth**: how many watchlist stocks are up today and above their 50- and 200-day averages.

**How the regime is scored** (plain code, not AI: same data, same answer). Each signal is +1, 0 or -1:
SPY vs its 50-day and 200-day average; VIX level (< 16 calm, > 24 stressed); VIX 1-month change (±20%);
cyclicals (XLK/XLY/XLI) vs defensives (XLU/XLP/XLV) over 20 days; % of the watchlist above its 50-day average
(> 60% / < 40%); and a 10-year yield rise of more than 25bp in a month (a headwind; falling yields aren't scored,
since they can mean growth worries). Score ≥ 2 = Risk-on, ≤ -2 = Risk-off. Tune every threshold in `THRESHOLDS`
at the top of `market_pulse.py`. If a source fails (e.g. VIX unavailable), that tile shows "unavailable" and the
regime scores the signals it still has.

**It feeds Research.** Every Research run gets a short MARKET CONTEXT block (regime, score, the 3 strongest
signals, leading and lagging sectors) and is told to favour defensive ideas and lower conviction in Risk-off
conditions, and to say in its market view how the context shaped its ideas. The regime is saved with each run
(in `runs.raw_output`), so you can later check whether ideas did better in some regimes than others.

**AI read (optional)**: "Generate AI read" asks Claude Haiku for 3 sentences from the computed numbers only
(well under US$0.01). It is saved and reused until you click Refresh. Prices are cached 5 minutes, macro 15 minutes.

## How the Research agent works

1. `market_data.py` pulls ~80 days of daily prices (free IEX feed) and the last 48h of headlines.
2. It turns them into a small signal table per ticker: 1/5/20-day return, 20-day volatility,
   distance from the 50-day average, volume vs normal.
3. `agents/research.py` sends that table to Claude, plus the Market Pulse context (see above), with strict
   rules: use only this data, cite at least two numbers per idea, answer in JSON.
4. Code checks every idea (ticker on watchlist, valid action, conviction 1–5, enough evidence)
   and rejects bad ones.
5. Everything is logged to `firm.db` (SQLite): each run, its token usage, the raw AI reply,
   and each idea with the price at the time. This log is what the Performance agent will score later.

Run it after the US close (from about 5am Perth time).

## How performance is scored

- **Firm:** total return, max drawdown and Sharpe (after 20+ trading days) of the paper account, next to SPY.
- **Every idea**, approved or not, is marked to market from the close before it was made, against SPY over the
  same days. `alpha` = idea return minus SPY. `hit rate` = % of ideas that beat SPY. SELL ideas score when the price falls.
- Groups answer the supervisor questions: Does Research beat the market? Does higher conviction do better?
  Did Risk's rejections avoid losers? Did **my** approvals beat my rejections? How much slippage on fills?
- Small samples mean little: wait for 20-30+ scored ideas before drawing conclusions.
- Performance also stores each idea's result at **fixed horizons** (5, 20 and 60 trading days) in `idea_outcomes`,
  for the Insights page below.

## Insights: is the AI overconfident?

**Portfolio › Insights**, or `python main.py insights` (add `--mock` for the synthetic demo). Plain statistics in
code: no AI and no cost. It answers two questions honestly, and always shows how many ideas each answer rests on.

**Outcomes.** Every idea is measured 5, 20 and 60 trading days after it was made: the stock's return from the last
close before the idea, minus SPY over the same days (alpha), sign-flipped for SELL ideas. A **hit** = alpha > 0.
Only prices up to that day are used, so later prices can't leak in. An idea too young for a horizon is left out of
it; it is never counted as a miss. Results are saved by Performance (or **Recalculate outcomes** on the page).

**1. Calibration: is the AI's conviction meaningful?** For each source (all AI, Research, Analyst quick note,
Analyst debate, my own ideas) and horizon:
- Each conviction level is treated as a promise. The map lives in one dict, `analytics/calibration.IMPLIED`:
  1/5 = 45%, 2/5 = 50%, 3/5 = 55%, 4/5 = 62% and 5/5 = 70% chance of beating SPY.
- For each level: hit rate with a **90% Wilson interval**, and mean alpha with a **90% bootstrap interval**
  (2,000 resamples, fixed seed).
- **Spearman rank correlation** between conviction and alpha, with its p-value and n. It answers: do higher
  convictions actually do better?
- **Brier score** of the implied probabilities, against the 0.25 you'd get by always saying 50%.
- **A plain-English verdict**, only once a group has **20+ ideas**. Before that it says "collecting data (n/20)".
  Examples: "Conviction is not informative so far (rho 0.02, p 0.87, n=75)"; "Overconfident: 5/5 ideas hit 50% vs
  70% implied (n=22)".
- **Charts:**
  - a reliability chart: implied vs actual hit rate, with the diagonal for perfect calibration, dot size = n and
    error bars = the 90% range;
  - hit rate by conviction for each source. Bars from fewer than 5 ideas are hidden.

**2. Decision coach: my habits.** Each finding shows its n and a confidence label: low, medium or high. For
comparisons, the smaller group decides the label. When the 90% range includes zero, the finding says so.
- **Approval value**: alpha of the ideas I approved vs the ones I rejected (and the difference, with an interval).
- **Rule overrides**: trades where I let my own idea exceed the risk rules vs normal trades.
- **My ideas vs AI ideas**: hit rate and alpha side by side.
- **Chasing**: do I approve, or submit, more often after a stock rose more than 5% in 5 days, and how did those
  trades do?
- **Holding** (needs closed trades): buys are paired with later sells, first in first out. It compares days held
  and return for winners vs losers (the disposition effect).
- **Sizing**: does the size I ask for (as % of equity) rise with my conviction?
- **Notes**: share of decisions with a written note, and whether noted decisions did differently.
- **3 coach tips** are built by code from the strongest findings that have enough data, each linked to a lesson.
  They are education, not advice. If fewer findings qualify, it shows fewer tips.

**Synthetic demo.** Mock mode, `--mock` and the **Show synthetic demo** toggle all use a seeded, made-up history
of 200 ideas over 6 months (`analytics/demo.py`). It has realistic noise and some faults built in, such as
overconfident 5/5 ideas, chasing and holding losers, so every chart and verdict can be seen. It is labelled
**SYNTHETIC DEMO DATA** everywhere and is never written to `firm.db`.

**Export.**
- Every run of `insights` writes `reports/insights_<date>.csv` (`insights_demo_<date>.csv` for the demo). The page
  has a download button and "Save to reports/".
- The CSV is one long table: section, source, horizon_days, conviction, metric, value, n, ci_low, ci_high, finding
  and data_label. It is ready for Power BI.
- For SQL and Power BI there is also the `v_idea_horizons` view: one row per idea and horizon, with a `hit` column.

**Read it carefully.** With a handful of ideas, nothing here means much, and the page says so. Calibration
needs months of history before 5/5 vs 3/5 can be told apart from luck.

## Model lab (which model and prompt is best?)

**Setup › Model lab** runs a *tournament*: several **contestants** (model + prompt version + mode) get the **same
frozen inputs** and are ranked on quality, accuracy and cost. The best one can be promoted to production.

**1. Frozen inputs.**
- From now on, every Research, Analyst and debate run saves exactly what it was given in the `eval_inputs` table,
  with a sha256 hash. That makes every decision replayable on other models.
- Your own "extra context" is cut off before saving, and debates on your own ideas aren't frozen.
- Build a set of inputs spread across months and market regimes:
  ```
  python tools/build_eval_set.py --backfill                         # freeze past Analyst/debate fact sheets
  python tools/build_eval_set.py --name nov --research 10 --analyst 6
  ```
- `evals/sets/<name>.json` holds the full inputs, so a set is self-contained, and it is checked against its hashes
  when loaded.
- Only `demo.json` (built from mock data) is tracked by git.

**2. Contestants.**
- `evals/contestants.yaml` lists `research_haiku_v1`, `research_sonnet_v1`, `research_sonnet_v2`,
  `analyst_quick_sonnet` and `debate_haiku_judge_sonnet`.
- Prompts are versioned like code in `prompts/agents/<agent>_<version>.md`. The original prompts are v1, and the
  agents load them from these files.
- `research_v2` is a calibration-aware variant: each conviction level equals a probability of beating SPY.

**3. Run (capped).**
```
python main.py tournament --set nov --dry-run          # estimated cost per contestant; nothing is spent
python main.py tournament --set nov --max-cost 1.50    # real run: hard cap, asks y/n above US$2
python main.py tournament --set demo --mock            # deterministic fake models: free, for trying it out
python main.py leaderboard
```
- Contestants use the production prompts, parsers and token budgets.
- Jobs are interleaved input by input, so a run stopped at the cap still compares everyone on the same inputs.
- Each output stores parsed/format OK, the decisions, evidence, cited numbers checked against the input (the debate
  fact checker), tokens, cost and latency. The tables are `tournament_runs` and `tournament_outputs`.
- Spend is also logged as agent `tournament`, so it shows in AI spend.

**4. Scoring.**
- **Quality** = 40% fact-check pass + 30% format + 30% consistency. Consistency means running twice on 5 inputs:
  is it the same decision? This is the rank; ties go to the cheaper cost per idea.
- **Outcomes**: alpha and hit rate 5 or 20 trading days after each input's as_of date, plus the conviction-vs-alpha
  correlation. They are shown with their n and only count once there are 20 or more.

**5. Leaderboard, Promote, report.**
- The page shows the leaderboard (filters: eval set, run, agent, horizon), a cost-vs-quality scatter, and two
  contestants' outputs side by side on the same input.
- **Promote** writes `model_settings.json`, never `.env`. **Roll back** undoes it. Settings › Agents shows the
  active models.
- Every run writes `reports/tournament_<date>.md` with the leaderboard, method and limits.

**Cost of a typical tournament** (dry-run estimates at list prices):

| Contestant | Per input |
|---|---|
| Research on Haiku | ≈ US$0.0005 |
| Research on Sonnet | ≈ US$0.01 |
| Analyst quick note (Sonnet) | ≈ US$0.03 |
| Debate (Haiku debaters, Sonnet judge) | ≈ US$0.025 |

The demo-sized set (6 Research and 6 Analyst inputs, all 5 contestants, plus the consistency re-runs) is
estimated at **US$0.83**. A set of 10 Research and 6 Analyst inputs is about US$1.2, so the default US$1.00 cap
stops it early unless you raise `--max-cost`.

**Limits, stated in every report:**
- Samples are small.
- Inputs from overlapping market periods aren't independent.
- **Look-ahead risk**: a model may have been trained on information from after a historical input's date. Inputs
  captured live are clean, and the set file marks which ones are.
- The fact check verifies numbers, not reasoning.
- Outcomes need months of data.

## Public track record (GitHub Pages)

`python main.py publish` builds a public "AI firm vs S&P 500" page in `docs/track-record/` from your **paper-trading**
record. It is free and uses no AI. The site is static and self-contained: no scripts and no external requests. It has
light and dark themes and works on mobile.

**What the page shows:**
- The start date, shown prominently.
- KPIs against SPY: return, max drawdown, Sharpe (after 20+ days), trades and hit rate.
- A growth-of-100 chart and month-by-month returns.
- The scorecard. Groups with fewer than 20 scored ideas say "too few to judge".
- The calibration verdict from Insights.
- **Every executed trade**: date, ticker, size as % of the portfolio, entry, latest or exit price, return, alpha,
  which agent proposed it and a one-line thesis.
- **Every scored idea**, including rejected ones, so the record can't be cherry-picked.
- How it works, and a disclaimer.

`data.json` holds every number on the page. `share.png` is a 1200×630 card for LinkedIn, and `weekly_post.md` is a
short, factual post draft with the disclaimer.

**What is never published:**
- API keys, account numbers or order IDs, and raw AI output or prompts;
- dollar amounts (only %);
- your decision notes and the theses of your own ideas. These appear only with `PUBLISH_SHOW_NOTES=true`.

Mock data is refused. `--demo` builds a full synthetic example watermarked **DEMO DATA** on every page, and a demo
build is never pushed.

**Commands:**
```
python main.py publish            # build from the paper account (open docs/track-record/index.html to check)
python main.py publish --demo     # try it with synthetic DEMO data
python main.py publish --push     # build, show the files, ask y/n, then commit + push ONLY docs/track-record
```
`run_daily.bat` runs the weekly report and then rebuilds the site on Saturdays. It pushes only when
`PUBLISH_AUTO_PUSH=true` is set in `.env`, which is off by default.

**One-time GitHub setup:**
1. Before you push, check that `.env` and `firm.db` are not tracked: `git ls-files` must not list them. Both are in
   `.gitignore`.
2. On github.com, create a repository. It must be **public** for free GitHub Pages, and the whole code becomes
   visible.
3. In this folder:
   ```
   git remote add origin https://github.com/<you>/<repo>.git
   git push -u origin main
   ```
4. On GitHub, go to **Settings › Pages › Build and deployment › Deploy from a branch** and choose `main`, folder
   `/docs`, then Save.
5. Add `PUBLISH_REPO_URL=https://github.com/<you>/<repo>` to `.env` so the page links to the code. Then run
   `python main.py publish --push`.
6. After a minute or two the site is live at **`https://<you>.github.io/<repo>/track-record/`**. The address
   `https://<you>.github.io/<repo>/` redirects there.

**Résumé and LinkedIn:**
- **Résumé**, under Projects: "AI Trading Firm: multi-agent paper-trading system (Python, Claude API, Alpaca,
  Streamlit); live public track record vs S&P 500: <link>". Keep it factual and say "paper trading".
- **LinkedIn**: add the link under Featured, or Projects › Add project. For posts, upload `share.png` and adapt
  `weekly_post.md`, replacing `<your GitHub Pages link>`. Keep the disclaimer.
- Wait for 20 or more trades before you highlight results. The page says "too few to judge" until then.

## Workspace (one ticker, everything about it)

Pick a ticker (watchlist, holdings, or type any US symbol) to get:
- **Live header**: last trade from the IEX feed, refreshed every 15 seconds, change on the day, market status.
- **Chart**: 1D/1W intraday or 1M-5Y daily/weekly, candles or line, 20/50/200-day moving averages, volume panel.
- **Side panel**: key statistics, 52-week range, Wall Street consensus, your position and room to stop-loss.
- **Tabs**: AI Research (run and read Analyst notes, send proposals to the pipeline), Financials
  (revenue, net income, margins, ratios), Profile, News (with links), Firm activity (every idea/trade on it).

Data sources: Alpaca (prices, news) and Yahoo Finance via `yfinance` (profile, ratios, financial statements).
yfinance is free and unofficial: figures can lag filings and it occasionally breaks; the app shows "unavailable"
rather than crashing.

## Deep research (Workspace tabs)

Tabs: AI Research · **Peers** · **Earnings** · **Technicals** · Financials · **Ownership** · Profile · News · Firm activity.
Only the open tab loads its data (cached 1 hour for fundamentals, earnings and ownership; 5 minutes for technicals).
`python main.py research-pack NVDA` prints the same four summaries in the terminal (add `--mock` to test).
The code lives in `research_data.py` (data) and `indicators.py` (pure indicator maths, unit-tested).

- **Peers**: the ticker against its peer group:
  - price, market cap, 1M/3M/1Y return, P/E, forward P/E, EV/EBITDA, revenue growth, margins, ROE, debt/equity and dividend yield;
  - a peer-median row, plus a bar chart of any one metric;
  - green/red marks better/worse than the median only where the direction is clear: higher is better for returns, growth, margins and ROE, lower is better for debt/equity. Valuation, size and yield stay neutral.
  - Peers come from `peers.json` (defaults for ~40 large caps; edit them with **Edit peers**, new tickers are checked against Alpaca). Otherwise they're watchlist names in the same industry, then the same sector, then the sector ETF.
  - **Valuation context** shows the ticker's own P/E at each fiscal year end (adjusted close ÷ that year's diluted EPS). yfinance keeps about 4 years, so it's "4-year range" rather than 5.
- **Earnings**:
  - next report date and time, with a red chip within 7 days, plus an "Earnings in N days" chip in the Workspace header within 14 days;
  - the last 8 quarters: estimate vs reported EPS, surprise %, and the move in the first session that could react (same day for pre-market reports, next day for after-close ones);
  - beat rate, average surprise and average move;
  - EPS estimate trend and revisions, and upgrades/downgrades from the last 90 days.
- **Technicals**, computed from Alpaca daily bars (split-adjusted):
  - RSI(14), MACD(12, 26, 9), 20-day Bollinger Bands, ATR(14);
  - the 3 nearest support/resistance levels from 6-month swing highs/lows, and the 52-week range;
  - relative strength vs the sector ETF and SPY over 3M and 1Y, rebased to 100;
  - a one-line plain-English summary.
- **Ownership**: institutional and insider %, top 10 institutional holders, and insider transactions from the last 6 months with net buy/sell in shares and dollars. Grants and gifts are counted separately.

**The Analyst uses all of it.** The fact sheet adds compact summaries of the peer comparison, earnings record and
next date, technical levels, ownership/insider activity, and the market regime (kept to roughly 3,000 tokens). Notes
now have these sections: Summary · Valuation vs peers · Earnings track record and upcoming catalyst · Technical
picture · Bull case · Bear case · What would change this view · Data limitations.

**Earnings rule:** if earnings are within 3 trading days, code adds an explicit line at the top of the Summary
and lowers the conviction by 1 (in the note and the proposal). It is code, not the prompt, so it always applies.
US holidays are not excluded from "trading days". The Risk agent is unchanged.

**Limits of yfinance:** it's unofficial and free:
- fields can be missing, late or restated;
- ETFs have no earnings, financials or ownership, so those tabs say "unavailable";
- 13F holdings lag by up to a quarter;
- the earnings calendar can be stale, so the next date comes from the earnings list first and the calendar only as a fallback.

Always check anything important against the company's filings.

## Watchlist

Edit it from the app (**Edit watchlist** on the Watchlist or Settings page, or the star button on the Workspace) or the terminal
(`python main.py watchlist add AMD`, `... remove TSLA`, `... reset`). New tickers are checked against Alpaca.
Saved in `watchlist.json`; Research, the Watchlist page and the Workspace use it immediately.

## Your own trade ideas

**New trade idea** (Watchlist page, or on the Workspace pre-filled with the ticker): ticker, BUY/SELL, thesis, conviction,
and size as **shares**, **dollars**, **% of portfolio**, or **let Risk decide**.
- **Ask AI to challenge it first**: the Analyst reviews your thesis against the data and argues the other side;
  you then submit, edit or drop it.
- **Allow it to exceed my risk rules**: Risk warns instead of trimming. Hard limits still apply
  (you can't spend cash you don't have or sell shares you don't hold).

Your idea goes through Risk (which shows what you asked for vs what it sized, and why) and then onto Approvals
tagged "Your idea". The minimum-conviction rule doesn't apply to your own ideas. The scorecard has a
"You: your own ideas" row so you can compare your picks with the AI's.

## Analyst (deep dive on any ticker)

`python main.py analyze NVDA` or the Workspace **AI Research** tab. Three steps, like FinRobot's Data -> Concept -> Thesis chain:
1. **Data** (code): 1 year of prices vs SPY (returns, volatility, moving averages, 52-week range, drawdown),
   fundamentals from Yahoo Finance (valuation, margins, growth, annual income statement), the deep research
   summaries (peers, earnings, technicals, ownership, see above), the market regime, and 7 days of headlines.
2. **Interpret** (Claude): what the numbers mean, plus what information is missing.
3. **Thesis** (Claude): a research note (summary, evidence, bull/bear case, catalysts, what would change the view)
   and an optional trade proposal. From the app you can send the proposal into the normal pipeline,
   where it still goes through the Risk agent and your approval. The scorecard tracks Analyst proposals separately.

Paste anything else worth knowing (e.g. earnings-call notes) into "Extra context".

## Learning space (for complete beginners)

> **Education, not advice.** Everything in the Learn area, the tutor and "Explain this" is general information only,
> not financial advice. The lesson content was drafted for this project and **should be reviewed** before you rely on
> it or share it.

The app teaches trading and investing basics, explains every number it shows, and lets you practise with paper money.
It's under **Learn** in the top navigation.

- **Learn hub**:
  - **36 lessons in 7 modules**: Market basics · Reading a stock · Reading charts · Risk and money management ·
    The market around you · Investor psychology · Using this app;
  - progress bars per module, "continue where you left off", the next suggested lesson, a daily learning streak
    and missions done.
- **Lessons**:
  - about 5-7 minutes each, in plain English with an everyday analogy;
  - a worked example using a **made-up company** (e.g. "Harbour Coffee Co."), so no real company's figures are
    stated wrongly;
  - a **Key takeaways** box and the lesson's glossary words (hover for the meaning);
  - **Try it in the app** opens the matching page, e.g. the RSI lesson opens SPY's Technicals tab;
  - a **3-5 question quiz** with an explanation for every answer. 70% completes the lesson.
- **Glossary**: 95 terms, searchable. Each one has a plain definition, why it matters, an example, honest "good or bad?"
  guidance (e.g. "a high P/E isn't automatically bad") and its lesson.
- **"What does this mean?" everywhere**: hover any ⓘ next to a number (Key statistics, Peers, Earnings, Technicals,
  Market pulse, Portfolio, Performance, the scorecard) to see its glossary definition. One helper,
  `ui/common.term_help("pe")`, keeps every tooltip consistent.
- **Explain this simply**:
  - a small button on the Workspace quote, chart, key statistics and tabs, on Market pulse tiles, and on Analyst
    and debate notes;
  - it sends **only the numbers on that tile** and their glossary entries to Claude Haiku, and returns what the
    numbers say, what they don't tell you, and a question to ask yourself (never buy/sell advice);
  - cached by tile + data, so the same numbers are never paid for twice;
  - **about US$0.0003 per explanation**.
- **Ask the tutor**:
  - a chat that answers from the lessons and glossary, found with a small built-in TF-IDF search (no paid vector
    database);
  - it cites the lesson, says when something isn't covered, and can use the page you came from as context;
  - education-only rules: no personal advice, no price predictions, no guarantees;
  - keeps the last 6 messages and shows the running session cost: **about US$0.0003 per answer**.
- **Missions**: 8 practice tasks checked automatically from the database (spread your watchlist across 3 sectors,
  submit a small idea ≤ 2%, reject a trade with a reason, write your take on an Analyst note, run a debate, read a
  weekly report...) with badges. Missions only *read* your activity; they never place or approve trades.
- **Beginner mode** (⚙ menu, on by default, remembered):
  - plain-English labels next to jargon ("P/E (ttm) · price vs profit");
  - a "What am I looking at?" line at the top of each page, linked to its lesson;
  - advanced detail (Ownership, MACD, debate rebuttals) behind **Show advanced**.
- **Welcome tour**: 5 short steps on first launch (Morning brief, Workspace, Approvals, Learn), ending with
  **Start with lesson 1**. Replay it from the ⚙ menu.

**Editing content (no code needed)**:
- Lessons are Markdown files in `learn/lessons/`, with front-matter (`id`, `title`, `level`, `minutes`, `module`,
  `prerequisites`, `glossary_terms`, optional `try_it: Page|TICKER|Tab`) and a final ` ```quiz ` JSON block.
- Terms live in `learn/glossary.json`; missions in `learn/missions.json`.
- `pytest` (tests/test_learn.py) validates every file: required fields, one correct answer per question, glossary
  terms that exist, valid prerequisites and pages. The Learn hub also lists any problems it finds.
- Progress is stored in `firm.db` (`lesson_progress`, `quiz_attempts`, `app_settings`, `note_comments`).

| Learn hub (dark) | A lesson (light) |
|---|---|
| ![Learn hub, dark theme](screenshots/learn-hub-dark.png) | ![Lesson, light theme](screenshots/lesson-light.png) |

## Bull vs Bear debate

`python main.py debate NVDA [--rounds 2]` or Workspace > **AI Research** > *Bull vs Bear debate*. A TradingAgents-style
alternative to the quick note: a Bull analyst and a Bear analyst argue from the same fact sheet, and a senior Portfolio
Manager judge decides. The quick note is still there and is the cheaper option for a fast read.

How it works (`agents/debate.py`):
1. **Facts**: the same fact sheet the quick note uses (prices, fundamentals, peers, earnings, technicals, ownership,
   market regime, headlines, your extra context).
2. **Opening cases**: Bull and Bear each make 3-5 arguments, run in parallel. Each argument has a point, the evidence
   (it must quote numbers from the fact sheet) and a strength from 1 to 5.
3. **Rebuttals**: 1 round by default (`DEBATE_ROUNDS`), at most 2. Each side answers the other and says what it concedes.
4. **Fact check** (plain code, not AI): every number in the evidence is looked up in the fact sheet. It allows for
   rounding (12.3 matches 12.34), % vs fraction (75% matches 0.7494), sign, and $B/$M/$T (the income statement is
   in USD millions).
5. **Judge**:
   - sees both cases, the rebuttals, the fact check, the market regime and your previous note on the ticker;
   - writes the note: Verdict (view, conviction, winner), strongest bull and bear arguments, where the debate was
     decided, bull/base/bear scenarios, changes since the last note, what would change the view, and data limitations;
   - adds a trade proposal.
6. **Rules in code**: a **Draw** means no trade, then the earnings rule (within 3 trading days: say so and lower
   conviction by 1).

**Reading the fact-check badges**:
- **✓ verified**: every number in that argument appears in the fact sheet.
- **⚠ unverified**: at least one number doesn't (listed under the card). Often it's the debater's own maths or a
  number that was misremembered. The judge is told not to rely on these. Mock mode plants one on purpose so you can
  see it.
- **no number cited**: a qualitative point; weigh it yourself.

The fact check confirms that a number *exists* in the data, not that it was used correctly.

**Proposals**: "Send to pipeline" works like the quick note's and still goes through Risk and your approval. Debate
ideas are tagged *from Debate* on Approvals, and the scorecard has separate rows for **Analyst: quick note** and
**Analyst: debate**, so you can see which mode picks better trades.

**Challenge your own idea**: in **New trade idea**, tick *Ask AI to challenge it first* and pick **Full debate**.
- Your thesis becomes the opening case for your side (Bull if you BUY, Bear if you SELL).
- The AI argues the other side and rebuts you; your side stays in your own words, with no AI rebuttal.
- The judge says whether your idea holds up.

**Models and cost**: the debaters run on `DEBATE_MODEL` (default Haiku) and the judge on `JUDGE_MODEL` (default
Sonnet), both set in `.env`. Prices for the cost estimates are in `config.MODEL_PRICES`. Every call has a
`max_tokens` cap, and the per-step tokens and cost are shown under each debate. One round costs about **US$0.05**,
almost all of it the judge. A second round adds about half a cent.

## Ask your data (questions about the firm's own history)

**Records › Ask your data**, or `python main.py ask "Do my rejections beat the AI's ideas?"` (add `--mock` to test
for free). Ask in plain English about the firm's ideas, your decisions, trades, slippage, returns vs SPY and AI
spend. You get a one-sentence answer, a chart, the table, and the exact SQL (**Show SQL**, with a copy button), so
you can check it. **Download CSV** or **Open in Power BI** (CSV + a 4-step how-to) take the result further. The
page keeps your last 20 questions for the session, and 👍/👎 on each answer is saved (`ask_feedback` table) so
accuracy can be tracked over time. Market questions ("What is NVDA's P/E?") are out of scope: it points you to the
Workspace instead.

How it works:
- **Semantic layer**: plain SQL views in `db.py` (`v_ideas`, `v_trades`, `v_decisions`, `v_idea_results`,
  `v_ai_costs`) give the model friendly columns (sector, origin you/rule/ai, my_decision, alpha_pct, cost_usd...).
  `analytics/schema.md` describes them with a glossary, date idioms and 18 worked examples. Performance now saves
  each idea's score to `idea_scores`, and ticker sectors live in `tickers` (**Refresh sectors** on the page).
- **Engine** (`analytics/ask.py`): one Haiku call (`ASK_MODEL` in `.env`) returns JSON with the SQL, a chart
  suggestion and the explanation. If the SQL fails, the error goes back once for a self-repair.
- **Safety, all in code**: only a single `SELECT`/`WITH` is accepted; PRAGMA, ATTACH, writes and DDL are rejected;
  the connection is opened read-only (`mode=ro`) with an SQLite authorizer that only allows reads; `LIMIT 1000` is
  added if missing; queries stop after 5 seconds. Mock and paper data are kept apart automatically.
- **Cost**: about **US$0.0002 per question** (the schema prompt is cached). Each question is logged as an `ask` run,
  so it shows in AI spend.

**Evaluation**: `tests/eval_ask.jsonl` has 25 questions, each with a hand-written SQL answer, run against a seeded
test database (`tools/seed_ask_db.py`). `python tools/eval_ask.py` runs them against the real model and saves
`reports/ask_eval_<date>.md`. With `--mock` it checks the harness only, free.
Latest run (2026-11-29, claude-haiku-5-5): **25/25 = 100%**, avg **US$0.00019** and **2.3 s** per question.
The questions were written alongside the schema notes, so expect real-world accuracy to be lower; your 👍/👎 are the
real test.

## Daily pick (one stock a day from your research, to Telegram or email)

**Desk › Daily pick**, or `python main.py daily-pick` (add `--mock` to try it for free).

**1. Your research becomes a playbook.**
- Put your research in `research_docs/`: Markdown, text, or PDF (PDF needs `pip install pypdf`). Until you add your
  own, the five SAMPLE notes in `research_docs/samples/` are used.
- `python main.py playbook` reads every document and keeps the **patterns that at least two documents share**, using
  only signals the firm's data can test (`agents/playbook.SIGNALS`, 17 of them: trend, momentum, RSI, earnings beats,
  estimate revisions, growth, ROE, margins and P/E vs peers, debt, insider buying, analyst rating, volatility...).
- Each pattern shows the documents and the exact sentence it came from (verbatim). A number your documents state
  ("revenue growth of at least 12%") becomes the threshold, within a safe range. Ideas no signal can test ("a durable
  moat") are listed as *not checkable*, never guessed. It's free (code, no AI). Switch patterns on/off on the page
  (at least 2 must stay on).
- A sentence counts only when it leans the rule's way: "trading *below* the 200-day average", "RSI *above 70*" or
  "the 200-day average is useless" never support an above-the-average or RSI-cooled-off pattern; they are listed under
  *Documents that lean the other way*. A copy of the same document counts once.
- The playbook is learned again by itself when a document is added, removed or edited (it says so if that replaces an
  AI refinement). A `playbook.json` that can't be read is moved to `playbook.json.broken` and learned again.
- Optional: `python main.py playbook --ai` lets Claude read the documents (better at prose). It shows the cost first
  (about US$0.03 for the samples), refuses above US$1, and code still drops any quote that isn't word for word.

**2. Every day: one pick.**
- The screener scores the watchlist plus the companies in `peers.json` (about 40 US stocks, no ETFs; set your own with
  `DAILY_PICK_UNIVERSE`). Fit = the playbook weight a stock meets, out of the weight it has data for.
- The pick is the best fit **at or above 60%**, with data for half the patterns, no earnings in the next 3 trading days,
  and not picked in the last 5 days. If nothing qualifies, the day says **No pick today** (no forced pick).
- The Analyst writes the full note. If it proposes a BUY, a `pending_risk` idea is created (source *Daily pick*), and
  it goes through Risk and **your approval** like every other idea. Nothing trades by itself.
- One pick per day: running it again the same day returns the same pick (`--force` to redo it; if that lands on
  another stock, the earlier idea is marked `superseded` while it still waits for approval).
- No new US trading day since the last pick (weekend, holiday): the day is *skipped* and nothing is sent. Market data
  unavailable for most stocks: nothing is saved or sent, and the next run tries again (never a false "no pick").
- Cost: free in mock mode; about **US$0.04 a day** in paper mode (the Analyst note).

**3. Delivery.** The message always goes to `reports/outbox/` and the page shows it (a phone preview and the email).
It is sent only when you ask (`--send`, the page's *Send now*, or `DAILY_PICK_SEND=true` for the morning batch),
**and** a channel is set up, **and** it is not mock mode.
- **Telegram (free, 2 minutes):** open **@BotFather** in Telegram, send `/newbot`, and copy the token. Send your new
  bot any message, then run `python main.py telegram-chat-id`: it prints your chat id (or open
  `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy it). Add both to `.env`:
  `TELEGRAM_BOT_TOKEN=...` and `TELEGRAM_CHAT_ID=...`. If `getUpdates` shows `"result":[]`, send the bot a message
  first and reload.
- **Email (Gmail):** turn on 2-step verification, create an **App password**, then add `SMTP_HOST=smtp.gmail.com`,
  `SMTP_PORT=465`, `SMTP_USER=you@gmail.com`, `SMTP_PASSWORD=<app password>` and `EMAIL_TO=you@gmail.com`.
- Check the setup with `python main.py daily-pick --test` (or *Send a test message* on the page).
- `DAILY_PICK_STYLE=short` sends only the top 3 reasons (default `full`: every reason with its quote). The email and
  the attached note are always complete.

**Every morning:** `run_daily.bat` runs `daily-pick --auto` after Research and Risk. Schedule it with Windows Task
Scheduler on weekday mornings; tick *Run task as soon as possible after a scheduled start is missed* so a sleeping
laptop catches up. A day with no new US trading session (weekend, holiday) is *skipped* and nothing is sent.

**Not yet run live:** everything above is tested in mock mode and with fake Telegram/email transports. The real
Analyst call, real sends and `playbook --ai` have not been run against the live services yet. Do one supervised run
first: `daily-pick --test`, then `daily-pick --send`, then `playbook --ai --dry-run` and, if the cost is fine,
`playbook --ai`.

**Commands:**
```
python main.py playbook [--ai [--dry-run]]
python main.py daily-pick [--mock] [--send] [--force] [--test]
python main.py telegram-chat-id      # who has messaged your bot: your TELEGRAM_CHAT_ID
```

**What it can't do:** it can only check the signals in its catalogue. Ideas that need paid or news data are listed,
not checked. It proposes long ideas only. It never approves or places a trade. Your research files and the generated
playbook stay out of git, because the repository is public.

## Morning automation (Windows Task Scheduler)

`run_daily.bat` runs `python main.py daily`: sync fills -> Research -> Risk -> daily report, logging to `logs/daily.log`.
It never approves or sends trades. To schedule it:
1. Open **Task Scheduler** -> **Create Basic Task** -> name it "AI trading firm".
2. Trigger: **Daily**, at e.g. **06:30** (after the US close in Perth time). Tuesday-Saturday covers US trading days.
3. Action: **Start a program** -> Browse to `run_daily.bat` in this folder.
4. In the task's Properties tick **Run whether user is logged on or not** if you want it to run without you signed in.
