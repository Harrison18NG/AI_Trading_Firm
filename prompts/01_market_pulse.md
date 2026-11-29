# Task: build the Market Pulse page

Read `CLAUDE.md` first and follow its rules. Before writing code, look at `services.py`, `market_data.py`,
`company_data.py`, `agents/research.py`, `ui/common.py`, `ui/charts.py`, `ui/theme.py` and `app.py`,
then show me a short plan and wait for my OK.

## Goal
One screen that answers: **"What is the whole market doing today, and is it risk-on or risk-off?"**
That same market context must also feed the Research agent so its trade ideas fit the conditions.

## 1. Data: new module `market_pulse.py`
All functions take `mock=False`, return plain data, have a mock version, and fail gracefully.

- **Indices** (Alpaca daily bars + latest trade, IEX feed): SPY, QQQ, IWM, DIA.
- **Sectors** (Alpaca): XLK Technology, XLF Financials, XLV Health Care, XLY Consumer Discretionary,
  XLP Consumer Staples, XLE Energy, XLI Industrials, XLB Materials, XLU Utilities, XLRE Real Estate,
  XLC Communication Services.
- For each: last price, 1D / 5D / 1M / 3M % change, % vs 50-day and 200-day moving average, and
  20-day performance relative to SPY.
- **Macro** (yfinance history; skip any that fail): 10-year yield `^TNX`, US dollar index `DX-Y.NYB`, oil `CL=F`,
  gold `GC=F`, Bitcoin `BTC-USD`, VIX `^VIX`. Last value, 1D and 1M change, and the last 3 months for sparklines.
- **Breadth** across the user's watchlist (`config.watchlist()`): advancers vs decliners today,
  % above the 50-day MA, % above the 200-day MA.

## 2. Market regime: rule-based, in code (not AI)
Function `market_regime(data)` returns `{"label": "Risk-on" | "Neutral" | "Risk-off", "score": int,
"signals": [ {name, value, reading, points} ], "summary": str}`.
Score these signals (each +1 risk-on, -1 risk-off, 0 neutral) and explain each one in plain English:
- SPY above/below its 50-day and 200-day MA
- VIX level (< 16 calm, > 24 stressed) and its 1-month change
- Defensives (XLU, XLP, XLV) vs cyclicals (XLK, XLY, XLI): average 20-day performance, which group leads
- Breadth: % of watchlist above the 50-day MA (> 60% vs < 40%)
- 10-year yield 1-month change (sharp rise = headwind)
Label thresholds: score >= 2 Risk-on, <= -2 Risk-off, otherwise Neutral. Keep the thresholds in one
dict at the top of the file so I can tune them.

Optional AI narrative: `services.market_narrative(mock)` asks Claude Haiku (`config.REPORT_MODEL`) for a
3-sentence "market read" using ONLY the computed numbers. Cache it; it must cost well under US$0.01.

## 3. Feed it to the Research agent
- `services.run_research` computes the regime and passes a short "MARKET CONTEXT" block into the Research
  agent's user message (regime label, score, the 3 strongest signals, leading/lagging sectors).
- Add one rule to the Research system prompt: in Risk-off conditions favour defensive ideas and lower
  conviction; say how the market context affected the ideas in `market_view`.
- Log the regime with each research run (inside the run's `raw_output` JSON). No schema change needed.

## 4. UI: new page `ui/market_pulse.py`, first page under "Desk" in `app.py`
Layout, top to bottom:
1. **Regime banner**: big label coloured by regime, the score, the one-line summary, the AI read (button to
   generate if not cached), and an expander listing every signal with its reading.
2. **Index cards**: SPY, QQQ, IWM, DIA with price, 1D % (green/red) and a small 3-month sparkline.
3. **Sector heatmap**: Plotly treemap of the 11 sectors, coloured by % change on a **diverging** scale
   (red `#eb6263` -> neutral grey -> green `#0aac23`, midpoint 0). A segmented control switches 1D / 5D / 1M / 3M.
   Hover shows name, ticker, % change, and % vs 50D MA. Clicking a sector opens its ETF in the Workspace
   (use `common.open_ticker`).
4. **Sector relative strength**: horizontal bar chart of 20-day performance vs SPY, sorted, one colour for
   leaders and one for laggards, zero line visible.
5. **Macro strip**: one card each for 10Y yield, dollar, oil, gold, Bitcoin, VIX with value, 1D and 1M change
   and a sparkline. A rising VIX or yield should not show as "green good"; use neutral text for direction.
6. **Breadth**: advancers/decliners and % above 50D/200D shown as simple progress bars with numbers.
- Add a small regime chip to the Today page header and the sidebar (e.g. "Market: Risk-off").
- Cache: 5 minutes for prices, 15 minutes for macro, AI narrative until "Refresh" is clicked.
- Follow the existing theme and chart rules. Make it look like a professional terminal: dense, aligned numbers,
  no emoji clutter.

## 5. CLI
`python main.py pulse` prints the regime, signals, sector table and macro table (works with `--mock`).

## 6. Tests and checks
- Add `tests/test_market_regime.py` (pytest) covering: clear risk-on, clear risk-off, neutral, and missing
  data (e.g. VIX unavailable) without crashing. Add `pytest` to `requirements.txt`.
- Run `python main.py pulse --mock`, `python main.py daily --mock` and `pytest`, and confirm every app page
  still loads in mock mode.
- Update `README.md` with a "Market Pulse" section.

## Done when
- Market Pulse page works in mock mode and with real keys, and nothing else broke.
- Research runs include the market context and mention it in the market view.
- A failed data source shows "unavailable" for that tile only; the rest of the page still loads.
- Tell me which files you changed and anything you could not finish.
