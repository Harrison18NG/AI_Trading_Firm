You are working on my project "AI Trading Firm" (Python, Streamlit, SQLite, Alpaca PAPER trading). Read CLAUDE.md first and follow its rules: paper trading only, never auto-approve or send trades, never read or print .env, logic goes in data modules/agents/services.py (UI only displays), every data function needs a mock version and must fail gracefully, cache network calls in ui/common.py, follow the chart and colour style in ui/charts.py and ui/theme.py (one y-scale per panel, no dual axes).

Before writing code, read company_data.py, agents/analyst.py, services.py, ui/workspace.py, ui/common.py, ui/charts.py, ui/theme.py and market_pulse.py (reuse its sector ETF list and price helpers where sensible). Then show me a short plan and WAIT for my OK.

TASK: Make the Workspace a deep-research screen for one ticker, by adding four new tabs (Peers, Earnings, Technicals, Ownership) and feeding all of it into the Analyst agent.

1) DATA: new module research_data.py (all functions take ticker and mock=False, return plain data, have mock data, never crash; anything unavailable returns None/empty)

PEERS
- Peer list: a peers.json file with sensible default peer groups for common large caps (US-listed only, e.g. NVDA: AMD, AVGO, INTC, QCOM, TSM; AAPL: MSFT, GOOGL, AMZN, META). For tickers not in the file, fall back to tickers from my watchlist in the same yfinance sector/industry, then to the sector ETF only. Let me edit a ticker's peers from the UI (saved to peers.json, validated with services.validate_ticker).
- Sector benchmark ETF from the yfinance sector name (Technology->XLK, Financial Services->XLF, Healthcare->XLV, Consumer Cyclical->XLY, Consumer Defensive->XLP, Energy->XLE, Industrials->XLI, Basic Materials->XLB, Utilities->XLU, Real Estate->XLRE, Communication Services->XLC).
- Comparison table for ticker + peers: price, market cap, 1M/3M/1Y return, P/E (ttm), forward P/E, EV/EBITDA if available, revenue growth, gross/operating/net margin, ROE, debt/equity, dividend yield. Add a "peer median" row and, for each metric, whether the ticker is above or below the median.
- Valuation context: the ticker's current P/E vs its own 5-year range if derivable (from price history and annual EPS); otherwise skip this item and say "unavailable".

EARNINGS (yfinance; handle every field being missing)
- Next earnings date (Ticker.calendar or earnings_dates) and days until it.
- Last 8 quarters: EPS estimate, reported EPS, surprise %, and the stock's move the day after each report (from daily bars).
- Beat rate (% of quarters that beat), average surprise, average post-earnings move.
- Estimate trend/revisions if the installed yfinance supports it (eps_trend / eps_revisions / earnings_estimate); otherwise omit quietly.
- Recent analyst upgrades/downgrades (last 90 days) if available.

TECHNICALS (computed in code from Alpaca daily bars)
- RSI(14), MACD(12,26,9) with signal and histogram, 20-day Bollinger Bands, ATR(14) and ATR as % of price.
- Support and resistance: the 3 nearest levels from recent swing lows/highs (last 6 months) plus the 52-week high/low.
- Relative strength: ticker vs its sector ETF and vs SPY over 3M and 1Y, rebased to 100.
- A plain-English technical summary (e.g. "Uptrend: above 50D and 200D MA, RSI 64 (not overbought), MACD bullish crossover 3 days ago, nearest resistance 4% above").
- Put the indicator maths in pure functions with unit tests (RSI, MACD, Bollinger, ATR, support/resistance).

OWNERSHIP (yfinance)
- Institutional ownership % and insider ownership %, top 10 institutional holders (name, % held, value, date).
- Insider transactions in the last 6 months: list plus a net buy/sell summary (shares and $).

2) UI: new tabs in ui/workspace.py, in this order:
AI Research | Peers | Earnings | Technicals | Financials | Ownership | Profile | News | Firm activity
- Peers: comparison table (ticker row highlighted, peer median row, green/red only for "better/worse than median" where that direction is unambiguous; neutral text otherwise), a "Edit peers" control, and a bar chart comparing one selectable metric across the group.
- Earnings: next-date callout (with a warning chip if earnings are within 7 days, because that matters for new trades), EPS estimate vs actual chart (bars or dots per quarter, one scale), table of the last 8 quarters with surprise % and next-day move, beat rate and average move as stat cards.
- Technicals: price chart with Bollinger Bands and support/resistance lines, then RSI and MACD in their own panels underneath (shared x-axis, separate y-axes per panel, never a dual axis on one panel; RSI 30/70 guide lines), relative-strength chart (ticker vs sector ETF vs SPY rebased to 100), and the technical summary at the top.
- Ownership: stat cards for institutional/insider %, top holders table, insider transactions table with a net buy/sell summary.
- Also add an "Earnings in N days" chip to the Workspace header when earnings are within 14 days.
- Keep it dense and professional, consistent with the existing theme. Lazy-load each tab's data so the Workspace stays fast. Cache: 1 hour for fundamentals/ownership/earnings, 5 minutes for technicals.

3) ANALYST UPGRADE (agents/analyst.py)
- Add compact versions of the new data to the fact sheet: peer comparison (ticker vs peer median per metric), earnings track record and next date, technical summary with key levels, ownership/insider summary, and the market regime from market_pulse.py.
- Keep the fact sheet compact (target under ~3,500 input tokens); summarise, don't dump raw tables.
- Update the thesis prompt sections to: Summary (View + Conviction), Valuation vs peers, Earnings track record and upcoming catalyst, Technical picture, Bull case, Bear case, What would change this view, Data limitations.
- The Risk agent must not change. But if earnings are within 3 trading days, the Analyst must say so explicitly in the Summary and lower conviction by at least 1.

4) CLI
python main.py research-pack TICKER prints peers, earnings, technicals and ownership summaries (works with --mock).

5) TESTS AND CHECKS
- tests/test_indicators.py (RSI, MACD, Bollinger, ATR, support/resistance on known series) and tests/test_research_data.py (peer fallback order, missing-earnings handling, mock mode).
- Run pytest, python main.py research-pack NVDA --mock, python main.py analyze NVDA --mock, python main.py daily --mock, and confirm every app page and every Workspace tab loads in mock mode.
- Add a "Deep research" section to README.md (what each tab shows, data sources, limits of yfinance).

DONE WHEN: all four tabs work in mock mode and with real keys, a missing data source only blanks its own tile with "unavailable", the Analyst notes contain the new sections, all tests pass, and nothing else broke. At the end, list the files you changed and anything you couldn't finish.
