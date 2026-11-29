You are working on my project "AI Trading Firm". Read CLAUDE.md first and follow its rules. Before writing code, read services.py (run_performance, run_report), agents/performance.py, analytics/ (if Insights exists), ui/charts.py, ui/theme.py, run_daily.bat and main.py. Then show me a short plan and WAIT for my OK.

GOAL: A public, auto-updating "AI firm vs S&P 500" track record page, published free on GitHub Pages, that a recruiter can
open from my resume. It must be transparent, honest and safe to publish.

1) BUILDER: new module publish/track_record.py
- Builds a static site in docs/track-record/ (index.html + data.json + images), self-contained (inline CSS/JS, no
  external calls except optional fonts), looking consistent with the app's theme, readable on mobile.
- Content:
  - Hero: "AI Trading Firm: live paper-trading track record since <first trade date>", last updated time (Perth).
  - KPIs vs SPY: total return, max drawdown, Sharpe (when 20+ days), number of trades, hit rate.
  - Growth-of-100 chart: firm vs SPY (static SVG or a small inline chart library; one scale; legend).
  - Scorecard table: Research, Analyst quick/debate, Risk passed/rejected, my approvals/rejections, my own ideas
    (with n and "too few to judge" labels).
  - Calibration headline from Insights if available.
  - Trade log: date, ticker, action, size as % of portfolio, entry, latest price or exit, return, alpha, which agent proposed
    it, and the one-line thesis.
  - Monthly table of firm vs SPY returns.
  - "How it works" section (agents, human approval, rules) and a link to the GitHub repo.
  - A clear disclaimer: paper trading with simulated money, not financial advice, past performance doesn't predict
    future results, data from Alpaca (IEX) and Yahoo Finance.
- PRIVACY/SAFETY: never include API keys, account numbers, raw AI prompts, my private decision notes (make showing notes an
  opt-in setting, off by default), or mock data. Refuse to publish if the run is in mock mode unless --demo is passed, in
  which case every page is watermarked "DEMO DATA".
- Honesty: no cherry-picking: include every executed trade and every scored idea; show the start date prominently.

2) PUBLISHING
- python main.py publish builds the site. python main.py publish --push also commits docs/track-record and runs
  git push (only that folder; show me the files before pushing; fail clearly if git or the remote isn't set up).
- run_daily.bat: on Saturdays (after the weekly report), build the site; pushing stays opt-in via a setting in .env
  (PUBLISH_AUTO_PUSH=false by default).
- README instructions: enable GitHub Pages from the /docs folder, the resulting URL, and how to add it to my resume and
  LinkedIn.

3) SHARE KIT
- Also generate docs/track-record/share.png (1200x630 summary card: firm vs SPY return, trades, hit rate, date range) for
  LinkedIn posts, and a short weekly_post.md draft with this week's numbers (factual, no hype, includes the disclaimer).

4) TESTS
- Tests: site builds from mock/demo data, data.json matches the scorecard numbers, private notes excluded by default,
  mock-mode publish refused without --demo, DEMO watermark present with --demo, HTML has the disclaimer.
- Run pytest, python main.py publish --demo, open docs/track-record/index.html and check it renders on desktop and a
  narrow (mobile) window.

DONE WHEN: one command builds an honest, good-looking public track record from my real paper trades, it can be published
to GitHub Pages, nothing private leaks, tests pass, README explains it, and nothing else broke. List changed files and the
steps I need to do on GitHub.
