You are working on my project "AI Trading Firm" (Python, Streamlit, SQLite, Alpaca PAPER trading). Read CLAUDE.md first and follow its rules: paper trading only, never auto-approve or send trades, never read or print .env, logic goes in services.py/agents/data modules (UI only displays), every data function needs a mock path and must fail gracefully, cache network calls in ui/common.py.

Before writing code, read app.py, ui/theme.py, ui/charts.py, ui/common.py, ui/pages.py, ui/workspace.py, ui/market_pulse.py, ui/dialogs.py, .streamlit/config.toml, and check which Streamlit version is installed (`python -m streamlit version`). Then show me a short plan, including a rough sketch of the new header and home page, and WAIT for my OK.

TASK: Make the app look and feel like a professional trading terminal (think Bloomberg / TradingView / Koyfin): dense, calm, fast to scan, consistent everywhere. This is a design and UX update: keep every existing feature working.

1) GLOBAL HEADER (rendered once in app.py, above every page)
- Top navigation instead of the sidebar: st.navigation(..., position="top") with the existing sections
  (Desk / Portfolio / Records / Setup) and Material icons. Move what is in the sidebar today (mock-mode toggle, missing-key
  warning, approvals count) into the header's status area or a settings popover. Keep the sidebar collapsed/unused.
- Live ticker tape: one thin scrolling strip with SPY, QQQ, IWM, DIA, VIX, 10Y yield, and every open position:
  symbol, last price, and change % with ▲/▼ plus UP/DOWN colour (never colour alone). Pure HTML/CSS animation, pauses on
  hover, respects prefers-reduced-motion (then it is a static row). Refresh with st.fragment(run_every="30s") and cached data
  so it never slows a page. If data fails, show "data unavailable" in the strip; never break the page.
- Command bar: one search box on the right of the header, "Search ticker or page…". Options = watchlist + holdings + page
  names; typing any other valid ticker also works (st.selectbox with accept_new_options). Picking a ticker opens it in the
  Workspace (common.open_ticker); picking a page switches to it.
- Status chips: market open/closed (Alpaca clock), market regime from market_pulse.py, mock mode, and "N trades waiting"
  that links to Approvals.

2) MORNING BRIEF: new default home page (replaces "Today" as the landing page; keep the Run Research / Run Risk controls)
One screen, in this order:
- Regime banner (label, score, one-line summary) and the three index moves.
- "Needs your attention": trades waiting for approval (with a button to Approvals), positions within 3% of their stop-loss,
  holdings or watchlist names with earnings in the next 7 days, and any failed orders.
- Movers: top 3 gainers and top 3 losers on the watchlist today (click opens the Workspace).
- Portfolio snapshot: equity, today's P&L, cash %, number of positions, and a small equity sparkline.
- Latest agent output: the Research agent's market view and the first lines of the latest daily report (links to Reports).
- AI spend this month (sum of token usage in runs, priced with the price dict in config.py).

3) DESIGN SYSTEM (refactor ui/theme.py; every page must use it)
- Design tokens as CSS variables: surfaces, borders, text, muted text, accent, UP/DOWN, warning; a 4/8px spacing scale;
  radii; font sizes. Inter for text, JetBrains Mono (tabular numbers) for prices, % and tables.
- Light AND dark themes: define [theme.light] and [theme.dark] in .streamlit/config.toml if the installed Streamlit supports
  it (otherwise keep dark and tell me), make the CSS variables follow the active theme, and make ui/charts.py read the active
  theme (st.context.theme if available) so charts, grids and hover labels match in both modes. Check text contrast >= 4.5:1
  in both themes.
- Components (small functions in ui/theme.py, reused everywhere): page_header(title, subtitle, actions), kpi_card (value,
  delta with ▲/▼, optional sparkline), stat_grid, pill/chip variants, section card, empty_state(message, action),
  skeleton/loading placeholder, data_unavailable(tile_name).
- Replace emojis in tabs, buttons and headings with Material icons or nothing. Consistent capitalisation (sentence case).
- Tables: compact row height, right-aligned numbers in the mono font, consistent number formats (prices 2 dp, % with sign,
  big numbers as $1.2B), and consistent column configs across pages (define them once in ui/common.py).
- Charts: keep the current rules (one y-scale per panel, fixed series colours, unified hover, legends for 2+ series),
  add the theme-aware template, consistent heights, and remove Plotly's mode bar except zoom/reset/download.
- Layout must work well at 1366px (laptop) and 1920px wide. Nothing overflows horizontally.

4) PAGE-BY-PAGE POLISH
- Workspace: the header becomes a compact quote bar (name, ticker, price, change, chips for sector, earnings-in-N-days and
  "held"); chart controls in one toolbar row; side panel cards aligned to the chart's height.
- Approvals: trade cards become a clean "order ticket" layout (action, qty, ticker, value, conviction, source, risk-desk note,
  your note, Approve/Reject), with keyboard-friendly buttons.
- Market Pulse, Portfolio, Performance, Reports, Ideas log, Settings: use page_header, kpi_card and the shared table configs;
  replace ad-hoc st.info boxes with empty_state where nothing exists yet.
- Every page: a "last updated HH:MM Perth" note where data is cached, and graceful "data unavailable" tiles.

5) PERFORMANCE
- The global header must add under ~300 ms to a page load once cached. Profile with a simple timer and report the numbers.
- No duplicate network calls between the header, Morning Brief and pages (reuse the cached functions).

6) TESTS AND CHECKS
- Keep all existing tests passing; add tests for the new formatting helpers (prices, %, big numbers, ▲/▼ deltas) and for
  the Morning Brief "needs your attention" logic (near-stop, earnings within 7 days, waiting trades) using mock data.
- Run pytest and python main.py daily --mock. Start the app in mock mode and open every page in both light and dark
  themes. If Playwright is available, take screenshots of the Morning Brief, Workspace and Approvals in both themes and save
  them to docs/screenshots/; otherwise give me a checklist to verify by hand.
- Update README.md: new navigation, Morning Brief, command bar, light/dark themes, and the screenshots (they also make the
  GitHub page look good for employers).

DONE WHEN: the app uses top navigation with the ticker tape, command bar and status chips on every page; the Morning Brief is
the home page; light and dark themes both look right; every page uses the shared components; all existing features still
work in mock mode and with real keys; all tests pass. At the end, list the files you changed, the header load-time numbers,
and anything you couldn't finish.
